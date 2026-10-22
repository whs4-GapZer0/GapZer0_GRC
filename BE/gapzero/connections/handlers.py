"""HTTP handlers for 연동 설정.

- Everyone signed in sees which connections work and what is missing, never a value.
- Connection admins (``GAPZERO_CONNECTION_ADMINS``: emails or SAML subjects, comma-separated)
  see plain values and secret hints, test, discover and save.
- A save names the version it was based on; two admins cannot overwrite each other.
  It merges only the changed keys into the Secrets Manager JSON the collectors already
  read, so the next collection uses them. History keeps keys and hints, never values.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
from datetime import datetime, timezone
from functools import wraps
from typing import Any, Callable, Mapping
from uuid import UUID

import psycopg
from flask import Response, current_app, g, jsonify, request

from gapzero import db
from gapzero.auth import current_user
from gapzero.errors import ApiProblem

from . import aws_role, catalog, probes
from .catalog import System
from .http import Client
from .settings import State, field_state, plan_change, read_state, status, system_version, normalize
from .store import AwsSecretStore, SecretStore

LOCK = 730046
SAVE_OPERATION = "connections.save"
SYSTEM_ID = re.compile(r"^[a-z_]{2,40}$")
_PROCESS_KEY = secrets.token_bytes(32)


def _db_errors(handler: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(handler)
    def run(*args: Any, **kwargs: Any) -> Any:
        try:
            return handler(*args, **kwargs)
        except psycopg.Error as error:
            current_app.logger.warning("connection settings database unavailable (%s)", type(error).__name__)
            raise ApiProblem(503, "CONNECTION_DATA_UNAVAILABLE", "운영 DB를 읽지 못했어요. 잠시 뒤 다시 열어 주세요.") from None
    return run


# -- components (tests and the local demo replace them through app.config) ----------------------------------------
def _store() -> SecretStore:
    return current_app.config.get("CONNECTION_SECRET_STORE") or AwsSecretStore(_environ())


def _environ() -> Mapping[str, str]:
    configured = current_app.config.get("CONNECTION_ENVIRON")
    return configured if configured is not None else os.environ


def _admins() -> frozenset[str]:
    raw = current_app.config.get("CONNECTION_ADMINS") or ""
    items = raw if isinstance(raw, (set, frozenset, list, tuple)) else re.split(r"[,\n]", str(raw))
    return frozenset(str(item).strip().casefold() for item in items if str(item).strip())


def is_admin() -> bool:
    actor = g.get("actor")
    if actor is None:
        return False
    names = {str(getattr(actor, "email", "") or "").casefold(), str(getattr(actor, "subject", "") or "").casefold()} - {""}
    return bool(names & _admins())


def _require_admin() -> None:
    if not is_admin():
        raise ApiProblem(403, "CONNECTION_ADMIN_REQUIRED",
                         "연동 설정은 연동 관리자만 바꾸거나 시험할 수 있어요. 관리자는 배포 설정(GAPZERO_CONNECTION_ADMINS)에 적혀 있어요.")


def _system(system_id: str) -> System:
    system = catalog.get(system_id) if SYSTEM_ID.match(system_id or "") else None
    if system is None:
        raise ApiProblem(404, "CONNECTION_NOT_FOUND", "그런 연결은 없어요.")
    return system


def _body(allowed: set[str], required: set[str] = frozenset()) -> dict[str, Any]:
    body = request.get_json(silent=True)
    if body is None and not required and not request.content_length:
        body = {}
    if not isinstance(body, dict) or set(body) - allowed or not required <= set(body) or request.args:
        raise ApiProblem(422, "CONNECTION_INVALID_REQUEST", "요청 형식을 확인해 주세요.")
    for key in ("values", "secrets"):
        if key in body and (not isinstance(body[key], dict) or any(not isinstance(value, (str, type(None))) for value in body[key].values())):
            raise ApiProblem(422, "CONNECTION_INVALID_REQUEST", "값은 글자로 보내 주세요.")
    if "clear" in body and (not isinstance(body["clear"], list) or any(not isinstance(item, str) for item in body["clear"]) or len(body["clear"]) > 40):
        raise ApiProblem(422, "CONNECTION_INVALID_REQUEST", "지울 항목 목록을 확인해 주세요.")
    return body


def _no_store(response: Response) -> Response:
    response.headers["Cache-Control"] = "no-store"
    return response


def _region() -> str:
    return str(_environ().get("AWS_REGION", "") or "").strip()


def _aws_factory() -> Callable[..., Any] | None:
    return current_app.config.get("CONNECTION_AWS_FACTORY")


def _sts() -> Callable[[], Any] | None:
    region = _region()
    if not region:
        return None
    factory = _aws_factory() or probes._runtime_factory
    return lambda: factory("sts", region)


# -- views ------------------------------------------------------------------------------------------------------
def _when(value: Any) -> str | None:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z") if isinstance(value, datetime) else None


def _latest(connection: Any) -> dict[tuple[str, str], dict[str, Any]]:
    rows = connection.execute(
        """SELECT DISTINCT ON (e.system, e.action) e.system, e.action, e.outcome, e.created_at, u.display_name
           FROM connections.setting_events e JOIN iam.users u ON u.id = e.actor_id
           ORDER BY e.system, e.action, e.created_at DESC, e.id DESC""").fetchall()
    return {(row["system"], row["action"]): {"outcome": row["outcome"], "at": _when(row["created_at"]), "actor": row["display_name"]}
            for row in rows}


def _card(system: System, state: State, latest: Mapping[tuple[str, str], dict[str, Any]]) -> dict[str, Any]:
    controls = catalog.control_map().get(system.id, ())
    return {
        "id": system.id, "name": system.name, "technical": system.technical, "summary": system.summary, "order": system.order,
        "needs": list(system.needs), "status": status(system, state), "controls": list(controls), "control_count": len(controls),
        "last_test": latest.get((system.id, "test")), "last_save": latest.get((system.id, "save")),
    }


def _summary(cards: list[dict[str, Any]]) -> dict[str, Any]:
    connected = {card["id"] for card in cards if card["status"]["code"] == "connected"}
    needs = catalog.control_systems()
    ready = [control for control, systems in needs.items() if set(systems) <= connected]
    best: tuple[int, int, str] | None = None
    for card in sorted(cards, key=lambda item: item["order"]):
        if card["id"] in connected or not set(card["needs"]) <= connected:
            continue
        gain = sum(1 for control, systems in needs.items() if control not in ready and set(systems) <= connected | {card["id"]})
        if best is None or gain > best[0]:
            best = (gain, card["order"], card["id"])
    return {
        "controls_total": len(catalog.all_controls()), "controls_ready": len(ready),
        "connected": len(connected), "partial": sum(1 for card in cards if card["status"]["code"] == "partial"),
        "missing": sum(1 for card in cards if card["status"]["code"] == "missing"), "total": len(cards),
        "next": {"system": best[2], "gain": best[0]} if best else None,
    }


def _store_view(store: SecretStore, state: State) -> dict[str, Any]:
    return {"label": store.label, "available": dict(state.available), "writable": store.writable()}


def _titles(connection: Any, keys: list[str]) -> dict[str, str]:
    if not keys:
        return {}
    rows = connection.execute(
        """SELECT DISTINCT ON (control_key) control_key, title FROM catalog.common_controls
           WHERE control_key = ANY(%s) ORDER BY control_key, id DESC""", (keys,)).fetchall()
    return {row["control_key"]: row["title"] for row in rows}


def _history(connection: Any, system: System, *, reveal: bool, limit: int = 20) -> list[dict[str, Any]]:
    rows = connection.execute(
        """SELECT e.id, e.action, e.outcome, e.changed_keys, e.cleared_keys, e.secret_keys, e.hints, e.targets, e.created_at, u.display_name
           FROM connections.setting_events e JOIN iam.users u ON u.id = e.actor_id
           WHERE e.system = %s ORDER BY e.created_at DESC, e.id DESC LIMIT %s""", (system.id, limit)).fetchall()

    def label(key: str) -> str:
        item = system.field(key)
        return item.label if item else key

    out = []
    for row in rows:
        hints = row["hints"] if isinstance(row["hints"], dict) else json.loads(row["hints"] or "{}")
        out.append({
            "id": str(row["id"]), "action": row["action"], "outcome": row["outcome"], "at": _when(row["created_at"]),
            "actor": row["display_name"], "changed": [label(key) for key in row["changed_keys"]],
            "cleared": [label(key) for key in row["cleared_keys"]], "secrets": [label(key) for key in row["secret_keys"]],
            "hints": {label(key): value for key, value in hints.items()} if reveal else {},
            "targets": list(row["targets"]) if reveal else [],
        })
    return out


def _detail(connection: Any, system: System, state: State, store: SecretStore, caller_id: str, admin: bool) -> dict[str, Any]:
    latest = _latest(connection)
    controls = list(catalog.control_map().get(system.id, ()))
    titles = _titles(connection, controls)
    out: dict[str, Any] = {
        "system": _card(system, state, latest), "can_manage": admin, "version": system_version(system, state, _version_key()),
        "fields": [field_state(item, state, reveal=admin) for item in system.fields],
        "prerequisites": list(system.prerequisites), "permissions": list(system.permissions),
        "docs": [{"title": title, "url": url} for title, url in system.docs],
        "needs": [{"id": other.id, "name": other.name, "status": status(other, state)} for other in map(catalog.get, system.needs) if other],
        "controls": [{"key": key, "title": titles.get(key, "")} for key in controls],
        "history": _history(connection, system, reveal=admin), "store": _store_view(store, state), "aws": None, "google": None,
    }
    if system.id == "aws" and admin:
        environ = _environ()
        external = aws_role.external_id(connection, caller_id)
        template_url = str(current_app.config.get("CONNECTION_ROLE_TEMPLATE_URL") or environ.get("GAPZERO_AWS_ROLE_TEMPLATE_URL", "") or "")
        out["aws"] = aws_role.setup(region=_region(), external=external, principal=aws_role.trusted_principal(environ, _sts()),
                                    template_url=template_url.strip())
    if system.extra.get("service_account_hint"):
        from gapzero.verification.connectors import google_identity

        out["google"] = {"service_account_email": google_identity.SERVICE_ACCOUNT_EMAIL}
    return out


# -- handlers -----------------------------------------------------------------------------------------------------
def list_connections() -> Response:
    if request.args:
        raise ApiProblem(422, "CONNECTION_INVALID_REQUEST", "요청 형식을 확인해 주세요.")
    store = _store()
    state = read_state(store, _environ())
    with db.transaction() as connection:
        current_user(connection)
        latest = _latest(connection)
    cards = [_card(system, state, latest) for system in sorted(catalog.SYSTEMS, key=lambda item: item.order)]
    return _no_store(jsonify({"can_manage": is_admin(), "store": _store_view(store, state), "summary": _summary(cards), "systems": cards}))


def get_connection(systemId: str) -> Response:  # noqa: N803 - OpenAPI path parameter
    system = _system(systemId)
    if request.args:
        raise ApiProblem(422, "CONNECTION_INVALID_REQUEST", "요청 형식을 확인해 주세요.")
    store = _store()
    state = read_state(store, _environ())
    with db.transaction() as connection:
        caller = current_user(connection)
        detail = _detail(connection, system, state, store, caller.id, is_admin())
    return _no_store(jsonify(detail))


def _context(system: System, state: State, body: Mapping[str, Any], external_id: str | None = None) -> probes.Context:
    """Every saved value (other cards included: OSM reads Dependency-Track's), overlaid with what is on screen."""

    values = {key: value for other in catalog.SYSTEMS for key, value in state.values(other).items()}
    for kind in ("values", "secrets"):
        for key, raw in (body.get(kind) or {}).items():
            item = system.field(key)
            if item is None or item.deployment or item.kind == "generated" or item.secret != (kind == "secrets"):
                raise ApiProblem(422, "CONNECTION_UNKNOWN_FIELD", f"이 연결에서 쓸 수 없는 항목이에요: {key}")
            if state.env_value(item):
                continue  # the collectors use the environment value, so the test does too
            value = normalize(item, raw)
            if value:
                values[key] = value
            elif kind == "values":
                values.pop(key, None)
    # A changed address must not receive the saved keys: whoever types a new address re-enters the keys too,
    # so a test or a list can never carry a stored secret to a host of someone's choosing.
    moved = [item for item in system.fields if item.kind == "url" and values.get(item.key, "") != state.effective(item)[0]]
    withheld = set()
    if moved:
        for item in system.fields:
            if item.secret and item.key not in (body.get("secrets") or {}) and item.key in values and not state.env_value(item):
                values.pop(item.key)
                withheld.add(item.key)
    if system.id == "aws" and "AWS_TARGET_ROLE_ARN" in (body.get("values") or {}):
        stored = state.secrets.get("security", {}).get("AWS_TARGET_ROLE_EXTERNAL_ID", "")
        role = values.get("AWS_TARGET_ROLE_ARN", "")
        if role and (role.endswith(f":role/{catalog.ROLE_NAME}") or not stored):
            values["AWS_TARGET_ROLE_EXTERNAL_ID"] = external_id or ""
    client = Client(transport=current_app.config.get("CONNECTION_PROBE_TRANSPORT"), resolve=current_app.config.get("CONNECTION_PROBE_RESOLVE"))
    return probes.Context(values=values, http=client, environ=_environ(), aws_factory=_aws_factory(),
                          google_token=current_app.config.get("CONNECTION_GOOGLE_TOKEN"), withheld=frozenset(withheld))


def _external_id(connection: Any, system: System, caller_id: str) -> str | None:
    return aws_role.external_id(connection, caller_id) if system.id == "aws" else None


def test_connection(systemId: str) -> Response:  # noqa: N803
    system = _system(systemId)
    _require_admin()
    body = _body({"values", "secrets"})
    state = read_state(_store(), _environ())
    with db.transaction() as connection:
        caller = current_user(connection)
        external = _external_id(connection, system, caller.id)
    context = _context(system, state, body, external)
    steps = probes.run_test(system.id, context)
    tested_at = datetime.now(timezone.utc)
    targets = sorted(set(context.http.contacted))[:10]
    with db.transaction() as connection:
        connection.execute(
            """INSERT INTO connections.setting_events (system, action, outcome, targets, actor_id, created_at)
               VALUES (%s, 'test', %s, %s, %s, %s)""", (system.id, steps.outcome, targets, caller.id, tested_at))
    return _no_store(jsonify({
        "system": system.id, "outcome": steps.outcome, "steps": [item.view() for item in steps.items],
        "tested_at": _when(tested_at), "unsaved": bool(body.get("values") or body.get("secrets")),
    }))


def discover_options(systemId: str) -> Response:  # noqa: N803
    system = _system(systemId)
    _require_admin()
    body = _body({"list", "values", "secrets", "param"}, {"list"})
    allowed = {item.discover for item in system.fields if item.discover}
    if system.id in {"entra", "azure_backup"}:
        allowed.add("tenant_from_domain")
    if body["list"] not in allowed or not isinstance(body.get("param", ""), str) or len(body.get("param", "")) > 253:
        raise ApiProblem(422, "CONNECTION_DISCOVER_UNKNOWN", "이 연결에서 고를 수 없는 목록이에요.")
    state = read_state(_store(), _environ())
    with db.transaction() as connection:
        caller = current_user(connection)
        external = _external_id(connection, system, caller.id)
    options = probes.discover(body["list"], _context(system, state, body, external), param=body.get("param", ""))
    return _no_store(jsonify({"system": system.id, "list": body["list"], "options": options}))


def _idempotency_key() -> str:
    try:
        return str(UUID((request.headers.get("Idempotency-Key") or "").strip()))
    except ValueError:
        raise ApiProblem(422, "INVALID_IDEMPOTENCY_KEY", "유효한 Idempotency-Key가 필요합니다.") from None


def _fingerprint(system: System, body: Mapping[str, Any]) -> str:
    """Keyed, because the body carries secrets: the stored fingerprint must not let anyone test a guess."""

    key_bytes = _version_key()
    message = json.dumps({"system": system.id, "body": body}, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return hmac.new(key_bytes, message, hashlib.sha256).hexdigest()


def _version_key() -> bytes:
    key = current_app.secret_key
    return key.encode() if isinstance(key, str) else key if isinstance(key, bytes) else _PROCESS_KEY


def _actor_email() -> str:
    actor = g.get("actor")
    return str(getattr(actor, "email", "") or "")


def _write_all(store: SecretStore, state: State, writes: Mapping[str, dict[str, str]], actor: str) -> None:
    """Write each changed secret against the version it was read at; if a later one fails, put the earlier ones back.

    ``actor`` (the admin's email) becomes the STS source identity of the writer role, so CloudTrail
    names the person behind every version, the undo included."""

    done: list[tuple[str, str | None]] = []
    try:
        for name, payload in writes.items():
            done.append((name, store.write(name, payload, state.versions.get(name), actor=actor)))
    except Exception:
        for name, version in reversed(done):
            try:
                store.write(name, state.secrets.get(name, {}), version, actor=actor)
            except Exception:  # noqa: BLE001 - the original error is the one to report
                current_app.logger.error("connection settings: could not restore %s after a failed save", name)
        raise


def save_connection(systemId: str) -> tuple[Response, int]:  # noqa: N803
    system = _system(systemId)
    _require_admin()
    key = _idempotency_key()
    body = _body({"base_version", "values", "secrets", "clear"}, {"base_version"})
    if not isinstance(body["base_version"], str) or not re.fullmatch(r"[0-9a-f]{24}", body["base_version"]):
        raise ApiProblem(422, "CONNECTION_INVALID_REQUEST", "base_version을 확인해 주세요.")
    fingerprint = _fingerprint(system, body)
    store, environ = _store(), _environ()
    with db.transaction() as connection:
        caller = current_user(connection)
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
        previous = connection.execute(
            "SELECT fingerprint, response FROM workflow.idempotency WHERE actor_id = %s AND operation = %s AND key = %s",
            (caller.id, SAVE_OPERATION, key)).fetchone()
        if previous is not None:
            if not hmac.compare_digest(previous["fingerprint"], fingerprint):
                raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "같은 Idempotency-Key를 다른 저장 요청에 쓸 수 없어요.")
            saved = json.loads(previous["response"])
        else:
            state = read_state(store, environ)
            if body["base_version"] != system_version(system, state, _version_key()):
                raise ApiProblem(409, "CONNECTION_VERSION_CONFLICT", "그사이 다른 사람이 이 연결을 바꿨어요. 새로 불러온 값을 확인한 뒤 다시 저장해 주세요.")
            external = aws_role.external_id(connection, caller.id) if system.id == "aws" else None
            change = plan_change(system, state, body.get("values") or {}, body.get("secrets") or {}, body.get("clear") or [], external_id=external)
            if change.writes and not store.writable():
                raise ApiProblem(503, "CONNECTION_WRITER_UNAVAILABLE",
                                 "이 배포에는 설정 저장용 역할이 없어 저장할 수 없어요. 보기와 연결 테스트는 돼요. 운영 담당자에게 알려 주세요.")
            event_id = None
            if change.changed or change.cleared:
                # The history row goes in first (same transaction), so a failed write rolls it back and
                # a committed save always has its row.
                event_id = connection.execute(
                    """INSERT INTO connections.setting_events (system, action, changed_keys, cleared_keys, secret_keys, hints, actor_id)
                       VALUES (%s, 'save', %s, %s, %s, %s::jsonb, %s) RETURNING id""",
                    (system.id, change.changed, change.cleared, change.secret_keys, json.dumps(change.hints), caller.id)).fetchone()["id"]
            saved = {"system": system.id, "changed": change.changed, "cleared": change.cleared,
                     "event_id": str(event_id) if event_id is not None else None}
            connection.execute(
                """INSERT INTO workflow.idempotency (actor_id, operation, key, fingerprint, response, status)
                   VALUES (%s, %s, %s, %s, %s, 200)""",
                (caller.id, SAVE_OPERATION, key, fingerprint, json.dumps(saved, sort_keys=True, separators=(",", ":"))))
            _write_all(store, state, change.writes, _actor_email())
    # Read back after the commit: if this fails, the save stands and a retry with the same key replays it.
    store_state = read_state(store, environ)
    with db.transaction() as connection:
        detail = _detail(connection, system, store_state, store, caller.id, True)
    labels = {item.key: item.label for item in system.fields}
    saved_view = {**saved, "changed_labels": [labels.get(item, item) for item in saved["changed"]],
                  "cleared_labels": [labels.get(item, item) for item in saved["cleared"]],
                  "applies": "다음 수집부터 새 값을 써요. 지금 확인하려면 통제 화면에서 '검증 결과 저장'을 눌러요."}
    return _no_store(jsonify({"saved": saved_view, "connection": detail})), 200


def aws_role_template() -> Response:
    """The CloudFormation template; for an admin the two parameters come pre-filled."""

    if request.args:
        raise ApiProblem(422, "CONNECTION_INVALID_REQUEST", "요청 형식을 확인해 주세요.")
    text = aws_role.TEMPLATE
    with db.transaction() as connection:
        caller = current_user(connection)
        if is_admin():
            external = aws_role.external_id(connection, caller.id)
            principal = aws_role.trusted_principal(_environ(), _sts())
            text = aws_role.filled_template(principal, external)
    response = Response(text, mimetype="application/x-yaml")
    response.headers["Content-Disposition"] = f'attachment; filename="{aws_role.TEMPLATE_FILE}"'
    return _no_store(response)


HANDLERS = {
    "listConnections": _db_errors(list_connections),
    "getConnection": _db_errors(get_connection),
    "testConnection": _db_errors(test_connection),
    "discoverConnectionOptions": _db_errors(discover_options),
    "saveConnection": _db_errors(save_connection),
    "getAwsCollectorRoleTemplate": _db_errors(aws_role_template),
}
