"""The rule agent: the same tools and visible steps, planned and written without a model.

Used when AI is off, over its limit or failing. It understands control keys,
public identifiers, "이 화면", deadlines, connection health, drafts and
guideline questions; anything else gets the page and the guideline.
"""
from __future__ import annotations

import re
from typing import Any

from .. import glossary

CONTROL = re.compile(r"\b([A-Za-z]{3})-([CELcel])-([0-9]{2})\b")
PUBLIC = re.compile(r"\b(CVE-\d{4}-\d{4,7}|GHSA(?:-[23456789cfghjmpqrvwx]{4}){3}|CWE-\d{1,5})\b", re.IGNORECASE)
HERE = re.compile(r"이 화면|여기|이거|이것|이 통제|이 증적|이 인스턴스|지금 보는|현재 화면")
CONNECTION = re.compile(r"연결|연동|불안정|수집|커넥터|끊")
DUE = re.compile(r"기한|마감|이번 주|만료|늦")
TODAY = re.compile(r"뭐부터|오늘|우선|할 일|급한|먼저")
GUIDE = re.compile(r"가이드|뜻|뭐야|무엇|용어|어떻게|방법|증적|기준|이행|차이")
DRAFT = re.compile(r"초안|등록해|요청해|만들어|넘겨|예외")
WHY = re.compile(r"왜|원인|이유|실패")
DRAFT_WORDS = (("예외", "exception_from_alert"), ("재시험", "retest_request"), ("시작", "issue_start"), ("증적", "evidence_request"),
               ("개선", "issue_from_alert"))


def _step(tool: str, label: str, **args: str) -> dict[str, Any]:
    return {"tool": tool, "label": label, "args": {key: value for key, value in args.items() if value}}


def plan(question: str, context: dict[str, Any], brief: dict[str, Any] | None, focus: list[str]) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    text = question or ""
    page = (context or {}).get("page", "other")
    keys = [f"{a}-{b}-{c}".upper() for a, b, c in CONTROL.findall(text)]
    if not keys and HERE.search(text):
        if context.get("instance_control_id"):
            keys = []
        elif context.get("control_key"):
            keys = [context["control_key"]]
        elif re.search(r"그거|아까|방금", text) and focus:
            keys = focus[:1]
    if HERE.search(text) or page in {"internal_management", "evidence", "improvements", "instance", "audit_package"} and not keys:
        steps.append(_step("page_context", "이 화면 읽기"))
    for match in PUBLIC.findall(text)[:2]:
        value = match.upper()
        kind = "cve" if value.startswith("CVE") else "ghsa" if value.startswith("GHSA") else "cwe"
        identifier = value if kind != "cwe" else value.removeprefix("CWE-")
        if kind == "ghsa":
            identifier = "GHSA" + match[4:].lower()
        steps.append(_step("public_lookup", f"{value} 공개 정보 찾기", id=f"{kind}:{identifier}"))
    if context.get("instance_control_id") and (HERE.search(text) or WHY.search(text) or page == "control") and not keys:
        steps.append(_step("control_guide", "길잡이 읽기", instance_control_id=context["instance_control_id"]))
    for key in keys[:2]:
        steps.append(_step("control_guide", f"{key} 길잡이 읽기", control_key=key))
    if CONNECTION.search(text):
        steps.append(_step("connection_health", "연결 상태 확인", instance_id=context.get("instance_id", "")))
    if DUE.search(text):
        steps.append(_step("work_queue", "기한 확인", filter="due_soon"))
        steps.append(_step("work_queue", "기한 지난 일 확인", filter="overdue"))
    elif TODAY.search(text) and not keys:
        steps.append(_step("work_queue", "할 일 확인", filter="all"))
    if GUIDE.search(text) or not steps:
        # On a control screen the guideline search stays within that control.
        page_key = (((brief or {}).get("records") or {}).get("guide") or {}).get("control_key") or context.get("control_key") or ""
        control = keys[0] if keys else (page_key if HERE.search(text) or page in {"control", "catalog_control"} else "")
        steps.append(_step("guideline_search", "가이드라인 찾기", query=text[:200], control_key=control))
    if not steps:
        steps.append(_step("page_context", "이 화면 읽기"))
    unique, seen = [], set()
    for step in steps:
        marker = (step["tool"], tuple(sorted(step["args"].items())))
        if marker not in seen:
            seen.add(marker)
            unique.append(step)
    return unique[:5]


def _drafts_from(recorded: list[Any]) -> list[str]:
    out: list[str] = []
    for record in recorded:
        view = record.observation.model if record.observation else {}
        if isinstance(view, dict):
            out += view.get("drafts") or []
            for item in view.get("items") or []:
                out += item.get("drafts") or []
    return out


def draft_step(question: str, recorded: list[Any]) -> dict[str, Any] | None:
    """When the person asks for a draft, prepare the one the guide or queue already offers."""
    if not DRAFT.search(question or "") or any(record.tool == "prepare_draft" for record in recorded):
        return None
    offers = _drafts_from(recorded)
    if not offers:
        return None
    wanted = next((kind for word, kind in DRAFT_WORDS if word in question), None)
    chosen = next((offer for offer in offers if wanted and offer.startswith(wanted + ":")), offers[0])
    kind, target = chosen.split(":", 1)
    return _step("prepare_draft", "초안 준비", kind=kind, target_id=target)


def answer(question: str, recorded: list[Any], brief: dict[str, Any] | None) -> tuple[str, list[str]]:
    """The rule agent's answer in the same shape the model is asked for: what is going on in plain words,
    what it means for the work, then at most three numbered things to do. Technical names only in parentheses."""
    lines: list[str] = []
    todo: list[str] = []
    after: list[str] = []
    follow: list[str] = []
    tools = {record.tool for record in recorded if record.observation is not None}
    for record in recorded:
        if record.observation is None:
            lines.append("기록 하나를 읽지 못했어요. 잠시 뒤 다시 물어봐 주세요.")
            continue
        view = record.observation.model
        if record.tool == "page_context":
            facts = view.get("facts") or []
            # The screen's own facts are the answer only when nothing more specific was read.
            if facts and not tools & {"connection_health", "control_guide", "work_queue"}:
                lines.append(f"{view.get('title') or '이 화면'}에서 먼저 볼 것이에요.")
                lines += [f"- {fact}" for fact in facts[:3]]
        elif record.tool == "control_guide":
            lines.append(view["headline"])
            meaning = next((problem["meaning"] for problem in view.get("problems") or [] if problem.get("meaning")), "")
            if meaning:
                lines.append(f"무슨 뜻이냐면, {meaning}")
            todo += [step for step in view.get("steps") or []][:3]
            if view.get("verify"):
                after.append(f"고친 뒤에는 이렇게 확인돼요: {view['verify']}")
            follow.append(f"{view['control']} 가이드라인 증적 기준 알려줘")
        elif record.tool == "work_queue":
            items = view.get("items") or []
            if not items:
                lines.append("지금 챙길 일은 없어요.")
            else:
                lines.append(f"오늘 먼저 볼 일 {min(len(items), 3)}건이에요. 순서는 기한과 위험도로 정했어요.")
                for item in items[:3]:
                    reason = f": {item['reasons'][0]}" if item.get("reasons") else ""
                    lines.append(f"- {item['control']} {item['title']}{reason}")
                follow.append("1순위 길잡이 보여줘")
        elif record.tool == "connection_health":
            sources = view.get("unstable_sources") or []
            if not sources:
                lines.append("최근 수집에서 연결이 불안정한 원천은 없어요. 자동 확인이 제때 돌고 있어요.")
            else:
                lines.append(f"자동 확인에 쓰는 연결 {len(sources)}곳이 불안정해요. 이 연결에 기대는 통제는 새 정보로 확인하지 못해서 "
                             "판정 보류로 남거나 지난 결과가 그대로 보여요.")
                for group in glossary.group_described(sources):
                    lines.append(f"- {group['names']}: {group['what']}")
                    todo.append(group["step"])
                follow.append(f"{glossary.short_name(sources[0]['plain_name'])} 연결은 누가 고쳐?")
        elif record.tool == "guideline_search":
            passages = view.get("passages") or []
            if passages:
                top = passages[0]
                lines.append(f"GapZer0 가이드라인 「{top['title']}」에 이렇게 나와 있어요.")
                lines.append(top["text"][:260])
            else:
                lines.append("가이드라인에서 맞는 부분을 찾지 못했어요. 통제 번호로 다시 물어봐 주세요.")
        elif record.tool == "public_lookup":
            lines.append(f"공개 취약점 정보 {view.get('id') or ''}를 찾아봤어요. 아래는 공개 자료의 요약이에요.".replace("  ", " "))
            if view.get("summary") or view.get("message"):
                lines.append((view.get("summary") or view.get("message") or "")[:220])
            todo += [step for step in (view.get("steps") or [])][:3]
        elif record.tool == "find_controls":
            controls = view.get("controls") or []
            if controls:
                lines.append("이 질문과 관련된 통제예요.")
                lines += [f"- {item['control_key']} {item['name']}" for item in controls[:3]]
        elif record.tool == "prepare_draft":
            lines.append(f"{view['control']} {view['title']}을 준비했어요. 내용을 확인하고 승인해야 등록되고, 그 전에는 아무것도 바뀌지 않아요.")
    if DRAFT.search(question or "") and "prepare_draft" not in tools and _drafts_from(recorded):
        after.append("초안이 필요하면 길잡이나 오늘 할 일의 초안 버튼을 눌러 주세요.")
    if not lines:
        lines.append("제가 찾을 수 있는 기록이 없었어요. 통제 번호나 화면 이름으로 다시 물어봐 주세요.")
    text = "\n".join(lines)
    if todo:
        text += "\n할 일\n" + "\n".join(f"{index}. {step}" for index, step in enumerate(todo[:3], start=1))
    if after:
        text += "\n" + "\n".join(after)
    return text[:1800], follow[:3] or (brief or {}).get("suggestions", [])[:2]
