"""Versioned IAM-C-01 account-comparison policy and the settings workspace.

The Test & Review screen saves decisions (links, service-account ledger,
exceptions) as a new append-only policy version.  Collectors use the latest
version; before the first save they fall back to ``IAM_C_01_POLICY_JSON`` in
the connector secret.  This module performs no provider I/O.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import psycopg

from gapzero import db
from gapzero.errors import ApiProblem
from gapzero.verification import iam_c_01

CONTROL_KEY = "IAM-C-01"
TABLE = "testing.identity_join_policy_versions"
RECOMMENDED_POLICY: dict[str, Any] = {
    "schema": iam_c_01.SCHEMA,
    "join_strategy": "entra-upn-login",
    "aliases": [],
    "service_account_patterns": ["svc-*", "bot-*", "github-actions-*"],
    "service_accounts": [],
    "service_owner_rule": "owner-and-review",
    "max_review_age_days": 90,
    "exceptions": [],
}


class PolicyStoreUnavailable(Exception):
    """The saved policy could not be read; collection must stay inconclusive."""


@dataclass(frozen=True)
class SavedPolicy:
    version: int
    policy: dict[str, Any]
    created_by: str
    created_at: datetime


def storage_ready(connection: psycopg.Connection[dict[str, Any]]) -> bool:
    """False until migration 0034 is applied; reads then fall back to the secret."""

    row = connection.execute("SELECT to_regclass(%s) IS NOT NULL AS ready", (TABLE,)).fetchone()
    return bool(row and row["ready"])


def latest(connection: psycopg.Connection[dict[str, Any]]) -> SavedPolicy | None:
    if not storage_ready(connection):
        return None
    row = connection.execute(
        f"SELECT version, policy, created_by, created_at FROM {TABLE} WHERE control_key=%s ORDER BY version DESC LIMIT 1",
        (CONTROL_KEY,),
    ).fetchone()
    if row is None:
        return None
    return SavedPolicy(row["version"], row["policy"], row["created_by"], row["created_at"])


def latest_policy_for_collection() -> str | None:
    """Latest saved policy JSON for collectors, or ``None`` to use the connector secret."""

    if not db.is_configured():
        return None
    try:
        with db.transaction() as connection:
            saved = latest(connection)
    except psycopg.Error as error:
        raise PolicyStoreUnavailable("저장된 계정 대조 정책을 DB에서 읽지 못했습니다.") from error
    return json.dumps(saved.policy, ensure_ascii=False) if saved else None


def save(connection: psycopg.Connection[dict[str, Any]], *, actor_id: str, base_version: int, policy: Any) -> SavedPolicy:
    """Append a validated version; ``base_version`` must equal the current version."""

    if not isinstance(policy, dict):
        raise ApiProblem(422, "INVALID_IDENTITY_JOIN_POLICY", "policy는 JSON 객체여야 합니다.")
    try:
        iam_c_01.parse_policy(json.dumps(policy, ensure_ascii=False))
    except iam_c_01.PolicyError as error:
        raise ApiProblem(422, "INVALID_IDENTITY_JOIN_POLICY", str(error)) from error
    if not storage_ready(connection):
        raise ApiProblem(503, "IDENTITY_JOIN_POLICY_STORAGE_UNAVAILABLE", "대조 규칙 저장소가 아직 준비되지 않았습니다. DB migration 0034 적용 후 다시 저장하세요.")
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"identity-join-policy:{CONTROL_KEY}",))
    current = latest(connection)
    current_version = current.version if current else 0
    if base_version != current_version:
        raise ApiProblem(409, "IDENTITY_JOIN_POLICY_CHANGED", "다른 사용자가 먼저 대조 규칙을 바꿨습니다. 최신 내용을 다시 불러온 뒤 저장하세요.")
    row = connection.execute(
        f"INSERT INTO {TABLE} (control_key, version, policy, created_by) VALUES (%s, %s, %s::jsonb, %s) "
        "RETURNING version, policy, created_by, created_at",
        (CONTROL_KEY, current_version + 1, json.dumps(policy, ensure_ascii=False), actor_id),
    ).fetchone()
    return SavedPolicy(row["version"], row["policy"], row["created_by"], row["created_at"])


def _timestamp(value: datetime | None) -> str | None:
    return value.isoformat(timespec="seconds").replace("+00:00", "Z") if value else None


def workspace(
    *,
    saved: SavedPolicy | None,
    secret_policy_raw: str,
    entra: Sequence[iam_c_01.EntraUser] | str,
    providers: Mapping[str, Sequence[iam_c_01.ProviderAccount] | str],
    github_target: str,
    today: date,
    storage_is_ready: bool,
) -> dict[str, Any]:
    """Current policy, real accounts with their judgment and data-backed suggestions."""

    if saved is not None:
        policy, version, source = saved.policy, saved.version, "database"
    elif _is_object(secret_policy_raw):
        policy, version, source = json.loads(secret_policy_raw), 0, "connector_secret"
    else:
        # No usable policy yet: start the screen from the recommended rules.
        policy, version, source = dict(RECOMMENDED_POLICY), 0, "recommended"
    try:
        parsed: iam_c_01.Policy | None = iam_c_01.parse_policy(json.dumps(policy, ensure_ascii=False))
        policy_problem = ""
    except iam_c_01.PolicyError as error:
        parsed, policy_problem = None, str(error)

    errors = {"entra": entra} if isinstance(entra, str) else {}
    errors.update({provider: value for provider, value in providers.items() if isinstance(value, str)})
    readable = [account for value in providers.values() if not isinstance(value, str) for account in value]
    entra_users = [] if isinstance(entra, str) else list(entra)

    if parsed is not None and not isinstance(entra, str):
        assessments = iam_c_01.assess(parsed, entra_users, readable, today)
        suggestions = iam_c_01.suggest(entra_users, assessments)
    else:
        reason = policy_problem or "Entra 사용자 목록을 읽지 못해 판정할 수 없습니다."
        assessments = [iam_c_01.Assessment(account.provider, account.name, account.has_access, "person", "inconclusive", reason)
                       for account in sorted(readable, key=lambda item: (iam_c_01.PROVIDERS.index(item.provider), item.name.casefold()))]
        suggestions = {}

    accounts = []
    for item in assessments:
        suggestion = suggestions.get((item.provider, item.name.casefold()))
        accounts.append({
            "provider": item.provider,
            "name": item.name,
            "group": iam_c_01.person_key(item.name) or item.name.casefold(),
            "kind": item.kind,
            "has_access": item.has_access,
            "judgment": item.judgment,
            "summary": item.summary,
            "entra_user_id": item.entra_user_id or None,
            "basis": item.basis or None,
            "suggestion": None if suggestion is None else {
                "action": suggestion.action, "reason": suggestion.reason, "entra_user_id": suggestion.entra_user_id or None,
            },
        })
    return {
        "control_key": CONTROL_KEY,
        "policy": policy,
        "version": version,
        "policy_source": source,
        "policy_problem": policy_problem or None,
        "updated_by": saved.created_by if saved else None,
        "updated_at": _timestamp(saved.created_at) if saved else None,
        "storage_ready": storage_is_ready,
        "github_target": github_target,
        "today": today.isoformat(),
        "entra_users": [
            {"id": user.id, "label": user.label, "upn": user.upn, "enabled": user.enabled}
            for user in sorted(entra_users, key=lambda user: user.label.casefold())
        ],
        "accounts": accounts,
        "source_errors": errors,
    }


def _is_object(raw: str) -> bool:
    try:
        return bool(raw.strip()) and isinstance(json.loads(raw), dict)
    except json.JSONDecodeError:
        return False
