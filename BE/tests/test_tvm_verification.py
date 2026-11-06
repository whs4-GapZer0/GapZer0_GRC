from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha1, sha256
from io import BytesIO
import json
import unittest
from unittest.mock import patch

from gapzero.verification import live, manual, sheet_documents, snapshots
from gapzero.auth import Caller
from gapzero.verification.connectors import google_sheets as sheets, tvm


NOW = datetime(2026, 10, 3, 3, tzinfo=timezone.utc)
AT = "2026-10-01T03:00:00Z"
BEFORE = "2026-10-01T02:00:00Z"
EARLIER = "2026-10-01T01:00:00Z"
INSTANCE = "031662278927"
OTHER = "031662278928"
DIGEST = "a" * 64


class Source(sheets.Source):
    def __init__(self, rows):
        self.rows, self.calls = rows, []

    def table(self, file, tab):
        self.calls.append((file, tab))
        if isinstance(self.rows[tab], Exception):
            raise self.rows[tab]
        headers = ["instance_id", *tvm.HEADERS[tab].split()]
        raw = [headers] + [[row.get(name, "") for name in headers] for row in self.rows[tab]]
        return sheets.build_table(file, tab, [[sheets.text_of(c) for c in row] for row in raw], raw,
                                  lambda n: f"https://drive.example/{tab}" + (f"#A{n}" if n else ""))


def row(**values):
    return {"instance_id": INSTANCE, **values}


def fixtures(key):
    rows = {role: [] for role in (*tvm.ROLES[key], "coverage")}
    rows["coverage"] = [row(source=role, period_start="2026-09-01T00:00:00Z",
                            period_end="2026-10-02T15:00:00Z", collected_at=NOW.isoformat(),
                            status="complete", source_ref=f"export:{role}") for role in tvm.ROLES[key]]
    if key == "TVM-C-06":
        rows["changes"] = [row(change_id="c1", asset_id="a1", risk_ref="risk:1", assessed_at=EARLIER,
                               approver="owner", approved_at=BEFORE, executed_at=AT, result_ref="result:1")]
        rows["executions"] = [row(execution_id="x1", change_id="c1", asset_id="a1", executed_at=AT, source_ref="github:1")]
        rows["exceptions"] = [row(exception_id="e1", asset_id="a1", risk_ref="risk:2", approver="owner",
                                  approved_at=EARLIER, expires_at="2026-10-10T00:00:00Z", compensating_control="restricted access",
                                  review_at="2026-10-05T00:00:00Z", status="active")]
    elif key == "TVM-E-03":
        rows["intakes"] = [row(intake_id="i1", kind="SW", asset_id="a1", supplier_id="s1", artifact_id="image:abc",
                               inspected_at=BEFORE, first_used_at=AT, inspection_ref="inspection:1")]
        rows["suppliers"] = [row(supplier_id="s1", status="approved", source_ref="manufacturer:1")]
        rows["verifications"] = [row(intake_id="i1", artifact_id="image:abc", verified_at=EARLIER, method="sha256",
                                     expected_sha256=DIGEST, actual_sha256=DIGEST, trusted_source_ref="manufacturer:hash",
                                     report_ref="ci:1", result="passed", sbom_ref="ci:sbom")]
        rows["deployments"] = [row(deployment_id="d1", intake_id="i1", artifact_id="image:abc", deployed_at=AT, source_ref="ecr:1")]
    else:
        rows["events"] = [row(event_id="ev1", asset_id="a1", cti_id="cti1", rule_id="r1", analyzed_at=AT,
                              priority="critical", response_level="immediate", analysis_ref="analysis:1",
                              response_ref="response:1", outcome="true_positive")]
        rows["cti"] = [row(cti_id="cti1", source_ref="feed:1", approved_by="soc", valid_from=EARLIER,
                           expires_at="2026-10-05T00:00:00Z", indicator_ref="ioc:1", threat_level="high")]
        rows["assets"] = [row(asset_id="a1", criticality="high", business_impact="high", vulnerability_level="high",
                              vulnerability_ref="greenbone:1", context_ref="netbox:1")]
        rows["rules"] = [row(rule_id="r1", criticality="high", business_impact="high", vulnerability_level="high",
                             threat_level="high", priority="critical", response_level="immediate", version="v1",
                             rule_ref="playbook:1", approved_by="soc", approved_at=EARLIER)]
    return rows


def settings(key):
    return {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps({
        "files": {"tvm": {"drive_id": "tvm-id", "local_file": "tvm.xlsx"}},
        "instances": {"test": INSTANCE, "other": OTHER},
        "tvm_checks": [{"schema": tvm.VERSION, "control_key": key, "instance_id": INSTANCE,
                        "sources": {role: {"file": "tvm", "tab": role} for role in (*tvm.ROLES[key], "coverage")}}],
    })}


def collect(key, rows):
    return tvm.collect(key, INSTANCE, source=Source(rows), settings=settings(key), now=NOW)


class TVMVerificationTests(unittest.TestCase):
    def assertJudgment(self, key, rows, expected):
        results = collect(key, rows)
        self.assertTrue(results)
        self.assertIn(expected, {item["judgment"] for item in results})
        if expected != "passed":
            self.assertNotIn("passed", {item["judgment"] for item in results})
        self.assertTrue(all(item["rule_version"] == tvm.VERSION for item in results))
        return results

    def test_complete_exports_pass_each_automatic_half(self):
        for key in tvm.ROLES:
            with self.subTest(key=key):
                self.assertJudgment(key, fixtures(key), "passed")

    def test_change_without_ledger_or_with_same_day_late_approval_fails(self):
        key = "TVM-C-06"
        for field, value in (("approved_at", "2026-10-01T04:00:00Z"), ("risk_ref", ""), ("asset_id", "a2")):
            rows = fixtures(key)
            rows["changes"][0][field] = value
            self.assertJudgment(key, rows, "failed")
        rows = fixtures(key)
        rows["changes"] = []
        self.assertJudgment(key, rows, "failed")

    def test_exception_deadlines_and_closure_are_enforced(self):
        key = "TVM-C-06"
        for updates in ({"expires_at": AT}, {"review_at": AT}, {"status": "pending_approval"},
                        {"status": "closed", "closure_ref": ""}, {"review_at": "2026-10-11T00:00:00Z"}):
            rows = fixtures(key)
            rows["exceptions"][0].update(updates)
            self.assertJudgment(key, rows, "failed")
        rows = fixtures(key)
        rows["exceptions"][0].update(status="closed", closure_ref="closed:1", expires_at=AT, review_at=AT)
        self.assertJudgment(key, rows, "passed")

    def test_hash_mismatch_missing_verifier_and_late_inspection_fail(self):
        key = "TVM-E-03"
        for field, value in (("actual_sha256", "b" * 64), ("expected_sha256", ""), ("artifact_id", "image:other"),
                             ("trusted_source_ref", ""), ("verified_at", "2026-10-01T05:00:00Z"), ("result", "failed")):
            rows = fixtures(key)
            rows["verifications"][0][field] = value
            self.assertJudgment(key, rows, "failed")
        rows = fixtures(key)
        rows["verifications"] = []
        self.assertJudgment(key, rows, "failed")
        rows = fixtures(key)
        rows["intakes"][0]["inspected_at"] = "2026-10-01T04:00:00Z"
        self.assertJudgment(key, rows, "failed")

    def test_sbom_alone_and_unapproved_supplier_cannot_pass(self):
        key = "TVM-E-03"
        rows = fixtures(key)
        rows["verifications"][0].update(method="sbom", result="passed")
        self.assertJudgment(key, rows, "failed")
        rows = fixtures(key)
        rows["suppliers"][0]["status"] = "pending"
        self.assertJudgment(key, rows, "failed")

    def test_deployment_without_intake_or_wrong_artifact_fails(self):
        key = "TVM-E-03"
        rows = fixtures(key)
        rows["intakes"] = []
        self.assertJudgment(key, rows, "failed")
        rows = fixtures(key)
        rows["deployments"][0]["artifact_id"] = "image:other"
        self.assertJudgment(key, rows, "failed")
        rows = fixtures(key)
        rows["deployments"] = []
        self.assertJudgment(key, rows, "failed")

    def test_hw_inspection_matches_serial_and_seal(self):
        key = "TVM-E-03"
        rows = fixtures(key)
        rows["intakes"][0]["kind"] = "HW"
        rows["deployments"] = []
        rows["verifications"] = []
        rows["hardware"] = [row(intake_id="i1", asset_id="a1", serial="sn1", expected_serial="sn1",
                                manufacturer_ref="manufacturer:1", seal_result="passed", inspected_at=EARLIER, inspection_ref="inspection:hw")]
        self.assertJudgment(key, rows, "passed")
        rows["hardware"][0]["serial"] = "sn2"
        self.assertJudgment(key, rows, "failed")

    def test_cti_must_be_valid_at_analysis_time(self):
        key = "TVM-E-04"
        rows = fixtures(key)
        rows["cti"][0]["expires_at"] = BEFORE
        self.assertJudgment(key, rows, "failed")
        rows = fixtures(key)
        rows["cti"] = []
        self.assertJudgment(key, rows, "failed")

    def test_context_changes_must_change_rule_match_and_priority(self):
        key = "TVM-E-04"
        for role, field, value in (("events", "priority", "low"), ("assets", "vulnerability_level", "low"),
                                   ("assets", "business_impact", "low"), ("assets", "vulnerability_ref", ""),
                                   ("cti", "threat_level", "low"), ("rules", "approved_at", "2026-10-01T05:00:00Z")):
            rows = fixtures(key)
            rows[role][0][field] = value
            self.assertJudgment(key, rows, "failed")

    def test_false_positive_requires_tuning_evidence(self):
        key = "TVM-E-04"
        rows = fixtures(key)
        rows["events"][0]["outcome"] = "false_positive"
        self.assertJudgment(key, rows, "failed")
        rows["tuning"] = [row(event_id="ev1", rule_id="r1", reviewed_at="2026-10-02T01:00:00Z",
                              disposition="updated", rule_version="v2", evidence_ref="review:1")]
        self.assertJudgment(key, rows, "passed")

    def test_empty_period_missing_coverage_stale_or_partial_source_is_inconclusive(self):
        for key in tvm.ROLES:
            rows = fixtures(key)
            for role in tvm.ROLES[key]:
                rows[role] = []
            self.assertJudgment(key, rows, "inconclusive")
            for updates in ({"status": "partial"}, {"collected_at": "2026-10-01T00:00:00Z"},
                            {"period_start": "2026-10-01T00:00:00Z"}, {"period_end": "2026-10-02T01:00:00Z"}):
                rows = fixtures(key)
                rows["coverage"][0].update(updates)
                self.assertJudgment(key, rows, "inconclusive")
            rows = fixtures(key)
            rows["coverage"] = []
            self.assertJudgment(key, rows, "inconclusive")

    def test_provider_failure_and_malformed_dates_never_pass(self):
        for key in tvm.ROLES:
            rows = fixtures(key)
            rows[tvm.ROLES[key][0]] = sheets.SheetsError("403 permission denied")
            self.assertJudgment(key, rows, "inconclusive")
        rows = fixtures("TVM-C-06")
        rows["changes"][0]["approved_at"] = "unparseable"
        self.assertJudgment("TVM-C-06", rows, "inconclusive")

    def test_duplicates_and_other_instances_cannot_supply_missing_evidence(self):
        for key, role in (("TVM-C-06", "changes"), ("TVM-E-03", "verifications"), ("TVM-E-04", "cti")):
            rows = fixtures(key)
            rows[role][0]["instance_id"] = OTHER
            self.assertJudgment(key, rows, "failed")
            rows = fixtures(key)
            rows[role].append(deepcopy(rows[role][0]))
            self.assertJudgment(key, rows, "inconclusive")

    def test_unconfigured_instance_performs_no_reads(self):
        source = Source(fixtures("TVM-C-06"))
        self.assertEqual(tvm.collect("TVM-C-06", OTHER, source=source, settings=settings("TVM-C-06"), now=NOW), [])
        self.assertEqual(source.calls, [])

    def test_targets_modes_and_all_judgment_sources_are_integrated(self):
        key = "TVM-E-04"
        config = settings(key)
        with patch.dict("os.environ", config), patch.object(sheets.runtime_settings, "_secret_values", return_value={}):
            self.assertIn((key, INSTANCE), live.instance_collector_targets())
            self.assertEqual(live.instance_collection_mode(key, INSTANCE), "automated_collection")
            self.assertIsNone(live.instance_collection_mode(key, OTHER))
        links = sheets.document_links(settings=config, source=Source(fixtures(key)), instance_id=INSTANCE)
        scoped = [link for link in links if key in link.control_keys]
        self.assertEqual(len(scoped), 1)
        self.assertEqual(scoped[0].role, "judgment_basis")
        versions, errors = sheet_documents.source_evidence_context([
            {"link_role": scoped[0].role, "instance_id": INSTANCE, "linked_controls": [key], "evidence_version_id": "evidence:1"}])
        self.assertEqual(versions[(key, INSTANCE)], ("evidence:1",))
        self.assertEqual(errors, {})

    def test_current_incomplete_day_is_not_mistaken_for_complete_export(self):
        key = "TVM-E-04"
        rows = fixtures(key)
        rows["events"][0]["analyzed_at"] = "2026-10-03T01:00:00Z"
        self.assertJudgment(key, rows, "inconclusive")

    def test_invalid_configuration_cannot_pass(self):
        key = "TVM-C-06"
        for mutate in (lambda raw: raw.update(window_days=True), lambda raw: raw.update(schema="v0"),
                       lambda raw: raw["sources"].pop("executions")):
            config = settings(key)
            payload = json.loads(config["GOOGLE_SHEETS_TARGETS_JSON"])
            mutate(payload["tvm_checks"][0])
            config["GOOGLE_SHEETS_TARGETS_JSON"] = json.dumps(payload)
            result = tvm.collect(key, INSTANCE, settings=config, source=Source(fixtures(key)), now=NOW)
            self.assertEqual({item["judgment"] for item in result}, {"inconclusive"})

    def test_blank_required_timestamp_is_failed_not_skipped(self):
        key = "TVM-C-06"
        rows = fixtures(key)
        rows["changes"][0]["approved_at"] = ""
        self.assertJudgment(key, rows, "failed")

    def test_unscoped_source_row_is_inconclusive(self):
        key = "TVM-E-04"
        rows = fixtures(key)
        rows["events"][0]["instance_id"] = ""
        self.assertJudgment(key, rows, "inconclusive")


class Query:
    def __init__(self, value=None):
        self.value = value

    def fetchone(self):
        return self.value

    def fetchall(self):
        return self.value or []


class HybridConnection:
    def __init__(self, latest=None):
        self.latest, self.executed = latest, []

    def execute(self, statement, params=None):
        text = str(statement)
        self.executed.append((text, params))
        if "FROM evidence.control_evidence_links" in text:
            return Query({"id": "120001000001", "evidence_asset_id": "110001000001"})
        if "FROM testing.live_verification_snapshots" in text:
            return Query(self.latest)
        if "FROM testing.manual_verification_results" in text:
            return Query()
        if "FROM testing.test_definitions" in text:
            return Query({"id": 1, "title": "TVM", "has_revision": True})
        if "FROM evidence.evidence_assets" in text:
            return Query({"id": "110001000001"})
        if "FROM evidence.evidence_versions" in text:
            return Query({"version_no": 0})
        return Query()


class TVMAutomatedSnapshotTests(unittest.TestCase):
    selected = {"id": "090001000001", "instance_id": INSTANCE, "control_key": "TVM-C-06",
                "collection_mode": "automated_collection", "test_definition_revision_id": 1, "frequency": "ad_hoc"}
    checklist = [{"question_id": "Q1", "perspective": "Design", "question": "Review source"}]

    def test_manual_checklist_is_not_accepted_for_automated_tvm(self):
        with self.assertRaises(manual.ApiProblem) as raised:
            manual.record_result(HybridConnection(), self.selected, Caller(id="010000000000", display_name="Test"),
                                 evidence_version_id="120001000001", checked_question_ids=["Q1"],
                                 checklist=self.checklist, completed_at=NOW)
        self.assertEqual(raised.exception.code, "MANUAL_VERIFICATION_NOT_CONFIGURED")

    def test_passing_automated_snapshot_passes_the_control_and_pins_sources(self):
        connection = HybridConnection()
        control = snapshots.ScheduledControl(id=self.selected["id"], instance_id=INSTANCE, common_control_id="080000000117",
                                             control_key="TVM-C-06", title="TVM", frequency="daily", created_at=NOW)
        with patch.object(snapshots.ids, "next_id", return_value="120001000001"), \
             patch.object(snapshots.storage, "put_bytes", return_value="storage:1") as put:
            receipt = snapshots._materialize(connection, control, collected_at=NOW, scheduled_for=NOW, trigger="initial",
                                             requested_by="010000000000", collect=lambda key: [],
                                             instance_collect=lambda key, instance: collect(key, fixtures(key)),
                                             instance_mode=lambda key, instance: "automated_collection",
                                             source_evidence_versions={(control.control_key, INSTANCE): ("120001000002",)})
        payload = json.loads(put.call_args.args[1])
        self.assertEqual(receipt["judgment"], "passed")
        self.assertNotIn("automated_judgment", payload)
        self.assertEqual(payload["source_evidence_version_ids"], ["120001000002"])
        self.assertEqual(payload["live_observations"][0]["judgment"], "passed")
        source_links = [params for statement, params in connection.executed if "'source_document'" in statement]
        self.assertEqual(source_links, [(receipt["test_run_id"], "120001000002")])
        summaries = [params[5] for statement, params in connection.executed if "INSERT INTO testing.test_runs" in statement]
        self.assertTrue(summaries and all("수동 검토" not in summary for summary in summaries))

    def test_saved_original_bytes_are_used_and_tampering_is_inconclusive(self):
        from openpyxl import Workbook
        from gapzero import storage

        workbook = Workbook()
        workbook.remove(workbook.active)
        for role, rows in fixtures("TVM-C-06").items():
            tab = workbook.create_sheet(role)
            headers = ["instance_id", *tvm.HEADERS[role].split()]
            tab.append(headers)
            for item in rows:
                tab.append([item.get(name, "") for name in headers])
        buffer = BytesIO()
        workbook.save(buffer)
        content = buffer.getvalue()
        version = {"asset_key": f"GDRIVE-{INSTANCE}-{sha1(b'tvm').hexdigest()[:16]}",
                   "storage_reference": "saved-original", "sha256": f"sha256:{sha256(content).hexdigest()}",
                   "original_url": "https://drive.example/tvm", "storage_version_id": "s3-version:1", "media_type": sheets.XLSX_MIME}
        connection = unittest.mock.Mock()
        connection.execute.return_value = Query([version])
        with patch.object(sheets.runtime_settings, "values", return_value=settings("TVM-C-06")), \
             patch.object(storage, "get_bytes", return_value=content) as get:
            observations = tvm.collect_saved(connection, "TVM-C-06", INSTANCE, ("120001000002",), NOW)
            self.assertEqual({item["judgment"] for item in observations}, {"passed"})
            get.assert_called_once_with("saved-original", version_id="s3-version:1", maximum_bytes=sheets.MAX_BYTES)
        with patch.object(sheets.runtime_settings, "values", return_value=settings("TVM-C-06")), \
             patch.object(storage, "get_bytes", return_value=content + b"tampered"):
            observations = tvm.collect_saved(connection, "TVM-C-06", INSTANCE, ("120001000002",), NOW)
            self.assertEqual({item["judgment"] for item in observations}, {"inconclusive"})

    def test_saved_haansoft_and_pdf_versions_never_use_the_xlsx_parser(self):
        from gapzero import storage

        content = b"saved-original-bytes"
        for media_type, docx_calls in ((sheets.HAANSOFT_DOCX_MIME, True), (sheets.PDF_MIME, False), (None, False)):
            with self.subTest(media_type=media_type):
                version = {"asset_key": f"GDRIVE-{INSTANCE}-{sha1(b'tvm').hexdigest()[:16]}",
                           "storage_reference": "saved-original", "sha256": f"sha256:{sha256(content).hexdigest()}",
                           "original_url": "https://drive.example/tvm", "storage_version_id": "s3-version:1",
                           "media_type": media_type}
                connection = unittest.mock.Mock()
                connection.execute.return_value = Query([version])
                with patch.object(sheets.runtime_settings, "values", return_value=settings("TVM-C-06")), \
                     patch.object(storage, "get_bytes", return_value=content), \
                     patch.object(sheets, "docx_table", wraps=sheets.docx_table) as docx_parser, \
                     patch.object(sheets, "xlsx_table", wraps=sheets.xlsx_table) as xlsx_parser:
                    observations = tvm.collect_saved(connection, "TVM-C-06", INSTANCE, ("120001000002",), NOW)
                self.assertEqual({item["judgment"] for item in observations}, {"inconclusive"})
                xlsx_parser.assert_not_called()
                self.assertEqual(docx_parser.called, docx_calls)


class TVMBundledDriveTargetsTests(unittest.TestCase):
    """The product targets carry the Chippo TVM exports in the evidence folder."""

    COMPANY = "033957805657"
    PLATFORM = "038485873836"
    HR = "033659450142"
    ASSET = "032037214549"
    FOLDER = "1rUwCNFcTfw7c9KPVfUveZ8eDyteRn2bm"
    FILES = {
        "TVM-C-06": "11_TVM-C-06_변경·예외_검증원본",
        "TVM-E-03": "12_TVM-E-03_도입·무결성_검증원본",
        "TVM-E-04": "13_TVM-E-04_보안이벤트_분석원본",
    }
    EXPORT = "chibbo_tvm_export"
    # HR and asset management have their own rows (instance_id) in the Drive
    # exports; the platform is judged from Chibbo's real-data S3 export.
    SYSTEMS = {
        ("TVM-C-06", PLATFORM): EXPORT, ("TVM-C-06", HR): FILES["TVM-C-06"], ("TVM-C-06", ASSET): FILES["TVM-C-06"],
        ("TVM-E-03", PLATFORM): EXPORT, ("TVM-E-03", HR): FILES["TVM-E-03"], ("TVM-E-03", ASSET): FILES["TVM-E-03"],
        ("TVM-E-04", PLATFORM): EXPORT, ("TVM-E-04", HR): FILES["TVM-E-04"], ("TVM-E-04", ASSET): FILES["TVM-E-04"],
    }
    EXPECTED = {**SYSTEMS, ("TVM-C-06", COMPANY): FILES["TVM-C-06"]}

    @staticmethod
    def override(**payload):
        base = {"files": {}, "instances": {"치뽀컴퍼니 주식회사": "033957805657"}}
        return {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps({**base, **payload}, ensure_ascii=False)}

    def identities(self, targets):
        return {(check.control_key, check.instance_id): {file for file, _ in check.sources.values()}
                for check in tvm.checks(targets)}

    def test_bundled_checks_name_one_folder_export_per_control(self):
        targets = sheets.load_targets({})
        self.assertEqual(self.identities(targets), {key: {file} for key, file in self.EXPECTED.items()})
        for check in tvm.checks(targets):
            self.assertEqual({tab for _, tab in check.sources.values()}, {*tvm.ROLES[check.control_key], "coverage"})
            # CloudTrail history stops at 90 days, so the export proves 89.
            days = 89 if check.instance_id == self.PLATFORM else 90
            self.assertEqual((check.window_days, check.max_age_hours), (days, 24))
        for file in set(self.FILES.values()):
            target = targets.file(file)
            self.assertTrue(target.drive_id)
            self.assertEqual(target.drive_folder_id, self.FOLDER)
            self.assertEqual(target.local_file, f"{file}.xlsx")
        export = targets.file(self.EXPORT)
        self.assertEqual((export.s3_prefix, export.drive_id, export.drive_folder_id), ("exports/tvm/chibbo/", "", ""))
        self.assertEqual(export.local_file, "chibbo-tvm-export.xlsx")
        # The HR and asset-management systems are judged from their own rows
        # in the same exports, so no system instance is left unconnected.
        self.assertEqual({instance for _, instance in self.EXPECTED}, {self.COMPANY, self.PLATFORM, self.HR, self.ASSET})
        self.assertTrue({self.HR, self.ASSET} <= targets.configured_instance_ids())

    def test_runtime_secret_without_tvm_checks_keeps_bundled_checks_files_and_instances(self):
        targets = sheets.load_targets(self.override())
        self.assertEqual(self.identities(targets), {key: {file} for key, file in self.EXPECTED.items()})
        self.assertIn(self.PLATFORM, targets.configured_instance_ids())
        self.assertEqual(targets.file(self.EXPECTED[("TVM-E-04", self.HR)]).drive_folder_id, self.FOLDER)
        self.assertEqual(targets.file(self.EXPECTED[("TVM-E-04", self.PLATFORM)]).s3_prefix, "exports/tvm/chibbo/")

    def test_runtime_check_for_same_target_wins_over_bundled_check(self):
        file = "운영자 TVM 원본"
        runtime = {"schema": tvm.VERSION, "control_key": "TVM-E-03", "instance_id": self.PLATFORM,
                   "sources": {role: {"file": file, "tab": role} for role in (*tvm.ROLES["TVM-E-03"], "coverage")}}
        targets = sheets.load_targets(self.override(
            files={file: {"drive_id": "operator-file"}},
            instances={"치뽀컴퍼니 주식회사": self.COMPANY, "치뽀 채용관리 플랫폼 시스템": self.PLATFORM},
            tvm_checks=[runtime],
        ))
        self.assertEqual(self.identities(targets)[("TVM-E-03", self.PLATFORM)], {file})
        self.assertEqual(len(tvm.checks(targets)), len(self.EXPECTED))

    def test_conflicting_runtime_instance_skips_bundled_check_instead_of_breaking_document_links(self):
        other = "039999999999"
        config = self.override(instances={"치뽀컴퍼니 주식회사": self.COMPANY, "치뽀 채용관리 플랫폼 시스템": other})
        targets = sheets.load_targets(config)
        self.assertEqual(set(self.identities(targets)),
                         {("TVM-C-06", self.COMPANY), *((control, instance) for control, instance in self.SYSTEMS
                                                         if instance != self.PLATFORM)})
        self.assertNotIn(self.PLATFORM, targets.configured_instance_ids())
        links = sheets.document_links(config, Source({}), instance_id=self.COMPANY)
        self.assertIn(("11_TVM-C-06_변경·예외_검증원본", self.COMPANY, ("TVM-C-06",), "judgment_basis"),
                      [(link.file, link.instance_id, link.control_keys, link.role) for link in links])


if __name__ == "__main__":
    unittest.main()
