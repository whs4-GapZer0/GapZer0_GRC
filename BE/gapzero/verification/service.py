"""Database-backed Test & Review response composition."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import psycopg

from gapzero.errors import ApiProblem
from gapzero.verification import live, snapshots
from gapzero.verification.snapshots import next_scheduled_at


Connection = psycopg.Connection[dict[str, Any]]

# Provider observations are retained with their immutable evidence snapshots.
# A connector that has been retired must nevertheless disappear from active
# verification responses immediately, rather than waiting for the next cycle.
_RETIRED_SOURCE_MARKERS = ("fr" "appe",)


def _iso(value: datetime | None) -> str | None:
    return None if value is None else value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _manual_checklist(value: object) -> list[dict[str, str]]:
    """Return only the published, display-safe checklist shape.

    A revision can exist without checklist data.  Do not infer questions from a
    control key or turn an absent checklist into a made-up manual test.
    """

    if not isinstance(value, list):
        return []
    return [
        {
            "question_id": item["question_id"],
            "perspective": item["perspective"],
            "question": item["question"],
        }
        for item in value
        if isinstance(item, dict)
        and all(isinstance(item.get(key), str) and item[key].strip() for key in ("question_id", "perspective", "question"))
    ]


def control(connection: Connection, control_id: str, allowed_instances: set[str] | None) -> dict[str, Any]:
    row = connection.execute(
        """SELECT ic.id,ic.instance_id,ic.common_control_id,ic.frequency,ic.created_at,cc.control_key,cc.title,
                  instance.lifecycle_status,
                  revision.assessment_question,revision.evidence_requirements,
                  test_revision.test_definition_revision_id,
                  COALESCE(sheet_mode.collection_mode,test_revision.collection_mode) AS collection_mode,
                  test_revision.manual_checklist,
                  test_revision.method AS test_method,test_revision.sample AS test_sample,
                  test_revision.pass_criteria AS test_pass_criteria
           FROM grc.instance_controls AS ic
           JOIN grc.instances AS instance ON instance.id=ic.instance_id
           JOIN catalog.common_controls AS cc ON cc.id=ic.common_control_id
           JOIN LATERAL (
               SELECT assessment_question,evidence_requirements
               FROM catalog.common_control_revisions
               WHERE common_control_id=cc.id ORDER BY id DESC LIMIT 1
           ) AS revision ON true
           LEFT JOIN LATERAL (
               SELECT revision.id AS test_definition_revision_id,revision.collection_mode,revision.manual_checklist,
                      revision.method,revision.sample,revision.pass_criteria
               FROM testing.test_definitions AS definition
               JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id=definition.id
               WHERE definition.common_control_id=cc.id
                 AND definition.status='active'
                 AND definition.title <> '자동 Test & Review 스냅샷'
               ORDER BY revision.revision_no DESC,revision.id DESC
               LIMIT 1
           ) AS test_revision ON true
           -- Google Sheets ledger rules declare the mode per instance control and
           -- record it on the latest snapshot; it never changes other instances.
           LEFT JOIN LATERAL (
               SELECT CASE WHEN version.metadata->>'instance_collection_mode' IN ('automated_collection','hybrid_collection')
                           THEN version.metadata->>'instance_collection_mode' END AS collection_mode
               FROM testing.live_verification_snapshots AS snapshot
               JOIN evidence.evidence_versions AS version ON version.id=snapshot.evidence_version_id
               WHERE snapshot.instance_control_id=ic.id
               ORDER BY snapshot.collected_at DESC,snapshot.test_run_id DESC
               LIMIT 1
           ) AS sheet_mode ON true
           WHERE ic.id=%s""",
        (control_id,),
    ).fetchone()
    if row is None or (allowed_instances is not None and row["instance_id"] not in allowed_instances):
        raise ApiProblem(404, "INSTANCE_CONTROL_NOT_FOUND", "Instance Control을 찾을 수 없습니다.")
    return row


def live_collector(selected: dict[str, Any]) -> tuple[bool, bool]:
    """Return ``(available, instance_scoped)`` for re-running a control's live verification.

    Control-keyed collectors apply to every instance.  Drive collectors apply
    to the instance their rule names, or to every *active* instance.  This may
    read the connector settings, so callers use it on a write, not on a GET.
    """

    instance_scoped = live.has_instance_collector(selected["control_key"], selected["instance_id"])
    if (
        selected["control_key"] in live.all_active_instance_collector_controls()
        and selected.get("lifecycle_status", "active") != "active"
    ):
        instance_scoped = False
    return selected["control_key"] in live.COLLECTORS or instance_scoped, instance_scoped


def evidence_results(connection: Connection, control_id: str) -> list[dict[str, Any]]:
    rows = connection.execute(
        """SELECT version.id AS evidence_version_id,
                  COALESCE(version.metadata->>'original_filename',asset.asset_key,version.id) AS evidence_reference,
                  asset.title AS evidence_title,
                  COALESCE(user_row.id,'010000000000') AS submitted_by_id,
                  COALESCE(user_row.display_name,'System') AS submitted_by_name,
                  run.completed_at AS tested_at,run.status AS judgment,
                  COALESCE(run.finding_summary,'') AS finding_summary,
                  manual.checklist_total,
                  CASE WHEN manual.test_run_id IS NULL THEN NULL
                       ELSE jsonb_array_length(manual.checked_question_ids) END AS manual_checklist_checked_count,
                  alert.retest_due_at,
                  -- A due date counts only while the Issue raised from this alert is
                  -- still pending_retest (stored as `resolved`) without a passing retest.
                  (alert.retest_due_at IS NOT NULL AND EXISTS (
                      SELECT 1 FROM workflow.issues AS issue
                      WHERE issue.alert_id=alert.id AND issue.status='resolved'
                        AND NOT EXISTS (
                            SELECT 1 FROM workflow.retests AS retest
                            WHERE retest.issue_id=issue.id AND retest.outcome='passed'
                        )
                  )) AS retest_pending
           FROM testing.test_runs AS run
           JOIN testing.test_run_evidence AS run_evidence ON run_evidence.test_run_id=run.id
           JOIN evidence.evidence_versions AS version ON version.id=run_evidence.evidence_version_id
           JOIN evidence.evidence_assets AS asset ON asset.id=version.evidence_asset_id
           LEFT JOIN testing.manual_verification_results AS manual ON manual.test_run_id=run.id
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
            "manual_checklist_checked_count": row["manual_checklist_checked_count"],
            "manual_checklist_total": row["checklist_total"],
            "_retest_pending": bool(row["retest_pending"]),
        }
        for row in rows
    ]


def manual_evidence_versions(connection: Connection, control_id: str) -> list[dict[str, Any]]:
    """Return only not-yet-evaluated versions actively linked to this control.

    The UI may never manufacture a stand-in Evidence Version.  A manual
    checklist result is meaningful only when it can be linked to an immutable
    uploaded version that the control is currently authorized to use.
    """

    rows = connection.execute(
        """SELECT DISTINCT ON (version.id)
                  version.id,asset.title,version.version_no,version.submitted_at,
                  COALESCE(version.metadata->>'original_filename',asset.asset_key,version.id) AS evidence_reference
           FROM evidence.control_evidence_links AS link
           JOIN evidence.evidence_assets AS asset ON asset.id=link.evidence_asset_id
           JOIN evidence.evidence_versions AS version ON version.evidence_asset_id=asset.id
           WHERE link.instance_control_id=%s
             AND link.unlinked_at IS NULL
             AND asset.status='active'
             AND version.content_status='available'
             AND (link.link_mode='rolling' OR link.snapshot_version_id=version.id)
             AND NOT EXISTS (
                 SELECT 1
                 FROM testing.manual_verification_results AS manual
                 WHERE manual.instance_control_id=link.instance_control_id
                   AND manual.evidence_version_id=version.id
             )
           ORDER BY version.id,version.submitted_at DESC""",
        (control_id,),
    ).fetchall()
    return [
        {
            "id": row["id"],
            "title": row["title"],
            "version_no": row["version_no"],
            "submitted_at": _iso(row["submitted_at"]),
            "evidence_reference": row["evidence_reference"],
        }
        for row in rows
    ]


def next_test_at(frequency: str, latest: datetime | None) -> str | None:
    return _iso(next_scheduled_at(frequency, latest))


def latest_live_observations(connection: Connection, control_id: str) -> tuple[list[dict[str, Any]], str]:
    """Return the newest immutable provider snapshot without re-contacting providers.

    A control-detail GET must be bounded by local database and evidence-object
    reads.  Network calls to Scorecard, OSM, backup APIs, and other providers
    are made only by the scheduled snapshot worker or an explicit materialize
    action.  A missing or unreadable snapshot is represented separately so the
    UI never fabricates an observation.
    """

    return snapshots.latest_stored_observations(connection, control_id)


def active_live_observations(observations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Exclude retained observations from connectors no longer in service.

    The immutable snapshot remains available to the audit record that created
    it; this response is the current operational view and must not advertise a
    retired integration after its collector and source contract were removed.
    """

    return [
        observation
        for observation in observations
        if not (
            isinstance(observation.get("source"), str)
            and any(
                marker in observation["source"].casefold()
                for marker in _RETIRED_SOURCE_MARKERS
            )
        )
    ]


def response(connection: Connection, control_id: str, allowed_instances: set[str] | None = None) -> dict[str, Any]:
    selected = control(connection, control_id, allowed_instances)
    collection_mode = selected.get("collection_mode")
    checklist = _manual_checklist(selected.get("manual_checklist"))
    is_manual = collection_mode in {"manual_upload", "hybrid_collection"}
    profile = live.control_profile(selected["control_key"])
    results = evidence_results(connection, control_id)
    latest = next((item["tested_at"] for item in results if item["tested_at"]), None)
    latest_at = datetime.fromisoformat(latest.replace("Z", "+00:00")) if latest else None
    passed = sum(item["judgment"] == "passed" for item in results)
    failed = sum(item["judgment"] == "failed" for item in results)
    inconclusive = sum(item["judgment"] == "inconclusive" for item in results)
    # Internal flag only; never part of the evidence_results response.
    pending = [item.pop("_retest_pending", False) for item in results]
    due = any(item["judgment"] == "failed" and flag for item, flag in zip(results, pending))
    status = "retest_due" if due else "improvement_required" if failed else "operating"
    definition = {
        "description": selected["assessment_question"] or selected["title"],
        "method": (
            selected["test_method"] if is_manual and selected.get("test_method")
            else profile.method if profile is not None
            else "자동 API 조회 + 저장된 증적별 시험 결과"
        ),
        "sample": (
            selected["test_sample"] if is_manual and selected.get("test_sample")
            else profile.sample if profile is not None
            else "현재 접근 가능한 대상 전체"
        ),
        "pass_criteria": (
            selected["test_pass_criteria"] if is_manual and selected.get("test_pass_criteria")
            else profile.pass_criteria if profile is not None
            else selected["evidence_requirements"] or "통제 기준을 충족하고 실패 결과가 없어야 합니다."
        ),
        "collection_mode": collection_mode,
        "manual_checklist": checklist,
        "required_sources": [
            {"source": source.source, "reference": source.reference}
            for source in profile.required_sources
        ] if profile is not None else [],
    }
    live_observations, live_observation_state = (
        latest_live_observations(connection, control_id)
        if collection_mode != "manual_upload" else ([], "not_applicable")
    )
    live_observations = active_live_observations(live_observations)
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
        "manual_evidence_versions": manual_evidence_versions(connection, control_id) if is_manual else [],
        # Hybrid controls intentionally expose both immutable uploaded evidence
        # candidates and the latest immutable connector observations.  A GET
        # never calls external providers.
        "live_observations": live_observations,
        "live_observation_state": live_observation_state,
        # ``outdated``: the published criteria changed after this snapshot (the
        # worker re-collects scheduled controls; others wait for a manual
        # save), so the screen must not present it as a current judgment.
        "live_observation_basis": (
            snapshots.live_observation_basis(connection, control_id, selected["control_key"])
            if live_observation_state == "available" else "unknown"
        ),
    }
