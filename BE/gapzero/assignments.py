"""Read capabilities and hand business responsibility to another SAML member."""
import hashlib
import json
import secrets
from uuid import UUID

from flask import current_app, jsonify, request
from gapzero.authorization import capabilities, require_assignee
from gapzero.errors import ApiProblem


RESOURCES = {
    "instance": ("grc_instances", "owner_id", "instanceId"),
    "control": ("grc_instance_controls", "owner_id", "instanceControlId"),
    "issue": ("grc_issues", "owner_id", "issueId"),
    "evidence_request": ("evidence.evidence_requests", "assignee_id", "requestId"),
}


def _principal():
    value = request.environ.get("gapzero.principal")
    if not value or not value.get("actor_id"):
        raise ApiProblem(401, "AUTHENTICATION_REQUIRED", "로그인이 필요합니다.")
    return value


def list_users():
    _principal()
    with current_app.config["DOMAIN_STORE"].transaction() as s:
        query = "SELECT id,display_name FROM iam.users WHERE status='active' AND id<>'010000000000'" if s.postgres else "SELECT id,display_name FROM grc_actors"
        rows = s.all(query + " ORDER BY display_name,id")
    return jsonify(data=rows, page={"next_cursor": None, "limit": len(rows)})


def _target(s, kind, identifier, lock=False):
    table, field, _ = RESOURCES[kind]
    row = s.one(f"SELECT * FROM {table} WHERE id=?" + (" FOR UPDATE" if s.postgres and lock else ""), (identifier,))
    if row is None:
        raise ApiProblem(404, "ASSIGNMENT_TARGET_NOT_FOUND", "담당자 지정 대상을 찾을 수 없습니다.")
    assignee = row[field]
    if not assignee and kind in {"issue", "control"}:
        parent_kind, parent_id = ("control", row["instance_control_id"]) if kind == "issue" else ("instance", row["instance_id"])
        assignee = _target(s, parent_kind, parent_id, lock)[1]
    return row, assignee


def assignment_handler(kind):
    def handle(**params):
        p = _principal()
        table, field, param = RESOURCES[kind]
        identifier = params[param]
        writing = request.method == "POST"
        with current_app.config["DOMAIN_STORE"].transaction(write=writing) as s:
            target, assignee = _target(s, kind, identifier, writing)
            if writing:
                # Check current ownership before idempotency replay or any mutation.
                require_assignee(p["actor_id"], assignee)
                body = request.get_json(silent=True)
                if not isinstance(body, dict) or set(body) != {"assignee_id"} or not isinstance(body["assignee_id"], str):
                    raise ApiProblem(422, "INVALID_ASSIGNMENT", "assignee_id만 지정하세요.")
                try:
                    key = str(UUID(request.headers.get("Idempotency-Key", "")))
                except ValueError:
                    raise ApiProblem(422, "IDEMPOTENCY_KEY_REQUIRED", "UUID 형식 Idempotency-Key가 필요합니다.") from None
                selected = body["assignee_id"]
                query = "SELECT id FROM iam.users WHERE id=? AND status='active' AND id<>'010000000000'" if s.postgres else "SELECT id FROM grc_actors WHERE id=?"
                if not s.one(query, (selected,)):
                    raise ApiProblem(422, "UNKNOWN_ASSIGNEE", "활성 사용자를 지정하세요.")
                operation = "assign:" + kind + ":" + identifier
                fingerprint = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
                saved = s.one("SELECT * FROM grc_idempotency WHERE actor_id=? AND operation=? AND key=?", (p["actor_id"], operation, key))
                if saved:
                    if saved["fingerprint"] != fingerprint:
                        raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "같은 키에 다른 담당자를 지정할 수 없습니다.")
                    return jsonify(json.loads(saved["response"]))
                if kind == "issue" and target["status"] == "closed":
                    raise ApiProblem(409, "ISSUE_CLOSED", "종결된 개선과제의 담당자는 바꿀 수 없습니다.")
                s.execute(f"UPDATE {table} SET {field}=? WHERE id=?", (selected, identifier))
                s.insert("grc_assignment_events", {"id": secrets.token_hex(16), "resource_type": kind,
                         "resource_id": identifier, "previous_assignee_id": assignee, "assignee_id": selected,
                         "changed_by": p["actor_id"]})
                result = {"resource_id": identifier, "permissions": capabilities(p["actor_id"], selected)}
                s.insert("grc_idempotency", {"actor_id": p["actor_id"], "operation": operation, "key": key,
                         "fingerprint": fingerprint, "response": json.dumps(result), "status": 200})
            else:
                result = {"resource_id": identifier, "permissions": capabilities(p["actor_id"], assignee)}
        return jsonify(result)
    return handle


HANDLERS = {"listAssignableUsers": list_users}
for _kind in RESOURCES:
    HANDLERS["getAssignment_" + _kind] = assignment_handler(_kind)
    HANDLERS["setAssignment_" + _kind] = assignment_handler(_kind)
