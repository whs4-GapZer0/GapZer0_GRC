"""Everything GapZer0 already knows about one instance control, read once.

One REPEATABLE READ, READ ONLY transaction with a short statement timeout,
like the feed. No provider is contacted and no object storage is read: the
"why" comes from the finding index (0044). A source that cannot be read is
reported in ``unavailable`` instead of being treated as "nothing wrong".
"""
from __future__ import annotations

import logging
from typing import Any, Callable

from psycopg.rows import dict_row

from gapzero.errors import ApiProblem
from gapzero.verification import snapshots

from ..connection import connect

LOG = logging.getLogger("gapzero.buddy")

CONTROL = """
SELECT c.id, c.instance_id, i.name AS instance_name, i.lifecycle_status, c.frequency, c.common_control_id,
       cc.control_key, cc.title, COALESCE(c.owner_id, i.owner_id) AS assignee_id, u.display_name AS assignee_name,
       rev.domain, rev.objective, rev.statement, rev.implementation_guidance, rev.assessment_question,
       rev.evidence_requirements, rev.mapped_isms_p_items, rev.mapped_csf_items
FROM grc.instance_controls c
JOIN grc.instances i ON i.id = c.instance_id
JOIN catalog.common_controls cc ON cc.id = c.common_control_id
LEFT JOIN iam.users u ON u.id = COALESCE(c.owner_id, i.owner_id)
LEFT JOIN LATERAL (SELECT r.* FROM catalog.common_control_revisions r WHERE r.common_control_id = cc.id
                   ORDER BY r.id DESC LIMIT 1) rev ON true
WHERE c.id = %(control)s"""

QUERIES: dict[str, tuple[str, bool]] = {
    # (sql, many)
    "state": ("""SELECT operational_state, state_group, latest_judgment, latest_tested_at, usable_evidence_count
                 FROM grc.instance_control_states(%(now)s) WHERE instance_control_id = %(control)s""", False),
    "latest_run": ("""SELECT t.id, t.status, t.finding_summary, t.completed_at, rev.method, rev.sample, rev.pass_criteria,
                             rev.collection_mode, rev.manual_checklist, d.title AS definition_title,
                             (s.test_run_id IS NOT NULL) AS is_snapshot
                      FROM testing.test_runs t
                      LEFT JOIN testing.test_definition_revisions rev ON rev.id = t.test_definition_revision_id
                      LEFT JOIN testing.test_definitions d ON d.id = rev.test_definition_id
                      LEFT JOIN testing.live_verification_snapshots s ON s.test_run_id = t.id
                      WHERE t.instance_control_id = %(control)s AND t.completed_at IS NOT NULL AND t.completed_at <= %(now)s
                        AND t.status IN ('passed', 'failed', 'blocked', 'inconclusive')
                      ORDER BY t.completed_at DESC, t.id DESC LIMIT 1""", False),
    "definition": ("""SELECT rev.method, rev.sample, rev.pass_criteria, rev.collection_mode, rev.manual_checklist, d.title
                      FROM testing.test_definitions d
                      JOIN LATERAL (SELECT r.* FROM testing.test_definition_revisions r WHERE r.test_definition_id = d.id
                                    ORDER BY r.id DESC LIMIT 1) rev ON true
                      JOIN grc.instance_controls c ON c.common_control_id = d.common_control_id
                      WHERE c.id = %(control)s AND d.status = 'active'
                      ORDER BY d.id DESC LIMIT 1""", False),
    "snapshot": ("""SELECT s.test_run_id, s.collected_at, t.status,
                           scan.status AS scan_status, scan.finding_count, scan.omitted_count
                    FROM testing.live_verification_snapshots s
                    JOIN testing.test_runs t ON t.id = s.test_run_id
                    LEFT JOIN testing.live_verification_snapshot_finding_scans scan ON scan.test_run_id = s.test_run_id
                    WHERE s.instance_control_id = %(control)s AND s.collected_at <= %(now)s
                    ORDER BY s.collected_at DESC, s.test_run_id DESC LIMIT 1""", False),
    "manual": ("""SELECT m.checked_question_ids, m.checklist_total, m.created_at, t.status
                  FROM testing.manual_verification_results m JOIN testing.test_runs t ON t.id = m.test_run_id
                  WHERE m.instance_control_id = %(control)s
                  ORDER BY m.created_at DESC LIMIT 1""", False),
    "issues": ("""SELECT iss.id, iss.title, iss.status, iss.severity, iss.due_at, iss.alert_id, iss.record_version,
                         COALESCE(iss.owner_id, %(assignee)s) AS owner_id, a.retest_due_at
                  FROM workflow.issues iss LEFT JOIN workflow.verification_alerts a ON a.id = iss.alert_id
                  WHERE iss.instance_control_id = %(control)s AND iss.status IN ('open', 'in_progress', 'resolved')
                  ORDER BY iss.due_at ASC NULLS LAST, iss.id LIMIT 10""", True),
    "alerts": ("""SELECT a.id, a.title, a.detected_at, a.finding_summary FROM workflow.verification_alerts a
                  WHERE a.instance_control_id = %(control)s AND a.resolution_state = 'open'
                  ORDER BY a.detected_at DESC, a.id DESC LIMIT 5""", True),
    "requests": ("""SELECT r.id, r.title, r.state, r.due_at FROM evidence.evidence_requests r
                    WHERE r.instance_control_id = %(control)s AND r.state IN ('draft', 'open', 'submitted', 'in_review', 'rejected')
                    ORDER BY r.due_at ASC NULLS LAST, r.id LIMIT 10""", True),
    "evidence": ("""SELECT a.id AS asset_id, a.title, v.id AS version_id, v.valid_until, v.submitted_at
                    FROM evidence.control_evidence_links l
                    JOIN evidence.evidence_assets a ON a.id = l.evidence_asset_id
                    JOIN LATERAL (SELECT ev.* FROM evidence.evidence_versions ev
                                  WHERE ev.evidence_asset_id = l.evidence_asset_id
                                    AND (l.link_mode = 'rolling' OR ev.id = l.snapshot_version_id)
                                    AND ev.content_status = 'available'
                                  ORDER BY ev.version_no DESC LIMIT 1) v ON true
                    WHERE l.instance_control_id = %(control)s AND l.unlinked_at IS NULL
                      AND COALESCE(v.metadata->>'snapshot_kind', '') <> 'live_verification'
                    ORDER BY v.valid_until ASC NULLS LAST LIMIT 20""", True),
    "reviews": ("""SELECT rv.decision, rv.comment, rv.reviewed_at, a.title
                   FROM evidence.evidence_version_reviews rv
                   JOIN evidence.evidence_versions v ON v.id = rv.evidence_version_id
                   JOIN evidence.evidence_assets a ON a.id = v.evidence_asset_id
                   JOIN evidence.control_evidence_links l ON l.evidence_asset_id = a.id AND l.unlinked_at IS NULL
                   WHERE l.instance_control_id = %(control)s AND rv.decision IN ('rejected', 'needs_information')
                     AND rv.reviewed_at >= %(now)s - interval '60 days'
                   ORDER BY rv.reviewed_at DESC LIMIT 3""", True),
    "exceptions": ("""SELECT e.id, e.status, e.expires_at, e.review_at FROM workflow.exceptions e
                      WHERE e.instance_control_id = %(control)s AND e.status = 'active'
                      ORDER BY LEAST(e.expires_at, e.review_at) ASC NULLS LAST LIMIT 3""", True),
}
FINDINGS = """SELECT ordinal, source, judgment, cause, target, reference, summary, kind, finding_id,
                     connection_state, severity, setup_keys
              FROM testing.live_verification_snapshot_findings WHERE test_run_id = %s ORDER BY ordinal LIMIT 200"""
SOURCES = """SELECT source, judgment, observation_count, unconnected_count
             FROM testing.live_verification_snapshot_sources WHERE test_run_id = %s ORDER BY source"""


def _many(cursor: Any, sql: str, params: Any) -> list[dict[str, Any]]:
    cursor.execute(sql, params)
    return [dict(row) for row in cursor.fetchall()]


class GuideReader:
    def __init__(self, connection_factory: Callable | None = None):
        self.connection_factory = connection_factory or connect

    def read(self, principal: dict[str, Any], instance_control_id: str) -> dict[str, Any]:
        if not isinstance(instance_control_id, str) or not instance_control_id.isdigit() or len(instance_control_id) != 12:
            raise ApiProblem(404, "BUDDY_GUIDE_TARGET", "통제 항목을 찾지 못했어요.")
        readable = {str(item) for item in principal.get("instance_ids") or []}
        try:
            with self.connection_factory() as connection:
                with connection.cursor(row_factory=dict_row) as cursor:
                    cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                    cursor.execute("SET LOCAL statement_timeout = '4s'")
                    cursor.execute("SELECT transaction_timestamp() AS now")
                    now = cursor.fetchone()["now"]
                    cursor.execute(CONTROL, {"control": instance_control_id})
                    control = cursor.fetchone()
                    if control is None or str(control["instance_id"]) not in readable:
                        raise ApiProblem(404, "BUDDY_GUIDE_TARGET", "통제 항목을 찾지 못했어요.")
                    control = dict(control)
                    params = {"control": instance_control_id, "now": now, "assignee": control["assignee_id"]}
                    data: dict[str, Any] = {"now": now, "control": control, "unavailable": []}
                    for name, (sql, many) in QUERIES.items():
                        cursor.execute(f"SAVEPOINT guide_{name}")
                        try:
                            if many:
                                data[name] = _many(cursor, sql, params)
                            else:
                                cursor.execute(sql, params)
                                row = cursor.fetchone()
                                data[name] = dict(row) if row else None
                        except Exception as error:  # one source must not hide the others
                            cursor.execute(f"ROLLBACK TO SAVEPOINT guide_{name}")
                            data[name] = [] if many else None
                            data["unavailable"].append(name)
                            LOG.warning("buddy guide source unavailable: %s (%s)", name, type(error).__name__)
                        finally:
                            cursor.execute(f"RELEASE SAVEPOINT guide_{name}")
                    data["findings"], data["sources"] = [], []
                    snapshot = data.get("snapshot")
                    if snapshot:
                        for name, sql in (("findings", FINDINGS), ("sources", SOURCES)):
                            cursor.execute(f"SAVEPOINT guide_{name}")
                            try:
                                data[name] = _many(cursor, sql, (snapshot["test_run_id"],))
                            except Exception as error:
                                cursor.execute(f"ROLLBACK TO SAVEPOINT guide_{name}")
                                data["unavailable"].append(name)
                                LOG.warning("buddy guide source unavailable: %s (%s)", name, type(error).__name__)
                            finally:
                                cursor.execute(f"RELEASE SAVEPOINT guide_{name}")
                    from . import locations

                    cursor.execute("SAVEPOINT guide_locations")
                    try:
                        data["locations"] = locations.list_for(cursor, control["instance_id"], control["control_key"])
                    except Exception as error:
                        cursor.execute("ROLLBACK TO SAVEPOINT guide_locations")
                        data["locations"] = locations.list_for_defaults(control["control_key"])
                        data["unavailable"].append("locations")
                        LOG.warning("buddy guide locations unavailable (%s)", type(error).__name__)
                    finally:
                        cursor.execute("RELEASE SAVEPOINT guide_locations")
        except ApiProblem:
            raise
        except Exception as error:
            LOG.warning("buddy guide unavailable (%s)", type(error).__name__)
            raise ApiProblem(503, "BUDDY_DATA_UNAVAILABLE", "운영 DB를 읽지 못했어요. 잠시 뒤 다시 확인할게요.") from None
        snapshot = data.get("snapshot")
        data["next_collection_at"] = (
            snapshots.next_scheduled_at(control["frequency"], snapshot["collected_at"]) if snapshot and control.get("frequency") else None
        )
        return data
