"""HTTP surface of 비서냥 길잡이.

* GET guide: read-only, the caller's readable instances only.
* POST fix-locations: the only write. It changes the organization's map of where
  a control is fixed (never a business record), only for the control's assignee,
  with an Idempotency-Key and the version the editor saw.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any
from uuid import UUID

from flask import current_app, jsonify, request

from gapzero import db
from gapzero.auth import current_user
from gapzero.authorization import require_control_executor
from gapzero.errors import ApiProblem

from . import engine, locations
from .context import GuideReader

LOCATION_OPERATION = "buddy-fix-location"


def _principal() -> dict[str, Any]:
    principal = request.environ.get("gapzero.principal")
    if not principal or not principal.get("actor_id"):
        raise ApiProblem(401, "BUDDY_AUTH_REQUIRED", "활성 사용자로 로그인해야 합니다.")
    return principal


def _reader() -> GuideReader:
    value = current_app.config.get("BUDDY_GUIDE_READER")
    return value if value is not None else GuideReader()


def guide_for(principal: dict[str, Any], instance_control_id: str) -> dict[str, Any]:
    return engine.build(_reader().read(principal, instance_control_id), principal)


def polish_guide(instanceControlId: str):  # noqa: N803 - OpenAPI path parameter
    """'쉬운 말로 보기': reword reviewed playbook steps; rules text when AI is off or unsure."""
    from gapzero.ai_assist.config import Settings
    from gapzero.ai_assist.provider import OpenAIResponsesProvider
    from gapzero.ai_assist.usage import PostgresUsageStore

    from ..connection import connect
    from .polish import polish

    principal = _principal()
    body = request.get_json(silent=True)
    if request.args or (body is not None and body != {}):
        raise ApiProblem(422, "BUDDY_INVALID_REQUEST", "요청 형식을 확인해 주세요.")
    guide = engine.build(_reader().read(principal, instanceControlId), principal, keep_templates=True)
    provider = current_app.config.get("AI_PROVIDER_ADAPTER") or OpenAIResponsesProvider()
    usage = current_app.config.get("AI_USAGE_STORE") or PostgresUsageStore(connect)
    from ..handlers import _org_terms

    result = polish(guide, settings_loader=lambda: Settings.load(current_app.config), provider=provider, usage=usage,
                    actor_id=principal["actor_id"], org_terms=_org_terms(principal))
    response = jsonify({"instance_control_id": guide["instance_control_id"], **result})
    response.headers["Cache-Control"] = "no-store"
    return response


def get_guide(instanceControlId: str):  # noqa: N803 - OpenAPI path parameter
    principal = _principal()
    if request.args:
        raise ApiProblem(422, "BUDDY_INVALID_REQUEST", "요청 형식을 확인해 주세요.")
    response = jsonify(guide_for(principal, instanceControlId))
    response.headers["Cache-Control"] = "no-store"
    return response


def _idempotency_key() -> str:
    try:
        return str(UUID((request.headers.get("Idempotency-Key") or "").strip()))
    except ValueError:
        raise ApiProblem(422, "INVALID_IDEMPOTENCY_KEY", "유효한 Idempotency-Key가 필요합니다.") from None


def save_fix_location(instanceControlId: str):  # noqa: N803 - OpenAPI path parameter
    principal = _principal()
    body = request.get_json(silent=True)
    allowed = {"location_key", "base_version", "status", "kind", "match", "title", "pointer", "change", "route", "asset", "note"}
    if not isinstance(body, dict) or set(body) - allowed or request.args or \
            isinstance(body.get("base_version"), bool) or not isinstance(body.get("base_version"), int) or \
            body.get("status", "active") not in {"active", "retired"} or \
            (body.get("location_key") is not None and not isinstance(body["location_key"], str)):
        raise ApiProblem(422, "BUDDY_INVALID_REQUEST", "요청 형식을 확인해 주세요.")
    if not instanceControlId.isdigit() or len(instanceControlId) != 12:
        raise ApiProblem(404, "BUDDY_GUIDE_TARGET", "통제 항목을 찾지 못했어요.")
    readable = {str(item) for item in principal.get("instance_ids") or []}
    key = _idempotency_key()
    fingerprint = hashlib.sha256(json.dumps({"control": instanceControlId, "body": body}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    with db.transaction() as connection:
        caller = current_user(connection)
        control = connection.execute(
            """SELECT c.instance_id, cc.control_key FROM grc.instance_controls c
               JOIN catalog.common_controls cc ON cc.id = c.common_control_id WHERE c.id = %s""",
            (instanceControlId,),
        ).fetchone()
        if control is None or str(control["instance_id"]) not in readable:
            raise ApiProblem(404, "BUDDY_GUIDE_TARGET", "통제 항목을 찾지 못했어요.")
        require_control_executor(connection, caller.id, instanceControlId)
        connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"{LOCATION_OPERATION}:{caller.id}:{key}",))
        previous = connection.execute(
            "SELECT fingerprint, response, status FROM workflow.idempotency WHERE actor_id=%s AND operation=%s AND key=%s",
            (caller.id, LOCATION_OPERATION, key),
        ).fetchone()
        if previous is not None:
            if not hmac.compare_digest(previous["fingerprint"], fingerprint):
                raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "같은 Idempotency-Key를 다른 요청에 사용할 수 없습니다.")
            return jsonify(json.loads(previous["response"])), int(previous["status"])
        saved = locations.save(
            connection, instance_id=control["instance_id"], control_key=control["control_key"], actor_id=caller.id,
            location_key=body.get("location_key"), base_version=body["base_version"], body=body,
            status=body.get("status", "active"),
        )
        receipt = {"instance_control_id": instanceControlId, **saved}
        connection.execute(
            """INSERT INTO workflow.idempotency (actor_id, operation, key, fingerprint, response, status)
               VALUES (%s, %s, %s, %s, %s, 201)""",
            (caller.id, LOCATION_OPERATION, key, fingerprint, json.dumps(receipt, sort_keys=True)),
        )
    return jsonify(receipt), 201
