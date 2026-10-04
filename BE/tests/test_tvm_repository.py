"""Real PostgreSQL checks for automated TVM revisions and pinned source Evidence Versions."""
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

from gapzero.verification import service, snapshots
from gapzero.verification.connectors import google_sheets as sheets


ADMIN_DSN = os.environ.get("FRAMEWORK_TEST_ADMIN_DSN")
ROOT = Path(__file__).resolve().parents[2]
ACTOR = "010002900001"
INSTANCE = "030002900001"
CONTROL = "090002900001"
SOURCE = "120002900001"
NOW = datetime(2026, 10, 3, 3, tzinfo=timezone.utc)


@unittest.skipUnless(ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class TVMRepositoryTest(unittest.TestCase):
    def setUp(self):
        if conninfo_to_dict(ADMIN_DSN).get("host") not in {"127.0.0.1", "localhost", "::1"}:
            self.skipTest("Only loopback PostgreSQL is supported")
        self.name = "gapzero_tvm_test_" + uuid.uuid4().hex
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.name)))
        self.addCleanup(self.drop_database)
        self.dsn = make_conninfo(ADMIN_DSN, dbname=self.name)
        with self.connection() as db:
            for path in sorted((ROOT / "database/migrations").glob("*.sql")):
                db.execute(path.read_text(encoding="utf-8"))
            db.execute("INSERT INTO iam.users(id,email,display_name) VALUES (%s,'tvm@example.test','TVM reviewer')", (ACTOR,))
            db.execute("INSERT INTO grc.instances(id,instance_type,name) VALUES (%s,'system','TVM scope')", (INSTANCE,))
            db.execute("""INSERT INTO grc.instance_controls(id,instance_id,common_control_id,owner_id)
                          SELECT %s,%s,id,%s FROM catalog.common_controls WHERE control_key='TVM-C-06'""", (CONTROL, INSTANCE, ACTOR))
            db.execute("""INSERT INTO evidence.evidence_assets
                          (id,asset_key,owner_instance_id,owner_id,title,source_type,classification)
                          VALUES ('110002900001','TVM-SOURCE',%s,%s,'TVM original','connector','internal')""", (INSTANCE, ACTOR))
            db.execute("""INSERT INTO evidence.evidence_versions
                          (id,evidence_asset_id,version_no,storage_reference,sha256,content_status)
                          VALUES (%s,'110002900001',1,'fixture-source',%s,'available')""", (SOURCE, "sha256:" + "a" * 64))

    def connection(self):
        return psycopg.connect(self.dsn, row_factory=dict_row)

    def drop_database(self):
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(self.name)))

    def snapshot(self, db, judgment="passed", at=NOW):
        control = snapshots.ScheduledControl(id=CONTROL, instance_id=INSTANCE, common_control_id="080000000117",
                                             control_key="TVM-C-06", title="TVM", frequency="daily", created_at=NOW)
        with patch.object(snapshots.storage, "put_bytes", return_value="fixture-version"):
            return snapshots._materialize(db, control, collected_at=at, scheduled_for=at, trigger="initial",
                                          requested_by=ACTOR, collect=lambda key: [],
                                          instance_collect=lambda key, instance: [sheets.observation("TVM", "source", judgment, "fixture")],
                                          instance_mode=lambda key, instance: "automated_collection",
                                          source_evidence_versions={("TVM-C-06", INSTANCE): (SOURCE,)})

    def test_passing_snapshot_passes_without_manual_review_and_pins_sources(self):
        with self.connection() as db:
            receipt = self.snapshot(db)
            self.assertEqual(receipt["judgment"], "passed")
            selected = service.control(db, CONTROL, {INSTANCE})
            self.assertEqual(selected["collection_mode"], "automated_collection")
            self.assertEqual(selected["manual_checklist"], [])
            source = db.execute("SELECT evidence_version_id FROM testing.test_run_evidence WHERE test_run_id=%s AND purpose='source_document'",
                                (receipt["test_run_id"],)).fetchone()
            self.assertEqual(source["evidence_version_id"], SOURCE)
            run = db.execute("SELECT status, finding_summary FROM testing.test_runs WHERE id=%s", (receipt["test_run_id"],)).fetchone()
            self.assertEqual(run["status"], "passed")
            self.assertNotIn("수동 검토", run["finding_summary"])

    def test_later_failed_snapshot_is_the_latest_judgment(self):
        with self.connection() as db:
            self.snapshot(db)
            latest = self.snapshot(db, "failed", NOW + timedelta(seconds=1))
            self.assertEqual(latest["judgment"], "failed")

    def test_migration_is_idempotent_and_preserves_an_executed_hybrid_revision(self):
        migration = (ROOT / "database/migrations/0038_publish_tvm_automated_without_checklist.sql").read_text(encoding="utf-8")
        with self.connection() as db:
            before = db.execute("SELECT count(*) AS total FROM testing.test_definition_revisions").fetchone()["total"]
            db.execute(migration)
            db.execute(migration)
            self.assertEqual(db.execute("SELECT count(*) AS total FROM testing.test_definition_revisions").fetchone()["total"], before)
            selected = service.control(db, CONTROL, {INSTANCE})
            revision = selected["test_definition_revision_id"]
            # Model the previously published hybrid contract with a historical run.
            db.execute("""UPDATE testing.test_definition_revisions
                          SET description='historical hybrid contract', collection_mode='hybrid_collection',
                              manual_checklist='[{"question_id":"Q1","perspective":"Design","question":"Review"}]'::jsonb
                          WHERE id=%s""", (revision,))
            db.execute("""INSERT INTO testing.test_runs(id,instance_control_id,test_definition_revision_id,executed_by,status,completed_at)
                          VALUES ('160002900001',%s,%s,%s,'inconclusive',%s)""", (CONTROL, revision, ACTOR, NOW))
            db.execute(migration)
            old = db.execute("SELECT description,collection_mode FROM testing.test_definition_revisions WHERE id=%s", (revision,)).fetchone()
            self.assertEqual(old, {"description": "historical hybrid contract", "collection_mode": "hybrid_collection"})
            latest = service.control(db, CONTROL, {INSTANCE})
            self.assertNotEqual(latest["test_definition_revision_id"], revision)
            self.assertEqual(latest["collection_mode"], "automated_collection")
            self.assertEqual(latest["manual_checklist"], [])
