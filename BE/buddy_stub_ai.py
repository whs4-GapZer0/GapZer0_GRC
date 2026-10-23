"""A deterministic stand-in for the model, for the local 비서냥 demo and browser QA only.

    python BE/buddy_local.py --stub-ai

It answers the same structured calls the real provider gets (agent steps, queue
order, plain-words steps) with fixed rules that read only the masked payload, so
the whole agent path runs on a laptop with no API key and no network: planning,
tool calls, masking, answer validation, citations, drafts, and the queue
reorder guards. Every plan it makes starts with "데모 플래너" so nobody mistakes
it for a real model. Anything else (other AI features) is refused as unavailable.
It is never wired into production code; only ``buddy_local.py`` imports it.
"""
from __future__ import annotations

import json
import re
from typing import Any

from gapzero.buddy import glossary
from gapzero.buddy.agent.rules import DRAFT_WORDS
from gapzero.errors import ApiProblem

LABEL = "데모 플래너"
KEY = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]{3}-[CELcel]-\d{2})(?![0-9])")
CVE = re.compile(r"CVE-\d{4}-\d{4,7}", re.IGNORECASE)
CONNECTION = re.compile(r"연결|연동|불안정|수집|커넥터|끊|설정")
QUEUE = re.compile(r"오늘|먼저|우선|할 일|뭐부터|무엇부터|순서|급한")
GUIDE = re.compile(r"가이드라인|법령|기준|이행|목적|용어|뭐야|무엇")
FIX = re.compile(r"어떻게|방법|고쳐|고치|증적")
DRAFT = re.compile(r"초안|등록|만들어|올려|요청서|예외")
TOOL_LABELS = {
    "page_context": "화면 읽기", "work_queue": "할 일 확인", "find_controls": "통제 찾기", "control_guide": "길잡이 읽기",
    "guideline_search": "가이드라인 찾기", "connection_health": "연결 상태 확인", "public_lookup": "공개 정보 찾기", "prepare_draft": "초안 준비",
}


def _call(tool: str, args: dict[str, str], plan: list[str]) -> dict[str, Any]:
    return {"plan": plan, "action": {"kind": "tool", "tool": tool, "args": json.dumps(args, ensure_ascii=False),
                                     "answer": "", "cite": [], "proposals": [], "next": []}}


def _mentions(text: str, entry: dict[str, Any]) -> bool:
    """Whether the answer uses a glossary term: its name, or the part before the parentheses."""
    names = {entry.get("term") or "", (entry.get("term") or "").split("(")[0].strip()}
    return any(len(name) >= 2 and name in text for name in names)


def _position(text: str, entry: dict[str, Any]) -> int:
    names = [entry.get("term") or "", (entry.get("term") or "").split("(")[0].strip()]
    return min((text.find(name) for name in names if len(name) >= 2 and name in text), default=len(text))


def plain_reason(reason: str) -> str:
    """Rule reasons in everyday words; the numbers stay as they were read."""
    for pattern, plain in ((r"KEV", "실제 공격에 쓰이는 취약점이에요"), (r"(\d+)일 초과", r"고칠 기한이 \1일 지났어요"),
                           (r"기한 지남|초과", "고칠 기한이 지났어요"), (r"D-(\d+)", r"기한이 \1일 남았어요"), (r"오늘", "오늘이 기한이에요"),
                           (r"매우 높음", "피해가 아주 클 수 있어요"), (r"높음", "피해가 클 수 있어요"),
                           (r"후속 판정", "아직 아무도 원인을 정하지 않았어요"), (r"재시험", "고친 뒤 확인만 남았어요"),
                           (r"만료", "증적 유효기간이 끝나 가요"), (r"보류", "아직 판정하지 못했어요")):
        match = re.search(pattern, reason)
        if match:
            return match.expand(plain) if "\\" in plain else plain
    return reason


def _short(text: Any, limit: int = 120) -> str:
    value = re.sub(r"\s+", " ", str(text or "")).strip()
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


class DemoAgentModel:
    """Implements ``generate_structured`` like ``OpenAIResponsesProvider``; see the module docstring."""

    def generate_structured(self, settings: Any, *, instructions: str, payload: dict[str, Any], schema: dict[str, Any], name: str) -> dict[str, Any]:
        if name == "buddy_agent_step":
            return self.agent_step(payload)
        if name == "buddy_queue_order":
            return self.queue_order(payload)
        if name == "buddy_plain_steps":
            return {"steps": [{"ref": step["ref"], "text": step["text"]} for step in payload.get("steps", [])]}
        raise ApiProblem(503, "AI_UNAVAILABLE", "로컬 데모 플래너는 이 기능을 대신하지 않아요.")

    # -- agent ---------------------------------------------------------------------------
    def plan(self, payload: dict[str, Any]) -> list[tuple[str, dict[str, str]]]:
        question = payload.get("question") or ""
        page = (payload.get("page") or {}).get("name") or "other"
        focus = payload.get("focus") or []
        steps: list[tuple[str, dict[str, str]]] = []
        if page != "other" or "화면" in question:
            steps.append(("page_context", {}))
        key = KEY.search(question)
        control = key.group(1).upper() if key else (focus[0] if focus and re.search(r"그거|그 통제|아까|이거", question) else "")
        cve = CVE.search(question)
        if CONNECTION.search(question) or page == "internal_management":
            steps.append(("connection_health", {}))
        if QUEUE.search(question) and page != "internal_management":
            steps.append(("work_queue", {"filter": "all", "scope": "mine"}))
        if control:
            steps.append(("control_guide", {"control_key": control}))
        if cve:
            steps.append(("public_lookup", {"id": cve.group(0).upper()}))
        if GUIDE.search(question) or (control and FIX.search(question)):
            steps.append(("guideline_search", {"query": question[:200], **({"control_key": control} if control else {})}))
        if len(steps) <= 1:
            steps.append(("work_queue", {"filter": "all", "scope": "mine"}))
        return steps[:4]

    def agent_step(self, payload: dict[str, Any]) -> dict[str, Any]:
        observations = payload.get("observations") or []
        planned = self.plan(payload)
        plan = [] if observations else [LABEL] + [TOOL_LABELS[tool] for tool, _ in planned][:3] + ["답 정리"]
        done = {(item.get("tool"), json.dumps(item.get("args") or {}, sort_keys=True, ensure_ascii=False)) for item in observations}
        remaining = int(payload.get("remaining_tool_calls") or 0)
        for tool, args in planned:
            if remaining > 0 and (tool, json.dumps(args, sort_keys=True, ensure_ascii=False)) not in done and tool not in {o.get("tool") for o in observations}:
                return _call(tool, args, plan)
        draft = self._draft_target(payload, observations)
        if draft and remaining > 0 and "prepare_draft" not in {o.get("tool") for o in observations}:
            return _call("prepare_draft", {"kind": draft[0], "target_id": draft[1]}, plan)
        return self.answer(payload, observations)

    def _draft_target(self, payload: dict[str, Any], observations: list[dict[str, Any]]) -> tuple[str, str] | None:
        question = payload.get("question") or ""
        if not DRAFT.search(question):
            return None
        wanted = next((kind for word, kind in DRAFT_WORDS if word in question), None)
        offers: list[tuple[str, str]] = []
        for item in observations:
            result = item.get("result") or {}
            pool = list(result.get("drafts") or []) + [d for entry in result.get("items") or [] for d in entry.get("drafts") or []]
            for value in pool:
                kind, _, target = str(value).partition(":")
                # Record ids are 12 digits, which the masker hides like account numbers; the token is passed back as is.
                if re.fullmatch(r"\d{12}|⟦[A-Z]+\d+⟧", target):
                    offers.append((kind, target))
        return next((offer for offer in offers if offer[0] == wanted), offers[0] if offers else None)

    def answer(self, payload: dict[str, Any], observations: list[dict[str, Any]]) -> dict[str, Any]:
        """Writes the way the instructions ask a model to: plain summary, what it means, then at most three things to do."""
        lines: list[str] = []
        todo: list[str] = []
        after: list[str] = []
        cite: list[str] = []
        proposals: list[str] = []
        follow: list[str] = []
        tools = {o.get("tool") for o in observations if isinstance(o.get("result"), dict)}
        for item in observations:
            result, tool = item.get("result"), item.get("tool")
            if not isinstance(result, dict):
                continue
            if tool != "page_context":  # the screen's own facts are already on screen
                cite += [source["id"] for source in item.get("sources") or []][:2]
            if item.get("has_draft"):
                proposals.append(item["ref"])
            if tool == "page_context" and result.get("facts") and not tools & {"connection_health", "control_guide", "work_queue"}:
                lines.append("이 화면에서 먼저 볼 것이에요.")
                lines += [f"- {_short(fact, 90)}" for fact in result["facts"][:3]]
            elif tool == "connection_health":
                unstable = result.get("unstable_sources") or []
                if not unstable:
                    lines.append("최근 수집에서 연결이 불안정한 곳은 없어요. 자동 확인이 제때 돌고 있어요.")
                    continue
                lines.append(f"자동 확인에 쓰는 연결 몇 곳이 불안정해서, 그 연결에 기대는 통제를 새 정보로 확인하지 못하고 있어요.")
                lines.append("이대로 두면 해당 통제는 판정 보류로 남거나 지난 결과가 그대로 보여요.")
                for group in glossary.group_described(unstable):
                    lines.append(f"- {group['names']}: {group['what']}")
                    todo.append(group["step"])
                follow.append("이 연결은 누가 고쳐야 해?")
            elif tool == "work_queue":
                entries = (result.get("items") or [])[:3]
                if entries:
                    lines.append("오늘은 기한이 지났거나 위험이 큰 일부터 보면 돼요.")
                for entry in entries:
                    reason = (entry.get("reasons") or [""])[0]
                    lines.append(f"- {entry.get('control') or ''} {_short(entry.get('title'), 50)}" + (f": {plain_reason(reason)}" if reason else ""))
                follow.append("1순위 길잡이 보여줘")
            elif tool == "control_guide":
                lines.append(_short(result.get("headline"), 160))
                meaning = next((problem.get("meaning") for problem in result.get("problems") or [] if problem.get("meaning")), "")
                if meaning:
                    lines.append(f"무슨 뜻이냐면, {_short(meaning, 160)}")
                todo += [_short(step, 160) for step in (result.get("steps") or [])[:3]]
                if result.get("verify"):
                    after.append("고친 뒤에는 이렇게 확인돼요: " + _short(result["verify"], 120))
                follow.append("가이드라인 기준 증적은 뭐야?")
            elif tool == "guideline_search":
                passages = (result.get("passages") or [])[:1]
                for passage in passages:
                    lines.append(f"GapZer0 가이드라인 「{_short(passage.get('title'), 40)}」에 이렇게 나와 있어요.")
                    lines.append(_short(passage.get("text"), 220))
            elif tool == "public_lookup":
                lines.append("공개 취약점 정보를 찾아봤어요. 아래는 공개 자료의 요약이에요.")
                lines.append(_short(result.get("summary") or result.get("message"), 180))
            elif tool == "prepare_draft":
                lines.append(f"{result.get('control')} {result.get('title')}을 준비했어요. 확인하고 승인해야 등록되고, 그 전에는 아무것도 바뀌지 않아요.")
        if not lines:
            lines.append("읽은 기록에서 답할 만한 내용을 찾지 못했어요. 통제 번호나 화면을 알려 주세요.")
        text = "\n".join(lines)
        if todo:
            text += "\n할 일\n" + "\n".join(f"{index}. {step}" for index, step in enumerate(todo[:3], start=1))
        if after:
            text += "\n" + "\n".join(after)
        text = text[:1700]
        used = [entry for entry in payload.get("glossary") or [] if _mentions(text, entry)]
        # Setting keys first (people must type them exactly), then in the order the answer uses them.
        used.sort(key=lambda entry: (not entry["id"].startswith("set:"), _position(text, entry)))
        settings = [entry["id"] for entry in used if entry["id"].startswith("set:")][:2]
        terms = (settings + [entry["id"] for entry in used if not entry["id"].startswith("set:")])[:6]
        return {"plan": [], "action": {"kind": "answer", "tool": "", "args": "", "answer": text, "cite": cite[:6],
                                       "proposals": proposals[:2], "next": follow[:3], "terms": terms}}

    # -- queue -----------------------------------------------------------------------------
    def queue_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        items = sorted(payload.get("items") or [], key=lambda item: item["rule_rank"])
        order = list(items)
        moved: set[str] = set()
        for index in range(1, len(order)):
            item = order[index]
            urgent = item.get("kev") or item.get("severity") == "critical" or (item.get("days_to_due") is not None and 0 <= item["days_to_due"] <= 1)
            if not urgent or item["kind"].endswith("overdue"):
                continue
            position = index
            while position > 0 and index - position < 2 and not order[position - 1]["kind"].endswith("overdue") and order[position - 1]["ref"] not in moved:
                order[position - 1], order[position] = order[position], order[position - 1]
                position -= 1
            if position != index:
                moved.add(item["ref"])

        def why(item: dict[str, Any]) -> str:
            reason = plain_reason(_short((item.get("reasons") or [item.get("kind_label") or ""])[0], 50))
            if item["ref"] in moved:
                return f"앞당겼어요. {reason}" if reason else "앞당겼어요"
            return reason or "규칙 순서 그대로예요"

        top = order[0] if order else None
        first = None
        if top:
            action = (top.get("actions") or ["open"])[0]
            reason = (top.get("reasons") or [""])[0]
            first = {"ref": top["ref"], "action": action,
                     "why": _short(f"{top.get('control') or ''}부터 해요. {plain_reason(reason)}" if reason else "규칙 1순위부터 해요", 130)}
        return {"order": [{"ref": item["ref"], "why": why(item)} for item in order], "first": first}
