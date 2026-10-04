"""S3 evidence-export file targets (Chibbo TVM exporter workbook)."""

from __future__ import annotations

import json
import unittest
from datetime import UTC, datetime, timedelta
from io import BytesIO
from unittest.mock import patch

from gapzero.verification.connectors import google_sheets as sheets
from gapzero.verification.connectors import s3_exports, tvm
from openpyxl import Workbook

NOW = datetime(2026, 10, 4, 6, 0, tzinfo=UTC)
PREFIX = "exports/tvm/chibbo/"
INSTANCE = "038485873836"
SETTINGS = {"EVIDENCE_BUCKET": "gapzero-evidence"}


def workbook(rows: dict[str, list[list[str]]]) -> bytes:
    book = Workbook()
    book.remove(book.active)
    for tab, values in rows.items():
        sheet = book.create_sheet(tab)
        for row in values:
            sheet.append(row)
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def targets() -> sheets.Targets:
    payload = {
        "files": {
            "chibbo_tvm_export": {"s3_prefix": PREFIX, "local_file": "chibbo-tvm-export.xlsx"},
            "02_통제운영대장": {"drive_id": "sheet-id", "local_file": "02_통제운영대장.xlsx"},
        },
        "instances": {"플랫폼": INSTANCE},
    }
    return sheets.load_targets({"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload)})


class _Body(BytesIO):
    closed_by_reader = False

    def close(self) -> None:
        self.closed_by_reader = True
        super().close()


class _S3:
    def __init__(self, objects: list[dict[str, object]], payloads: dict[str, bytes]):
        self.objects, self.payloads = objects, payloads
        self.list_requests: list[dict[str, object]] = []
        self.get_requests: list[dict[str, object]] = []

    def list_objects_v2(self, **request):
        self.list_requests.append(request)
        return {"Contents": self.objects, "IsTruncated": False}

    def get_object(self, **request):
        self.get_requests.append(request)
        return {"Body": _Body(self.payloads[request["Key"]]), "VersionId": "v-7"}


def item(name: str, age: timedelta) -> dict[str, object]:
    return {"Key": PREFIX + name, "LastModified": NOW - age}


class S3ExportSourceTest(unittest.TestCase):
    def setUp(self) -> None:
        sheets.clear_cache()
        self.addCleanup(sheets.clear_cache)

    def source(self, client: _S3, settings: dict[str, str] | None = None) -> s3_exports.S3ExportSource:
        return s3_exports.S3ExportSource(targets(), settings or SETTINGS, client=client, now=NOW)

    def test_reads_the_newest_workbook_directly_under_the_prefix(self) -> None:
        newest = workbook({"changes": [["instance_id", "change_id"], [INSTANCE, "PR-21"]]})
        client = _S3(
            [
                item("chibbo-tvm-20261003T154000Z.xlsx", timedelta(hours=26)),
                item("chibbo-tvm-20261004T154000Z.xlsx", timedelta(hours=2)),
                item("nested/chibbo-tvm-20261004T170000Z.xlsx", timedelta(minutes=5)),
                item("chibbo-tvm-20261004T170000Z.json", timedelta(minutes=5)),
            ],
            {PREFIX + "chibbo-tvm-20261004T154000Z.xlsx": newest},
        )
        source = self.source(client)

        table = source.table("chibbo_tvm_export", "changes")
        document = source.document("chibbo_tvm_export")

        self.assertEqual(client.list_requests[0]["Prefix"], PREFIX)
        self.assertEqual(client.get_requests, [{"Bucket": "gapzero-evidence", "Key": PREFIX + "chibbo-tvm-20261004T154000Z.xlsx"}])
        self.assertEqual([row["change_id"].text for _, row in table.rows], ["PR-21"])
        self.assertEqual(document.filename, "chibbo-tvm-20261004T154000Z.xlsx")
        self.assertEqual(document.media_type, sheets.XLSX_MIME)
        self.assertEqual(document.link, f"s3://gapzero-evidence/{PREFIX}chibbo-tvm-20261004T154000Z.xlsx?versionId=v-7")
        self.assertEqual(document.fetch(), newest)
        presence = source.presence("chibbo_tvm_export")
        self.assertEqual(presence.filename, "chibbo-tvm-20261004T154000Z.xlsx")

    def test_a_stale_missing_or_ambiguous_export_is_not_judged(self) -> None:
        stale = self.source(_S3([item("chibbo-tvm-old.xlsx", timedelta(hours=49))], {}))
        with self.assertRaisesRegex(sheets.SheetsError, "최신성"):
            stale.table("chibbo_tvm_export", "changes")
        sheets.clear_cache()
        with self.assertRaises(sheets.DocumentMissingError):
            self.source(_S3([], {})).document("chibbo_tvm_export")
        sheets.clear_cache()
        tie = self.source(_S3([item("a.xlsx", timedelta(hours=1)), item("b.xlsx", timedelta(hours=1))], {}))
        with self.assertRaisesRegex(sheets.SheetsError, "여러 개"):
            tie.document("chibbo_tvm_export")
        sheets.clear_cache()
        with self.assertRaisesRegex(sheets.SheetsError, "EVIDENCE_BUCKET"):
            s3_exports.S3ExportSource(targets(), {}, client=_S3([], {}), now=NOW).document("chibbo_tvm_export")

    def test_listing_follows_continuation_pages(self) -> None:
        class Paged(_S3):
            def list_objects_v2(self, **request):
                self.list_requests.append(request)
                if "ContinuationToken" not in request:
                    return {"Contents": [item("chibbo-tvm-a.xlsx", timedelta(hours=5))], "IsTruncated": True,
                            "NextContinuationToken": "page-2"}
                return {"Contents": [item("chibbo-tvm-b.xlsx", timedelta(hours=1))], "IsTruncated": False}

        client = Paged([], {PREFIX + "chibbo-tvm-b.xlsx": workbook({"changes": [["instance_id"]]})})
        self.assertEqual(self.source(client).document("chibbo_tvm_export").filename, "chibbo-tvm-b.xlsx")
        self.assertEqual(client.list_requests[1]["ContinuationToken"], "page-2")

        class Broken(_S3):
            def list_objects_v2(self, **request):
                return {"Contents": [], "IsTruncated": True}

        sheets.clear_cache()
        with self.assertRaisesRegex(sheets.SheetsError, "continuation"):
            self.source(Broken([], {})).document("chibbo_tvm_export")

    def test_the_max_age_is_configurable_within_a_week(self) -> None:
        client = _S3([item("chibbo-tvm-x.xlsx", timedelta(hours=3))], {})
        with self.assertRaisesRegex(sheets.SheetsError, "최신성"):
            self.source(client, {**SETTINGS, "S3_EXPORT_MAX_AGE_HOURS": "2"}).presence("chibbo_tvm_export")
        sheets.clear_cache()
        with self.assertRaisesRegex(sheets.SheetsError, "1~168"):
            self.source(client, {**SETTINGS, "S3_EXPORT_MAX_AGE_HOURS": "200"}).presence("chibbo_tvm_export")

    def test_an_oversized_export_is_rejected(self) -> None:
        client = _S3([item("chibbo-tvm-x.xlsx", timedelta(hours=1))], {PREFIX + "chibbo-tvm-x.xlsx": b"x" * 11})
        with patch.object(sheets, "MAX_BYTES", 10), self.assertRaisesRegex(sheets.SheetsError, "크기"):
            self.source(client).document("chibbo_tvm_export")

    def test_routing_keeps_drive_files_on_drive(self) -> None:
        class Drive(sheets.Source):
            def __init__(self):
                self.calls = []

            def table(self, file, tab):
                self.calls.append(("table", file))
                return "drive-table"

            def document(self, file):
                self.calls.append(("document", file))
                return "drive-document"

            def presence(self, file):
                self.calls.append(("presence", file))
                return "drive-presence"

        drive = Drive()
        exports = self.source(_S3([item("chibbo-tvm-x.xlsx", timedelta(hours=1))],
                                  {PREFIX + "chibbo-tvm-x.xlsx": workbook({"changes": [["instance_id"]]})}))
        routed = s3_exports.RoutedSource(drive, exports, targets())

        self.assertEqual(routed.table("02_통제운영대장", "R-01"), "drive-table")
        self.assertEqual(routed.document("02_통제운영대장.xlsx"), "drive-document")
        self.assertEqual(routed.table("chibbo_tvm_export", "changes").tab, "changes")
        self.assertEqual(drive.calls, [("table", "02_통제운영대장"), ("document", "02_통제운영대장.xlsx")])

    def test_default_source_routes_only_when_an_s3_target_exists(self) -> None:
        payload = {"files": {"chibbo_tvm_export": {"s3_prefix": PREFIX, "local_file": "chibbo-tvm-export.xlsx"}}}
        configured = sheets.load_targets({"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload)})
        with patch.object(sheets.runtime_settings, "values", return_value={"EVIDENCE_BUCKET": "b"}):
            self.assertIsInstance(sheets.default_source(configured), s3_exports.RoutedSource)
        with patch.object(sheets.runtime_settings, "values", return_value={"GOOGLE_SHEETS_LOCAL_DIR": "/tmp/fixtures"}):
            self.assertIsInstance(sheets.default_source(configured), sheets.LocalSource)

    def test_s3_targets_reject_drive_fields_and_unsafe_prefixes(self) -> None:
        for value in (
            {"s3_prefix": PREFIX, "drive_folder_id": "folder"},
            {"s3_prefix": PREFIX, "drive_id": "file"},
            {"s3_prefix": "/exports/tvm/"},
            {"s3_prefix": "exports/tvm"},
            {"s3_prefix": "exports/../evidence/"},
            {"s3_prefix": "exports/tvm chibbo/"},
        ):
            with self.subTest(value=value), self.assertRaisesRegex(sheets.SheetsError, "s3_prefix"):
                sheets.load_targets({"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(
                    {"files": {"x": {"local_file": "x.xlsx", **value}}})})

    def test_a_tvm_check_judges_the_exported_workbook(self) -> None:
        at, earlier = "2026-10-02T03:00:00+00:00", "2026-10-01T03:00:00+00:00"
        rows = {
            "changes": [["instance_id", *tvm.HEADERS["changes"].split()],
                        [INSTANCE, "PR-21", "A-04", "https://github.example/pull/21#risk", earlier, "reviewer",
                         "2026-10-01T05:00:00+00:00", at, "https://github.example/runs/1"]],
            "executions": [["instance_id", *tvm.HEADERS["executions"].split()],
                           [INSTANCE, "GH-DEP-1:PR-21", "PR-21", "A-04", at, "https://github.example/runs/1"]],
            "exceptions": [["instance_id", *tvm.HEADERS["exceptions"].split()]],
            "coverage": [["instance_id", *tvm.HEADERS["coverage"].split()]] + [
                [INSTANCE, role, "2026-07-06T00:00:00+00:00", "2026-10-04T05:30:00+00:00",
                 "2026-10-04T05:45:00+00:00", "complete", "https://github.example/runs/9"]
                for role in tvm.ROLES["TVM-C-06"]
            ],
        }
        client = _S3([item("chibbo-tvm-x.xlsx", timedelta(minutes=15))], {PREFIX + "chibbo-tvm-x.xlsx": workbook(rows)})
        check = tvm.Check("TVM-C-06", INSTANCE, {role: ("chibbo_tvm_export", role) for role in (*tvm.ROLES["TVM-C-06"], "coverage")}, 89, 24)

        results = tvm.Evaluation(check, self.source(client), NOW).run()

        self.assertEqual([result["judgment"] for result in results], ["passed"])
        self.assertIn("1건 검사", results[0]["summary"])


if __name__ == "__main__":
    unittest.main()
