"""Worker boundary tests for the Google Sheets single-instance canary."""

from __future__ import annotations

import io
import json
import unittest
from contextlib import nullcontext, redirect_stdout
from unittest.mock import ANY, patch

import live_verification_snapshot_worker as worker
from gapzero.verification import sheet_documents


class SnapshotWorkerTests(unittest.TestCase):
    instance_id = "030001000001"
    other_instance_id = "030001000002"

    def run_worker(self, argv, *, snapshots=None, documents=None, index=None, connector=None, recollect=None, bom=None, finding_index=None):
        stream = io.StringIO()
        index = index or {"return_value": {"indexed": 0, "unavailable": 0, "deferred": 0}}
        finding_index = finding_index or {"return_value": {"indexed": 0, "unavailable": 0, "deferred": 0}}
        connector = connector or {"return_value": {"source": "AWS IAM Credential Report", "status": "no_targets", "versions": {}, "controls": [], "new_links": 0}}
        recollect = recollect or {"return_value": []}
        bom = bom or {"return_value": {"source": "Dependency-Track BOM", "status": "current"}}
        with patch.object(worker.db, "is_configured", return_value=True), \
             patch.object(worker.db, "transaction", side_effect=lambda: nullcontext(object())), \
             patch.object(worker, "run_due_snapshots", return_value=snapshots or []) as run_due, \
             patch.object(worker, "sync_documents", return_value=documents or []) as sync, \
             patch.object(worker, "run_pending_automated_retests", return_value=[]) as retests, \
             patch.object(worker, "index_missing_snapshot_sources", **index) as indexed, \
             patch.object(worker, "index_missing_snapshot_findings", **finding_index) as findings_indexed, \
             patch.object(worker.connector_evidence, "sync_credential_report", **connector) as connector_sync, \
             patch.object(worker, "run_criteria_recollections", **recollect) as recollections, \
             patch.object(worker.dependency_track_bom, "sync", **bom) as bom_sync, \
             redirect_stdout(stream):
            status = worker.main(argv)
        self.bom_sync = bom_sync
        self.indexed = indexed
        self.findings_indexed = findings_indexed
        self.recollections = recollections
        self.connector_sync = connector_sync
        return status, json.loads(stream.getvalue()), run_due, sync, retests

    def test_regular_run_indexes_older_snapshot_sources_after_collection(self):
        status, result, _run_due, _sync, _retests = self.run_worker(
            [], index={"return_value": {"indexed": 12, "unavailable": 1, "deferred": 0}},
        )

        self.assertEqual(status, 0)
        self.indexed.assert_called_once()
        self.assertEqual(result["source_index"], {"indexed": 12, "unavailable": 1, "deferred": 0})
        self.assertEqual(result["errors"], [])

    def test_source_index_failure_is_reported_without_failing_the_run(self):
        status, result, _run_due, _sync, _retests = self.run_worker(
            [], index={"side_effect": RuntimeError("relation does not exist")},
        )

        self.assertEqual(status, 0)
        self.assertIsNone(result["source_index"])
        self.assertEqual(result["errors"], [
            {"source": "snapshot_source_index", "error": "RuntimeError", "detail": "relation does not exist"},
        ])

    def test_regular_run_indexes_older_snapshot_findings_and_reports_failures(self):
        status, result, *_ = self.run_worker([], finding_index={"return_value": {"indexed": 3, "unavailable": 0, "deferred": 1}})
        self.assertEqual(status, 0)
        self.findings_indexed.assert_called_once()
        self.assertEqual(result["finding_index"], {"indexed": 3, "unavailable": 0, "deferred": 1})
        status, result, *_ = self.run_worker([], finding_index={"side_effect": RuntimeError("relation does not exist")})
        self.assertEqual(status, 0)
        self.assertIsNone(result["finding_index"])
        self.assertIn({"source": "snapshot_finding_index", "error": "RuntimeError", "detail": "relation does not exist"}, result["errors"])

    def test_regular_run_stores_the_credential_report_and_pins_it_to_the_next_snapshots(self):
        stored = {
            "source": "AWS IAM Credential Report", "status": "stored", "new_links": 2,
            "versions": {self.instance_id: "120001009001"},
            "controls": [{"instance_control_id": "090001000011", "instance_id": self.instance_id, "control_key": "IAM-C-02"}],
        }
        status, result, run_due, _sync, _retests = self.run_worker(
            [],
            documents=[{"instance_id": self.instance_id, "linked_controls": ["IAM-C-02"], "link_role": "judgment_basis",
                        "evidence_version_id": "120001000001", "status": "stored"}],
            connector={"return_value": stored},
        )

        self.assertEqual(status, 0)
        self.connector_sync.assert_called_once()
        self.assertEqual(run_due.call_args.kwargs["source_evidence_versions"],
                         {("IAM-C-02", self.instance_id): ("120001000001", "120001009001")})
        self.assertEqual(result["connector_sources"], [
            {"source": "AWS IAM Credential Report", "status": "stored", "versions": 1, "controls": 1, "new_links": 2},
        ])

    def test_unavailable_credential_report_is_reported_and_snapshots_still_run(self):
        status, result, run_due, _sync, _retests = self.run_worker([], connector={"return_value": {
            "source": "AWS IAM Credential Report", "status": "unavailable", "versions": {}, "controls": [], "new_links": 0,
            "error": "AWS IAM 권한이 없습니다.",
        }})

        self.assertEqual(status, 0)
        run_due.assert_called_once()
        self.assertIn({"source": "connector_sources", "status": "unavailable", "error": "AWS IAM 권한이 없습니다."}, result["errors"])

    def test_criteria_recollection_runs_after_the_regular_snapshots_are_committed(self):
        receipt = {"instance_control_id": "090001000001", "judgment": "failed"}
        status, result, run_due, _sync, _retests = self.run_worker([], recollect={"return_value": [receipt]})

        self.assertEqual(status, 0)
        run_due.assert_called_once()
        self.recollections.assert_called_once()
        kwargs = self.recollections.call_args.kwargs
        self.assertIsInstance(kwargs["started"], float)
        self.assertEqual(kwargs["source_evidence_versions"], run_due.call_args.kwargs["source_evidence_versions"])
        self.assertIn(receipt, result["created"])

    def test_criteria_recollection_failure_is_reported_without_failing_the_run(self):
        status, result, _run_due, _sync, _retests = self.run_worker(
            [], snapshots=[{"instance_control_id": "090001000002", "judgment": "passed"}],
            recollect={"side_effect": RuntimeError("timeout")},
        )

        self.assertEqual(status, 0)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["errors"], [{"error": "RuntimeError", "detail": "timeout", "source": "criteria_recollection"}])

    def test_the_image_sbom_is_synced_before_the_snapshots(self):
        uploaded = {"source": "Dependency-Track BOM", "status": "uploaded", "components": 412}
        status, result, run_due, _sync, _retests = self.run_worker([], bom={"return_value": uploaded})

        self.assertEqual(status, 0)
        self.bom_sync.assert_called_once_with()
        self.assertEqual(result["dependency_track_bom"], uploaded)
        self.assertEqual(result["errors"], [])

    def test_an_sbom_sync_failure_is_reported_and_snapshots_still_run(self):
        for bom, detail in (
            ({"return_value": {"source": "Dependency-Track BOM", "status": "unavailable", "error": "BOM_UPLOAD 권한"}}, "BOM_UPLOAD 권한"),
            ({"side_effect": RuntimeError("boom")}, "RuntimeError"),
        ):
            with self.subTest(detail=detail):
                status, result, run_due, _sync, _retests = self.run_worker([], bom=bom)
                self.assertEqual(status, 0)
                run_due.assert_called_once()
                self.assertIn({"source": "dependency_track_bom", "error": detail}, result["errors"])

    def test_canary_does_not_touch_the_source_index(self):
        _status, result, _run_due, _sync, _retests = self.run_worker(["--only-instance-rules", "--instance-id", self.instance_id])

        self.indexed.assert_not_called()
        self.findings_indexed.assert_not_called()
        self.connector_sync.assert_not_called()
        self.recollections.assert_not_called()
        self.bom_sync.assert_not_called()
        self.assertIsNone(result["source_index"])
        self.assertEqual(result["connector_sources"], [])

    def test_canary_passes_exact_instance_to_snapshots_and_document_sync(self):
        status, result, run_due, sync, retests = self.run_worker(
            ["--only-instance-rules", "--instance-id", self.instance_id],
            snapshots=[{"instance_id": self.instance_id, "test_run_id": "run-1"}],
            documents=[{"instance_id": self.instance_id, "file": "ledger.xlsx", "status": "stored"}],
        )

        self.assertEqual(status, 0)
        self.assertEqual(result["errors"], [])
        run_due.assert_called_once_with(
            ANY,
            collected_at=None,
            only_instance_rules=True,
            instance_id=self.instance_id,
            source_evidence_versions={},
            source_evidence_errors={},
        )
        sync.assert_called_once_with(ANY, collected_at=None, instance_id=self.instance_id)
        retests.assert_not_called()

    def test_canary_leaves_other_instance_snapshot_test_evidence_and_link_state_unchanged(self):
        state = {
            self.instance_id: {"snapshots": 0, "test_runs": 0, "evidence_versions": 0, "control_links": 0},
            self.other_instance_id: {"snapshots": 7, "test_runs": 7, "evidence_versions": 11, "control_links": 13},
        }
        before_other = state[self.other_instance_id].copy()

        def collect_snapshots(_connection, *, instance_id, **_kwargs):
            state[instance_id]["snapshots"] += 1
            state[instance_id]["test_runs"] += 1
            return [{"instance_id": instance_id, "test_run_id": "run-canary"}]

        def collect_documents(_connection, *, instance_id, **_kwargs):
            state[instance_id]["evidence_versions"] += 1
            state[instance_id]["control_links"] += 1
            return [{"instance_id": instance_id, "file": "ledger.xlsx", "status": "stored"}]

        stream = io.StringIO()
        with patch.object(worker.db, "is_configured", return_value=True), \
             patch.object(worker.db, "transaction", side_effect=lambda: nullcontext(object())), \
             patch.object(worker, "run_due_snapshots", side_effect=collect_snapshots), \
             patch.object(worker, "sync_documents", side_effect=collect_documents), \
             patch.object(worker, "run_pending_automated_retests", return_value=[]), \
             redirect_stdout(stream):
            status = worker.main(["--only-instance-rules", "--instance-id", self.instance_id])

        self.assertEqual(status, 0)
        self.assertEqual(before_other, state[self.other_instance_id])
        self.assertEqual(
            state[self.instance_id],
            {"snapshots": 1, "test_runs": 1, "evidence_versions": 1, "control_links": 1},
        )

    def test_canary_document_failure_is_observable_and_nonzero(self):
        status, result, _run_due, _sync, _retests = self.run_worker(
            ["--only-instance-rules", "--instance-id", self.instance_id],
            snapshots=[{"instance_id": self.instance_id, "test_run_id": "run-1"}],
            documents=[{"instance_id": self.instance_id, "status": "unavailable", "error": "control_links 탭 형식 오류"}],
        )

        self.assertEqual(status, 1)
        self.assertEqual(
            result["errors"],
            [{"source": "documents", "status": "unavailable", "file": None, "instance_id": self.instance_id, "error": "control_links 탭 형식 오류"}],
        )
        self.assertEqual(result["count"], 1)

    def test_judgment_basis_evidence_never_crosses_the_instance_boundary(self):
        versions, errors = sheet_documents.source_evidence_context([
            {
                "instance_id": self.instance_id,
                "linked_controls": ["GOV-C-02"],
                "link_role": "judgment_basis",
                "evidence_version_id": "120001000001",
                "status": "stored",
            },
            {
                "instance_id": self.other_instance_id,
                "linked_controls": ["GOV-C-02"],
                "link_role": "judgment_basis",
                "evidence_version_id": "120001000002",
                "status": "stored",
            },
            {
                "instance_id": self.other_instance_id,
                "linked_controls": ["GOV-C-02"],
                "link_role": "supporting",
                "evidence_version_id": "120001000003",
                "status": "stored",
            },
        ])

        self.assertEqual(versions, {
            ("GOV-C-02", self.instance_id): ("120001000001",),
            ("GOV-C-02", self.other_instance_id): ("120001000002",),
        })
        self.assertEqual(errors, {})

    def test_instance_id_requires_google_sheets_only_mode(self):
        with self.assertRaises(SystemExit) as raised:
            worker.main(["--instance-id", self.instance_id])
        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
