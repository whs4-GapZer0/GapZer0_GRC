"""Read-only observer: the business records a person should act on.

Every query runs in one REPEATABLE READ, READ ONLY transaction with a short
statement timeout, scoped to the caller's readable instances. A source that
fails is reported as unavailable instead of silently becoming "nothing to do".
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from psycopg.rows import dict_row

from gapzero.errors import ApiProblem
from .connection import connect

KST = timezone(timedelta(hours=9))
LOG = logging.getLogger("gapzero.buddy")

SCOPED_CONTROLS = """
WITH scoped AS (
    SELECT c.id AS control_id, c.instance_id, COALESCE(c.owner_id, i.owner_id) AS control_assignee,
           cc.control_key, cc.title AS control_title, i.name AS instance_name,
           COALESCE(rev.mapped, false) AS isms_mapped
    FROM grc.instance_controls c
    JOIN grc.instances i ON i.id = c.instance_id
    JOIN catalog.common_controls cc ON cc.id = c.common_control_id
    LEFT JOIN LATERAL (
        SELECT cardinality(r.mapped_isms_p_items) > 0 AS mapped
        FROM catalog.common_control_revisions r
        WHERE r.common_control_id = cc.id ORDER BY r.id DESC LIMIT 1
    ) rev ON true
    WHERE c.instance_id = ANY(%(instances)s) AND i.lifecycle_status = 'active'
)
"""

# Each source returns: subject_id, control fields, owner_id, title, status,
# due_at, since_at and source-specific extras. ``mine`` limits to owner = actor.
SOURCES: dict[str, str] = {
    "issues": SCOPED_CONTROLS + """
        SELECT iss.id AS subject_id, s.*, COALESCE(iss.owner_id, s.control_assignee) AS owner_id,
               iss.title, iss.status, iss.severity, iss.due_at, iss.opened_at AS since_at,
               iss.record_version, NULL::text AS detail
        FROM workflow.issues iss JOIN scoped s ON s.control_id = iss.instance_control_id
        WHERE iss.status IN ('open', 'in_progress')
          AND (NOT %(mine)s OR COALESCE(iss.owner_id, s.control_assignee) = %(actor)s)
        ORDER BY iss.due_at ASC NULLS LAST, iss.id LIMIT 60""",
    "retests": SCOPED_CONTROLS + """
        SELECT iss.id AS subject_id, s.*, COALESCE(iss.owner_id, s.control_assignee) AS owner_id,
               iss.title, 'pending_retest' AS status, iss.severity, a.retest_due_at AS due_at,
               iss.updated_at AS since_at, iss.record_version, NULL::text AS detail
        FROM workflow.issues iss JOIN scoped s ON s.control_id = iss.instance_control_id
        LEFT JOIN workflow.verification_alerts a ON a.id = iss.alert_id
        WHERE iss.status = 'resolved'
          AND NOT EXISTS (SELECT 1 FROM workflow.retests r WHERE r.issue_id = iss.id AND r.outcome = 'passed')
          AND (NOT %(mine)s OR COALESCE(iss.owner_id, s.control_assignee) = %(actor)s)
        ORDER BY a.retest_due_at ASC NULLS LAST, iss.id LIMIT 60""",
    "alerts": SCOPED_CONTROLS + """
        SELECT a.id AS subject_id, s.*, s.control_assignee AS owner_id, a.title, 'failed' AS status,
               NULL::text AS severity, NULL::timestamptz AS due_at, a.detected_at AS since_at,
               NULL::integer AS record_version,
               -- The run's own summary is a count; the reasons live in the finding index (0044).
               COALESCE((SELECT string_agg(f.summary, ' / ' ORDER BY f.ordinal)
                         FROM (SELECT summary, ordinal FROM testing.live_verification_snapshot_findings
                               WHERE test_run_id = a.source_id AND judgment = 'failed' ORDER BY ordinal LIMIT 3) f),
                        a.finding_summary) AS detail
        FROM workflow.verification_alerts a JOIN scoped s ON s.control_id = a.instance_control_id
        WHERE a.resolution_state = 'open'
          AND NOT EXISTS (SELECT 1 FROM testing.test_runs p WHERE p.instance_control_id = a.instance_control_id
                          AND p.status = 'passed' AND p.completed_at > a.detected_at)
          AND (NOT %(mine)s OR s.control_assignee = %(actor)s)
        ORDER BY a.detected_at ASC, a.id LIMIT 60""",
    "requests": SCOPED_CONTROLS + """
        SELECT r.id AS subject_id, s.*, r.assignee_id AS owner_id, r.title, r.state AS status,
               NULL::text AS severity, r.due_at, r.created_at AS since_at, NULL::integer AS record_version,
               NULL::text AS detail
        FROM evidence.evidence_requests r JOIN scoped s ON s.control_id = r.instance_control_id
        WHERE r.state IN ('open', 'rejected')
          AND (NOT %(mine)s OR r.assignee_id = %(actor)s)
        ORDER BY r.due_at ASC NULLS LAST, r.id LIMIT 60""",
    "evidence": SCOPED_CONTROLS + """
        SELECT v.id AS subject_id, s.*, s.control_assignee AS owner_id, a.title, 'available' AS status,
               NULL::text AS severity,
               ((v.valid_until + 1)::timestamp AT TIME ZONE 'Asia/Seoul') AS due_at,
               v.submitted_at AS since_at, NULL::integer AS record_version, a.id AS detail
        FROM evidence.control_evidence_links l
        JOIN scoped s ON s.control_id = l.instance_control_id
        JOIN evidence.evidence_assets a ON a.id = l.evidence_asset_id
        JOIN LATERAL (
            SELECT ev.* FROM evidence.evidence_versions ev
            WHERE ev.evidence_asset_id = l.evidence_asset_id
              AND (l.link_mode = 'rolling' OR ev.id = l.snapshot_version_id)
              AND ev.content_status = 'available'
            ORDER BY ev.version_no DESC LIMIT 1
        ) v ON true
        WHERE l.unlinked_at IS NULL AND v.valid_until IS NOT NULL
          AND v.valid_until < (%(now)s AT TIME ZONE 'Asia/Seoul')::date + 15
          AND NOT EXISTS (SELECT 1 FROM evidence.evidence_requests q WHERE q.instance_control_id = l.instance_control_id
                          AND q.state IN ('draft', 'open', 'submitted', 'in_review'))
          AND (NOT %(mine)s OR s.control_assignee = %(actor)s)
        ORDER BY v.valid_until ASC, v.id LIMIT 60""",
    "exceptions": SCOPED_CONTROLS + """
        SELECT e.id AS subject_id, s.*, s.control_assignee AS owner_id,
               COALESCE(iss.title, '승인된 예외') AS title, e.status, NULL::text AS severity,
               LEAST(e.expires_at, e.review_at) AS due_at, e.created_at AS since_at,
               NULL::integer AS record_version, NULL::text AS detail
        FROM workflow.exceptions e JOIN scoped s ON s.control_id = e.instance_control_id
        LEFT JOIN workflow.issues iss ON iss.id = e.issue_id
        WHERE e.status = 'active' AND LEAST(e.expires_at, e.review_at) IS NOT NULL
          AND LEAST(e.expires_at, e.review_at) < %(now)s + interval '14 days'
          AND (NOT %(mine)s OR s.control_assignee = %(actor)s)
        ORDER BY due_at ASC, subject_id LIMIT 60""",
    "pending_judgments": SCOPED_CONTROLS + """
        SELECT * FROM (
            SELECT DISTINCT ON (t.instance_control_id) t.id AS subject_id, s.*, s.control_assignee AS owner_id,
                   COALESCE(d.title, s.control_title) AS title, t.status, NULL::text AS severity,
                   NULL::timestamptz AS due_at, t.completed_at AS since_at, NULL::integer AS record_version,
                   COALESCE((SELECT string_agg(f.summary, ' / ' ORDER BY f.ordinal)
                             FROM (SELECT summary, ordinal FROM testing.live_verification_snapshot_findings
                                   WHERE test_run_id = t.id ORDER BY ordinal LIMIT 3) f),
                            t.finding_summary) AS detail
            FROM testing.test_runs t JOIN scoped s ON s.control_id = t.instance_control_id
            LEFT JOIN testing.test_definition_revisions rev ON rev.id = t.test_definition_revision_id
            LEFT JOIN testing.test_definitions d ON d.id = rev.test_definition_id
            WHERE t.status IN ('passed', 'failed', 'blocked', 'inconclusive') AND t.completed_at IS NOT NULL
              AND t.completed_at <= %(now)s
              AND (NOT %(mine)s OR s.control_assignee = %(actor)s)
            ORDER BY t.instance_control_id, t.completed_at DESC, t.id DESC
        ) latest WHERE status IN ('blocked', 'inconclusive')
        ORDER BY since_at ASC LIMIT 60""",
}

REVIEWS = """
    SELECT n.id::text AS subject_id, n.kind AS status, n.title, n.href, n.instance_name, n.control_name,
           n.created_at AS since_at
    FROM workflow.notifications n
    WHERE n.recipient_id = %(actor)s AND n.read_at IS NULL
      AND n.kind IN ('evidence_review_needed', 'evidence_changes_needed')
    ORDER BY n.id DESC LIMIT 20"""

EFFECT = SCOPED_CONTROLS + """,
runs AS (
    SELECT t.instance_control_id, t.status, t.completed_at,
           lag(t.status) OVER (PARTITION BY t.instance_control_id ORDER BY t.completed_at, t.id) AS previous
    FROM testing.test_runs t JOIN scoped s ON s.control_id = t.instance_control_id
    WHERE t.status IN ('passed', 'failed') AND t.completed_at IS NOT NULL AND t.completed_at <= %(now)s
      AND (NOT %(mine)s OR s.control_assignee = %(actor)s)
),
starts AS (
    SELECT instance_control_id, completed_at AS failed_at FROM runs
    WHERE status = 'failed' AND previous IS DISTINCT FROM 'failed'
      AND completed_at >= %(now)s - interval '90 days'
),
pairs AS (
    SELECT f.failed_at,
           (SELECT min(r.completed_at) FROM runs r WHERE r.instance_control_id = f.instance_control_id
              AND r.status = 'passed' AND r.completed_at > f.failed_at) AS passed_at
    FROM starts f
)
SELECT count(*) FILTER (WHERE passed_at IS NOT NULL) AS closed,
       count(*) FILTER (WHERE passed_at IS NULL) AS open,
       avg(extract(epoch FROM passed_at - failed_at) / 86400.0) FILTER (WHERE passed_at IS NOT NULL) AS avg_days,
       count(*) FILTER (WHERE passed_at >= (date_trunc('day', %(now)s AT TIME ZONE 'Asia/Seoul') AT TIME ZONE 'Asia/Seoul'))
           AS verified_today
FROM pairs"""

GUARD_TOTALS = """
    SELECT count(*) FILTER (WHERE decision IN ('blocked', 'stripped') AND direction = 'outbound') AS outbound,
           count(*) FILTER (WHERE decision IN ('blocked', 'stripped') AND direction = 'inbound') AS inbound
    FROM buddy.guard_events
    WHERE occurred_at >= %(now)s - interval '30 days'
      -- the person's own questions, plus redactions from background lookups (no actor)
      AND (actor_id = %(actor)s OR (actor_id IS NULL AND direction = 'inbound'))"""


class PostgresBuddyReader:
    def __init__(self, connection_factory: Callable | None = None):
        self.connection_factory = connection_factory or connect

    def read(self, principal: dict[str, Any], *, mine: bool) -> dict[str, Any]:
        actor = principal.get("actor_id")
        instances = [str(item) for item in principal.get("instance_ids") or []]
        if not actor:
            raise ApiProblem(401, "BUDDY_AUTH_REQUIRED", "활성 사용자로 로그인해야 합니다.")
        try:
            with self.connection_factory() as connection:
                with connection.cursor(row_factory=dict_row) as cursor:
                    cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                    cursor.execute("SET LOCAL statement_timeout = '3s'")
                    cursor.execute("SET LOCAL TIME ZONE 'Asia/Seoul'")
                    cursor.execute("SELECT transaction_timestamp() AS now")
                    now = cursor.fetchone()["now"]
                    cursor.execute("SELECT display_name FROM iam.users WHERE id = %s", (actor,))
                    user = cursor.fetchone()
                    params = {"actor": actor, "instances": instances, "mine": mine, "now": now}
                    rows: dict[str, list[dict[str, Any]]] = {}
                    unavailable: list[str] = []
                    for name, query in [*SOURCES.items(), ("reviews", REVIEWS)]:
                        cursor.execute("SAVEPOINT buddy_source")
                        try:
                            cursor.execute(query, params)
                            rows[name] = [dict(row) for row in cursor.fetchall()]
                        except Exception as error:  # one source must not hide the others
                            cursor.execute("ROLLBACK TO SAVEPOINT buddy_source")
                            unavailable.append(name)
                            LOG.warning("buddy source unavailable: %s (%s)", name, type(error).__name__)
                        finally:
                            cursor.execute("RELEASE SAVEPOINT buddy_source")
                    effect: dict[str, Any] = {}
                    for name, query in (("verification", EFFECT), ("guards", GUARD_TOTALS)):
                        cursor.execute("SAVEPOINT buddy_effect")
                        try:
                            cursor.execute(query, params)
                            effect[name] = dict(cursor.fetchone() or {})
                        except Exception as error:
                            cursor.execute("ROLLBACK TO SAVEPOINT buddy_effect")
                            LOG.warning("buddy effect unavailable: %s (%s)", name, type(error).__name__)
                        finally:
                            cursor.execute("RELEASE SAVEPOINT buddy_effect")
                    cve_ids = _cves_in(rows)
                    cves: dict[str, dict[str, Any]] = {}
                    if cve_ids:
                        cursor.execute("SAVEPOINT buddy_cves")
                        try:
                            cursor.execute("SELECT cve_id, payload FROM buddy.cve_cache WHERE cve_id = ANY(%s)", (cve_ids,))
                            cves = {row["cve_id"]: row["payload"] for row in cursor.fetchall()}
                        except Exception:
                            cursor.execute("ROLLBACK TO SAVEPOINT buddy_cves")
                        finally:
                            cursor.execute("RELEASE SAVEPOINT buddy_cves")
        except ApiProblem:
            raise
        except Exception as error:
            LOG.warning("buddy snapshot unavailable (%s)", type(error).__name__)
            raise ApiProblem(503, "BUDDY_DATA_UNAVAILABLE", "운영 DB를 읽지 못했어요. 잠시 뒤 다시 확인할게요.") from None
        if len(unavailable) == len(SOURCES) + 1:
            raise ApiProblem(503, "BUDDY_DATA_UNAVAILABLE", "운영 DB를 읽지 못했어요. 잠시 뒤 다시 확인할게요.")
        return {"now": now, "actor_id": actor, "display_name": (user or {}).get("display_name") or "",
                "rows": rows, "unavailable": unavailable, "effect": effect, "cves": cves, "cve_ids": cve_ids}


def _cves_in(rows: dict[str, list[dict[str, Any]]]) -> list[str]:
    from .guards import cve_ids
    found: list[str] = []
    for source in ("alerts", "pending_judgments", "issues", "retests"):
        for row in rows.get(source, []):
            for value in cve_ids(" ".join(str(row.get(field) or "") for field in ("title", "detail"))):
                if value not in found:
                    found.append(value)
    return found[:50]
