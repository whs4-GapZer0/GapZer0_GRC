from __future__ import annotations

import unittest
from datetime import UTC, datetime
import os
from unittest.mock import patch

from gapzero.verification.connectors.information_event import HttpResponse, collect_event_source_freshness, collect_graph_wazuh_correlation, collect_trivy_secret_report, collect_wazuh_endpoint_alerts


CONFIG = {"TRIVY_SECRET_REPORT_URL": "https://reports.example/trivy.json", "ENTRA_TENANT_ID": "tenant", "ENTRA_CLIENT_ID": "id", "ENTRA_CLIENT_SECRET": "secret", "GRAPH_API_URL": "https://graph.example/v1.0", "WAZUH_API_URL": "https://wazuh.example", "WAZUH_API_USERNAME": "user", "WAZUH_API_PASSWORD": "pass"}


class Transport:
    def __init__(self, responses): self.responses, self.requests = list(responses), []
    def __call__(self, request): self.requests.append(request); return self.responses.pop(0)


def response(payload, url="https://reports.example/trivy.json", status=200):
    import json
    return HttpResponse(status, json.dumps(payload).encode(), url)


class InformationEventConnectorTest(unittest.TestCase):
    def test_trivy_secret_finding_is_failed_and_does_not_leak_value(self):
        transport = Transport([response({"Results": [{"Target": "app.py", "Secrets": [{"RuleID": "aws-access-key", "Severity": "HIGH", "Match": "AKIA-SECRET"}]}]})])
        result = collect_trivy_secret_report(CONFIG, transport=transport)
        self.assertEqual(result[0]["judgment"], "failed")
        self.assertNotIn("AKIA-SECRET", str(result)); self.assertEqual(transport.requests[0].method, "GET")

    def test_trivy_bad_schema_and_missing_config_are_inconclusive(self):
        self.assertEqual(collect_trivy_secret_report({}, transport=Transport([]))[0]["connection_state"], "unconnected")
        result = collect_trivy_secret_report(CONFIG, transport=Transport([response({"Results": "bad"})]))
        self.assertEqual(result[0]["judgment"], "inconclusive")

    def test_trivy_reads_the_deployed_connector_secret_when_no_explicit_config_is_given(self):
        secret = {"TRIVY_SECRET_REPORT_URL": CONFIG["TRIVY_SECRET_REPORT_URL"]}
        with patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2", "SECURITY_CONNECTOR_SECRET_ID": "gapzero/security-connectors"}, clear=True), \
             patch("gapzero.verification.connectors.runtime_settings._secret_values", return_value=secret):
            result = collect_trivy_secret_report(transport=Transport([response({"Results": []})]))
        self.assertEqual(result[0]["judgment"], "passed")

    def test_redirect_cross_host_and_provider_error_are_inconclusive(self):
        for item in (response({"Results": []}, "https://other.example/x"), response({}, status=429)):
            self.assertEqual(collect_trivy_secret_report(CONFIG, transport=Transport([item]))[0]["judgment"], "inconclusive")

    def test_wazuh_alerts_are_failed_and_read_after_token(self):
        transport = Transport([response({"data": {"token": "token"}}, "https://wazuh.example/security/user/authenticate"), response({"data": {"affected_items": [{"id": "a1", "agent": {"name": "host"}}]}}, "https://wazuh.example/security/events")])
        result = collect_wazuh_endpoint_alerts(CONFIG, transport=transport, now=datetime(2026, 1, 1, tzinfo=UTC))
        self.assertEqual(result[0]["judgment"], "failed"); self.assertEqual([r.method for r in transport.requests], ["POST", "GET"])

    def test_correlation_and_freshness_require_both_sources(self):
        transport = Transport([response({"access_token": "token"}, "https://login.microsoftonline.com/tenant/oauth2/v2.0/token"), response({"value": [{"userPrincipalName": "alice@example.test"}]}, "https://graph.example/v1.0/auditLogs/signIns"), response({"data": {"token": "wtoken"}}, "https://wazuh.example/security/user/authenticate"), response({"data": {"affected_items": [{"id": "a", "message": "alice@example.test"}]}}, "https://wazuh.example/security/events")])
        result = collect_graph_wazuh_correlation(CONFIG, transport=transport, now=datetime(2026, 1, 1, tzinfo=UTC))
        self.assertEqual(result[0]["judgment"], "failed")
        # A missing Wazuh config means source freshness is not a pass.
        fresh = collect_event_source_freshness({k:v for k,v in CONFIG.items() if not k.startswith("WAZUH_")}, transport=Transport([]))
        self.assertEqual(fresh[0]["judgment"], "inconclusive")
