"""비서냥 against the real migration chain on a disposable loopback PostgreSQL."""
import json
import os
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

from buddy_demo import ACTOR, COLLEAGUE, seed_scenario
from gapzero.buddy.drafts import DraftWriter
from gapzero.buddy import research as research_module
from gapzero.buddy.research import CveResearcher
from gapzero.buddy.signals import PostgresBuddyReader
import test_framework_repository as pg

FIXTURES = Path(__file__).parent / "fixtures" / "nvd"


@unittest.skipUnless(pg.ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class BuddyPostgresTest(unittest.TestCase):
    def setUp(self):
        self.fixture = pg.PostgresCatalogTest(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        # Retest and evidence write APIs open their own connection from DATABASE_URL.
        from gapzero import db
        env = patch.dict(os.environ, {"DATABASE_URL": self.fixture.dsn}); env.start(); self.addCleanup(env.stop)
        db._connection_kwargs.cache_clear(); self.addCleanup(db._connection_kwargs.cache_clear)
        research_module.reset_memory(); self.addCleanup(research_module.reset_memory)
        self.scene = seed_scenario(self.fixture.factory)
        self.instance = self.scene["instance_id"]
        self.principal = {"actor_id": ACTOR, "roles": [], "instance_ids": [self.instance], "instance_roles": {}}
        self.client_nvd = MagicMock()
        self.client_nvd.fetch.return_value = (FIXTURES / "CVE-2017-10271.json").read_bytes()
        self.fixture.app.config.update(
            PRINCIPAL_RESOLVER=lambda _: self.principal,
            BUDDY_READER=PostgresBuddyReader(self.fixture.factory), BUDDY_DRAFTS=DraftWriter(self.fixture.factory),
            BUDDY_RESEARCHER=CveResearcher(self.fixture.factory, self.client_nvd), BUDDY_WEB_RESEARCH="true",
            BUDDY_ORG_TERMS=lambda _p: ["치뽀 채용관리 플랫폼(가상)"], BUDDY_PREFETCH="off")
        self.client = self.fixture.client

    def get(self, path):
        return self.client.get("/api/v1" + path)

    def post(self, path, body, key=None):
        return self.client.post("/api/v1" + path, json=body, headers={"Origin": "https://gapzero.test", "Idempotency-Key": key or str(uuid4())})

    def business_rows(self):
        with self.fixture.factory() as db:
            return [db.execute("SELECT row_to_json(t)::text FROM " + table + " t ORDER BY t.id").fetchall()
                    for table in ("workflow.issues", "workflow.verification_alerts", "testing.test_runs", "evidence.evidence_requests",
                                  "workflow.exceptions", "grc.instance_controls")]

    def test_feed_ranks_the_deck_scenes_for_the_signed_in_person(self):
        before = self.business_rows()
        response = self.get("/buddy/feed")
        self.assertEqual(response.status_code, 200, response.json)
        feed = response.json
        keys = {item["kind"]: item["control"]["key"] for item in feed["items"]}
        self.assertEqual(feed["items"][0]["kind"], "issue_overdue")
        self.assertEqual(keys["issue_overdue"], "IAM-C-03")
        self.assertEqual(keys["failure_unassessed"], "TVM-C-01")
        self.assertEqual(keys["retest_due_soon"], "SNS-C-01")
        self.assertEqual(keys["evidence_expiring"], "CON-C-07")
        self.assertEqual(keys["request_overdue"], "CON-C-02")
        self.assertEqual(keys["issue_due_soon"], "CON-C-03")
        self.assertEqual(keys["judgment_pending"], "TVM-E-03")
        self.assertIn("exception_expiring", keys)
        self.assertIn("review_needed", keys)
        self.assertNotIn("IEM-C-07", [item["control"]["key"] for item in feed["items"]])
        weblogic = next(item for item in feed["items"] if item["kind"] == "failure_unassessed")
        self.assertEqual(weblogic["cve_ids"], ["CVE-2017-10271"])
        self.assertEqual(feed["effect"]["fail_to_pass_days"], 4.0)
        self.assertEqual(feed["effect"]["fail_to_pass_closed"], 2)
        self.assertEqual(feed["mood"], "worried")
        self.assertEqual(feed["unavailable_sources"], [])
        everyone = self.get("/buddy/feed?scope=all").json
        self.assertIn("IEM-C-07", [item["control"]["key"] for item in everyone["items"]])
        self.assertEqual(self.business_rows(), before)

    def test_unreadable_instance_shows_nothing(self):
        self.principal["instance_ids"] = []
        feed = self.get("/buddy/feed").json
        self.assertEqual([item for item in feed["items"] if item["subject_type"] != "notification"], [])

    def test_research_sends_only_the_cve_and_raises_the_failure(self):
        weblogic = next(item for item in self.get("/buddy/feed").json["items"] if item["kind"] == "failure_unassessed")
        response = self.post("/buddy/ask", {"question": "TVM-C-01 결제 서버 10.0.3.15 chibbo-prod-db CVE-2017-10271 패치 방법"})
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json["intent"], "research")
        self.assertEqual(response.json["research"]["outbound"], {"host": "services.nvd.nist.gov", "sent": "cveId=CVE-2017-10271"})
        self.client_nvd.fetch.assert_called_once_with(
            "https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=CVE-2017-10271", timeout=8.0, api_key="")
        with self.fixture.factory() as db:
            events = db.execute("SELECT direction, decision, categories FROM buddy.guard_events ORDER BY id").fetchall()
            stored = db.execute("SELECT row_to_json(e)::text FROM buddy.guard_events e").fetchall()
        self.assertIn(("outbound", "stripped", ["hostname", "ip_address"]), events)
        self.assertIn(("outbound", "allowed", []), events)
        self.assertNotIn("10.0.3.15", json.dumps(stored))
        self.assertNotIn("chibbo-prod-db", json.dumps(stored))
        after = next(item for item in self.get("/buddy/feed").json["items"] if item["kind"] == "failure_unassessed")
        self.assertGreater(after["score"], weblogic["score"])
        self.assertIn("실제 악용 확인(KEV)", after["reasons"])
        self.assertGreaterEqual(self.get("/buddy/feed").json["effect"]["blocked_outbound"], 1)

    def test_feed_enriches_unseen_cves_and_reranks_without_being_asked(self):
        self.fixture.app.config["BUDDY_PREFETCH"] = "inline"
        first = self.get("/buddy/feed").json
        self.client_nvd.fetch.assert_called_once()
        self.assertEqual(self.client_nvd.fetch.call_args.args[0],
                         "https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=CVE-2017-10271")
        second = self.get("/buddy/feed").json
        self.client_nvd.fetch.assert_called_once()  # cached now
        self.assertEqual(second["items"][0]["control"]["key"], "TVM-C-01")
        self.assertIn("실제 악용 확인(KEV)", second["items"][0]["reasons"])
        self.assertNotEqual(first["fingerprint"], second["fingerprint"])
        with self.fixture.factory() as db:
            events = db.execute("SELECT actor_id, direction, decision FROM buddy.guard_events ORDER BY id").fetchall()
        # Background enrichment runs as no person; the inbound guard dropped exploit links.
        self.assertEqual(events, [(None, "outbound", "allowed"), (None, "inbound", "stripped")])

    def test_drafts_are_read_only_until_a_person_approves_them(self):
        feed = self.get("/buddy/feed").json
        weblogic = next(item for item in feed["items"] if item["kind"] == "failure_unassessed")
        before = self.business_rows()
        draft = self.post("/buddy/drafts", {"kind": "issue_from_alert", "target_id": weblogic["subject_id"]})
        self.assertEqual(draft.status_code, 200, draft.json)
        self.assertTrue(draft.json["requires_approval"])
        self.assertTrue(draft.json["can_execute"])
        self.assertEqual(draft.json["request"]["body"]["severity"], "high")
        self.assertEqual(self.business_rows(), before)
        approved = self.post(draft.json["request"]["path"], draft.json["request"]["body"])
        self.assertIn(approved.status_code, (200, 201), approved.json)
        stale = self.post("/buddy/drafts", {"kind": "issue_from_alert", "target_id": weblogic["subject_id"]})
        self.assertEqual(stale.status_code, 409)
        # Outside the person's scope the same record is simply not found: a 409 would confirm it exists.
        readable = self.principal["instance_ids"]
        self.principal["instance_ids"] = []
        self.assertEqual(self.post("/buddy/drafts", {"kind": "issue_from_alert", "target_id": weblogic["subject_id"]}).status_code, 404)
        self.principal["instance_ids"] = readable
        gone = [item for item in self.get("/buddy/feed").json["items"] if item["kind"] == "failure_unassessed"]
        self.assertEqual(gone, [])

    def test_retest_and_evidence_request_drafts_match_the_write_apis(self):
        feed = self.get("/buddy/feed").json
        policy = next(item for item in feed["items"] if item["kind"] == "issue_due_soon")
        self.assertIn({"type": "draft", "draft": "retest_request", "target_id": policy["subject_id"]}, policy["actions"])
        draft = self.post("/buddy/drafts", {"kind": "retest_request", "target_id": policy["subject_id"]}).json
        result = self.post(draft["request"]["path"], draft["request"]["body"])
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual(result.json["status"], "pending_retest")
        backup = next(item for item in feed["items"] if item["kind"] == "evidence_expiring")
        evidence = self.post("/buddy/drafts", {"kind": "evidence_request", "target_id": backup["control"]["id"]}).json
        self.assertEqual(evidence["request"]["body"]["requested_from_ids"], [ACTOR])
        self.assertLess(evidence["request"]["body"]["due_at"][:10], "9999")

    def test_colleague_control_draft_cannot_be_executed_and_foreign_targets_404(self):
        everyone = self.get("/buddy/feed?scope=all").json
        colleague = next(item for item in everyone["items"] if item["control"]["key"] == "IEM-C-07")
        self.assertFalse(colleague["can_execute"])
        draft = self.post("/buddy/drafts", {"kind": "issue_from_alert", "target_id": colleague["subject_id"]}).json
        self.assertFalse(draft["can_execute"])
        self.assertEqual(draft["assignee"]["id"], COLLEAGUE)
        self.principal["instance_ids"] = []
        self.assertEqual(self.post("/buddy/drafts", {"kind": "issue_from_alert", "target_id": colleague["subject_id"]}).status_code, 404)

    def test_guard_counter_shows_only_the_persons_own_blocks(self):
        with self.fixture.factory() as db:
            db.execute("""INSERT INTO buddy.guard_events (actor_id, direction, decision, categories)
                VALUES (%s, 'outbound', 'blocked', '{ip_address}'), (%s, 'outbound', 'blocked', '{hostname}')""", (COLLEAGUE, COLLEAGUE))
        self.assertEqual(self.get("/buddy/feed").json["effect"]["blocked_outbound"], 0)
        self.post("/buddy/ask", {"question": "10.0.3.15 WebLogic 패치 방법"})
        self.assertEqual(self.get("/buddy/feed").json["effect"]["blocked_outbound"], 1)

    def test_database_outage_is_a_503(self):
        def broken():
            import psycopg
            raise psycopg.OperationalError("down")
        self.fixture.app.config.update(BUDDY_DRAFTS=DraftWriter(broken), BUDDY_READER=PostgresBuddyReader(broken))
        self.assertEqual(self.post("/buddy/drafts", {"kind": "issue_start", "target_id": "400000000001"}).status_code, 503)
        self.assertEqual(self.get("/buddy/feed").status_code, 503)

    def test_control_question_reads_the_catalog_guidance(self):
        reply = self.post("/buddy/ask", {"question": "SNS-C-01 어떻게 해야 해?"}).json
        self.assertEqual(reply["intent"], "control")
        self.assertEqual(reply["controls"][0]["key"], "SNS-C-01")
        self.assertEqual(reply["controls"][0]["latest_label"], "실패")


if __name__ == "__main__":
    unittest.main()
