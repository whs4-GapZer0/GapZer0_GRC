"""비서냥 길잡이 against the real migration chain and the deck scenes."""
import os
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

from buddy_demo import ACTOR, COLLEAGUE, seed_scenario
from gapzero.buddy import references
from gapzero.buddy.guide import playbooks
from gapzero.buddy.guide import polish as polish_module
from gapzero.buddy.guide.context import GuideReader
from gapzero.buddy.references import ReferenceResearcher
from gapzero.buddy.research import CveResearcher
import test_framework_repository as pg

SEED = {
    "schema": "gapzero.buddy.fix-locations-seed/v1",
    "repo": {"name": "virtual_chibbo", "url": "https://github.com/whs4-GapZer0/virtual_chibbo", "commit": "fe3ed5de1793a94a7f2367c6a3d1d984b1985b0c"},
    "locations": [
        {"key": "test.sns-c-01.nacl", "control_key": "SNS-C-01", "match": {"source": "AWS VPC Network ACLs"}, "kind": "iac",
         "title": "VPC 네트워크 ACL", "pointer": {"type": "repo", "path": "infra/lib/platform-stack.ts", "class": "ChibboFoundationStack", "construct": "Vpc"},
         "change": "공개 서브넷에는 443과 응답 포트만 허용하는 NACL을 붙여요.", "route": "PR (자산 A-02) → deploy.yml", "asset": "A-02", "confidence": "inferred"},
        {"key": "test.sns-c-01.netbox-keys", "control_key": "SNS-C-01", "match": {"cause": "config_missing"}, "kind": "grc_setting",
         "title": "NetBox 연동 설정", "pointer": {"type": "grc_setting", "store": "security-connectors", "keys": ["NETBOX_API_URL"]},
         "change": "NetBox 주소와 토큰을 연동 설정에 넣어요.", "confidence": "confirmed"},
        {"key": "test.con-c-02.recovery", "control_key": "CON-C-02", "match": {"rule_id": "CON-C-02.5"}, "kind": "ledger",
         "title": "복구 시험 기록", "pointer": {"type": "drive", "file": "14_시스템_운영기록", "tab": "recovery_tests", "columns": ["시험일"]},
         "change": "반기 안에 복구 시험을 하고 결과 행을 추가해요.", "confidence": "confirmed"},
    ],
}


@unittest.skipUnless(pg.ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class BuddyGuidePostgresTest(unittest.TestCase):
    def setUp(self):
        self.fixture = pg.PostgresCatalogTest(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        from gapzero import db
        env = patch.dict(os.environ, {"DATABASE_URL": self.fixture.dsn}); env.start(); self.addCleanup(env.stop)
        db._connection_kwargs.cache_clear(); self.addCleanup(db._connection_kwargs.cache_clear)
        seed = patch.object(playbooks, "seed", return_value=SEED); seed.start(); self.addCleanup(seed.stop)
        self.scene = seed_scenario(self.fixture.factory)
        self.instance = self.scene["instance_id"]
        self.controls = self.scene["controls"]
        self.principal = {"actor_id": ACTOR, "roles": [], "instance_ids": [self.instance], "instance_roles": {}}
        self.fixture.app.config.update(PRINCIPAL_RESOLVER=lambda _: self.principal, BUDDY_GUIDE_READER=GuideReader(self.fixture.factory))
        self.client = self.fixture.client

    def guide(self, key):
        response = self.client.get(f"/api/v1/buddy/guide/{self.controls[key]}")
        self.assertEqual(response.status_code, 200, response.json)
        return response.json

    def save(self, key, body, idempotency=None):
        return self.client.post(f"/api/v1/buddy/guide/{self.controls[key]}/fix-locations", json=body,
                                headers={"Origin": "https://gapzero.test", "Idempotency-Key": idempotency or str(uuid4())})

    def test_network_failure_names_the_reasons_the_fix_locations_and_how_to_recheck(self):
        guide = self.guide("SNS-C-01")
        self.assertEqual(guide["status"]["state"], "failed")
        causes = [problem["cause"] for problem in guide["problems"]]
        self.assertEqual(causes[0], "violation")
        self.assertIn("config_missing", causes)
        violation = guide["problems"][0]
        self.assertEqual(violation["count"], 2)
        self.assertIn("web-sg", [row["target"] for row in violation["rows"]])
        config = next(problem for problem in guide["problems"] if problem["cause"] == "config_missing")
        self.assertIn("NETBOX_API_URL", config["setup_keys"])
        texts = [step["text"] for step in guide["steps"]]
        self.assertIn("VPC 네트워크 ACL: 공개 서브넷에는 443과 응답 포트만 허용하는 NACL을 붙여요.", texts)
        self.assertIn("NetBox 연동 설정: NetBox 주소와 토큰을 연동 설정에 넣어요.", texts)
        self.assertLessEqual(len(guide["steps"]), 12)
        self.assertEqual(guide["verify"]["how"], "collection")
        self.assertTrue(any(item["origin"] == "profile" for item in guide["criteria"]))
        self.assertIn("SNS-C-01", guide["headline"])
        self.assertTrue(any(ref["type"] == "isms_p" and ref["id"] == "2.6.1" and ref["title"] == "네트워크 접근" for ref in guide["references"]))
        location = next(item for item in guide["fix_locations"] if item["location_key"] == "test.sns-c-01.nacl")
        self.assertEqual((location["origin"], location["version"], location["kind_label"]), ("default", 0, "인프라 코드"))
        self.assertEqual(location["repo"]["commit"], SEED["repo"]["commit"])
        # The change note is for a possibly public repository: no observation text.
        self.assertNotIn("web-sg", guide["change_note"])
        self.assertIn("VPC 네트워크 ACL", guide["change_note"])

    def test_ledger_rule_failure_points_at_the_file_tab_and_rule(self):
        guide = self.guide("CON-C-02")
        violation = guide["problems"][0]
        self.assertEqual((violation["cause"], violation["rule_ids"]), ("violation", ["CON-C-02.5"]))
        self.assertTrue(any(step["location_key"] == "test.con-c-02.recovery" for step in guide["steps"]))
        self.assertIn("evidence_due", [problem["cause"] for problem in guide["problems"]])
        self.assertEqual(guide["verify"]["how"], "reupload")

    def test_cve_failure_offers_public_lookups_and_drafts(self):
        guide = self.guide("TVM-C-01")
        lookups = {(ref["kind"], ref["id"]) for ref in guide["references"] if ref["type"] == "public_id"}
        self.assertIn(("cve", "CVE-2017-10271"), lookups)
        drafts = {action["draft"] for action in guide["actions"] if action["type"] == "draft"}
        self.assertTrue({"issue_from_alert", "exception_from_alert"} <= drafts)

    def test_overdue_issue_and_passing_or_untested_controls_still_get_a_guide(self):
        leaver = self.guide("IAM-C-03")
        self.assertIn("deadline_overdue", [problem["cause"] for problem in leaver["problems"]])
        passed = self.guide("AST-C-06")
        self.assertEqual((passed["status"]["state"], passed["problems"]), ("passed", []))
        self.assertTrue(passed["headline"].startswith("AST-C-06"))

    def test_guide_is_scoped_to_readable_instances(self):
        self.principal["instance_ids"] = []
        self.assertEqual(self.client.get(f"/api/v1/buddy/guide/{self.controls['SNS-C-01']}").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/buddy/guide/12345").status_code, 404)

    def test_assignee_overrides_adds_and_retires_locations_with_versions(self):
        changed = {"location_key": "test.sns-c-01.nacl", "base_version": 0, "kind": "iac", "match": {"source": "AWS VPC Network ACLs"},
                   "title": "VPC 네트워크 ACL", "pointer": {"type": "repo", "path": "infra/lib/network.ts", "construct": "PublicAcl"},
                   "change": "공개 NACL에서 22번 인바운드를 지워요."}
        first = self.save("SNS-C-01", changed, idempotency="11111111-1111-4111-8111-111111111111")
        self.assertEqual(first.status_code, 201, first.json)
        self.assertEqual(first.json["version"], 1)
        replay = self.save("SNS-C-01", changed, idempotency="11111111-1111-4111-8111-111111111111")
        self.assertEqual(replay.json, first.json)
        stale = self.save("SNS-C-01", changed)
        self.assertEqual(stale.status_code, 409)
        added = self.save("SNS-C-01", {"base_version": 0, "kind": "external", "title": "방화벽 콘솔",
                                       "pointer": {"type": "external", "system": "AWS VPC", "screen": "VPC > 보안 그룹"}, "change": "규칙을 확인해요."})
        self.assertEqual(added.status_code, 201, added.json)
        retired = self.save("SNS-C-01", {"location_key": "test.sns-c-01.netbox-keys", "base_version": 0, "status": "retired"})
        self.assertEqual(retired.status_code, 201, retired.json)
        guide = self.guide("SNS-C-01")
        keys = {item["location_key"]: item for item in guide["fix_locations"]}
        self.assertNotIn("test.sns-c-01.netbox-keys", keys)
        self.assertEqual((keys["test.sns-c-01.nacl"]["version"], keys["test.sns-c-01.nacl"]["origin"]), (1, "instance"))
        self.assertIn(added.json["location_key"], keys)
        self.assertIn("VPC 네트워크 ACL: 공개 NACL에서 22번 인바운드를 지워요.", [step["text"] for step in guide["steps"]])
        with self.fixture.factory() as db:
            versions = db.execute("SELECT count(*) FROM buddy.fix_location_versions").fetchone()[0]
        self.assertEqual(versions, 3)

    def test_only_the_assignee_may_edit_and_bad_input_is_rejected(self):
        self.fixture.app.config["PRINCIPAL_RESOLVER"] = lambda _: {**self.principal, "actor_id": COLLEAGUE}
        body = {"base_version": 0, "kind": "external", "title": "x", "pointer": {"type": "external", "system": "AWS"}, "change": "y"}
        self.assertEqual(self.save("SNS-C-01", body).status_code, 403)
        self.fixture.app.config["PRINCIPAL_RESOLVER"] = lambda _: self.principal
        self.assertEqual(self.save("SNS-C-01", {**body, "pointer": {"type": "repo", "path": "../etc/passwd"}}).status_code, 422)
        self.assertEqual(self.save("SNS-C-01", {**body, "kind": "anything"}).status_code, 422)
        self.assertEqual(self.save("SNS-C-01", {**body, "location_key": "nope.unknown"}).status_code, 404)
        self.assertEqual(self.save("SNS-C-01", {**body, "base_version": True}).status_code, 422)

    def test_reference_lookup_caches_and_logs_only_the_public_identifier(self):
        references.reset_memory(); self.addCleanup(references.reset_memory)
        client = MagicMock()
        client.fetch.return_value = (Path(__file__).parent / "fixtures" / "references" / "prowler_s3_bucket_public_access.json").read_bytes()
        self.fixture.app.config.update(BUDDY_WEB_RESEARCH="true", BUDDY_REFERENCE_RESEARCHER=ReferenceResearcher(
            self.fixture.factory, client=client, cve=CveResearcher(self.fixture.factory)))
        post = lambda body: self.client.post("/api/v1/buddy/references", json=body, headers={"Origin": "https://gapzero.test"})
        first = post({"id": "prowler:s3_bucket_public_access"})
        self.assertEqual(first.status_code, 200, first.json)
        self.assertEqual((first.json["status"], first.json["outbound"]["sent"]), ("fresh", "/api/check/s3_bucket_public_access"))
        self.assertEqual(post({"id": "prowler:s3_bucket_public_access"}).json["status"], "cached")
        self.assertEqual(post({"id": "chibbo-prod-db 10.0.3.15"}).json["status"], "blocked")
        self.assertEqual(post({"query": "x"}).status_code, 422)
        client.fetch.assert_called_once()
        with self.fixture.factory() as db:
            cached = db.execute("SELECT kind, identifier, source FROM buddy.reference_cache").fetchall()
            logged = db.execute("SELECT direction, decision, target_host, identifier FROM buddy.guard_events").fetchall()
        self.assertEqual([tuple(row) for row in cached], [("prowler", "s3_bucket_public_access", "prowler_hub")])
        self.assertEqual([tuple(row) for row in logged], [("outbound", "allowed", "hub.prowler.com", "prowler:s3_bucket_public_access")])

    def test_plain_words_reword_only_standard_steps_and_fall_back_without_ai(self):
        polish_module.reset_cache(); self.addCleanup(polish_module.reset_cache)
        sources = patch.object(playbooks, "sources", return_value={"NetBox network baseline": {"by_cause": {"config_missing": {
            "steps": ["{source} 연동 설정에 {setup_keys} 값을 넣고 연결 확인을 눌러 주세요."]}}}})
        sources.start(); self.addCleanup(sources.stop)
        url = f"/api/v1/buddy/guide/{self.controls['SNS-C-01']}/polish"
        headers = {"Origin": "https://gapzero.test"}
        off = self.client.post(url, json={}, headers=headers)
        self.assertEqual(off.status_code, 200, off.json)
        self.assertEqual(off.json["source"], "rules")
        provider = MagicMock()
        provider.generate_structured.side_effect = lambda settings, *, instructions, payload, schema, name: {
            "steps": [{"ref": item["ref"], "text": item["text"].replace("요.", "요!")} for item in payload["steps"]]}
        from test_ai_assist import CONFIG
        self.fixture.app.config.update(CONFIG, AI_PROVIDER_ADAPTER=provider, AI_USAGE_STORE=MagicMock())
        on = self.client.post(url, json={}, headers=headers)
        self.assertEqual(on.status_code, 200, on.json)
        sent = str(provider.generate_structured.call_args.kwargs["payload"])
        for internal in ("web-sg", "NETBOX_API_URL", "VPC 네트워크 ACL", "443", "치뽀"):
            self.assertNotIn(internal, sent)
        self.assertEqual(on.json["source"], "ai")
        polished = next(step for step in on.json["steps"] if step["polished"] and "NETBOX_API_URL" in step["text"])
        self.assertIn("NETBOX_API_URL", polished["text"])
        self.assertTrue(polished["text"].endswith("주세요!"))
        location_steps = [step for step in on.json["steps"] if step["origin"].startswith("location:")]
        self.assertTrue(location_steps and not any(step["polished"] for step in location_steps))
        self.assertEqual(self.client.post(url, json={"x": 1}, headers=headers).status_code, 422)
        self.principal["instance_ids"] = []
        self.assertEqual(self.client.post(url, json={}, headers=headers).status_code, 404)


if __name__ == "__main__":
    unittest.main()
