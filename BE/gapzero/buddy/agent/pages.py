"""What 비서냥 knows about the screen the person is on.

The browser says which page it is and which record is open (taken from the URL
and the page's own selection). The server then reads, within the person's
readable instances, what matters on that page: on 사내 관리 which collection
sources are unstable right now, on 증적 관리 what expires or was sent back, on
개선·예외 what is overdue, on a control what the guide says, and so on.
No model is involved; the result is the agent's first observation and the
panel's "이 화면" card.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from psycopg.rows import dict_row

from gapzero.verification import snapshots

from ..connection import connect
from .. import glossary
from ..guideline import search as guideline

KST = timezone(timedelta(hours=9))


def kst_date(value: Any) -> str | None:
    """A stored deadline as the last Seoul calendar day it is due ("2026-10-28"), never a UTC timestamp.

    Deadlines are instants: the screens save a due date as 23:59:59 in Seoul, and an evidence version valid
    until 10-28 is due at 10-29 00:00 in Seoul. One second before the instant is the day it is due on.
    """
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, str) and value:
        try:
            moment = datetime.fromisoformat(value)
        except ValueError:
            return None
    else:
        return None
    moment = moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)
    return (moment - timedelta(seconds=1)).astimezone(KST).strftime("%Y-%m-%d")


# Deadline-like instants in page records; the model gets the Seoul day each one is due instead of a UTC timestamp.
INSTANT_KEYS = {"due_at", "edge", "expires_at", "review_at", "retest_due_at"}


def dates_kst(value: Any) -> Any:
    if isinstance(value, list):
        return [dates_kst(item) for item in value]
    if isinstance(value, dict):
        return {key: (kst_date(item) or item) if key in INSTANT_KEYS and isinstance(item, str) else dates_kst(item)
                for key, item in value.items() if key != "due_date_kst"}
    return value


PAGES = {"overview", "control", "instance", "instances", "evidence", "audit_package", "internal_management", "improvements",
         "catalog", "catalog_control", "other"}
ID12 = re.compile(r"^[0-9]{12}$")
CONTROL_KEY = re.compile(r"^[A-Z]{3}-[CEL]-[0-9]{2}$")
CONNECTION_CAUSES = ("config_missing", "permission_denied", "network_unreachable", "source_absent", "source_stale",
                     "scope_incomplete", "format_error")
CAUSE_LABELS = {
    "config_missing": "연동 설정 없음", "permission_denied": "권한 부족", "network_unreachable": "연결 실패",
    "source_absent": "원천이 관측되지 않음", "source_stale": "원천 정보가 오래됨", "scope_incomplete": "범위를 다 읽지 못함",
    "format_error": "형식 오류", "unconnected": "미연결", "stale_collection": "수집이 밀림",
}
SUGGESTIONS = {
    "overview": ["오늘 뭐부터 하면 돼?", "이번 주 기한 정리해 줘", "연결이 불안정한 수집 원천 있어?"],
    "control": ["이 통제 왜 이런 판정이야?", "이 통제 고치려면 어디부터 해?", "가이드라인에서 이 통제 증적 기준 알려줘"],
    "instance": ["이 인스턴스에서 급한 것부터 정리해 줘", "실패한 통제 원인별로 묶어 줘", "연결이 불안정한 원천 있어?"],
    "instances": ["어느 인스턴스부터 봐야 해?", "오늘 뭐부터 하면 돼?"],
    "evidence": ["곧 만료되는 증적 정리해 줘", "반려된 증적 어떻게 보완해?", "이 증적이 어떤 통제에 쓰여?"],
    "audit_package": ["감사 증적 묶음에서 빠진 게 있어?", "곧 만료되는 증적 정리해 줘"],
    "internal_management": ["지금 연결이 불안정한 증적 알려줘", "불안정한 연동 어떻게 고쳐?", "실패한 통제가 많은 증적은?"],
    "improvements": ["기한 지난 개선과제 정리해 줘", "재시험 요청할 수 있는 게 있어?", "곧 끝나는 예외 알려줘"],
    "catalog": ["이 통제 가이드라인 요약해 줘", "Common과 Enhancement 차이가 뭐야?"],
    "catalog_control": ["이 통제 가이드라인 요약해 줘", "이 통제 증적은 뭘 내야 해?", "우리 인스턴스에서 이 통제 상태는?"],
    "other": ["오늘 뭐부터 하면 돼?", "가이드라인에서 찾아줘"],
}


def clean_context(raw: Any) -> dict[str, Any]:
    """Only known keys with strict formats survive; anything else from the browser is dropped."""

    if not isinstance(raw, dict):
        return {"page": "other"}
    page = raw.get("page") if raw.get("page") in PAGES else "other"
    out: dict[str, Any] = {"page": page}
    for key in ("instance_control_id", "instance_id", "evidence_id", "issue_id", "release_id"):
        value = raw.get(key)
        if isinstance(value, str) and ID12.match(value):
            out[key] = value
    key = raw.get("control_key")
    if isinstance(key, str) and CONTROL_KEY.match(key.upper()):
        out["control_key"] = key.upper()
    tab = raw.get("tab")
    if isinstance(tab, str) and re.fullmatch(r"[a-z_-]{1,20}", tab):
        out["tab"] = tab
    title = raw.get("title")
    if isinstance(title, str):
        out["title"] = " ".join(title.split())[:80]
    return out


def _iso(value: Any) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else (str(value) if value else None)


def connection_health(cursor, instances: list[str], now: datetime, instance_id: str | None = None) -> list[dict[str, Any]]:
    """Collection sources whose latest snapshots show they are not reading reliably, worst first."""

    scope = [instance_id] if instance_id and instance_id in instances else instances
    cursor.execute(
        """WITH latest AS (
               SELECT DISTINCT ON (s.instance_control_id) s.instance_control_id, s.test_run_id, s.collected_at,
                      c.frequency, cc.control_key, c.instance_id
               FROM testing.live_verification_snapshots s
               JOIN grc.instance_controls c ON c.id = s.instance_control_id
               JOIN catalog.common_controls cc ON cc.id = c.common_control_id
               WHERE c.instance_id = ANY(%(scope)s) AND s.collected_at <= %(now)s
               ORDER BY s.instance_control_id, s.collected_at DESC, s.test_run_id DESC)
           SELECT src.source, l.instance_control_id, l.control_key, l.collected_at, l.frequency,
                  src.judgment, src.observation_count, src.unconnected_count
           FROM latest l JOIN testing.live_verification_snapshot_sources src ON src.test_run_id = l.test_run_id""",
        {"scope": scope, "now": now},
    )
    rows = cursor.fetchall()
    cursor.execute(
        """WITH latest AS (
               SELECT DISTINCT ON (s.instance_control_id) s.test_run_id
               FROM testing.live_verification_snapshots s JOIN grc.instance_controls c ON c.id = s.instance_control_id
               WHERE c.instance_id = ANY(%(scope)s) AND s.collected_at <= %(now)s
               ORDER BY s.instance_control_id, s.collected_at DESC, s.test_run_id DESC)
           SELECT f.source, f.cause, count(*) AS n, array_remove(array_agg(DISTINCT k), NULL) AS keys
           FROM latest l JOIN testing.live_verification_snapshot_findings f ON f.test_run_id = l.test_run_id
           LEFT JOIN LATERAL unnest(f.setup_keys) AS k ON true
           WHERE f.cause = ANY(%(causes)s)
           GROUP BY f.source, f.cause""",
        {"scope": scope, "now": now, "causes": list(CONNECTION_CAUSES)},
    )
    causes: dict[str, dict[str, Any]] = {}
    for row in cursor.fetchall():
        entry = causes.setdefault(row["source"], {"causes": {}, "keys": []})
        entry["causes"][row["cause"]] = int(row["n"])
        entry["keys"] += [key for key in row["keys"] or [] if key not in entry["keys"]]
    sources: dict[str, dict[str, Any]] = {}
    for row in rows:
        entry = sources.setdefault(row["source"], {"source": row["source"], "controls": [], "unconnected": 0, "inconclusive": 0,
                                                   "last_collected": None, "stale_controls": []})
        if row["control_key"] not in entry["controls"]:
            entry["controls"].append(row["control_key"])
        entry["unconnected"] += int(row["unconnected_count"] or 0)
        entry["inconclusive"] += 1 if row["judgment"] == "inconclusive" else 0
        if entry["last_collected"] is None or row["collected_at"] > entry["last_collected"]:
            entry["last_collected"] = row["collected_at"]
        due = snapshots.next_scheduled_at(row["frequency"], row["collected_at"]) if row["frequency"] else None
        if due and now > due + timedelta(hours=6) and row["control_key"] not in entry["stale_controls"]:
            entry["stale_controls"].append(row["control_key"])
    unstable = []
    for name, entry in sources.items():
        found = causes.get(name, {"causes": {}, "keys": []})
        problems = dict(found["causes"])
        if entry["unconnected"]:
            problems["unconnected"] = entry["unconnected"]
        if entry["stale_controls"]:
            problems["stale_collection"] = len(entry["stale_controls"])
        if not problems:
            continue
        weight = sum(problems.values()) + 3 * problems.get("unconnected", 0) + 2 * problems.get("permission_denied", 0)
        unstable.append({
            "source": name, "problems": [{"cause": cause, "label": CAUSE_LABELS[cause], "count": count} for cause, count in
                                         sorted(problems.items(), key=lambda pair: -pair[1])],
            "controls": entry["controls"][:8], "control_count": len(entry["controls"]), "setup_keys": found["keys"][:8],
            "last_collected": _iso(entry["last_collected"]), "stale_controls": entry["stale_controls"][:8], "weight": weight,
        })
    unstable.sort(key=lambda item: (-item["weight"], item["source"]))
    return unstable


class PageReader:
    def __init__(self, connection_factory: Callable | None = None, *, feed: Callable[[str], dict[str, Any]] | None = None,
                 guide: Callable[[str], dict[str, Any]] | None = None):
        self.connection_factory = connection_factory or connect
        self.feed = feed
        self.guide = guide

    def read(self, principal: dict[str, Any], raw_context: Any) -> dict[str, Any]:
        context = clean_context(raw_context)
        page = context["page"]
        instances = [str(item) for item in principal.get("instance_ids") or []]
        brief: dict[str, Any] = {"page": page, "context": context, "title": "", "facts": [], "records": {},
                                 "suggestions": SUGGESTIONS.get(page, SUGGESTIONS["other"]), "sources": []}
        with self.connection_factory() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                cursor.execute("SET LOCAL statement_timeout = '4s'")
                cursor.execute("SELECT transaction_timestamp() AS now")
                now = cursor.fetchone()["now"]
                handler = getattr(self, f"_{page}", None) or self._other
                handler(cursor, brief, context, instances, now)
        return brief

    # -- pages ---------------------------------------------------------------------------
    def _fact(self, brief: dict[str, Any], text: str, tone: str = "neutral", href: str | None = None) -> None:
        if len(brief["facts"]) < 8:
            brief["facts"].append({"text": text[:200], "tone": tone, "href": href})

    def _overview(self, cursor, brief, context, instances, now) -> None:
        brief["title"] = "운영 개요"
        self._feed_facts(brief)

    _instances = _overview
    _other = _overview

    def _feed_facts(self, brief) -> None:
        if not self.feed:
            return
        feed = self.feed("mine")
        counts = feed.get("counts") or {}
        brief["records"]["queue"] = [{"id": item["id"], "kind": item["kind_label"], "control": item["control"]["key"], "title": item["title"],
                                       "reasons": item["reasons"], "due_at": item.get("due_at"), "href": item["href"]} for item in feed.get("items", [])[:5]]
        parts = [f"{label} {counts.get(key, 0)}건" for key, label in (("overdue", "기한 초과"), ("failed", "판정 기다리는 실패"),
                                                                    ("retest", "재시험 대기"), ("soon", "기한·만료 임박")) if counts.get(key)]
        self._fact(brief, "내 담당: " + (", ".join(parts) if parts else "급한 일이 없어요"), "fail" if counts.get("overdue") else "neutral")
        for item in feed.get("items", [])[:3]:
            key, say = item["control"]["key"] or "", item["say"]
            self._fact(brief, f"{item['rank']}순위 " + (say if not key or say.startswith(key) else f"{key} {say}"), "neutral", item["href"])

    def _control(self, cursor, brief, context, instances, now) -> None:
        control_id = context.get("instance_control_id")
        if not control_id or not self.guide:
            return self._other(cursor, brief, context, instances, now)
        guide = self.guide(control_id)
        key = guide["control"]["key"]
        brief["title"] = f"{key} {guide['control']['title']}"
        brief["records"]["guide"] = {
            "instance_control_id": control_id, "control_key": key, "state": guide["status"]["state"], "label": guide["status"]["label"],
            "headline": guide["headline"], "problems": [{"cause": p["cause"], "label": p["label"], "count": p["count"],
                                                         "sources": p["sources"][:3]} for p in guide["problems"]],
            "first_steps": [step["text"] for step in guide["steps"][:3]], "verify": guide["verify"]["text"],
        }
        self._fact(brief, guide["headline"], "fail" if guide["status"]["state"] == "failed" else "neutral", f"/control-items/{control_id}")
        for problem in guide["problems"][:3]:
            self._fact(brief, f"{problem['label']} {problem['count']}건" + (f" · {', '.join(problem['sources'][:2])}" if problem["sources"] else ""),
                       "pending" if problem["cause"] in CONNECTION_CAUSES else "fail")
        entry = guideline.control(key)
        if entry:
            brief["sources"].append({"label": f"가이드라인 {key}", "url": entry["url"]})

    def _catalog_control(self, cursor, brief, context, instances, now) -> None:
        key = context.get("control_key")
        entry = guideline.control(key) if key else None
        if not entry:
            return self._other(cursor, brief, context, instances, now)
        brief["title"] = f"{key} {entry.get('name', '')}"
        brief["records"]["guideline"] = {"control_key": key, "objective": entry.get("objective", "")[:400],
                                         "implementation": [step["title"] for step in entry.get("implementation") or []][:8],
                                         "evidence": [item.split(":")[0] for item in entry.get("evidence") or []][:8]}
        brief["sources"].append({"label": f"가이드라인 {key}", "url": entry["url"]})
        cursor.execute(
            """SELECT c.id, i.name AS instance_name, s.latest_judgment, s.operational_state
               FROM grc.instance_controls c JOIN grc.instances i ON i.id = c.instance_id
               JOIN catalog.common_controls cc ON cc.id = c.common_control_id
               LEFT JOIN grc.instance_control_states(%s) s ON s.instance_control_id = c.id
               WHERE cc.control_key = %s AND c.instance_id = ANY(%s) ORDER BY i.name LIMIT 5""", (now, key, instances))
        rows = cursor.fetchall()
        brief["records"]["instances"] = [{"instance_control_id": row["id"], "instance": row["instance_name"],
                                          "judgment": row["latest_judgment"]} for row in rows]
        for row in rows:
            self._fact(brief, f"{row['instance_name']}: 최근 판정 {row['latest_judgment'] or '없음'}", "neutral", f"/control-items/{row['id']}")
        self._fact(brief, f"이행 단계 {len(entry.get('implementation') or [])}개, 증적 {len(entry.get('evidence') or [])}종", "neutral")

    _catalog = _other

    def _instance(self, cursor, brief, context, instances, now) -> None:
        instance_id = context.get("instance_id")
        if not instance_id or instance_id not in instances:
            return self._other(cursor, brief, context, instances, now)
        cursor.execute("SELECT name FROM grc.instances WHERE id = %s", (instance_id,))
        row = cursor.fetchone()
        brief["title"] = row["name"] if row else "인스턴스"
        cursor.execute(
            """SELECT s.latest_judgment, count(*) AS n FROM grc.instance_controls c
               JOIN grc.instance_control_states(%s) s ON s.instance_control_id = c.id
               WHERE c.instance_id = %s GROUP BY s.latest_judgment""", (now, instance_id))
        counts = {row["latest_judgment"] or "untested": int(row["n"]) for row in cursor.fetchall()}
        brief["records"]["judgments"] = counts
        labels = {"failed": "실패", "inconclusive": "판정 보류", "blocked": "시험 불가", "untested": "미시험", "passed": "통과"}
        self._fact(brief, "통제 " + ", ".join(f"{labels.get(k, k)} {v}" for k, v in sorted(counts.items(), key=lambda p: -p[1])), "neutral")
        unstable = connection_health(cursor, instances, now, instance_id)
        brief["records"]["unstable_sources"] = unstable[:6]
        for group in glossary.group_health(unstable, limit=3):
            self._fact(brief, group["text"], "pending")

    def _internal_management(self, cursor, brief, context, instances, now) -> None:
        brief["title"] = "사내 관리"
        unstable = connection_health(cursor, instances, now)
        brief["records"]["unstable_sources"] = unstable[:10]
        if not unstable:
            self._fact(brief, "최근 수집에서 연결이 불안정한 원천은 없어요.", "neutral")
        # Sources with the same problem share one line, so the same fix is not repeated.
        for group in glossary.group_health(unstable, limit=5):
            self._fact(brief, group["text"], "pending")
        cursor.execute(
            """SELECT a.id, a.title, count(DISTINCT l.instance_control_id) AS controls,
                      count(DISTINCT l.instance_control_id) FILTER (WHERE s.latest_judgment = 'failed') AS failed
               FROM evidence.evidence_assets a
               JOIN evidence.control_evidence_links l ON l.evidence_asset_id = a.id AND l.unlinked_at IS NULL
               JOIN grc.instance_controls c ON c.id = l.instance_control_id
               LEFT JOIN grc.instance_control_states(%s) s ON s.instance_control_id = c.id
               WHERE c.instance_id = ANY(%s) AND a.asset_key NOT LIKE 'LIVE-VERIFICATION-%%'
               GROUP BY a.id, a.title HAVING count(DISTINCT l.instance_control_id) FILTER (WHERE s.latest_judgment = 'failed') > 0
               ORDER BY failed DESC, a.title LIMIT 5""", (now, instances))
        failing = [{"evidence_id": row["id"], "title": row["title"], "controls": int(row["controls"]), "failed": int(row["failed"])}
                   for row in cursor.fetchall()]
        brief["records"]["evidence_with_failures"] = failing
        for item in failing[:2]:
            self._fact(brief, f"증적 '{item['title']}'을 쓰는 통제 중 실패 {item['failed']}개", "fail", f"/evidence?evidence={item['evidence_id']}")
        self._selected_evidence(cursor, brief, context, instances, now)
        # A collector picked on the map has no evidence record yet; it is named by its source title.
        picked = (context.get("title") or "").strip().casefold()
        source = next((item for item in unstable if picked and item["source"].casefold() == picked), None) if not context.get("evidence_id") else None
        if source:
            described = glossary.describe_health(source)
            brief["records"]["selected_source"] = source
            brief["facts"] = [fact for fact in brief["facts"] if fact["text"] != described["text"]]
            brief["facts"].insert(0, {"text": f"고른 원천 · {described['text']}"[:200], "tone": "fail", "href": None})
            del brief["facts"][8:]
        elif picked and not context.get("evidence_id"):
            cursor.execute(
                """WITH latest AS (
                       SELECT DISTINCT ON (s.instance_control_id) s.instance_control_id, s.test_run_id, s.collected_at
                       FROM testing.live_verification_snapshots s JOIN grc.instance_controls c ON c.id = s.instance_control_id
                       WHERE c.instance_id = ANY(%s) AND s.collected_at <= %s
                       ORDER BY s.instance_control_id, s.collected_at DESC, s.test_run_id DESC)
                   SELECT min(src.source) AS source, count(DISTINCT l.instance_control_id) AS controls, max(l.collected_at) AS last
                   FROM latest l JOIN testing.live_verification_snapshot_sources src ON src.test_run_id = l.test_run_id
                   WHERE lower(src.source) = %s""", (instances, now, picked))
            row = cursor.fetchone()
            if row and row["controls"]:
                last = row["last"].astimezone(KST).strftime("%m월 %d일 %H:%M")
                brief["records"]["selected_source"] = {"source": row["source"], "problems": [], "control_count": int(row["controls"]), "last_collected": row["last"].isoformat()}
                brief["facts"].insert(0, {"text": f"고른 원천 · {glossary.source_label(row['source'])}: 최근 수집은 제때 잘 되고 있어요(통제 {int(row['controls'])}개, 마지막 수집 {last})"[:200],
                                          "tone": "neutral", "href": None})
                del brief["facts"][8:]

    def _selected_evidence(self, cursor, brief, context, instances, now) -> None:
        """The evidence the person picked on this screen, put first: which controls use it and how many of them fail."""
        evidence_id = context.get("evidence_id")
        if not evidence_id:
            return
        cursor.execute(
            """SELECT a.id, a.title, count(DISTINCT l.instance_control_id) AS controls,
                      count(DISTINCT l.instance_control_id) FILTER (WHERE s.latest_judgment = 'failed') AS failed,
                      array_agg(DISTINCT cc.control_key) FILTER (WHERE cc.control_key IS NOT NULL) AS keys
               FROM evidence.evidence_assets a
               LEFT JOIN evidence.control_evidence_links l ON l.evidence_asset_id = a.id AND l.unlinked_at IS NULL
               LEFT JOIN grc.instance_controls c ON c.id = l.instance_control_id AND c.instance_id = ANY(%s)
               LEFT JOIN grc.instance_control_states(%s) s ON s.instance_control_id = c.id
               LEFT JOIN catalog.common_controls cc ON cc.id = c.common_control_id
               WHERE a.id = %s AND a.owner_instance_id = ANY(%s) GROUP BY a.id, a.title""", (instances, now, evidence_id, instances))
        row = cursor.fetchone()
        if not row:
            return
        selected = {"evidence_id": row["id"], "title": row["title"], "controls": int(row["controls"]), "failed": int(row["failed"]),
                    "control_keys": sorted(row["keys"] or [])[:10]}
        brief["records"]["selected"] = selected
        text = (f"고른 증적 · '{row['title']}': 통제 {selected['controls']}개가 이 증적을 근거로 써요"
                + (f". 그중 {selected['failed']}개가 지금 실패예요" if selected["failed"] else ""))
        brief["facts"].insert(0, {"text": text[:200], "tone": "fail" if selected["failed"] else "neutral", "href": f"/evidence?evidence={row['id']}"})
        del brief["facts"][8:]

    def _evidence(self, cursor, brief, context, instances, now) -> None:
        brief["title"] = "증적 관리"
        today = now.astimezone(KST).date()
        cursor.execute(
            """SELECT a.id, a.title, v.valid_until FROM evidence.evidence_assets a
               JOIN LATERAL (SELECT ev.valid_until FROM evidence.evidence_versions ev WHERE ev.evidence_asset_id = a.id
                             AND ev.content_status = 'available' ORDER BY ev.version_no DESC LIMIT 1) v ON true
               WHERE a.owner_instance_id = ANY(%s) AND v.valid_until IS NOT NULL AND v.valid_until <= %s
                 AND a.asset_key NOT LIKE 'LIVE-VERIFICATION-%%'
               ORDER BY v.valid_until LIMIT 8""", (instances, today + timedelta(days=14)))
        expiring = [{"evidence_id": row["id"], "title": row["title"], "valid_until": row["valid_until"].isoformat()} for row in cursor.fetchall()]
        brief["records"]["expiring"] = expiring
        cursor.execute(
            """SELECT DISTINCT ON (a.id) a.id, a.title, rv.decision, rv.comment, rv.reviewed_at
               FROM evidence.evidence_version_reviews rv
               JOIN evidence.evidence_versions v ON v.id = rv.evidence_version_id
               JOIN evidence.evidence_assets a ON a.id = v.evidence_asset_id
               WHERE a.owner_instance_id = ANY(%s) AND rv.reviewed_at >= %s - interval '60 days'
               ORDER BY a.id, rv.reviewed_at DESC""", (instances, now))
        returned = [{"evidence_id": row["id"], "title": row["title"], "decision": row["decision"], "comment": (row["comment"] or "")[:200]}
                    for row in cursor.fetchall() if row["decision"] in {"rejected", "needs_information"}]
        brief["records"]["returned"] = returned[:6]
        for item in expiring[:3]:
            tone = "fail" if item["valid_until"] < today.isoformat() else "pending"
            self._fact(brief, f"'{item['title']}' 유효기간 {item['valid_until']}", tone, f"/evidence?evidence={item['evidence_id']}")
        for item in returned[:3]:
            self._fact(brief, f"'{item['title']}' 검토 결과 {'반려' if item['decision'] == 'rejected' else '보완 요청'}", "fail",
                       f"/evidence?evidence={item['evidence_id']}")
        self._selected_evidence(cursor, brief, context, instances, now)
        if not brief["facts"]:
            self._fact(brief, "2주 안에 만료되거나 반려된 증적은 없어요.", "neutral")

    _audit_package = _evidence

    def _improvements(self, cursor, brief, context, instances, now) -> None:
        brief["title"] = "개선과제·예외"
        cursor.execute(
            """SELECT iss.id, iss.title, iss.status, iss.due_at, cc.control_key, iss.instance_control_id
               FROM workflow.issues iss JOIN grc.instance_controls c ON c.id = iss.instance_control_id
               JOIN catalog.common_controls cc ON cc.id = c.common_control_id
               WHERE c.instance_id = ANY(%s) AND iss.status IN ('open', 'in_progress', 'resolved', 'pending_retest')
               ORDER BY iss.due_at ASC NULLS LAST LIMIT 30""", (instances,))
        issues = cursor.fetchall()
        overdue = [row for row in issues if row["due_at"] and row["due_at"] < now and row["status"] in {"open", "in_progress"}]
        retest = [row for row in issues if row["status"] in {"resolved", "pending_retest"}]
        cursor.execute(
            """SELECT e.id, cc.control_key, LEAST(e.expires_at, e.review_at) AS edge FROM workflow.exceptions e
               JOIN grc.instance_controls c ON c.id = e.instance_control_id JOIN catalog.common_controls cc ON cc.id = c.common_control_id
               WHERE c.instance_id = ANY(%s) AND e.status = 'active' AND LEAST(e.expires_at, e.review_at) <= %s + interval '14 days'
               ORDER BY edge LIMIT 5""", (instances, now))
        exceptions = cursor.fetchall()
        brief["records"].update({
            "overdue": [{"issue_id": r["id"], "control": r["control_key"], "title": r["title"], "due_at": _iso(r["due_at"])} for r in overdue[:8]],
            "retest": [{"issue_id": r["id"], "control": r["control_key"], "title": r["title"], "status": r["status"]} for r in retest[:8]],
            "exceptions": [{"exception_id": r["id"], "control": r["control_key"], "edge": _iso(r["edge"])} for r in exceptions],
        })
        self._fact(brief, f"기한 지난 개선과제 {len(overdue)}건, 재시험 단계 {len(retest)}건, 2주 안에 재검토할 예외 {len(exceptions)}건",
                   "fail" if overdue else "neutral")
        for row in overdue[:3]:
            self._fact(brief, f"{row['control_key']} '{row['title']}' 기한 {row['due_at'].astimezone(KST).date().isoformat()}", "fail",
                       f"/control-items/{row['instance_control_id']}?tab=issue")
