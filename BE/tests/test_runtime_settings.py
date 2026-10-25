import unittest
from unittest.mock import patch

from gapzero.verification import live
from gapzero.verification.connectors import runtime_settings, vulnerability_supplier


SECRETS = {
    "gapzero/security-connectors": {"GITHUB_TOKEN": "gh", "NETBOX_API_URL": "https://stale.example", "OSM_API_KEY": "osm"},
    "gapzero/wazuh-connector": {"WAZUH_API_URL": "https://10.0.0.4:55000", "GITHUB_TOKEN": "ignored"},
    "gapzero/connector-lab": {"NETBOX_API_URL": "https://10.0.0.5:8443", "DEPENDENCY_TRACK_URL": "https://10.0.0.5:8444",
                              "GITHUB_TOKEN": "ignored"},
}
WITH_LAB = {"AWS_REGION": "ap-northeast-2", "SECURITY_CONNECTOR_SECRET_ID": "gapzero/security-connectors",
            "WAZUH_CONNECTOR_SECRET_ID": "gapzero/wazuh-connector", "LAB_CONNECTOR_SECRET_ID": "gapzero/connector-lab"}


def secret_values(variable="SECURITY_CONNECTOR_SECRET_ID"):
    import os

    return dict(SECRETS.get(os.environ.get(variable, ""), {}))


class LabRoutingTest(unittest.TestCase):
    def test_lab_keys_come_only_from_the_lab_secret(self):
        with patch.dict("os.environ", WITH_LAB, clear=True), patch.object(runtime_settings, "_secret_values", side_effect=secret_values):
            merged = runtime_settings.values()
        self.assertEqual(merged["NETBOX_API_URL"], "https://10.0.0.5:8443")
        self.assertEqual(merged["DEPENDENCY_TRACK_URL"], "https://10.0.0.5:8444")
        self.assertEqual(merged["GITHUB_TOKEN"], "gh")
        self.assertEqual(merged["WAZUH_API_URL"], "https://10.0.0.4:55000")

    def test_without_a_lab_secret_everything_stays_in_the_shared_one(self):
        environ = {key: value for key, value in WITH_LAB.items() if key != "LAB_CONNECTOR_SECRET_ID"}
        with patch.dict("os.environ", environ, clear=True), patch.object(runtime_settings, "_secret_values", side_effect=secret_values):
            self.assertEqual(runtime_settings.values()["NETBOX_API_URL"], "https://stale.example")
            self.assertEqual(runtime_settings.secret_variable_for("NETBOX_API_URL"), "SECURITY_CONNECTOR_SECRET_ID")
        with patch.dict("os.environ", WITH_LAB, clear=True):
            self.assertEqual(runtime_settings.secret_variable_for("THINGSBOARD_API_URL"), "LAB_CONNECTOR_SECRET_ID")
            self.assertEqual(runtime_settings.secret_variable_for("PHYSICAL_DOOR_BINDINGS_JSON"), "LAB_CONNECTOR_SECRET_ID")
            self.assertEqual(runtime_settings.secret_variable_for("OSM_API_KEY"), "SECURITY_CONNECTOR_SECRET_ID")

    def test_live_and_supplier_collectors_read_each_key_from_its_secret(self):
        def connector(variable="SECURITY_CONNECTOR_SECRET_ID"):
            return secret_values(variable)

        with patch.dict("os.environ", WITH_LAB, clear=True), patch.object(live, "_connector_secret_values", side_effect=connector):
            self.assertEqual(live._configured("NETBOX_API_URL", "GITHUB_TOKEN"), ("https://10.0.0.5:8443", "gh"))
            self.assertEqual(live._connector_value("WAZUH_API_URL"), "https://10.0.0.4:55000")

        class Client:
            def get_secret_value(self, SecretId):  # noqa: N803 - boto3 keyword
                import json

                return {"SecretString": json.dumps(SECRETS[SecretId])}

        with patch.dict("os.environ", WITH_LAB, clear=True), patch.object(vulnerability_supplier, "_aws_client", return_value=Client()):
            self.assertEqual(vulnerability_supplier._configured("DEPENDENCY_TRACK_URL", "OSM_API_KEY"), ("https://10.0.0.5:8444", "osm"))
            self.assertEqual(vulnerability_supplier._optional_configured("DEPENDENCY_TRACK_CA_BUNDLE"), "")


if __name__ == "__main__":
    unittest.main()
