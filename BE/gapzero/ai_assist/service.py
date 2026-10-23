"""Normalize facts, ground citations and keep model prose separate from facts."""
from datetime import datetime, timezone
import json
import re
import unicodedata

from gapzero.errors import ApiProblem
from .provider import OpenAIResponsesProvider
from .details import control_details, display_name
from .usage import KST

CONTROL_KEYS = ("evidence", "verification", "improvement", "history")
INSTANCE_KEYS = ("attention", "recent_changes", "upcoming_actions", "priority_controls")
STATUS_VALUES = {
    "available", "pending", "quarantined", "unavailable", "accepted", "rejected", "needs_information",
    "draft", "open", "submitted", "in_review", "cancelled", "planned", "running", "passed", "failed",
    "blocked", "inconclusive", "in_progress", "pending_retest", "pending_approval", "active", "needs_review",
    "evidence_submitted", "evidence_reviewed", "test_completed", "failure_assessed", "issue_created",
    "issue_workstream_changed", "issue_status_changed", "retest_completed", "automated_retest_requested", "exception_status_changed",
    "evidence.uploaded", "evidence.linked", "evidence.unlinked", "evidence_request.created",
    "overdue_issue", "failed_test", "open_issue", "open_evidence_request",
}
SOURCE_LABELS = {"evidence": "증적 연결", "requests": "증적 요청", "verification": "시험",
                 "issues": "개선과제", "exceptions": "예외", "history": "변경 이력", "audit": "감사 이력", "priority_controls": "우선 통제"}


def prepare(snapshot):
    keys = CONTROL_KEYS if snapshot["kind"] == "control" else INSTANCE_KEYS
    sections = {key: {"facts": {}, "records": []} for key in keys}
    references, facts = {}, {}
    for source, data in snapshot["sources"].items():
        facts[source] = {k: v for k, v in data.items() if k not in {"records", "group_counts"}}
        for record in data["records"]:
            reference_id = "r" + str(len(references) + 1)
            tab = "evidence" if source in {"evidence", "requests"} else "test" if source == "verification" else "issue" if source in {"issues", "exceptions"} else "history" if source in {"history", "audit"} else "overview"
            references[reference_id] = {
                "record_type": source, "record_id": str(record["id"]), "control_id": record["control_id"],
                "label": SOURCE_LABELS[source] + " · " + (display_name(record.get("title")) or str(record["id"])),
                "href": "/control-items/" + record["control_id"] + "?tab=" + tab,
                "recorded_at": record.get("at"), "state": record.get("status") if record.get("status") in STATUS_VALUES else "record_changed",
                "due_at": record.get("due_at") or record.get("valid_until"),
            }
            if source == "evidence":
                references[reference_id].update(evidence_version_id=record.get("version_id"), usable=bool(record.get("usable")),
                                                review_status=record.get("review_status") if record.get("review_status") in STATUS_VALUES else None)
            # Only bounded canonical metadata goes to the provider. IDs, people,
            # free-text titles, findings, descriptions and event bodies stay out.
            normalized = {"reference_id": reference_id, "status": references[reference_id]["state"]}
            for field in ("at", "completed_at", "due_at", "valid_until", "usable", "review_status"):
                if field in record:
                    normalized[field] = (record[field] if field != "review_status" or record[field] in STATUS_VALUES else None)
            if snapshot["kind"] == "control":
                destinations = ["evidence" if source in {"evidence", "requests"} else "verification" if source == "verification" else "improvement" if source in {"issues", "exceptions"} else "history"]
            else:
                destinations = []
                if source in {"history", "audit"}:
                    destinations.append("recent_changes")
                elif source == "priority_controls":
                    destinations.append("priority_controls")
                else:
                    if (source in {"requests", "issues", "exceptions"}
                            or source == "verification" and normalized["status"] in {"failed", "blocked", "inconclusive"}
                            or source == "evidence" and not record.get("usable")):
                        destinations.append("attention")
                    due = record.get("due_at")
                    if source in {"evidence", "requests", "issues", "exceptions"} and due and (datetime.fromisoformat(snapshot["window"]["upcoming_from"])
                                <= datetime.fromisoformat(due).astimezone(KST)
                                < datetime.fromisoformat(snapshot["window"]["upcoming_until"])):
                        destinations.append("upcoming_actions")
            for destination in destinations:
                sections[destination]["records"].append(normalized)
        # Aggregate counts include rows omitted by the sample cap. Do not sum
        # linked evidence, requests and history into a fabricated control score.
        if snapshot["kind"] == "control":
            key = "evidence" if source in {"evidence", "requests"} else "verification" if source == "verification" else "improvement" if source in {"issues", "exceptions"} else "history"
            sections[key]["facts"][source] = facts[source]
        else:
            for key in keys:
                sections[key]["facts"][source] = facts[source]
    return sections, references, facts


# Numbers must come from the server. Korean numerals followed by a counter are
# numbers too, and NFKC folds full-width digits before the check.
NUMBER_PATTERN = re.compile(
    r"[0-9<>]|https?://"
    r"|(?<![가-힣])(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|스무|스물|서른|마흔|쉰"
    r"|[일이삼사오육칠팔구]?(?:십|백|천|만)[일이삼사오육칠팔구]?)\s*(?:건|개|명|곳|가지)",
    re.IGNORECASE,
)
# New judgments (pass/compliance) are the people's and the rules' to make.
JUDGMENT_PATTERN = re.compile(r"준수|불합격|합격|인증\s*(완료|획득)|감사\s*통과|충족|적합|부합|문제\s*(없|이\s*없)|이상\s*없|안전합니다|통과했")


def unsafe_text(text):
    folded = unicodedata.normalize("NFKC", text)
    return bool(NUMBER_PATTERN.search(folded) or JUDGMENT_PATTERN.search(folded))


def validate_output(output, sections):
    invalid = ApiProblem(502, "AI_INVALID_OUTPUT", "AI 응답의 구조 또는 근거를 검증하지 못했습니다. 결과는 표시하지 않습니다.")
    if not isinstance(output, dict) or set(output) != set(sections):
        raise invalid
    result = {}
    for key, section in sections.items():
        allowed = {record["reference_id"] for record in section["records"]}
        value = output[key]
        if (not isinstance(value, dict) or set(value) != {"summary", "reference_ids"}
                or not isinstance(value["summary"], str) or not isinstance(value["reference_ids"], list)
                or any(not isinstance(ref, str) for ref in value["reference_ids"])):
            raise invalid
        text, refs = value["summary"].strip(), value["reference_ids"]
        if len(refs) > 6 and len(set(refs)) == len(refs) and not set(refs) - allowed:
            refs = refs[:6]  # every citation is valid; show the first six instead of discarding the answer
        if (len(text) > 400 or len(refs) > 6 or len(set(refs)) != len(refs)
                or set(refs) - allowed or allowed and (not refs or not text)
                # An empty section is always shown as the fixed "확인 가능한 기록 없음"; a model that says so in its own
                # words ("기록이 없습니다") is not wrong, so only a citation there is rejected.
                or not allowed and refs
                or allowed and unsafe_text(text)
                or allowed and len([sentence for sentence in re.split(r"[.!?\n]+", text) if sentence.strip()]) > 2):
            raise invalid
        result[key] = {"summary": text if allowed else "확인 가능한 기록 없음", "reference_ids": refs}
    return result


def generate(snapshot, settings, provider, usage, actor_id, key):
    sections, references, facts = prepare(snapshot)
    # A catalogue alone is not operational evidence. Empty priority rows cannot
    # trigger a paid request on an otherwise empty instance.
    has_records = any(data["count"] for name, data in snapshot["sources"].items() if name != "priority_controls")
    if not has_records:
        output = {name: {"summary": "확인 가능한 기록 없음", "reference_ids": []} for name in sections}
        status = "insufficient_data"
    else:
        def payload_size():
            # Bound the complete wire request, including escaped JSON, fixed
            # instructions/schema and a conservative message-framing allowance.
            return 1024 + len(json.dumps(OpenAIResponsesProvider.body(settings, sections), ensure_ascii=False).encode("utf-8"))
        # Keep aggregate facts intact while reducing the bounded record samples.
        # Oldest / lowest-priority rows disappear first; at least one citation
        # per nonempty section remains. Counts are never recomputed from samples.
        while payload_size() > settings.input_bytes:
            largest = max(sections.values(), key=lambda item: len(item["records"]))
            if len(largest["records"]) <= 1:
                raise ApiProblem(422, "AI_INPUT_LIMIT", "요약 입력이 설정 한도를 넘었습니다. 입력 한도를 확인하세요.")
            dropped = largest["records"].pop()
            facts[references[dropped["reference_id"]]["record_type"]]["truncated"] = True
        usage.reserve(actor_id, key, snapshot["kind"], snapshot["target_id"], settings)
        state = "failed"
        try:
            output = validate_output(provider.generate(settings, sections), sections)
            state = "complete"
        finally:
            try:
                usage.finish(actor_id, key, state)
            except Exception:
                # Reservation remains charged and its lease expires. Do not
                # retry the model or leak result content into logs.
                pass
        status = "partial" if snapshot["unavailable_sources"] else "complete"
    if snapshot["kind"] == "control":
        for name, details in control_details(snapshot, references).items():
            output[name].update(details)
    used = {ref for section in output.values() for ref in section["reference_ids"]}
    used.update(ref for section in output.values() for detail in section.get("details", []) for ref in detail["reference_ids"])
    section_sources = ({"evidence": {"evidence", "requests"}, "verification": {"verification"},
                        "improvement": {"issues", "exceptions"}, "history": {"history", "audit"}}
                       if snapshot["kind"] == "control" else
                       {"attention": {"evidence", "requests", "verification", "issues", "exceptions"},
                        "recent_changes": {"history", "audit"}, "upcoming_actions": {"evidence", "requests", "issues", "exceptions"},
                        "priority_controls": {"priority_controls"}})
    for name, section in output.items():
        if not section["reference_ids"] and section_sources[name] & set(snapshot["unavailable_sources"]):
            section["summary"] = "일부 자료 소스를 조회할 수 없어 상태를 확인할 수 없습니다."
    return {"status": status, "target_id": snapshot["target_id"], "generated_at": datetime.now(timezone.utc).isoformat(),
            "data_as_of": snapshot["data_as_of"], "sections": output,
            "references": {ref: references[ref] for ref in used}, "facts": facts,
            "unavailable_sources": snapshot["unavailable_sources"], "window": snapshot["window"]}
