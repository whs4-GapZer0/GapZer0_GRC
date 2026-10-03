"""Persist manual Test & Review decisions against existing Evidence Versions."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any

import psycopg

from gapzero import ids
from gapzero.auth import Caller
from gapzero.errors import ApiProblem
from gapzero.verification.snapshots import next_scheduled_at
from gapzero.verification.connectors import tvm


Connection = psycopg.Connection[dict[str, Any]]


def _checked_question_ids(value: object, checklist: list[dict[str, str]]) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise ApiProblem(422, "INVALID_MANUAL_CHECKLIST", "checked_question_ids는 체크한 평가 질문 ID 배열이어야 합니다.")
    if len(value) != len(set(value)):
        raise ApiProblem(422, "DUPLICATE_MANUAL_CHECKLIST_ITEM", "같은 평가 질문을 두 번 체크할 수 없습니다.")
    published = {item["question_id"] for item in checklist}
    unknown = sorted(set(value) - published)
    if unknown:
        raise ApiProblem(422, "UNKNOWN_MANUAL_CHECKLIST_ITEM", f"발행된 체크리스트에 없는 질문입니다: {', '.join(unknown)}")
    return list(value)


def _linked_evidence_version(connection: Connection, control_id: str, evidence_version_id: object) -> dict[str, Any]:
    if not isinstance(evidence_version_id, str) or not evidence_version_id.strip():
        raise ApiProblem(422, "EVIDENCE_VERSION_REQUIRED", "시험할 Evidence Version을 선택하세요.")
    row = connection.execute(
        """SELECT version.id,version.evidence_asset_id
           FROM evidence.control_evidence_links AS link
           JOIN evidence.evidence_assets AS asset ON asset.id=link.evidence_asset_id
           JOIN evidence.evidence_versions AS version ON version.evidence_asset_id=asset.id
           WHERE link.instance_control_id=%s
             AND link.unlinked_at IS NULL
             AND asset.status='active'
             AND version.content_status='available'
             AND version.id=%s
             AND (link.link_mode='rolling' OR link.snapshot_version_id=version.id)
           FOR UPDATE OF link,version""",
        (control_id, evidence_version_id),
    ).fetchone()
    if row is None:
        raise ApiProblem(422, "EVIDENCE_VERSION_NOT_LINKED", "선택한 Evidence Version은 이 통제 항목에 연결된 사용 가능 증적이 아닙니다.")
    return row


def record_result(
    connection: Connection,
    selected: dict[str, Any],
    caller: Caller,
    *,
    evidence_version_id: object,
    checked_question_ids: object,
    checklist: list[dict[str, str]],
    completed_at: datetime | None = None,
) -> dict[str, Any]:
    """Create one append-only manual result for the selected Evidence Version."""

    if selected.get("collection_mode") not in {"manual_upload", "hybrid_collection"} or not selected.get("test_definition_revision_id"):
        raise ApiProblem(409, "MANUAL_VERIFICATION_NOT_CONFIGURED", "이 통제는 수동 증적 시험으로 설정되어 있지 않습니다.")
    if not checklist:
        raise ApiProblem(409, "MANUAL_CHECKLIST_NOT_PUBLISHED", "발행된 수동 시험 체크리스트가 없습니다.")

    checked = _checked_question_ids(checked_question_ids, checklist)
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"manual-verification:{selected['id']}",))
    evidence = _linked_evidence_version(connection, selected["id"], evidence_version_id)
    existing = connection.execute(
        """SELECT test_run_id
           FROM testing.manual_verification_results
           WHERE instance_control_id=%s AND evidence_version_id=%s""",
        (selected["id"], evidence["id"]),
    ).fetchone()
    if existing is not None:
        raise ApiProblem(409, "MANUAL_VERIFICATION_ALREADY_RECORDED", "이 Evidence Version의 수동 시험 결과는 이미 저장되어 있습니다.")

    at = (completed_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    total = len(checklist)
    judgment = "passed" if len(checked) == total else "failed"
    if judgment == "passed" and selected.get("control_key") in tvm.ROLES:
        # Review the latest automatic snapshot, which pins all judgment-source
        # Evidence Versions. An older snapshot or a standalone ledger review
        # cannot override a newer failure or stand in for the automatic half.
        automatic = connection.execute(
            """SELECT snapshot.evidence_version_id,
                      version.metadata->>'automated_judgment' AS automated_judgment,
                      EXISTS (SELECT 1 FROM testing.test_run_evidence AS source
                              WHERE source.test_run_id=snapshot.test_run_id
                                AND source.purpose='source_document') AS has_sources
               FROM testing.live_verification_snapshots AS snapshot
               JOIN evidence.evidence_versions AS version ON version.id=snapshot.evidence_version_id
               WHERE snapshot.instance_control_id=%s
               ORDER BY snapshot.collected_at DESC,snapshot.test_run_id DESC LIMIT 1""",
            (selected["id"],),
        ).fetchone()
        if automatic is None or automatic["evidence_version_id"] != evidence["id"] or not automatic["has_sources"]:
            judgment = "inconclusive"
        elif automatic["automated_judgment"] != "passed":
            judgment = "failed" if automatic["automated_judgment"] == "failed" else "inconclusive"
    test_run_id = ids.next_id(connection, ids.TEST_RUN)
    summary = f"수동 증적 체크리스트: {len(checked)}/{total}개 확인"
    if selected.get("control_key") in tvm.ROLES and len(checked) == total and judgment != "passed":
        summary += " · 최신 자동 스냅샷 및 원본 증적의 통과 확인 필요"
    connection.execute(
        """INSERT INTO testing.test_runs
                (id,instance_control_id,test_definition_revision_id,executed_by,status,finding_summary,started_at,completed_at)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
        (test_run_id, selected["id"], selected["test_definition_revision_id"], caller.id, judgment, summary, at, at),
    )
    connection.execute(
        """INSERT INTO testing.test_run_evidence (test_run_id,evidence_version_id,purpose)
           VALUES (%s,%s,'manual_checklist')""",
        (test_run_id, evidence["id"]),
    )
    connection.execute(
        """INSERT INTO testing.manual_verification_results
                (test_run_id,instance_control_id,evidence_version_id,checked_question_ids,checklist_total)
           VALUES (%s,%s,%s,%s,%s)""",
        (test_run_id, selected["id"], evidence["id"], json.dumps(checked, ensure_ascii=False), total),
    )
    connection.execute("INSERT INTO audit.audit_streams (instance_id) VALUES (%s) ON CONFLICT (instance_id) DO NOTHING", (selected["instance_id"],))
    connection.execute(
        """INSERT INTO audit.audit_events (audit_stream_id,actor_id,event_type,subject_type,subject_id,after_state)
           SELECT id,%s,'verification.manual_result_recorded','test_run',%s,%s
           FROM audit.audit_streams WHERE instance_id=%s""",
        (
            caller.id,
            test_run_id,
            json.dumps({
                "evidence_version_id": evidence["id"],
                "checked_question_ids": checked,
                "checklist_total": total,
                "judgment": judgment,
            }, ensure_ascii=False, sort_keys=True),
            selected["instance_id"],
        ),
    )
    next_at = next_scheduled_at(selected["frequency"], at)
    return {
        "instance_control_id": selected["id"],
        "test_run_id": test_run_id,
        "evidence_asset_id": evidence["evidence_asset_id"],
        "evidence_version_id": evidence["id"],
        "judgment": judgment,
        "checked_question_count": len(checked),
        "checklist_total": total,
        "completed_at": at.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "next_test_at": None if next_at is None else next_at.isoformat(timespec="seconds").replace("+00:00", "Z"),
    }
