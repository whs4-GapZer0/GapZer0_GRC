"""Disposable loopback-only PostgreSQL; uses the repository's entire migration chain."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import unittest
from uuid import uuid4

from gapzero.errors import ApiProblem
from gapzero.ai_assist.config import Settings
from gapzero.ai_assist.repository import PostgresAIReader
from gapzero.ai_assist.usage import PostgresUsageStore
from auth import AuthenticatedActor
from integration_auth import resolve_principal
import test_framework_repository as pg
from test_ai_assist import CONFIG, FakeProvider
from ai_assist_check import schema_check


@unittest.skipUnless(pg.ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class AIPostgresTest(unittest.TestCase):
    def setUp(self):
        self.fixture = pg.PostgresCatalogTest(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        self.instance = self.fixture.instance()
        self.control, _ = self.fixture.failure(self.instance)
        self.provider = FakeProvider()
        self.reader = PostgresAIReader(self.fixture.factory)
        self.usage = PostgresUsageStore(self.fixture.factory)
        self.principal = {"actor_id": pg.ACTOR, "roles": [], "instance_ids": [self.instance["id"]], "instance_roles": {}}
        self.fixture.app.config.update(**CONFIG, AI_READER=self.reader, AI_USAGE_STORE=self.usage,
                                       AI_PROVIDER_ADAPTER=self.provider, PRINCIPAL_RESOLVER=lambda _: self.principal)
    def post(self, path, key=None):
        return self.fixture.client.post("/api/v1" + path, headers={"Origin": "https://gapzero.test", "Idempotency-Key": key or str(uuid4())})
    def business_rows(self):
        with self.fixture.factory() as db:
            return [db.execute("SELECT row_to_json(t) FROM " + table + " t ORDER BY id").fetchall()
                    for table in ("grc.instance_controls", "evidence.evidence_versions", "testing.test_runs", "workflow.issues", "audit.audit_events")]
    def member_clients(self):
        # Use real session -> DB identity resolution, including a roleless reader.
        self.fixture.app.config["PRINCIPAL_RESOLVER"] = resolve_principal
        clients = []
        for email in ("admin@example.test", "reviewer@example.test"):
            client = self.fixture.app.test_client()
            with client.session_transaction() as session:
                session["actor"] = AuthenticatedActor("test-" + email, email, "Member").as_session_value()
            clients.append(client)
        return clients
    def member_post(self, client, key, path=None):
        return client.post("/api/v1" + (path or "/instance-controls/" + self.control + "/ai-summary"),
                           headers={"Origin": "https://gapzero.test", "Idempotency-Key": key})
    def test_real_sessions_have_independent_keys_and_user_limits(self):
        admin, reader = self.member_clients()
        self.fixture.app.config["AI_USER_DAILY_LIMIT"] = 1
        key = str(uuid4())
        for client in (admin, reader):
            response = self.member_post(client, key)
            self.assertEqual(response.status_code, 200, response.json)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(self.member_post(client, key).status_code, 409)
            self.assertEqual(self.member_post(client, str(uuid4())).status_code, 429)
        self.assertEqual(len(self.provider.calls), 2)
        with self.fixture.factory() as db:
            actors = db.execute("SELECT actor_id,count(*) FROM ai_assist.requests GROUP BY actor_id").fetchall()
        self.assertEqual(dict(actors), {pg.ACTOR: 1, pg.REVIEWER: 1})
        with self.fixture.factory() as db:
            db.execute("UPDATE iam.users SET status='inactive' WHERE id=%s", (pg.REVIEWER,))
        self.assertEqual(self.member_post(reader, str(uuid4())).status_code, 429)
        self.assertEqual(len(self.provider.calls), 2)
    def test_global_limit_is_shared_between_real_users(self):
        admin, reader = self.member_clients()
        self.fixture.app.config["AI_GLOBAL_DAILY_LIMIT"] = 1
        self.assertEqual(self.member_post(admin, str(uuid4())).status_code, 200)
        response = self.member_post(reader, str(uuid4()), "/instances/" + self.instance["id"] + "/ai-briefing")
        self.assertEqual(response.status_code, 429, response.json)
        self.assertEqual(len(self.provider.calls), 1)
    def test_separate_workers_share_target_lock(self):
        settings = Settings.load(CONFIG)
        stores = [PostgresUsageStore(self.fixture.factory), PostgresUsageStore(self.fixture.factory)]
        def reserve(index):
            try:
                stores[index].reserve((pg.ACTOR, pg.REVIEWER)[index], str(uuid4()), "control", self.control, settings)
                return 200
            except ApiProblem as error:
                return error.status
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(reserve, range(2)))
        self.assertEqual(sorted(statuses), [200, 429])
        self.assertEqual(self.provider.calls, [])
    def test_disabled_feature_needs_no_usage_migration_and_writes_nothing(self):
        before = self.business_rows()
        self.fixture.app.config["AI_ENABLED"] = False
        with self.fixture.factory() as db:
            db.execute("ALTER TABLE ai_assist.requests RENAME TO unavailable_requests")
        response = self.post("/instance-controls/" + self.control + "/ai-summary")
        self.assertEqual(response.status_code, 503, response.json)
        self.assertEqual(self.provider.calls, [])
        self.assertEqual(before, self.business_rows())
    def test_missing_usage_migration_stops_before_provider_call(self):
        with self.fixture.factory() as db:
            db.execute("ALTER TABLE ai_assist.requests RENAME TO unavailable_requests")
        response = self.post("/instance-controls/" + self.control + "/ai-summary")
        self.assertEqual(response.status_code, 503, response.json)
        self.assertEqual(self.provider.calls, [])
    def test_both_real_snapshots_schema_and_no_business_writes(self):
        before = self.business_rows()
        for path in ("/instance-controls/" + self.control + "/ai-summary", "/instances/" + self.instance["id"] + "/ai-briefing"):
            response = self.post(path)
            self.assertEqual(response.status_code, 200, response.json)
            pg.validate_schema(response.json, "AIAssistResult")
            self.assertEqual(response.json["status"], "complete", response.json)
            self.assertEqual(response.json["unavailable_sources"], [])
        self.assertEqual(before, self.business_rows())
        self.assertEqual(len(self.provider.calls), 2)
    def test_scope_not_found_and_empty_instance_without_model(self):
        empty = self.fixture.instance()
        response = self.post("/instances/" + empty["id"] + "/ai-briefing")
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json["status"], "insufficient_data")
        self.assertEqual(self.provider.calls, [])
        self.assertEqual(self.post("/instance-controls/999999999999/ai-summary").status_code, 404)
    def test_missing_source_rolls_back_savepoint_and_keeps_available_records(self):
        with self.fixture.factory() as db: db.execute("ALTER TABLE workflow.control_events RENAME TO unavailable_events")
        response = self.post("/instance-controls/" + self.control + "/ai-summary")
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json["status"], "partial")
        self.assertEqual(response.json["unavailable_sources"], ["history"])
        self.assertEqual(response.json["facts"]["verification"]["count"], 1)
    def test_snapshot_does_not_use_a_different_usable_version(self):
        with self.fixture.factory() as db:
            db.execute("UPDATE evidence.evidence_versions SET valid_until=current_date-1 WHERE id='120000000000'")
            db.execute("""INSERT INTO evidence.evidence_versions(id,evidence_asset_id,version_no,storage_reference,content_status)
                VALUES ('120000000001','110000000000',2,'test/new','available')""")
            db.execute("INSERT INTO evidence.evidence_version_reviews(evidence_version_id,reviewer_id,decision) VALUES ('120000000001',%s,'accepted')", (pg.REVIEWER,))
            db.execute("UPDATE evidence.control_evidence_links SET unlinked_at=now(),unlinked_by=%s", (pg.ACTOR,))
            db.execute("""INSERT INTO evidence.control_evidence_links(id,instance_control_id,evidence_asset_id,link_mode,snapshot_version_id,linked_by)
                VALUES ('140000000001',%s,'110000000000','snapshot','120000000000',%s)""", (self.control, pg.ACTOR))
        data = self.reader.read("control", self.control, self.principal)
        row = data["sources"]["evidence"]["records"][0]
        self.assertEqual(row["version_id"], "120000000000"); self.assertFalse(row["usable"])
    def test_shared_atomic_reservation_allows_one_concurrent_request(self):
        settings = Settings.load(CONFIG)
        def reserve(_):
            try:
                self.usage.reserve(pg.ACTOR, str(uuid4()), "control", self.control, settings)
                return 200
            except ApiProblem as error: return error.status
        with ThreadPoolExecutor(max_workers=2) as pool: statuses = list(pool.map(reserve, range(2)))
        self.assertEqual(sorted(statuses), [200, 429])

    def test_cache_write_budget_is_atomic_between_workers_and_survives_new_store(self):
        settings = Settings.load({**CONFIG, "AI_DAILY_BUDGET_USD": "0.005"})
        stores = [PostgresUsageStore(self.fixture.factory), PostgresUsageStore(self.fixture.factory)]
        keys = [str(uuid4()), str(uuid4())]
        def reserve(index):
            try:
                stores[index].reserve((pg.ACTOR, pg.REVIEWER)[index], keys[index],
                                      ("control", "instance")[index], (self.control, self.instance["id"])[index], settings)
                return 200
            except ApiProblem as error:
                return error.status
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(reserve, range(2))), [200, 429])
        with self.fixture.factory() as db:
            actor, key, cost = db.execute("SELECT actor_id,request_key,reserved_micro_usd FROM ai_assist.requests").fetchone()
        self.assertEqual(cost, 3600)
        stores[0].finish(actor, str(key), "failed")
        with self.assertRaises(ApiProblem) as error:
            PostgresUsageStore(self.fixture.factory).reserve(pg.ACTOR, str(uuid4()), "control", self.control, settings)
        self.assertEqual(error.exception.code, "AI_DAILY_LIMIT")
        self.assertEqual(self.provider.calls, [])

    def test_operator_schema_check_is_read_only_and_detects_missing_usage_table(self):
        before = self.business_rows()
        self.assertTrue(schema_check(self.fixture.factory)["schema_ready"])
        self.assertEqual(before, self.business_rows())
        with self.fixture.factory() as db:
            db.execute("ALTER TABLE ai_assist.requests RENAME TO unavailable_requests")
        result = schema_check(self.fixture.factory)
        self.assertFalse(result["schema_ready"])
        self.assertEqual(result["missing_tables"], ["ai_assist.requests"])
    def test_duplicate_and_failed_reservations_remain_charged(self):
        settings = Settings.load({**CONFIG, "AI_USER_DAILY_LIMIT": 1})
        key = str(uuid4()); self.usage.reserve(pg.ACTOR, key, "control", self.control, settings)
        self.usage.finish(pg.ACTOR, key, "failed")
        with self.assertRaises(ApiProblem) as error: self.usage.reserve(pg.ACTOR, key, "control", self.control, settings)
        self.assertEqual(error.exception.status, 409)
        with self.assertRaises(ApiProblem) as error: self.usage.reserve(pg.ACTOR, str(uuid4()), "control", self.control, settings)
        self.assertEqual(error.exception.status, 429)
        with self.fixture.factory() as db:
            state, cost = db.execute("SELECT state,reserved_micro_usd FROM ai_assist.requests").fetchone()
            self.assertEqual(state, "failed"); self.assertGreater(cost, 0)


if __name__ == "__main__": unittest.main()
