import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from auth import AuthenticatedActor, LoginStart
from app import (
    HTTP_METHODS,
    OPENAPI_ROUTE,
    SWAGGER_ROUTE,
    create_app,
    flask_path,
    load_openapi,
)


ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = ROOT / "docs" / "gapzero-openapi-v1.yaml"


class FakeAuthenticator:
    def __init__(self, actor: AuthenticatedActor | None = None) -> None:
        self.actor = actor or AuthenticatedActor(
            subject="member@gapzero.internal",
            email="member@gapzero.internal",
            display_name="GapZer0 Member",
        )
        self.last_relay_state: str | None = None
        self.last_request_id: str | None = None

    def start_login(self, relay_state: str) -> LoginStart:
        self.last_relay_state = relay_state
        return LoginStart(
            request_id="saml-request-123",
            redirect_url="https://identity.example.test/sso",
        )

    def authenticate_response(self, saml_response: str, request_id: str) -> AuthenticatedActor:
        if saml_response != "signed-response" or request_id != "saml-request-123":
            raise AssertionError("Unexpected test SAML response")
        self.last_request_id = request_id
        return self.actor


class ApiBootstrapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.authenticator = FakeAuthenticator()
        cls.app = create_app(
            SPEC_PATH,
            config={
                "TESTING": True,
                "SESSION_SECRET": "test-session-secret",
                "AUTH_ALLOWED_EMAIL_DOMAINS": "gapzero.internal",
                "AUTH_EXPECTED_ORIGIN": "https://gapzero.test",
            },
            authenticator=cls.authenticator,
        )

    def setUp(self) -> None:
        self.client = self.app.test_client()

    def sign_in(self) -> None:
        with self.client.session_transaction() as browser_session:
            browser_session["actor"] = self.authenticator.actor.as_session_value()

    def test_openapi_document_is_served(self) -> None:
        self.sign_in()
        response = self.client.get(OPENAPI_ROUTE)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"openapi: 3.1.1", response.data)
        response.close()

    def test_swagger_ui_is_served(self) -> None:
        self.sign_in()
        response = self.client.get(f"{SWAGGER_ROUTE}/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"GapZer0 GRC API", response.data)

        # The API contract is OpenAPI 3.1.1.  Swagger UI 4.x renders that
        # document as invalid, so keep the compatible UI bundle pinned and
        # verify that the served asset is the expected major version.
        version_response = self.client.get(f"{SWAGGER_ROUTE}/VERSION")
        self.assertEqual(version_response.status_code, 200)
        self.assertEqual(version_response.data.strip(), b"v5.32.6")
        version_response.close()

    def test_every_documented_operation_is_registered(self) -> None:
        documented = load_openapi(SPEC_PATH)["paths"]
        rules = {(rule.rule, method) for rule in self.app.url_map.iter_rules() for method in rule.methods}

        for path, path_item in documented.items():
            expected_path = flask_path(path)

            for method, operation in path_item.items():
                if method.lower() not in HTTP_METHODS:
                    continue
                self.assertIsInstance(operation, dict)
                self.assertIn((expected_path, method.upper()), rules)

    def test_route_contract_contains_exactly_the_documented_operations(self) -> None:
        document = load_openapi(SPEC_PATH)
        expected = {
            (flask_path(path), method.upper())
            for path, path_item in document["paths"].items()
            for method in path_item
            if method.lower() in HTTP_METHODS
        }
        operation_ids = {
            operation["operationId"]
            for path_item in document["paths"].values()
            for method, operation in path_item.items()
            if method.lower() in HTTP_METHODS
        }
        documented_methods = {method for _, method in expected}
        actual = {
            (rule.rule, method)
            for rule in self.app.url_map.iter_rules()
            if rule.endpoint in operation_ids
            for method in rule.methods
            if method in documented_methods
        }

        self.assertEqual(len(expected), 85)
        self.assertSetEqual(actual, expected)

    def test_scaffold_route_returns_501_with_operation_id(self) -> None:
        self.sign_in()
        response = self.client.get(flask_path("/instances"))

        self.assertEqual(response.status_code, 501)
        self.assertEqual(response.json["operation_id"], "listInstances")

    def test_unauthenticated_api_and_docs_are_not_exposed(self) -> None:
        api_response = self.client.get(flask_path("/instances"))
        docs_response = self.client.get(f"{SWAGGER_ROUTE}/")

        self.assertEqual(api_response.status_code, 401)
        self.assertEqual(docs_response.status_code, 401)

    def test_local_postgres_demo_is_loopback_only_and_uses_its_fixed_identity(self) -> None:
        app = create_app(
            SPEC_PATH,
            config={
                "TESTING": True,
                "LOCAL_POSTGRES_DEMO": True,
                "LOCAL_POSTGRES_DEMO_EMAIL": "eunseo@example.test",
                "LOCAL_POSTGRES_DEMO_NAME": "은서",
            },
        )
        client = app.test_client()

        local = client.get("/api/auth/session")
        self.assertEqual(local.status_code, 200)
        self.assertEqual(local.json["email"], "eunseo@example.test")
        blocked = client.get(
            "/api/auth/session", environ_overrides={"REMOTE_ADDR": "10.0.0.1"}
        )
        self.assertEqual(blocked.status_code, 403)

    def test_login_round_trip_creates_a_private_session(self) -> None:
        start = self.client.get("/api/auth/login?return_to=/instances")
        self.assertEqual(start.status_code, 302)
        self.assertEqual(start.location, "https://identity.example.test/sso")

        with self.client.session_transaction() as browser_session:
            relay_state = browser_session["saml_relay_state"]
            self.assertEqual(browser_session["saml_request_id"], "saml-request-123")

        complete = self.client.post(
            "/api/auth/acs",
            data={"SAMLResponse": "signed-response", "RelayState": relay_state},
        )
        self.assertEqual(complete.status_code, 303)
        self.assertEqual(complete.location, "/instances")

        session_response = self.client.get("/api/auth/session")
        self.assertEqual(session_response.status_code, 200)
        self.assertEqual(session_response.json["email"], "member@gapzero.internal")

    def test_mismatched_relay_state_is_rejected(self) -> None:
        self.client.get("/api/auth/login")

        response = self.client.post(
            "/api/auth/acs",
            data={"SAMLResponse": "signed-response", "RelayState": "tampered"},
        )

        self.assertEqual(response.status_code, 400)

    def test_authenticated_state_change_requires_the_gapzero_origin(self) -> None:
        self.sign_in()

        rejected = self.client.post("/api/auth/logout")
        accepted = self.client.post(
            "/api/auth/logout", headers={"Origin": "https://gapzero.test"}
        )

        self.assertEqual(rejected.status_code, 403)
        self.assertEqual(accepted.status_code, 204)

    def test_external_return_url_is_rejected(self) -> None:
        response = self.client.get(
            "/api/auth/login?return_to=https://outside.example/steal-session"
        )
        self.assertEqual(response.status_code, 302)

        with self.client.session_transaction() as browser_session:
            relay_state = browser_session["saml_relay_state"]

        complete = self.client.post(
            "/api/auth/acs",
            data={"SAMLResponse": "signed-response", "RelayState": relay_state},
        )
        self.assertEqual(complete.status_code, 303)
        self.assertEqual(complete.location, "/")

    def test_identity_outside_app_allowlist_is_rejected(self) -> None:
        denied_authenticator = FakeAuthenticator(
            AuthenticatedActor(
                subject="outsider@example.net",
                email="outsider@example.net",
                display_name="Outsider",
            )
        )
        denied_app = create_app(
            SPEC_PATH,
            config={
                "TESTING": True,
                "SESSION_SECRET": "test-session-secret",
                "AUTH_ALLOWED_EMAIL_DOMAINS": "gapzero.internal",
                "AUTH_EXPECTED_ORIGIN": "https://gapzero.test",
            },
            authenticator=denied_authenticator,
        )
        denied_client = denied_app.test_client()
        denied_client.get("/api/auth/login")
        with denied_client.session_transaction() as browser_session:
            relay_state = browser_session["saml_relay_state"]

        response = denied_client.post(
            "/api/auth/acs",
            data={"SAMLResponse": "signed-response", "RelayState": relay_state},
        )

        self.assertEqual(response.status_code, 403)

    def test_missing_saml_configuration_fails_closed(self) -> None:
        unavailable_app = create_app(
            SPEC_PATH,
            config={"TESTING": True, "SESSION_SECRET": "test-session-secret"},
        )
        unavailable_client = unavailable_app.test_client()

        login_response = unavailable_client.get("/api/auth/login")
        api_response = unavailable_client.get(flask_path("/instances"))

        self.assertEqual(login_response.status_code, 503)
        self.assertEqual(api_response.status_code, 401)

    def test_deploy_settings_can_be_read_from_mounted_files(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            session_secret_file = directory / "session-secret"
            allowed_domains_file = directory / "allowed-domains"
            session_secret_file.write_text("file-backed-session-secret\n", encoding="utf-8")
            allowed_domains_file.write_text("gapzero.internal\n", encoding="utf-8")

            file_app = create_app(
                SPEC_PATH,
                config={
                    "TESTING": True,
                    "SESSION_SECRET_FILE": str(session_secret_file),
                    "AUTH_ALLOWED_EMAIL_DOMAINS_FILE": str(allowed_domains_file),
                },
                authenticator=FakeAuthenticator(),
            )

        self.assertEqual(file_app.secret_key, "file-backed-session-secret")
        self.assertEqual(file_app.config["AUTH_ALLOWED_EMAIL_DOMAINS"], {"gapzero.internal"})


if __name__ == "__main__":
    unittest.main()
