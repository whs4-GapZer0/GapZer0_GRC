"""Prowler result-file import contract tests (no cloud account or token needed)."""

from __future__ import annotations

import io
import json
import unittest
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from unittest.mock import patch

from gapzero.auth import Caller
from gapzero.errors import ApiProblem
from gapzero.prowler import parser, service


def native_finding(**overrides: object) -> dict[str, object]:
    finding: dict[str, object] = {
        "FindingUniqueID": "prowler-finding-001",
        "Provider": "aws",
        "AccountId": "account-a",
        "ResourceId": "resource-a",
        "CheckID": "s3_bucket_level_public_access_block",
        "CheckTitle": "Public access block is enabled",
        "Status": "PASS",
        "Severity": "high",
        "Timestamp": "2026-09-30T01:02:03Z",
        # This must never become a persisted normalized field.
        "UntrustedExtra": {"credential": "not-accepted"},
    }
    finding.update(overrides)
    return finding


def ocsf_finding(**overrides: object) -> dict[str, object]:
    finding: dict[str, object] = {
        "class_uid": 2001,
        "status": "New",
        "status_code": "ERROR",
        "severity": "High",
        "time": 1_790_726_523_000,
        "cloud": {"provider": "aws", "account": {"uid": "account-a"}},
        "resources": [{"uid": "arn:example:resource-a"}],
        "finding_info": {
            "uid": "ocsf-finding-001",
            "analytic": {"uid": "s3_bucket_level_public_access_block"},
            "title": "Prowler OCSF result",
        },
        "unmapped": {"ignored": "not-persisted"},
    }
    finding.update(overrides)
    return finding


def verified_evidence(payload: bytes) -> dict[str, object]:
    return {"asset_id": "110001000001", "sha256": "sha256:" + sha256(payload).hexdigest()}


class ProwlerParserTest(unittest.TestCase):
    def test_native_pass_and_fail_preserve_allowlisted_fields(self) -> None:
        payload = json.dumps([native_finding(), native_finding(FindingUniqueID="prowler-finding-002", Status="FAIL")]).encode()

        batch = parser.parse_result_file(payload)

        self.assertEqual(batch.source_format, "prowler_json")
        self.assertEqual([finding.judgment for finding in batch.findings], ["passed", "failed"])
        self.assertEqual(batch.findings[0].source_finding_id, "prowler-finding-001")
        self.assertEqual(batch.findings[0].check_id, "s3_bucket_level_public_access_block")
        self.assertEqual(batch.findings[0].account_identifier, "account-a")
        self.assertEqual(batch.findings[0].resource_identifier, "resource-a")
        self.assertEqual(batch.findings[0].collected_at, datetime(2026, 9, 30, 1, 2, 3, tzinfo=timezone.utc))
        self.assertFalse(hasattr(batch.findings[0], "untrusted_extra"))

    def test_ocsf_error_is_inconclusive_and_uses_status_code_not_lifecycle_status(self) -> None:
        batch = parser.parse_result_file(json.dumps([ocsf_finding()]).encode())

        self.assertEqual(batch.source_format, "ocsf_json")
        finding = batch.findings[0]
        self.assertEqual((finding.source_status, finding.judgment), ("ERROR", "inconclusive"))
        self.assertEqual(finding.source_finding_id, "ocsf-finding-001")
        self.assertEqual(finding.resource_identifier, "arn:example:resource-a")

    def test_actual_prowler_ocsf_prefers_epoch_over_naive_display_timestamp(self) -> None:
        finding = ocsf_finding(status_code="PASS")
        finding_info = finding["finding_info"]
        assert isinstance(finding_info, dict)
        # Prowler 5.44 writes this pair for the same finding.  The ``*_dt``
        # value has no UTC offset, while the epoch field is unambiguous.
        finding_info.update({"created_time": 1_790_919_445, "created_time_dt": "2026-10-02T14:37:25.532398"})

        parsed = parser.parse_result_file(json.dumps([finding]).encode()).findings[0]

        self.assertEqual(parsed.judgment, "passed")
        self.assertEqual(parsed.collected_at, datetime(2026, 10, 2, 5, 37, 25, tzinfo=timezone.utc))

    def test_unknown_status_is_inconclusive(self) -> None:
        batch = parser.parse_result_file(json.dumps([native_finding(Status="MANUAL_REVIEW")]).encode())
        self.assertEqual(batch.findings[0].judgment, "inconclusive")

    def test_invalid_json_has_safe_error(self) -> None:
        with self.assertRaises(ApiProblem) as raised:
            parser.parse_result_file(b'{"CheckID":')
        self.assertEqual((raised.exception.status, raised.exception.code), (422, "INVALID_JSON"))

    def test_missing_required_identifier_is_rejected_without_echoing_input(self) -> None:
        missing = native_finding(AccountId=None, ResourceId=None)
        with self.assertRaises(ApiProblem) as raised:
            parser.parse_result_file(json.dumps([missing]).encode())
        self.assertEqual((raised.exception.status, raised.exception.code), (422, "MISSING_REQUIRED_IDENTIFIER"))
        self.assertNotIn("prowler-finding-001", raised.exception.detail)

    def test_file_limit_is_enforced_for_streams_before_json_processing(self) -> None:
        with patch("gapzero.prowler.parser.max_import_bytes", return_value=8):
            with self.assertRaises(ApiProblem) as raised:
                parser.parse_result_file(io.BytesIO(b"[12345678]"))
        self.assertEqual((raised.exception.status, raised.exception.code), (413, "FILE_TOO_LARGE"))

    def test_mixed_json_and_ocsf_records_are_rejected(self) -> None:
        with self.assertRaises(ApiProblem) as raised:
            parser.parse_result_file(json.dumps([native_finding(), ocsf_finding()]).encode())
        self.assertEqual(raised.exception.code, "MIXED_PROWLER_FORMATS")

    def test_ocsf_provider_cannot_come_from_unmapped_extension(self) -> None:
        invalid = ocsf_finding(cloud={"account": {"uid": "account-a"}}, unmapped={"provider": "aws"})

        with self.assertRaises(ApiProblem) as raised:
            parser.parse_result_file(json.dumps([invalid]).encode())

        self.assertEqual(raised.exception.code, "MISSING_REQUIRED_IDENTIFIER")


@dataclass
class _Result:
    row: dict[str, object] | None = None
    rows: list[dict[str, object]] | None = None

    def fetchone(self) -> dict[str, object] | None:
        return self.row

    def fetchall(self) -> list[dict[str, object]]:
        return self.rows or []


class _Connection:
    def __init__(
        self,
        *,
        control: dict[str, object] | None = None,
        evidence: dict[str, object] | None = None,
        imported_instance: dict[str, object] | None = None,
    ) -> None:
        self.control = control
        self.evidence = evidence
        self.imported_instance = imported_instance
        self.executed: list[tuple[object, object]] = []

    def execute(self, statement: object, params: object = None) -> _Result:
        self.executed.append((statement, params))
        text = str(statement)
        if "FROM grc.instance_controls" in text:
            return _Result(row=self.control)
        if "FROM evidence.evidence_versions" in text:
            return _Result(row=self.evidence)
        if "max(substr(id, 7)::int)" in text:
            return _Result(row={"last": None})
        if "SELECT instance_id FROM prowler.imports" in text:
            return _Result(row=self.imported_instance)
        return _Result()


class ProwlerImportServiceTest(unittest.TestCase):
    caller = Caller(id="010001000001", display_name="Importer")

    def test_other_instance_is_not_observable_or_importable(self) -> None:
        connection = _Connection()

        with self.assertRaises(ApiProblem) as raised:
            service.import_evidence_version(
                connection,
                source=json.dumps([native_finding()]).encode(),
                source_evidence_version_id="120001000001",
                instance_id="030001000001",
                instance_control_id="090001000001",
                test_definition_revision_id=1,
                caller=self.caller,
                allowed_instance_ids={"030001000002"},
            )

        self.assertEqual((raised.exception.status, raised.exception.code), (404, "INSTANCE_CONTROL_NOT_FOUND"))
        self.assertEqual(connection.executed, [])

    def test_import_creates_evidence_backed_real_test_run(self) -> None:
        # scope control, evidence asset, then the existing run-ID serial query
        payload = json.dumps([native_finding(Status="FAIL")]).encode()
        connection = _Connection(control={"id": "090001000001"}, evidence=verified_evidence(payload))

        result = service.import_evidence_version(
            connection,
            source=payload,
            source_evidence_version_id="120001000001",
            instance_id="030001000001",
            instance_control_id="090001000001",
            test_definition_revision_id=1,
            caller=self.caller,
            mapped_check_ids={"s3_bucket_level_public_access_block"},
            allowed_instance_ids={"030001000001"},
        )

        statements = "\n".join(str(statement) for statement, _ in connection.executed)
        self.assertEqual((result["status"], result["finding_count"]), ("completed", 1))
        self.assertIn("INSERT INTO prowler.imports", statements)
        self.assertIn("INSERT INTO testing.test_runs", statements)
        self.assertIn("INSERT INTO testing.test_run_evidence", statements)
        self.assertIn("INSERT INTO prowler.import_findings", statements)
        run_params = next(params for statement, params in connection.executed if "INSERT INTO testing.test_runs" in str(statement))
        self.assertIn("failed", run_params)

    def test_unmapped_finding_is_preserved_without_claiming_control_operation(self) -> None:
        payload = json.dumps([native_finding(Status="PASS")]).encode()
        connection = _Connection(control={"id": "090001000001"}, evidence=verified_evidence(payload))

        result = service.import_evidence_version(
            connection,
            source=payload,
            source_evidence_version_id="120001000001",
            instance_id="030001000001",
            instance_control_id="090001000001",
            test_definition_revision_id=1,
            caller=self.caller,
            mapped_check_ids=set(),
            allowed_instance_ids={"030001000001"},
        )

        statements = "\n".join(str(statement) for statement, _ in connection.executed)
        finding_params = next(params for statement, params in connection.executed if "INSERT INTO prowler.import_findings" in str(statement))
        self.assertEqual(result["materialized_finding_count"], 0)
        self.assertNotIn("INSERT INTO testing.test_runs", statements)
        self.assertNotIn("INSERT INTO testing.test_run_evidence", statements)
        self.assertIn("unmapped", finding_params)
        self.assertIn(None, finding_params)

    def test_mismatched_bytes_are_rejected_before_test_result_creation(self) -> None:
        payload = json.dumps([native_finding(Status="FAIL")]).encode()
        other_payload = json.dumps([native_finding(FindingUniqueID="different-file")]).encode()
        connection = _Connection(control={"id": "090001000001"}, evidence=verified_evidence(other_payload))

        with self.assertRaises(ApiProblem) as raised:
            service.import_evidence_version(
                connection,
                source=payload,
                source_evidence_version_id="120001000001",
                instance_id="030001000001",
                instance_control_id="090001000001",
                test_definition_revision_id=1,
                caller=self.caller,
                mapped_check_ids={"s3_bucket_level_public_access_block"},
                allowed_instance_ids={"030001000001"},
            )

        statements = "\n".join(str(statement) for statement, _ in connection.executed)
        self.assertEqual(raised.exception.code, "EVIDENCE_DIGEST_MISMATCH")
        self.assertIn("INSERT INTO prowler.imports", statements)
        self.assertNotIn("INSERT INTO testing.test_runs", statements)

    def test_read_hides_another_instance_import(self) -> None:
        connection = _Connection(imported_instance={"instance_id": "030001000001"})

        with self.assertRaises(ApiProblem) as raised:
            service.list_import_findings(
                connection,
                "00000000-0000-0000-0000-000000000001",
                allowed_instance_ids={"030001000002"},
            )

        self.assertEqual((raised.exception.status, raised.exception.code), (404, "PROWLER_IMPORT_NOT_FOUND"))
        self.assertEqual(len(connection.executed), 1)


if __name__ == "__main__":
    unittest.main()
