from __future__ import annotations

import unittest
from datetime import UTC, datetime
import json
import os
from unittest.mock import call, patch

from gapzero.verification.connectors.information_event import HttpResponse, CollectorError, collect_event_source_freshness, collect_inf_e_02, collect_trivy_secret_report, collect_wazuh_endpoint_alerts, wazuh_alert_window


GENERATED_AT = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
FRESH_WAZUH = {"hits": {"total": {"value": 812, "relation": "eq"}, "hits": [{"_source": {"timestamp": "2025-12-31T23:55:00.000+0000"}}]}}
CONFIG = {"TRIVY_SECRET_REPORT_URL": "https://reports.example/trivy.json", "ENTRA_TENANT_ID": "tenant", "ENTRA_CLIENT_ID": "id", "ENTRA_CLIENT_SECRET": "secret", "GRAPH_API_URL": "https://graph.example/v1.0", "WAZUH_API_URL": "https://wazuh.example", "WAZUH_API_USERNAME": "user", "WAZUH_API_PASSWORD": "pass", "WAZUH_INDEXER_URL": "https://wazuh-indexer.example", "WAZUH_INDEXER_USERNAME": "reader", "WAZUH_INDEXER_PASSWORD": "indexer-pass"}


class Transport:
    def __init__(self, responses): self.responses, self.requests = list(responses), []
    def __call__(self, request): self.requests.append(request); return self.responses.pop(0)


class _S3Body:
    def __init__(self, value): self.value, self.closed = value, False
    def read(self, _maximum): return self.value
    def close(self): self.closed = True


class _S3Client:
    def __init__(self, response=None, error=None): self.response, self.error, self.request = response, error, None
    def get_object(self, **request):
        self.request = request
        if self.error: raise self.error
        return self.response


def response(payload, url="https://reports.example/trivy.json", status=200):
    import json
    return HttpResponse(status, json.dumps(payload).encode(), url)


class InformationEventConnectorTest(unittest.TestCase):
    def test_trivy_secret_finding_is_failed_and_does_not_leak_value(self):
        transport = Transport([response({"GeneratedAt": GENERATED_AT, "Results": [{"Target": "app.py", "Secrets": [{"RuleID": "aws-access-key", "Severity": "HIGH", "Match": "AKIA-SECRET"}]}]})])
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
            result = collect_trivy_secret_report(transport=Transport([response({"GeneratedAt": GENERATED_AT, "Results": []})]))
        self.assertEqual(result[0]["judgment"], "passed")

    def test_wazuh_reads_only_wazuh_fields_from_its_dedicated_secret(self):
        wazuh_secret = {name: value for name, value in CONFIG.items() if name.startswith("WAZUH_")}
        with patch.dict(os.environ, {
            "AWS_REGION": "ap-northeast-2",
            "SECURITY_CONNECTOR_SECRET_ID": "gapzero/security-connectors",
            "WAZUH_CONNECTOR_SECRET_ID": "gapzero/wazuh-connector",
        }, clear=True), patch(
            "gapzero.verification.connectors.runtime_settings._secret_values",
            side_effect=[{"TRIVY_SECRET_REPORT_URL": CONFIG["TRIVY_SECRET_REPORT_URL"]}, wazuh_secret],
        ) as secret_values:
            result = collect_wazuh_endpoint_alerts(
                transport=Transport([response(
                    {"hits": {"total": {"value": 0, "relation": "eq"}, "hits": []}, "aggregations": {"below_min_level": {"doc_count": 3}}},
                    "https://wazuh-indexer.example/wazuh-alerts-*/_search",
                )]),
                now=datetime(2026, 1, 1, tzinfo=UTC),
            )

        self.assertEqual(result[0]["judgment"], "passed")
        self.assertEqual(
            secret_values.call_args_list,
            [call(), call("WAZUH_CONNECTOR_SECRET_ID")],
        )

    def test_trivy_reads_a_private_versioned_s3_report_without_storing_secret_text(self):
        import json
        uri = "s3://gapzero-evidence/evidence/trivy/secret/latest.json"
        body = _S3Body(json.dumps({"GeneratedAt": GENERATED_AT, "Results": [{"Target": "app.py", "Secrets": [{"RuleID": "aws-access-key", "Severity": "HIGH", "Match": "AKIA-SECRET"}]}]}).encode())
        # The report's own GeneratedAt dates it; a re-copied object's LastModified would not.
        client = _S3Client({"Body": body, "VersionId": "version-1", "LastModified": datetime.now(UTC)})
        result = collect_trivy_secret_report({"TRIVY_SECRET_REPORT_S3_URI": uri}, s3_client=client)
        self.assertEqual(client.request, {"Bucket": "gapzero-evidence", "Key": "evidence/trivy/secret/latest.json"})
        self.assertTrue(body.closed)
        self.assertEqual(result[0]["judgment"], "failed")
        self.assertIn("?versionId=version-1#app.py/aws-access-key", result[0]["reference"])
        self.assertNotIn("AKIA-SECRET", str(result))

    def test_trivy_stale_or_undated_clean_report_is_not_a_pass(self):
        stale = response({"GeneratedAt": "2026-01-01T00:00:00Z", "Results": []})
        result = collect_trivy_secret_report(CONFIG, transport=Transport([stale]), now=datetime(2026, 1, 10, tzinfo=UTC))
        self.assertEqual(result[0]["judgment"], "inconclusive")
        self.assertIn("192시간", result[0]["summary"])
        undated = collect_trivy_secret_report(CONFIG, transport=Transport([response({"Results": []})]))
        self.assertEqual(undated[0]["judgment"], "inconclusive")
        tightened = collect_trivy_secret_report(CONFIG | {"TRIVY_SECRET_REPORT_MAX_AGE_HOURS": "24"}, transport=Transport([stale]), now=datetime(2026, 1, 2, 1, tzinfo=UTC))
        self.assertEqual(tightened[0]["judgment"], "inconclusive")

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

    def test_inf_e_02_passes_when_both_required_drive_documents_exist(self):
        transport = Transport([response(
            {"files": [
                {"id": "privacy-register", "name": "04_개인정보_처리현황표.xlsx", "mimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "trashed": False},
                {"id": "policy", "name": "01_정보보호및개인정보보호_정책서.pdf", "mimeType": "application/pdf", "trashed": False},
            ]},
            "https://www.googleapis.com/drive/v3/files",
        )])

        result = collect_inf_e_02({"GOOGLE_DRIVE_ACCESS_TOKEN": "drive-token"}, transport=transport)

        self.assertEqual(result[0]["judgment"], "passed")
        self.assertEqual(transport.requests[0].method, "GET")
        self.assertEqual(transport.requests[0].headers["Authorization"], "Bearer drive-token")
        self.assertIn("supportsAllDrives=true", transport.requests[0].url)
        self.assertNotIn("drive-token", str(result))

    def test_inf_e_02_fails_when_a_completed_drive_search_lacks_a_required_document(self):
        transport = Transport([response(
            {"files": [{"id": "privacy-register", "name": "개인정보_처리현황표", "mimeType": "application/vnd.google-apps.spreadsheet", "trashed": False}]},
            "https://www.googleapis.com/drive/v3/files",
        )])

        result = collect_inf_e_02({"GOOGLE_DRIVE_ACCESS_TOKEN": "drive-token"}, transport=transport)

        self.assertEqual(result[0]["judgment"], "failed")
        self.assertIn("정보보호및개인정보보호_정책서", result[0]["summary"])

    def test_inf_e_02_uses_google_wif_when_no_static_token_is_configured(self):
        transport = Transport([response(
            {"files": [
                {"id": "privacy-register", "name": "개인정보_처리현황표", "mimeType": "application/vnd.google-apps.spreadsheet", "trashed": False},
                {"id": "policy", "name": "정보보호및개인정보보호_정책서", "mimeType": "application/pdf", "trashed": False},
            ]},
            "https://www.googleapis.com/drive/v3/files",
        )])

        with patch("gapzero.verification.connectors.information_event.google_identity.access_token", return_value=("wif-token", 0)) as access_token:
            result = collect_inf_e_02({"GOOGLE_APPLICATION_CREDENTIALS": "/etc/gapzero/google-wif-credentials.json"}, transport=transport)

        self.assertEqual(result[0]["judgment"], "passed")
        self.assertEqual(transport.requests[0].headers["Authorization"], "Bearer wif-token")
        access_token.assert_called_once()
        self.assertEqual(access_token.call_args.args, (("https://www.googleapis.com/auth/drive.metadata.readonly",),))
        self.assertEqual(access_token.call_args.kwargs["environment"]["GOOGLE_APPLICATION_CREDENTIALS"], "/etc/gapzero/google-wif-credentials.json")

    def test_inf_e_02_never_passes_for_missing_config_or_incomplete_search(self):
        missing = collect_inf_e_02({}, transport=Transport([]))
        incomplete = collect_inf_e_02(
            {"GOOGLE_DRIVE_ACCESS_TOKEN": "drive-token"},
            transport=Transport([response({"files": [], "incompleteSearch": True}, "https://www.googleapis.com/drive/v3/files")]),
        )

        self.assertEqual((missing[0]["judgment"], missing[0]["connection_state"]), ("inconclusive", "unconnected"))
        self.assertEqual(incomplete[0]["judgment"], "inconclusive")

    def test_wazuh_alerts_are_failed_when_the_indexer_returns_an_alert(self):
        transport = Transport([response({"hits": {"total": {"value": 1, "relation": "eq"}, "hits": [{"_source": {"id": "a1", "agent": {"name": "host"}}}]}}, "https://wazuh-indexer.example/wazuh-alerts-*/_search")])
        result = collect_wazuh_endpoint_alerts(CONFIG, transport=transport, now=datetime(2026, 1, 1, tzinfo=UTC))
        self.assertEqual(result[0]["judgment"], "failed")
        self.assertEqual([r.method for r in transport.requests], ["POST"])
        self.assertEqual(transport.requests[0].url, "https://wazuh-indexer.example/wazuh-alerts-*/_search")
        self.assertNotIn("indexer-pass", str(transport.requests[0].headers))

    def test_freshness_requires_both_sources(self):
        # A missing Wazuh config means source freshness is not a pass.
        fresh = collect_event_source_freshness({k:v for k,v in CONFIG.items() if not k.startswith("WAZUH_")}, transport=Transport([]))
        self.assertEqual(fresh[0]["judgment"], "inconclusive")

    def test_graph_activity_falls_back_to_directory_audits_on_entra_free(self):
        non_premium = response({"error": {"code": "Authentication_RequestFromNonPremiumTenantOrB2CTenant", "message": "tenant detail"}}, "https://graph.example/v1.0/auditLogs/signIns", status=403)
        transport = Transport([
            response({"access_token": "token"}, "https://login.microsoftonline.com/tenant/oauth2/v2.0/token"),
            non_premium,
            response({"value": [{"id": "audit-1", "activityDateTime": "2025-12-31T21:10:00Z"}]}, "https://graph.example/v1.0/auditLogs/directoryAudits"),
            response(FRESH_WAZUH, "https://wazuh-indexer.example/wazuh-alerts-*/_search"),
        ])
        result = collect_event_source_freshness(CONFIG, transport=transport, now=datetime(2026, 1, 1, tzinfo=UTC))
        self.assertEqual([item["judgment"] for item in result], ["passed", "passed"])
        self.assertEqual(result[0]["source"], "Microsoft Graph directory audits")
        self.assertIn("/auditLogs/directoryAudits?$filter=activityDateTime%20ge%202025-12-31T00%3A00%3A00Z&$top=1", transport.requests[2].url)
        self.assertNotIn("tenant detail", str(result))

    def test_alert_window_over_the_page_cap_is_still_a_failure(self):
        hits = [{"_source": {"id": f"a{index}", "agent": {"name": "host"}, "rule": {"id": "5712", "level": 12, "description": "sshd: brute force"}}} for index in range(500)]
        capped = {"hits": {"total": {"value": 731, "relation": "eq"}, "hits": hits}, "aggregations": {"below_min_level": {"doc_count": 40}}}
        result = collect_wazuh_endpoint_alerts(CONFIG, transport=Transport([response(capped, "https://wazuh-indexer.example/wazuh-alerts-*/_search")]), now=datetime(2026, 1, 1, tzinfo=UTC))
        self.assertEqual([item["judgment"] for item in result], ["failed", "failed"])
        self.assertIn("총 731건", result[0]["summary"])
        self.assertIn("500건 (rule 5712, L12): sshd: brute force", result[1]["summary"])

    def test_iem_c06_judges_only_high_risk_alerts_grouped_by_agent_and_rule(self):
        import json
        hits = [
            {"_source": {"id": "a1", "agent": {"name": "web"}, "rule": {"id": "100200", "level": 13, "description": "Custom high"}}},
            {"_source": {"id": "a2", "agent": {"name": "web"}, "rule": {"id": "100200", "level": 13, "description": "Custom high"}}},
            {"_source": {"id": "a3", "agent": {"name": "db"}, "rule": {"id": "100201", "level": 15}}},
        ]
        transport = Transport([response({"hits": {"total": {"value": 3, "relation": "eq"}, "hits": hits}, "aggregations": {"below_min_level": {"doc_count": 557}}}, "https://wazuh-indexer.example/wazuh-alerts-*/_search")])
        result = collect_wazuh_endpoint_alerts(CONFIG, transport=transport, now=datetime(2026, 1, 1, tzinfo=UTC))
        body = json.loads(transport.requests[0].body)
        self.assertEqual(body["post_filter"], {"range": {"rule.level": {"gte": 12}}})
        self.assertEqual(body["aggs"]["below_min_level"]["filter"]["bool"]["filter"], [{"range": {"rule.level": {"lt": 12}}}])
        self.assertEqual(body["aggs"]["below_min_level"]["filter"]["bool"]["must_not"], [{"term": {"agent.id": "000"}}])
        self.assertEqual([(item["target"], item["finding_id"]) for item in result], [("web", "web:100200"), ("db", "db:100201")])
        self.assertIn("2건 (rule 100200, L13): Custom high", result[0]["summary"])
        self.assertTrue(result[0]["reference"].endswith("#rule.id=100200"))

    def test_iem_c06_without_high_risk_alerts_passes_and_reports_excluded_count(self):
        empty = {"hits": {"total": {"value": 0, "relation": "eq"}, "hits": []}, "aggregations": {"below_min_level": {"doc_count": 560}}}
        result = collect_wazuh_endpoint_alerts(CONFIG, transport=Transport([response(empty, "https://wazuh-indexer.example/wazuh-alerts-*/_search")]), now=datetime(2026, 1, 1, tzinfo=UTC))
        self.assertEqual(result[0]["judgment"], "passed")
        self.assertIn("고위험(L12 이상)", result[0]["summary"])
        self.assertIn("기준 미만 alert 560건", result[0]["summary"])

    def test_iem_c06_threshold_is_configurable_and_validated(self):
        import json
        empty = {"hits": {"total": {"value": 0, "relation": "eq"}, "hits": []}, "aggregations": {"below_min_level": {"doc_count": 12}}}
        transport = Transport([response(empty, "https://wazuh-indexer.example/wazuh-alerts-*/_search")])
        result = collect_wazuh_endpoint_alerts({**CONFIG, "IEM_C06_MIN_RULE_LEVEL": "7"}, transport=transport, now=datetime(2026, 1, 1, tzinfo=UTC))
        self.assertEqual(result[0]["judgment"], "passed")
        self.assertEqual(json.loads(transport.requests[0].body)["post_filter"], {"range": {"rule.level": {"gte": 7}}})
        invalid = collect_wazuh_endpoint_alerts({**CONFIG, "IEM_C06_MIN_RULE_LEVEL": "99"}, transport=Transport([]), now=datetime(2026, 1, 1, tzinfo=UTC))
        self.assertEqual(invalid[0]["judgment"], "inconclusive")

    def test_inconsistent_alert_page_is_inconclusive(self):
        broken = {"hits": {"total": {"value": 3, "relation": "eq"}, "hits": [{"_source": {"id": "a"}}]}}
        result = collect_wazuh_endpoint_alerts(CONFIG, transport=Transport([response(broken, "https://wazuh-indexer.example/wazuh-alerts-*/_search")]), now=datetime(2026, 1, 1, tzinfo=UTC))
        self.assertEqual(result[0]["judgment"], "inconclusive")

    def test_graph_token_scope_uses_the_graph_origin_not_the_versioned_path(self):
        from urllib.parse import parse_qs

        transport = Transport([
            response({"access_token": "token"}, "https://login.microsoftonline.com/tenant/oauth2/v2.0/token"),
            response({"value": []}, "https://graph.example/v1.0/auditLogs/signIns"),
            response({"hits": {"total": {"value": 0, "relation": "eq"}, "hits": []}}, "https://wazuh-indexer.example/wazuh-alerts-*/_search"),
        ])
        result = collect_event_source_freshness(CONFIG, transport=transport, now=datetime(2026, 1, 1, tzinfo=UTC))
        # Two APIs that answer with nothing are not evidence of log generation.
        self.assertEqual([item["judgment"] for item in result], ["inconclusive", "failed"])
        form = parse_qs(transport.requests[0].body.decode())
        self.assertEqual(form["scope"], ["https://graph.example/.default"])

    def test_graph_activity_other_forbidden_errors_stay_inconclusive(self):
        transport = Transport([
            response({"access_token": "token"}, "https://login.microsoftonline.com/tenant/oauth2/v2.0/token"),
            response({"error": {"code": "Authorization_RequestDenied"}}, "https://graph.example/v1.0/auditLogs/signIns", status=403),
            response({"hits": {"total": {"value": 0, "relation": "eq"}, "hits": []}}, "https://wazuh-indexer.example/wazuh-alerts-*/_search"),
        ])
        result = collect_event_source_freshness(CONFIG, transport=transport, now=datetime(2026, 1, 1, tzinfo=UTC))
        self.assertEqual(result[0]["judgment"], "inconclusive")

    def test_alert_window_for_correlation_filters_by_level_and_reads_source_ips(self):
        transport = Transport([response({"hits": {"total": {"value": 1, "relation": "eq"}, "hits": [{"_source": {"id": "a1", "data": {"srcip": "198.51.100.7"}}}]}}, "https://wazuh-indexer.example/wazuh-alerts-*/_search")])
        url, alerts = wazuh_alert_window(CONFIG, transport=transport, since=datetime(2026, 1, 1, tzinfo=UTC), min_level=7)
        body = json.loads(transport.requests[0].body)
        self.assertEqual(url, "https://wazuh-indexer.example/wazuh-alerts-*/_search")
        self.assertEqual(alerts, [{"id": "a1", "data": {"srcip": "198.51.100.7"}}])
        self.assertEqual(body["post_filter"], {"range": {"rule.level": {"gte": 7}}})
        # Only alerts naming a source IP or user can correlate with a sign-in.
        self.assertEqual(body["query"]["bool"]["minimum_should_match"], 1)
        self.assertEqual(
            [clause["exists"]["field"] for clause in body["query"]["bool"]["should"]],
            ["data.srcip", "data.srcuser", "data.dstuser"],
        )
        self.assertIn("data.srcip", body["_source"])

    def test_alert_window_for_correlation_requires_the_complete_window(self):
        hits = [{"_source": {"id": f"a{index}"}} for index in range(500)]
        transport = Transport([response({"hits": {"total": {"value": 731, "relation": "eq"}, "hits": hits}}, "https://wazuh-indexer.example/wazuh-alerts-*/_search")])
        with self.assertRaises(CollectorError):
            wazuh_alert_window(CONFIG, transport=transport, since=datetime(2026, 1, 1, tzinfo=UTC), min_level=7)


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
