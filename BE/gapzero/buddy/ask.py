"""Rule-based conversation. The question itself never leaves the company.

Intents are recognised by patterns; answers are built from the feed, the
catalog and the patch researcher. When the question contains internal
identifiers, the answer says that they were kept inside.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Callable

from psycopg.rows import dict_row

from .connection import connect
from . import guards

LOG = logging.getLogger("gapzero.buddy")

CONTROL_KEY = re.compile(r"\b([A-Z]{2,4})-([A-Z])-(\d{2})\b", re.IGNORECASE)
MAX_QUESTION = 500
CHIPS = ["오늘 뭐부터 할까?", "왜 이게 먼저야?", "이번 주 기한 알려줘", "CVE-2017-10271 어떻게 고쳐?"]


def intent_of(question: str) -> str:
    text = guards.normalize(question)
    if guards.cve_ids(text):
        return "research"
    if CONTROL_KEY.search(text):
        return "control"
    if re.search(r"패치|고쳐|고치|조치\s*방법|취약점|업데이트|검색", text):
        return "research"
    if re.search(r"왜|이유", text):
        return "why"
    if re.search(r"기한|마감|이번\s*주|이번주|만료", text):
        return "due"
    if re.search(r"오늘|먼저|뭐부터|무엇부터|할\s*일|우선|브리핑|요약", text):
        return "today"
    if re.search(r"고마|땡큐|좋아|귀여|최고|사랑", text):
        return "thanks"
    return "help"


CONTROL_STATUS = """
    SELECT c.id AS control_id, cc.control_key, cc.title, i.name AS instance_name,
           latest.status AS latest_status, latest.completed_at,
           (SELECT count(*) FROM workflow.issues iss WHERE iss.instance_control_id = c.id AND iss.status <> 'closed') AS open_issues,
           (SELECT count(*) FROM workflow.verification_alerts a WHERE a.instance_control_id = c.id AND a.resolution_state = 'open') AS open_alerts,
           rev.implementation_guidance
    FROM grc.instance_controls c
    JOIN grc.instances i ON i.id = c.instance_id
    JOIN catalog.common_controls cc ON cc.id = c.common_control_id
    LEFT JOIN LATERAL (SELECT t.status, t.completed_at FROM testing.test_runs t WHERE t.instance_control_id = c.id
                       AND t.status IN ('passed','failed','blocked','inconclusive') AND t.completed_at IS NOT NULL
                       ORDER BY t.completed_at DESC, t.id DESC LIMIT 1) latest ON true
    LEFT JOIN LATERAL (SELECT r.implementation_guidance FROM catalog.common_control_revisions r
                       WHERE r.common_control_id = cc.id ORDER BY r.id DESC LIMIT 1) rev ON true
    WHERE upper(cc.control_key) = %(key)s AND c.instance_id = ANY(%(instances)s)
    ORDER BY i.name, c.id LIMIT 3"""
STATUS_LABELS = {"passed": "통과", "failed": "실패", "blocked": "실행 차단", "inconclusive": "평가 불가", None: "아직 판정 없음"}


class ControlLookup:
    def __init__(self, connection_factory: Callable | None = None):
        self.connection_factory = connection_factory or connect

    def find(self, key: str, instances: list[str]) -> list[dict[str, Any]]:
        with self.connection_factory() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute("SET TRANSACTION READ ONLY")
                cursor.execute("SET LOCAL statement_timeout = '3s'")
                cursor.execute(CONTROL_STATUS, {"key": key.upper(), "instances": instances})
                return [dict(row) for row in cursor.fetchall()]


def answer(question: str, *, principal: dict[str, Any], feed: Callable[[], dict[str, Any]], research: Callable[[str], dict[str, Any]],
           lookup: ControlLookup, narrate: Callable[[list[dict[str, Any]]], dict[str, Any]], org_terms: list[str],
           guide: Callable[[str], dict[str, Any]] | None = None) -> dict[str, Any]:
    text = guards.normalize(question)[:MAX_QUESTION]
    intent = intent_of(text)
    internal = sorted(guards.detect_internal(text, org_terms))
    kept_inside = [guards.DETECTOR_LABELS.get(category, category) for category in internal]
    reply: dict[str, Any] = {"intent": intent, "kept_inside": kept_inside, "chips": CHIPS}
    if intent == "research":
        result = research(text)
        reply["research"] = result
        cve = result.get("cve_id") or "CVE"
        if result.get("status") in {"fresh", "cached", "fixture"}:
            reply["message"] = f"{cve}는 이렇게 고치면 돼요. 단계마다 출처를 붙였어요."
        else:
            reply["message"] = result.get("message") or "지금은 찾아볼 수 없어요."
        return reply
    if intent == "control":
        match = CONTROL_KEY.search(text)
        key = f"{match.group(1)}-{match.group(2)}-{match.group(3)}".upper()
        rows = lookup.find(key, [str(item) for item in principal.get("instance_ids") or []])
        if not rows:
            reply["message"] = f"{key} 통제를 찾지 못했어요. 통제 번호를 다시 확인해 주세요."
            return reply
        reply["controls"] = [{
            "id": row["control_id"], "key": row["control_key"], "title": row["title"], "instance_name": row["instance_name"],
            "latest_status": row["latest_status"], "latest_label": STATUS_LABELS.get(row["latest_status"], "확인 필요"),
            "completed_at": row["completed_at"].isoformat() if row["completed_at"] else None,
            "open_issues": int(row["open_issues"]), "open_alerts": int(row["open_alerts"]),
            "guidance": guards.normalize(row["implementation_guidance"] or "")[:400],
            "href": f"/control-items/{row['control_id']}",
        } for row in rows]
        first = reply["controls"][0]
        reply["message"] = f"{key}의 최근 판정은 '{first['latest_label']}'이에요." + (
            f" 열린 개선과제가 {first['open_issues']}건 있어요." if first["open_issues"] else "")
        if guide is not None:
            try:
                full = guide(first["id"])
            except Exception as error:  # noqa: BLE001 - the status answer stands without the guide
                LOG.info("buddy ask guide unavailable (%s)", type(error).__name__)
            else:
                reply["guide"] = {
                    "instance_control_id": full["instance_control_id"], "headline": full["headline"][:300],
                    "state": full["status"]["state"], "label": full["status"]["label"],
                    "first_steps": [step["text"][:300] for step in full["steps"][:3]], "verify": full["verify"]["text"][:300],
                }
                reply["message"] = full["headline"][:300] + " 길잡이를 열면 고칠 곳과 확인 방법까지 보여 드려요."
        return reply
    if intent == "thanks":
        reply["message"] = "골골… 언제든 불러 주세요. 계속 지켜보고 있을게요."
        return reply
    if intent == "help":
        reply["message"] = "오늘 할 일, 기한, 통제 번호(예: SNS-C-01), CVE 번호로 물어봐 주세요."
        return reply
    data = feed()
    items = data.get("items", [])
    if intent == "due":
        due = [item for item in items if item.get("due_at") and (item["kind"].endswith("overdue") or item["kind"].endswith("due_soon")
                                                                   or item["kind"] in {"evidence_expired", "evidence_expiring", "exception_expiring"})]
        reply["items"] = due[:6]
        reply["message"] = f"기한이 지났거나 일주일 안에 다가오는 일이 {len(due)}건이에요." if due else "일주일 안에 다가오는 기한은 없어요."
        return reply
    top = items[:3]
    reply["items"] = top
    if intent == "why":
        reply["narration"] = narrate(top)
        reply["message"] = "점수는 규칙으로 매기고, 이유를 한 줄씩 붙였어요." if top else "지금은 먼저 볼 일이 없어요."
        return reply
    reply["message"] = data.get("headline", "") + (f" 첫 번째는 {top[0]['say']}" if top else "")
    return reply
