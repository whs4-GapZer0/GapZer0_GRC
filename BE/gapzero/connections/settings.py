"""Reading and changing connection settings without ever handing a secret back.

- ``read_state`` reads the two Secrets Manager objects once per request.
- ``field_state`` says, for one key, where its value comes from: an environment
  variable (wins, cannot be changed on screen), the secret, a built-in default, or
  nothing. Plain values are returned only to connection admins; secrets only as
  "설정됨" with a short hint.
- ``system_version`` is an opaque fingerprint of one card's values. A save must
  name the version it was based on, so two admins cannot overwrite each other.
- ``normalize`` turns what a person typed (a role ARN or just the account ID, a
  Drive folder link, one item per line) into what the collectors read, and rejects
  values the collectors would reject anyway, in plain words.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from dataclasses import dataclass
from typing import Any, Mapping

from gapzero.errors import ApiProblem

from . import catalog
from .catalog import Field, System
from .store import NAMES, SecretStore

DRIVE_FOLDER = re.compile(r"(?:/folders/|[?&]id=)([A-Za-z0-9_-]{10,200})")
GUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
MAX_VALUE = 64_000
# Bounds the collectors enforce, so a value they would refuse (or crash on) is refused here in plain words:
# key -> (minimum, maximum, whole numbers only).
NUMBER_RULES: dict[str, tuple[float, float, bool]] = {
    "CONTINUITY_RPO_HOURS": (0.1, 8760, False), "PHYSICAL_DOOR_TELEMETRY_MAX_AGE_MINUTES": (0.1, 1440, False),
    "DEPENDENCY_TRACK_MAX_ANALYSIS_AGE_DAYS": (1, 90, False), "DEPENDENCY_TRACK_MAX_BOM_AGE_DAYS": (1, 365, False),
    "DEPENDENCY_TRACK_MIN_COVERAGE": (0.5, 1.0, False), "SCORECARD_MIN_SCORE": (0, 10, False),
    "GREENBONE_REPORT_MAX_AGE_DAYS": (1, 365, True), "IEM_C01_MIN_ALERT_LEVEL": (0, 16, True),
    "IEM_C04_MAX_LOG_AGE_MINUTES": (1, 1440, True), "IEM_C04_REJECT_FLOW_THRESHOLD": (0, 500_000, True),
    "IEM_C06_MIN_RULE_LEVEL": (1, 16, True), "IEM_C07_MAX_EVENT_AGE_HOURS": (1, 168, True),
    "PROWLER_REPORT_MAX_AGE_HOURS": (1, 168, True), "S3_EXPORT_MAX_AGE_HOURS": (1, 168, True),
    "TRIVY_SECRET_REPORT_MAX_AGE_HOURS": (1, 744, True), "TVM_C01_TRIVY_MAX_AGE_HOURS": (1, 336, True),
}
NUMBER = re.compile(r"^[0-9]{1,9}(\.[0-9]{1,6})?$")
SINGLE_LINE = {"text", "url", "secret", "number"}
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
MULTILINE_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# The collectors refuse longer lists (live.py); refuse them here too, in plain words.
LIST_LIMITS = {"IEM_C01_CONSOLE_LOGIN_REGIONS": 20, "IEM_C01_IDENTITY_CENTER_REGIONS": 20, "IEM_C04_AWS_FLOW_LOG_GROUPS": 50,
               "IAM_C02_CA_APPROVED_EXCLUSIONS": 20}


@dataclass
class State:
    secrets: dict[str, dict[str, str]]
    versions: dict[str, str | None]
    available: dict[str, bool]
    environ: Mapping[str, str]

    def store_for(self, field: Field) -> str:
        """Where this deployment keeps ``field``: a node-owned secret when it exists, else the shared one."""
        return field.store if field.store == "wazuh" or self.available.get(field.store) else "security"

    def secret_value(self, field: Field) -> str:
        return self.secrets.get(self.store_for(field), {}).get(field.key, "").strip()

    def env_value(self, field: Field) -> str:
        return str(self.environ.get(field.key, "") or "").strip()

    def effective(self, field: Field) -> tuple[str, str]:
        """(value, source) with the collectors' own precedence: environment, then secret, then default."""
        env = self.env_value(field)
        if env:
            return env, "env"
        if field.deployment:
            return "", "unset"
        secret = self.secret_value(field)
        if secret:
            return secret, "secret"
        if field.default:
            return field.default, "default"
        return "", "unset"

    def values(self, system: System) -> dict[str, str]:
        return {item.key: self.effective(item)[0] for item in system.fields if self.effective(item)[0]}


def read_state(store: SecretStore, environ: Mapping[str, str] | None = None) -> State:
    environ = os.environ if environ is None else environ
    secrets, versions, available = {}, {}, {}
    for name in NAMES:
        available[name] = store.available(name)
        secrets[name], versions[name] = store.read(name) if available[name] else ({}, None)
    return State(secrets, versions, available, environ)


def hint(value: str) -> str:
    return f"…{value[-4:]}" if len(value) >= 12 else ""


def field_state(field: Field, state: State, *, reveal: bool) -> dict[str, Any]:
    value, source = state.effective(field)
    out: dict[str, Any] = {
        "key": field.key, "label": field.label, "help": field.help, "kind": field.kind, "required": field.required,
        "advanced": field.advanced, "default": field.default, "example": field.example, "discover": field.discover,
        "one_of": field.one_of, "deployment": field.deployment, "group": field.group, "source": source,
        "configured": bool(value) and source != "default", "editable": not field.deployment and field.kind != "generated" and source != "env",
        "value": None, "hint": "",
    }
    if field.secret:
        out["hint"] = hint(value) if reveal and value else ""
    elif reveal:
        out["value"] = value if source != "default" else ""
    return out


def _satisfied(system: System, state: State) -> tuple[list[Field], list[Field]]:
    """Required fields (and one-of groups) that are set, and those that are missing."""
    present, missing = [], []
    groups: dict[str, list[Field]] = {}
    for item in system.fields:
        if item.deployment or item.kind == "generated":
            continue
        if item.one_of:
            groups.setdefault(item.one_of, []).append(item)
        elif item.required:
            (present if state.effective(item)[1] in {"env", "secret"} else missing).append(item)
    for members in groups.values():
        chosen = [item for item in members if state.effective(item)[1] in {"env", "secret"}]
        (present if chosen else missing).append(chosen[0] if chosen else members[0])
    return present, missing


def status(system: System, state: State) -> dict[str, Any]:
    present, missing = _satisfied(system, state)
    env = [item.key for item in system.fields if state.effective(item)[1] == "env" and not item.deployment]
    if not missing:
        code, label = "connected", "연결됨"
        if system.id == "aws" and not state.effective(system.fields[0])[0]:
            label = "연결됨(같은 계정)"
    elif present:
        code, label = "partial", "일부만 연결됨"
    else:
        code, label = "missing", "연결 안 됨"
    return {"code": code, "label": label, "missing": [item.label for item in missing], "env_overrides": env}


def system_version(system: System, state: State, key: bytes = b"") -> str:
    """Opaque fingerprint of one card's values. Keyed with the server's session key, so the version
    everyone can read cannot be used to test guesses of a secret."""
    digest = hmac.new(key or b"gapzero-connections", digestmod=hashlib.sha256)
    for item in system.fields:
        value, source = state.effective(item)
        digest.update(f"{item.key}\0{source}\0{hashlib.sha256(value.encode()).hexdigest()}\n".encode())
    return digest.hexdigest()[:24]


def _list(raw: str) -> list[str]:
    text = raw.strip()
    if text.startswith("["):
        try:
            parsed = json.loads(text)
        except ValueError:
            raise ApiProblem(422, "CONNECTION_INVALID_VALUE", "목록 형식이 올바르지 않아요. 한 줄에 하나씩 적어도 돼요.") from None
        if not isinstance(parsed, list) or any(not isinstance(item, str) for item in parsed):
            raise ApiProblem(422, "CONNECTION_INVALID_VALUE", "목록에는 글자만 넣을 수 있어요.")
        items = parsed
    else:
        items = re.split(r"[\n,]", text)
    return list(dict.fromkeys(item.strip() for item in items if item.strip()))


def normalize(field: Field, raw: Any) -> str:
    """What the collectors should read for this field, or 422 with a plain reason. Empty means clear."""
    if raw is None:
        return ""
    if not isinstance(raw, str) or len(raw) > MAX_VALUE:
        raise ApiProblem(422, "CONNECTION_INVALID_VALUE", f"{field.label} 값이 너무 길거나 글자가 아니에요.")
    value = raw.strip()
    if not value:
        return ""
    if (CONTROL if field.kind in SINGLE_LINE else MULTILINE_CONTROL).search(value):
        # A line break inside a token would break the request header (and could be logged with it).
        raise ApiProblem(422, "CONNECTION_INVALID_VALUE", f"{field.label}에 줄바꿈이나 보이지 않는 글자가 들어 있어요. 값을 다시 복사해 넣어 주세요.")
    if field.key == "AWS_TARGET_ROLE_ARN":
        arn = catalog.role_arn_for(value)
        if not arn:
            raise ApiProblem(422, "CONNECTION_INVALID_VALUE", "역할 ARN(arn:aws:iam::…:role/…)이나 12자리 계정 ID를 넣어 주세요.")
        return arn
    if field.key == "GOOGLE_DRIVE_EVIDENCE_FOLDER_ID":
        match = DRIVE_FOLDER.search(value)
        value = match.group(1) if match else value
    if field.kind == "list":
        items = _list(value)
        limit = LIST_LIMITS.get(field.key, 200)
        if len(items) > limit:
            raise ApiProblem(422, "CONNECTION_INVALID_VALUE", f"{field.label}은 {limit}개까지 넣을 수 있어요.")
        return json.dumps(items, ensure_ascii=False) if items else ""
    if field.kind == "csv":
        return ",".join(_list(value))
    if field.kind == "number":
        low, high, whole = NUMBER_RULES.get(field.key, (0, 1_000_000, False))
        shape = f"{low:g}~{high:g} 사이의 {'정수' if whole else '숫자'}"
        if not NUMBER.match(value) or (whole and "." in value) or not low <= float(value) <= high:
            raise ApiProblem(422, "CONNECTION_INVALID_VALUE", f"{field.label}에는 {shape}를 넣어 주세요.")
        return value
    if field.kind == "json":
        try:
            return json.dumps(json.loads(value), ensure_ascii=False, separators=(",", ":"))
        except ValueError:
            raise ApiProblem(422, "CONNECTION_INVALID_VALUE", f"{field.label}은 JSON 형식이어야 해요.") from None
    if field.kind == "pem":
        if "-----BEGIN CERTIFICATE-----" not in value:
            raise ApiProblem(422, "CONNECTION_INVALID_VALUE", f"{field.label}에는 -----BEGIN CERTIFICATE-----로 시작하는 PEM을 붙여 넣어 주세요.")
        return value
    if field.secret and field.key.endswith("CLIENT_SECRET") and GUID.match(value):
        raise ApiProblem(422, "CONNECTION_SECRET_ID_NOT_VALUE", "비밀값의 'ID'를 넣은 것 같아요. Azure에서 만든 직후 보이는 '값'을 넣어 주세요.")
    if field.pattern and not re.match(field.pattern, value):
        reason = "https://로 시작하는 주소" if field.kind == "url" else (field.example and f"예: {field.example}") or "알맞은 형식"
        raise ApiProblem(422, "CONNECTION_INVALID_VALUE", f"{field.label} 형식이 맞지 않아요. {reason}로 넣어 주세요.")
    return value


@dataclass
class Change:
    writes: dict[str, dict[str, str]]
    changed: list[str]
    cleared: list[str]
    secret_keys: list[str]
    hints: dict[str, str]


def plan_change(system: System, state: State, values: Mapping[str, Any], secrets: Mapping[str, Any], clear: list[str],
                *, external_id: str | None = None) -> Change:
    """Validate a save and compute the new contents of the secret objects it touches."""
    editable = {item.key: item for item in system.editable}
    unknown = (set(values) | set(secrets) | set(clear)) - set(editable)
    if unknown:
        raise ApiProblem(422, "CONNECTION_UNKNOWN_FIELD", "이 연결에서 바꿀 수 없는 항목이 있어요: " + ", ".join(sorted(unknown)[:5]))
    updates: dict[str, str] = {}
    secret_keys: list[str] = []
    for key, raw in values.items():
        if editable[key].secret:
            raise ApiProblem(422, "CONNECTION_SECRET_IN_VALUES", "비밀값은 비밀값 칸으로만 보낼 수 있어요.")
        updates[key] = normalize(editable[key], raw)
    for key, raw in secrets.items():
        if not editable[key].secret:
            raise ApiProblem(422, "CONNECTION_NOT_SECRET", f"{editable[key].label}은 비밀값이 아니에요.")
        value = normalize(editable[key], raw)
        if value:
            updates[key] = value
            secret_keys.append(key)
    for key in clear:
        updates[key] = ""
    for key in updates:
        if state.env_value(editable[key]):
            raise ApiProblem(409, "CONNECTION_ENV_OVERRIDE",
                             f"{editable[key].label}은 환경변수로 정해져 있어 화면에서 바꿀 수 없어요. 운영 담당자에게 알려 주세요.")
    if system.id == "aws" and "AWS_TARGET_ROLE_ARN" in updates:
        # The role and its confirmation value travel together. A role made from the one-click link
        # (GapZer0Collector) expects GapZer0's External ID; a role someone made by hand earlier keeps
        # the value already stored for it, and falls back to GapZer0's when none was stored.
        role = updates["AWS_TARGET_ROLE_ARN"]
        stored = state.secrets.get("security", {}).get("AWS_TARGET_ROLE_EXTERNAL_ID", "")
        if not role:
            updates["AWS_TARGET_ROLE_EXTERNAL_ID"] = ""
        elif role.endswith(f":role/{catalog.ROLE_NAME}") or not stored:
            updates["AWS_TARGET_ROLE_EXTERNAL_ID"] = external_id or ""
    writes: dict[str, dict[str, str]] = {}
    changed, cleared = [], []
    for key, value in updates.items():
        item = editable.get(key) or system.field(key)
        target = state.store_for(item)
        current = dict(writes.get(target) or state.secrets.get(target, {}))
        before = current.get(key, "")
        if value:
            current[key] = value
        else:
            current.pop(key, None)
        if before != value:
            writes[target] = current
            (changed if value else cleared).append(key)
    for name in writes:
        if not state.available.get(name):
            raise ApiProblem(503, "CONNECTION_STORE_UNAVAILABLE", "커넥터 설정을 저장할 비밀 저장소가 이 배포에 없어요. 운영 담당자에게 알려 주세요.")
    return Change(writes, changed, cleared, [key for key in secret_keys if key in changed],
                  {key: hint(updates[key]) for key in secret_keys if key in changed and hint(updates[key])})
