"""Named, counted explanations built from the authorized DB snapshot, not a model."""
import re
import unicodedata

EVENT_LABELS = {
    "evidence_submitted": "증적 제출", "evidence_reviewed": "증적 검토",
    "test_completed": "시험 완료", "failure_assessed": "실패 후속 검토",
    "issue_created": "개선과제 등록", "issue_workstream_changed": "개선 업무 변경",
    "issue_status_changed": "개선 상태 변경", "retest_completed": "재시험 완료",
    "automated_retest_requested": "자동 재시험 요청", "exception_status_changed": "예외 상태 변경",
    "evidence.uploaded": "증적 업로드", "evidence.linked": "증적 연결",
    "evidence.unlinked": "증적 연결 해제", "evidence.reviewed": "증적 검토",
    "evidence_request.created": "증적 요청 등록", "verification.snapshot_collected": "검증 결과 저장",
}
STATE_LABELS = {
    "passed": "통과", "failed": "실패", "blocked": "실행 차단", "inconclusive": "평가 불가",
    "draft": "작성 중", "open": "진행 대기", "submitted": "제출 완료", "in_review": "검토 중",
    "rejected": "반려", "in_progress": "진행 중", "pending_retest": "재시험 대기",
    "pending_approval": "승인 대기", "active": "승인 후 유효",
}
SECTION_SOURCES = {
    "evidence": ("evidence", "requests"), "verification": ("verification",),
    "improvement": ("issues", "exceptions"), "history": ("history", "audit"),
}
SOURCE_NAMES = {"evidence": "증적", "requests": "증적 요청", "verification": "최신 완료 시험",
                "issues": "개선과제", "exceptions": "예외"}
ATTENTION_STATES = {"needs_review", "failed", "blocked", "inconclusive", "rejected", "pending_retest"}


def display_name(value):
    """Only display a bounded name locally; never forward it to the provider."""
    if not isinstance(value, str):
        return ""
    value = "".join(" " if unicodedata.category(char).startswith("C") else char for char in value)
    value = re.sub(r"https?://\S+|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[가림]", value)
    value = re.sub(r"(?i)\b(api[_ -]?key|password|secret|token)\s*[:=]\s*\S+", "[가림]", value)
    value = re.sub(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|\bsk-[A-Za-z0-9_-]+", "[가림]", value)
    value = " ".join(value.split()).replace("‘", "").replace("’", "")
    return value[:97] + "…" if len(value) > 100 else value


def _named(name, count, unit="건"):
    return (f"‘{name}’" if name else "이름 미등록 기록") + (f" 외 {count - 1}{unit}" if count > 1 else "")


def control_details(snapshot, references):
    """Count each source/state separately; a source count is never a check count."""
    reference_by_record = {(ref["record_type"], ref["record_id"]): token for token, ref in references.items()}
    result = {}
    for section, sources in SECTION_SOURCES.items():
        lines = []
        for source in sources:
            data = snapshot["sources"].get(source)
            if not data:
                continue
            grouped = {}
            for record in data["records"]:
                state = ("usable" if record.get("usable") else "needs_review") if source == "evidence" else record.get("status")
                grouped.setdefault(state, []).append(record)
            for state, rows in sorted(grouped.items(), key=lambda item: (item[0] not in ATTENTION_STATES, str(item[0]))):
                record = rows[0]
                token = reference_by_record[(source, str(record["id"]))]
                count = data.get("group_counts", {}).get(state, len(rows))
                named = _named(display_name(record.get("title")), count)
                if source in {"history", "audit"}:
                    event = EVENT_LABELS.get(state, "변경 기록")
                    text = f"{event} {named}이 기록되어 있습니다."
                elif source == "evidence":
                    outcome = "검토 승인·유효기간 등 사용 가능 조건을 충족했습니다" if state == "usable" else "검토·유효기간 등 사용 가능 조건을 충족하지 못했습니다"
                    text = f"증적 {named}: {outcome}."
                elif source == "exceptions":
                    title = display_name(record.get("title"))
                    subject = f"‘{title}’ 관련 예외" if title else "관련 과제 미등록 예외"
                    subject += f" 외 {count - 1}건" if count > 1 else ""
                    text = f"{subject}: {STATE_LABELS.get(state, '상태 확인 필요')} 상태입니다."
                else:
                    text = f"{SOURCE_NAMES[source]} {named}: {STATE_LABELS.get(state, '상태 확인 필요')} 상태입니다."
                if "group_counts" not in data and data["count"] > len(data["records"]):
                    text = "확인한 근거 중 " + text
                lines.append({"text": text, "reference_ids": [token]})
                if source == "verification":
                    for group in sorted(record.get("source_groups", []), key=lambda item: (item["status"] not in ATTENTION_STATES, item["status"])):
                        name = _named(display_name(group["title"]), group["count"], "개 소스")
                        lines.append({"text": f"검증 소스 {name}: {STATE_LABELS.get(group['status'], '상태 확인 필요')} 상태입니다.", "reference_ids": [token]})
        result[section] = {"details": lines[:8], "details_truncated": len(lines) > 8}
    return result
