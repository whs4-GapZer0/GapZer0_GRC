"""Real PostgreSQL check: a snapshot that lacked connector settings recovers.

CON-C-01 kept showing "CONTINUITY_EXPECTED_ASSETS 설정이 없습니다" for a whole
day after the settings were added, because the daily cycle was the only path
that re-collected it.  This walks the worker through that exact sequence on
the real migration chain.
"""
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import unittest
from unittest.mock import patch
import uuid

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row

from gapzero.verification import live, service, snapshots


ADMIN_DSN = os.environ.get("FRAMEWORK_TEST_ADMIN_DSN")
ROOT = Path(__file__).resolve().parents[2]
ACTOR = "010002910001"
INSTANCE = "030002910001"
CONTROL = "090002910001"
CYCLE = datetime(2026, 10, 3, 5, 14, tzinfo=timezone.utc)


def _observations(state: str, calls: list[int] | None = None) -> list[dict[str, str]]:
    if state == "half":
        # AWS answers (with a summary that changes on every call); Azure still lacks settings.
        calls = calls if calls is not None else [0]
        calls[0] += 1
        return [
            {**_observations("connected")[0], "summary": f"최신 recovery point가 구성된 RPO 26시간 이내입니다. ({calls[0]}회째 확인)"},
            _observations("unconnected")[1],
        ]
    if state == "unconnected":
        return [
            {"source": "AWS Backup", "target": "AWS account", "reference": "backup:ListProtectedResources",
             "observed_at": "2026-10-03T05:15:00Z", "judgment": "inconclusive",
             "summary": "CONTINUITY_EXPECTED_ASSETS 설정이 없습니다.", "connection_state": "unconnected"},
            {"source": "Azure Backup", "target": "Azure vault", "reference": "Microsoft.RecoveryServices/vaults/backupProtectedItems",
             "observed_at": "2026-10-03T05:15:00Z", "judgment": "inconclusive",
             "summary": "CONTINUITY_EXPECTED_AZURE_ASSETS 설정이 없습니다.", "connection_state": "unconnected"},
        ]
    return [
        {"source": "AWS Backup", "target": "arn:aws:rds:ap-northeast-2:000000000000:db:fixture", "reference": "aws-backup:fixture",
         "observed_at": "2026-10-03T21:15:00Z", "judgment": "passed",
         "summary": "최신 recovery point가 구성된 RPO 26시간 이내입니다.", "connection_state": "connected"},
        {"source": "Azure Backup", "target": "fixture-share", "reference": "azure-backup:fixture-share",
         "observed_at": "2026-10-03T21:15:00Z", "judgment": "passed",
         "summary": "최신 backup/recovery point가 구성된 RPO 26시간 이내입니다.", "connection_state": "connected"},
    ]


@unittest.skipUnless(ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class SetupRetryRepositoryTest(unittest.TestCase):
    def setUp(self):
        if conninfo_to_dict(ADMIN_DSN).get("host") not in {"127.0.0.1", "localhost", "::1"}:
            self.skipTest("Only loopback PostgreSQL is supported")
        self.name = "gapzero_setup_retry_test_" + uuid.uuid4().hex
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.name)))
        self.addCleanup(self.drop_database)
        self.dsn = make_conninfo(ADMIN_DSN, dbname=self.name)
        with self.connection() as db:
            for path in sorted((ROOT / "database/migrations").glob("*.sql")):
                db.execute(path.read_text(encoding="utf-8"))
            db.execute("INSERT INTO iam.users(id,email,display_name) VALUES (%s,'continuity@example.test','Continuity owner')", (ACTOR,))
            db.execute("INSERT INTO grc.instances(id,instance_type,name) VALUES (%s,'system','Continuity scope')", (INSTANCE,))
            db.execute("""INSERT INTO grc.instance_controls(id,instance_id,common_control_id,owner_id,frequency,created_at)
                          SELECT %s,%s,id,%s,'daily',%s FROM catalog.common_controls WHERE control_key='CON-C-01'""",
                       (CONTROL, INSTANCE, ACTOR, CYCLE - timedelta(days=2)))
        self.objects: dict[str, bytes] = {}
        self.state = "unconnected"
        self.calls = [0]
        reads = patch.object(snapshots.storage, "get_bytes", side_effect=self.get_bytes)
        self.reads = reads.start()
        self.addCleanup(reads.stop)
        for patcher in (
            patch.object(snapshots.storage, "put_bytes", side_effect=self.put_bytes),
            patch.dict(live.COLLECTORS, {"CON-C-01": (lambda: _observations(self.state, self.calls),)}),
            patch.object(live, "collect_for_instance", return_value=[]),
            patch.object(live, "instance_collection_mode", return_value=None),
            patch.object(live, "instance_collector_targets", return_value=set()),
            patch.object(live, "all_active_instance_collector_controls", return_value=set()),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def put_bytes(self, key, body, _digest, _media):
        self.objects[key] = body
        return "fixture-version"

    def get_bytes(self, key, version_id=None):
        return self.objects[key]

    def connection(self):
        return psycopg.connect(self.dsn, row_factory=dict_row)

    def drop_database(self):
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(self.name)))

    def run_worker(self, at):
        with self.connection() as db:
            created = [item for item in snapshots.run_due_snapshots(db, collected_at=at) if item.get("instance_control_id") == CONTROL]
            db.commit()
        self.assertFalse([item for item in created if "error" in item], created)
        return created

    def snapshot_rows(self):
        with self.connection() as db:
            return db.execute(
                """SELECT snapshot.collected_at, run.status, version.metadata->>'collection_trigger' AS trigger,
                          version.metadata->>'unconnected_observation_count' AS unconnected
                   FROM testing.live_verification_snapshots AS snapshot
                   JOIN testing.test_runs AS run ON run.id = snapshot.test_run_id
                   JOIN evidence.evidence_versions AS version ON version.id = snapshot.evidence_version_id
                   WHERE snapshot.instance_control_id = %s ORDER BY snapshot.collected_at""",
                (CONTROL,),
            ).fetchall()

    def test_settings_added_after_the_daily_run_are_picked_up_by_the_next_worker_run(self):
        initial = self.run_worker(CYCLE)
        self.assertEqual([item["judgment"] for item in initial], ["inconclusive"])

        # Still unconfigured: re-checked, but no duplicate evidence is written.
        self.assertEqual(self.run_worker(CYCLE + timedelta(hours=1)), [])

        # The operator adds the connector settings.
        self.state = "connected"
        retry_at = datetime(2026, 10, 3, 21, 15, tzinfo=timezone.utc)
        retried = self.run_worker(retry_at)
        self.assertEqual([item["judgment"] for item in retried], ["passed"])
        self.assertEqual(retried[0]["next_test_at"], "2026-10-04T21:15:00Z")
        with self.connection() as db:
            observations, state = service.latest_live_observations(db, CONTROL)
            self.assertEqual(state, "available")
            self.assertEqual({item["judgment"] for item in observations}, {"passed"})
            self.assertEqual(snapshots._latest_completed_at(db, CONTROL), retry_at)

        # A passed snapshot is never re-read or re-collected before its cycle.
        reads = self.reads.call_count
        self.assertEqual(self.run_worker(retry_at + timedelta(minutes=15)), [])
        self.assertEqual(self.reads.call_count, reads)
        self.assertEqual(self.run_worker(CYCLE + timedelta(days=1)), [])

        scheduled = self.run_worker(retry_at + timedelta(days=1))
        self.assertEqual([item["judgment"] for item in scheduled], ["passed"])
        self.assertEqual(
            [(row["status"], row["trigger"]) for row in self.snapshot_rows()],
            [("inconclusive", "initial"), ("passed", "setup_retry"), ("passed", "scheduled")],
        )

    def test_a_half_configured_control_waits_without_duplicate_evidence(self):
        self.state = "half"
        self.assertEqual([item["judgment"] for item in self.run_worker(CYCLE)], ["inconclusive"])
        for hours in (1, 2, 3):
            self.assertEqual(self.run_worker(CYCLE + timedelta(hours=hours)), [])
        self.assertEqual(self.calls[0], 4)

        self.state = "connected"
        self.assertEqual([item["judgment"] for item in self.run_worker(CYCLE + timedelta(hours=4))], ["passed"])
        self.assertEqual(
            [(row["trigger"], row["unconnected"]) for row in self.snapshot_rows()],
            [("initial", "1"), ("setup_retry", "0")],
        )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
