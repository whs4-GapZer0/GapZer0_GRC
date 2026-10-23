"""HTTP surface of the 비서냥 agent.

* POST /buddy/agent/runs starts a run and returns its id at once; the panel polls
  GET /buddy/agent/runs/{runId} and shows each step as it lands.
* GET/POST /buddy/agent/thread reads the current conversation or starts a new one.
* POST /buddy/page-context returns the rule-made "이 화면" card.
* POST /buddy/queue/order returns the model's queue order (or the rule order).

Only the person's own runs and threads are readable. One run per person at a time.
"""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from flask import current_app, jsonify, request

from gapzero.errors import ApiProblem

from ..connection import connect
from . import pages
from .masking import Masker
from .queue import QueueOrderer
from .runner import AgentRun
from .store import RunStore, new_id
from .tools import Toolbox

LOG = logging.getLogger("gapzero.buddy")
_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="buddy-agent")


def _base():
    from .. import handlers as base
    return base


def _store() -> RunStore:
    value = current_app.config.get("BUDDY_AGENT_STORE")
    return value if value is not None else RunStore()


def _ai() -> tuple[Callable[[], Any], Any, Any]:
    from gapzero.ai_assist.config import Settings
    from gapzero.ai_assist.provider import OpenAIResponsesProvider
    from gapzero.ai_assist.usage import PostgresUsageStore

    config = current_app.config
    provider = config.get("AI_PROVIDER_ADAPTER") or OpenAIResponsesProvider()
    usage = config.get("AI_USAGE_STORE") or PostgresUsageStore(connect)
    return (lambda: Settings.load(config)), provider, usage


def _budget() -> dict[str, int]:
    import os

    try:
        runs = int(current_app.config.get("BUDDY_AGENT_DAILY_LIMIT", os.environ.get("GAPZERO_BUDDY_AGENT_DAILY_LIMIT", 40)))
    except (TypeError, ValueError):
        runs = 40
    runs = max(1, min(runs, 500))
    return {"user_daily": runs, "global_daily": runs * 10}


def _page_reader(principal: dict[str, Any]) -> pages.PageReader:
    base = _base()
    from ..guide import handlers as guide_handlers

    configured = current_app.config.get("BUDDY_PAGE_READER")
    if configured is not None:
        return configured(principal) if callable(configured) else configured
    return pages.PageReader(feed=lambda scope: base._feed(principal, scope),
                            guide=lambda control_id: guide_handlers.guide_for(principal, control_id))


def _toolbox(principal: dict[str, Any], context: dict[str, Any]) -> Toolbox:
    base = _base()
    from ..ask import ControlLookup
    from ..guide import handlers as guide_handlers
    from ..references import enabled_sources
    from ..research import ResearchSettings

    reader = _page_reader(principal)
    instances = [str(item) for item in principal.get("instance_ids") or []]
    lookup = base._component("BUDDY_LOOKUP", ControlLookup)
    drafts = base._component("BUDDY_DRAFTS", lambda: base.DraftWriter())

    def health(instance_id: str | None) -> list[dict[str, Any]]:
        from datetime import datetime, timezone
        from psycopg.rows import dict_row

        with reader.connection_factory() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute("SET TRANSACTION READ ONLY")
                cursor.execute("SET LOCAL statement_timeout = '4s'")
                return pages.connection_health(cursor, instances, datetime.now(timezone.utc), instance_id)

    deps = {
        "page": lambda ctx: reader.read(principal, ctx),
        "feed": lambda scope: base._feed(principal, scope),
        "lookup": lambda key: lookup.find(key, instances),
        "guide": lambda control_id: guide_handlers.guide_for(principal, control_id),
        "health": health,
        "reference": lambda value: base._reference_researcher().lookup(principal["actor_id"], value,
                                                                       ResearchSettings.load(current_app.config),
                                                                       enabled_sources(current_app.config)),
        "draft": lambda kind, target: drafts.draft(principal, kind, target),
    }
    return Toolbox(principal, context, deps)


def _view(run: dict[str, Any]) -> dict[str, Any]:
    steps = []
    for step in run["steps"]:
        detail = step["detail"] or {}
        steps.append({"ordinal": step["ordinal"], "kind": step["kind"], "label": step["label"], "tool": step["tool"],
                      "sources": detail.get("sources") or [], "error": bool(detail.get("error")), "plan": detail.get("steps") or []})
    return {
        "run_id": run["id"], "thread_id": run["thread_id"], "question": run["question"], "status": run["status"], "mode": run["mode"],
        "page": (run["page_context"] or {}).get("page", "other"), "steps": steps, "answer": run["answer"],
        "created_at": run["created_at"].isoformat(), "finished_at": run["finished_at"].isoformat() if run["finished_at"] else None,
    }


def _execute(app, principal: dict[str, Any], run_id: str, thread_id: str, question: str, context: dict[str, Any]) -> None:
    with app.app_context():
        store = _store()
        try:
            base = _base()
            terms = base._org_terms(principal)
            masker = Masker(terms, terms)
            toolbox = _toolbox(principal, context)
            try:
                brief = toolbox.deps["page"](context)
            except Exception as error:  # noqa: BLE001 - the run continues without the page card
                LOG.info("buddy agent page context unavailable (%s)", type(error).__name__)
                brief = None
            history = store.history(thread_id)[:-1]
            settings_loader, provider, usage = _ai()
            AgentRun(run_id=run_id, thread_id=thread_id, principal=principal, question=question, context=context, toolbox=toolbox,
                     store=store, masker=masker, page_brief=brief, settings_loader=settings_loader, provider=provider, usage=usage,
                     budget=_budget()).run(history, store.focus(thread_id))
        except Exception as error:  # noqa: BLE001 - a failed run must end, not hang the panel
            LOG.warning("buddy agent run failed (%s)", type(error).__name__, exc_info=True)
            try:
                store.finish(run_id, "failed", {"text": "이번 요청을 마치지 못했어요. 잠시 뒤 다시 물어봐 주세요.", "citations": [],
                                                 "proposals": [], "follow_ups": [], "mode": "rules", "note": "", "focus": []})
            except Exception:  # noqa: BLE001
                pass


def start_run():
    base = _base()
    principal = base._principal()
    body = base._body({"question", "context", "thread_id", "new_thread"}, {"question"})
    question = body["question"]
    if not isinstance(question, str) or not question.strip() or len(question) > 500:
        raise ApiProblem(422, "BUDDY_INVALID_REQUEST", "질문은 500자 안으로 적어 주세요.")
    thread_id = body.get("thread_id")
    if thread_id is not None and (not isinstance(thread_id, str) or len(thread_id) > 40):
        raise ApiProblem(422, "BUDDY_INVALID_REQUEST", "요청 형식을 확인해 주세요.")
    context = pages.clean_context(body.get("context"))
    store = _store()
    actor = principal["actor_id"]
    if store.running(actor):
        raise ApiProblem(409, "BUDDY_AGENT_BUSY", "앞선 요청을 아직 처리하고 있어요. 끝나면 이어서 물어봐 주세요.")
    thread = store.new_thread(actor) if body.get("new_thread") is True else store.thread_for(actor, thread_id)
    run_id = new_id("run")
    question = " ".join(question.split())
    store.create_run(run_id, thread, actor, question, context, "llm")
    store.add_message(thread, "person", question, run_id)
    app = current_app._get_current_object()
    if current_app.config.get("BUDDY_AGENT_INLINE"):
        _execute(app, principal, run_id, thread, question, context)
    else:
        _EXECUTOR.submit(_execute, app, principal, run_id, thread, question, context)
    response = jsonify({"run_id": run_id, "thread_id": thread, "status": "running"})
    response.headers["Cache-Control"] = "no-store"
    return response, 202


def get_run(runId: str):  # noqa: N803 - OpenAPI path parameter
    base = _base()
    principal = base._principal()
    if request.args or not isinstance(runId, str) or not runId.startswith("run_") or len(runId) != 24:
        raise ApiProblem(404, "BUDDY_RUN_NOT_FOUND", "요청을 찾지 못했어요.")
    run = _store().get(principal["actor_id"], runId)
    if run is None:
        raise ApiProblem(404, "BUDDY_RUN_NOT_FOUND", "요청을 찾지 못했어요.")
    response = jsonify(_view(run))
    response.headers["Cache-Control"] = "no-store"
    return response


def get_thread():
    base = _base()
    principal = base._principal()
    store = _store()
    actor = principal["actor_id"]
    thread = store.thread_for(actor, None)
    runs = [store.get(actor, run_id) for run_id in store.latest_runs(thread)]
    response = jsonify({"thread_id": thread, "runs": [_view(run) for run in runs if run]})
    response.headers["Cache-Control"] = "no-store"
    return response


def new_thread():
    base = _base()
    principal = base._principal()
    body = request.get_json(silent=True)
    if request.args or (body is not None and body != {}):
        raise ApiProblem(422, "BUDDY_INVALID_REQUEST", "요청 형식을 확인해 주세요.")
    thread = _store().new_thread(principal["actor_id"])
    return jsonify({"thread_id": thread, "runs": []}), 201


def page_context():
    base = _base()
    principal = base._principal()
    body = base._body({"context"}, {"context"})
    brief = _page_reader(principal).read(principal, body["context"])
    response = jsonify(brief)
    response.headers["Cache-Control"] = "no-store"
    return response


def queue_order():
    base = _base()
    principal = base._principal()
    body = base._body({"scope"}, {"scope"})
    if body["scope"] not in {"mine", "all"}:
        raise ApiProblem(422, "BUDDY_INVALID_SCOPE", "scope는 mine 또는 all이어야 해요.")
    feed = base._feed(principal, body["scope"])
    terms = base._org_terms(principal)
    settings_loader, provider, usage = _ai()
    orderer = current_app.config.get("BUDDY_QUEUE_ORDERER") or QueueOrderer()
    result = orderer.order(feed, scope=body["scope"], actor_id=principal["actor_id"], masker=Masker(terms, terms),
                           settings_loader=settings_loader, provider=provider, usage=usage)
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response
