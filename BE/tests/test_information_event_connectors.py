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


class _S3Body:
    def __init__(self, body): self.body, self.closed = body, False
    def read(self, limit): return self.body[:limit]
    def close(self): self.closed = True


class _S3Client:
    def __init__(self, response=None, error=None): self.response, self.error, self.request = response, error, None
    def get_object(self, **kwargs):
        self.request = kwargs
        if self.error: raise self.error
        return self.response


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

    def test_trivy_reads_a_private_versioned_s3_report_without_storing_secret_text(self):
        import json
        uri = "s3://gapzero-evidence/evidence/trivy/secret/latest.json"
        body = _S3Body(json.dumps({"Results": [{"Target": "app.py", "Secrets": [{"RuleID": "aws-access-key", "Severity": "HIGH", "Match": "AKIA-SECRET"}]}]}).encode())
        client = _S3Client({"Body": body, "VersionId": "version-1"})
        result = collect_trivy_secret_report({"TRIVY_SECRET_REPORT_S3_URI": uri}, s3_client=client)
        self.assertEqual(client.request, {"Bucket": "gapzero-evidence", "Key": "evidence/trivy/secret/latest.json"})
        self.assertTrue(body.closed)
        self.assertEqual(result[0]["judgment"], "failed")
        self.assertIn("?versionId=version-1#app.py/aws-access-key", result[0]["reference"])
        self.assertNotIn("AKIA-SECRET", str(result))

    def test_trivy_s3_source_rejects_invalid_or_unavailable_locations(self):
        invalid = collect_trivy_secret_report({"TRIVY_SECRET_REPORT_S3_URI": "https://reports.example/trivy.json"}, s3_client=_S3Client())
        self.assertEqual(invalid[0]["connection_state"], "unavailable")
        unavailable = collect_trivy_secret_report({"TRIVY_SECRET_REPORT_S3_URI": "s3://gapzero-evidence/evidence/trivy/secret/latest.json"}, s3_client=_S3Client(error=OSError("offline")))
        self.assertEqual(unavailable[0]["judgment"], "inconclusive")
        conflicting = collect_trivy_secret_report(CONFIG | {"TRIVY_SECRET_REPORT_S3_URI": "s3://gapzero-evidence/evidence/trivy/secret/latest.json"}, s3_client=_S3Client())
        self.assertEqual(conflicting[0]["connection_state"], "unconnected")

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

class DefaultTransportTest(unittest.TestCase):
    """The real transport must build its opener; a TypeError here failed IEM-C-01/05 in production."""

    def test_default_transport_verifies_tls_through_an_https_handler(self) -> None:
        from gapzero.verification.connectors import information_event

        class Response:
            status = 200
            url = "https://graph.microsoft.com/v1.0/users"

            def read(self, limit):
                return b'{"value": []}'

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        captured = {}

        class Opener:
            def open(self, request, timeout):
                captured["timeout"] = timeout
                return Response()

        def fake_build_opener(*handlers, **kwargs):
            captured["handlers"], captured["kwargs"] = handlers, kwargs
            return Opener()

        default_context = object()
        handler = object()
        with patch.object(information_event, "build_opener", side_effect=fake_build_opener), \
             patch.object(information_event.ssl, "create_default_context", return_value=default_context), \
             patch.object(information_event, "HTTPSHandler", return_value=handler) as https_handler:
            response = information_event._default_transport(
                information_event.HttpRequest("GET", "https://graph.microsoft.com/v1.0/users", {})
            )

        self.assertEqual(response.status, 200)
        self.assertEqual(captured["kwargs"], {})
        https_handler.assert_called_once_with(context=default_context)
        self.assertIn(handler, captured["handlers"])

    def test_real_build_opener_accepts_the_transport_handlers(self) -> None:
        import ssl
        from urllib.request import HTTPSHandler, build_opener
        from gapzero.verification.connectors import information_event

        context = ssl.create_default_context()
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        opener = build_opener(information_event._NoRedirect(), HTTPSHandler(context=context))
        self.assertTrue(hasattr(opener, "open"))
