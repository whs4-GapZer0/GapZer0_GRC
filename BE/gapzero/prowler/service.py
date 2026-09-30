"""Persist validated Prowler imports as evidence-linked immutable test results."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg import sql

from gapzero.auth import Caller
from gapzero.errors import ApiProblem
from gapzero.ids import TENANT
from gapzero.prowler.parser import ImportBatch, NormalizedFinding, parse_result_file


Connection = psycopg.Connection[dict[str, Any]]
TEST_RUN_KIND = "15"


@dataclass(frozen=True)
class SourceEvidence:
    asset_id: str
    sha256: str


def import_evidence_version(
    connection: Connection,
    *,
    source: bytes | bytearray | memoryview | Any,
    source_evidence_version_id: str,
    instance_id: str,
    instance_control_id: str,
    test_definition_revision_id: int,
    caller: Caller,
    mapped_check_ids: set[str] | None = None,
    allowed_instance_ids: set[str] | None = None,
    tenant_id: str = TENANT,
) -> dict[str, Any]:
    """Import one stored evidence file into real, completed test runs.

    The caller chooses a single instance control and an existing test definition
    revision. ``mapped_check_ids`` explicitly identifies source checks that may
    be materialized for that control, so unrelated full-account results cannot
    silently assert control operation.
    """

    source_evidence = _require_scope(
        connection,
        source_evidence_version_id=source_evidence_version_id,
        instance_id=instance_id,
        instance_control_id=instance_control_id,
        test_definition_revision_id=test_definition_revision_id,
        allowed_instance_ids=allowed_instance_ids,
    )
    import_id = str(uuid.uuid4())
    try:
        batch = parse_result_file(source)
    except ApiProblem as error:
        _record_rejected_import(
            connection,
            import_id=import_id,
            tenant_id=tenant_id,
            source_evidence_version_id=source_evidence_version_id,
            source_evidence_asset_id=source_evidence.asset_id,
            instance_id=instance_id,
            instance_control_id=instance_control_id,
            test_definition_revision_id=test_definition_revision_id,
            caller=caller,
            error_code=error.code,
        )
        raise
    if batch.sha256 != source_evidence.sha256:
        problem = ApiProblem(
            422,
            "EVIDENCE_DIGEST_MISMATCH",
            "제출된 Prowler 결과가 지정한 증적 버전의 원본 파일과 일치하지 않습니다.",
        )
        _record_rejected_import(
            connection,
            import_id=import_id,
            tenant_id=tenant_id,
            source_evidence_version_id=source_evidence_version_id,
            source_evidence_asset_id=source_evidence.asset_id,
            instance_id=instance_id,
            instance_control_id=instance_control_id,
            test_definition_revision_id=test_definition_revision_id,
            caller=caller,
            error_code=problem.code,
        )
        raise problem

    _record_completed_import(
        connection,
        import_id=import_id,
        tenant_id=tenant_id,
        source_evidence_version_id=source_evidence_version_id,
        source_evidence_asset_id=source_evidence.asset_id,
        instance_id=instance_id,
        instance_control_id=instance_control_id,
        test_definition_revision_id=test_definition_revision_id,
        caller=caller,
        batch=batch,
    )
    selected_checks = {value.strip() for value in (mapped_check_ids or set()) if isinstance(value, str) and value.strip()}
    materialized_count = 0
    judgment_counts = {"passed_count": 0, "failed_count": 0, "inconclusive_count": 0}
    materialized_test_runs: list[dict[str, str]] = []
    for ordinal, finding in enumerate(batch.findings):
        judgment_counts[f"{finding.judgment}_count"] += 1
        mapped = finding.check_id in selected_checks
        test_run_id = None
        mapped_control_id = None
        if mapped:
            test_run_id = _next_test_run_id(connection, tenant_id)
            mapped_control_id = instance_control_id
            materialized_count += 1
            connection.execute(
                """
                INSERT INTO testing.test_runs
                    (id, instance_control_id, test_definition_revision_id, executed_by, status, finding_summary, started_at, completed_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    test_run_id,
                    instance_control_id,
                    test_definition_revision_id,
                    caller.id,
                    finding.judgment,
                    _summary(finding),
                    finding.collected_at,
                    finding.collected_at,
                ),
            )
            materialized_test_runs.append(
                {
                    "test_run_id": test_run_id,
                    "check_id": finding.check_id,
                    "judgment": finding.judgment,
                }
            )
            connection.execute(
                """INSERT INTO testing.test_run_evidence (test_run_id, evidence_version_id, purpose)
                   VALUES (%s, %s, 'imported_tool_result')""",
                (test_run_id, source_evidence_version_id),
            )
        connection.execute(
            """
            INSERT INTO prowler.import_findings
                (id, import_id, ordinal, tenant_id, instance_id, instance_control_id, mapping_state, source_finding_id, provider,
                 account_identifier, resource_identifier, check_id, source_status, judgment, severity,
                 collected_at, finding_title, test_run_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                str(uuid.uuid4()),
                import_id,
                ordinal,
                tenant_id,
                instance_id,
                mapped_control_id,
                "materialized" if mapped else "unmapped",
                finding.source_finding_id,
                finding.provider,
                finding.account_identifier,
                finding.resource_identifier,
                finding.check_id,
                finding.source_status,
                finding.judgment,
                finding.severity,
                finding.collected_at,
                finding.title,
                test_run_id,
            ),
        )
    _audit_import(connection, instance_id, caller, import_id, batch)
    return {
        "id": import_id,
        "status": "completed",
        "source_format": batch.source_format,
        "source_evidence_version_id": source_evidence_version_id,
        "instance_id": instance_id,
        "instance_control_id": instance_control_id,
        "finding_count": len(batch.findings),
        "materialized_finding_count": materialized_count,
        "summary": {
            "source_format": batch.source_format,
            "finding_count": len(batch.findings),
            "materialized_finding_count": materialized_count,
            **judgment_counts,
        },
        "materialized_test_runs": materialized_test_runs,
    }


def list_import_findings(
    connection: Connection,
    import_id: str,
    *,
    tenant_id: str = TENANT,
    allowed_instance_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Read findings only after tenant and instance authorization is applied."""

    row = connection.execute(
        """SELECT instance_id FROM prowler.imports WHERE id = %s AND tenant_id = %s""",
        (import_id, tenant_id),
    ).fetchone()
    if row is None or (allowed_instance_ids is not None and row["instance_id"] not in allowed_instance_ids):
        # A 404 is intentional: callers must not learn that another tenant or
        # instance has imported a result file.
        raise ApiProblem(404, "PROWLER_IMPORT_NOT_FOUND", "Prowler import를 찾을 수 없습니다.")
    return connection.execute(
        """
        SELECT source_finding_id, provider, account_identifier, resource_identifier, check_id, mapping_state,
               source_status, judgment, severity, collected_at, finding_title, test_run_id
        FROM prowler.import_findings
        WHERE import_id = %s AND tenant_id = %s AND instance_id = %s
        ORDER BY collected_at, id
        """,
        (import_id, tenant_id, row["instance_id"]),
    ).fetchall()


def _require_scope(
    connection: Connection,
    *,
    source_evidence_version_id: str,
    instance_id: str,
    instance_control_id: str,
    test_definition_revision_id: int,
    allowed_instance_ids: set[str] | None,
) -> SourceEvidence:
    if allowed_instance_ids is not None and instance_id not in allowed_instance_ids:
        raise ApiProblem(404, "INSTANCE_CONTROL_NOT_FOUND", "Instance Control을 찾을 수 없습니다.")
    control = connection.execute(
        """
        SELECT control.id
        FROM grc.instance_controls AS control
        JOIN testing.test_definitions AS definition ON definition.common_control_id = control.common_control_id
        JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
        WHERE control.id = %s AND control.instance_id = %s AND revision.id = %s AND definition.status = 'active'
        """,
        (instance_control_id, instance_id, test_definition_revision_id),
    ).fetchone()
    if control is None:
        raise ApiProblem(404, "INSTANCE_CONTROL_NOT_FOUND", "이 범위의 통제 또는 시험 정의를 찾을 수 없습니다.")
    evidence = connection.execute(
        """
        SELECT version.id, asset.id AS asset_id, version.sha256
        FROM evidence.evidence_versions AS version
        JOIN evidence.evidence_assets AS asset ON asset.id = version.evidence_asset_id
        WHERE version.id = %s AND asset.owner_instance_id = %s
          AND asset.status = 'active' AND version.content_status = 'available'
        """,
        (source_evidence_version_id, instance_id),
    ).fetchone()
    if evidence is None:
        raise ApiProblem(404, "EVIDENCE_VERSION_NOT_FOUND", "이 instance 범위의 증적 버전을 찾을 수 없습니다.")
    if not evidence["sha256"]:
        raise ApiProblem(422, "EVIDENCE_DIGEST_REQUIRED", "Prowler import에는 SHA-256이 기록된 증적 버전이 필요합니다.")
    return SourceEvidence(asset_id=evidence["asset_id"], sha256=evidence["sha256"])


def _record_completed_import(
    connection: Connection,
    *,
    import_id: str,
    tenant_id: str,
    source_evidence_version_id: str,
    source_evidence_asset_id: str,
    instance_id: str,
    instance_control_id: str,
    test_definition_revision_id: int,
    caller: Caller,
    batch: ImportBatch,
) -> None:
    collected_at = min(finding.collected_at for finding in batch.findings)
    connection.execute(
        """
        INSERT INTO prowler.imports
            (id, tenant_id, source_evidence_asset_id, source_evidence_version_id, instance_id, instance_control_id,
             test_definition_revision_id, source_format, status, finding_count, source_collected_at, imported_by)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'completed', %s, %s, %s)
        """,
        (
            import_id,
            tenant_id,
            source_evidence_asset_id,
            source_evidence_version_id,
            instance_id,
            instance_control_id,
            test_definition_revision_id,
            batch.source_format,
            len(batch.findings),
            collected_at,
            caller.id,
        ),
    )


def _record_rejected_import(
    connection: Connection,
    *,
    import_id: str,
    tenant_id: str,
    source_evidence_version_id: str,
    source_evidence_asset_id: str,
    instance_id: str,
    instance_control_id: str,
    test_definition_revision_id: int,
    caller: Caller,
    error_code: str,
) -> None:
    connection.execute(
        """
        INSERT INTO prowler.imports
            (id, tenant_id, source_evidence_asset_id, source_evidence_version_id, instance_id, instance_control_id,
             test_definition_revision_id, status, finding_count, imported_by, validation_error_code)
        VALUES (%s, %s, %s, %s, %s, %s, %s, 'rejected', 0, %s, %s)
        """,
        (import_id, tenant_id, source_evidence_asset_id, source_evidence_version_id, instance_id, instance_control_id, test_definition_revision_id, caller.id, error_code),
    )


def _next_test_run_id(connection: Connection, tenant_id: str) -> str:
    """Allocate a real test-run ID without modifying the shared ID registry."""

    if not tenant_id.isdigit() or len(tenant_id) != 4:
        raise ValueError("tenant_id must be the four-digit internal tenant scope")
    prefix = TEST_RUN_KIND + tenant_id
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"prowler-test-run:{prefix}",))
    row = connection.execute(
        sql.SQL("SELECT max(substr(id, 7)::int) AS last FROM testing.test_runs WHERE id LIKE %s"),
        (prefix + "%",),
    ).fetchone()
    serial = (row["last"] or 0) + 1
    if serial > 999_999:
        raise RuntimeError("Prowler test-run ID space exhausted")
    return f"{prefix}{serial:06d}"


def _summary(finding: NormalizedFinding) -> str:
    title = f" — {finding.title}" if finding.title else ""
    # Values were length- and control-character-validated by the parser.
    return f"Prowler {finding.check_id}: {finding.source_status} ({finding.severity}){title}"[:2_000]


def _audit_import(connection: Connection, instance_id: str, caller: Caller, import_id: str, batch: ImportBatch) -> None:
    connection.execute(
        "INSERT INTO audit.audit_streams (instance_id) VALUES (%s) ON CONFLICT (instance_id) DO NOTHING",
        (instance_id,),
    )
    connection.execute(
        """
        INSERT INTO audit.audit_events (audit_stream_id, actor_id, event_type, subject_type, subject_id, after_state)
        SELECT id, %s, 'prowler.imported', 'prowler_import', %s, %s
        FROM audit.audit_streams WHERE instance_id = %s
        """,
        (
            caller.id,
            import_id,
            json.dumps({"source_format": batch.source_format, "finding_count": len(batch.findings)}),
            instance_id,
        ),
    )
