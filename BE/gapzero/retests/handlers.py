"""HTTP handler for the immutable Issue retest endpoint."""

from __future__ import annotations

from uuid import UUID

from flask import Response, current_app, jsonify, request

from gapzero import db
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
    with db.transaction() as connection:
        caller = current_user(connection)
        result, _replayed = service.transition_status(
            connection, caller, principal, issueId, body, idempotency_key, request.headers.get("If-Match"),
        )
    return jsonify(result), 200, {"ETag": f'"{result["record_version"]}"'}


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
}
