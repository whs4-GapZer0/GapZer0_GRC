"""Private S3 Greenbone GMP artifact connector tests."""

from __future__ import annotations

import hashlib
import io
import json
import unittest
from datetime import UTC, datetime

from botocore.exceptions import ClientError

from gapzero.verification.connectors.greenbone import (
    GMP_XML_REPORT_FORMAT,
    MANIFEST_SCHEMA_VERSION,
    collect_completed_report,
)


NOW = datetime(2026, 10, 3, 8, 30, tzinfo=UTC)
CONFIG = {"EVIDENCE_BUCKET": "gapzero-evidence"}
REPORT_KEY = "exports/greenbone/reports/report-1.xml"
VERSION_ID = "immutable-report-version"


class _Body(io.BytesIO):
    def __init__(self, value: bytes):
        super().__init__(value)
        self.closed_by_connector = False

    def close(self) -> None:
        self.closed_by_connector = True
        super().close()


class _S3:
    def __init__(self, manifest: bytes | None, report: bytes | None, *, version_id: str = VERSION_ID):
        self.manifest = manifest
        self.report = report
        self.version_id = version_id
        self.calls: list[dict[str, str]] = []

    def get_object(self, **request):
        self.calls.append(request)
        key = request["Key"]
        if key == "exports/greenbone/latest.json" and self.manifest is not None:
            return {"Body": _Body(self.manifest), "VersionId": "manifest-version"}
        if key == REPORT_KEY and self.report is not None:
            return {"Body": _Body(self.report), "VersionId": self.version_id}
        raise ClientError({"Error": {"Code": "NoSuchKey", "Message": "missing test object"}}, "GetObject")


def report(*, severity: str = "0.0", threat: str = "Log") -> bytes:
    return f'''<get_reports_response status="200"><report><results>
      <result><severity>{severity}</severity><threat>{threat}</threat></result>
    </results></report></get_reports_response>'''.encode()


def manifest(source: bytes, **overrides: str) -> bytes:
    payload = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "source": "greenbone-gmp",
        "report_id": "report-1",
        "completed_at": "2026-10-03T08:00:00Z",
        "object_key": REPORT_KEY,
        "sha256": hashlib.sha256(source).hexdigest(),
        "report_format_id": GMP_XML_REPORT_FORMAT,
        "gmp_response_status": "200",
        "bytes": len(source),
        **overrides,
    }
    return json.dumps(payload).encode()


class GreenboneConnectorTest(unittest.TestCase):
    def test_completed_xml_report_is_read_by_immutable_version(self) -> None:
        source = report(severity="9.8", threat="Critical")
        client = _S3(manifest(source), source)

        result = collect_completed_report(CONFIG, s3_client=client, now=NOW)

        self.assertEqual(result[0]["judgment"], "failed")
        self.assertEqual(result[0]["connection_state"], "connected")
        self.assertIn("High·Critical 1건", result[0]["summary"])
        self.assertEqual(client.calls[1], {"Bucket": "gapzero-evidence", "Key": REPORT_KEY})
        self.assertIn("#sha256=", result[0]["reference"])

    def test_clean_completed_xml_report_passes(self) -> None:
        source = report()
        result = collect_completed_report(CONFIG, s3_client=_S3(manifest(source), source), now=NOW)

        self.assertEqual(result[0]["judgment"], "passed")

    def test_nested_detection_results_and_nvt_severities_are_not_counted(self) -> None:
        source = b"""<get_reports_response status="200"><report id="report-1"><report id="report-1"><results>
          <result id="r1"><nvt oid="1"><severities score="10.0"><severity type="cvss_base_v3">
            <score>10.0</score></severity></severities></nvt><threat>Low</threat><severity>2.6</severity>
            <detection><result id="d1"><details><detail><name>product</name></detail></details></result></detection>
          </result>
        </results></report></report></get_reports_response>"""

        result = collect_completed_report(CONFIG, s3_client=_S3(manifest(source), source), now=NOW)

        self.assertEqual(result[0]["judgment"], "passed")
        self.assertIn("결과 1건 중 High·Critical 0건", result[0]["summary"])

    def test_summary_only_report_without_results_is_inconclusive(self) -> None:
        source = b'<get_reports_response status="200"><report id="report-1"><report id="report-1"><result_count><full>28</full></result_count></report></report></get_reports_response>'

        result = collect_completed_report(CONFIG, s3_client=_S3(manifest(source), source), now=NOW)

        self.assertEqual(result[0]["judgment"], "inconclusive")
        self.assertIn("details=1", result[0]["summary"])

    def test_missing_or_tampered_or_noncompleted_artifact_is_inconclusive(self) -> None:
        source = report()
        cases = [
            _S3(None, source),
            _S3(manifest(source, sha256="0" * 64), source),
            _S3(manifest(source, gmp_response_status="500"), source),
            _S3(manifest(source), b"<get_reports_response status='500'/>", version_id=VERSION_ID),
        ]
        for client in cases:
            with self.subTest(client=client):
                result = collect_completed_report(CONFIG, s3_client=client, now=NOW)
                self.assertEqual(result[0]["judgment"], "inconclusive")

    def test_custom_manifest_uri_and_missing_bucket_are_safe(self) -> None:
        source = report()
        custom = _S3(manifest(source), source)
        custom.manifest = manifest(source, object_key=REPORT_KEY)
        result = collect_completed_report(
            {"GREENBONE_REPORT_MANIFEST_S3_URI": "s3://greenbone-artifacts/exports/greenbone/latest.json"},
            s3_client=custom,
            now=NOW,
        )
        self.assertEqual(result[0]["judgment"], "passed")
        self.assertEqual(custom.calls[0]["Bucket"], "greenbone-artifacts")

        missing = collect_completed_report({}, s3_client=_S3(None, None), now=NOW)
        self.assertEqual(missing[0]["judgment"], "inconclusive")
        self.assertEqual(missing[0]["connection_state"], "unconnected")
