"""HTTP surface of 비서냥. Every operation is a read for the caller except
saving the organization's fix-location map (guide/handlers.py).

The feed is polled; its weak ETag lets an unchanged feed answer 304 without
a body. Research and drafts are POST because they take a body, not because
they change business records: drafts never do, and research writes only the
public CVE cache and the guard log.
"""
from __future__ import annotations

from functools import wraps
from typing import Any, Callable

import psycopg

from flask import Response, current_app, jsonify, request
from psycopg.rows import dict_row

from gapzero.errors import ApiProblem
from .ask import ControlLookup, answer
from .connection import connect
from .drafts import DraftWriter
from .narrator import narrate
from .priority import build_feed
from .prefetch import schedule
from .research import CveResearcher, ResearchSettings
from .references import ReferenceResearcher, enabled_sources
from .signals import PostgresBuddyReader
from .guide import handlers as guide_handlers
from .agent import handlers as agent_handlers


def _db_errors(handler: Callable[[], Any]) -> Callable[[], Any]:
    """A database outage is a 503 the cat can explain, not an unhandled 500."""
    @wraps(handler)
    def run(*args: Any, **kwargs: Any):
        try:
            return handler(*args, **kwargs)
        except psycopg.Error as error:
            current_app.logger.warning("buddy database unavailable (%s)", type(error).__name__)
            raise ApiProblem(503, "BUDDY_DATA_UNAVAILABLE", "운영 DB를 읽지 못했어요. 잠시 뒤 다시 확인할게요.") from None
    return run


def _principal() -> dict[str, Any]:
    principal = request.environ.get("gapzero.principal")
    if not principal or not principal.get("actor_id"):
        raise ApiProblem(401, "BUDDY_AUTH_REQUIRED", "활성 사용자로 로그인해야 합니다.")
    return principal


def _component(name: str, default: Callable[[], Any]) -> Any:
    value = current_app.config.get(name)
    return value if value is not None else default()


def _body(allowed: set[str], required: set[str]) -> dict[str, Any]:
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) - allowed or not required <= set(body) or request.args:
        raise ApiProblem(422, "BUDDY_INVALID_REQUEST", "요청 형식을 확인해 주세요.")
    return body


def _org_terms(principal: dict[str, Any]) -> list[str]:
    loader = current_app.config.get("BUDDY_ORG_TERMS")
    if loader is not None:
        return list(loader(principal))
    try:
        with connect() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute("SET TRANSACTION READ ONLY")
                cursor.execute("SET LOCAL statement_timeout = '2s'")
                # Only the user list is capped; the person's own instance names always count.
                cursor.execute("""SELECT name AS term FROM grc.instances WHERE id = ANY(%s)
                    UNION (SELECT display_name FROM iam.users WHERE status = 'active' ORDER BY id LIMIT 500)""",
                               ([str(item) for item in principal.get("instance_ids") or []],))
                return [row["term"] for row in cursor.fetchall() if row["term"]]
    except Exception:
        return []


def _feed(principal: dict[str, Any], scope: str) -> dict[str, Any]:
    reader = _component("BUDDY_READER", PostgresBuddyReader)
    snapshot = reader.read(principal, mine=scope == "mine")
    _enrich(snapshot)
    return build_feed(snapshot, scope=scope)


def _enrich(snapshot: dict[str, Any]) -> None:
    """Look up public facts for CVEs the cache has not seen, in the background."""
    mode = str(current_app.config.get("BUDDY_PREFETCH", "background")).lower()
    missing = [cve for cve in snapshot.get("cve_ids") or [] if cve not in (snapshot.get("cves") or {})]
    settings = ResearchSettings.load(current_app.config)
    if not missing or mode in {"off", "false"} or not settings.web_enabled:
        return
    schedule(missing, _researcher(), settings, inline=mode == "inline")


@_db_errors
def get_feed():
    principal = _principal()
    scope = request.args.get("scope", "mine")
    if scope not in {"mine", "all"} or set(request.args) - {"scope"}:
        raise ApiProblem(422, "BUDDY_INVALID_SCOPE", "scope는 mine 또는 all이어야 해요.")
    feed = _feed(principal, scope)
    etag = f'W/"{feed["fingerprint"]}"'
    headers = {"ETag": etag, "Cache-Control": "private, no-cache", "Vary": "Cookie"}
    if etag in [value.strip() for value in request.headers.get("If-None-Match", "").split(",")]:
        return Response(status=304, headers=headers)
    response = jsonify(feed)
    response.headers.update(headers)
    return response


def _researcher() -> CveResearcher:
    return _component("BUDDY_RESEARCHER", CveResearcher)


def _research(principal: dict[str, Any], text: str) -> dict[str, Any]:
    settings = ResearchSettings.load(current_app.config)
    return _researcher().research(principal["actor_id"], text, settings, _org_terms(principal))


@_db_errors
def post_research():
    principal = _principal()
    body = _body({"query"}, {"query"})
    query = body["query"]
    if not isinstance(query, str) or not query.strip() or len(query) > 500:
        raise ApiProblem(422, "BUDDY_INVALID_REQUEST", "CVE 번호를 넣어 주세요.")
    response = jsonify(_research(principal, query))
    response.headers["Cache-Control"] = "no-store"
    return response


def _reference_researcher() -> ReferenceResearcher:
    return _component("BUDDY_REFERENCE_RESEARCHER", lambda: ReferenceResearcher(
        cve=_researcher(), fixture_dir=str(current_app.config.get("BUDDY_REFERENCE_FIXTURE_DIR", "") or "")))


@_db_errors
def post_reference():
    """Look up one public identifier (CVE, GHSA, CWE or Prowler check) shown in a guide."""
    principal = _principal()
    body = _body({"id"}, {"id"})
    value = body["id"]
    if not isinstance(value, str) or not value.strip() or len(value) > 160:
        raise ApiProblem(422, "BUDDY_INVALID_REQUEST", "공개 식별자를 넣어 주세요.")
    settings = ResearchSettings.load(current_app.config)
    result = _reference_researcher().lookup(principal["actor_id"], value, settings, enabled_sources(current_app.config))
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response


def _narrate(principal: dict[str, Any]) -> Callable[[list[dict[str, Any]]], dict[str, Any]]:
    from gapzero.ai_assist.config import Settings
    from gapzero.ai_assist.provider import OpenAIResponsesProvider
    from gapzero.ai_assist.usage import PostgresUsageStore

    def run(items: list[dict[str, Any]]) -> dict[str, Any]:
        provider = current_app.config.get("AI_PROVIDER_ADAPTER") or OpenAIResponsesProvider()
        usage = current_app.config.get("AI_USAGE_STORE") or PostgresUsageStore(connect)
        return narrate(items, settings_loader=lambda: Settings.load(current_app.config), provider=provider,
                       usage=usage, actor_id=principal["actor_id"])
    return run


@_db_errors
def post_ask():
    principal = _principal()
    body = _body({"question"}, {"question"})
    question = body["question"]
    if not isinstance(question, str) or not question.strip() or len(question) > 500:
        raise ApiProblem(422, "BUDDY_INVALID_REQUEST", "질문은 500자 안으로 적어 주세요.")
    reply = answer(question, principal=principal, feed=lambda: _feed(principal, "mine"),
                   research=lambda text: _research(principal, text),
                   lookup=_component("BUDDY_LOOKUP", ControlLookup), narrate=_narrate(principal),
                   org_terms=_org_terms(principal), guide=lambda control_id: guide_handlers.guide_for(principal, control_id))
    response = jsonify(reply)
    response.headers["Cache-Control"] = "no-store"
    return response


@_db_errors
def post_draft():
    principal = _principal()
    body = _body({"kind", "target_id"}, {"kind", "target_id"})
    if not isinstance(body["kind"], str) or not isinstance(body["target_id"], str):
        raise ApiProblem(422, "BUDDY_INVALID_REQUEST", "요청 형식을 확인해 주세요.")
    writer = _component("BUDDY_DRAFTS", DraftWriter)
    response = jsonify(writer.draft(principal, body["kind"], body["target_id"]))
    response.headers["Cache-Control"] = "no-store"
    return response


HANDLERS = {
    "getBuddyFeed": get_feed, "askBuddy": post_ask, "researchBuddyCve": post_research, "draftBuddyAction": post_draft,
    "lookupBuddyReference": post_reference,
    "getBuddyControlGuide": _db_errors(guide_handlers.get_guide),
    "saveBuddyFixLocation": _db_errors(guide_handlers.save_fix_location),
    "polishBuddyGuide": _db_errors(guide_handlers.polish_guide),
    "startBuddyAgentRun": _db_errors(agent_handlers.start_run),
    "getBuddyAgentRun": _db_errors(agent_handlers.get_run),
    "getBuddyAgentThread": _db_errors(agent_handlers.get_thread),
    "newBuddyAgentThread": _db_errors(agent_handlers.new_thread),
    "readBuddyPageContext": _db_errors(agent_handlers.page_context),
    "orderBuddyQueue": _db_errors(agent_handlers.queue_order),
}
