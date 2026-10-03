"""IAM-C-01 cross-provider account join: Entra ID ↔ AWS IAM ↔ GitHub.

The provider adapters in ``live.py`` only read account lists.  This module
holds the approved comparison policy and turns the three lists into
per-account observations.  It never calls a provider and never infers an
approval: an account passes only when the administrator-approved policy in
``IAM_C_01_POLICY_JSON`` links it to an Entra user (or registers it as an
owned, recently reviewed service account), or when an unexpired exception
covers it.  Missing or invalid policy and incomplete source reads stay
``inconclusive``.

Policy schema ``gapzero.iam-c-01/v1``::

    {
      "schema": "gapzero.iam-c-01/v1",
      "join_strategy": "entra-upn-login",          # or "entra-email-login"
      "aliases": [{"entra": "alice@example.com", "aws": "alice.k", "github": "alice-gh"}],
      "service_account_patterns": ["svc-*", "bot-*", "github-actions-*"],
      "service_accounts": [{"provider": "aws", "name": "svc-deploy",
                            "owner": "alice@example.com", "reviewed_at": "2026-10-01"}],
      "service_owner_rule": "owner-and-review",     # or "owner-only"
      "max_review_age_days": 90,
      "exceptions": [{"provider": "github", "name": "contractor-x",
                      "reason": "...", "expires_at": "2026-12-31"}]
    }

``entra-upn-login`` links a provider login to the Entra user whose UPN local
part (before ``@``) equals it.  ``entra-email-login`` links only when the
provider login equals the user's full mail or UPN; other people need an
alias.  Aliases and owners may name an Entra user by object ID, UPN or mail.
The AWS ``<root_account>`` row is not an IAM user and is excluded here; root
MFA is covered by IAM-C-02.
"""

from __future__ import annotations

import fnmatch
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

SCHEMA = "gapzero.iam-c-01/v1"
POLICY_KEY = "IAM_C_01_POLICY_JSON"
PROVIDERS = ("aws", "github")
JOIN_STRATEGIES = ("entra-upn-login", "entra-email-login")
OWNER_RULES = ("owner-and-review", "owner-only")
MAX_POLICY_ENTRIES = 500
AWS_ROOT_ROW = "<root_account>"

ENTRA_SOURCE = "Microsoft Graph Users"
ENTRA_REFERENCE = "/users?$select=id,userPrincipalName,mail,displayName,accountEnabled"
SOURCES = {"aws": "AWS IAM Credential Report", "github": "GitHub Organization Members"}
REFERENCES = {"aws": "iam:GetCredentialReport", "github": "/orgs/{owner}/members"}
PROVIDER_LABELS = {"aws": "AWS IAM", "github": "GitHub"}

Observation = Callable[..., dict[str, str]]


class PolicyError(ValueError):
    """A display-safe description of an invalid comparison policy."""


@dataclass(frozen=True)
class EntraUser:
    id: str
    upn: str
    mail: str
    enabled: bool
    display_name: str = ""

    @property
    def label(self) -> str:
        return self.display_name or self.upn or self.mail or self.id


@dataclass(frozen=True)
class ProviderAccount:
    provider: str
    name: str
    has_access: bool


@dataclass(frozen=True)
class ServiceAccount:
    owner: str
    reviewed_at: date | None


@dataclass(frozen=True)
class AccountException:
    reason: str
    expires_at: date


@dataclass(frozen=True)
class Policy:
    join_strategy: str
    aliases: Mapping[tuple[str, str], str]
    service_patterns: tuple[str, ...]
    service_accounts: Mapping[tuple[str, str], ServiceAccount]
    owner_rule: str
    max_review_age_days: int
    exceptions: Mapping[tuple[str, str], AccountException]


def _text(value: Any, label: str, *, required: bool = True) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()) or len(value) > 256:
        raise PolicyError(f"{label} 값이 올바르지 않습니다.")
    return value.strip()


def _day(value: Any, label: str) -> date:
    try:
        return date.fromisoformat(_text(value, label))
    except ValueError as error:
        raise PolicyError(f"{label}은 YYYY-MM-DD 형식이어야 합니다.") from error


def _entries(policy: Mapping[str, Any], key: str) -> list[Mapping[str, Any]]:
    value = policy.get(key, [])
    if not isinstance(value, list) or len(value) > MAX_POLICY_ENTRIES or any(not isinstance(item, dict) for item in value):
        raise PolicyError(f"{key}는 객체 배열이어야 합니다.")
    return value


def _provider_key(entry: Mapping[str, Any], label: str) -> tuple[str, str]:
    provider = _text(entry.get("provider"), f"{label} provider")
    if provider not in PROVIDERS:
        raise PolicyError(f"{label} provider는 aws 또는 github여야 합니다.")
    return provider, _text(entry.get("name"), f"{label} name").casefold()


def parse_policy(raw: str) -> Policy:
    """Validate the administrator-approved policy without guessing defaults for approvals."""

    if not raw.strip():
        raise PolicyError(f"{POLICY_KEY}(계정 대조 정책)이 커넥터 설정에 없습니다.")
    try:
        policy = json.loads(raw)
    except json.JSONDecodeError as error:
        raise PolicyError(f"{POLICY_KEY} JSON 형식이 올바르지 않습니다.") from error
    if not isinstance(policy, dict) or policy.get("schema") != SCHEMA:
        raise PolicyError(f"{POLICY_KEY}의 schema는 {SCHEMA}여야 합니다.")
    join_strategy = policy.get("join_strategy")
    if join_strategy not in JOIN_STRATEGIES:
        raise PolicyError("join_strategy는 entra-upn-login 또는 entra-email-login이어야 합니다.")
    owner_rule = policy.get("service_owner_rule", "owner-and-review")
    if owner_rule not in OWNER_RULES:
        raise PolicyError("service_owner_rule은 owner-and-review 또는 owner-only여야 합니다.")
    max_age = policy.get("max_review_age_days", 90)
    if isinstance(max_age, bool) or not isinstance(max_age, int) or not 1 <= max_age <= 365:
        raise PolicyError("max_review_age_days는 1~365 사이 정수여야 합니다.")
    patterns = policy.get("service_account_patterns", [])
    if not isinstance(patterns, list) or len(patterns) > 50 or any(not isinstance(item, str) or not item.strip() for item in patterns):
        raise PolicyError("service_account_patterns는 비어 있지 않은 문자열 배열이어야 합니다.")

    aliases: dict[tuple[str, str], str] = {}
    for entry in _entries(policy, "aliases"):
        entra = _text(entry.get("entra"), "aliases entra")
        linked = [(provider, _text(entry.get(provider), f"aliases {provider}", required=False)) for provider in PROVIDERS]
        linked = [(provider, name.casefold()) for provider, name in linked if name]
        if not linked:
            raise PolicyError("aliases 항목에는 aws 또는 github 계정이 하나 이상 있어야 합니다.")
        for key in linked:
            if aliases.get(key, entra.casefold()) != entra.casefold():
                raise PolicyError(f"{key[0]}:{key[1]} 계정이 서로 다른 Entra 사용자에 중복 매핑되었습니다.")
            aliases[key] = entra.casefold()

    service_accounts: dict[tuple[str, str], ServiceAccount] = {}
    for entry in _entries(policy, "service_accounts"):
        key = _provider_key(entry, "service_accounts")
        if key in service_accounts:
            raise PolicyError(f"service_accounts에 {key[0]}:{key[1]}가 중복되었습니다.")
        reviewed = entry.get("reviewed_at")
        service_accounts[key] = ServiceAccount(
            owner=_text(entry.get("owner"), "service_accounts owner").casefold(),
            reviewed_at=_day(reviewed, "service_accounts reviewed_at") if reviewed not in (None, "") else None,
        )

    exceptions: dict[tuple[str, str], AccountException] = {}
    for entry in _entries(policy, "exceptions"):
        key = _provider_key(entry, "exceptions")
        if key in exceptions:
            raise PolicyError(f"exceptions에 {key[0]}:{key[1]}가 중복되었습니다.")
        exceptions[key] = AccountException(
            reason=_text(entry.get("reason"), "exceptions reason"),
            expires_at=_day(entry.get("expires_at"), "exceptions expires_at"),
        )

    return Policy(
        join_strategy=join_strategy,
        aliases=aliases,
        service_patterns=tuple(pattern.strip().casefold() for pattern in patterns),
        service_accounts=service_accounts,
        owner_rule=owner_rule,
        max_review_age_days=max_age,
        exceptions=exceptions,
    )


class _Directory:
    def __init__(self, users: Sequence[EntraUser]) -> None:
        self._by_identifier: dict[str, list[EntraUser]] = {}
        self._by_upn_local: dict[str, list[EntraUser]] = {}
        for user in users:
            for identifier in {user.id.casefold(), user.upn.casefold(), user.mail.casefold()} - {""}:
                self._by_identifier.setdefault(identifier, []).append(user)
            if "@" in user.upn:
                self._by_upn_local.setdefault(user.upn.split("@", 1)[0].casefold(), []).append(user)

    def resolve(self, identifier: str) -> tuple[EntraUser | None, str]:
        matches = self._by_identifier.get(identifier.casefold(), [])
        if len(matches) == 1:
            return matches[0], ""
        if matches:
            return None, f"Entra 식별자 {identifier}가 여러 사용자와 일치합니다."
        return None, f"Entra에서 {identifier} 사용자를 찾지 못했습니다."

    def join(self, login: str, strategy: str) -> tuple[EntraUser | None, str]:
        if strategy == "entra-upn-login":
            matches = self._by_upn_local.get(login.casefold(), [])
            if len(matches) == 1:
                return matches[0], ""
            if matches:
                return None, "UPN 로컬 파트가 같은 Entra 사용자가 여러 명이라 별칭 등록이 필요합니다."
            return None, "UPN 로컬 파트가 같은 Entra 사용자가 없고 승인된 별칭도 없습니다."
        user, _ = self.resolve(login)
        if user is not None:
            return user, ""
        return None, "Entra 메일·UPN과 같은 로그인이 아니며 승인된 별칭도 없습니다."


@dataclass(frozen=True)
class Assessment:
    """One provider account judged against the policy (no provider I/O)."""

    provider: str
    name: str
    has_access: bool
    kind: str  # "person" or "service"
    judgment: str  # "passed" or "failed"
    summary: str
    entra_user_id: str = ""  # linked person, or the service account owner
    basis: str = ""  # "alias", "join", "service", "exception" or "" when unresolved


@dataclass(frozen=True)
class Suggestion:
    action: str  # "link" or "service"
    reason: str
    entra_user_id: str = ""


def _is_service(policy: Policy, key: tuple[str, str]) -> bool:
    return key in policy.service_accounts or any(fnmatch.fnmatchcase(key[1], pattern) for pattern in policy.service_patterns)


def _service_problems(policy: Policy, directory: _Directory, key: tuple[str, str], today: date) -> tuple[list[str], str, EntraUser | None]:
    record = policy.service_accounts.get(key)
    if record is None:
        return ["서비스 계정 대장에 소유자·검토일이 등록되지 않았습니다."], "", None
    problems: list[str] = []
    owner, owner_problem = directory.resolve(record.owner)
    if owner is None:
        problems.append(f"소유자 확인 실패: {owner_problem}")
    elif not owner.enabled:
        problems.append(f"소유자 Entra 계정({owner.label})이 비활성입니다.")
    if policy.owner_rule == "owner-and-review":
        if record.reviewed_at is None:
            problems.append("최근 검토일(reviewed_at)이 없습니다.")
        elif record.reviewed_at > today:
            problems.append(f"검토일 {record.reviewed_at.isoformat()}이 미래 날짜입니다.")
        elif (today - record.reviewed_at).days > policy.max_review_age_days:
            problems.append(f"마지막 검토({record.reviewed_at.isoformat()})가 {policy.max_review_age_days}일 기준을 넘었습니다.")
    review = f", 검토 {record.reviewed_at.isoformat()}" if record.reviewed_at else ""
    return problems, f"서비스 계정 소유자 {owner.label if owner else record.owner}{review}", owner


def _human_problems(policy: Policy, directory: _Directory, account: ProviderAccount, key: tuple[str, str]) -> tuple[list[str], str, EntraUser | None]:
    alias = policy.aliases.get(key)
    user, problem = directory.resolve(alias) if alias else directory.join(account.name, policy.join_strategy)
    if user is None:
        prefix = "승인된 별칭이 가리키는 " if alias else ""
        return [f"사람 계정이 Entra 사용자와 연결되지 않았습니다. {prefix}{problem}".strip()], "", None
    linked = f"Entra {user.label}에 {'별칭으로 ' if alias else ''}연결"
    if not user.enabled and account.has_access:
        return [f"비활성 Entra 계정({user.label})에 {PROVIDER_LABELS[account.provider]} 접근이 남아 있습니다."], linked, user
    if not user.enabled:
        return [], f"{linked}, Entra 계정은 비활성이지만 활성 자격증명이 없습니다", user
    return [], linked, user


def assess(policy: Policy, entra: Sequence[EntraUser], accounts: Sequence[ProviderAccount], today: date) -> list[Assessment]:
    """Judge provider accounts against the policy; ordered by provider, then name."""

    directory = _Directory(entra)
    results: list[Assessment] = []
    for account in sorted(accounts, key=lambda item: (PROVIDERS.index(item.provider), item.name.casefold())):
        key = (account.provider, account.name.casefold())
        service = _is_service(policy, key)
        problems, detail, user = (_service_problems(policy, directory, key, today) if service
                                  else _human_problems(policy, directory, account, key))
        kind = "service" if service else "person"
        basis = "service" if service and user else ("alias" if key in policy.aliases else "join") if user else ""
        common = {"provider": account.provider, "name": account.name, "has_access": account.has_access,
                  "kind": kind, "entra_user_id": user.id if user else ""}
        exception = policy.exceptions.get(key)
        if problems and exception is not None:
            if exception.expires_at >= today:
                results.append(Assessment(**common, judgment="passed", basis="exception", summary=(
                    f"승인된 예외로 허용합니다({exception.reason}, {exception.expires_at.isoformat()}까지). 원래 문제: {' '.join(problems)}")))
                continue
            problems.append(f"예외가 {exception.expires_at.isoformat()}에 만료되었습니다.")
        if problems:
            results.append(Assessment(**common, judgment="failed", basis=basis, summary=" ".join(problems)))
        else:
            label = "서비스 계정" if service else "사람 계정"
            results.append(Assessment(**common, judgment="passed", basis=basis, summary=f"{label}: {detail}."))
    return results


def person_key(name: str) -> str:
    """Normalize a login so the same person's AWS and GitHub accounts group together."""

    return re.sub(r"[^0-9a-z]", "", name.casefold())


def suggest(entra: Sequence[EntraUser], assessments: Sequence[Assessment]) -> dict[tuple[str, str], Suggestion]:
    """Recommend one-touch decisions only where the data supports them.

    A failed, unresolved person account is suggested for linking when another
    provider account with the same normalized name is already linked, or when
    exactly one Entra user's UPN/mail local part or display name normalizes to
    the same value.  Unregistered accounts matching a service pattern are
    suggested for the service ledger.  Exceptions are never recommended.
    """

    by_id = {user.id: user for user in entra}
    linked: dict[str, set[str]] = {}
    for item in assessments:
        if item.kind == "person" and item.entra_user_id:
            linked.setdefault(person_key(item.name), set()).add(item.entra_user_id)
    names: dict[str, set[str]] = {}
    for user in entra:
        for value in (user.upn.split("@", 1)[0], user.mail.split("@", 1)[0], user.display_name):
            if value and person_key(value):
                names.setdefault(person_key(value), set()).add(user.id)
    suggestions: dict[tuple[str, str], Suggestion] = {}
    for item in assessments:
        if item.judgment != "failed" or item.entra_user_id:
            continue
        key = (item.provider, item.name.casefold())
        if item.kind == "service":
            suggestions[key] = Suggestion("service", "이름이 서비스 계정 패턴과 일치합니다. 소유자와 검토일을 등록하세요.")
            continue
        group = person_key(item.name)
        peers = linked.get(group, set())
        if len(peers) == 1:
            target = next(iter(peers))
            label = by_id[target].label if target in by_id else target
            suggestions[key] = Suggestion("link", f"같은 이름의 다른 계정이 이미 {label}에 연결되어 있습니다.", target)
            continue
        candidates = names.get(group, set())
        if len(candidates) == 1:
            target = next(iter(candidates))
            suggestions[key] = Suggestion("link", f"이름이 Entra 사용자 {by_id[target].label}와 일치합니다.", target)
    return suggestions


def evaluate(
    observation: Observation,
    *,
    policy_raw: str,
    entra: Sequence[EntraUser] | str,
    providers: Mapping[str, Sequence[ProviderAccount] | str],
    today: date,
    github_target: str = "GitHub organization",
    policy_error: str = "",
) -> list[dict[str, str]]:
    """Return per-account observations.  ``str`` source values are read errors."""

    targets = {"aws": "AWS account", "github": github_target}
    results: list[dict[str, str]] = []
    try:
        if policy_error:
            raise PolicyError(policy_error)
        policy: Policy | None = parse_policy(policy_raw)
        policy_problem = ""
    except PolicyError as error:
        policy, policy_problem = None, str(error)

    if isinstance(entra, str):
        results.append(observation(ENTRA_SOURCE, "Entra tenant", ENTRA_REFERENCE, "inconclusive", entra))
    elif policy is None:
        results.append(observation(ENTRA_SOURCE, "Entra tenant", ENTRA_REFERENCE, "inconclusive", f"Entra 사용자 {len(entra)}건을 읽었지만 판정하지 않았습니다. {policy_problem}"))
    else:
        enabled = sum(user.enabled for user in entra)
        results.append(observation(ENTRA_SOURCE, "Entra tenant", ENTRA_REFERENCE, "passed", f"Entra 사용자 {len(entra)}건(활성 {enabled}건)을 대조 기준으로 읽었습니다."))

    for provider in PROVIDERS:
        source, reference, accounts = SOURCES[provider], REFERENCES[provider], providers[provider]
        if isinstance(accounts, str):
            results.append(observation(source, targets[provider], reference, "inconclusive", accounts))
            continue
        if policy is None or isinstance(entra, str):
            reason = policy_problem if policy is None else "Entra 사용자 목록을 읽지 못해 대조할 수 없습니다."
            results.append(observation(source, targets[provider], reference, "inconclusive", f"{PROVIDER_LABELS[provider]} 계정 {len(accounts)}건을 읽었지만 판정하지 않았습니다. {reason}"))
            continue
        if not accounts:
            results.append(observation(source, targets[provider], reference, "passed", f"대조할 {PROVIDER_LABELS[provider]} 계정이 없습니다."))
            continue
        for item in assess(policy, entra, accounts, today):
            results.append(observation(source, item.name, reference, item.judgment, item.summary))
    return results
