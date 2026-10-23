import unittest
from uuid import uuid4
from unittest.mock import MagicMock, patch
from types import SimpleNamespace
from integration_auth import resolve_principal, ApplicationAccountError
import test_domain_api
from auth import AuthenticatedActor


class AccountLinkTest(unittest.TestCase):
    def resolve(self, users, roles=None, grants=None, email="Member@Example.test"):
        cursor = MagicMock()
        instances = [{"id": "030001000001"}, {"id": "030001000002"}]
        # The lock-free lookup, then (unless it settles the request) the locked one.
        fast = all(user.get("display_name") == "Member" and user.get("status") == "active" for user in users) and len(users) == 1
        cursor.fetchall.side_effect = [users, instances] if fast else [users, users, instances]
        db = MagicMock()
        db.__enter__.return_value = db
        db.cursor.return_value.__enter__.return_value = cursor
        with patch("framework_repository.application_connection", return_value=db):
            value = resolve_principal(SimpleNamespace(email=email, display_name="Member"))
        return value, cursor

    def test_first_access_registers_without_any_write_role(self):
        principal, cursor = self.resolve([])
        self.assertRegex(principal["actor_id"], r"^01[0-9]{10}$")
        self.assertEqual(principal["roles"], [])
        self.assertEqual(principal["instance_roles"], {})
        self.assertEqual(len(principal["instance_ids"]), 2)
        inserts = [call for call in cursor.execute.call_args_list if "INSERT" in call.args[0]]
        self.assertEqual(len(inserts), 1)
        self.assertIn("INSERT INTO iam.users", inserts[0].args[0])
        self.assertEqual(inserts[0].args[1][1], "member@example.test")

    def test_existing_account_ignores_legacy_scoped_roles(self):
        principal, cursor = self.resolve([{"id":"existing","status":"active"}], grants=[{"instance_id":"030001000001","role_key":"control_owner"}])
        self.assertEqual(principal["actor_id"], "existing")
        self.assertEqual(principal["instance_roles"], {})
        self.assertFalse(any("role_assignments" in call.args[0] for call in cursor.execute.call_args_list))
        self.assertFalse(any("INSERT" in call.args[0] for call in cursor.execute.call_args_list))

    def test_existing_admin_grant_is_not_an_execution_bypass(self):
        principal, _ = self.resolve([{"id":"admin","status":"active"}],roles=[{"role_key":"tenant_admin"}])
        self.assertEqual(principal["roles"], [])

    def test_verified_saml_membership_refreshes_the_local_directory(self):
        principal, cursor = self.resolve([{"id":"inactive","status":"inactive"}])
        self.assertEqual(principal["actor_id"], "inactive")
        self.assertTrue(any("status='active'" in call.args[0] for call in cursor.execute.call_args_list))

    def test_current_active_account_skips_the_registration_lock(self):
        principal, cursor = self.resolve([{"id": "steady", "status": "active", "display_name": "Member"}])
        self.assertEqual(principal["actor_id"], "steady")
        self.assertEqual(len(principal["instance_ids"]), 2)
        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertFalse(any("advisory" in sql or "UPDATE" in sql or "INSERT" in sql for sql in statements))

    def test_renamed_account_still_refreshes_under_the_lock(self):
        _, cursor = self.resolve([{"id": "renamed", "status": "active", "display_name": "Old name"}])
        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertTrue(any("advisory" in sql for sql in statements))
        self.assertTrue(any("UPDATE iam.users" in sql for sql in statements))

    def test_normalized_duplicates_fail_closed(self):
        with self.assertRaises(ApplicationAccountError):
            self.resolve([{"id":"one","status":"active"},{"id":"two","status":"inactive"}])

    def test_email_whitespace_is_normalized(self):
        _, cursor = self.resolve([],email="  MEMBER@example.test  ")
        lookup = next(call for call in cursor.execute.call_args_list if "btrim" in call.args[0])
        self.assertEqual(lookup.args[1], ("member@example.test",))


class SignedInAccessTest(unittest.TestCase):
    def setUp(self):
        self.fixture = test_domain_api.DomainApiTest()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.app = self.fixture.app
        self.resolver = MagicMock(return_value={"actor_id":"100000000001","roles":[],"instance_ids":["030001000001","030001000002"],"instance_roles":{}})
        self.app.config.update(LOCAL_DEMO=False, SESSION_SECRET="test", AUTH_ALLOWED_SUBJECTS=set(), AUTH_ALLOWED_EMAIL_DOMAINS={"example.test"}, PRINCIPAL_RESOLVER=self.resolver, AUTH_EXPECTED_ORIGIN="https://gapzero.test")
        self.app.secret_key = "test"
        self.client = self.app.test_client()

    def sign_in(self, email="member@example.test"):
        with self.client.session_transaction() as session:
            session["actor"] = AuthenticatedActor("subject",email,"Member").as_session_value()

    def test_anonymous_request_never_provisions(self):
        self.assertEqual(self.client.get("/api/v1/instances").status_code,401)
        self.resolver.assert_not_called()

    def test_unapproved_session_never_provisions(self):
        self.sign_in("outsider@invalid.test")
        self.assertEqual(self.client.get("/api/v1/instances").status_code,401)
        self.resolver.assert_not_called()

    def test_member_can_list_and_invalid_workflow_payloads_are_rejected(self):
        self.sign_in()
        response = self.client.get("/api/v1/instances")
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(len(response.json["data"]),4)
        for path in ("issues","exceptions","evidence-upload"):
            response = self.client.post("/api/v1/"+path,json={},headers={"Origin":"https://gapzero.test"})
            self.assertEqual(response.status_code, 422, (path,response.json))

    def test_member_can_create_and_replay_without_admin_role(self):
        self.sign_in()
        body = {"name": "Member instance", "type": "service", "owner_id": "100000000001"}
        headers = {"Origin": "https://gapzero.test", "Idempotency-Key": str(uuid4())}
        response = self.client.post("/api/v1/instances", json=body, headers=headers)
        self.assertEqual(response.status_code, 201, response.json)
        self.assertGreater(response.json["initial_provisioning"]["provisioned_instance_control_count"], 0)
        replay = self.client.post("/api/v1/instances", json=body, headers=headers)
        self.assertEqual(replay.status_code, 201, replay.json)
        self.assertEqual(replay.json, response.json)

    def test_create_rejects_anonymous_unapproved_and_inactive_users(self):
        headers = {"Origin": "https://gapzero.test", "Idempotency-Key": str(uuid4())}
        self.assertEqual(self.client.post("/api/v1/instances", json={}, headers=headers).status_code, 401)
        self.sign_in("outsider@invalid.test")
        self.assertEqual(self.client.post("/api/v1/instances", json={}, headers=headers).status_code, 401)
        self.resolver.assert_not_called()
        self.sign_in()
        self.resolver.side_effect = ApplicationAccountError("This application account is inactive.")
        self.assertEqual(self.client.post("/api/v1/instances", json={}, headers=headers).status_code, 403)

    def test_member_create_still_requires_trusted_origin(self):
        self.sign_in()
        response = self.client.post("/api/v1/instances", json={}, headers={"Origin": "https://outside.test"})
        self.assertEqual(response.status_code, 403)

    def test_account_error_is_clear(self):
        self.sign_in()
        self.resolver.side_effect = ApplicationAccountError("This application account is inactive.")
        response = self.client.get("/api/v1/instances")
        self.assertEqual(response.status_code,403)
        self.assertIn("inactive",response.json["detail"])

if __name__ == "__main__":
    unittest.main()
