"""RFC 9457 problem responses (`application/problem+json`) used by every handler."""

from __future__ import annotations

import logging
import uuid

from flask import Flask, Response, jsonify

PROBLEM_BASE = "https://api.gapzero.example.com/problems/"

logger = logging.getLogger(__name__)


class ApiProblem(Exception):
    """An expected failure the client can act on. `code` is stable; `detail` is for people."""

    def __init__(self, status: int, code: str, detail: str, *, title: str | None = None,
                 extra: dict[str, object] | None = None) -> None:
        super().__init__(detail)
        self.status = status
        self.code = code
        self.detail = detail
        self.title = title or detail
        self.extra = extra or {}


def problem_response(problem: ApiProblem) -> Response:
    body = {
        "type": PROBLEM_BASE + problem.code.lower().replace("_", "-"),
        "title": problem.title,
        "status": problem.status,
        "code": problem.code,
        "detail": problem.detail,
        "instance": f"urn:uuid:{uuid.uuid4()}",
        **problem.extra,
    }
    response = jsonify(body)
    response.status_code = problem.status
    response.mimetype = "application/problem+json"
    return response


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiProblem)
    def _handle_problem(problem: ApiProblem) -> Response:
        return problem_response(problem)

    @app.errorhandler(413)
    def _handle_too_large(_error: Exception) -> Response:
        return problem_response(ApiProblem(413, "FILE_TOO_LARGE", "업로드 파일이 허용 크기를 넘었습니다."))

    @app.errorhandler(500)
    def _handle_unexpected(_error: Exception) -> Response:
        # Flask has already logged the traceback; never echo internal details to the client.
        return problem_response(ApiProblem(500, "INTERNAL_ERROR", "요청을 처리하지 못했습니다. 잠시 후 다시 시도하세요."))
