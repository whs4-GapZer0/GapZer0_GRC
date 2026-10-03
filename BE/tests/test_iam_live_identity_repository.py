"""PostgreSQL regression checks for the published IAM live-identity contract."""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import unittest
import uuid

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row


ADMIN_DSN = os.environ.get("FRAMEWORK_TEST_ADMIN_DSN")
ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "database" / "migrations" / "0031_reconcile_iam_live_identity_definitions.sql"
ACTOR = "010002800001"
INSTANCE = "030002800001"
NOW = datetime(2026, 10, 3, 3, tzinfo=timezone.utc)


@unittest.skipUnless(ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class IamLiveIdentityRepositoryTest(unittest.TestCase):
    def setUp(self) -> None:
        if conninfo_to_dict(ADMIN_DSN).get("host") not in {"127.0.0.1", "localhost", "::1"}:
            self.skipTest("Only loopback PostgreSQL is supported")
        self.name = "gapzero_iam_live_identity_test_" + uuid.uuid4().hex
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.name)))
        self.addCleanup(self.drop_database)
        self.dsn = make_conninfo(ADMIN_DSN, dbname=self.name)
        with self.connection() as db:
            for path in sorted((ROOT / "database/migrations").glob("*.sql")):
                db.execute(path.read_text(encoding="utf-8"))
            db.execute("INSERT INTO iam.users(id,email,display_name) VALUES (%s,'iam-live-identity@example.test','IAM reviewer')", (ACTOR,))
            db.execute("INSERT INTO grc.instances(id,instance_type,name) VALUES (%s,'system','IAM scope')", (INSTANCE,))

    def connection(self):
        return psycopg.connect(self.dsn, row_factory=dict_row)

    def drop_database(self) -> None:
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(self.name)))

    def test_migration_is_idempotent_and_replaces_executed_legacy_revisions(self) -> None:
        expected_methods = {
            "IAM-C-01": "Entra ID·AWS IAM·GitHub 계정 일일 대조",
            "IAM-E-01": "Entra ID 신원·자격증명 연결 일일 점검",
        }
        with self.connection() as db:
            before = db.execute("SELECT count(*) AS total FROM testing.test_definition_revisions").fetchone()["total"]
            legacy_revisions: dict[str, int] = {}
            for index, control_key in enumerate(expected_methods, start=1):
                definition = db.execute(
                    """
                    SELECT definition.id, revision.id AS revision_id
                    FROM testing.test_definitions AS definition
                    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
                    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
                    WHERE definition.status = 'active' AND control.control_key = %s
                    ORDER BY revision.revision_no DESC, revision.id DESC
                    LIMIT 1
                    """,
                    (control_key,),
                ).fetchone()
                self.assertIsNotNone(definition)
                control_id = f"09000280000{index}"
                run_id = f"16000280000{index}"
                db.execute(
                    """
                    INSERT INTO grc.instance_controls(id,instance_id,common_control_id,owner_id)
                    SELECT %s,%s,common_control_id,%s FROM testing.test_definitions WHERE id=%s
                    """,
                    (control_id, INSTANCE, ACTOR, definition["id"]),
                )
                db.execute(
                    """
                    UPDATE testing.test_definition_revisions
                    SET description='retired contract', method='retired connector', sample='retired sample',
                        pass_criteria='retired criteria', collection_mode='manual_upload'
                    WHERE id=%s
                    """,
                    (definition["revision_id"],),
                )
                db.execute(
                    """
                    INSERT INTO testing.test_runs(id,instance_control_id,test_definition_revision_id,executed_by,status,completed_at)
                    VALUES (%s,%s,%s,%s,'passed',%s)
                    """,
                    (run_id, control_id, definition["revision_id"], ACTOR, NOW),
                )
                legacy_revisions[control_key] = definition["revision_id"]

            migration = MIGRATION.read_text(encoding="utf-8")
            db.execute(migration)
            db.execute(migration)

            self.assertEqual(
                db.execute("SELECT count(*) AS total FROM testing.test_definition_revisions").fetchone()["total"],
                before + len(expected_methods),
            )
            for control_key, expected_method in expected_methods.items():
                old = db.execute(
                    "SELECT description,method,collection_mode FROM testing.test_definition_revisions WHERE id=%s",
                    (legacy_revisions[control_key],),
                ).fetchone()
                self.assertEqual(old, {
                    "description": "retired contract",
                    "method": "retired connector",
                    "collection_mode": "manual_upload",
                })
                latest = db.execute(
                    """
                    SELECT revision.id,revision.method,revision.collection_mode
                    FROM testing.test_definitions AS definition
                    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
                    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
                    WHERE definition.status = 'active' AND control.control_key = %s
                    ORDER BY revision.revision_no DESC, revision.id DESC
                    LIMIT 1
                    """,
                    (control_key,),
                ).fetchone()
                self.assertNotEqual(latest["id"], legacy_revisions[control_key])
                self.assertEqual(latest["method"], expected_method)
                self.assertEqual(latest["collection_mode"], "automated_collection")
