"""Assemble a guide from what GapZer0 knows and the reviewed playbooks.

No model is involved: the problem groups come from the finding index, manual
checklists, evidence and workflow records; the steps come from the fix-location
map and the playbooks, in that order of specificity; the last step always says
how the fix is re-checked. Observation text and fix locations are internal and
stay in this response; :mod:`.polish` decides separately what may be reworded.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from gapzero.buddy import glossary, guards

from . import locations as fix_locations
from . import playbooks
from .playbook_schema import ALLOWED_LINK_HOSTS


def doc_link(url: Any) -> str | None:
    if not isinstance(url, str) or len(url) > 500 or not url.startswith("https://") or any(ch in url for ch in "\"'<>\\ \n"):
        return None
    host = url[8:].split("/", 1)[0].split(":", 1)[0].lower()
    return url if any(host == allowed or host.endswith("." + allowed) for allowed in ALLOWED_LINK_HOSTS) else None

KST = timezone(timedelta(hours=9))
CAUSE_ORDER = (
    "violation", "evidence_missing", "checklist_unchecked", "evidence_rejected", "deadline_overdue", "retest_due",
    "evidence_expired", "evidence_due", "exception_review", "config_missing", "permission_denied",
    "network_unreachable", "source_absent", "source_stale", "scope_incomplete", "format_error", "unknown",
)
# Causes a person fixes in the system or record itself (the control-level map applies);
# the rest are about GapZer0 reaching its sources.
FIX_IN_PLACE = {"violation", "evidence_missing", "checklist_unchecked", "evidence_rejected", "deadline_overdue", "evidence_expired", "evidence_due"}
STATE_LABELS = {
    "failed": "개선 필요", "inconclusive": "판정 보류", "blocked": "판정 보류", "passed": "통과", "untested": "아직 판정 없음",
}
DEFAULT_CAUSE_LABELS = {
    "violation": "실제 위반", "config_missing": "연동 설정 누락", "permission_denied": "권한 부족",
    "network_unreachable": "연결 실패", "source_stale": "원천 정보가 오래됨", "source_absent": "선언한 원천이 관측되지 않음",
    "evidence_missing": "필요한 증적·기록 없음", "format_error": "형식 오류", "scope_incomplete": "범위를 다 읽지 못함",
    "checklist_unchecked": "확인하지 않은 체크리스트", "evidence_rejected": "증적 반려", "evidence_expired": "증적 만료",
    "evidence_due": "증적 기한 임박", "deadline_overdue": "개선 기한 초과", "retest_due": "재시험 대기",
    "exception_review": "예외 재검토", "unknown": "원인 확인 필요",
}
FILL_DEFAULTS = {
    "setup_keys": "필요한 설정", "permissions": "필요한 읽기 권한", "source": "수집 원천", "target": "대상",
    "file": "관리대장 파일", "tab": "해당 탭", "columns": "해당 열", "value": "기준값", "condition": "조건",
    "rows": "해당 행", "control_key": "", "control_title": "", "due": "기한",
}
PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
CHECK_ID = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+){2,}$")
GHSA = re.compile(r"\bGHSA(?:-[23456789cfghjmpqrvwx]{4}){3}\b")
NEUTRAL_CRITERIA = "검증 기획 산출물"
MAX_STEPS = 12
MAX_ROWS = 8


PARENTHESIZED = re.compile(r"\(\{([a-z_]+)\}\)")


def _fill(text: str, values: dict[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        value = values.get(name)
        return value if value else FILL_DEFAULTS.get(name, "")

    # "기한({due})" without a value reads better as just "기한".
    text = PARENTHESIZED.sub(lambda match: f"({values[match.group(1)]})" if values.get(match.group(1)) else "", text)
    return re.sub(r"\s{2,}", " ", PLACEHOLDER.sub(replace, text)).strip()


def _iso(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value) if value else None


def _cause_meta(cause: str) -> dict[str, Any]:
    entry = playbooks.causes().get(cause) or {}
    return {"label": entry.get("label") or DEFAULT_CAUSE_LABELS.get(cause, cause), "explain": entry.get("explain") or "",
            "verify": entry.get("verify") or "", "steps": entry.get("steps") or []}


def _rule_id(row: dict[str, Any]) -> str | None:
    finding = row.get("finding_id") or ""
    if row.get("kind") == "drive_ledger_rule" or re.match(r"^[A-Z]{3}-[CEL]-[0-9]{2}\.[0-9]+", finding):
        return finding.split(":", 1)[0] or None
    match = re.match(r"^\[([A-Z]{3}-[CEL]-[0-9]{2}\.[0-9]+)\]", row.get("summary") or "")
    return match.group(1) if match else None


def _problems(data: dict[str, Any], now: datetime) -> list[dict[str, Any]]:
    groups: dict[str, dict[str, Any]] = {}

    def add(cause: str, row: dict[str, Any]) -> None:
        group = groups.setdefault(cause, {"cause": cause, "rows": [], "count": 0, "sources": [], "setup_keys": [], "rule_ids": []})
        group["count"] += 1
        if len(group["rows"]) < MAX_ROWS:
            group["rows"].append(row)
        source = row.get("source")
        if source and source not in group["sources"]:
            group["sources"].append(source)
        for key in row.get("setup_keys") or []:
            if key not in group["setup_keys"]:
                group["setup_keys"].append(key)
        rule_id = row.get("rule_id")
        if rule_id and rule_id not in group["rule_ids"]:
            group["rule_ids"].append(rule_id)

    run = data.get("latest_run") or {}
    snapshot = data.get("snapshot") or {}
    latest_is_snapshot = bool(run.get("is_snapshot"))
    if latest_is_snapshot:
        for row in data.get("findings") or []:
            add(row["cause"], {
                "source": row["source"], "target": row["target"], "summary": row["summary"], "reference": row["reference"],
                "judgment": row["judgment"], "severity": row.get("severity"), "finding_id": row.get("finding_id"),
                "kind": row.get("kind"), "setup_keys": list(row.get("setup_keys") or []), "rule_id": _rule_id(row),
            })
        if not data.get("findings") and run.get("status") in {"failed", "inconclusive"} and snapshot.get("scan_status") is None:
            # Indexed on the next worker run; until then say which sources failed.
            for source in data.get("sources") or []:
                if source["judgment"] in {"failed", "inconclusive"}:
                    add("violation" if source["judgment"] == "failed" else "unknown", {
                        "source": source["source"], "target": "", "reference": "", "judgment": source["judgment"],
                        "summary": f"{source['source']}: {source['observation_count']}건 중 문제 있음(상세는 다음 수집 정리 때 표시)",
                    })
    elif run.get("status") in {"failed", "inconclusive", "blocked"}:
        checklist = run.get("manual_checklist") or []
        manual = data.get("manual") or {}
        checked = set(manual.get("checked_question_ids") or [])
        unchecked = [item for item in checklist if isinstance(item, dict) and item.get("question_id") not in checked]
        for item in unchecked:
            add("checklist_unchecked", {"source": "수동 체크리스트", "target": item.get("question_id", ""), "judgment": run["status"],
                                        "summary": item.get("question", ""), "reference": item.get("perspective", "")})
        if not unchecked:
            add("unknown", {"source": "Test & Review", "target": "", "judgment": run["status"], "reference": "",
                            "summary": run.get("finding_summary") or "판정 사유가 기록되지 않았어요."})
    for review in data.get("reviews") or []:
        add("evidence_rejected", {"source": "증적 검토", "target": review.get("title", ""), "judgment": review["decision"],
                                  "summary": review.get("comment") or "검토자가 보완을 요청했어요.", "reference": ""})
    today = now.astimezone(KST).date()
    for item in data.get("evidence") or []:
        valid_until = item.get("valid_until")
        if valid_until is None:
            continue
        if valid_until < today:
            add("evidence_expired", {"source": "증적", "target": item.get("title", ""), "judgment": "expired", "reference": "",
                                     "summary": f"유효기간이 {valid_until.isoformat()}에 끝났어요."})
        elif valid_until <= today + timedelta(days=14):
            add("evidence_due", {"source": "증적", "target": item.get("title", ""), "judgment": "expiring", "reference": "",
                                 "summary": f"유효기간이 {valid_until.isoformat()}에 끝나요."})
    for request in data.get("requests") or []:
        due = request.get("due_at")
        if due and due < now and request.get("state") in {"open", "rejected"}:
            add("evidence_due", {"source": "증적 요청", "target": request.get("title", ""), "judgment": "overdue", "reference": "",
                                 "summary": f"증적 요청 기한({due.astimezone(KST).date().isoformat()})이 지났어요."})
    for issue in data.get("issues") or []:
        due = issue.get("due_at")
        if issue["status"] in {"open", "in_progress"} and due and due < now:
            add("deadline_overdue", {"source": "개선과제", "target": issue.get("title", ""), "judgment": issue["status"], "reference": "",
                                     "summary": f"개선 기한({due.astimezone(KST).date().isoformat()})이 지났어요."})
        elif issue["status"] == "resolved":
            add("retest_due", {"source": "개선과제", "target": issue.get("title", ""), "judgment": "resolved", "reference": "",
                               "summary": "조치를 마쳤다고 표시됐고 재시험 결과를 기다려요."})
    for exception in data.get("exceptions") or []:
        edges = [value for value in (exception.get("expires_at"), exception.get("review_at")) if value]
        edge = min(edges) if edges else None
        if edge and edge < now + timedelta(days=14):
            add("exception_review", {"source": "예외", "target": "승인된 예외", "judgment": "active", "reference": "",
                                     "summary": f"예외 재검토·만료일({edge.astimezone(KST).date().isoformat()})이 다가왔어요."})
    if not run and not groups:
        add("evidence_missing", {"source": "Test & Review", "target": "", "judgment": "untested", "reference": "",
                                 "summary": "아직 판정 기록이 없어요. 첫 수집이나 증적 제출이 필요해요."})
    ordered = [groups[cause] for cause in CAUSE_ORDER if cause in groups]
    for group in ordered:
        meta = _cause_meta(group["cause"])
        group["label"] = meta["label"]
        group["explain"] = _fill(meta["explain"], {"source": ", ".join(group["sources"][:3]), "setup_keys": ", ".join(group["setup_keys"])})
        permissions: list[str] = []
        for source in group["sources"]:
            block = ((playbooks.sources().get(source) or {}).get("by_cause") or {}).get(group["cause"]) or {}
            for name in block.get("settings") or []:
                if name not in group["setup_keys"]:
                    group["setup_keys"].append(name)
            for name in block.get("permissions") or []:
                if name not in permissions:
                    permissions.append(name)
        group["permissions"] = permissions
    return ordered


def _steps(groups: list[dict[str, Any]], locations: list[dict[str, Any]], control_pb: dict[str, Any],
           control: dict[str, Any]) -> list[dict[str, Any]]:
    """Steps per cause in order of specificity, with the 12 slots shared fairly between causes.

    Within a cause: the organization's map, ledger rules, each source's playbook
    (taken a couple of steps at a time so one source cannot crowd out another),
    the control's own steps, and the cause fallback only when nothing else exists.
    Every cause gets at least a few slots before any cause gets more.
    """

    seen: set[str] = set()
    used_locations: set[str] = set()
    per_group: list[list[dict[str, Any]]] = []

    def candidate(bucket: list[dict[str, Any]], text: str, origin: str, cause: str, location_key: str | None = None, *,
                  template: str | None = None, values: dict[str, str] | None = None) -> None:
        text = text.strip()
        if not text or text in seen:
            return
        seen.add(text)
        step = {"text": text, "origin": origin, "cause": cause, "location_key": location_key}
        if template is not None:
            # Reviewed playbook text before filling; only this may be reworded (polish.py).
            step["_template"], step["_values"] = template, dict(values or {})
        bucket.append(step)

    base = {"control_key": control["control_key"], "control_title": control["title"]}
    for group in groups:
        cause = group["cause"]
        bucket: list[dict[str, Any]] = []
        values = {**base, "setup_keys": ", ".join(group["setup_keys"]), "permissions": ", ".join(group.get("permissions") or []),
                  "source": ", ".join(group["sources"][:3])}
        # 1) The organization's own map: the most specific answer to "where".
        for location in locations:
            key = location["location_key"]
            if key in used_locations:
                continue
            generic = not (location.get("match") or {})
            applies = any(
                fix_locations.matches(location, source=source, cause=cause, rule_id=rule_id)
                for source in (group["sources"] or [None]) for rule_id in (group["rule_ids"] or [None])
            ) if not generic else cause in FIX_IN_PLACE
            if applies:
                used_locations.add(key)
                title, change = location["title"], location["change"]
                text = change if change.startswith(title.split("(")[0].strip()) else f"{title}: {change}"
                candidate(bucket, text, f"location:{key}", cause, key)
        # 2) Ledger rules name the exact file, tab and columns.
        for rule_id in group["rule_ids"][:3]:
            rule = playbooks.rule(rule_id) or {}
            kind = (playbooks.ledger_kinds().get(rule.get("kind") or "") or {})
            rule_values = {**values, "file": rule.get("file") or "", "tab": rule.get("tab") or "",
                           "columns": ", ".join(rule.get("columns") or []), "value": str(rule.get("value") or ""),
                           "condition": str(rule.get("condition") or ""), "rows": str(rule.get("rows") or "")}
            for text in kind.get("steps") or []:
                candidate(bucket, _fill(text, rule_values), f"ledger:{rule.get('kind')}", cause, template=text, values=rule_values)
        # 3) What each kind of source needs for this cause, two steps at a time per source.
        blocks = []
        for source in group["sources"][:3]:
            block = ((playbooks.sources().get(source) or {}).get("by_cause") or {}).get(cause) or {}
            blocks.append((source, list(block.get("steps") or [])))
        for offset in range(0, max((len(texts) for _source, texts in blocks), default=0), 2):
            for source, texts in blocks:
                for text in texts[offset:offset + 2]:
                    filled = {**values, "source": source}
                    candidate(bucket, _fill(text, filled), f"source:{source}", cause, template=text, values=filled)
        # 4) Control-specific steps for real fixes.
        if cause in FIX_IN_PLACE:
            for text in control_pb.get("steps") or []:
                candidate(bucket, _fill(text, values), "control", cause, template=text, values=values)
        # 5) The cause itself, when nothing more specific exists.
        if not bucket:
            for text in _cause_meta(cause)["steps"]:
                candidate(bucket, _fill(text, values), f"cause:{cause}", cause, template=text, values=values)
        per_group.append(bucket)

    # Share the slots: every cause first gets an equal share (at least three), then the rest in cause order.
    share = max(3, MAX_STEPS // max(1, len(per_group)))
    taken = [bucket[:share] for bucket in per_group]
    room = MAX_STEPS - sum(len(part) for part in taken)
    if room < 0:
        # More causes than fit: earlier (more serious) causes keep their share.
        kept, budget = [], MAX_STEPS
        for part in taken:
            kept.append(part[:max(0, budget)])
            budget -= len(kept[-1])
        taken = kept
    else:
        for index, bucket in enumerate(per_group):
            extra = bucket[len(taken[index]):len(taken[index]) + room]
            taken[index] = taken[index] + extra
            room -= len(extra)
    steps = [step for part in taken for step in part]
    for order, step in enumerate(steps, start=1):
        step["order"] = order
    return [{"order": step["order"], **{k: v for k, v in step.items() if k != "order"}} for step in steps]


def _verify(groups: list[dict[str, Any]], data: dict[str, Any]) -> dict[str, Any]:
    primary = groups[0]["cause"] if groups else None
    text = _cause_meta(primary)["verify"] if primary else ""
    if primary and groups[0]["rule_ids"]:
        rule = playbooks.rule(groups[0]["rule_ids"][0]) or {}
        text = (playbooks.ledger_kinds().get(rule.get("kind") or "") or {}).get("verify") or text
    run = data.get("latest_run") or {}
    how = "retest" if primary in {"deadline_overdue", "retest_due"} else "reupload" if primary and groups[0]["rule_ids"] \
        else "checklist" if primary == "checklist_unchecked" else "evidence" if primary in {"evidence_rejected", "evidence_expired", "evidence_due"} \
        else "collection" if run.get("is_snapshot") or data.get("snapshot") else "evidence"
    if not text:
        text = {
            "collection": "고친 뒤 통제 화면에서 '검증 결과 저장'을 누르거나 다음 자동 수집을 기다리면 다시 판정돼요.",
            "reupload": "같은 파일명으로 같은 폴더에 다시 올리면 다음 수집 때 다시 판정돼요.",
            "checklist": "증적을 올리고 체크리스트를 확인해 저장하면 다시 판정돼요.",
            "retest": "개선과제에서 재시험을 요청하면 결과로 닫혀요.",
            "evidence": "새 증적을 올리고 검토를 받으면 반영돼요.",
        }[how]
    if groups:
        text = _fill(text, {"source": ", ".join(groups[0]["sources"][:3]), "setup_keys": ", ".join(groups[0]["setup_keys"])})
    return {"text": text, "how": how, "next_collection_at": _iso(data.get("next_collection_at")) if how == "collection" else None}


def _criteria(data: dict[str, Any], control: dict[str, Any], groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    key, instance_id = control["control_key"], control["instance_id"]
    violated = {rule_id for group in groups for rule_id in group["rule_ids"]}
    criteria: list[dict[str, Any]] = []
    profile = playbooks.profile(key)
    definition = data.get("definition") or {}
    pass_text = profile.pass_criteria if profile else definition.get("pass_criteria")
    if pass_text and NEUTRAL_CRITERIA not in pass_text:
        criteria.append({"text": pass_text, "origin": "profile" if profile else "definition", "rule_id": None, "violated": False})
    for rule in playbooks.ledger_rules(key, instance_id)[:20]:
        location = " › ".join(part for part in (rule.get("file"), rule.get("tab")) if part)
        criteria.append({"text": rule.get("description") or rule["rule_id"], "origin": "ledger_rule", "rule_id": rule["rule_id"],
                         "where": location or None, "violated": rule["rule_id"] in violated})
    for check in playbooks.document_checks(key):
        name = check.get("file") or check.get("local_file") or check.get("name")
        if name:
            criteria.append({"text": f"증적 폴더 최상위에 '{name}' 파일이 정확한 이름으로 있어야 해요.", "origin": "document", "rule_id": None, "violated": False})
    if not profile:
        checklist = definition.get("manual_checklist") or []
        checked = set((data.get("manual") or {}).get("checked_question_ids") or [])
        for item in checklist[:10]:
            if isinstance(item, dict) and item.get("question"):
                criteria.append({"text": item["question"], "origin": "checklist", "rule_id": item.get("question_id"),
                                 "violated": bool(data.get("manual")) and item.get("question_id") not in checked})
    if control.get("evidence_requirements"):
        criteria.append({"text": control["evidence_requirements"], "origin": "evidence_requirements", "rule_id": None, "violated": False})
    return criteria


def _public_ids(control_pb: dict[str, Any], groups: list[dict[str, Any]]) -> list[str]:
    ids: list[str] = []

    def add(value: str) -> None:
        # ISMS-P items come only from the catalog mapping and the control playbook (see _references).
        if value not in ids and len(ids) < 10 and not value.startswith("isms-p:"):
            ids.append(value)

    # What the findings themselves name comes first, then what their sources suggest, then the control's own list.
    for group in groups:
        for row in group["rows"]:
            text = f"{row.get('summary', '')} {row.get('finding_id') or ''}"
            for cve in guards.cve_ids(text):
                add(f"cve:{cve}")
            for ghsa in GHSA.findall(text):
                add(f"ghsa:{ghsa}")
            check = row.get("finding_id") or ""
            if row.get("source") == "Prowler OSS" and CHECK_ID.match(check.split(":", 1)[0]):
                add(f"prowler:{check.split(':', 1)[0]}")
    for group in groups:
        for source in group["sources"]:
            block = ((playbooks.sources().get(source) or {}).get("by_cause") or {}).get(group["cause"]) or {}
            for value in block.get("public_ids") or []:
                add(value)
    for value in control_pb.get("public_ids") or []:
        add(value)
    return ids


def _references(control: dict[str, Any], control_pb: dict[str, Any], groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    references: list[dict[str, Any]] = []
    items = playbooks.isms_p_items()
    mapped = list(control.get("mapped_isms_p_items") or [])
    for value in control_pb.get("public_ids") or []:
        if value.startswith("isms-p:") and value[7:] not in mapped:
            mapped.append(value[7:])
    for item in mapped[:8]:
        references.append({"type": "isms_p", "id": item, "title": items.get(item, "")})
    for value in _public_ids(control_pb, groups):
        kind, identifier = value.split(":", 1)
        references.append({"type": "public_id", "kind": kind, "id": identifier, "lookup": kind in {"cve", "ghsa", "cwe", "prowler"}})
    links: list[dict[str, str]] = []
    for link in control_pb.get("links") or []:
        links.append(link)
    for group in groups:
        for source in group["sources"]:
            block = ((playbooks.sources().get(source) or {}).get("by_cause") or {}).get(group["cause"]) or {}
            links += block.get("links") or []
    seen: set[str] = set()
    for link in links:
        # Playbook links are reviewed documentation pages (playbook_schema.ALLOWED_LINK_HOSTS), https only.
        url = doc_link(link.get("url"))
        if url and url not in seen and len(seen) < 6:
            seen.add(url)
            references.append({"type": "link", "label": link["label"], "url": url})
    return references


def _guideline(key: str) -> dict[str, Any] | None:
    """The GapZer0 Guideline's own text for this control (docs.whs4-gapzer0.kro.kr), with its anchor."""
    from ..guideline import search as guideline

    entry = guideline.control(key)
    if not entry:
        return None
    return {
        "url": entry["url"], "name": entry.get("name", ""), "objective": entry.get("objective", "")[:600],
        "when": entry.get("when", "")[:400], "owner": entry.get("owner", "")[:200],
        "implementation": [{"title": step.get("title", "")[:120], "text": step.get("text", "")[:900]} for step in entry.get("implementation") or []][:10],
        "evidence": [item[:300] for item in entry.get("evidence") or []][:12],
        "laws": [{"text": law["text"][:300], "links": [link for link in law.get("links") or [] if doc_link(link["url"])][:2]}
                 for law in entry.get("laws") or []][:6],
        "commit": (guideline.source().get("commit") or "")[:12],
    }


def _status(data: dict[str, Any], principal: dict[str, Any]) -> dict[str, Any]:
    run = data.get("latest_run") or {}
    state = run.get("status") or "untested"
    control = data["control"]
    snapshot = data.get("snapshot") or {}
    return {
        "state": state, "label": STATE_LABELS.get(state, state),
        "operational_state": (data.get("state") or {}).get("operational_state"),
        "judged_at": _iso(run.get("completed_at")), "collection_mode": run.get("collection_mode") or (data.get("definition") or {}).get("collection_mode"),
        "assignee": {"id": control.get("assignee_id"), "display_name": control.get("assignee_name") or "담당 미지정"},
        "can_execute": bool(control.get("assignee_id")) and control.get("assignee_id") == principal.get("actor_id"),
        "findings_indexed": snapshot.get("scan_status") == "indexed" if snapshot else None,
        "omitted_count": int(snapshot.get("omitted_count") or 0) if snapshot else 0,
    }


def _headline(control: dict[str, Any], status: dict[str, Any], groups: list[dict[str, Any]]) -> str:
    key, state = glossary.josa(control["control_key"], "은", "는"), glossary.josa(status["label"], "이에요", "예요")
    if not groups:
        return f"{key} 지금 {state}. 아래 통과 조건을 계속 지키면 돼요."
    parts = [f"{group['label']} {group['count']}건" for group in groups[:3]]
    return f"{key} {', '.join(parts)} 때문에 {state}."


def _actions(data: dict[str, Any], groups: list[dict[str, Any]], status: dict[str, Any]) -> list[dict[str, Any]]:
    actions: list[dict[str, Any]] = []
    alerts = data.get("alerts") or []
    issues = data.get("issues") or []
    alert_issue = {issue.get("alert_id") for issue in issues}
    for alert in alerts[:1]:
        if alert["id"] not in alert_issue:
            actions.append({"type": "draft", "draft": "issue_from_alert", "target_id": alert["id"]})
            actions.append({"type": "draft", "draft": "exception_from_alert", "target_id": alert["id"]})
    for issue in issues[:1]:
        if issue["status"] == "open":
            actions.append({"type": "draft", "draft": "issue_start", "target_id": issue["id"]})
        elif issue["status"] == "in_progress":
            actions.append({"type": "draft", "draft": "retest_request", "target_id": issue["id"]})
    causes = {group["cause"] for group in groups}
    if causes & {"evidence_expired", "evidence_due", "evidence_missing", "evidence_rejected", "checklist_unchecked"}:
        actions.append({"type": "draft", "draft": "evidence_request", "target_id": data["control"]["id"]})
    return actions[:4]


def _change_note(control: dict[str, Any], groups: list[dict[str, Any]], steps: list[dict[str, Any]],
                 locations: list[dict[str, Any]], verify: dict[str, Any]) -> str:
    """A change-request body to paste into the target repository's change issue.

    Only reviewed text goes in: control key and title, cause labels, the map's
    location titles and changes, and the playbook steps. Observation text (hosts,
    accounts, rows) is never included because the repository may be public.
    """

    used = {step["location_key"] for step in steps if step.get("location_key")}
    lines = [f"## {control['control_key']} {control['title']}", "", "### 이유"]
    lines += [f"- {group['label']} {group['count']}건" for group in groups[:4]] or ["- 정기 점검"]
    lines += ["", "### 바꿀 곳"]
    picked = [location for location in locations if location["location_key"] in used] or locations[:3]
    for location in picked[:6]:
        asset = f" (자산 {location['asset']})" if location.get("asset") else ""
        lines.append(f"- {location['title']}{asset}: {location['change']}")
    if not picked:
        lines.append("- (고칠 곳을 길잡이에서 지정해 주세요)")
    lines += ["", "### 확인 방법", f"- {verify['text']}", "", "GapZer0 비서냥 길잡이로 준비한 초안이에요. 사람이 확인하고 올렸어요."]
    return "\n".join(lines)[:4000]


def build(data: dict[str, Any], principal: dict[str, Any], *, keep_templates: bool = False) -> dict[str, Any]:
    control = data["control"]
    now = data["now"]
    control_pb = playbooks.controls().get(control["control_key"]) or {}
    groups = _problems(data, now)
    locations = data.get("locations") or []
    steps = _steps(groups, locations, control_pb, control)
    verify = _verify(groups, data)
    status = _status(data, principal)
    problems = [{key: group[key] for key in ("cause", "label", "explain", "count", "rows", "sources", "setup_keys", "permissions", "rule_ids")}
                for group in groups]
    headline = _headline(control, status, groups)
    # 용어 풀이: the technical words this guide uses, explained from the glossary (never by a model).
    terms = glossary.find(headline, [(group["label"], group["sources"], group["setup_keys"]) for group in groups],
                          [step["text"] for step in steps], verify.get("text", ""), limit=8)
    return {
        "instance_control_id": control["id"],
        "control": {"id": control["id"], "key": control["control_key"], "title": control["title"], "domain": control.get("domain") or "",
                    "instance_id": control["instance_id"], "instance_name": control["instance_name"]},
        "status": status,
        "headline": headline,
        "terms": [glossary.public(entry) for entry in terms],
        "problems": problems,
        "steps": steps if keep_templates else [{k: v for k, v in step.items() if not k.startswith("_")} for step in steps],
        "verify": verify,
        "fix_locations": locations,
        "criteria": _criteria(data, control, groups),
        "why_it_matters": control_pb.get("why_it_matters") or control.get("objective") or "",
        "common_reasons": control_pb.get("common_reasons") or [],
        "impact": control_pb.get("impact"),
        "prerequisites": control_pb.get("prerequisites") or [],
        "never": control_pb.get("never") or [],
        "references": _references(control, control_pb, groups),
        "guideline": _guideline(control["control_key"]),
        "actions": _actions(data, groups, status),
        "change_note": _change_note(control, groups, steps, locations, verify),
        "freshness": {
            "generated_at": now.isoformat(), "playbook_version": playbooks.version(),
            "seed_commit": (playbooks.seed().get("repo") or {}).get("commit"),
            "unavailable_sources": data.get("unavailable") or [],
        },
    }
