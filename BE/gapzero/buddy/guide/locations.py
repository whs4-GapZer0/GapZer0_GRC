"""The organization's fix-location map: where each control is fixed.

Defaults are reviewed content (``playbooks/fix_locations_seed.json``) and apply
to every instance. An instance's control owner can override a default, add a
location or retire one for that instance; each save appends a version to
``buddy.fix_location_versions`` (0044), so nothing is overwritten. Pointers are
internal (paths, ledger names, console screens): they are shown in GapZer0 and
never sent outside or to a model.
"""
from __future__ import annotations

import re
import secrets
from typing import Any

from gapzero.errors import ApiProblem

from . import playbooks
from .playbook_schema import CAUSES, FIX_KINDS

KIND_LABELS = {
    "iac": "인프라 코드", "app_ci": "앱·CI 설정", "repo_governance": "저장소 거버넌스", "ledger": "관리대장·문서",
    "external": "외부 시스템 설정", "grc_setting": "GapZer0 연동 설정", "procedure": "업무 절차",
}
POINTER_FIELDS: dict[str, dict[str, int]] = {
    "repo": {"path": 200, "class": 80, "construct": 120, "property": 80},
    "drive": {"file": 120, "tab": 80},
    "external": {"system": 60, "screen": 160, "item": 160},
    "grc_setting": {"store": 60},
}
KEY = re.compile(r"^[a-z0-9][a-z0-9.-]{2,80}$")
SETTING = re.compile(r"^[A-Z][A-Z0-9_]{1,79}$")


def _clean_text(value: Any, field: str, limit: int, *, required: bool = True) -> str | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ApiProblem(422, "BUDDY_LOCATION_INVALID", f"{field}을(를) 채워 주세요.")
        return None
    if not isinstance(value, str) or len(value.strip()) > limit or "\n" in value:
        raise ApiProblem(422, "BUDDY_LOCATION_INVALID", f"{field}은(는) {limit}자 이하 한 줄로 적어 주세요.")
    return value.strip()


def clean_pointer(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("type") not in POINTER_FIELDS:
        raise ApiProblem(422, "BUDDY_LOCATION_INVALID", "위치 종류(코드·대장·외부 시스템·연동 설정)를 골라 주세요.")
    kind = value["type"]
    allowed = set(POINTER_FIELDS[kind]) | {"type"} | ({"columns"} if kind == "drive" else set()) | ({"keys"} if kind == "grc_setting" else set())
    if set(value) - allowed:
        raise ApiProblem(422, "BUDDY_LOCATION_INVALID", "위치에 알 수 없는 항목이 있어요.")
    pointer: dict[str, Any] = {"type": kind}
    for field, limit in POINTER_FIELDS[kind].items():
        cleaned = _clean_text(value.get(field), field, limit, required=field in {"path", "file", "system", "store"})
        if cleaned:
            pointer[field] = cleaned
    if kind == "drive" and value.get("columns") is not None:
        columns = value["columns"]
        if not isinstance(columns, list) or len(columns) > 8 or not all(isinstance(c, str) and 0 < len(c.strip()) <= 60 for c in columns):
            raise ApiProblem(422, "BUDDY_LOCATION_INVALID", "열 이름은 8개까지, 각각 60자 이하로 적어 주세요.")
        pointer["columns"] = [c.strip() for c in columns]
    if kind == "grc_setting":
        keys = value.get("keys")
        if not isinstance(keys, list) or not keys or len(keys) > 12 or not all(isinstance(k, str) and SETTING.match(k) for k in keys):
            raise ApiProblem(422, "BUDDY_LOCATION_INVALID", "설정 이름을 대문자와 밑줄(예: NETBOX_API_URL)로 적어 주세요.")
        pointer["keys"] = list(keys)
    if kind == "repo" and (".." in pointer["path"] or pointer["path"].startswith("/")):
        raise ApiProblem(422, "BUDDY_LOCATION_INVALID", "저장소 경로는 저장소 안의 상대 경로로 적어 주세요.")
    return pointer


def clean_fields(body: dict[str, Any]) -> dict[str, Any]:
    if body.get("kind") not in FIX_KINDS:
        raise ApiProblem(422, "BUDDY_LOCATION_INVALID", "고칠 곳의 종류를 골라 주세요.")
    match = body.get("match") or {}
    if not isinstance(match, dict) or set(match) - {"source", "cause", "rule_id"} or \
            (match.get("cause") is not None and match["cause"] not in CAUSES) or \
            any(not isinstance(v, str) or len(v) > 200 for v in match.values()):
        raise ApiProblem(422, "BUDDY_LOCATION_INVALID", "연결 조건(원천·원인·규칙)을 확인해 주세요.")
    asset = body.get("asset")
    if asset is not None and (not isinstance(asset, str) or not re.fullmatch(r"A-[0-9]{2}", asset)):
        raise ApiProblem(422, "BUDDY_LOCATION_INVALID", "자산 ID는 A-01 형식으로 적어 주세요.")
    return {
        "kind": body["kind"], "match": match, "pointer": clean_pointer(body.get("pointer")),
        "title": _clean_text(body.get("title"), "이름", 80), "change": _clean_text(body.get("change"), "바꿀 내용", 240),
        "route": _clean_text(body.get("route"), "변경 경로", 160, required=False),
        "note": _clean_text(body.get("note"), "메모", 240, required=False), "asset": asset,
    }


def _defaults(control_key: str) -> list[dict[str, Any]]:
    seed = playbooks.seed()
    repo = seed.get("repo") or {}
    out = []
    for entry in seed.get("locations") or []:
        if entry.get("control_key") != control_key:
            continue
        out.append({
            "location_key": entry["key"], "control_key": control_key, "match": entry.get("match") or {},
            "kind": entry["kind"], "title": entry["title"], "pointer": entry["pointer"], "change": entry["change"],
            "route": entry.get("route"), "asset": entry.get("asset"), "note": entry.get("note"),
            "confidence": entry.get("confidence", "inferred"), "origin": "default", "version": 0,
            "repo": repo if entry["pointer"].get("type") == "repo" else None, "updated_by": None, "updated_at": None,
        })
    return out


def _latest_rows(connection: Any, instance_id: str, control_key: str) -> dict[str, dict[str, Any]]:
    rows = connection.execute(
        """SELECT DISTINCT ON (v.location_key) v.*, u.display_name AS updated_by_name
           FROM buddy.fix_location_versions v LEFT JOIN iam.users u ON u.id = v.created_by
           WHERE v.instance_id = %s AND v.control_key = %s
           ORDER BY v.location_key, v.version DESC""",
        (instance_id, control_key),
    ).fetchall()
    return {row["location_key"]: dict(row) for row in rows}


def list_for_defaults(control_key: str) -> list[dict[str, Any]]:
    out = _defaults(control_key)
    for item in out:
        item["kind_label"] = KIND_LABELS.get(item["kind"], item["kind"])
    return out


def list_for(connection: Any, instance_id: str, control_key: str) -> list[dict[str, Any]]:
    """Active locations for this instance: defaults, overridden or retired per instance, plus additions."""

    latest = _latest_rows(connection, instance_id, control_key)
    seed_repo = (playbooks.seed().get("repo") or {})
    merged: list[dict[str, Any]] = []
    for default in _defaults(control_key):
        row = latest.pop(default["location_key"], None)
        merged.append(default if row is None else _from_row(row, default.get("confidence"), seed_repo))
    merged += [_from_row(row, "user", seed_repo) for row in latest.values()]
    for item in merged:
        item["kind_label"] = KIND_LABELS.get(item["kind"], item["kind"])
    return [item for item in merged if item.get("status", "active") == "active"]


def _from_row(row: dict[str, Any], confidence: str | None, seed_repo: dict[str, Any]) -> dict[str, Any]:
    return {
        "location_key": row["location_key"], "control_key": row["control_key"], "match": row["match"] or {},
        "kind": row["kind"], "title": row["title"], "pointer": row["pointer"], "change": row["change"],
        "route": row["route"], "asset": row["asset"], "note": row["note"], "status": row["status"],
        "confidence": "user" if confidence in (None, "user") or row["location_key"].startswith("user.") else confidence,
        "origin": "instance", "version": row["version"],
        "repo": seed_repo if (row["pointer"] or {}).get("type") == "repo" and seed_repo else None,
        "updated_by": row.get("updated_by_name"), "updated_at": row["created_at"].isoformat() if row.get("created_at") else None,
    }


def save(connection: Any, *, instance_id: str, control_key: str, actor_id: str, location_key: str | None,
         base_version: int, body: dict[str, Any], status: str = "active") -> dict[str, Any]:
    """Append one version for this instance. ``base_version`` must be the version the editor saw."""

    defaults = {item["location_key"]: item for item in _defaults(control_key)}
    if location_key is None:
        if status != "active":
            raise ApiProblem(422, "BUDDY_LOCATION_INVALID", "새 위치는 추가만 할 수 있어요.")
        location_key = f"user.{secrets.token_hex(5)}"
    elif not KEY.match(location_key):
        raise ApiProblem(404, "BUDDY_LOCATION_NOT_FOUND", "고칠 곳을 찾지 못했어요.")
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"buddy-fix-location:{instance_id}:{location_key}",))
    row = connection.execute(
        """SELECT version, control_key FROM buddy.fix_location_versions
           WHERE location_key = %s AND instance_id = %s ORDER BY version DESC LIMIT 1""",
        (location_key, instance_id),
    ).fetchone()
    if row is None and location_key not in defaults and not location_key.startswith("user."):
        raise ApiProblem(404, "BUDDY_LOCATION_NOT_FOUND", "고칠 곳을 찾지 못했어요.")
    if row is not None and row["control_key"] != control_key:
        raise ApiProblem(404, "BUDDY_LOCATION_NOT_FOUND", "고칠 곳을 찾지 못했어요.")
    current = row["version"] if row else 0
    if base_version != current:
        raise ApiProblem(409, "BUDDY_LOCATION_CONFLICT", "그사이 다른 사람이 이 위치를 바꿨어요. 새로 불러와서 다시 고쳐 주세요.")
    if status == "retired" and row is None and location_key not in defaults:
        raise ApiProblem(404, "BUDDY_LOCATION_NOT_FOUND", "고칠 곳을 찾지 못했어요.")
    if status == "retired":
        source = defaults.get(location_key) if row is None else dict(connection.execute(
            """SELECT * FROM buddy.fix_location_versions WHERE location_key=%s AND instance_id=%s AND version=%s""",
            (location_key, instance_id, current)).fetchone())
        fields = {key: source[key] for key in ("kind", "match", "pointer", "title", "change", "route", "note", "asset")}
    else:
        fields = clean_fields(body)
    commit = (playbooks.seed().get("repo") or {}).get("commit") if fields["pointer"].get("type") == "repo" else None
    connection.execute(
        """INSERT INTO buddy.fix_location_versions
               (location_key, instance_id, version, control_key, match, kind, title, pointer, change, route, asset, note,
                status, based_on, created_by)
           VALUES (%s, %s, %s, %s, %s::jsonb, %s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s, %s)""",
        (location_key, instance_id, current + 1, control_key, _json(fields["match"]), fields["kind"], fields["title"],
         _json(fields["pointer"]), fields["change"], fields["route"], fields["asset"], fields["note"], status, commit, actor_id),
    )
    return {"location_key": location_key, "version": current + 1, "status": status}


def _json(value: Any) -> str:
    import json

    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def matches(location: dict[str, Any], *, source: str | None = None, cause: str | None = None, rule_id: str | None = None) -> bool:
    """A location applies to a problem when every condition it names matches."""

    match = location.get("match") or {}
    if match.get("source") and match["source"] != source:
        return False
    if match.get("cause") and match["cause"] != cause:
        return False
    if match.get("rule_id") and match["rule_id"] != rule_id:
        return False
    return True
