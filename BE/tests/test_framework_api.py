"""HTTP boundary tests. These do not substitute for PostgreSQL integration tests."""

import unittest
from pathlib import Path
from unittest.mock import Mock

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

from app import create_app
from test_app import FakeAuthenticator
from framework_api import (
    CatalogAccess, CatalogAccessError, CatalogUnavailable, FrameworkReader,
    decode_cursor, encode_cursor,
)


ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = ROOT / "docs" / "gapzero-openapi-v1.yaml"
SPEC = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))
REGISTRY = Registry().with_resource(
    "urn:gapzero:api", Resource.from_contents(SPEC, default_specification=DRAFT202012)
)


def catalog_test_app(config=None):
    return create_app(config={
        "TESTING": True,
        "SESSION_SECRET": "catalog-test-session-secret",
        "AUTH_ALLOWED_EMAIL_DOMAINS": "gapzero.internal",
        "PRINCIPAL_RESOLVER": lambda actor: {"actor_id":"010001000001", "roles":[], "instance_ids":[]},
        **(config or {}),
    }, authenticator=FakeAuthenticator())


def signed_in_client(app):
    client = app.test_client()
    with client.session_transaction() as browser_session:
        browser_session["actor"] = FakeAuthenticator().actor.as_session_value()
    return client


def validate_schema(value, name):
    Draft202012Validator(
        {"$ref": f"urn:gapzero:api#/components/schemas/{name}"},
        registry=REGISTRY, format_checker=FormatChecker(),
    ).validate(value)


def metadata(resource_id):
    return {
        "id": resource_id, "created_at": "2026-09-25T00:00:00Z",
        "updated_at": "2026-09-25T00:00:00Z", "created_by": "010001000001",
        "updated_by": "010001000001", "record_version": 1,
    }


def framework(resource_id="040001000001"):
    return {
        **metadata(resource_id), "framework_key": "gapzero", "title": "GapZer0",
        "authority": "GapZer0", "latest_release_id": "050001000001",
        "releases": [{"id": "050001000001", "version": "0.1", "status": "published",
                      "source_published_at": "2026-09-25", "effective_at": "2026-09-25"}],
    }


def release():
    return {
        **metadata("050001000001"), "framework_id": "040001000001", "version": "0.1",
        "source_uri": "https://example.org/test-fixtures/framework-v0.1.xlsx",
        "source_published_at": "2026-09-25", "effective_at": "2026-09-25",
        "content_digest": "sha256:" + "a" * 64, "status": "published",
        "common_control_count": 1,
        "common_controls": [{
            "id": "080001000001", "control_key": "GOV-C-01", "control_class": "common",
            "title": "전략 결과 검토·방향 조정", "statement": "시험용 운영 문장",
            "domain": "Governance", "responsible_role": "최고경영자(CEO) / 경영진",
            "mapped_isms_p_items": ["1.4.2", "1.1.1"], "mapped_csf_items": ["GV.OV-01"],
            "instance_control_count": 0,
        }],
    }


class FrameworkHttpTest(unittest.TestCase):
    def test_new_routes_fail_closed_and_sanitize_repository_errors(self):
        paths = ["/api/v1/framework-releases/050001000001/080001000001",
                 "/api/v1/framework-releases/050001000001/080001000001/instance-controls"]
        for path in paths:
            self.assertEqual(self.app.test_client().get(path).status_code, 401)
        self.authenticate.side_effect = CatalogAccessError(403)
        for path in paths:
            self.assertEqual(self.client.get(path).status_code, 403)
        self.reader.get_control.assert_not_called()
        self.reader.list_instance_controls.assert_not_called()
        self.authenticate.side_effect = None
        self.reader.get_control.side_effect = CatalogUnavailable("private database password")
        self.reader.list_instance_controls.side_effect = CatalogUnavailable("private database password")
        for path in paths:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("password", response.get_data(as_text=True))
        self.app.config["CATALOG_AUTHENTICATE"] = None
        for path in paths:
            self.assertEqual(self.client.get(path).json["code"], "CATALOG_NOT_CONFIGURED")

    def setUp(self):
        self.reader = Mock(spec=FrameworkReader)
        self.access = CatalogAccess("organization-a", ("030001000001",))
        self.authenticate = Mock(return_value=self.access)
        self.app = catalog_test_app(config={
            "TESTING": True, "FRAMEWORK_READER": self.reader,
            "CATALOG_AUTHENTICATE": self.authenticate,
        })
        self.client = signed_in_client(self.app)

    def test_list_exposes_release_history_and_latest_id(self):
        self.reader.list_frameworks.return_value = [framework()]
        response = self.client.get("/api/v1/frameworks")
        self.assertEqual(response.status_code, 200)
        validate_schema(response.json, "FrameworkPage")
        self.assertEqual(response.json["data"][0]["latest_release_id"], "050001000001")
        self.assertIsNone(response.json["page"]["next_cursor"])
        self.reader.list_frameworks.assert_called_once_with(self.access, after=None, limit=51)

    def test_keyset_pagination_uses_one_lookahead_and_continues_after_last_row(self):
        self.reader.list_frameworks.return_value = [framework(), framework("040001000002")]
        first = self.client.get("/api/v1/frameworks?limit=1")
        cursor = first.json["page"]["next_cursor"]
        self.assertEqual(len(first.json["data"]), 1)
        self.assertEqual(decode_cursor(cursor), "040001000001")
        self.reader.list_frameworks.return_value = [framework("040001000002")]
        second = self.client.get("/api/v1/frameworks", query_string={"limit": 1, "cursor": cursor})
        self.reader.list_frameworks.assert_called_with(self.access, after="040001000001", limit=2)
        self.assertIsNone(second.json["page"]["next_cursor"])

    def test_empty_list_and_framework_without_published_release(self):
        self.reader.list_frameworks.return_value = []
        response = self.client.get("/api/v1/frameworks")
        self.assertEqual(response.json, {"data": [], "page": {"limit": 50, "next_cursor": None}})
        item = framework()
        item.update(latest_release_id=None, releases=[])
        self.reader.list_frameworks.return_value = [item]
        validate_schema(self.client.get("/api/v1/frameworks").json, "FrameworkPage")

    def test_invalid_pagination_never_reaches_reader(self):
        for query in ("limit=0", "limit=101", "limit=-1", "limit=1.5", "limit=x",
                      "limit=", "limit=1&limit=2", "cursor=", "cursor=garbage",
                      "cursor=a&cursor=b", "cursor=" + "x" * 129):
            with self.subTest(query=query):
                response = self.client.get("/api/v1/frameworks?" + query)
                self.assertEqual(response.status_code, 400)
                validate_schema(response.json, "Problem")
        self.reader.list_frameworks.assert_not_called()

    def test_invalid_cursor_resource_type_is_rejected(self):
        bad_cursor = encode_cursor("050001000001")
        response = self.client.get("/api/v1/frameworks", query_string={"cursor": bad_cursor})
        self.assertEqual(response.status_code, 400)

    def test_release_returns_statement_and_preserves_numeric_ids_as_strings(self):
        payload = release()
        self.reader.get_release.return_value = payload
        response = self.client.get("/api/v1/framework-releases/050001000001")
        self.assertEqual(response.status_code, 200)
        validate_schema(response.json, "FrameworkRelease")
        self.assertEqual(response.json, payload)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertNotIn("ETag", response.headers)
        self.reader.get_release.assert_called_once_with(self.access, "050001000001")

    def test_empty_release_is_not_not_found(self):
        payload = release()
        payload.update(common_controls=[], common_control_count=0)
        self.reader.get_release.return_value = payload
        response = self.client.get("/api/v1/framework-releases/050001000001")
        self.assertEqual(response.status_code, 200)
        validate_schema(response.json, "FrameworkRelease")

    def test_missing_or_inaccessible_release_returns_404(self):
        self.reader.get_release.return_value = None
        response = self.client.get("/api/v1/framework-releases/050001000001")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.content_type, "application/problem+json")
        validate_schema(response.json, "Problem")

    def test_invalid_release_id_never_reaches_reader(self):
        for resource_id in ("GOV-C-01", "50001000001", "080001000001", "0500010000010", "０５０００１０００００１"):
            with self.subTest(resource_id=resource_id):
                response = self.client.get("/api/v1/framework-releases/" + resource_id)
                self.assertEqual(response.status_code, 400)
        self.reader.get_release.assert_not_called()

    def test_unconfigured_integration_fails_closed(self):
        client = signed_in_client(catalog_test_app(config={"CATALOG_AUTHENTICATE": None}))
        for path in ("/api/v1/frameworks", "/api/v1/framework-releases/050001000001"):
            response = client.get(path, headers={"Authorization": "Bearer unverified", "X-Organization-Id": "other"})
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json["code"], "CATALOG_NOT_CONFIGURED")
            validate_schema(response.json, "Problem")

    def test_unverified_context_fails_closed(self):
        self.authenticate.return_value = {"organization_id": "forged"}
        self.assertEqual(self.client.get("/api/v1/frameworks").status_code, 503)
        self.reader.list_frameworks.assert_not_called()

    def test_catalog_routes_keep_remote_saml_session_requirement(self):
        anonymous = self.app.test_client()
        for path in ("/api/v1/frameworks", "/api/v1/framework-releases/050001000001"):
            response = anonymous.get(path)
            self.assertEqual(response.status_code, 401)
        self.authenticate.assert_not_called()
        self.reader.list_frameworks.assert_not_called()
        self.reader.get_release.assert_not_called()

    def test_authentication_and_authorization_failures_do_not_query_database(self):
        for status in (401, 403):
            self.authenticate.side_effect = CatalogAccessError(status)
            for path in ("/api/v1/frameworks", "/api/v1/framework-releases/050001000001"):
                response = self.client.get(path)
                self.assertEqual(response.status_code, status)
                validate_schema(response.json, "Problem")
        self.reader.list_frameworks.assert_not_called()
        self.reader.get_release.assert_not_called()

    def test_caller_headers_cannot_override_verified_context(self):
        self.reader.get_release.return_value = release()
        self.client.get("/api/v1/framework-releases/050001000001", headers={"X-Organization-Id": "other"})
        self.reader.get_release.assert_called_once_with(self.access, "050001000001")

    def test_database_errors_do_not_expose_connection_details(self):
        self.reader.list_frameworks.side_effect = CatalogUnavailable("secret database password")
        self.reader.get_release.side_effect = CatalogUnavailable("secret database password")
        for path in ("/api/v1/frameworks", "/api/v1/framework-releases/050001000001"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("secret", response.get_data(as_text=True))
            validate_schema(response.json, "Problem")


class OpenApiContractTest(unittest.TestCase):
    def test_every_local_reference_resolves(self):
        def walk(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    if key == "$ref" and child.startswith("#/"):
                        target = SPEC
                        for part in child[2:].split("/"):
                            target = target[part.replace("~1", "/").replace("~0", "~")]
                    else:
                        walk(child)
            elif isinstance(value, list):
                for child in value:
                    walk(child)
        walk(SPEC)

    def test_yaml_has_no_duplicate_keys(self):
        class UniqueLoader(yaml.SafeLoader):
            pass
        def construct_mapping(loader, node, deep=False):
            result = {}
            for key_node, value_node in node.value:
                key = loader.construct_object(key_node, deep=deep)
                if key in result:
                    raise AssertionError(f"Duplicate YAML key: {key}")
                result[key] = loader.construct_object(value_node, deep=deep)
            return result
        UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct_mapping)
        yaml.load(SPEC_PATH.read_text(encoding="utf-8"), Loader=UniqueLoader)


if __name__ == "__main__":
    unittest.main()
