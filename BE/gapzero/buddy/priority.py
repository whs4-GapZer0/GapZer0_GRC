"""Rule-based priority: what comes first, and why. No model is involved.

Scores are explainable sums of a base weight per signal plus urgency,
severity, certification relevance and age. Every added point carries a short
reason chip, so the person can see why an item is ranked where it is.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from .guards import cve_ids

KST = timezone(timedelta(hours=9))
TOP = 3
RETURNED = 10

KINDS: dict[str, tuple[int, str]] = {
    "issue_overdue": (60, "기한 지난 개선과제"),
    "retest_overdue": (58, "재시험 기한 초과"),
    "failure_unassessed": (50, "후속 판정이 필요한 실패"),
    "request_overdue": (48, "기한 지난 증적 요청"),
    "evidence_expired": (45, "만료된 증적"),
    "exception_overdue": (44, "재검토일 지난 예외"),
    "retest_due_soon": (40, "재시험 기한 임박"),
    "issue_due_soon": (38, "기한 다가오는 개선과제"),
    "evidence_expiring": (35, "만료 임박 증적"),
    "changes_needed": (32, "보완 요청받은 증적"),
    "request_due_soon": (30, "증적 요청 기한 임박"),
    "exception_expiring": (30, "예외 재검토 임박"),
    "review_needed": (28, "검토할 증적"),
    "judgment_pending": (25, "판정 보류"),
    "retest_waiting": (22, "재시험 대기"),
    "request_open": (20, "열린 증적 요청"),
    "issue_open": (18, "진행 중 개선과제"),
}
OVERDUE_KINDS = {"issue_overdue", "retest_overdue", "request_overdue", "evidence_expired", "exception_overdue"}
RETEST_KINDS = {"retest_overdue", "retest_due_soon", "retest_waiting"}
SOON_KINDS = {"issue_due_soon", "evidence_expiring", "request_due_soon", "exception_expiring"}
REVIEW_KINDS = {"review_needed", "changes_needed"}
TABS = {"issues": "issue", "retests": "issue", "alerts": "test", "requests": "evidence",
        "evidence": "evidence", "exceptions": "issue", "pending_judgments": "test"}


@dataclass
class Clock:
    now: datetime

    @property
    def today(self):
        return self.now.astimezone(KST).date()

    def days_until(self, due: datetime) -> int:
        """Calendar days in Seoul between today and the due moment (negative = past)."""
        moment = due.astimezone(KST)
        # A due moment at exactly 00:00 belongs to the previous calendar day.
        day = (moment - timedelta(microseconds=1)).date() if moment.timetz().replace(tzinfo=None) == datetime.min.time() else moment.date()
        return (day - self.today).days

    def days_since(self, since: datetime | None) -> int:
        if since is None:
            return 0
        return max(0, (self.today - since.astimezone(KST).date()).days)


def _due_reason(days: int, overdue: bool, prefix: str = "") -> str:
    if overdue:
        return f"{prefix}기한 {abs(days)}일 초과" if days < 0 else f"{prefix}오늘 기한 지남"
    if days <= 0:
        return f"{prefix}오늘까지"
    return f"{prefix}기한 D-{days}"


def _classify(source: str, row: dict[str, Any], clock: Clock) -> str | None:
    due = row.get("due_at")
    overdue = due is not None and due < clock.now
    days = clock.days_until(due) if due is not None else None
    if source == "issues":
        if overdue:
            return "issue_overdue"
        return "issue_due_soon" if days is not None and days <= 7 else "issue_open"
    if source == "retests":
        if overdue:
            return "retest_overdue"
        return "retest_due_soon" if days is not None and days <= 7 else "retest_waiting"
    if source == "alerts":
        return "failure_unassessed"
    if source == "requests":
        if overdue:
            return "request_overdue"
        return "request_due_soon" if days is not None and days <= 7 else "request_open"
    if source == "evidence":
        return "evidence_expired" if overdue else "evidence_expiring"
    if source == "exceptions":
        return "exception_overdue" if overdue else "exception_expiring"
    if source == "pending_judgments":
        return "judgment_pending"
    return None


def _cve_signal(row: dict[str, Any], cves: dict[str, dict[str, Any]]) -> tuple[list[str], dict[str, Any] | None]:
    found = cve_ids(" ".join(str(row.get(field) or "") for field in ("title", "detail")))
    best = None
    for cve in found:
        payload = cves.get(cve) or {}
        score = (payload.get("summary") or {}).get("score")
        kev = bool((payload.get("summary") or {}).get("kev"))
        if payload and (best is None or (kev, score or 0) > (best["kev"], best["score"] or 0)):
            best = {"cve_id": cve, "score": score, "kev": kev}
    return found, best


def _severity(row: dict[str, Any], cve: dict[str, Any] | None) -> str | None:
    severity = row.get("severity") if row.get("severity") in {"critical", "high", "medium", "low"} else None
    if cve:
        derived = "critical" if cve["kev"] or (cve["score"] or 0) >= 9 else "high" if (cve["score"] or 0) >= 7 else None
        order = {"critical": 3, "high": 2, "medium": 1, "low": 0, None: -1}
        if order[derived] > order[severity]:
            severity = derived
    return severity


def _say(kind: str, key: str, days: int | None, age: int) -> str:
    subject = key or "이 통제"
    n = abs(days) if days is not None else 0
    lines = {
        "issue_overdue": f"{subject} 개선 기한이 {n}일 지났어요." if days and days < 0 else f"{subject} 개선 기한이 오늘 지났어요.",
        "retest_overdue": f"{subject} 재시험 기한이 {n}일 지났어요." if days and days < 0 else f"{subject} 재시험 기한이 오늘 지났어요.",
        "failure_unassessed": f"{subject} 실패가 {max(age, 1)}일째 후속 판정을 기다려요." if age else f"{subject}에서 새 실패가 나왔어요. 후속 판정을 정해 주세요.",
        "request_overdue": f"{subject} 증적 제출 기한이 {n}일 지났어요." if days and days < 0 else f"{subject} 증적 제출 기한이 오늘 지났어요.",
        "evidence_expired": f"{subject} 증적 유효기간이 끝났어요. 새 증적을 요청할까요?",
        "exception_overdue": f"{subject} 예외 재검토일이 지났어요.",
        "retest_due_soon": f"{subject} 재시험 기한까지 {n}일 남았어요." if n else f"{subject} 재시험 기한이 오늘까지예요.",
        "issue_due_soon": f"{subject} 개선 기한까지 {n}일 남았어요." if n else f"{subject} 개선 기한이 오늘까지예요.",
        "evidence_expiring": f"{subject} 증적이 {n}일 뒤 만료돼요." if n else f"{subject} 증적이 오늘 만료돼요.",
        "changes_needed": "보완 요청을 받은 증적이 있어요.",
        "request_due_soon": f"{subject} 증적 제출 기한까지 {n}일 남았어요." if n else f"{subject} 증적 제출 기한이 오늘까지예요.",
        "exception_expiring": f"{subject} 예외 재검토일이 다가와요.",
        "review_needed": "검토를 기다리는 증적이 있어요.",
        "judgment_pending": f"{subject} 판정이 보류된 지 {age}일째예요. 수집 상태를 확인해 주세요." if age else f"{subject} 판정이 보류됐어요. 수집 상태를 확인해 주세요.",
        "retest_waiting": f"{subject} 재시험을 기다리고 있어요.",
        "request_open": f"{subject} 증적 요청이 열려 있어요.",
        "issue_open": f"{subject} 개선과제가 진행 중이에요.",
    }
    return lines[kind]


def _actions(kind: str, source: str, row: dict[str, Any], found_cves: list[str]) -> list[dict[str, str]]:
    actions: list[dict[str, str]] = [{"type": "open"}]
    if row.get("control_id"):
        actions.append({"type": "guide", "target_id": row["control_id"]})
    if found_cves:
        actions.append({"type": "research", "cve_id": found_cves[0]})
    if kind == "failure_unassessed":
        actions.append({"type": "draft", "draft": "issue_from_alert", "target_id": row["subject_id"]})
    elif source == "issues" and row.get("status") == "open":
        actions.append({"type": "draft", "draft": "issue_start", "target_id": row["subject_id"]})
    elif source == "issues" and row.get("status") == "in_progress":
        actions.append({"type": "draft", "draft": "retest_request", "target_id": row["subject_id"]})
    elif kind in {"evidence_expired", "evidence_expiring"}:
        actions.append({"type": "draft", "draft": "evidence_request", "target_id": row["control_id"]})
    return actions


def _safe_href(value: object) -> str | None:
    if isinstance(value, str) and value.startswith("/") and not value.startswith("//") and "\\" not in value and len(value) <= 300:
        return value
    return None


GENERIC_TITLE = re.compile(r"^(?:Failed test|Test)\s+\d+$", re.IGNORECASE)


def _title(row: dict[str, Any], label: str) -> str:
    """Generated alert titles ("Failed test 2083…") say nothing; name the control instead."""
    title = str(row.get("title") or "").strip()
    if not title or GENERIC_TITLE.match(title):
        title = str(row.get("control_title") or label)
    return title[:200]


def score_item(source: str, row: dict[str, Any], clock: Clock, cves: dict[str, dict[str, Any]], actor: str) -> dict[str, Any] | None:
    kind = _classify(source, row, clock)
    if kind is None:
        return None
    base, label = KINDS[kind]
    score, reasons = base, []
    due = row.get("due_at")
    days = clock.days_until(due) if due is not None else None
    overdue = kind in OVERDUE_KINDS
    if days is not None:
        if overdue:
            late = max(0, -days)
            score += min(20, 2 * late)
            reasons.append(_due_reason(days, True, "재시험 " if kind == "retest_overdue" else ""))
        else:
            score += 15 if days <= 1 else 10 if days <= 3 else 5 if days <= 7 else 0
            reasons.append(_due_reason(days, False, "재시험 " if kind in RETEST_KINDS else "만료 " if kind == "evidence_expiring" else ""))
    found, cve = _cve_signal(row, cves)
    severity = _severity(row, cve)
    if severity == "critical":
        score += 15
        reasons.append("심각도 매우 높음")
    elif severity == "high":
        score += 10
        reasons.append("심각도 높음")
    if cve and cve["kev"]:
        score += 10
        reasons.append("실제 악용 확인(KEV)")
    age = clock.days_since(row.get("since_at"))
    if kind in {"failure_unassessed", "judgment_pending"}:
        score += min(10, age)
        reasons.append(("실패 " if kind == "failure_unassessed" else "보류 ") + (f"{age}일째" if age else "오늘"))
    if kind == "failure_unassessed":
        reasons.append("후속 판정 없음")
    if row.get("isms_mapped"):
        score += 5
        reasons.append("ISMS-P 인증기준")
    owner = row.get("owner_id")
    if not owner:
        reasons.append("담당 미지정")
    tab = TABS.get(source, "overview")
    href = f"/control-items/{row['control_id']}?tab={tab}"
    if source == "requests":
        href += f"&request={row['subject_id']}"
    return {
        "id": f"{kind}:{row['subject_id']}", "kind": kind, "kind_label": label, "score": score,
        "reasons": reasons[:5], "say": _say(kind, row.get("control_key") or "", days, age),
        "subject_type": source, "subject_id": str(row["subject_id"]), "title": _title(row, label),
        "status": row.get("status"), "severity": severity,
        "control": {"id": row["control_id"], "key": row.get("control_key") or "", "title": row.get("control_title") or "",
                    "instance_id": row.get("instance_id"), "instance_name": row.get("instance_name") or ""},
        "due_at": due.isoformat() if due is not None else None,
        "since_at": row["since_at"].isoformat() if row.get("since_at") is not None else None,
        "assigned_to_me": owner == actor, "can_execute": owner == actor,
        "record_version": row.get("record_version"), "cve_ids": found[:5],
        "href": href, "actions": _actions(kind, source, row, found),
    }


def review_item(row: dict[str, Any], clock: Clock) -> dict[str, Any] | None:
    kind = "review_needed" if row.get("status") == "evidence_review_needed" else "changes_needed"
    base, label = KINDS[kind]
    age = clock.days_since(row.get("since_at"))
    href = _safe_href(row.get("href"))
    if href is None:
        return None
    return {
        "id": f"{kind}:{row['subject_id']}", "kind": kind, "kind_label": label, "score": base + min(10, age),
        "reasons": [f"요청 {age}일째" if age else "오늘 요청", "나에게 온 알림"], "say": _say(kind, "", None, age),
        "subject_type": "notification", "subject_id": str(row["subject_id"]), "title": str(row.get("title") or label)[:200],
        "status": row.get("status"), "severity": None,
        "control": {"id": None, "key": "", "title": row.get("control_name") or "", "instance_id": None,
                    "instance_name": row.get("instance_name") or ""},
        "due_at": None, "since_at": row["since_at"].isoformat() if row.get("since_at") else None,
        "assigned_to_me": True, "can_execute": True, "record_version": None, "cve_ids": [],
        "href": href, "actions": [{"type": "open"}],
    }


def _sort_key(item: dict[str, Any]):
    return (-item["score"], item["due_at"] or "9999", item["since_at"] or "9999", item["id"])


def build_feed(snapshot: dict[str, Any], *, scope: str) -> dict[str, Any]:
    clock = Clock(snapshot["now"])
    actor = snapshot["actor_id"]
    items: list[dict[str, Any]] = []
    for source, rows in snapshot["rows"].items():
        for row in rows:
            item = review_item(row, clock) if source == "reviews" else score_item(source, row, clock, snapshot.get("cves") or {}, actor)
            if item:
                items.append(item)
    items.sort(key=_sort_key)
    for rank, item in enumerate(items, start=1):
        item["rank"] = rank
    counts = {
        "overdue": sum(item["kind"] in OVERDUE_KINDS for item in items),
        "failed": sum(item["kind"] == "failure_unassessed" for item in items),
        "retest": sum(item["kind"] in RETEST_KINDS for item in items),
        "soon": sum(item["kind"] in SOON_KINDS for item in items),
        "review": sum(item["kind"] in REVIEW_KINDS for item in items),
        "pending": sum(item["kind"] == "judgment_pending" for item in items),
        "total": len(items),
    }
    mood = "worried" if counts["overdue"] else "sweat" if counts["failed"] else "happy" if not items else "normal"
    top = items[:TOP]
    if not items:
        headline = "오늘은 급한 일이 없어요. 제가 계속 지켜볼게요."
    else:
        headline = f"오늘 먼저 볼 일 {len(top)}건, 제가 챙길게요."
    verification = (snapshot.get("effect") or {}).get("verification") or {}
    guards = (snapshot.get("effect") or {}).get("guards") or {}
    avg = verification.get("avg_days")
    effect = {
        "fail_to_pass_days": round(float(avg), 1) if avg is not None else None,
        "fail_to_pass_closed": int(verification.get("closed") or 0),
        "still_failing": int(verification.get("open") or 0),
        "overdue": counts["overdue"],
        "blocked_outbound": int(guards.get("outbound") or 0),
        "redacted_inbound": int(guards.get("inbound") or 0),
        # Failures closed today by a passing test run: the only thing the opt-in fish counts.
        "verified_today": int(verification.get("verified_today") or 0),
        "window_days": 90,
    }
    body = {
        "scope": scope, "data_as_of": clock.now.isoformat(), "display_name": snapshot.get("display_name") or "",
        "mood": mood, "headline": headline, "top_line": top[0]["say"] if top else headline,
        "counts": counts, "items": items[:RETURNED], "effect": effect,
        "unavailable_sources": snapshot.get("unavailable") or [],
    }
    # Everything the person can see is in the fingerprint (status, actions, owner, title …), so an
    # approved draft or a reassignment is never hidden behind a 304. Only the read time is left out;
    # the Seoul date is added because day-relative wording changes at midnight.
    fingerprint_source = {key: value for key, value in body.items() if key != "data_as_of"}
    fingerprint_source["date"] = str(clock.today)
    body["fingerprint"] = hashlib.sha256(json.dumps(fingerprint_source, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:32]
    return body
