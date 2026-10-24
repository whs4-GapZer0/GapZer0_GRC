"""The agent's tools. All of them read within the person's readable instances;
none of them writes a business record. ``prepare_draft`` returns the same
approval-gated draft the panel already shows: nothing changes until the person
presses 승인하고 등록.

Each tool returns an :class:`Observation`: a compact view for the model (masked
later by the runner), a one-line Korean label for the visible step, and the
sources the answer may cite.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable

from gapzero.errors import ApiProblem

from .. import glossary, guards
from ..guideline import search as guideline
from . import pages

CONTROL_KEY = re.compile(r"^[A-Z]{3}-[CEL]-[0-9]{2}$")
ID12 = re.compile(r"^[0-9]{12}$")
DRAFT_KINDS = ("issue_from_alert", "exception_from_alert", "issue_start", "retest_request", "evidence_request")
QUEUE_FILTERS = ("all", "overdue", "due_soon", "failures", "evidence", "reviews", "retest")
# The filters in the person's words: shown in the visible steps and the rule answers instead of the filter names.
QUEUE_PLAIN = {"all": "할 일", "overdue": "기한이 지난 일", "due_soon": "기한이 다가오는 일", "retest": "재시험할 일",
               "failures": "아직 원인을 정하지 않은 실패", "evidence": "증적 할 일", "reviews": "검토할 일"}


def distinct_sources(sources: list[dict[str, str]]) -> list[dict[str, str]]:
    """One chip per label: two links that read the same are the same thing to the person."""
    seen: set[str] = set()
    out = []
    for source in sources:
        label = source.get("label", "")
        if label and label not in seen:
            seen.add(label)
            out.append(source)
    return out


class ToolError(ValueError):
    """Bad arguments from the model: reported back to it as an observation, never raised to the person."""


class ToolUnavailable(ToolError):
    """The record exists in principle but could not be read or prepared just now (the reason is a person-facing detail)."""


@dataclass
class Observation:
    label: str
    model: Any
    sources: list[dict[str, str]] = field(default_factory=list)
    proposal: dict[str, Any] | None = None
    focus: list[str] = field(default_factory=list)


@dataclass
class Tool:
    name: str
    title: str
    description: str
    args: dict[str, str]
    run: Callable[..., Observation]


class Toolbox:
    """Tools bound to one person and one page; ``deps`` are the existing buddy components."""

    def __init__(self, principal: dict[str, Any], page_context: dict[str, Any], deps: dict[str, Callable]):
        self.principal = principal
        self.page_context = page_context
        self.deps = deps
        self.tools: dict[str, Tool] = {tool.name: tool for tool in (
            Tool("page_context", "이 화면 읽기", "Facts about the screen the person is looking at (unstable sources on 사내 관리, "
                 "expiring evidence, overdue issues, the open control's guide…). Use first for questions about '이 화면/여기/이거'.",
                 {}, self.page_context_tool),
            Tool("work_queue", "할 일 확인", "The person's ranked work queue. filter: all|overdue|due_soon|failures|evidence|reviews|retest; "
                 "scope: mine|all.", {"filter": "string", "scope": "string"}, self.work_queue),
            Tool("find_controls", "통제 찾기", "Map words (e.g. '퇴사자 계정') to GapZer0 control keys and the person's instance controls.",
                 {"query": "string"}, self.find_controls),
            Tool("control_guide", "길잡이 읽기", "Why a control is in its state, the fix steps in our infrastructure, where to change, "
                 "how it is re-checked. Give control_key (e.g. IAM-C-03) or instance_control_id.",
                 {"control_key": "string", "instance_control_id": "string"}, self.control_guide),
            Tool("guideline_search", "가이드라인 찾기", "Search the GapZer0 Guideline (docs.whs4-gapzer0.kro.kr): per-control objective, "
                 "conditions, laws, implementation steps, evidence; terms; how to use; self-assessment. Optional control_key narrows it.",
                 {"query": "string", "control_key": "string"}, self.guideline_search),
            Tool("connection_health", "연결 상태 확인", "Collection sources whose latest snapshots show missing settings, permission, "
                 "network, stale or unconnected problems. Optional instance_id.", {"instance_id": "string"}, self.connection_health),
            Tool("public_lookup", "공개 정보 찾기", "Public facts for one identifier: cve:CVE-…, ghsa:GHSA-…, cwe:79, prowler:<check_id>. "
                 "Only the identifier leaves GapZer0.", {"id": "string"}, self.public_lookup),
            Tool("prepare_draft", "초안 준비", "Prepare an approval-gated draft. kind: issue_from_alert|exception_from_alert (target=alert id), "
                 "issue_start|retest_request (target=issue id), evidence_request (target=instance control id). Never use for anything "
                 "the person did not ask to change.", {"kind": "string", "target_id": "string"}, self.prepare_draft),
        )}

    def describe(self) -> list[dict[str, Any]]:
        return [{"name": tool.name, "description": tool.description, "args": tool.args} for tool in self.tools.values()]

    def call(self, name: str, args: Any) -> Observation:
        tool = self.tools.get(name)
        if tool is None:
            raise ToolError("unknown tool")
        if not isinstance(args, dict) or set(args) - set(tool.args) or any(not isinstance(v, str) or len(v) > 300 for v in args.values()):
            raise ToolError("arguments must be an object of short strings with the documented names")
        return tool.run(**{key: value.strip() for key, value in args.items() if value.strip()})

    # -- tools -----------------------------------------------------------------------------
    def page_context_tool(self) -> Observation:
        brief = self.deps["page"](self.page_context)
        label = f"이 화면({brief.get('title') or '현재 화면'})을 읽었어요"
        return Observation(label=label[:120], model={"page": brief["page"], "title": brief["title"], "facts": [f["text"] for f in brief["facts"]],
                                                     "records": pages.dates_kst(brief["records"])},
                           sources=[{"label": fact["text"][:60], "href": fact["href"]} for fact in brief["facts"] if fact.get("href")][:6]
                           + [{"label": source["label"], "url": source["url"]} for source in brief.get("sources") or []])

    def work_queue(self, filter: str = "all", scope: str = "mine") -> Observation:  # noqa: A002 - tool argument name
        if filter not in QUEUE_FILTERS or scope not in {"mine", "all"}:
            raise ToolError("filter or scope not allowed")
        feed = self.deps["feed"](scope)
        kinds = {
            "overdue": lambda k: k.endswith("overdue"), "due_soon": lambda k: k.endswith("due_soon") or k in {"evidence_expiring", "exception_expiring"},
            "failures": lambda k: k in {"failure_unassessed", "judgment_pending"}, "evidence": lambda k: k.startswith("evidence") or k.startswith("request"),
            "reviews": lambda k: k in {"review_needed", "changes_needed"}, "retest": lambda k: k.startswith("retest"), "all": lambda k: True,
        }[filter]
        items = [item for item in feed.get("items", []) if kinds(item["kind"])]
        # The same control can be on the list once per instance; the instance name tells them apart.
        several = len({item["control"].get("instance_id") for item in items}) > 1

        def name(item: dict[str, Any]) -> str:
            instance = item["control"].get("instance_name") or ""
            return f"{item['control']['key']} {item['title']}"[:60 if not several else 38] + (f" · {instance}"[:24] if several and instance else "")
        view = [{"ref": item["id"], "rank": item["rank"], "kind": item["kind_label"], "control": item["control"]["key"],
                 "instance": item["control"].get("instance_name") or "",
                 "instance_control_id": item["control"]["id"], "title": item["title"], "reasons": item["reasons"],
                 "due_date_kst": pages.kst_date(item.get("due_at")), "severity": item.get("severity"), "mine": item["assigned_to_me"],
                 "drafts": [f"{a['draft']}:{a['target_id']}" for a in item["actions"] if a["type"] == "draft"]} for item in items[:8]]
        return Observation(label=f"{QUEUE_PLAIN[filter]} {len(items)}건을 확인했어요" + (" (모두 보기)" if scope == "all" else ""),
                           model={"filter": filter, "total": len(items), "counts": feed.get("counts"), "items": view},
                           sources=distinct_sources([{"label": name(item), "href": item["href"]} for item in items[:8]])[:6],
                           focus=[item["control"]["key"] for item in items[:3] if item["control"]["key"]])

    def find_controls(self, query: str = "") -> Observation:
        if not query:
            raise ToolError("query required")
        keys = [key for key in re.findall(r"[A-Z]{3}-[CEL]-[0-9]{2}", query.upper())] or guideline.controls_for(query, limit=4)
        found = []
        for key in keys[:4]:
            entry = guideline.control(key) or {}
            rows = self.deps["lookup"](key)
            found.append({"control_key": key, "name": entry.get("name", ""),
                          "instance_controls": [{"instance_control_id": row["control_id"], "instance": row["instance_name"],
                                                 "latest": row.get("latest_status")} for row in rows[:3]]})
        return Observation(label=f"'{query[:30]}'에 맞는 통제 {len(found)}개를 찾았어요", model={"controls": found},
                           sources=[{"label": f"가이드라인 {item['control_key']}", "url": guideline.control(item["control_key"])["url"]}
                                    for item in found if guideline.control(item["control_key"])],
                           focus=[item["control_key"] for item in found])

    def _resolve_control(self, control_key: str | None, instance_control_id: str | None) -> str:
        if instance_control_id:
            if not ID12.match(instance_control_id):
                raise ToolError("instance_control_id must be 12 digits")
            return instance_control_id
        key = (control_key or "").upper()
        if not CONTROL_KEY.match(key):
            raise ToolError("give control_key like IAM-C-03 or instance_control_id")
        rows = self.deps["lookup"](key)
        if not rows:
            raise ToolError(f"{key} is not in the person's instances")
        return rows[0]["control_id"]

    def control_guide(self, control_key: str = "", instance_control_id: str = "") -> Observation:
        control_id = self._resolve_control(control_key, instance_control_id)
        try:
            guide = self.deps["guide"](control_id)
        except ApiProblem as problem:
            raise ToolUnavailable(problem.detail) from None
        key = guide["control"]["key"]
        view = {
            "control": key, "title": guide["control"]["title"], "instance": guide["control"]["instance_name"],
            "state": guide["status"]["state"], "assignee_is_me": guide["status"]["can_execute"], "headline": guide["headline"],
            "problems": [{"cause": p["cause"], "label": p["label"], "meaning": (glossary.get(f"cause:{p['cause']}") or {}).get("plain", ""),
                          "count": p["count"], "sources": [glossary.source_label(name) for name in p["sources"][:3]],
                          "examples": [row.get("summary", "")[:200] for row in p["rows"][:2]], "setup_keys": p["setup_keys"][:6]}
                         for p in guide["problems"][:5]],
            "steps": [step["text"][:300] for step in guide["steps"][:8]], "verify": guide["verify"]["text"],
            "fix_locations": [f"{loc['title']} ({loc['kind_label']})" for loc in guide["fix_locations"][:5]],
            "drafts": [f"{a['draft']}:{a['target_id']}" for a in guide["actions"]],
        }
        sources = [{"label": f"{key} 길잡이", "href": f"/control-items/{control_id}"}]
        entry = guideline.control(key)
        if entry:
            sources.append({"label": f"가이드라인 {key}", "url": entry["url"]})
        return Observation(label=f"{key} 길잡이를 읽었어요(원인 {len(guide['problems'])}가지, 단계 {len(guide['steps'])}개)", model=view,
                           sources=sources, focus=[key])

    def guideline_search(self, query: str = "", control_key: str = "") -> Observation:
        key = control_key.upper() if control_key else None
        if key and not CONTROL_KEY.match(key):
            raise ToolError("control_key like IAM-C-03")
        if not query and not key:
            raise ToolError("query or control_key required")
        hits = guideline.search(query or key or "", control_key=key, limit=5)
        view = [{"title": hit["title"], "section": hit["section"], "control": hit["control"] or "", "text": hit["text"][:500]} for hit in hits]
        return Observation(label=f"가이드라인에서 {len(hits)}곳을 찾았어요" + (f"({key})" if key else ""), model={"passages": view},
                           sources=[{"label": hit["title"][:60], "url": hit["url"]} for hit in hits],
                           focus=[hit["control"] for hit in hits[:2] if hit["control"]])

    def connection_health(self, instance_id: str = "") -> Observation:
        if instance_id and not ID12.match(instance_id):
            raise ToolError("instance_id must be 12 digits")
        unstable = self.deps["health"](instance_id or None)
        view = []
        for item in unstable[:8]:
            plain = glossary.describe_health(item)
            # The plain lines come first so the model leads with them; the technical names stay for the parentheses.
            view.append({"plain_name": plain["label"], "cause": plain["cause"], "what": plain["what"], "meaning": plain["meaning"], "todo": plain["todo"],
                         "source": item["source"], "problems": [f"{p['label']} {p['count']}" for p in item["problems"]],
                         "controls": item["controls"], "setup_keys": plain["keys"] or item["setup_keys"], "setup_plain": plain["settings"],
                         "last_collected": item["last_collected"]})
        return Observation(label=f"수집 원천 연결 상태를 봤어요(불안정 {len(unstable)}곳)", model={"unstable_sources": view},
                           sources=[{"label": "사내 관리", "href": "/internal-management"}],
                           focus=[key for item in unstable[:2] for key in item["controls"][:1]])

    def public_lookup(self, id: str = "") -> Observation:  # noqa: A002 - tool argument name
        result = self.deps["reference"](id)
        found = result.get("status") in {"fresh", "cached", "fixture"}
        title = result.get("title") or result.get("id") or id
        steps = [step if isinstance(step, str) else step.get("text", "") for step in (result.get("steps") or [])][:5]
        view = {"status": result.get("status"), "id": result.get("id"), "title": title, "summary": result.get("summary") if isinstance(result.get("summary"), str) else "",
                "steps": steps, "message": result.get("message")}
        if isinstance(result.get("summary"), dict):
            facts = result["summary"]
            view["summary"] = (facts.get("description") or "")[:500]
            view["cvss"], view["kev"] = facts.get("score"), bool(facts.get("kev"))
        sources = [{"label": f"{result.get('source_label') or 'NVD'} {result.get('id') or id}", "url": result["page"]}] if result.get("page") else []
        sent = (result.get("outbound") or {}).get("sent")
        label = f"공개 정보 {glossary.josa(result.get('id') or id, '을', '를')} 찾았어요" if found else f"{id} 공개 정보: {result.get('message') or result.get('status')}"
        if sent:
            label += f" · 밖으로 보낸 것: {sent}"
        return Observation(label=label[:160], model=view, sources=sources)

    def prepare_draft(self, kind: str = "", target_id: str = "") -> Observation:
        if kind not in DRAFT_KINDS or not ID12.match(target_id or ""):
            raise ToolError("kind and 12-digit target_id required")
        try:
            draft = self.deps["draft"](kind, target_id)
        except ApiProblem as problem:
            raise ToolUnavailable(problem.detail) from None
        view = {"kind": kind, "control": draft["control"]["key"], "title": draft["title"], "summary": draft["summary"],
                "can_execute": draft["can_execute"], "assignee": draft["assignee"]["display_name"]}
        return Observation(label=f"{draft['control']['key']} {glossary.josa(draft['title'], '을', '를')} 준비했어요(승인 전에는 아무것도 바뀌지 않아요)", model=view,
                           proposal=draft, focus=[draft["control"]["key"]])


def inbound(text: Any, limit: int = 600) -> str:
    """Observation text that came from outside a person's own words: no instructions, bounded."""
    value, _ = guards.inbound_text(text if isinstance(text, str) else "", limit)
    return value
