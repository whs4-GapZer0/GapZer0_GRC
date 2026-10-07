"""Focused contract tests for Eunsu's hybrid Test & Review controls."""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch, sentinel

from gapzero.auth import Caller
from gapzero.errors import ApiProblem
from gapzero.verification import manual, service, snapshots
from gapzero.verification.connector_contract import normalize_observation


CONTROL_ID = "090001000901"
CHECKLIST = [{"question_id": "Q-1", "perspective": "Design", "question": "evidence reviewed"}]


class _Query:
    def __init__(self, row=None):
        self.row = row

    def fetchone(self):
        return self.row


class _Connection:
    def __init__(self):
        self.executed = []

    def execute(self, statement, params=None):
        text = str(statement)
        self.executed.append((text, params))
        if "FROM evidence.control_evidence_links" in text:
            return _Query({"id": "120001000001", "evidence_asset_id": "110001000001"})
        return _Query()


class EunsuHybridContractTest(unittest.TestCase):
    def test_latest_snapshot_is_read_locally_and_tampering_is_not_rendered(self):
        observation = {
            "source": "OpenSourceMalware", "target": "fixture", "reference": "pkg:pypi/fixture",
            "observed_at": "2026-10-01T00:00:00Z", "judgment": "passed", "summary": "no known match",
        }
        body = json.dumps({"schema_version": snapshots.SNAPSHOT_SCHEMA, "live_observations": [observation]}).encode()

        class SnapshotConnection:
            def execute(self, *_args, **_kwargs):
                return _Query({"storage_reference": "evidence/live.json", "storage_version_id": "v1", "sha256": "sha256:" + sha256(body).hexdigest()})

        with patch.object(snapshots.storage, "get_bytes", return_value=body) as get_bytes:
            actual, state = service.latest_live_observations(SnapshotConnection(), CONTROL_ID)
        self.assertEqual((actual, state), ([observation], "available"))
        get_bytes.assert_called_once_with("evidence/live.json", version_id="v1")

        class TamperedConnection:
            def execute(self, *_args, **_kwargs):
                return _Query({"storage_reference": "evidence/live.json", "storage_version_id": None, "sha256": "sha256:" + "0" * 64})

        with patch.object(snapshots.storage, "get_bytes", return_value=body):
            self.assertEqual(service.latest_live_observations(TamperedConnection(), CONTROL_ID), ([], "unavailable"))

    def test_normalized_contract_keeps_valid_optional_context(self):
        observation = normalize_observation({
            "source": "OpenSourceMalware", "target": "fixture-package", "reference": "pkg:pypi/fixture",
            "observed_at": "2026-10-01T00:00:00Z", "judgment": "failed", "summary": "known malicious match",
            "connection_state": "connected", "kind": "package", "finding_id": "osm-1", "severity": "critical",
            "simulated": False, "uncontracted": "discarded",
        })
        self.assertEqual(observation["finding_id"], "osm-1")
        self.assertFalse(observation["simulated"])
        self.assertNotIn("uncontracted", observation)

    def test_v1_is_readable_and_v2_preserves_optional_fields(self):
        base = {
            "source": "NetBox", "target": "vpc-1", "reference": "netbox:1",
            "observed_at": "2026-10-01T00:00:00Z", "judgment": "passed", "summary": "baseline found",
        }
        self.assertEqual(snapshots.observations_from_snapshot({
            "schema_version": snapshots.LEGACY_SNAPSHOT_SCHEMA, "live_observations": [base],
        }), [base])
        v2 = {**base, "kind": "network", "connection_state": "connected", "simulated": True}
        self.assertEqual(snapshots.observations_from_snapshot({
            "schema_version": snapshots.SNAPSHOT_SCHEMA, "live_observations": [v2],
        }), [v2])

    def test_hybrid_response_returns_manual_candidates_and_live_observations(self):
        selected = {
            "control_key": "SUP-E-04", "title": "supplier", "frequency": "monthly",
            "assessment_question": "question", "evidence_requirements": "evidence",
            "collection_mode": "hybrid_collection", "manual_checklist": CHECKLIST,
            "test_method": "manual + connector", "test_sample": "all", "test_pass_criteria": "both",
        }
        live_result = [{
            "source": "OpenSourceMalware", "target": "fixture", "reference": "fixture",
            "observed_at": "2026-10-01T00:00:00Z", "judgment": "inconclusive", "summary": "no match",
            "connection_state": "connected",
        }]
        candidates = [{"id": "120001000001"}]
        with patch.object(service, "control", return_value=selected), \
             patch.object(service, "evidence_results", return_value=[]), \
             patch.object(service, "manual_evidence_versions", return_value=candidates), \
             patch.object(service, "latest_live_observations", return_value=(live_result, "available")) as latest, \
             patch.object(service.snapshots, "live_observation_basis", return_value="current"):
            response = service.response(sentinel.connection, CONTROL_ID)

        latest.assert_called_once_with(sentinel.connection, CONTROL_ID)
        self.assertEqual(response["manual_evidence_versions"], candidates)
        self.assertEqual(response["live_observations"], live_result)
        self.assertEqual(response["live_observation_state"], "available")

    def test_hybrid_control_accepts_real_manual_result(self):
        selected = {
            "id": CONTROL_ID, "instance_id": "030001000001", "frequency": "monthly",
            "collection_mode": "hybrid_collection", "test_definition_revision_id": 9,
        }
        connection = _Connection()
        with patch.object(manual.ids, "next_id", return_value="160001000001"):
            receipt = manual.record_result(
                connection, selected, Caller(id="010001000001", display_name="fixture"),
                evidence_version_id="120001000001", checked_question_ids=["Q-1"], checklist=CHECKLIST,
                completed_at=datetime(2026, 10, 1, tzinfo=timezone.utc),
            )
        self.assertEqual(receipt["judgment"], "passed")
        self.assertIn("INSERT INTO testing.manual_verification_results", "\n".join(item[0] for item in connection.executed))

    def test_automated_control_rejects_manual_result(self):
        selected = {
            "id": CONTROL_ID, "instance_id": "030001000001", "frequency": "monthly",
            "collection_mode": "automated_collection", "test_definition_revision_id": 9,
        }
        with self.assertRaises(ApiProblem) as raised:
            manual.record_result(
                _Connection(), selected, Caller(id="010001000001", display_name="fixture"),
                evidence_version_id="120001000001", checked_question_ids=["Q-1"], checklist=CHECKLIST,
            )
        self.assertEqual(raised.exception.code, "MANUAL_VERIFICATION_NOT_CONFIGURED")

    def test_hybrid_migration_is_latest_revision_and_idempotent(self):
        sql = (Path(__file__).parents[2] / "database/migrations/0018_eunsu_hybrid_collection_controls.sql").read_text(encoding="utf-8")
        self.assertIn("DISTINCT ON (definition.id)", sql)
        self.assertIn("definition.status = 'active'", sql)
        self.assertIn("revision.collection_mode IS DISTINCT FROM 'hybrid_collection'", sql)
        self.assertIn("manual_checklist = CASE", sql)
        for control_key in ("CON-C-01", "PHY-C-01", "SUP-C-02", "SUP-E-04"):
            self.assertIn(control_key, sql)
            self.assertIn(f"{control_key}-", sql)
