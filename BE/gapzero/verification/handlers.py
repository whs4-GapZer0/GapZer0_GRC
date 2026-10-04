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
from gapzero.authorization import capabilities, control_assignee, request_actor_id, require_control_executor
from gapzero.errors import ApiProblem
from gapzero.verification import identity_join_store, live, manual, service, sheet_documents, snapshots


MATERIALIZE_OPERATION = "verification.materialize_live_snapshot"
MANUAL_RESULT_OPERATION = "verification.record_manual_result"
IDENTITY_JOIN_POLICY_OPERATION = "verification.save_identity_join_policy"


@dataclass(frozen=True)
class IdempotencyReceipt:
    response: dict[str, Any]
    status: int


def _allowed_instances() -> set[str] | None:
    return None  # SAML members read all company instances.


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
        value["permissions"] = capabilities(request_actor_id(), control_assignee(connection, instanceControlId))
    return jsonify(value)


def materialize_live_verification_snapshot(instanceControlId: str) -> tuple[Response, int]:  # noqa: N803
    """Persist a deliberate current observation; failed runs create workflow alerts."""

    idempotency_key = _idempotency_key()
    fingerprint = _fingerprint(instanceControlId)
    allowed_instances = None
    collected_at = datetime.now(timezone.utc)
    source_versions: sheet_documents.SourceEvidenceVersions = {}
    source_errors: sheet_documents.SourceEvidenceErrors = {}
    try:
        # Commit source evidence first.  Object storage is not part of the
        # PostgreSQL transaction, so a later Test Run failure must not roll
        # back its Evidence Version record and orphan the uploaded object.
        with db.transaction() as connection:
            caller = current_user(connection)
            require_control_executor(connection, caller.id, instanceControlId)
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
            has_instance_collector = live.has_instance_collector(selected["control_key"], selected["instance_id"])
            if (
                selected["control_key"] in live.all_active_instance_collector_controls()
                and selected.get("lifecycle_status", "active") != "active"
            ):
                has_instance_collector = False
            if selected["control_key"] not in live.COLLECTORS and not has_instance_collector:
                raise ApiProblem(409, "LIVE_PROVIDER_NOT_CONFIGURED", "이 통제에는 저장 가능한 실시간 제공자 연동이 설정되어 있지 않습니다.")
            if has_instance_collector:
                documents = sheet_documents.sync_documents(
                    connection,
                    collected_at=collected_at,
                    instance_id=selected["instance_id"],
                    # Only this control's files: a manual save must answer
                    # within the UI's request timeout.
                    control_key=selected["control_key"],
                )
                source_versions, source_errors = sheet_documents.source_evidence_context(documents)

        # Re-check idempotency under a fresh transaction lock before creating
        # the Test Run.  A concurrent duplicate may have completed while the
        # source evidence transaction committed.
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
            result = snapshots.materialize_control_now(
                connection,
                _scheduled_control(selected),
                collected_at=collected_at,
                requested_by=caller.id,
                source_evidence_versions=source_versions,
                source_evidence_errors=source_errors,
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
    allowed_instances = None
    with db.transaction() as connection:
        caller = current_user(connection)
        require_control_executor(connection, caller.id, instanceControlId)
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


def _identity_join_control(connection: Any, instance_control_id: str) -> dict[str, Any]:
    selected = service.control(connection, instance_control_id, None)
    if selected["control_key"] != identity_join_store.CONTROL_KEY:
        raise ApiProblem(404, "IDENTITY_JOIN_NOT_APPLICABLE", "계정 대조 설정은 IAM-C-01 통제에만 있습니다.")
    return selected


def get_identity_join_workspace(instanceControlId: str) -> Response:  # noqa: N803
    """Read-only: current policy plus the real accounts judged and suggested under it."""

    with db.transaction() as connection:
        _identity_join_control(connection, instanceControlId)
        ready = identity_join_store.storage_ready(connection)
        saved = identity_join_store.latest(connection)
        permissions = capabilities(request_actor_id(), control_assignee(connection, instanceControlId))
    # Provider reads happen outside the database transaction.
    sources = live.iam_c_01_sources()
    secret_raw = ""
    if saved is None:
        try:
            secret_raw = live._connector_value(live.iam_c_01.POLICY_KEY)
        except live.ConnectorError:
            secret_raw = ""
    payload = identity_join_store.workspace(
        saved=saved,
        secret_policy_raw=secret_raw,
        entra=sources.entra,
        providers={"aws": sources.aws, "github": sources.github},
        github_target=sources.github_target,
        today=datetime.now(timezone.utc).date(),
        storage_is_ready=ready,
    )
    payload["instance_control_id"] = instanceControlId
    payload["permissions"] = {"can_execute": bool(permissions["can_execute"])}
    return jsonify(payload)


def save_identity_join_policy(instanceControlId: str) -> tuple[Response, int]:  # noqa: N803
    """Append one policy version; collectors use it from the next collection."""

    body = request.get_json(silent=True)
    if not isinstance(body, dict) or isinstance(body.get("base_version"), bool) or not isinstance(body.get("base_version"), int):
        raise ApiProblem(400, "INVALID_JSON", "base_version(정수)과 policy(객체)를 담은 JSON 본문이 필요합니다.")
    idempotency_key = _idempotency_key()
    fingerprint = _fingerprint(instanceControlId, body)
    with db.transaction() as connection:
        caller = current_user(connection)
        require_control_executor(connection, caller.id, instanceControlId)
        connection.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s))",
            (f"identity-join-policy-request:{caller.id}:{idempotency_key}",),
        )
        previous = _previous_receipt(
            connection, caller=caller, idempotency_key=idempotency_key, fingerprint=fingerprint,
            operation=IDENTITY_JOIN_POLICY_OPERATION,
        )
        if previous is not None:
            return jsonify(previous.response), previous.status
        _identity_join_control(connection, instanceControlId)
        saved = identity_join_store.save(connection, actor_id=caller.id, base_version=body["base_version"], policy=body.get("policy"))
        receipt = {
            "instance_control_id": instanceControlId,
            "control_key": identity_join_store.CONTROL_KEY,
            "version": saved.version,
            "created_by": saved.created_by,
            "created_at": saved.created_at.isoformat(timespec="seconds").replace("+00:00", "Z"),
        }
        _record_receipt(
            connection, caller=caller, idempotency_key=idempotency_key, fingerprint=fingerprint,
            receipt=receipt, operation=IDENTITY_JOIN_POLICY_OPERATION,
        )
    return jsonify(receipt), 201


HANDLERS = {
    "getInstanceControlVerification": get_instance_control_verification,
    "materializeLiveVerificationSnapshot": materialize_live_verification_snapshot,
    "recordManualVerificationResult": record_manual_verification_result,
    "getIdentityJoinWorkspace": get_identity_join_workspace,
    "saveIdentityJoinPolicy": save_identity_join_policy,
}
