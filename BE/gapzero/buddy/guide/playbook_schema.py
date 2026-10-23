"""Shape and safety rules for 비서냥 길잡이 playbooks.

Playbooks are reviewed content, not model output: every step a guide shows comes
from these files or from the organization's fix-location map. The validator keeps
them safe to display and safe to hand to the optional wording model:

* only known causes, kinds and placeholders;
* short, specific text (Prowler's writing rules: risk <= 400 chars, at most one
  CLI line);
* links only to allowlisted public documentation hosts, https only;
* no internal identifiers (IPs, account IDs, ARNs, emails, internal hosts).

Run ``python -m gapzero.buddy.guide.playbook_schema`` to check the files.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

PLAYBOOK_DIR = Path(__file__).with_name("playbooks")

CAUSES = (
    "violation", "config_missing", "permission_denied", "network_unreachable", "source_stale",
    "source_absent", "evidence_missing", "format_error", "scope_incomplete", "checklist_unchecked",
    "evidence_rejected", "evidence_expired", "evidence_due", "deadline_overdue", "retest_due",
    "exception_review", "unknown",
)
FIX_KINDS = ("iac", "app_ci", "repo_governance", "ledger", "external", "grc_setting", "procedure")
LEDGER_KINDS = ("필수칸", "행없음", "비교", "값", "값포함", "최근갱신", "두열같음", "다른탭대조", "값아님", "행에값필요")
PLACEHOLDERS = {"setup_keys", "permissions", "source", "target", "file", "tab", "columns", "value", "condition", "rows", "control_key", "control_title", "due"}
PUBLIC_ID = re.compile(r"^(prowler:[a-z0-9_]{3,120}|cwe:[0-9]{1,5}|cve:CVE-[0-9]{4}-[0-9]{4,7}|ghsa:GHSA(-[23456789cfghjmpqrvwx]{4}){3}|isms-p:[0-9]\.[0-9]{1,2}\.[0-9]{1,2})$")
ALLOWED_LINK_HOSTS = (
    "docs.aws.amazon.com", "aws.amazon.com", "learn.microsoft.com", "docs.github.com", "github.com",
    "documentation.wazuh.com", "netboxlabs.com", "thingsboard.io", "docs.prowler.com", "hub.prowler.com",
    "nvd.nist.gov", "cwe.mitre.org", "osv.dev", "docs.dependencytrack.org", "trivy.dev",
    "aquasecurity.github.io", "semgrep.dev", "securityscorecards.dev", "scorecard.dev", "cisa.gov",
    "kisa.or.kr", "law.go.kr", "pipc.go.kr", "cloud.google.com", "developers.google.com",
    "docs.greenbone.net", "greenbone.github.io", "owasp.org", "csrc.nist.gov", "cheatsheetseries.owasp.org",
    "docs.whs4-gapzer0.kro.kr",
)
INTERNAL = [
    ("ip_address", re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")),
    ("aws_account", re.compile(r"(?<!\d)\d{12}(?!\d)")),
    ("arn", re.compile(r"\barn:aws[a-z-]*:", re.IGNORECASE)),
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("internal_host", re.compile(r"\b[\w-]+\.(?:internal|local|corp|lan)\b", re.IGNORECASE)),
    ("guid", re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.IGNORECASE)),
]
PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
LIMITS = {"label": 24, "explain": 240, "step": 240, "verify": 200, "reason": 140, "why": 400, "impact": 240, "title": 80, "change": 240, "note": 240}


class PlaybookError(ValueError):
    pass


def _text(value: Any, where: str, limit: int, errors: list[str], *, placeholders: bool = True) -> None:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{where}: 빈 문장")
        return
    if len(value) > limit:
        errors.append(f"{where}: {len(value)}자 (최대 {limit})")
    for name, pattern in INTERNAL:
        if pattern.search(value):
            errors.append(f"{where}: 사내 식별자처럼 보이는 값({name})")
    for name in PLACEHOLDER.findall(value):
        if not placeholders or name not in PLACEHOLDERS:
            errors.append(f"{where}: 알 수 없는 자리표시 {{{name}}}")
    if value.count("\n") > 0 and "`" not in value:
        errors.append(f"{where}: 한 줄로 쓴다")


def _texts(values: Any, where: str, limit: int, errors: list[str], *, max_items: int = 8) -> None:
    if not isinstance(values, list) or not values:
        errors.append(f"{where}: 목록이 비었다")
        return
    if len(values) > max_items:
        errors.append(f"{where}: {len(values)}개 (최대 {max_items})")
    for index, value in enumerate(values):
        _text(value, f"{where}[{index}]", limit, errors)


def _links(values: Any, where: str, errors: list[str]) -> None:
    if values is None:
        return
    if not isinstance(values, list) or len(values) > 4:
        errors.append(f"{where}: 링크는 4개 이하 목록")
        return
    for index, link in enumerate(values):
        if not isinstance(link, dict) or set(link) != {"label", "url"}:
            errors.append(f"{where}[{index}]: label, url만 둔다")
            continue
        _text(link["label"], f"{where}[{index}].label", 60, errors, placeholders=False)
        parts = urlsplit(str(link["url"]))
        host = (parts.hostname or "").lower()
        if parts.scheme != "https" or parts.username or parts.password or not any(host == allowed or host.endswith("." + allowed) for allowed in ALLOWED_LINK_HOSTS):
            errors.append(f"{where}[{index}].url: 허용되지 않은 링크 {link['url']}")


def _public_ids(values: Any, where: str, errors: list[str]) -> None:
    if values is None:
        return
    if not isinstance(values, list) or len(values) > 6:
        errors.append(f"{where}: 공개 식별자는 6개 이하 목록")
        return
    for value in values:
        if not isinstance(value, str) or not PUBLIC_ID.match(value):
            errors.append(f"{where}: 공개 식별자 형식이 아니다: {value!r}")


def _cli_lines(steps: list[str], where: str, errors: list[str]) -> None:
    commands = [step for step in steps if isinstance(step, str) and step.strip().startswith("`") and step.strip().endswith("`")]
    if len(commands) > 1:
        errors.append(f"{where}: CLI 명령은 한 줄 이하")


def validate_causes(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if data.get("schema") != "gapzero.buddy.causes/v1":
        errors.append("causes: schema")
    causes = data.get("causes") or {}
    for cause in CAUSES:
        if cause not in causes:
            errors.append(f"causes: {cause} 없음")
    for cause, entry in causes.items():
        if cause not in CAUSES:
            errors.append(f"causes: 알 수 없는 원인 {cause}")
            continue
        _text(entry.get("label"), f"causes.{cause}.label", LIMITS["label"], errors, placeholders=False)
        _text(entry.get("explain"), f"causes.{cause}.explain", LIMITS["explain"], errors)
        _texts(entry.get("steps"), f"causes.{cause}.steps", LIMITS["step"], errors, max_items=6)
        _text(entry.get("verify"), f"causes.{cause}.verify", LIMITS["verify"], errors)
    return errors


def validate_sources(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if data.get("schema") != "gapzero.buddy.sources/v1":
        errors.append("sources: schema")
    for label, entry in (data.get("sources") or {}).items():
        where = f"sources[{label}]"
        if entry.get("fix_kind") not in FIX_KINDS:
            errors.append(f"{where}.fix_kind")
        _text(entry.get("system"), f"{where}.system", 40, errors, placeholders=False)
        _texts(entry.get("common_reasons"), f"{where}.common_reasons", LIMITS["reason"], errors, max_items=4)
        by_cause = entry.get("by_cause") or {}
        if "violation" not in by_cause and "config_missing" not in by_cause:
            errors.append(f"{where}.by_cause: violation 또는 config_missing 중 하나는 있어야 한다")
        for cause, block in by_cause.items():
            if cause not in CAUSES:
                errors.append(f"{where}.by_cause: 알 수 없는 원인 {cause}")
                continue
            _texts(block.get("steps"), f"{where}.{cause}.steps", LIMITS["step"], errors, max_items=6)
            _cli_lines(block.get("steps") or [], f"{where}.{cause}.steps", errors)
            _links(block.get("links"), f"{where}.{cause}.links", errors)
            _public_ids(block.get("public_ids"), f"{where}.{cause}.public_ids", errors)
            for key in ("settings", "permissions"):
                values = block.get(key)
                if values is not None and (not isinstance(values, list) or not all(isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_:.*/-]{2,80}", v) for v in values)):
                    errors.append(f"{where}.{cause}.{key}: 이름 목록이어야 한다")
    return errors


def validate_ledger_kinds(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if data.get("schema") != "gapzero.buddy.ledger-kinds/v1":
        errors.append("ledger_kinds: schema")
    kinds = data.get("kinds") or {}
    for kind in LEDGER_KINDS:
        if kind not in kinds:
            errors.append(f"ledger_kinds: {kind} 없음")
    for kind, entry in kinds.items():
        if kind not in LEDGER_KINDS:
            errors.append(f"ledger_kinds: 알 수 없는 종류 {kind}")
            continue
        _texts(entry.get("steps"), f"ledger_kinds.{kind}.steps", LIMITS["step"], errors, max_items=5)
        _text(entry.get("verify"), f"ledger_kinds.{kind}.verify", LIMITS["verify"], errors)
    return errors


def validate_controls(data: dict[str, Any], control_keys: set[str] | None = None) -> list[str]:
    errors: list[str] = []
    if data.get("schema") != "gapzero.buddy.controls/v1":
        errors.append("controls: schema")
    controls = data.get("controls") or {}
    if control_keys is not None:
        for key in sorted(control_keys - set(controls)):
            errors.append(f"controls: {key} 없음")
    for key, entry in controls.items():
        where = f"controls.{key}"
        if not re.fullmatch(r"[A-Z]{3}-[CEL]-[0-9]{2}", key):
            errors.append(f"{where}: 키 형식")
        _text(entry.get("why_it_matters"), f"{where}.why_it_matters", LIMITS["why"], errors)
        _texts(entry.get("common_reasons"), f"{where}.common_reasons", LIMITS["reason"], errors, max_items=4)
        if entry.get("impact") is not None:
            _text(entry["impact"], f"{where}.impact", LIMITS["impact"], errors)
        if entry.get("prerequisites") is not None:
            _texts(entry["prerequisites"], f"{where}.prerequisites", LIMITS["reason"], errors, max_items=4)
        if entry.get("never") is not None:
            _texts(entry["never"], f"{where}.never", LIMITS["reason"], errors, max_items=3)
        if entry.get("steps") is not None:
            _texts(entry["steps"], f"{where}.steps", LIMITS["step"], errors, max_items=6)
        _public_ids(entry.get("public_ids"), f"{where}.public_ids", errors)
        _links(entry.get("links"), f"{where}.links", errors)
    return errors


def validate_fix_locations(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if data.get("schema") != "gapzero.buddy.fix-locations-seed/v1":
        errors.append("fix_locations: schema")
    repo = data.get("repo") or {}
    if not re.fullmatch(r"[0-9a-f]{40}", str(repo.get("commit", ""))):
        errors.append("fix_locations.repo.commit: 40자리 커밋 SHA")
    seen: set[str] = set()
    for index, entry in enumerate(data.get("locations") or []):
        where = f"fix_locations[{index}]"
        key = entry.get("key")
        if not isinstance(key, str) or not re.fullmatch(r"[a-z0-9][a-z0-9.-]{2,80}", key) or key in seen:
            errors.append(f"{where}.key")
        seen.add(str(key))
        if not re.fullmatch(r"[A-Z]{3}-[CEL]-[0-9]{2}", str(entry.get("control_key", ""))):
            errors.append(f"{where}.control_key")
        if entry.get("kind") not in FIX_KINDS:
            errors.append(f"{where}.kind")
        if entry.get("confidence") not in ("confirmed", "inferred"):
            errors.append(f"{where}.confidence")
        match = entry.get("match") or {}
        if set(match) - {"source", "cause", "rule_id"} or (match.get("cause") and match["cause"] not in CAUSES):
            errors.append(f"{where}.match")
        _text(entry.get("title"), f"{where}.title", LIMITS["title"], errors, placeholders=False)
        _text(entry.get("change"), f"{where}.change", LIMITS["change"], errors, placeholders=False)
        if entry.get("route") is not None:
            _text(entry["route"], f"{where}.route", 160, errors, placeholders=False)
        if entry.get("note") is not None:
            _text(entry["note"], f"{where}.note", LIMITS["note"], errors, placeholders=False)
        pointer = entry.get("pointer") or {}
        kind = pointer.get("type")
        allowed = {
            "repo": {"type", "path", "class", "construct", "property"},
            "drive": {"type", "file", "tab", "columns"},
            "external": {"type", "system", "screen", "item"},
            "grc_setting": {"type", "store", "keys"},
        }.get(kind)
        if allowed is None or set(pointer) - allowed:
            errors.append(f"{where}.pointer")
        elif kind == "repo" and not re.fullmatch(r"[\w./-]{1,200}", str(pointer.get("path", ""))):
            errors.append(f"{where}.pointer.path")
        elif kind == "grc_setting" and not (isinstance(pointer.get("keys"), list) and pointer["keys"]):
            errors.append(f"{where}.pointer.keys")
        if entry.get("asset") is not None and not re.fullmatch(r"A-[0-9]{2}", str(entry["asset"])):
            errors.append(f"{where}.asset")
    return errors


def load(name: str) -> dict[str, Any]:
    return json.loads((PLAYBOOK_DIR / name).read_text(encoding="utf-8"))


def validate_all(control_keys: set[str] | None = None) -> list[str]:
    errors: list[str] = []
    checks = (
        ("causes.json", validate_causes), ("sources.json", validate_sources),
        ("ledger_kinds.json", validate_ledger_kinds), ("fix_locations_seed.json", validate_fix_locations),
    )
    for name, check in checks:
        path = PLAYBOOK_DIR / name
        if not path.exists():
            errors.append(f"{name}: 파일 없음")
            continue
        errors += check(load(name))
    path = PLAYBOOK_DIR / "controls.json"
    if not path.exists():
        errors.append("controls.json: 파일 없음")
    else:
        errors += validate_controls(load("controls.json"), control_keys)
    return errors


if __name__ == "__main__":
    problems = validate_all()
    for problem in problems:
        print(problem)
    print(f"{len(problems)} problem(s)")
    sys.exit(1 if problems else 0)
