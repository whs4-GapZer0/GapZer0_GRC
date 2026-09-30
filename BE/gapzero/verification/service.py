"""Database-backed Test & Review response composition."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import psycopg

from gapzero.errors import ApiProblem
from gapzero.verification import live
from gapzero.verification.snapshots import next_scheduled_at


Connection = psycopg.Connection[dict[str, Any]]


def _iso(value: datetime | None) -> str | None:
    return None if value is None else value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def control(connection: Connection, control_id: str, allowed_instances: set[str] | None) -> dict[str, Any]:
    row = connection.execute(
        """SELECT ic.id,ic.instance_id,ic.frequency,cc.control_key,cc.title,
                  revision.assessment_question,revision.evidence_requirements
           FROM grc.instance_controls AS ic
           JOIN catalog.common_controls AS cc ON cc.id=ic.common_control_id
           JOIN LATERAL (
               SELECT assessment_question,evidence_requirements
               FROM catalog.common_control_revisions
               WHERE common_control_id=cc.id ORDER BY id DESC LIMIT 1
           ) AS revision ON true
           WHERE ic.id=%s""",
        (control_id,),
    ).fetchone()
    if row is None or (allowed_instances is not None and row["instance_id"] not in allowed_instances):
        raise ApiProblem(404, "INSTANCE_CONTROL_NOT_FOUND", "Instance Control을 찾을 수 없습니다.")
    return row


def evidence_results(connection: Connection, control_id: str) -> list[dict[str, Any]]:
    rows = connection.execute(
        """SELECT version.id AS evidence_version_id,
                  COALESCE(version.metadata->>'original_filename',asset.asset_key,version.id) AS evidence_reference,
                  asset.title AS evidence_title,
                  COALESCE(user_row.id,'010000000000') AS submitted_by_id,
                  COALESCE(user_row.display_name,'System') AS submitted_by_name,
                  run.completed_at AS tested_at,run.status AS judgment,
                  COALESCE(run.finding_summary,'') AS finding_summary,
                  alert.retest_due_at
           FROM testing.test_runs AS run
           JOIN testing.test_run_evidence AS run_evidence ON run_evidence.test_run_id=run.id
           JOIN evidence.evidence_versions AS version ON version.id=run_evidence.evidence_version_id
           JOIN evidence.evidence_assets AS asset ON asset.id=version.evidence_asset_id
           LEFT JOIN iam.users AS user_row ON user_row.id=version.submitted_by
           LEFT JOIN workflow.verification_alerts AS alert
             ON alert.source_type='test_run' AND alert.source_id=run.id AND alert.instance_control_id=run.instance_control_id
           WHERE run.instance_control_id=%s
           ORDER BY run.completed_at DESC NULLS LAST,run.id DESC,version.id""",
        (control_id,),
    ).fetchall()
    normalized = {"passed", "failed", "inconclusive"}
    return [
        {
            "evidence_version_id": row["evidence_version_id"],
            "evidence_reference": row["evidence_reference"],
            "evidence_title": row["evidence_title"],
            "submitted_by": {"id": row["submitted_by_id"], "display_name": row["submitted_by_name"]},
            "tested_at": _iso(row["tested_at"]),
            "judgment": row["judgment"] if row["judgment"] in normalized else "inconclusive",
            "finding_summary": row["finding_summary"],
            "retest_due_at": _iso(row["retest_due_at"]),
        }
        for row in rows
    ]


def next_test_at(frequency: str, latest: datetime | None) -> str | None:
    return _iso(next_scheduled_at(frequency, latest))


def response(connection: Connection, control_id: str, allowed_instances: set[str] | None = None) -> dict[str, Any]:
    selected = control(connection, control_id, allowed_instances)
    results = evidence_results(connection, control_id)
    latest = next((item["tested_at"] for item in results if item["tested_at"]), None)
    latest_at = datetime.fromisoformat(latest.replace("Z", "+00:00")) if latest else None
    passed = sum(item["judgment"] == "passed" for item in results)
    failed = sum(item["judgment"] == "failed" for item in results)
    inconclusive = sum(item["judgment"] == "inconclusive" for item in results)
    due = any(item["retest_due_at"] for item in results if item["judgment"] == "failed")
    status = "retest_due" if due else "improvement_required" if failed else "operating"
    definition = {
        "description": selected["assessment_question"] or selected["title"],
        "method": "자동 API 조회 + 저장된 증적별 시험 결과",
        "sample": "현재 접근 가능한 대상 전체",
        "pass_criteria": selected["evidence_requirements"] or "통제 기준을 충족하고 실패 결과가 없어야 합니다.",
    }
    return {
        "instance_control_id": control_id,
        "definition": definition,
        "cycle": {
            "evidence_total": len(results),
            "passed_count": passed,
            "failed_count": failed,
            "inconclusive_count": inconclusive,
            "status": status,
            "latest_tested_at": _iso(latest_at),
            "next_test_at": next_test_at(selected["frequency"], latest_at),
        },
        "evidence_results": results,
        "live_observations": live.collect(selected["control_key"]),
    }
