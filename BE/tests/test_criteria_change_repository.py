"""Real PostgreSQL check: a snapshot taken under old criteria is re-collected.

The 2026-10-06 detection evaluation read IEM-C-07 as "passed" although the
deployed collector failed the organization trail's missing management events:
the stored result was collected before the CloudTrail check was deployed and
the monthly cycle had not come round.  This walks the worker through that
sequence on the real migration chain.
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
ACTOR = "010002920001"
INSTANCE = "030002920001"
CONTROL = "090002920001"
DEPLOYED_BEFORE = datetime(2026, 10, 5, 23, 0, tzinfo=timezone.utc)


def _trail(judgment: str) -> list[dict[str, str]]:
    summary = {
        "passed": "organization-trail이 기록 중입니다.",
        "failed": "organization-trail이 Management events를 기록하지 않습니다.",
    }[judgment]
    trail = {
        "source": "AWS CloudTrail", "target": "organization-trail", "reference": "cloudtrail:GetEventSelectors",
        "observed_at": "2026-10-06T00:00:00Z", "judgment": judgment, "summary": summary,
        "connection_state": "connected",
    }
    # The freshness rows IEM-C-07 also declares (the source contract).
    fresh = [
        {**trail, "source": source, "target": target, "reference": reference, "judgment": "passed", "summary": "최근 기록이 있습니다."}
        for source, target, reference in (
            ("Microsoft Graph sign-ins", "Entra ID", "/auditLogs/signIns"),
            ("Wazuh indexer alerts", "Wazuh", "wazuh-alerts-*/_search"),
        )
    ]
    return [trail, *fresh]


@unittest.skipUnless(ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class CriteriaChangeRepositoryTest(unittest.TestCase):
    def setUp(self):
        if conninfo_to_dict(ADMIN_DSN).get("host") not in {"127.0.0.1", "localhost", "::1"}:
            self.skipTest("Only loopback PostgreSQL is supported")
        self.name = "gapzero_criteria_change_test_" + uuid.uuid4().hex
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.name)))
        self.addCleanup(self.drop_database)
        self.dsn = make_conninfo(ADMIN_DSN, dbname=self.name)
        with self.connection() as db:
            for path in sorted((ROOT / "database/migrations").glob("*.sql")):
                db.execute(path.read_text(encoding="utf-8"))
            db.execute("INSERT INTO iam.users(id,email,display_name) VALUES (%s,'events@example.test','Event owner')", (ACTOR,))
            db.execute("INSERT INTO grc.instances(id,instance_type,name) VALUES (%s,'system','Event scope')", (INSTANCE,))
            db.execute("""INSERT INTO grc.instance_controls(id,instance_id,common_control_id,owner_id,frequency,created_at)
                          SELECT %s,%s,id,%s,'monthly',%s FROM catalog.common_controls WHERE control_key='IEM-C-07'""",
                       (CONTROL, INSTANCE, ACTOR, DEPLOYED_BEFORE - timedelta(days=30)))
        self.objects: dict[str, bytes] = {}
        self.outcome = "passed"
        self.calls = 0
        for patcher in (
            patch.object(snapshots.storage, "put_bytes", side_effect=self.put_bytes),
            patch.object(snapshots.storage, "get_bytes", side_effect=lambda key, version_id=None: self.objects[key]),
            patch.dict(live.COLLECTORS, {"IEM-C-07": (self.collect,)}),
            patch.object(live, "collect_for_instance", return_value=[]),
            patch.object(live, "instance_collection_mode", return_value=None),
            patch.object(live, "instance_collector_targets", return_value=set()),
            patch.object(live, "all_active_instance_collector_controls", return_value=set()),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def collect(self):
        self.calls += 1
        return _trail(self.outcome)

    def put_bytes(self, key, body, _digest, _media):
        self.objects[key] = body
        return "fixture-version"

    def connection(self):
        return psycopg.connect(self.dsn, row_factory=dict_row)

    def drop_database(self):
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(self.name)))

    def run_worker(self, at):
        # Like live_verification_snapshot_worker: regular cycles, then the
        # criteria re-collection in its own transaction.
        created = []
        for phase in (snapshots.run_due_snapshots, snapshots.run_criteria_recollections):
            with self.connection() as db:
                created += [item for item in phase(db, collected_at=at) if item.get("instance_control_id") == CONTROL]
                db.commit()
        self.assertFalse([item for item in created if "error" in item], created)
        return created

    def basis(self):
        with self.connection() as db:
            return snapshots.live_observation_basis(db, CONTROL, "IEM-C-07")

    def rows(self):
        with self.connection() as db:
            return db.execute(
                """SELECT run.status, version.metadata->>'collection_trigger' AS trigger,
                          version.metadata->>'judgment_basis' AS basis
                   FROM testing.live_verification_snapshots AS snapshot
                   JOIN testing.test_runs AS run ON run.id = snapshot.test_run_id
                   JOIN evidence.evidence_versions AS version ON version.id = snapshot.evidence_version_id
                   WHERE snapshot.instance_control_id = %s ORDER BY snapshot.collected_at""",
                (CONTROL,),
            ).fetchall()

    def test_a_pre_deploy_pass_is_re_judged_by_the_next_worker_run(self):
        # Before the deploy: the release that recorded no judgment basis.
        with patch.object(live, "judgment_basis", return_value=None):
            self.assertEqual([item["judgment"] for item in self.run_worker(DEPLOYED_BEFORE)], ["passed"])
        self.assertEqual(self.basis(), "outdated")

        # After the deploy the collector fails the trail.  The monthly cycle
        # is weeks away, yet the next run re-judges the stored "passed".
        self.outcome = "failed"
        recollect_at = DEPLOYED_BEFORE + timedelta(hours=1)
        recollected = self.run_worker(recollect_at)
        self.assertEqual([item["judgment"] for item in recollected], ["failed"])
        self.assertEqual(recollected[0]["next_test_at"], "2026-11-06T00:00:00Z")
        self.assertEqual(self.basis(), "current")
        with self.connection() as db:
            observations, state = service.latest_live_observations(db, CONTROL)
            self.assertEqual(state, "available")
            self.assertEqual(snapshots.judgment_for(observations), "failed")
            self.assertEqual(snapshots._latest_completed_at(db, CONTROL), recollect_at)

        # Current criteria: later runs leave the control to its cycle.
        calls = self.calls
        self.assertEqual(self.run_worker(recollect_at + timedelta(minutes=15)), [])
        self.assertEqual(self.calls, calls)
        self.assertEqual(
            [(row["status"], row["trigger"], bool(row["basis"])) for row in self.rows()],
            [("passed", "initial", False), ("failed", "criteria_change", True)],
        )

    def test_a_logic_revision_re_collects_even_when_the_outcome_is_unchanged(self):
        self.run_worker(DEPLOYED_BEFORE)
        self.assertEqual(self.basis(), "current")
        self.assertEqual(self.run_worker(DEPLOYED_BEFORE + timedelta(minutes=15)), [])

        revised = live.ControlProfile(**{**live.CONTROL_PROFILES["IEM-C-07"].__dict__, "revision": "2026-10-07"})
        with patch.dict(live.CONTROL_PROFILES, {"IEM-C-07": revised}):
            self.assertEqual(self.basis(), "outdated")
            self.assertEqual([item["judgment"] for item in self.run_worker(DEPLOYED_BEFORE + timedelta(minutes=30))], ["passed"])
            self.assertEqual(self.basis(), "current")
        self.assertEqual([row["trigger"] for row in self.rows()], ["initial", "criteria_change"])

    def test_an_unscheduled_control_is_left_to_its_next_manual_save(self):
        with self.connection() as db:
            db.execute("UPDATE grc.instance_controls SET frequency = 'ad_hoc' WHERE id = %s", (CONTROL,))
            control = snapshots.ScheduledControl(**db.execute(
                """SELECT control.id, control.instance_id, control.common_control_id, common.control_key, common.title,
                          'daily' AS frequency, control.created_at
                   FROM grc.instance_controls AS control JOIN catalog.common_controls AS common ON common.id = control.common_control_id
                   WHERE control.id = %s""", (CONTROL,)).fetchone())
            with patch.object(live, "judgment_basis", return_value=None):
                snapshots.materialize_initial_snapshot_if_missing(db, control, collected_at=DEPLOYED_BEFORE)
            db.commit()
        calls = self.calls
        self.assertEqual(self.run_worker(DEPLOYED_BEFORE + timedelta(hours=1)), [])
        self.assertEqual((self.calls, self.basis()), (calls, "outdated"))

    def test_a_snapshot_newer_than_the_run_is_not_overtaken(self):
        with patch.object(live, "judgment_basis", return_value=None):
            self.run_worker(DEPLOYED_BEFORE + timedelta(hours=2))
        # A backfill run dated before that snapshot writes nothing.
        self.assertEqual(self.run_worker(DEPLOYED_BEFORE + timedelta(hours=1)), [])
        self.assertEqual(self.basis(), "outdated")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
