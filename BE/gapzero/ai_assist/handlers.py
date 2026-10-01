"""Explicit generation endpoints, available to scoped readers with same-origin POST."""
from uuid import UUID

from flask import current_app, jsonify, request

from framework_repository import application_connection
from gapzero.errors import ApiProblem
from .config import Settings
from .provider import OpenAIResponsesProvider
from .repository import PostgresAIReader
from .service import generate
from .usage import PostgresUsageStore


def _generate(kind, target_id):
    if request.get_data(cache=True) or request.args:
        raise ApiProblem(422, "AI_INVALID_REQUEST", "AI 요청은 본문과 쿼리 없이 대상 ID만 받습니다.")
    try:
        key = str(UUID(request.headers.get("Idempotency-Key", "")))
    except (ValueError, TypeError, AttributeError):
        raise ApiProblem(422, "AI_REQUEST_KEY_REQUIRED", "UUID Idempotency-Key가 필요합니다.") from None
    principal = request.environ.get("gapzero.principal")
    if not principal or not principal.get("actor_id"):
        raise ApiProblem(401, "AI_AUTH_REQUIRED", "활성 사용자로 로그인해야 합니다.")
    settings = Settings.load(current_app.config)
    provider = current_app.config.get("AI_PROVIDER_ADAPTER")
    if provider is None:
        if settings.provider != "openai":
            raise ApiProblem(503, "AI_PROVIDER_NOT_CONFIGURED", "선택한 AI 제공자의 어댑터가 준비되지 않았습니다.")
        provider = OpenAIResponsesProvider()
    reader = current_app.config.get("AI_READER") or PostgresAIReader()
    usage = current_app.config.get("AI_USAGE_STORE") or PostgresUsageStore(application_connection)
    snapshot = reader.read(kind, target_id, principal)
    return jsonify(generate(snapshot, settings, provider, usage, principal["actor_id"], key))


def generate_control_summary(instanceControlId):
    return _generate("control", instanceControlId)


def generate_instance_briefing(instanceId):
    return _generate("instance", instanceId)


HANDLERS = {"generateControlAISummary": generate_control_summary, "generateInstanceAIBriefing": generate_instance_briefing}
