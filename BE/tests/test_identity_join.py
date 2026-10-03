"""IAM-C-01 one-touch account matching: suggestions, workspace, policy versions and API."""

from __future__ import annotations

import json
import unittest
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone
from unittest.mock import patch

import psycopg
import test_framework_repository as pg
from test_framework_api import validate_schema

from auth import AuthenticatedActor
from gapzero.verification import iam_c_01, identity_join_store, live
from gapzero.verification.iam_c_01 import EntraUser, ProviderAccount

TODAY = date(2026, 10, 4)
EUNSEO = EntraUser("id-eunseo", "eunseo_naver.com#EXT#@tenant.onmicrosoft.com", "", True, "육 은서")
HKKSI = EntraUser("id-hkksi", "hkksi@corp.example", "hkksi@corp.example", True, "홍 석현")
POLICY = {**identity_join_store.RECOMMENDED_POLICY, "aliases": [{"entra": "id-eunseo", "aws": "6kitty", "github": "6kitty"}]}


def account(provider: str, name: str, access: bool = True) -> ProviderAccount:
    return ProviderAccount(provider, name, access)


ACCOUNTS = [account("aws", "6kitty"), account("aws", "hkksi"), account("aws", "svc-deploy"), account("aws", "nobody"),
            account("github", "6kitty"), account("github", "Hkksi"), account("github", "Gee1-234")]


class SuggestionTest(unittest.TestCase):
    def test_links_are_suggested_only_from_data_and_exceptions_never(self) -> None:
        policy = iam_c_01.parse_policy(json.dumps(POLICY))
        entra = [EUNSEO, EntraUser("id-park", "park@corp.example", "", True, "Hkksi")]
        assessments = iam_c_01.assess(policy, entra, ACCOUNTS, TODAY)
        by_name = {(item.provider, item.name): item for item in assessments}
        self.assertEqual(by_name[("aws", "6kitty")].basis, "alias")
        self.assertEqual(by_name[("aws", "6kitty")].entra_user_id, "id-eunseo")
        self.assertEqual(by_name[("aws", "6kitty")].summary, "사람 계정: Entra 육 은서에 별칭으로 연결.")
        suggestions = iam_c_01.suggest(entra, assessments)
        # display name "Hkksi" normalizes to the same person key as both hkksi accounts
        self.assertEqual(suggestions[("aws", "hkksi")].entra_user_id, "id-park")
        self.assertEqual(suggestions[("github", "hkksi")].action, "link")
        self.assertEqual(suggestions[("aws", "svc-deploy")].action, "service")
        self.assertNotIn(("aws", "nobody"), suggestions)
        self.assertNotIn(("github", "gee1-234"), suggestions)
        self.assertNotIn(("aws", "6kitty"), suggestions)

    def test_a_linked_peer_account_suggests_the_same_person(self) -> None:
        policy = iam_c_01.parse_policy(json.dumps({**POLICY, "aliases": [{"entra": "id-hkksi", "aws": "hkksi"}]}))
        assessments = iam_c_01.assess(policy, [HKKSI, EUNSEO], [account("aws", "hkksi"), account("github", "Hkksi")], TODAY)
        suggestion = iam_c_01.suggest([HKKSI, EUNSEO], assessments)
        self.assertEqual(suggestion, {})  # UPN local part already joins GitHub Hkksi
        policy = iam_c_01.parse_policy(json.dumps({**POLICY, "aliases": [{"entra": "id-hkksi", "aws": "seokhyeon"}]}))
        assessments = iam_c_01.assess(policy, [EntraUser("id-hkksi", "s.hong@corp.example", "", True)],
                                      [account("aws", "seokhyeon"), account("github", "SeokHyeon")], TODAY)
        suggestion = iam_c_01.suggest([EntraUser("id-hkksi", "s.hong@corp.example", "", True)], assessments)
        self.assertEqual(suggestion[("github", "seokhyeon")].entra_user_id, "id-hkksi")
        self.assertIn("같은 이름의 다른 계정", suggestion[("github", "seokhyeon")].reason)

    def test_person_key_groups_case_and_punctuation(self) -> None:
        self.assertEqual(iam_c_01.person_key("Jae-YoonLee"), iam_c_01.person_key("jae_yoonlee"))


class WorkspaceTest(unittest.TestCase):
    def build(self, **overrides):
        values = {
            "saved": None, "secret_policy_raw": "", "entra": [EUNSEO], "github_target": "whs4-GapZer0",
            "providers": {"aws": [account("aws", "6kitty"), account("aws", "hkksi")], "github": [account("github", "Hkksi")]},
            "today": TODAY, "storage_is_ready": True,
        }
        values.update(overrides)
        return identity_join_store.workspace(**values)

    def test_policy_source_precedence_is_database_then_secret_then_recommended(self) -> None:
        self.assertEqual(self.build()["policy_source"], "recommended")
        secret = self.build(secret_policy_raw=json.dumps(POLICY))
        self.assertEqual((secret["policy_source"], secret["version"]), ("connector_secret", 0))
        saved = identity_join_store.SavedPolicy(3, POLICY, "010001000001", datetime(2026, 10, 4, tzinfo=timezone.utc))
        stored = self.build(saved=saved, secret_policy_raw="{}")
        self.assertEqual((stored["policy_source"], stored["version"], stored["updated_at"]), ("database", 3, "2026-10-04T00:00:00Z"))
        self.assertEqual(self.build(secret_policy_raw="not json")["policy_source"], "recommended")

    def test_accounts_carry_group_judgment_and_suggestion(self) -> None:
        result = self.build(secret_policy_raw=json.dumps(POLICY))
        rows = {(row["provider"], row["name"]): row for row in result["accounts"]}
        self.assertEqual(rows[("aws", "6kitty")]["judgment"], "passed")
        self.assertEqual(rows[("aws", "hkksi")]["group"], rows[("github", "Hkksi")]["group"])
        self.assertEqual(rows[("aws", "hkksi")]["judgment"], "failed")
        self.assertIsNone(rows[("aws", "hkksi")]["suggestion"])
        self.assertEqual(result["entra_users"], [{"id": "id-eunseo", "label": "육 은서", "upn": EUNSEO.upn, "enabled": True}])

    def test_source_errors_keep_readable_accounts_visible_but_inconclusive(self) -> None:
        result = self.build(entra="Microsoft Graph 권한이 부족합니다.", providers={"aws": [account("aws", "hkksi")], "github": "GitHub 토큰 오류"})
        self.assertEqual(result["source_errors"], {"entra": "Microsoft Graph 권한이 부족합니다.", "github": "GitHub 토큰 오류"})
        self.assertEqual([(row["name"], row["judgment"]) for row in result["accounts"]], [("hkksi", "inconclusive")])


class CollectionPolicyTest(unittest.TestCase):
    def test_saved_version_wins_and_store_failure_is_reported(self) -> None:
        with patch.object(identity_join_store, "latest_policy_for_collection", return_value='{"saved": true}'), \
             patch.object(live, "_connector_value") as secret:
            self.assertEqual(live.iam_c_01_policy(), ('{"saved": true}', ""))
        secret.assert_not_called()
        with patch.object(identity_join_store, "latest_policy_for_collection", return_value=None), \
             patch.object(live, "_connector_value", return_value='{"secret": true}'):
            self.assertEqual(live.iam_c_01_policy(), ('{"secret": true}', ""))
        with patch.object(identity_join_store, "latest_policy_for_collection", side_effect=identity_join_store.PolicyStoreUnavailable("DB 오류")):
            raw, error = live.iam_c_01_policy()
        self.assertEqual(raw, "")
        self.assertIn("DB 오류", error)

    def test_collection_without_database_configuration_uses_the_secret(self) -> None:
        with patch.object(identity_join_store.db, "is_configured", return_value=False):
            self.assertIsNone(identity_join_store.latest_policy_for_collection())

    def test_unreadable_database_is_a_store_failure(self) -> None:
        @contextmanager
        def broken():
            raise psycopg.OperationalError("down")
            yield  # pragma: no cover
        with patch.object(identity_join_store.db, "is_configured", return_value=True), patch.object(identity_join_store.db, "transaction", broken):
            with self.assertRaises(identity_join_store.PolicyStoreUnavailable):
                identity_join_store.latest_policy_for_collection()


@unittest.skipUnless(pg.ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class IdentityJoinApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture = pg.PostgresCatalogTest("test_catalog_and_workflow_share_canonical_instances")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.client, self.factory = self.fixture.client, self.fixture.factory

        @contextmanager
        def transaction():
            with self.factory() as db:
                db.row_factory = pg.dict_row
                yield db

        for patcher in (
            patch("gapzero.db.transaction", transaction),
            patch("gapzero.db.is_configured", return_value=True),
            patch.object(live, "iam_c_01_sources", return_value=live.IdentityJoinSources(
                [EUNSEO], [account("aws", "6kitty"), account("aws", "hkksi")], [account("github", "6kitty")], "whs4-GapZer0")),
            patch.object(live, "_connector_value", return_value=""),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        created = self.fixture.post("/instances", {"name": "Identity scope", "type": "system", "owner_id": pg.ACTOR})
        self.assertEqual(created.status_code, 201, created.json)
        instance = created.json
        with self.factory() as db:
            rows = db.execute(
                """SELECT ic.id, cc.control_key FROM grc.instance_controls ic
                   JOIN catalog.common_controls cc ON cc.id = ic.common_control_id
                   WHERE ic.instance_id = %s AND cc.control_key IN ('IAM-C-01', 'IAM-C-02')""",
                (instance["id"],),
            ).fetchall()
        controls = {key: control_id for control_id, key in rows}
        self.control, self.other = controls["IAM-C-01"], controls["IAM-C-02"]

    def path(self, suffix: str = "identity-join") -> str:
        return f"/api/v1/instance-controls/{self.control}/{suffix}"

    def save(self, base_version: int, policy: dict, key: str | None = None):
        return self.fixture.post(f"/instance-controls/{self.control}/identity-join-policy-versions",
                                 {"base_version": base_version, "policy": policy}, key)

    def test_workspace_save_replay_conflict_and_collection_use_the_saved_version(self) -> None:
        first = self.client.get(self.path())
        self.assertEqual(first.status_code, 200, first.json)
        validate_schema(first.json, "IdentityJoinWorkspace")
        self.assertEqual((first.json["policy_source"], first.json["version"]), ("recommended", 0))
        self.assertTrue(first.json["permissions"]["can_execute"])
        self.assertEqual({row["name"]: row["judgment"] for row in first.json["accounts"]}, {"6kitty": "failed", "hkksi": "failed"})

        key = str(uuid.uuid4())
        saved = self.save(0, POLICY, key)
        self.assertEqual(saved.status_code, 201, saved.json)
        validate_schema(saved.json, "IdentityJoinPolicyVersionReceipt")
        self.assertEqual(saved.json["version"], 1)
        self.assertEqual(self.save(0, POLICY, key).json, saved.json)  # idempotent replay
        stale = self.save(0, POLICY)
        self.assertEqual(stale.status_code, 409, stale.json)
        invalid = self.save(1, {**POLICY, "join_strategy": "name"})
        self.assertEqual(invalid.status_code, 422, invalid.json)

        after = self.client.get(self.path()).json
        self.assertEqual((after["policy_source"], after["version"]), ("database", 1))
        self.assertEqual({row["name"]: row["judgment"] for row in after["accounts"] if row["provider"] == "aws"}, {"6kitty": "passed", "hkksi": "failed"})
        self.assertEqual(json.loads(identity_join_store.latest_policy_for_collection()), POLICY)

        with self.factory() as db, self.assertRaises(psycopg.errors.RaiseException):
            db.execute("UPDATE testing.identity_join_policy_versions SET version = 9")

    def test_only_the_assignee_saves_and_other_controls_have_no_workspace(self) -> None:
        with self.fixture.client.session_transaction() as session:
            session["actor"] = AuthenticatedActor("reviewer", "reviewer@example.test", "Reviewer").as_session_value()
        self.assertFalse(self.client.get(self.path()).json["permissions"]["can_execute"])
        self.assertEqual(self.save(0, POLICY).status_code, 403)
        other = self.client.get(f"/api/v1/instance-controls/{self.other}/identity-join")
        self.assertEqual(other.status_code, 404, other.json)


if __name__ == "__main__":
    unittest.main()
