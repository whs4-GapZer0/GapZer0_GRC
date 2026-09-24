import unittest
from pathlib import Path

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


class ApiBootstrapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = create_app(SPEC_PATH)
        cls.client = cls.app.test_client()

    def test_openapi_document_is_served(self) -> None:
        response = self.client.get(OPENAPI_ROUTE)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"openapi: 3.1.1", response.data)
        response.close()

    def test_swagger_ui_is_served(self) -> None:
        response = self.client.get(f"{SWAGGER_ROUTE}/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"GapZer0 GRC API", response.data)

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

        self.assertEqual(len(expected), 26)
        self.assertSetEqual(actual, expected)

    def test_scaffold_route_returns_501_with_operation_id(self) -> None:
        response = self.client.get(flask_path("/instances"))

        self.assertEqual(response.status_code, 501)
        self.assertEqual(response.json["operation_id"], "listInstances")


if __name__ == "__main__":
    unittest.main()
