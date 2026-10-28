"""연동 설정 API against the real migrations: who may see and change what, versions, history and the AWS External ID."""
import json
import os
import unittest
import uuid
from unittest.mock import patch

import psycopg

import connections_demo as demo
from gapzero.connections.store import MemorySecretStore
import test_framework_repository as pg

ORIGIN = {"Origin": "https://gapzero.test"}


@unittest.skipUnless(pg.ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class ConnectionsApiTest(unittest.TestCase):
    def setUp(self):
        self.fixture = pg.PostgresCatalogTest(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        from gapzero import db
        env = patch.dict(os.environ, {"DATABASE_URL": self.fixture.dsn}); env.start(); self.addCleanup(env.stop)
        db._connection_kwargs.cache_clear(); self.addCleanup(db._connection_kwargs.cache_clear)
        self.store = MemorySecretStore({"security": {"GITHUB_TOKEN": "ghp_demo_seeded_token_7f3a", "GITHUB_OWNER": "buddy-demo"},
                                        "wazuh": {"WAZUH_API_URL": "https://wazuh.buddy-demo.test:55000", "NODE_KEY": "kept"}})
        self.environ = {**demo.ENVIRON, "DEPENDENCY_TRACK_URL": "https://dtrack.buddy-demo.test"}
        self.principal = {"actor_id": pg.ACTOR, "roles": [], "instance_ids": [], "instance_roles": {}}
        self.fixture.app.config.update(
            PRINCIPAL_RESOLVER=lambda _: self.principal, CONNECTION_SECRET_STORE=self.store, CONNECTION_ENVIRON=self.environ,
            CONNECTION_ADMINS="admin@example.test", CONNECTION_PROBE_TRANSPORT=demo.transport, CONNECTION_PROBE_RESOLVE=demo.resolve,
            CONNECTION_AWS_FACTORY=demo.aws_factory, CONNECTION_GOOGLE_TOKEN=demo.google_token)
        self.client = self.fixture.client

    def get(self, path):
        response = self.client.get("/api/v1" + path)
        return response

    def post(self, path, body):
        return self.client.post("/api/v1" + path, json=body, headers=ORIGIN)

    def put(self, path, body, key=None):
        return self.client.put("/api/v1" + path, json=body, headers={**ORIGIN, "Idempotency-Key": key or str(uuid.uuid4())})

    def not_admin(self):
        self.fixture.app.config["CONNECTION_ADMINS"] = "someone-else@example.test"

    def test_list_shows_status_and_next_step_but_never_values(self):
        response = self.get("/connections")
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        body = response.json
        cards = {card["id"]: card for card in body["systems"]}
        self.assertEqual(len(cards), 13)
        self.assertEqual(cards["github"]["status"]["code"], "partial")
        self.assertEqual(cards["github"]["status"]["missing"], ["저장소"])
        self.assertEqual(cards["aws"]["status"]["label"], "연결됨(같은 계정)")
        self.assertIn("DEPENDENCY_TRACK_URL", cards["dependency_track"]["status"]["env_overrides"])
        self.assertEqual(body["summary"]["controls_total"], 33)
        self.assertIsNotNone(body["summary"]["next"])
        self.assertTrue(body["can_manage"])
        self.assertNotIn("ghp_demo_seeded", json.dumps(body))
        self.assertNotIn("buddy-demo", json.dumps(body))

    def test_non_admins_see_status_only_and_cannot_test_discover_or_save(self):
        self.not_admin()
        detail = self.get("/connections/github").json
        self.assertFalse(detail["can_manage"])
        fields = {item["key"]: item for item in detail["fields"]}
        self.assertTrue(fields["GITHUB_TOKEN"]["configured"])
        self.assertEqual((fields["GITHUB_TOKEN"]["hint"], fields["GITHUB_OWNER"]["value"]), ("", None))
        self.assertEqual(self.post("/connections/github/test", {}).status_code, 403)
        self.assertEqual(self.post("/connections/github/discover", {"list": "github_repos"}).status_code, 403)
        saved = self.put("/connections/github", {"base_version": detail["version"], "values": {"GITHUB_REPOSITORY": "x"}})
        self.assertEqual((saved.status_code, saved.json["code"]), (403, "CONNECTION_ADMIN_REQUIRED"))
        self.assertIsNone(self.get("/connections/aws").json["aws"])
        self.assertEqual(self.store.writes, [])

    def test_admin_saves_from_a_list_and_history_keeps_keys_and_hints_not_values(self):
        detail = self.get("/connections/github").json
        fields = {item["key"]: item for item in detail["fields"]}
        self.assertEqual((fields["GITHUB_TOKEN"]["hint"], fields["GITHUB_OWNER"]["value"]), ("…7f3a", "buddy-demo"))
        options = self.post("/connections/github/discover", {"list": "github_repos"})
        self.assertEqual(options.status_code, 200, options.json)
        repository = options.json["options"][0]["value"]
        saved = self.put("/connections/github", {"base_version": detail["version"], "values": {"GITHUB_REPOSITORY": repository},
                                                 "secrets": {"GITHUB_TOKEN": "ghp_demo_new_token_99999"}})
        self.assertEqual(saved.status_code, 200, saved.json)
        self.assertEqual(sorted(saved.json["saved"]["changed"]), ["GITHUB_REPOSITORY", "GITHUB_TOKEN"])
        self.assertIn("다음 수집부터", saved.json["saved"]["applies"])
        connection = saved.json["connection"]
        self.assertEqual(connection["system"]["status"]["code"], "connected")
        self.assertEqual(connection["history"][0]["hints"], {"읽기 전용 토큰": "…9999"})
        self.assertEqual(self.store.values["security"]["GITHUB_TOKEN"], "ghp_demo_new_token_99999")
        self.assertEqual(set(self.store.actors), {"admin@example.test"})  # the writer role's source identity
        self.assertNotIn("ghp_demo_new_token_99999", json.dumps(saved.json))
        with self.fixture.factory() as db:
            row = db.execute("SELECT changed_keys, secret_keys, hints::text FROM connections.setting_events WHERE action = 'save'").fetchone()
            self.assertEqual((sorted(row[0]), row[1]), (["GITHUB_REPOSITORY", "GITHUB_TOKEN"], ["GITHUB_TOKEN"]))
            self.assertNotIn("ghp_demo_new_token", row[2])
            with self.assertRaises(psycopg.Error):
                db.execute("UPDATE connections.setting_events SET outcome = 'ok'")

    def test_stale_version_env_override_and_idempotent_replay(self):
        detail = self.get("/connections/github").json
        key = str(uuid.uuid4())
        body = {"base_version": detail["version"], "values": {"GITHUB_REPOSITORY": "chibbo-web"}}
        first = self.put("/connections/github", body, key)
        self.assertEqual(first.status_code, 200, first.json)
        replay = self.put("/connections/github", body, key)
        self.assertEqual((replay.status_code, replay.json["saved"]["event_id"]), (200, first.json["saved"]["event_id"]))
        self.assertEqual(len(self.store.writes), 1)
        reused = self.put("/connections/github", {**body, "values": {"GITHUB_REPOSITORY": "other"}}, key)
        self.assertEqual(reused.json["code"], "IDEMPOTENCY_KEY_REUSED")
        stale = self.put("/connections/github", {**body, "values": {"GITHUB_REPOSITORY": "other"}})
        self.assertEqual((stale.status_code, stale.json["code"]), (409, "CONNECTION_VERSION_CONFLICT"))
        dtrack = self.get("/connections/dependency_track").json
        locked = next(item for item in dtrack["fields"] if item["key"] == "DEPENDENCY_TRACK_URL")
        self.assertEqual((locked["source"], locked["editable"]), ("env", False))
        override = self.put("/connections/dependency_track", {"base_version": dtrack["version"], "values": {"DEPENDENCY_TRACK_URL": "https://x.example"}})
        self.assertEqual((override.status_code, override.json["code"]), (409, "CONNECTION_ENV_OVERRIDE"))

    def test_wazuh_save_keeps_what_the_node_wrote(self):
        detail = self.get("/connections/wazuh").json
        saved = self.put("/connections/wazuh", {"base_version": detail["version"], "values": {"WAZUH_API_USERNAME": "reader"}})
        self.assertEqual(saved.status_code, 200, saved.json)
        self.assertEqual(self.store.values["wazuh"]["NODE_KEY"], "kept")
        self.assertEqual(self.store.values["security"]["GITHUB_OWNER"], "buddy-demo")

    def test_connection_test_uses_unsaved_input_and_records_the_outcome(self):
        tested = self.post("/connections/netbox/test", {"values": {"NETBOX_API_URL": "https://netbox.buddy-demo.test", "NETBOX_NETWORK_BASELINE_CONTEXT_ID": "7"},
                                                         "secrets": {"NETBOX_API_TOKEN": demo.DEMO_SECRETS["netbox"]}})
        self.assertEqual(tested.status_code, 200, tested.json)
        self.assertEqual((tested.json["outcome"], tested.json["unsaved"]), ("ok", True))
        self.assertEqual([step["status"] for step in tested.json["steps"]], ["ok", "ok"])
        metadata = self.post("/connections/netbox/test", {"values": {"NETBOX_API_URL": "https://169.254.169.254"}, "secrets": {"NETBOX_API_TOKEN": "x"}})
        self.assertEqual(metadata.json["outcome"], "fail")
        self.assertIn("내부 관리 주소", metadata.json["steps"][0]["message"])
        bad = self.post("/connections/netbox/test", {"values": {"GITHUB_TOKEN": "x"}})
        self.assertEqual(bad.status_code, 422)
        history = self.get("/connections/netbox").json["history"]
        self.assertEqual([item["action"] for item in history], ["test", "test"])
        self.assertEqual(self.store.writes, [])

    def test_a_changed_address_never_receives_the_saved_key(self):
        self.store.values["security"].update({"NETBOX_API_URL": "https://netbox.buddy-demo.test", "NETBOX_API_TOKEN": demo.DEMO_SECRETS["netbox"]})
        sent = []
        self.fixture.app.config["CONNECTION_PROBE_TRANSPORT"] = lambda request: sent.append(request) or demo.transport(request)
        moved = self.post("/connections/netbox/test", {"values": {"NETBOX_API_URL": "https://elsewhere.buddy-demo.test"}})
        self.assertEqual(moved.json["outcome"], "fail")
        self.assertEqual(moved.json["steps"][0]["field"], "NETBOX_API_TOKEN")
        self.assertIn("저장된 열쇠를 새 주소로 보내지 않아요", moved.json["steps"][0]["hint"])
        listed = self.post("/connections/netbox/discover", {"list": "netbox_contexts", "values": {"NETBOX_API_URL": "https://elsewhere.buddy-demo.test"}})
        self.assertEqual(listed.status_code, 422)
        self.assertFalse(any(demo.DEMO_SECRETS["netbox"] in json.dumps(dict(request.headers)) for request in sent))
        same = self.post("/connections/netbox/test", {})
        self.assertEqual(same.json["steps"][0]["status"], "ok")
        self.assertEqual(self.get("/connections/netbox").json["history"][0]["targets"], ["netbox.buddy-demo.test"])

    def test_a_deployment_without_the_writer_role_shows_it_and_saves_nothing(self):
        class ReadOnly(MemorySecretStore):
            def writable(self):
                return False

        store = ReadOnly({"security": {"GITHUB_OWNER": "acme"}})
        self.fixture.app.config["CONNECTION_SECRET_STORE"] = store
        listed = self.get("/connections").json
        self.assertIs(listed["store"]["writable"], False)
        detail = self.get("/connections/github").json
        refused = self.put("/connections/github", {"base_version": detail["version"], "values": {"GITHUB_REPOSITORY": "web"}})
        self.assertEqual((refused.status_code, refused.json["code"]), (503, "CONNECTION_WRITER_UNAVAILABLE"))
        self.assertEqual(store.writes, [])
        self.assertEqual(self.post("/connections/github/test", {}).status_code, 200)  # tests still work
        with self.fixture.factory() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM connections.setting_events WHERE action = 'save'").fetchone()[0], 0)

    def test_a_failed_second_write_puts_the_first_back_and_leaves_no_history(self):
        class FailingWazuh(MemorySecretStore):
            def write(self, name, values, expected=None, **kwargs):
                if name == "wazuh" and values.get("WAZUH_API_USERNAME") == "boom":
                    from gapzero.errors import ApiProblem
                    raise ApiProblem(503, "CONNECTION_STORE_UNAVAILABLE", "쓰지 못했어요.")
                return super().write(name, values, expected, **kwargs)

        store = FailingWazuh({"security": {"KEEP": "1"}, "wazuh": {"WAZUH_API_URL": "https://wazuh.buddy-demo.test:55000"}})
        self.fixture.app.config["CONNECTION_SECRET_STORE"] = store
        detail = self.get("/connections/wazuh").json
        failed = self.put("/connections/wazuh", {"base_version": detail["version"],
                                                 "values": {"IEM_C06_MIN_RULE_LEVEL": "10", "WAZUH_API_USERNAME": "boom"}})
        self.assertEqual(failed.status_code, 503)
        self.assertEqual(store.values["security"], {"KEEP": "1"})
        with self.fixture.factory() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM connections.setting_events WHERE action = 'save'").fetchone()[0], 0)
        store.versions["wazuh"] += 1  # someone else (the Wazuh node) wrote in between
        stale = MemorySecretStore.write
        with self.assertRaises(Exception):
            stale(store, "wazuh", {}, expected="1")

    def test_aws_card_creates_one_immutable_external_id_and_a_role_from_the_account_id(self):
        first = self.get("/connections/aws").json["aws"]
        again = self.get("/connections/aws").json["aws"]
        self.assertRegex(first["external_id"], r"^gz-[0-9a-f]{32}$")
        self.assertEqual(first["external_id"], again["external_id"])
        self.assertEqual(first["trusted_principal"], demo.ENVIRON["GAPZERO_RUNTIME_ROLE_ARN"])
        self.assertTrue(first["ready"])
        self.assertIsNone(first["quick_create_url"])
        self.fixture.app.config["CONNECTION_ROLE_TEMPLATE_URL"] = "https://gz.s3.ap-northeast-2.amazonaws.com/gapzer0-collector-role.yml"
        self.assertIn("param_ExternalId=" + first["external_id"], self.get("/connections/aws").json["aws"]["quick_create_url"])
        template = self.client.get("/api/v1/connections/aws/role-template")
        self.assertEqual(template.status_code, 200)
        self.assertIn(f"Default: '{first['external_id']}'", template.get_data(as_text=True))
        tested = self.post("/connections/aws/test", {"values": {"AWS_TARGET_ROLE_ARN": "123456789012"}})
        self.assertEqual(tested.json["outcome"], "ok", tested.json)
        detail = self.get("/connections/aws").json
        saved = self.put("/connections/aws", {"base_version": detail["version"], "values": {"AWS_TARGET_ROLE_ARN": "123456789012"}})
        self.assertEqual(saved.status_code, 200, saved.json)
        self.assertEqual(self.store.values["security"]["AWS_TARGET_ROLE_ARN"], "arn:aws:iam::123456789012:role/GapZer0Collector")
        self.assertEqual(self.store.values["security"]["AWS_TARGET_ROLE_EXTERNAL_ID"], first["external_id"])
        self.assertEqual(saved.json["connection"]["system"]["status"]["label"], "연결됨")
        with self.fixture.factory() as db:
            with self.assertRaises(psycopg.Error):
                db.execute("UPDATE connections.aws_external_id SET external_id = 'gz-' || repeat('0', 32)")
        self.not_admin()
        self.assertNotIn(first["external_id"], self.client.get("/api/v1/connections/aws/role-template").get_data(as_text=True))

    def test_bad_requests_are_refused(self):
        self.assertEqual(self.get("/connections/nope").status_code, 404)
        self.assertEqual(self.get("/connections?x=1").status_code, 422)
        detail = self.get("/connections/github").json
        no_key = self.client.put("/api/v1/connections/github", json={"base_version": detail["version"]}, headers=ORIGIN)
        self.assertEqual(no_key.json["code"], "INVALID_IDEMPOTENCY_KEY")
        self.assertEqual(self.put("/connections/github", {"base_version": "x"}).status_code, 422)
        self.assertEqual(self.put("/connections/github", {"base_version": detail["version"], "values": {"GITHUB_REPOSITORY": 3}}).status_code, 422)
        self.assertEqual(self.post("/connections/github/discover", {"list": "netbox_contexts"}).status_code, 422)
        unavailable = MemorySecretStore(missing=("security", "lab"))
        self.fixture.app.config["CONNECTION_SECRET_STORE"] = unavailable
        fresh = self.get("/connections/github").json
        # Every secret name is reported; FE/lib/connections-api.ts refuses a response with names it does not know.
        self.assertEqual(fresh["store"]["available"], {"security": False, "wazuh": True, "lab": False})
        blocked = self.put("/connections/github", {"base_version": fresh["version"], "values": {"GITHUB_OWNER": "acme"}})
        self.assertEqual(blocked.status_code, 503)


if __name__ == "__main__":
    unittest.main()
