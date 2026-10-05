"""Synthetic failures only: no API key, provider network, or paid calls."""
from io import BytesIO
import json
import socket
import ssl
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

from ai_assist_local import smoke_result
from gapzero.ai_assist.config import Settings
from gapzero.ai_assist.provider import OpenAIResponsesProvider
from gapzero.errors import ApiProblem


class TrackedBody(BytesIO):
    def read(self, size=-1):
        self.read_size = size
        return super().read(size)


class AIProviderDiagnosticTest(unittest.TestCase):
    def setUp(self):
        self.settings = Settings.load({"AI_ENABLED": True, "AI_DATA_POLICY_APPROVED": True,
                                       "AI_API_KEY": "private-key-sentinel"}, environ={})
        self.sections = {"evidence": {"records": [{"reference_id": "r1", "status": "available"}]}}

    def fail(self, error, *, diagnostics=True):
        provider = OpenAIResponsesProvider(diagnostics=diagnostics)
        with patch("gapzero.ai_assist.provider.urlopen", side_effect=error) as call:
            with self.assertRaises(ApiProblem) as caught:
                provider.generate(self.settings, self.sections)
        call.assert_called_once()
        self.assertEqual(caught.exception.status, 503)
        self.assertEqual(caught.exception.code, "AI_PROVIDER_UNAVAILABLE")
        self.assertEqual(caught.exception.extra, {})
        self.assertNotIn("private-key-sentinel", caught.exception.detail)
        return provider

    def http_error(self, status, payload):
        body = TrackedBody(json.dumps({"error": payload}).encode())
        return HTTPError("https://api.openai.com/v1/responses", status, "private-key-sentinel", {}, body), body

    def test_http_errors_preserve_only_allowlisted_fields(self):
        for status, code, kind, param in (
            (401, "invalid_api_key", "invalid_request_error", None),
            (403, "insufficient_permissions", "permission_error", None),
            (400, "invalid_json_schema", "invalid_request_error", "text.format.schema"),
            (404, "model_not_found", "invalid_request_error", "model"),
            (429, "insufficient_quota", "insufficient_quota", None),
            (429, "rate_limit_exceeded", "rate_limit_error", None),
        ):
            with self.subTest(status=status, code=code):
                error, body = self.http_error(status, {"code": code, "type": kind, "param": param,
                    "message": "private-key-sentinel and echoed input", "request_id": "private-request"})
                diagnostic = self.fail(error).last_diagnostic
                expected = {"category": "http_error", "http_status": status, "code": code, "type": kind}
                if param:
                    expected["param"] = param
                self.assertEqual(diagnostic, expected)
                self.assertEqual(body.read_size, 8193)
                self.assertTrue(body.closed)

    def test_unknown_fields_and_messages_never_reach_diagnostic(self):
        error, _ = self.http_error(403, {"code": "private-key-sentinel", "type": ["unexpected"],
            "param": "input.private-key-sentinel", "message": "Missing scopes: api.responses.write, model.request. private-key-sentinel"})
        self.assertEqual(self.fail(error).last_diagnostic, {"category": "http_error", "http_status": 403,
            "missing_scopes": ["api.responses.write", "model.request"]})

    def test_oversized_or_non_json_error_body_is_bounded_and_closed(self):
        for raw in (b"x" * 9000, b"not-json private-key-sentinel", b'[]'):
            with self.subTest(length=len(raw)):
                body = TrackedBody(raw)
                error = HTTPError("https://api.openai.com/v1/responses", 502, "bad gateway", {}, body)
                self.assertEqual(self.fail(error).last_diagnostic, {"category": "http_error", "http_status": 502})
                self.assertEqual(body.read_size, 8193)
                self.assertTrue(body.closed)

    def test_transport_failures_are_classified_without_exception_text(self):
        for error, category in (
            (URLError(ssl.SSLCertVerificationError("private-key-sentinel")), "tls_certificate_error"),
            (URLError(ssl.SSLError("private-key-sentinel")), "tls_error"),
            (URLError(socket.gaierror("private-key-sentinel")), "dns_error"),
            (URLError(TimeoutError("private-key-sentinel")), "timeout"),
            (TimeoutError("private-key-sentinel"), "timeout"),
            (URLError(ConnectionRefusedError("private-key-sentinel")), "connection_error"),
            (ValueError("private-key-sentinel"), "invalid_response"),
        ):
            with self.subTest(category=category):
                self.assertEqual(self.fail(error).last_diagnostic, {"category": category})

    def test_production_default_does_not_capture_or_read_error_payload(self):
        error, body = self.http_error(401, {"code": "invalid_api_key", "message": "private-key-sentinel"})
        self.assertIsNone(self.fail(error, diagnostics=False).last_diagnostic)
        self.assertFalse(hasattr(body, "read_size"))
        self.assertTrue(body.closed)

    def test_next_generation_clears_previous_diagnostic(self):
        error, _ = self.http_error(401, {"code": "invalid_api_key"})
        provider = self.fail(error)
        reply = {"evidence": {"summary": "기록을 확인하세요.", "reference_ids": ["r1"]}}
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = json.dumps({"status": "completed", "output": [{"type": "message",
            "content": [{"type": "output_text", "text": json.dumps(reply)}]}]}).encode()
        with patch("gapzero.ai_assist.provider.urlopen", return_value=response):
            self.assertEqual(provider.generate(self.settings, self.sections), reply)
        self.assertIsNone(provider.last_diagnostic)

    def test_smoke_result_reports_error_code_instead_of_problem_status(self):
        error, _ = self.http_error(401, {"code": "invalid_api_key"})
        provider = self.fail(error)
        app = MagicMock(config={"AI_PROVIDER_ADAPTER": provider})
        response = MagicMock(status_code=503)
        response.get_json.return_value = {"status": 503, "code": "AI_PROVIDER_UNAVAILABLE",
            "detail": "private-key-sentinel", "provider_diagnostic": {"message": "private-key-sentinel"}}
        result = smoke_result(app, "/synthetic", response, 100)
        self.assertEqual(result["result"], "AI_PROVIDER_UNAVAILABLE")
        self.assertEqual(result["provider_diagnostic"], {"category": "http_error", "http_status": 401, "code": "invalid_api_key"})
        self.assertNotIn("private-key-sentinel", json.dumps(result))
        response.get_json.return_value = {"status": 429, "code": "AI_DAILY_LIMIT"}
        self.assertNotIn("provider_diagnostic", smoke_result(app, "/synthetic", response, 1))
        response.status_code = 200
        response.get_json.return_value = {"status": "complete"}
        self.assertEqual(smoke_result(app, "/synthetic", response, 1)["result"], "complete")


if __name__ == "__main__":
    unittest.main()
