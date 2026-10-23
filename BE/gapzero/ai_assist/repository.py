"""Scoped repeatable-read snapshots; free text and identity never reach a model."""
from datetime import datetime, timedelta, timezone
import re

from psycopg.rows import dict_row

from framework_repository import application_connection, json_values
from gapzero.errors import ApiProblem
from .usage import KST

SOURCE_QUERIES = {
    "evidence": """SELECT l.id, l.instance_control_id AS control_id, a.title, GREATEST(l.linked_at,v.submitted_at) AS at,
        v.id AS version_id, v.content_status AS status, v.valid_until AS valid_until,
        ((v.valid_until+1)::timestamp AT TIME ZONE 'Asia/Seoul') AS due_at,
        (v.content_status='available' AND (v.valid_from IS NULL OR v.valid_from<=current_date)
          AND (v.valid_until IS NULL OR v.valid_until>=current_date)
          AND (SELECT decision FROM evidence.evidence_version_reviews WHERE evidence_version_id=v.id
               ORDER BY reviewed_at DESC,id DESC LIMIT 1)='accepted') AS usable,
        (SELECT decision FROM evidence.evidence_version_reviews WHERE evidence_version_id=v.id
         ORDER BY reviewed_at DESC,id DESC LIMIT 1) AS review_status
        FROM evidence.control_evidence_links l
        LEFT JOIN LATERAL (SELECT ev.* FROM evidence.evidence_versions ev
            WHERE ev.evidence_asset_id=l.evidence_asset_id
              AND (l.link_mode='rolling' OR ev.id=l.snapshot_version_id)
            ORDER BY (ev.content_status='available' AND (ev.valid_from IS NULL OR ev.valid_from<=current_date)
              AND (ev.valid_until IS NULL OR ev.valid_until>=current_date)
              AND (SELECT decision FROM evidence.evidence_version_reviews WHERE evidence_version_id=ev.id
                   ORDER BY reviewed_at DESC,id DESC LIMIT 1)='accepted') DESC NULLS LAST, ev.version_no DESC LIMIT 1) v ON true
        JOIN grc.instance_controls c ON c.id=l.instance_control_id
        LEFT JOIN evidence.evidence_assets a ON a.id=l.evidence_asset_id
        WHERE c.instance_id=%(instance)s AND (%(control)s::text IS NULL OR c.id=%(control)s) AND l.unlinked_at IS NULL""",
    "requests": """SELECT r.id,r.instance_control_id AS control_id,r.title,r.state AS status,r.due_at AS due_at,r.created_at AS at
        FROM evidence.evidence_requests r JOIN grc.instance_controls c ON c.id=r.instance_control_id
        WHERE c.instance_id=%(instance)s AND (%(control)s::text IS NULL OR c.id=%(control)s)
          AND r.state NOT IN ('accepted','cancelled')""",
    # Same completed-run cutoff and tie-breaker as grc.instance_control_states.
    # Planned/running runs are not completed judgments, even with a timestamp.
    "verification": """SELECT DISTINCT ON (c.id) t.id,c.id AS control_id,d.title,t.status,t.completed_at,t.completed_at AS at
        FROM testing.test_runs t JOIN grc.instance_controls c ON c.id=t.instance_control_id
        LEFT JOIN testing.test_definition_revisions r ON r.id=t.test_definition_revision_id
        LEFT JOIN testing.test_definitions d ON d.id=r.test_definition_id AND d.common_control_id=c.common_control_id
        WHERE c.instance_id=%(instance)s AND (%(control)s::text IS NULL OR c.id=%(control)s)
          AND t.status IN ('passed','failed','blocked','inconclusive')
          AND t.completed_at IS NOT NULL AND t.completed_at<=%(as_of)s
        ORDER BY c.id,t.completed_at DESC,t.id DESC""",
    # resolved is pending_retest in the public workflow, not a closed Issue.
    # Its next deadline is the alert's retest deadline. A passing retest removes
    # that deadline, but the Issue remains open until explicitly closed.
    "issues": """SELECT i.id,i.instance_control_id AS control_id,i.title,
        CASE WHEN i.status='resolved' THEN 'pending_retest' ELSE i.status END AS status,
        CASE WHEN i.status<>'resolved' THEN i.due_at
             WHEN NOT EXISTS (SELECT 1 FROM workflow.retests r WHERE r.issue_id=i.id
                              AND r.outcome='passed' AND r.executed_at<=%(as_of)s)
             THEN a.retest_due_at END AS due_at,i.updated_at AS at
        FROM workflow.issues i JOIN grc.instance_controls c ON c.id=i.instance_control_id
        LEFT JOIN workflow.verification_alerts a ON a.id=i.alert_id
        WHERE c.instance_id=%(instance)s AND (%(control)s::text IS NULL OR c.id=%(control)s)
          AND i.status<>'closed' AND i.opened_at<=%(as_of)s""",
    "exceptions": """SELECT e.id,e.instance_control_id AS control_id,i.title,e.status,LEAST(e.expires_at,e.review_at) AS due_at,e.updated_at AS at
        FROM workflow.exceptions e JOIN grc.instance_controls c ON c.id=e.instance_control_id
        LEFT JOIN workflow.issues i ON i.id=e.issue_id AND i.instance_control_id=c.id
        WHERE c.instance_id=%(instance)s AND (%(control)s::text IS NULL OR c.id=%(control)s)
          AND e.status NOT IN ('rejected','expired','cancelled')""",
    "history": """SELECT h.id,h.instance_control_id AS control_id,h.type AS status,h.occurred_at AS at,
        COALESCE(i.title,q.title,d.title,a.title) AS title
        FROM workflow.control_events h JOIN grc.instance_controls c ON c.id=h.instance_control_id
        LEFT JOIN workflow.issues i ON h.subject_type='issue' AND i.id=h.subject_id AND i.instance_control_id=c.id
        LEFT JOIN evidence.evidence_requests q ON h.subject_type='evidence_request' AND q.id=h.subject_id AND q.instance_control_id=c.id
        LEFT JOIN testing.test_runs t ON h.subject_type='test_run' AND t.id=h.subject_id AND t.instance_control_id=c.id
        LEFT JOIN testing.test_definition_revisions r ON r.id=t.test_definition_revision_id
        LEFT JOIN testing.test_definitions d ON d.id=r.test_definition_id AND d.common_control_id=c.common_control_id
        LEFT JOIN evidence.evidence_versions v ON h.subject_type='evidence_version' AND v.id=h.subject_id
        LEFT JOIN evidence.evidence_assets a ON a.id=v.evidence_asset_id AND EXISTS
            (SELECT 1 FROM evidence.control_evidence_links link WHERE link.instance_control_id=c.id AND link.evidence_asset_id=a.id)
        WHERE c.instance_id=%(instance)s AND (%(control)s::text IS NULL OR c.id=%(control)s)
          AND (%(since)s::timestamptz IS NULL OR h.occurred_at>=%(since)s) AND h.occurred_at<=%(as_of)s""",
    "audit": """SELECT a.id::text AS id,c.id AS control_id,a.event_type AS status,a.occurred_at AS at,
        COALESCE(q.title,asset.title) AS title
        FROM audit.audit_events a JOIN audit.audit_streams s ON s.id=a.audit_stream_id
        JOIN grc.instance_controls c ON c.instance_id=s.instance_id
        LEFT JOIN evidence.evidence_requests q ON a.subject_type='evidence_request' AND q.id=a.subject_id AND q.instance_control_id=c.id
        LEFT JOIN evidence.evidence_versions av ON a.subject_type='evidence_version' AND av.id=a.subject_id
        LEFT JOIN evidence.control_evidence_links al ON a.subject_type='evidence_link' AND al.id=a.subject_id AND al.instance_control_id=c.id
        LEFT JOIN evidence.evidence_assets asset ON asset.id=COALESCE(av.evidence_asset_id,al.evidence_asset_id)
        WHERE c.instance_id=%(instance)s AND (%(control)s::text IS NULL OR c.id=%(control)s)
          AND (%(since)s::timestamptz IS NULL OR a.occurred_at>=%(since)s) AND a.occurred_at<=%(as_of)s
          AND ((a.subject_type='instance_control' AND a.subject_id=c.id) OR EXISTS (SELECT 1 FROM evidence.control_evidence_links l
            JOIN evidence.evidence_versions v ON v.evidence_asset_id=l.evidence_asset_id
            WHERE l.instance_control_id=c.id AND l.unlinked_at IS NULL AND a.subject_type='evidence_version' AND a.subject_id=v.id
              AND (l.link_mode='rolling' OR v.id=l.snapshot_version_id))
            OR EXISTS (SELECT 1 FROM evidence.control_evidence_links l WHERE l.instance_control_id=c.id
                AND a.subject_type='evidence_link' AND a.subject_id=l.id)
            OR EXISTS (SELECT 1 FROM evidence.evidence_requests r WHERE r.instance_control_id=c.id
                AND a.subject_type='evidence_request' AND a.subject_id=r.id))""",
}

PRIORITY_QUERY = """WITH issues AS (""" + SOURCE_QUERIES["issues"] + """),
    verification AS (""" + SOURCE_QUERIES["verification"] + """)
    SELECT c.id,c.id AS control_id,c.created_at AS at,'needs_review' AS status,
    (CASE WHEN EXISTS (SELECT 1 FROM issues i WHERE i.control_id=c.id AND i.due_at<%(as_of)s) THEN 5
      WHEN v.status='failed' THEN 4
      WHEN EXISTS (SELECT 1 FROM issues i WHERE i.control_id=c.id) THEN 3
      WHEN EXISTS (SELECT 1 FROM evidence.evidence_requests r WHERE r.instance_control_id=c.id
                   AND r.state NOT IN ('accepted','cancelled')) THEN 2 ELSE 0 END) AS score
    FROM grc.instance_controls c LEFT JOIN verification v ON v.control_id=c.id
    WHERE c.instance_id=%(instance)s"""


def windows(now):
    today = now.astimezone(KST).replace(hour=0, minute=0, second=0, microsecond=0)
    return {"recent_from": (today - timedelta(days=7)).isoformat(), "recent_until": now.isoformat(),
            "upcoming_from": today.isoformat(), "upcoming_until": (today + timedelta(days=7)).isoformat(),
            "timezone": "Asia/Seoul"}


class PostgresAIReader:
    def __init__(self, connection_factory=application_connection):
        self.connection_factory = connection_factory

    def read(self, kind, target_id, principal):
        if not re.fullmatch(r"[0-9]{12}", target_id):
            raise ApiProblem(404, "AI_TARGET_NOT_FOUND", "조회 가능한 대상을 찾을 수 없습니다.")
        try:
            with self.connection_factory() as connection:
                with connection.cursor(row_factory=dict_row) as cursor:
                    cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                    cursor.execute("SET LOCAL statement_timeout = '3s'")
                    cursor.execute("SET LOCAL TIME ZONE 'Asia/Seoul'")
                    cursor.execute("SELECT transaction_timestamp() AS at")
                    now = cursor.fetchone()["at"]
                    if kind == "control":
                        cursor.execute("SELECT instance_id FROM grc.instance_controls WHERE id=%s", (target_id,))
                        row = cursor.fetchone()
                        instance_id = row["instance_id"] if row else None
                    else:
                        cursor.execute("SELECT id AS instance_id FROM grc.instances WHERE id=%s", (target_id,))
                        row = cursor.fetchone()
                        instance_id = row["instance_id"] if row else None
                    # Same 404 for a missing target and one outside the caller's readable scope.
                    readable = {str(item) for item in principal.get("instance_ids") or []}
                    if not instance_id or not principal.get("actor_id") or instance_id not in readable:
                        raise ApiProblem(404, "AI_TARGET_NOT_FOUND", "조회 가능한 대상을 찾을 수 없습니다.")
                    window = windows(now)
                    params = {"instance": instance_id, "control": target_id if kind == "control" else None,
                              "since": window["recent_from"] if kind == "instance" else None, "as_of": now,
                              "until": window["upcoming_until"], "today": window["upcoming_from"]}
                    sources, unavailable = {}, []
                    queries = dict(SOURCE_QUERIES)
                    if kind == "instance":
                        queries["priority_controls"] = """SELECT id,control_id,at,score,
                            CASE score WHEN 5 THEN 'overdue_issue' WHEN 4 THEN 'failed_test'
                            WHEN 3 THEN 'open_issue' ELSE 'open_evidence_request' END AS status
                            FROM (""" + PRIORITY_QUERY + ") ranked WHERE score>0"
                    for name, sql in queries.items():
                        cursor.execute("SAVEPOINT ai_source")
                        try:
                            extra = ",count(*) FILTER (WHERE status='failed') AS failed_count" if name == "verification" else (
                                ",count(*) FILTER (WHERE usable IS NOT TRUE) AS attention_count" if name == "evidence" else (
                                    ",count(*) FILTER (WHERE due_at<%(as_of)s) AS overdue_count" if name in {"requests", "issues", "exceptions"} else ""))
                            cursor.execute("SELECT count(*) AS count,max(at) AS latest_at" + extra + " FROM (" + sql + ") records", params)
                            facts = dict(cursor.fetchone())
                            if name in {"evidence", "requests", "issues", "exceptions"}:
                                cursor.execute("SELECT count(*) AS count FROM (" + sql + ") records WHERE due_at>=%(today)s AND due_at<%(until)s", params)
                                facts["upcoming_count"] = cursor.fetchone()["count"]
                            limit = 3 if name == "priority_controls" else 20
                            order = "score DESC,id" if name == "priority_controls" else (
                                "(status IN ('failed','blocked','inconclusive')) DESC,at DESC,id" if name == "verification" else (
                                    "(usable IS NOT TRUE) DESC,at DESC,id" if name == "evidence" else (
                                        "due_at ASC NULLS LAST,at DESC,id" if name in {"requests", "issues", "exceptions"} else "at DESC,id")))
                            if kind == "control":
                                # Full group counts and a representative of each state precede
                                # the sample cap. A page of failed records must not hide passes.
                                group = "CASE WHEN usable IS TRUE THEN 'usable' ELSE 'needs_review' END" if name == "evidence" else "status"
                                cursor.execute("SELECT " + group + " AS state,count(*) AS count FROM (" + sql + ") records GROUP BY 1", params)
                                facts["group_counts"] = {row["state"]: row["count"] for row in cursor.fetchall()}
                                sample_sql = "SELECT *,row_number() OVER (PARTITION BY " + group + " ORDER BY " + order + ") AS sample_rank FROM (" + sql + ") records"
                                order = "sample_rank," + order
                            else:
                                sample_sql = sql
                            cursor.execute("SELECT * FROM (" + sample_sql + ") records ORDER BY " + order + " LIMIT " + str(limit), params)
                            facts["records"] = cursor.fetchall()
                            if kind == "control" and name == "verification":
                                for row in facts["records"]:
                                    # The immutable DB index describes connector sources,
                                    # not individual checks. Never read raw snapshot objects.
                                    cursor.execute("""SELECT judgment AS status,count(*) AS count,min(source) AS title
                                        FROM testing.live_verification_snapshot_sources WHERE test_run_id=%s
                                        GROUP BY judgment ORDER BY judgment""", (row["id"],))
                                    row["source_groups"] = cursor.fetchall()
                            facts["truncated"] = facts["count"] > limit
                            sources[name] = facts
                        except Exception:
                            cursor.execute("ROLLBACK TO SAVEPOINT ai_source")
                            unavailable.append(name)
                        finally:
                            cursor.execute("RELEASE SAVEPOINT ai_source")
                    if not sources:
                        raise ApiProblem(503, "AI_DATA_UNAVAILABLE", "조회 가능한 운영 데이터 소스가 없습니다.")
                    return json_values({"kind": kind, "target_id": target_id, "instance_id": instance_id,
                                        "data_as_of": now, "window": window, "sources": sources,
                                        "unavailable_sources": unavailable})
        except ApiProblem:
            raise
        except Exception:
            raise ApiProblem(503, "AI_DATA_UNAVAILABLE", "운영 DB 스냅샷을 조회할 수 없습니다.") from None
