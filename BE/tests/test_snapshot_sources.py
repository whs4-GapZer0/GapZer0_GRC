"""Connector source index of Test & Review snapshots and the 사내 관리 aggregation."""
import json
import os
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import psycopg
from botocore.exceptions import ClientError, EndpointConnectionError
from gapzero.evidence import service as evidence_service
from gapzero.verification import snapshots
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row

ADMIN_DSN = os.environ.get("FRAMEWORK_TEST_ADMIN_DSN")
ROOT = Path(__file__).resolve().parents[2]
ACTOR = "010002910001"
COMPANY = "030002910001"
PLATFORM = "030002910002"
CONTROL_A = "090002910001"
CONTROL_B = "090002910002"
NOW = datetime(2026, 10, 4, 3, tzinfo=timezone.utc)


def obs(source, judgment="passed", *, unconnected=False, target="fixture"):
    item = {
        "source": source, "target": target, "reference": f"ref:{source}", "observed_at": "2026-10-04T03:00:00Z",
        "judgment": judgment, "summary": f"{source} fixture",
    }
    if unconnected:
        item["connection_state"] = "unconnected"
    return item


class SourceSummaryTest(unittest.TestCase):
    def test_groups_by_source_with_aggregate_judgment_and_unconnected_count(self):
        summaries = snapshots.source_summaries([
            obs("Trivy secret scan", "passed"),
            obs("AWS IAM Credential Report", "passed", target="alice"),
            obs("AWS IAM Credential Report", "failed", target="bob"),
            obs("AWS Backup", "inconclusive", unconnected=True),
            {"source": "  ", "judgment": "passed"},
        ])

        self.assertEqual(summaries, [
            {"source": "AWS Backup", "judgment": "inconclusive", "observation_count": 1, "unconnected_count": 1},
            {"source": "AWS IAM Credential Report", "judgment": "failed", "observation_count": 2, "unconnected_count": 0},
            {"source": "Trivy secret scan", "judgment": "passed", "observation_count": 1, "unconnected_count": 0},
        ])

    def test_empty_snapshot_has_no_source_rows(self):
        self.assertEqual(snapshots.source_summaries([]), [])


@unittest.skipUnless(ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class SnapshotSourceRepositoryTest(unittest.TestCase):
    def setUp(self):
        if conninfo_to_dict(ADMIN_DSN).get("host") not in {"127.0.0.1", "localhost", "::1"}:
            self.skipTest("Only loopback PostgreSQL is supported")
        self.name = "gapzero_sources_test_" + uuid.uuid4().hex
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.name)))
        self.addCleanup(self.drop_database)
        self.dsn = make_conninfo(ADMIN_DSN, dbname=self.name)
        self.stored: dict[str, bytes] = {}
        with self.connection() as db:
            for path in sorted((ROOT / "database/migrations").glob("*.sql")):
                db.execute(path.read_text(encoding="utf-8"))
            db.execute("INSERT INTO iam.users(id,email,display_name) VALUES (%s,'sources@example.test','Sources')", (ACTOR,))
            db.execute("INSERT INTO grc.instances(id,instance_type,name) VALUES (%s,'legal_entity','치뽀컴퍼니'), (%s,'system','플랫폼')",
                       (COMPANY, PLATFORM))
            keys = db.execute("SELECT id, control_key FROM catalog.common_controls ORDER BY control_key LIMIT 2").fetchall()
            self.keys = {CONTROL_A: keys[0], CONTROL_B: keys[1]}
            for control_id, instance_id in ((CONTROL_A, COMPANY), (CONTROL_B, PLATFORM)):
                db.execute("INSERT INTO grc.instance_controls(id,instance_id,common_control_id,owner_id) VALUES (%s,%s,%s,%s)",
                           (control_id, instance_id, self.keys[control_id]["id"], ACTOR))

    def connection(self):
        return psycopg.connect(self.dsn, row_factory=dict_row)

    def drop_database(self):
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(self.name)))

    def put(self, key, body, _digest, _media):
        self.stored[key] = body
        return "fixture-version"

    def get(self, key, *, version_id=None):
        return self.stored[key]

    def snapshot(self, db, control_id, observations, at=NOW):
        instance_id = COMPANY if control_id == CONTROL_A else PLATFORM
        control = snapshots.ScheduledControl(
            id=control_id, instance_id=instance_id, common_control_id=self.keys[control_id]["id"],
            control_key=self.keys[control_id]["control_key"], title="fixture", frequency="daily", created_at=NOW,
        )
        # Indexing fixtures, not judgments: the declared-source contract is
        # covered by test_source_contract.
        with patch.object(snapshots.storage, "put_bytes", side_effect=self.put), \
                patch.object(snapshots.live, "source_contract_gaps", return_value=[]):
            return snapshots._materialize(
                db, control, collected_at=at, scheduled_for=at, trigger="initial", requested_by=ACTOR,
                collect=lambda _key: observations, instance_collect=lambda _key, _instance: [],
                instance_mode=lambda _key, _instance: None,
            )

    def sources(self, db):
        return {item["source"]: item for item in evidence_service.list_connector_sources(db)["data"]}

    def test_snapshot_indexes_sources_and_the_list_groups_controls_by_source(self):
        with self.connection() as db:
            first = self.snapshot(db, CONTROL_A, [obs("AWS IAM Credential Report", "failed"), obs("Google Drive")])
            self.snapshot(db, CONTROL_B, [obs("AWS IAM Credential Report"), obs("Trivy secret scan", "inconclusive", unconnected=True)])

            scan = db.execute("SELECT status FROM testing.live_verification_snapshot_source_scans WHERE test_run_id=%s",
                              (first["test_run_id"],)).fetchone()
            self.assertEqual(scan["status"], "indexed")
            listed = self.sources(db)

        self.assertEqual(sorted(listed), ["AWS IAM Credential Report", "Trivy secret scan"])
        iam = listed["AWS IAM Credential Report"]
        self.assertEqual([(usage["instance_control_id"], usage["instance"]["name"], usage["judgment"]) for usage in iam["usages"]],
                         [(CONTROL_A, "치뽀컴퍼니", "failed"), (CONTROL_B, "플랫폼", "passed")])
        self.assertEqual(iam["usages"][0]["instance"]["type"], "legal_entity")
        self.assertEqual(iam["usages"][0]["snapshot_evidence_version_id"], first["evidence_version_id"])
        self.assertEqual(iam["latest_collected_at"], "2026-10-04T03:00:00Z")
        self.assertEqual(listed["Trivy secret scan"]["usages"][0]["connection_state"], "unconnected")

    def test_only_the_latest_snapshot_of_a_control_counts(self):
        with self.connection() as db:
            self.snapshot(db, CONTROL_A, [obs("AWS IAM Credential Report")])
            self.snapshot(db, CONTROL_A, [obs("Wazuh API")], at=NOW + timedelta(days=1))
            listed = self.sources(db)

        self.assertEqual(sorted(listed), ["Wazuh API"])
        self.assertEqual(listed["Wazuh API"]["latest_collected_at"], "2026-10-05T03:00:00Z")

    def test_index_failure_keeps_the_snapshot_and_the_worker_backfills_it_once(self):
        def broken(connection, *_args, **_kwargs):
            connection.execute("SELECT * FROM testing.no_such_index_table")

        with self.connection() as db:
            with patch.object(snapshots, "record_snapshot_sources", side_effect=broken):
                receipt = self.snapshot(db, CONTROL_A, [obs("AWS IAM Credential Report", "failed")])
            self.assertIsNotNone(db.execute("SELECT 1 FROM testing.live_verification_snapshots WHERE test_run_id=%s",
                                            (receipt["test_run_id"],)).fetchone())
            self.assertEqual(self.sources(db), {})

            with patch.object(snapshots.storage, "get_bytes", side_effect=self.get):
                self.assertEqual(snapshots.index_missing_snapshot_sources(db), {"indexed": 1, "unavailable": 0, "deferred": 0})
                self.assertEqual(snapshots.index_missing_snapshot_sources(db), {"indexed": 0, "unavailable": 0, "deferred": 0})
            listed = self.sources(db)

        self.assertEqual(listed["AWS IAM Credential Report"]["usages"][0]["judgment"], "failed")

    def test_backfill_records_tampered_objects_and_defers_transport_errors(self):
        def unindexed(connection, *_args, **_kwargs):
            connection.execute("SELECT * FROM testing.no_such_index_table")

        with self.connection() as db:
            with patch.object(snapshots, "record_snapshot_sources", side_effect=unindexed):
                tampered = self.snapshot(db, CONTROL_A, [obs("AWS IAM Credential Report")])
                self.snapshot(db, CONTROL_B, [obs("Trivy secret scan")])
            for key in list(self.stored):
                if tampered["evidence_version_id"] in key:
                    self.stored[key] = json.dumps({"schema_version": snapshots.SNAPSHOT_SCHEMA, "live_observations": []}).encode()

            def flaky(key, *, version_id=None):
                if tampered["evidence_version_id"] in key:
                    return self.stored[key]
                raise EndpointConnectionError(endpoint_url="https://s3.fixture.invalid")

            with patch.object(snapshots.storage, "get_bytes", side_effect=flaky):
                self.assertEqual(snapshots.index_missing_snapshot_sources(db), {"indexed": 0, "unavailable": 1, "deferred": 1})
            missing = ClientError({"Error": {"Code": "NoSuchKey", "Message": "missing"}}, "GetObject")
            with patch.object(snapshots.storage, "get_bytes", side_effect=missing):
                self.assertEqual(snapshots.index_missing_snapshot_sources(db), {"indexed": 0, "unavailable": 1, "deferred": 0})
            statuses = [row["status"] for row in db.execute(
                "SELECT status FROM testing.live_verification_snapshot_source_scans ORDER BY test_run_id").fetchall()]

        self.assertEqual(statuses, ["unavailable", "unavailable"])

    def test_index_rows_are_append_only(self):
        with self.connection() as db:
            receipt = self.snapshot(db, CONTROL_A, [obs("AWS IAM Credential Report")])
            with self.assertRaises(psycopg.errors.RaiseException):
                db.execute("UPDATE testing.live_verification_snapshot_sources SET judgment='passed' WHERE test_run_id=%s",
                           (receipt["test_run_id"],))


if __name__ == "__main__":
    unittest.main()
