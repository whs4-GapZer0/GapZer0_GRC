"""HTTP handler for the immutable Issue retest endpoint."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator
from uuid import UUID

from botocore.exceptions import BotoCoreError, ClientError
from flask import Response, current_app, jsonify, request

from gapzero import db, storage
from gapzero.auth import current_user
from gapzero.errors import ApiProblem
from gapzero.retests import service


def _limit() -> int:
    try:
        limit = int(request.args.get("limit", "50"))
    except ValueError as error:
        raise ApiProblem(400, "INVALID_LIMIT", "limit은 숫자여야 합니다.") from error
    if not 1 <= limit <= 100:
        raise ApiProblem(400, "INVALID_LIMIT", "limit은 1~100 사이여야 합니다.")
    return limit


def _principal() -> dict[str, object]:
    principal = request.environ.get("gapzero.principal")
    if not isinstance(principal, dict) or not principal.get("actor_id"):
        raise ApiProblem(401, "AUTHENTICATION_REQUIRED", "로그인이 필요합니다.")
    return principal


def list_retests(issueId: str) -> Response:  # noqa: N803 - OpenAPI path parameter name
    if current_app.config.get("LOCAL_DEMO"):
        raise ApiProblem(501, "RETEST_POSTGRES_REQUIRED", "재시험 이력은 PostgreSQL 개발 환경에서 사용할 수 있습니다.")
    with db.transaction() as connection:
        page = service.list_for_issue(connection, _principal(), issueId, request.args.get("cursor"), _limit())
    return jsonify(page)


def get_retest_context(issueId: str) -> Response:  # noqa: N803 - OpenAPI path parameter name
    if current_app.config.get("LOCAL_DEMO"):
        raise ApiProblem(501, "RETEST_POSTGRES_REQUIRED", "재시험 입력 문맥은 PostgreSQL 개발 환경에서 사용할 수 있습니다.")
    with db.transaction() as connection:
        context = service.retest_context(connection, _principal(), issueId)
    return jsonify(context)


def list_automated_retests(issueId: str) -> Response:  # noqa: N803 - OpenAPI path parameter name
    if current_app.config.get("LOCAL_DEMO"):
        raise ApiProblem(501, "RETEST_POSTGRES_REQUIRED", "자동 검증 대기 목록은 PostgreSQL 개발 환경에서 사용할 수 있습니다.")
    with db.transaction() as connection:
        page = service.list_automated_for_issue(connection, _principal(), issueId)
    return jsonify(page)


def request_automated_retest(issueId: str) -> tuple[Response, int]:  # noqa: N803 - OpenAPI path parameter name
    if current_app.config.get("LOCAL_DEMO"):
        raise ApiProblem(501, "RETEST_POSTGRES_REQUIRED", "자동 검증 요청은 PostgreSQL 개발 환경에서 사용할 수 있습니다.")
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiProblem(422, "INVALID_AUTOMATED_RETEST", "JSON 객체 본문이 필요합니다.")
    try:
        idempotency_key = str(UUID(request.headers.get("Idempotency-Key", "")))
    except ValueError as error:
        raise ApiProblem(422, "IDEMPOTENCY_KEY_REQUIRED", "UUID 형식 Idempotency-Key가 필요합니다.") from error
    principal = _principal()
    with db.transaction() as connection:
        caller = current_user(connection)
        result, replayed = service.request_automated(connection, caller, principal, issueId, body, idempotency_key)
    return jsonify(result), 200 if replayed else 201


def create_retest(issueId: str) -> tuple[Response, int, dict[str, str]]:  # noqa: N803 - OpenAPI path parameter name
    if current_app.config.get("LOCAL_DEMO"):
        raise ApiProblem(501, "RETEST_POSTGRES_REQUIRED", "재시험 기록은 PostgreSQL 개발 환경에서 사용할 수 있습니다.")
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiProblem(422, "INVALID_RETEST", "JSON 객체 본문이 필요합니다.")
    try:
        idempotency_key = str(UUID(request.headers.get("Idempotency-Key", "")))
    except ValueError as error:
        raise ApiProblem(422, "IDEMPOTENCY_KEY_REQUIRED", "UUID 형식 Idempotency-Key가 필요합니다.") from error
    principal = _principal()
    with db.transaction() as connection:
        caller = current_user(connection)
        result, replayed = service.record(connection, caller, principal, issueId, body, idempotency_key)
    if "component" in result:
        # Half of a hybrid retest: accepted, but no terminal Retest exists yet.
        return jsonify(result), 200 if replayed else 202, {}
    status = 200 if replayed else 201
    return jsonify(result), status, {"Location": f"/api/v1/issues/{issueId}/retests/{result['id']}"}


def transition_issue_status(issueId: str) -> tuple[Response, int, dict[str, str]]:  # noqa: N803 - OpenAPI path parameter name
    if current_app.config.get("LOCAL_DEMO"):
        raise ApiProblem(501, "RETEST_POSTGRES_REQUIRED", "개선과제 상태 전환은 PostgreSQL 개발 환경에서 사용할 수 있습니다.")
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiProblem(422, "INVALID_ISSUE_TRANSITION_REQUEST", "JSON 객체 본문이 필요합니다.")
    try:
        idempotency_key = str(UUID(request.headers.get("Idempotency-Key", "")))
    except ValueError as error:
        raise ApiProblem(422, "IDEMPOTENCY_KEY_REQUIRED", "UUID 형식 Idempotency-Key가 필요합니다.") from error
    principal = _principal()
    if_match = request.headers.get("If-Match")
    live = None
    # A request the write transaction would reject as malformed never reaches the Drive copy.
    if service.transition_request(body)[0] == "pending_retest":
        live = _prepare_live_retest(issueId, "transitionIssueStatus", idempotency_key, "in_progress", if_match)
    with _removing_stored_snapshot_on_failure(live):
        with db.transaction() as connection:
            caller = current_user(connection)
            result, _replayed = service.transition_status(
                connection, caller, principal, issueId, body, idempotency_key, if_match, live=live,
            )
    return jsonify(result), 200, {"ETag": f'"{result["record_version"]}"'}


@contextmanager
def _removing_stored_snapshot_on_failure(live: service.LiveRetestSources | None) -> Iterator[None]:
    """Delete a snapshot object written by a retest transaction that did not commit.

    Object storage is outside PostgreSQL; the snapshot's own write cleans up
    its failures, but a later step of the retest can still roll it back.
    Storage failures become the 503 the explicit verification save returns.
    """

    try:
        yield
    except BaseException as error:
        for key in live.stored if live is not None else ():
            try:
                storage.delete(key)
            except Exception:  # noqa: BLE001 - best effort; the rollback already happened
                pass
        if isinstance(error, (BotoCoreError, ClientError, OSError)):
            raise ApiProblem(
                503, "LIVE_VERIFICATION_STORAGE_UNAVAILABLE",
                "기존 검증 결과를 불변 증적으로 저장하지 못해 재시험을 기록하지 않았습니다.",
            ) from None
        raise


def _prepare_live_retest(
    issue_id: str,
    operation: str,
    idempotency_key: str,
    expected_status: str,
    if_match: str | None = None,
) -> service.LiveRetestSources | None:
    """Decide whether the retest re-runs a live verification, and stage its Drive sources.

    Returns None when the request is a replay, the write transaction will
    reject it anyway, or the control has no live collector.  Drive source
    files are committed here, in their own transaction, as the control's
    explicit verification save does.  Nothing here locks the Issue: a
    Drive copy may wait for the snapshot worker, which must never wait on us.
    """

    from gapzero.authorization import issue_assignee, require_assignee
    from gapzero.verification import handlers as verification_handlers
    from gapzero.verification import service as verification

    try:
        with db.transaction() as connection:
            caller = current_user(connection)
            require_assignee(caller.id, issue_assignee(connection, issue_id))
            if connection.execute(
                "SELECT 1 FROM workflow.idempotency WHERE actor_id=%s AND operation=%s AND key=%s",
                (caller.id, operation, idempotency_key),
            ).fetchone():
                return None
            instance_control_id = service.live_retest_preconditions(connection, issue_id, expected_status, if_match)
            if instance_control_id is None:
                return None
            selected = verification.control(connection, instance_control_id, None)
            available, instance_scoped = verification.live_collector(selected)
            if not available:
                return None
            versions, errors = (
                verification_handlers.sync_control_sources(connection, selected, datetime.now(timezone.utc))
                if instance_scoped else ({}, {})
            )
    except (BotoCoreError, ClientError, OSError):
        raise ApiProblem(503, "LIVE_VERIFICATION_STORAGE_UNAVAILABLE", "검증 원본 증적을 저장하지 못해 재시험을 실행하지 않았습니다.") from None
    return service.LiveRetestSources(versions, errors)


def run_live_retest(issueId: str) -> tuple[Response, int]:  # noqa: N803 - OpenAPI path parameter name
    """Re-run the existing verification for an Issue already waiting for its retest."""

    if current_app.config.get("LOCAL_DEMO"):
        raise ApiProblem(501, "RETEST_POSTGRES_REQUIRED", "재시험은 PostgreSQL 개발 환경에서 사용할 수 있습니다.")
    try:
        idempotency_key = str(UUID(request.headers.get("Idempotency-Key", "")))
    except ValueError as error:
        raise ApiProblem(422, "IDEMPOTENCY_KEY_REQUIRED", "UUID 형식 Idempotency-Key가 필요합니다.") from error
    principal = _principal()
    live = _prepare_live_retest(issueId, "runLiveRetest", idempotency_key, "resolved")
    with _removing_stored_snapshot_on_failure(live):
        with db.transaction() as connection:
            caller = current_user(connection)
            # live is None for a replay too: the service returns the saved result.
            result, replayed = service.run_live_retest(connection, caller, principal, issueId, idempotency_key, live)
    if replayed:
        return jsonify(result), 200
    return jsonify(result), 202 if "component" in result else 201


def close_issue(issueId: str) -> tuple[Response, int, dict[str, str]]:  # noqa: N803 - OpenAPI path parameter name
    if current_app.config.get("LOCAL_DEMO"):
        raise ApiProblem(501, "RETEST_POSTGRES_REQUIRED", "개선과제 종결은 PostgreSQL 개발 환경에서 사용할 수 있습니다.")
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiProblem(422, "INVALID_ISSUE_CLOSURE_REQUEST", "JSON 객체 본문이 필요합니다.")
    try:
        idempotency_key = str(UUID(request.headers.get("Idempotency-Key", "")))
    except ValueError as error:
        raise ApiProblem(422, "IDEMPOTENCY_KEY_REQUIRED", "UUID 형식 Idempotency-Key가 필요합니다.") from error
    principal = _principal()
    with db.transaction() as connection:
        caller = current_user(connection)
        result, _replayed = service.close_issue(
            connection, caller, principal, issueId, body, idempotency_key, request.headers.get("If-Match"),
        )
    return jsonify(result), 200, {"ETag": f'"{result["record_version"]}"'}


HANDLERS = {
    "transitionIssueStatus": transition_issue_status,
    "closeIssue": close_issue,
    "getIssueRetestContext": get_retest_context,
    "listIssueRetests": list_retests,
    "listAutomatedRetests": list_automated_retests,
    "requestAutomatedRetest": request_automated_retest,
    "createRetest": create_retest,
    "runLiveRetest": run_live_retest,
}
