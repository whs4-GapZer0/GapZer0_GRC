"""HTTP handlers for live Test & Review data."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import json
from typing import Any
from uuid import UUID

from botocore.exceptions import BotoCoreError, ClientError
from flask import Response, current_app, jsonify, request

from gapzero import db
from gapzero.auth import Caller, current_user
from gapzero.errors import ApiProblem
from gapzero.verification import live, manual, service, snapshots


MATERIALIZE_ROLES = {"tenant_admin", "control_owner", "tester"}
MATERIALIZE_OPERATION = "verification.materialize_live_snapshot"
MANUAL_RESULT_OPERATION = "verification.record_manual_result"


@dataclass(frozen=True)
class IdempotencyReceipt:
    response: dict[str, Any]
    status: int


def _allowed_instances() -> set[str] | None:
    if current_app.config.get("LOCAL_DEMO"):
        return None
    principal = request.environ.get("gapzero.principal") or {}
    if "tenant_admin" in set(principal.get("roles", [])):
        return None
    explicit = set(principal.get("instance_ids", []))
    explicit.update(principal.get("instance_roles", {}).keys())
    return explicit or set()


def _allowed_materialize_instances() -> set[str] | None:
    """Limit the write to a control-owner/tester scope, never just read scope."""

    if current_app.config.get("LOCAL_DEMO"):
        return None
    principal = request.environ.get("gapzero.principal") or {}
    if set(principal.get("roles", [])) & MATERIALIZE_ROLES:
        return None
    scoped_roles = principal.get("instance_roles", {})
    allowed = {
        instance_id
        for instance_id, roles in scoped_roles.items()
        if isinstance(instance_id, str)
        and isinstance(roles, (list, tuple, set, frozenset))
        and set(roles) & MATERIALIZE_ROLES
    }
    if not allowed:
        raise ApiProblem(403, "LIVE_VERIFICATION_MATERIALIZE_FORBIDDEN", "실시간 검증 결과를 저장할 권한이 없습니다.")
    return allowed


def _idempotency_key() -> str:
    try:
        return str(UUID((request.headers.get("Idempotency-Key") or "").strip()))
    except ValueError:
        raise ApiProblem(422, "INVALID_IDEMPOTENCY_KEY", "유효한 Idempotency-Key가 필요합니다.") from None


def _fingerprint(instance_control_id: str, body: object | None = None) -> str:
    value = json.dumps({"instance_control_id": instance_control_id, "body": body}, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def _previous_receipt(connection: Any, *, caller: Caller, idempotency_key: str, fingerprint: str, operation: str = MATERIALIZE_OPERATION) -> IdempotencyReceipt | None:
    row = connection.execute(
        """SELECT fingerprint, response, status FROM workflow.idempotency
           WHERE actor_id=%s AND operation=%s AND key=%s""",
        (caller.id, operation, idempotency_key),
    ).fetchone()
    if row is None:
        return None
    if not hmac.compare_digest(row["fingerprint"], fingerprint):
        raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "같은 Idempotency-Key를 다른 실시간 검증 요청에 사용할 수 없습니다.")
    try:
        response, status = json.loads(row["response"]), int(row["status"])
    except (TypeError, ValueError, json.JSONDecodeError):
        raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "이 Idempotency-Key의 이전 요청을 다시 사용할 수 없습니다.") from None
    if not isinstance(response, dict) or not 200 <= status < 300:
        raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "이 Idempotency-Key의 이전 요청을 다시 사용할 수 없습니다.")
    return IdempotencyReceipt(response=response, status=status)


def _receipt(result: dict[str, Any]) -> dict[str, Any]:
    """Keep the action response to immutable identifiers and aggregate judgment."""

    return {
        key: result[key]
        for key in (
            "instance_control_id", "test_run_id", "evidence_asset_id", "evidence_version_id",
            "judgment", "scheduled_for", "collected_at", "next_test_at",
        )
    }


def _record_receipt(connection: Any, *, caller: Caller, idempotency_key: str, fingerprint: str, receipt: dict[str, Any], operation: str = MATERIALIZE_OPERATION) -> None:
    connection.execute(
        """INSERT INTO workflow.idempotency (actor_id, operation, key, fingerprint, response, status)
           VALUES (%s, %s, %s, %s, %s, 201)""",
        (caller.id, operation, idempotency_key, fingerprint, json.dumps(receipt, sort_keys=True, separators=(",", ":"))),
    )


def _scheduled_control(selected: dict[str, Any]) -> snapshots.ScheduledControl:
    return snapshots.ScheduledControl(
        id=selected["id"],
        instance_id=selected["instance_id"],
        common_control_id=selected["common_control_id"],
        control_key=selected["control_key"],
        title=selected["title"],
        frequency=selected["frequency"],
        created_at=selected["created_at"],
    )


def get_instance_control_verification(instanceControlId: str) -> Response:  # noqa: N803
    with db.transaction() as connection:
        value = service.response(connection, instanceControlId, _allowed_instances())
    return jsonify(value)


def materialize_live_verification_snapshot(instanceControlId: str) -> tuple[Response, int]:  # noqa: N803
    """Persist a deliberate current observation; failed runs create workflow alerts."""

    idempotency_key = _idempotency_key()
    fingerprint = _fingerprint(instanceControlId)
    allowed_instances = _allowed_materialize_instances()
    try:
        with db.transaction() as connection:
            caller = current_user(connection)
            connection.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))",
                (f"live-verification-materialize:{caller.id}:{idempotency_key}",),
            )
            previous = _previous_receipt(
                connection,
                caller=caller,
                idempotency_key=idempotency_key,
                fingerprint=fingerprint,
            )
            if previous is not None:
                return jsonify(previous.response), previous.status
            selected = service.control(connection, instanceControlId, allowed_instances)
            if selected["control_key"] not in live.COLLECTORS and not live.has_instance_collector(selected["control_key"], selected["instance_id"]):
                raise ApiProblem(409, "LIVE_PROVIDER_NOT_CONFIGURED", "이 통제에는 저장 가능한 실시간 제공자 연동이 설정되어 있지 않습니다.")
            result = snapshots.materialize_control_now(
                connection,
                _scheduled_control(selected),
                collected_at=datetime.now(timezone.utc),
                requested_by=caller.id,
            )
            receipt = _receipt(result)
            _record_receipt(
                connection,
                caller=caller,
                idempotency_key=idempotency_key,
                fingerprint=fingerprint,
                receipt=receipt,
            )
    except (BotoCoreError, ClientError, OSError):
        raise ApiProblem(503, "LIVE_VERIFICATION_STORAGE_UNAVAILABLE", "실시간 검증 결과를 불변 증적으로 저장하지 못했습니다.") from None
    return jsonify(receipt), 201


def record_manual_verification_result(instanceControlId: str) -> tuple[Response, int]:  # noqa: N803
    """Persist the completed checklist against one already uploaded Evidence Version."""

    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiProblem(400, "INVALID_JSON", "Evidence Version과 체크한 질문 ID를 담은 JSON 본문이 필요합니다.")
    idempotency_key = _idempotency_key()
    fingerprint = _fingerprint(instanceControlId, body)
    allowed_instances = _allowed_materialize_instances()
    with db.transaction() as connection:
        caller = current_user(connection)
        connection.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s))",
            (f"manual-verification-result:{caller.id}:{idempotency_key}",),
        )
        previous = _previous_receipt(
            connection,
            caller=caller,
            idempotency_key=idempotency_key,
            fingerprint=fingerprint,
            operation=MANUAL_RESULT_OPERATION,
        )
        if previous is not None:
            return jsonify(previous.response), previous.status
        selected = service.control(connection, instanceControlId, allowed_instances)
        checklist = service._manual_checklist(selected.get("manual_checklist"))
        receipt = manual.record_result(
            connection,
            selected,
            caller,
            evidence_version_id=body.get("evidence_version_id"),
            checked_question_ids=body.get("checked_question_ids"),
            checklist=checklist,
        )
        _record_receipt(
            connection,
            caller=caller,
            idempotency_key=idempotency_key,
            fingerprint=fingerprint,
            receipt=receipt,
            operation=MANUAL_RESULT_OPERATION,
        )
    return jsonify(receipt), 201


HANDLERS = {
    "getInstanceControlVerification": get_instance_control_verification,
    "materializeLiveVerificationSnapshot": materialize_live_verification_snapshot,
    "recordManualVerificationResult": record_manual_verification_result,
}
