"""Draft writer behind the approval gate.

A draft is only data: the request a person may send to an existing write API
after reviewing it. The buddy never sends it, and its own transaction is
read-only, so drafting cannot change a business record (OWASP LLM03).
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from psycopg.rows import dict_row

from gapzero.errors import ApiProblem
from .connection import connect
from .guards import cve_ids, normalize

LOG = logging.getLogger("gapzero.buddy")

KST = timezone(timedelta(hours=9))
SLA_DAYS = {"critical": 7, "high": 14, "medium": 30, "low": 60}
DRAFT_KINDS = {"issue_from_alert", "exception_from_alert", "issue_start", "retest_request", "evidence_request"}
EXCEPTION_REVIEW_DAYS = 30
EXCEPTION_EXPIRY_DAYS = 90
EXCEPTION_TYPES = [{"value": "risk_acceptance", "label": "위험 수용"}, {"value": "compensating_control", "label": "보완 통제로 대신함"}]
SEVERITY_LABELS = {"critical": "매우 높음", "high": "높음", "medium": "보통", "low": "낮음"}
SEVERITY_OPTIONS = [{"value": "critical", "label": "매우 높음"}, {"value": "high", "label": "높음"},
                    {"value": "medium", "label": "보통"}, {"value": "low", "label": "낮음"}]

CONTROL = """
    SELECT c.id AS control_id, c.instance_id, COALESCE(c.owner_id, i.owner_id) AS assignee_id,
           cc.control_key, cc.title AS control_title, i.name AS instance_name,
           rev.evidence_requirements, rev.implementation_guidance
    FROM grc.instance_controls c
    JOIN grc.instances i ON i.id = c.instance_id
    JOIN catalog.common_controls cc ON cc.id = c.common_control_id
    LEFT JOIN LATERAL (SELECT r.evidence_requirements, r.implementation_guidance FROM catalog.common_control_revisions r
                       WHERE r.common_control_id = cc.id ORDER BY r.id DESC LIMIT 1) rev ON true
    WHERE c.id = %s"""


def description(summary: str, found: list[str], plan: dict[str, Any], *, exception: bool = False) -> str:
    """Issue or exception body: what failed, the guide's steps and fix locations, and the re-check."""
    steps = list(plan.get("steps") or [])
    if not steps:
        steps = ["실패 원인과 영향 범위를 확인합니다.",
                 f"{', '.join(found[:3])} 벤더 패치를 적용합니다(비서냥 길잡이의 공개 정보 참고)." if found
                 else "통제 기준에 맞게 설정이나 절차를 고칩니다."]
    verify = plan.get("verify") or "조치 후 재시험을 요청합니다."
    lines = ["검증 실패 내용", summary[:1500] or "실패 요약이 없어요. 시험 탭에서 원본 결과를 확인하세요.", "",
             "예외 기간 안에 할 근본 조치(초안)" if exception else "조치 계획(초안)"]
    lines += [f"{index}. {text}" for index, text in enumerate(steps, start=1)]
    lines.append(f"{len(steps) + 1}. 확인: {verify}")
    if plan.get("places"):
        lines += ["", "고칠 곳"] + [f"- {place}" for place in plan["places"]]
    lines += ["", "비서냥 초안을 담당자가 확인해 등록했어요."]
    return "\n".join(lines)[:10000]


def end_of_day(day) -> str:
    return datetime(day.year, day.month, day.day, 23, 59, 59, tzinfo=KST).isoformat()


class DraftWriter:
    def __init__(self, connection_factory: Callable | None = None):
        self.connection_factory = connection_factory or connect

    def draft(self, principal: dict[str, Any], kind: str, target_id: str) -> dict[str, Any]:
        if kind not in DRAFT_KINDS:
            raise ApiProblem(422, "BUDDY_DRAFT_KIND", "만들 수 있는 초안이 아니에요.")
        if not isinstance(target_id, str) or not target_id.isdigit() or len(target_id) != 12:
            raise ApiProblem(404, "BUDDY_DRAFT_TARGET", "초안을 만들 대상을 찾지 못했어요.")
        instances = set(str(item) for item in principal.get("instance_ids") or [])
        with self.connection_factory() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                cursor.execute("SET LOCAL statement_timeout = '3s'")
                cursor.execute("SELECT transaction_timestamp() AS now")
                now = cursor.fetchone()["now"]
                builder = getattr(self, "_" + kind)
                # Scope is checked inside the builders, before any state check, so a 409 never
                # confirms that a record exists in an instance the person cannot read.
                draft = builder(cursor, target_id, now, instances)
                if draft is None or draft["control"]["instance_id"] not in instances:
                    raise ApiProblem(404, "BUDDY_DRAFT_TARGET", "초안을 만들 대상을 찾지 못했어요.")
                assignee = draft.pop("_assignee", None)
                cursor.execute("SELECT id, display_name FROM iam.users WHERE id = %s", (assignee,))
                person = cursor.fetchone()
        described = draft.pop("_description", None)
        if described is not None:
            plan = self._plan(principal, draft["control"]["id"])
            text = description(described["summary"], described["found"], plan, exception=kind == "exception_from_alert")
            draft["request"]["body"]["description"] = text
            for field in draft["fields"]:
                if field["name"] == "description":
                    field["value"] = text
            if plan["steps"]:
                draft["basis"].append("조치 단계: 비서냥 길잡이(고칠 곳 지도와 검토된 플레이북)")
        draft["assignee"] = {"id": assignee, "display_name": (person or {}).get("display_name") or "담당 미지정"}
        draft["can_execute"] = bool(assignee) and assignee == principal.get("actor_id")
        draft["requires_approval"] = True
        draft["generated_at"] = now.isoformat()
        draft["kind"] = kind
        return draft

    def _plan(self, principal: dict[str, Any], control_id: str) -> dict[str, Any]:
        """The guide's steps, fix locations and re-check, for the draft description. Optional."""
        try:
            from .guide import engine
            from .guide.context import GuideReader

            guide = engine.build(GuideReader(self.connection_factory).read(principal, control_id), principal)
        except Exception as error:  # noqa: BLE001 - a draft without a plan is still a draft
            LOG.info("buddy draft plan unavailable (%s)", type(error).__name__)
            return {"steps": [], "places": [], "verify": ""}
        used = {step.get("location_key") for step in guide["steps"]}
        places = [f"{item['title']} ({item.get('kind_label') or item['kind']})" for item in guide["fix_locations"]
                  if item["location_key"] in used][:4]
        return {"steps": [" ".join(step["text"].split()) for step in guide["steps"]][:6], "places": places,
                "verify": guide["verify"]["text"]}

    def _alert(self, cursor, alert_id: str, instances: set[str]) -> tuple[dict[str, Any], dict[str, Any], str, list[str]] | None:
        cursor.execute("""SELECT a.id, a.instance_control_id, a.title, a.finding_summary, a.resolution_state
            FROM workflow.verification_alerts a WHERE a.id = %s""", (alert_id,))
        alert = cursor.fetchone()
        if not alert:
            return None
        control = self._control(cursor, alert["instance_control_id"], instances)
        if not control:
            return None
        if alert["resolution_state"] != "open":
            raise ApiProblem(409, "BUDDY_DRAFT_STALE", "이미 처리된 실패예요. 새로고침해 볼게요.")
        # Automated runs record a count; the reasons are in the finding index (0044).
        cursor.execute("""SELECT f.summary FROM testing.live_verification_snapshot_findings f
                          JOIN workflow.verification_alerts a ON a.source_id = f.test_run_id
                          WHERE a.id = %s AND f.judgment = 'failed' ORDER BY f.ordinal LIMIT 5""", (alert_id,))
        indexed = [row["summary"] for row in cursor.fetchall()]
        summary = normalize(" / ".join(indexed) if indexed else (alert["finding_summary"] or ""))
        return alert, control, summary, cve_ids(summary + " " + (alert["title"] or ""))

    @staticmethod
    def _severity(cursor, found: list[str]) -> str:
        severity = "medium"
        if found:
            cursor.execute("SELECT payload FROM buddy.cve_cache WHERE cve_id = ANY(%s)", (found,))
            for row in cursor.fetchall():
                facts = (row["payload"] or {}).get("summary") or {}
                score = facts.get("score") or 0
                candidate = "critical" if facts.get("kev") or score >= 9 else "high" if score >= 7 else "medium"
                if SLA_DAYS[candidate] < SLA_DAYS[severity]:
                    severity = candidate
            if severity == "medium":
                severity = "high"
        return severity

    def _control(self, cursor, control_id: str, instances: set[str]) -> dict[str, Any] | None:
        cursor.execute(CONTROL, (control_id,))
        control = cursor.fetchone()
        return control if control and str(control["instance_id"]) in instances else None

    @staticmethod
    def _control_json(row: dict[str, Any]) -> dict[str, Any]:
        return {"id": row["control_id"], "key": row["control_key"], "title": row["control_title"],
                "instance_id": row["instance_id"], "instance_name": row["instance_name"]}

    def _issue_from_alert(self, cursor, alert_id: str, now: datetime, instances: set[str]) -> dict[str, Any] | None:
        found_alert = self._alert(cursor, alert_id, instances)
        if found_alert is None:
            return None
        alert, control, summary, found = found_alert
        severity = self._severity(cursor, found)
        due = (now.astimezone(KST) + timedelta(days=SLA_DAYS[severity])).date()
        # Titles travel further than descriptions (lists, notifications): name the control or the
        # public CVE, never a host or address copied from the finding.
        headline = ", ".join(found[:2]) if found else control["control_title"]
        title = f"[{control['control_key']}] {headline} 조치"[:300]
        text = description(summary, found, {"steps": [], "places": [], "verify": ""})
        body = {"instance_control_id": control["control_id"], "alert_id": alert["id"], "severity": severity,
                "title": title, "description": text, "due_at": end_of_day(due)}
        if control["assignee_id"]:
            body["owner_id"] = control["assignee_id"]
        return {
            "_assignee": control["assignee_id"], "control": self._control_json(control),
            "_description": {"summary": summary, "found": found},
            "title": "개선과제 초안", "summary": "실패를 개선과제로 넘겨 기한과 담당자를 정해요.",
            "request": {"method": "POST", "path": "/issues", "body": body},
            "fields": [
                {"name": "title", "label": "제목", "type": "text", "value": title, "max": 300},
                {"name": "severity", "label": "심각도", "type": "select", "value": severity, "options": SEVERITY_OPTIONS},
                {"name": "due_at", "label": "개선 기한", "type": "date", "value": due.isoformat()},
                {"name": "description", "label": "내용", "type": "textarea", "value": text, "max": 10000},
            ],
            "basis": [f"심각도 {SEVERITY_LABELS[severity]} → 기한 {SLA_DAYS[severity]}일(비서냥 기본 규칙)"] + ([f"근거 CVE: {', '.join(found[:3])}"] if found else []),
        }

    def _exception_from_alert(self, cursor, alert_id: str, now: datetime, instances: set[str]) -> dict[str, Any] | None:
        """An exception is a decision to accept risk for a while; the reasons are the person's to write."""
        found_alert = self._alert(cursor, alert_id, instances)
        if found_alert is None:
            return None
        alert, control, summary, found = found_alert
        severity = self._severity(cursor, found)
        today = now.astimezone(KST).date()
        review, expiry = today + timedelta(days=EXCEPTION_REVIEW_DAYS), today + timedelta(days=EXCEPTION_EXPIRY_DAYS)
        headline = ", ".join(found[:2]) if found else control["control_title"]
        title = f"[{control['control_key']}] {headline} 예외 검토"[:300]
        text = description(summary, found, {"steps": [], "places": [], "verify": ""}, exception=True)
        body = {"instance_control_id": control["control_id"], "alert_id": alert["id"], "severity": severity, "title": title,
                "description": text, "exception_type": "risk_acceptance", "risk_rationale": "", "review_at": end_of_day(review),
                "expiry_at": end_of_day(expiry)}
        if control["assignee_id"]:
            body["owner_id"] = control["assignee_id"]
        return {
            "_assignee": control["assignee_id"], "control": self._control_json(control),
            "_description": {"summary": summary, "found": found},
            "title": "예외 검토 초안", "summary": "지금 바로 고칠 수 없을 때, 기한을 정해 위험을 받아들이거나 보완 통제로 대신해요.",
            "request": {"method": "POST", "path": "/exceptions", "body": body},
            "fields": [
                {"name": "exception_type", "label": "예외 종류", "type": "select", "value": "risk_acceptance", "options": EXCEPTION_TYPES},
                {"name": "risk_rationale", "label": "예외 사유", "type": "textarea", "value": "", "max": 10000,
                 "hint": "왜 지금 고칠 수 없는지, 그동안 어떤 위험을 받아들이는지 직접 적어 주세요."},
                {"name": "compensating_controls", "label": "보완 통제", "type": "textarea", "value": "", "max": 10000, "optional": True,
                 "required_when": {"field": "exception_type", "value": "compensating_control"},
                 "hint": "보완 통제로 대신할 때 무엇으로 위험을 줄이는지 적어 주세요."},
                {"name": "review_at", "label": "재검토일", "type": "date", "value": review.isoformat()},
                {"name": "expiry_at", "label": "만료일", "type": "date", "value": expiry.isoformat()},
                {"name": "title", "label": "제목", "type": "text", "value": title, "max": 300},
                {"name": "severity", "label": "심각도", "type": "select", "value": severity, "options": SEVERITY_OPTIONS},
                {"name": "description", "label": "내용", "type": "textarea", "value": text, "max": 10000},
            ],
            "basis": ["예외는 위험을 받아들이는 결정이라 사유와 보완 통제는 담당자가 직접 적어요",
                      f"재검토 {EXCEPTION_REVIEW_DAYS}일 · 만료 {EXCEPTION_EXPIRY_DAYS}일(비서냥 기본 규칙)"],
        }

    def _issue_row(self, cursor, issue_id: str, instances: set[str]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        cursor.execute("""SELECT iss.id, iss.instance_control_id, iss.title, iss.status, iss.owner_id, iss.record_version
            FROM workflow.issues iss WHERE iss.id = %s""", (issue_id,))
        issue = cursor.fetchone()
        if not issue:
            return None, None
        return issue, self._control(cursor, issue["instance_control_id"], instances)

    def _issue_start(self, cursor, issue_id: str, now: datetime, instances: set[str]) -> dict[str, Any] | None:
        issue, control = self._issue_row(cursor, issue_id, instances)
        if not issue or not control:
            return None
        if issue["status"] != "open":
            raise ApiProblem(409, "BUDDY_DRAFT_STALE", "이미 진행 중인 개선과제예요. 새로고침해 볼게요.")
        note = "비서냥 초안: 조치를 시작합니다."
        return {
            "_assignee": issue["owner_id"] or control["assignee_id"], "control": self._control_json(control),
            "title": "조치 시작", "summary": f"‘{issue['title'][:80]}’을 진행 중으로 바꿔요.",
            "request": {"method": "POST", "path": f"/issues/{issue['id']}/status-transitions",
                        "body": {"to_status": "in_progress", "note": note}},
            "fields": [{"name": "note", "label": "메모", "type": "textarea", "value": note, "max": 2000}],
            "basis": ["등록 → 진행 중"],
        }

    def _retest_request(self, cursor, issue_id: str, now: datetime, instances: set[str]) -> dict[str, Any] | None:
        issue, control = self._issue_row(cursor, issue_id, instances)
        if not issue or not control:
            return None
        if issue["status"] != "in_progress":
            raise ApiProblem(409, "BUDDY_DRAFT_STALE", "재시험을 요청할 수 있는 단계가 아니에요. 새로고침해 볼게요.")
        due = (now.astimezone(KST) + timedelta(days=3)).date()
        note = "조치를 마쳐 재시험을 요청합니다. 재시험 결과가 통과하면 종결할게요."
        return {
            "_assignee": issue["owner_id"] or control["assignee_id"], "control": self._control_json(control),
            "title": "재시험 요청", "summary": "조치를 마쳤다고 표시하고 재시험을 요청해요. 자동 수집 통제는 바로 다시 검증해요.",
            "request": {"method": "POST", "path": f"/issues/{issue['id']}/status-transitions",
                        "body": {"to_status": "pending_retest", "note": note, "retest_due_at": end_of_day(due)}},
            "fields": [
                {"name": "retest_due_at", "label": "재시험 기한", "type": "date", "value": due.isoformat()},
                {"name": "note", "label": "메모", "type": "textarea", "value": note, "max": 2000},
            ],
            "basis": ["진행 중 → 재시험 대기", "재시험 기한 3일(비서냥 기본 규칙)"],
        }

    def _evidence_request(self, cursor, control_id: str, now: datetime, instances: set[str]) -> dict[str, Any] | None:
        control = self._control(cursor, control_id, instances)
        if not control:
            return None
        cursor.execute("""SELECT min(v.valid_until) AS valid_until FROM evidence.control_evidence_links l
            JOIN LATERAL (SELECT ev.valid_until FROM evidence.evidence_versions ev WHERE ev.evidence_asset_id = l.evidence_asset_id
                          AND (l.link_mode = 'rolling' OR ev.id = l.snapshot_version_id) AND ev.content_status = 'available'
                          ORDER BY ev.version_no DESC LIMIT 1) v ON true
            WHERE l.instance_control_id = %s AND l.unlinked_at IS NULL AND v.valid_until IS NOT NULL""", (control_id,))
        valid_until = (cursor.fetchone() or {}).get("valid_until")
        today = now.astimezone(KST).date()
        due = today + timedelta(days=14)
        if valid_until and valid_until - timedelta(days=3) > today:
            due = min(due, valid_until - timedelta(days=3))
        criteria = normalize(control["evidence_requirements"] or "")[:2000] or "통제 기준을 충족함을 보여 주는 최신 증적을 제출해 주세요."
        title = f"[{control['control_key']}] {control['control_title']} 증적 갱신"[:300]
        body = {"instance_control_id": control["control_id"], "title": title, "acceptance_criteria": criteria,
                "requested_from_ids": [control["assignee_id"]] if control["assignee_id"] else [],
                "due_at": end_of_day(due), "classification": "internal"}
        return {
            "_assignee": control["assignee_id"], "control": self._control_json(control),
            "title": "증적 요청 초안", "summary": "만료 전에 새 증적을 받을 수 있게 요청을 보내요.",
            "request": {"method": "POST", "path": "/evidence-requests", "body": body},
            "fields": [
                {"name": "title", "label": "제목", "type": "text", "value": title, "max": 300},
                {"name": "due_at", "label": "제출 기한", "type": "date", "value": due.isoformat()},
                {"name": "acceptance_criteria", "label": "제출 기준", "type": "textarea", "value": criteria, "max": 10000},
            ],
            "basis": (["현재 증적 만료 " + valid_until.isoformat()] if valid_until else []) + ["제출 기준은 통제 카탈로그의 증적 요구사항"],
        }
