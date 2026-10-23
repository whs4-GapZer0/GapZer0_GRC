"""The rule agent: the same tools and visible steps, planned and written without a model.

Used when AI is off, over its limit or failing. It understands control keys
(with or without a Korean particle after them), public identifiers, "이 화면",
"아까 그거", deadlines, evidence, connection health, drafts, greetings and
guideline questions; anything else gets the page and the guideline.

The answer is written once per kind of record: several work-queue reads (for
example 기한 지난 일 and 기한이 다가오는 일) become one block in which every item
appears once, never one block per read.
"""
from __future__ import annotations

import re
from typing import Any

from .. import glossary
from .tools import QUEUE_PLAIN

# ASCII edges instead of \b: Hangul counts as a word character, so "IAM-C-03은" would not match \b...\b.
CONTROL = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]{3})-([CELcel])-([0-9]{2})(?![A-Za-z0-9])")
PUBLIC = re.compile(r"(?<![A-Za-z0-9])(CVE-\d{4}-\d{4,7}|GHSA(?:-[23456789cfghjmpqrvwx]{4}){3}|CWE-\d{1,5})(?![A-Za-z0-9])", re.IGNORECASE)
HERE = re.compile(r"이 화면|여기|이거|이것|이 통제|이 증적|이 인스턴스|지금 보는|현재 화면")
REFER = re.compile(r"아까|방금|그거|그것|저거")
CONNECTION = re.compile(r"연결|연동|불안정|수집|커넥터|끊")
DUE = re.compile(r"기한|마감|이번 주|만료|늦")
EVIDENCE = re.compile(r"증적|증거")
TODAY = re.compile(r"뭐부터|오늘|우선|할 일|급한|먼저")
URGENT = re.compile(r"급해|급한|먼저|우선")
GUIDE = re.compile(r"가이드|뜻|뭐야|무엇|용어|어떻게|방법|기준|이행|차이")
# "감사" alone is an audit and "하이" starts 하이브리드: only the thanking forms and real greetings count.
GREETING = re.compile(r"^\s*(?:안녕|헬로|반가워|반갑|고마워|고맙|감사(?:합니다|해요|해)|하이(?:\s|$|~|!)|hi\b|hello\b)", re.IGNORECASE)
DRAFT = re.compile(r"초안|등록해|요청해|만들어|넘겨|예외")
WHY = re.compile(r"왜|원인|이유|실패")
FIND = re.compile(r"(어떤|무슨|어느|관련(된)?|해당(하는)?)\s*통제|통제\s*(번호|가 뭐|는 뭐)")
CERTIFY = re.compile(r"인증.{0,12}(통과|받을 수|딸 수|가능)|통과할 수|합격|심사.{0,8}(통과|붙)")
CERTIFY_NOTE = ("인증 심사를 통과할지는 제가 판단할 수 없어요. 판정은 GapZer0의 자동 확인과 심사에서 정해지고, "
                "저는 남은 일을 정리해 드릴 수 있어요.")
DRAFT_WORDS = (("예외", "exception_from_alert"), ("재시험", "retest_request"), ("시작", "issue_start"), ("증적", "evidence_request"),
               ("개선", "issue_from_alert"))
DRAFT_PLAIN = {"issue_from_alert": "개선과제", "exception_from_alert": "예외 검토", "issue_start": "조치 시작", "retest_request": "재시험 요청",
               "evidence_request": "증적 요청"}
# When the asked-for draft is not on offer, the next step of the same work is: an existing 개선과제 is started or retested.
DRAFT_ALTERNATES = {"issue_from_alert": ("issue_start", "retest_request")}
EXCEPTION_HOWTO = re.compile(r"예외.*(어떻게|방법|하려면|절차)|(어떻게|방법).*예외")
QUEUE_ORDER = ("all", "overdue", "due_soon", "retest", "failures", "evidence", "reviews")
QUEUE_LABEL = {"overdue": "기한 지난 일 확인", "due_soon": "기한이 다가오는 일 확인", "evidence": "증적 할 일 확인", "all": "할 일 확인"}
INTRO = ("안녕하세요, 비서냥이에요. 지금 보는 화면과 기록을 읽고, 할 일과 고치는 방법을 쉬운 말로 정리해 드려요.\n"
         "이렇게 물어보면 돼요.\n- 오늘 뭐부터 하면 돼?\n- IAM-C-03 왜 실패했어?\n- 연결이 불안정한 거 있어?\n- 이 통제 증적 기준이 뭐야?")
INTRO_NEXT = ["오늘 뭐부터 하면 돼?", "연결이 불안정한 거 있어?"]
EXCEPTION_HELP = ("예외는 통제의 검증 경고마다 요청해요. 개선·예외 화면에서 그 경고의 '예외 처리'를 누르고 예외 유형(위험수용·보상통제)과 "
                  "재검토일·만료일을 적으면 승인 대기로 등록돼요. 승인되면 만료일까지 그 통제는 이행률 계산에서 빠져요.\n"
                  "'SNS-C-01 예외 초안 만들어 줘'처럼 통제 번호와 함께 물어보면 제가 예외 검토 초안을 준비할게요. 승인 전에는 아무것도 바뀌지 않아요.")


def _step(tool: str, label: str, **args: str) -> dict[str, Any]:
    return {"tool": tool, "label": label, "args": {key: value for key, value in args.items() if value}}


def is_greeting(question: str) -> bool:
    text = question or ""
    return bool(GREETING.search(text)) and len(text.strip()) <= 20 and not (CONTROL.search(text) or PUBLIC.search(text))


def _evidence_question(text: str) -> bool:
    """Asking what evidence is expected, not when evidence expires."""
    return bool(EVIDENCE.search(text)) and not DUE.search(text) and not WHY.search(text)


def plan(question: str, context: dict[str, Any], brief: dict[str, Any] | None, focus: list[str]) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    text = question or ""
    context = context or {}
    page = context.get("page", "other")
    if is_greeting(text):
        return [_step("page_context", "이 화면 읽기")]
    keys = list(dict.fromkeys(f"{a}-{b}-{c}".upper() for a, b, c in CONTROL.findall(text)))
    on_record = bool(context.get("instance_control_id"))
    if not keys and not on_record and HERE.search(text) and context.get("control_key"):
        keys = [context["control_key"]]
    own_subject = bool(TODAY.search(text) or DUE.search(text) or CONNECTION.search(text))  # "아까 그거 말고 오늘 할 일 알려줘"
    referred = not keys and not on_record and bool(REFER.search(text)) and bool(focus) and not own_subject
    if referred:
        keys = focus[:1]  # "아까 그거": the control the last answers were about
    publics = PUBLIC.findall(text)[:2]
    if EXCEPTION_HOWTO.search(text) and not keys and not on_record:
        return [_step("page_context", "이 화면 읽기")]  # how GapZer0 handles exceptions: answered from the rules, not a guideline passage
    if FIND.search(text) and not keys:
        steps.append(_step("find_controls", "관련 통제 찾기", query=text[:200]))
    if HERE.search(text) or page in {"internal_management", "evidence", "improvements", "instance", "audit_package"} and not keys:
        steps.append(_step("page_context", "이 화면 읽기"))
    for match in publics:
        value = match.upper()
        kind = "cve" if value.startswith("CVE") else "ghsa" if value.startswith("GHSA") else "cwe"
        identifier = value if kind != "cwe" else value.removeprefix("CWE-")
        if kind == "ghsa":
            identifier = "GHSA" + match[4:].lower()
        steps.append(_step("public_lookup", f"{value} 공개 정보 찾기", id=f"{kind}:{identifier}"))
    if on_record and (HERE.search(text) or WHY.search(text) or page == "control") and not keys:
        steps.append(_step("control_guide", "길잡이 읽기", instance_control_id=context["instance_control_id"]))
    for key in keys[:2]:
        steps.append(_step("control_guide", f"{key} 길잡이 읽기", control_key=key))
    if CONNECTION.search(text):
        steps.append(_step("connection_health", "연결 상태 확인", instance_id=context.get("instance_id", "")))
    if DUE.search(text):
        if EVIDENCE.search(text):
            steps.append(_step("work_queue", QUEUE_LABEL["evidence"], filter="evidence"))
        else:
            steps.append(_step("work_queue", QUEUE_LABEL["overdue"], filter="overdue"))
            steps.append(_step("work_queue", QUEUE_LABEL["due_soon"], filter="due_soon"))
    elif (TODAY.search(text) and not keys) or (len(keys) >= 2 and URGENT.search(text)) or CERTIFY.search(text):
        steps.append(_step("work_queue", QUEUE_LABEL["all"], filter="all"))
    wants_guide = bool(GUIDE.search(text)) or referred or (_evidence_question(text) and bool(keys or on_record or page in {"control", "catalog_control"}))
    if publics and not re.search(r"가이드|증적|기준|이행", text):
        wants_guide = False  # how to fix a CVE comes from its public record, not from a guideline passage that happens to say 어떻게
    if FIND.search(text) and not keys or CERTIFY.search(text):
        wants_guide = False
    if wants_guide or not steps:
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


def wanted_draft(question: str) -> str | None:
    return next((kind for word, kind in DRAFT_WORDS if word in (question or "")), None)


def draft_step(question: str, recorded: list[Any]) -> dict[str, Any] | None:
    """When the person asks for a draft, prepare the one the guide or queue already offers."""
    if not DRAFT.search(question or "") or any(record.tool == "prepare_draft" for record in recorded):
        return None
    offers = _drafts_from(recorded)
    if not offers:
        return None
    wanted = wanted_draft(question)
    if wanted:
        kinds = (wanted, *DRAFT_ALTERNATES.get(wanted, ()))
        chosen = next((offer for kind in kinds for offer in offers if offer.startswith(kind + ":")), None)
        if chosen is None:
            return None  # never prepare a different kind of change than the one asked for
    else:
        chosen = offers[0]
    kind, target = chosen.split(":", 1)
    return _step("prepare_draft", "초안 준비", kind=kind, target_id=target)


def excerpt(text: str, limit: int = 260) -> str:
    """Whole sentences up to ``limit`` characters; a cut sentence ends with '…' instead of a broken word."""
    text = re.sub(r"[ \t]+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    out = ""
    for sentence in re.split(r"(?<=[.!?])\s+", text):  # "필요 " is not a sentence end; "요." is
        if len(out) + len(sentence) + 1 > limit:
            break
        out = f"{out} {sentence}".strip()
    return out or text[: limit - 1].rstrip() + "…"


def _queue_block(records: list[Any]) -> tuple[list[str], str | None]:
    """Every work-queue read as one block: a line per filter, each item listed once, overdue before due soon."""
    views: dict[str, dict[str, Any]] = {}
    for record in records:
        views.setdefault(record.args.get("filter") or "all", record.observation.model or {})
    filters = ["all"] if "all" in views else [name for name in QUEUE_ORDER if name in views]
    lines: list[str] = []
    empty: list[str] = []
    shown: set[str] = set()
    first: str | None = None
    for name in filters:
        view = views[name]
        items = [item for item in view.get("items") or [] if item.get("ref") not in shown]
        total = int(view.get("total", len(view.get("items") or [])))
        if not total:
            empty.append(name)
            continue
        plain = QUEUE_PLAIN.get(name, "할 일")
        if name == "all":
            lines.append(f"할 일 {total}건 중 먼저 볼 {min(total, 3)}건이에요. 순서는 기한과 위험도로 정했어요.")
        else:
            lines.append(f"{glossary.josa(plain, '이', '가')} {total}건 있어요.")
        for item in items[:3]:
            shown.add(item.get("ref"))
            reason = f": {item['reasons'][0]}" if item.get("reasons") else ""
            lines.append(f"- {item['control']} {item['title']}{reason}")
        if total > 3:
            lines.append(f"- 나머지 {total - 3}건은 오늘 할 일에서 볼 수 있어요.")
        first = first or (items[0]["control"] if items and items[0].get("control") else None)
    if empty:
        if filters == ["all"]:
            lines.insert(0, "지금 챙길 일은 없어요.")
        elif len(empty) == len(filters):
            names = "이나 ".join(QUEUE_PLAIN.get(name, "할 일") for name in empty)
            lines.insert(0, f"{glossary.josa(names, '은', '는')} 지금 없어요.")
        else:
            for name in empty:
                lines.insert(0, f"{glossary.josa(QUEUE_PLAIN.get(name, '할 일'), '은', '는')} 없어요.")
    return lines, first


def _rank_line(guides: list[dict[str, Any]], queue: list[Any]) -> str | None:
    """'TVM-C-01이랑 IAM-C-03 중에 뭐가 급해?': compare the controls' places in the rule-ordered queue."""
    ranks: dict[str, int] = {}
    for record in queue:
        for item in (record.observation.model or {}).get("items") or []:
            if item.get("control") and item["control"] not in ranks:
                ranks[item["control"]] = int(item.get("rank") or 0)
    keys = list(dict.fromkeys(view["control"] for view in guides))
    known = [key for key in keys if key in ranks]
    if len(known) < 2:
        missing = [key for key in keys if key not in ranks]
        if missing and known:
            return f"오늘 할 일 순서로는 {glossary.josa(known[0], '이', '가')} 먼저예요({ranks[known[0]]}위). {', '.join(missing)}에는 지금 걸린 할 일이 없어요."
        if missing:
            return (f"{glossary.josa(' · '.join(missing), '은', '는')} 지금 오늘 할 일에 걸린 항목이 없어서 순서로는 비교할 수 없어요. "
                    "위의 상태를 보고 판정이 나쁜 쪽부터 보면 돼요.")
        return None
    known.sort(key=lambda key: ranks[key])
    return (f"오늘 할 일 순서로는 {glossary.josa(known[0], '이', '가')} {ranks[known[0]]}위, {known[1]} {ranks[known[1]]}위라서 "
            f"{glossary.josa(known[0], '을', '를')} 먼저 보면 돼요. 순서는 기한과 위험도로 정했어요.")


def answer(question: str, recorded: list[Any], brief: dict[str, Any] | None) -> tuple[str, list[str]]:
    """The rule agent's answer in the same shape the model is asked for: what is going on in plain words,
    what it means for the work, then at most three numbered things to do. Technical names only in parentheses."""
    lead: list[str] = []
    lines: list[str] = []
    todo: list[str] = []
    after: list[str] = []
    follow: list[str] = []
    read = [record for record in recorded if record.observation is not None]
    tools = {record.tool for record in read}
    evidence_question = _evidence_question(question or "")
    guides = [record.observation.model for record in read if record.tool == "control_guide"]
    queue = [record for record in read if record.tool == "work_queue"]
    compare = len({view["control"] for view in guides}) >= 2
    for record in recorded:
        if record.observation is not None:
            continue
        key = record.args.get("control_key")
        if record.tool == "control_guide" and key and "not in the person's instances" in (record.error or ""):
            lines.append(f"{glossary.josa(key, '은', '는')} 내가 볼 수 있는 인스턴스에 없는 통제라서 길잡이는 열 수 없어요.")
        elif record.tool == "prepare_draft" and getattr(record, "failure", "unavailable") == "unavailable":
            lines.append(f"초안을 준비하지 못했어요. {record.error or '잠시 뒤 다시 시도해 주세요.'}".strip())
        elif getattr(record, "failure", "unavailable") == "unavailable" and not any("읽지 못했어요" in line for line in lines):
            lines.append("기록 하나를 읽지 못했어요. 잠시 뒤 다시 물어봐 주세요.")
    if is_greeting(question):
        return INTRO, INTRO_NEXT
    if EXCEPTION_HOWTO.search(question or "") and not guides:
        return EXCEPTION_HELP, (brief or {}).get("suggestions", [])[:2]
    written: set[Any] = set()
    for record in read:
        view = record.observation.model
        # Each record is written once, however often it was read: after a model run falls back here, the model's
        # reads and the rule plan's reads can cover the same control, guideline question or identifier.
        if record.tool == "guideline_search" and not (view.get("passages") or []):
            continue
        same = {"control_guide": view.get("control"), "public_lookup": view.get("id"),
                "prepare_draft": (view.get("kind"), view.get("control"))}.get(record.tool, "")
        if (record.tool, same) in written:
            continue
        written.add((record.tool, same))
        if record.tool == "page_context":
            facts = view.get("facts") or []
            # The screen's own facts are the answer only when nothing more specific was read.
            if facts and not tools & {"connection_health", "control_guide", "work_queue"}:
                lines.append(f"{view.get('title') or '이 화면'}에서 먼저 볼 것이에요.")
                lines += [f"- {fact}" for fact in facts[:3]]
        elif record.tool == "control_guide":
            lines.append(view["headline"])
            if compare or evidence_question:
                follow.append(f"{view['control']} 어떻게 고쳐?")
                continue
            meaning = next((problem["meaning"] for problem in view.get("problems") or [] if problem.get("meaning")), "")
            if meaning:
                lines.append(f"무슨 뜻이냐면, {meaning}")
            todo += [step for step in view.get("steps") or []][:3]
            if view.get("verify"):
                after.append(f"고친 뒤에는 이렇게 확인돼요: {view['verify']}")
            follow.append(f"{view['control']} 가이드라인 증적 기준 알려줘")
        elif record.tool == "work_queue":
            if record is not queue[0]:
                continue  # all queue reads are written once, at the first one
            if compare:
                rank = _rank_line(guides, queue)
                if rank:
                    lines.append(rank)
                continue
            block, first = _queue_block(queue)
            lines += block
            if first:
                follow.append(f"{first} 어떻게 고쳐?")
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
            if not passages:
                continue  # said below only when nothing else answered
            top = passages[0]
            if evidence_question:
                top = next((passage for passage in passages if passage.get("section") == "Evidence"), top)
            if top.get("section") == "Evidence":
                key = top.get("control") or top["title"].split()[0]
                # The evidence names only ("네트워크 구성도 및 접속 경로 현황"); the explanations are on the cited page.
                names = [line.split(":", 1)[0].strip() for line in top["text"].splitlines() if ":" in line]
                block = [f"GapZer0 가이드라인에 나온 {key} 증적이에요. 자세한 기준은 근거의 가이드라인 링크에 있어요."]
                block += [f"- {name}" for name in names[:6]]
            else:
                block = [f"GapZer0 가이드라인 「{top['title']}」에 이렇게 나와 있어요.", excerpt(top["text"])]
            (lead if evidence_question else lines).extend(block)
        elif record.tool == "public_lookup":
            name = view.get("id") or "공개 취약점"
            lines.append(f"공개 취약점 정보 {glossary.josa(name, '을', '를')} 찾아봤어요. 아래는 공개 자료의 요약이에요.")
            if view.get("summary") or view.get("message"):
                lines.append(excerpt(view.get("summary") or view.get("message") or "", 220))
            todo += [step for step in (view.get("steps") or [])][:3]
        elif record.tool == "find_controls":
            controls = view.get("controls") or []
            if controls:
                lines.append("이 질문과 관련된 통제예요.")
                lines += [f"- {item['control_key']} {item['name']}" for item in controls[:3]]
        elif record.tool == "prepare_draft":
            wanted = wanted_draft(question)
            if wanted and view.get("kind") != wanted:
                lines.append(f"{view['control']}에는 이미 {glossary.josa(DRAFT_PLAIN[wanted], '이', '가')} 있어서, 다음 단계인 {DRAFT_PLAIN.get(view.get('kind'), '')} 초안을 준비했어요.")
            lines.append(f"{view['control']} {glossary.josa(view['title'], '을', '를')} 준비했어요. 내용을 확인하고 승인해야 등록되고, 그 전에는 아무것도 바뀌지 않아요.")
    if compare and not queue:
        lines.append("어느 쪽이 먼저인지는 기한과 위험도로 정한 오늘 할 일 순서를 보면 돼요.")
    if DRAFT.search(question or "") and not any(record.tool == "prepare_draft" for record in recorded):
        wanted = wanted_draft(question)
        if wanted and guides:
            keys = ", ".join(view["control"] for view in guides)
            lead.append(f"{keys}에는 지금 {DRAFT_PLAIN[wanted]} 초안을 만들 수 있는 항목이 없어요. 길잡이에 보이는 초안 버튼만 쓸 수 있어요.")
        elif _drafts_from(recorded):
            after.append("초안이 필요하면 길잡이나 오늘 할 일의 초안 버튼을 눌러 주세요.")
    if CERTIFY.search(question or ""):
        lead.insert(0, CERTIFY_NOTE)
    lines = lead + lines
    if not lines and "guideline_search" in tools:
        lines.append("가이드라인에서 맞는 부분을 찾지 못했어요. 통제 번호(예: IAM-C-03)나 화면 이름을 넣어 다시 물어봐 주세요.")
    if not lines:
        lines.append("제가 찾을 수 있는 기록이 없었어요. 통제 번호나 화면 이름으로 다시 물어봐 주세요.")
    text = "\n".join(lines)
    if todo:
        text += "\n할 일\n" + "\n".join(f"{index}. {step}" for index, step in enumerate(todo[:3], start=1))
    if after:
        text += "\n" + "\n".join(after)
    follow = list(dict.fromkeys(follow))
    return text[:1800], follow[:3] or (brief or {}).get("suggestions", [])[:2]
