"""Synthetic sandbox reuse, immutable fixture and activation boundaries."""
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

import psycopg
from psycopg import sql
import ai_assist_local as local
import test_framework_repository as pg


@unittest.skipUnless(pg.ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class AILocalPostgresTest(unittest.TestCase):
    def setUp(self):
        local.local_dsn(pg.ADMIN_DSN)
        self.name = "gapzero_ai_test_" + uuid4().hex
        self.addCleanup(self.drop_database)
        self.environment = patch.dict(os.environ, {"GAPZERO_AI_DAILY_BUDGET_USD": "0.005"})
        self.environment.start(); self.addCleanup(self.environment.stop)
        with patch.object(local, "DATABASE", self.name):
            self.factory = local.initialize(pg.ADMIN_DSN)
        self.instance, self.control = local.seed(self.factory)

    def drop_database(self):
        # Only the UUID-named database created by this test is ever removed.
        if not self.name.startswith("gapzero_ai_test_"):
            raise ValueError("Unexpected test database")
        with psycopg.connect(pg.ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(self.name)))

    def test_restart_keeps_same_fixture_and_reservations(self):
        app, _ = local.build_app(self.factory, self.instance, False)
        headers = {"Origin": "http://localhost:5173", "Idempotency-Key": str(uuid4())}
        response = app.test_client().post(f"/api/v1/instance-controls/{self.control}/ai-summary", headers=headers)
        self.assertEqual(response.status_code, 200, response.json)
        with patch.object(local, "DATABASE", self.name):
            reused = local.initialize(pg.ADMIN_DSN)
        self.assertEqual(local.seed(reused), (self.instance, self.control))
        second_app, _ = local.build_app(reused, self.instance, False)
        headers["Idempotency-Key"] = str(uuid4())
        response = second_app.test_client().post(f"/api/v1/instances/{self.instance}/ai-briefing", headers=headers)
        self.assertEqual(response.status_code, 429, response.json)
        with reused() as db:
            self.assertEqual(db.execute("SELECT count(*),sum(reserved_micro_usd) FROM ai_assist.requests").fetchone(), (1, 3600))
            self.assertEqual(db.execute("SELECT count(*) FROM grc.instances").fetchone()[0], 1)

    def test_existing_unmarked_db_is_refused(self):
        with self.factory() as db:
            db.execute("ALTER TABLE gapzero.ai_local_fixture RENAME TO missing_fixture_marker")
        with patch.object(local, "DATABASE", self.name), self.assertRaises(ValueError):
            local.initialize(pg.ADMIN_DSN)

    def test_browser_reads_work_and_operational_mutations_are_refused(self):
        app, _ = local.build_app(self.factory, self.instance, False)
        client = app.test_client()
        for path in ("/api/v1/instances", "/api/v1/frameworks", f"/api/v1/instance-controls/{self.control}"):
            response = client.get(path)
            self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(client.post("/api/v1/instances", json={"name": "Other", "type": "legal_entity"},
                                     headers={"Origin": "http://localhost:5173", "Idempotency-Key": str(uuid4())}).status_code, 403)
        self.assertEqual(client.post(f"/api/v1/instances/{self.instance}/ai-briefing",
                                     headers={"Origin": "https://remote.test", "Idempotency-Key": str(uuid4())}).status_code, 403)
        self.assertEqual(client.get("/api/v1/instances", environ_overrides={"REMOTE_ADDR": "203.0.113.1"}).status_code, 403)


if __name__ == "__main__":
    unittest.main()
