"""Disposable loopback-only PostgreSQL; uses the repository's entire migration chain."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import patch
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
        self.control, self.alert = self.fixture.failure(self.instance)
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

    def test_named_latest_test_and_indexed_sources_do_not_read_raw_evidence(self):
        with self.fixture.factory() as db:
            db.execute("UPDATE testing.test_definitions SET title='소프트웨어 패치 검증' WHERE id='100000000001'")
            db.execute("""INSERT INTO testing.live_verification_snapshots
                (test_run_id,instance_control_id,evidence_version_id,scheduled_for,collected_at,snapshot_sha256)
                VALUES ('200000000001',%s,'120000000000',now(),now(),%s)""", (self.control, "sha256:" + "0" * 64))
            db.execute("INSERT INTO testing.live_verification_snapshot_source_scans(test_run_id,status) VALUES ('200000000001','indexed')")
            for index in range(7):
                db.execute("""INSERT INTO testing.live_verification_snapshot_sources
                    (test_run_id,source,judgment,observation_count)
                    VALUES ('200000000001',%s,'passed',4)""", ("패치 검사 " + str(index),))
            db.execute("""INSERT INTO testing.live_verification_snapshot_sources
                (test_run_id,source,judgment,observation_count)
                VALUES ('200000000001','보안 업데이트 검사','failed',3)""")
        before = self.business_rows()
        with patch("gapzero.storage.get_bytes", side_effect=AssertionError("Raw objects must not be read")):
            response = self.post("/instance-controls/" + self.control + "/ai-summary")
        self.assertEqual(response.status_code, 200, response.json)
        pg.validate_schema(response.json, "AIAssistResult")
        sections = response.json["sections"]
        verification = " ".join(line["text"] for line in sections["verification"]["details"])
        self.assertIn("최신 완료 시험 ‘소프트웨어 패치 검증’: 실패", verification)
        self.assertIn("검증 소스 ‘패치 검사 0’ 외 6개 소스: 통과", verification)
        self.assertIn("검증 소스 ‘보안 업데이트 검사’: 실패", verification)
        self.assertNotIn("외 27", verification)  # observation_count is not source_count
        self.assertIn("재시험 증적", sections["evidence"]["details"][0]["text"])
        self.assertEqual(before, self.business_rows())
        self.assertNotIn("패치", str(self.provider.calls))

    def test_state_representatives_and_full_counts_survive_the_twenty_record_cap(self):
        with self.fixture.factory() as db:
            for index in range(25):
                asset, link = f"11999999{index:04}", f"14999999{index:04}"
                db.execute("""INSERT INTO evidence.evidence_assets
                    (id,asset_key,owner_instance_id,title,source_type,classification)
                    VALUES (%s,%s,%s,%s,'manual_upload','internal')""", (asset, asset, self.instance["id"], "검토 대기 자료 " + str(index)))
                db.execute("""INSERT INTO evidence.control_evidence_links
                    (id,instance_control_id,evidence_asset_id,link_mode,linked_by)
                    VALUES (%s,%s,%s,'rolling',%s)""", (link, self.control, asset, pg.ACTOR))
        data = self.reader.read("control", self.control, self.principal)
        self.assertEqual(data["unavailable_sources"], [])
        evidence = data["sources"]["evidence"]
        self.assertEqual(evidence["count"], 26)
        self.assertEqual(evidence["group_counts"], {"needs_review": 25, "usable": 1})
        self.assertEqual(len(evidence["records"]), 20)
        self.assertTrue(any(row["usable"] for row in evidence["records"]))
        response = self.post("/instance-controls/" + self.control + "/ai-summary")
        self.assertEqual(response.status_code, 200, response.json)
        text = " ".join(line["text"] for line in response.json["sections"]["evidence"]["details"])
        self.assertIn("외 24건", text)
        self.assertIn("‘재시험 증적’: 검토 승인", text)
        self.assertEqual(response.json["facts"]["evidence"]["count"], 26)
        self.assertNotIn("group_counts", str(self.provider.calls))

    def test_named_latest_test_and_indexed_sources_do_not_read_raw_evidence(self):
        with self.fixture.factory() as db:
            db.execute("UPDATE testing.test_definitions SET title='소프트웨어 패치 검증' WHERE id='100000000001'")
            db.execute("""INSERT INTO testing.live_verification_snapshots
                (test_run_id,instance_control_id,evidence_version_id,scheduled_for,collected_at,snapshot_sha256)
                VALUES ('200000000001',%s,'120000000000',now(),now(),%s)""", (self.control, "sha256:" + "0" * 64))
            db.execute("INSERT INTO testing.live_verification_snapshot_source_scans(test_run_id,status) VALUES ('200000000001','indexed')")
            for index in range(7):
                db.execute("""INSERT INTO testing.live_verification_snapshot_sources
                    (test_run_id,source,judgment,observation_count)
                    VALUES ('200000000001',%s,'passed',4)""", ("패치 검사 " + str(index),))
            db.execute("""INSERT INTO testing.live_verification_snapshot_sources
                (test_run_id,source,judgment,observation_count)
                VALUES ('200000000001','보안 업데이트 검사','failed',3)""")
        before = self.business_rows()
        with patch("gapzero.storage.get_bytes", side_effect=AssertionError("Raw objects must not be read")):
            response = self.post("/instance-controls/" + self.control + "/ai-summary")
        self.assertEqual(response.status_code, 200, response.json)
        pg.validate_schema(response.json, "AIAssistResult")
        sections = response.json["sections"]
        verification = " ".join(line["text"] for line in sections["verification"]["details"])
        self.assertIn("최신 완료 시험 ‘소프트웨어 패치 검증’: 실패", verification)
        self.assertIn("검증 소스 ‘패치 검사 0’ 외 6개 소스: 통과", verification)
        self.assertIn("검증 소스 ‘보안 업데이트 검사’: 실패", verification)
        self.assertNotIn("외 27", verification)  # observation_count is not source_count
        self.assertIn("재시험 증적", sections["evidence"]["details"][0]["text"])
        self.assertEqual(before, self.business_rows())
        self.assertNotIn("패치", str(self.provider.calls))

    def test_state_representatives_and_full_counts_survive_the_twenty_record_cap(self):
        with self.fixture.factory() as db:
            for index in range(25):
                asset, link = f"11999999{index:04}", f"14999999{index:04}"
                db.execute("""INSERT INTO evidence.evidence_assets
                    (id,asset_key,owner_instance_id,title,source_type,classification)
                    VALUES (%s,%s,%s,%s,'manual_upload','internal')""", (asset, asset, self.instance["id"], "검토 대기 자료 " + str(index)))
                db.execute("""INSERT INTO evidence.control_evidence_links
                    (id,instance_control_id,evidence_asset_id,link_mode,linked_by)
                    VALUES (%s,%s,%s,'rolling',%s)""", (link, self.control, asset, pg.ACTOR))
        data = self.reader.read("control", self.control, self.principal)
        self.assertEqual(data["unavailable_sources"], [])
        evidence = data["sources"]["evidence"]
        self.assertEqual(evidence["count"], 26)
        self.assertEqual(evidence["group_counts"], {"needs_review": 25, "usable": 1})
        self.assertEqual(len(evidence["records"]), 20)
        self.assertTrue(any(row["usable"] for row in evidence["records"]))
        response = self.post("/instance-controls/" + self.control + "/ai-summary")
        self.assertEqual(response.status_code, 200, response.json)
        text = " ".join(line["text"] for line in response.json["sections"]["evidence"]["details"])
        self.assertIn("외 24건", text)
        self.assertIn("‘재시험 증적’: 검토 승인", text)
        self.assertEqual(response.json["facts"]["evidence"]["count"], 26)
        self.assertNotIn("group_counts", str(self.provider.calls))
    def test_scope_not_found_and_empty_instance_without_model(self):
        empty = self.fixture.instance()
        # Outside the caller's readable instances is the same 404 as a missing target.
        self.assertEqual(self.post("/instances/" + empty["id"] + "/ai-briefing").status_code, 404)
        self.principal["instance_ids"].append(empty["id"])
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

    def test_shared_evidence_name_follows_the_scoped_link_without_importing_other_assets(self):
        other = self.fixture.instance()
        with self.fixture.factory() as db:
            db.execute("UPDATE evidence.evidence_assets SET owner_instance_id=%s WHERE id='110000000000'", (other["id"],))
            db.execute("""INSERT INTO evidence.evidence_assets
                (id,asset_key,owner_instance_id,title,source_type,classification)
                VALUES ('110000000099','UNRELATED',%s,'다른 인스턴스 전용 자료','manual_upload','internal')""", (other["id"],))
        data = self.reader.read("control", self.control, self.principal)
        self.assertEqual(data["unavailable_sources"], [])
        rows = data["sources"]["evidence"]["records"]
        self.assertEqual([row["title"] for row in rows], ["재시험 증적"])

    def pending_issue(self, retest_due_at):
        issue_id = "400000000001"
        with self.fixture.factory() as db:
            db.execute("""INSERT INTO workflow.issues
                (id,instance_control_id,alert_id,title,status,owner_id,due_at)
                VALUES (%s,%s,%s,'AI pending retest fixture','resolved',%s,now()-interval '30 days')""",
                       (issue_id, self.control, self.alert, pg.ACTOR))
            db.execute("UPDATE workflow.verification_alerts SET retest_due_at=%s WHERE id=%s",
                       (retest_due_at, self.alert))
            # A passing latest judgment lets priority selection prove the
            # unresolved Issue is included independently of failed-test scoring.
            db.execute("UPDATE testing.test_runs SET status='passed' WHERE instance_control_id=%s", (self.control,))
        return issue_id

    def test_pending_retest_is_in_both_snapshots_and_uses_the_retest_deadline(self):
        due = datetime.now(timezone.utc) + timedelta(days=1)
        issue_id = self.pending_issue(due)
        for kind, target in (("control", self.control), ("instance", self.instance["id"])):
            data = self.reader.read(kind, target, self.principal)
            self.assertEqual(data["unavailable_sources"], [])
            issues = data["sources"]["issues"]
            self.assertEqual((issues["count"], issues["overdue_count"], issues["upcoming_count"]), (1, 0, 1))
            self.assertEqual(issues["records"][0]["id"], issue_id)
            self.assertEqual(issues["records"][0]["status"], "pending_retest")
            self.assertEqual(datetime.fromisoformat(issues["records"][0]["due_at"]), due)
            if kind == "instance":
                priority = data["sources"]["priority_controls"]["records"]
                self.assertEqual([(row["control_id"], row["status"], row["score"]) for row in priority],
                                 [(self.control, "open_issue", 3)])

    def test_overdue_retest_is_prioritized_and_an_unknown_deadline_is_not_overdue(self):
        self.pending_issue(datetime.now(timezone.utc) - timedelta(days=1))
        data = self.reader.read("instance", self.instance["id"], self.principal)
        self.assertEqual(data["sources"]["issues"]["overdue_count"], 1)
        self.assertEqual(data["sources"]["priority_controls"]["records"][0]["status"], "overdue_issue")
        with self.fixture.factory() as db:
            db.execute("UPDATE workflow.verification_alerts SET retest_due_at=NULL WHERE id=%s", (self.alert,))
        data = self.reader.read("instance", self.instance["id"], self.principal)
        self.assertEqual(data["sources"]["issues"]["overdue_count"], 0)
        self.assertIsNone(data["sources"]["issues"]["records"][0]["due_at"])
        self.assertEqual(data["sources"]["priority_controls"]["records"][0]["status"], "open_issue")

    def test_passing_retest_removes_the_deadline_but_only_closure_removes_the_issue(self):
        issue_id = self.pending_issue(datetime.now(timezone.utc) - timedelta(days=1))
        with self.fixture.factory() as db:
            db.row_factory = pg.dict_row
            self.fixture.manual(db, issue_id)
        for kind, target in (("control", self.control), ("instance", self.instance["id"])):
            data = self.reader.read(kind, target, self.principal)
            issues = data["sources"]["issues"]
            self.assertEqual((issues["count"], issues["overdue_count"], issues["upcoming_count"]), (1, 0, 0))
            self.assertIsNone(issues["records"][0]["due_at"])
        self.principal["roles"] = ["tenant_admin"]

        @contextmanager
        def transaction():
            with self.fixture.factory() as db:
                db.row_factory = pg.dict_row
                yield db

        with patch("gapzero.db.transaction", transaction):
            closed = self.fixture.post("/issues/" + issue_id + "/closure", {})
        self.assertEqual(closed.status_code, 200, closed.json)
        for kind, target in (("control", self.control), ("instance", self.instance["id"])):
            data = self.reader.read(kind, target, self.principal)
            self.assertEqual(data["sources"]["issues"]["count"], 0)
            if kind == "instance":
                self.assertEqual(data["sources"]["priority_controls"]["count"], 0)

    def test_latest_completed_test_matches_canonical_state_cutoff_and_tie_breaker(self):
        with self.fixture.factory() as db:
            revision, completed = db.execute("SELECT test_definition_revision_id,completed_at FROM testing.test_runs WHERE id='200000000001'").fetchone()
            for run_id, status, at, created in (
                ("200000000002", "passed", completed, completed - timedelta(days=1)),
                ("200000000003", "failed", completed + timedelta(days=1), completed),
                ("200000000004", "running", None, completed),
            ):
                db.execute("""INSERT INTO testing.test_runs
                    (id,instance_control_id,test_definition_revision_id,status,completed_at,created_at)
                    VALUES (%s,%s,%s,%s,%s,%s)""", (run_id, self.control, revision, status, at, created))
            canonical = db.execute("""SELECT latest_judgment,latest_tested_at
                FROM grc.instance_control_states(now()) WHERE instance_control_id=%s""", (self.control,)).fetchone()
        for kind, target in (("control", self.control), ("instance", self.instance["id"])):
            data = self.reader.read(kind, target, self.principal)
            verification = data["sources"]["verification"]
            self.assertEqual((verification["count"], verification["failed_count"]), (1, 0))
            row = verification["records"][0]
            self.assertEqual(row["id"], "200000000002")
            self.assertEqual((row["status"], datetime.fromisoformat(row["completed_at"])), canonical)
            if kind == "instance":
                self.assertEqual(data["sources"]["priority_controls"]["count"], 0)
        with self.fixture.factory() as db:
            db.execute("UPDATE testing.test_runs SET completed_at=NULL WHERE instance_control_id=%s", (self.control,))
        data = self.reader.read("control", self.control, self.principal)
        self.assertEqual(data["sources"]["verification"]["count"], 0)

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
