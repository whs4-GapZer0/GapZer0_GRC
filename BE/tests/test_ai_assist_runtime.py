"""Validate secret transport and synthetic-only boundaries without paid calls."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
import unittest
from unittest.mock import patch

from ai_assist_runtime_env import render_env, main
from ai_assist_local import local_dsn
import ai_assist_check as readiness
from gapzero.errors import ApiProblem


class AIRuntimeConfigurationTest(unittest.TestCase):
    def test_disabled_secret_never_emits_a_key(self):
        result = render_env({"schema_version": 1, "GAPZERO_AI_ENABLED": "false", "GAPZERO_AI_API_KEY": "private-sentinel"})
        self.assertEqual(result, "GAPZERO_AI_ENABLED=false\nGAPZERO_AI_DATA_POLICY_APPROVED=false\n")
        self.assertNotIn("private-sentinel", result)

    def test_enabled_secret_has_only_allowed_backend_env_and_adjustable_budget(self):
        secret = {"schema_version": 1, "GAPZERO_AI_ENABLED": True, "GAPZERO_AI_DATA_POLICY_APPROVED": True,
                  "GAPZERO_AI_API_KEY": "private-sentinel", "GAPZERO_AI_DAILY_BUDGET_USD": "4.50"}
        result = dict(line.split("=", 1) for line in render_env(secret).splitlines())
        self.assertEqual(result["GAPZERO_AI_MODEL"], "gpt-6-luna")
        self.assertEqual(result["GAPZERO_AI_API_KEY"], "private-sentinel")
        self.assertEqual(result["GAPZERO_AI_DAILY_BUDGET_USD"], "4.5")
        self.assertEqual(result["GAPZERO_AI_CACHE_WRITE_USD_PER_MILLION"], "0.125")
        self.assertTrue(all(name.startswith("GAPZERO_AI_") for name in result))

    def test_ambient_env_cannot_approve_or_supply_a_missing_key(self):
        with patch.dict(os.environ, {"GAPZERO_AI_DATA_POLICY_APPROVED": "true", "GAPZERO_AI_API_KEY": "ambient-private"}):
            with self.assertRaises(ApiProblem):
                render_env({"schema_version": 1, "GAPZERO_AI_ENABLED": True})
            with self.assertRaises(ApiProblem):
                render_env({"schema_version": 1, "GAPZERO_AI_ENABLED": True, "GAPZERO_AI_DATA_POLICY_APPROVED": True})

    def test_invalid_secret_emits_neither_partial_env_nor_secret_in_errors(self):
        for extra in ({"GAPZERO_AI_API_KEY": "private-sentinel\nNEXT_PUBLIC_API_KEY=bad"},
                      {"NEXT_PUBLIC_API_KEY": "private-sentinel"}, {"GAPZERO_AI_DAILY_BUDGET_USD": "NaN"}):
            secret = {"schema_version": 1, "GAPZERO_AI_ENABLED": True, "GAPZERO_AI_DATA_POLICY_APPROVED": True,
                      "GAPZERO_AI_API_KEY": "private-sentinel", **extra}
            output, errors = io.StringIO(), io.StringIO()
            with patch("sys.stdin", io.StringIO(json.dumps(secret))), redirect_stdout(output), redirect_stderr(errors):
                self.assertEqual(main(), 1)
            self.assertEqual(output.getvalue(), "")
            self.assertNotIn("private-sentinel", errors.getvalue())

    def test_local_dsn_rejects_remote_and_operational_databases(self):
        self.assertIn("127.0.0.1", local_dsn("host=127.0.0.1 dbname=postgres user=test"))
        for dsn in ("host=127.0.0.1 dbname=gapzero", "host=rds.example.test dbname=postgres",
                    "host=127.0.0.1 hostaddr=203.0.113.1 dbname=postgres", "host=localhost,remote dbname=postgres"):
            with self.assertRaises(ValueError):
                local_dsn(dsn)


class AIActivationCheckTest(unittest.TestCase):
    def enabled_environment(self):
        return {"GAPZERO_AI_ENABLED": "true", "GAPZERO_AI_DATA_POLICY_APPROVED": "true",
                "GAPZERO_AI_API_KEY": "private-key-sentinel"}

    def test_disabled_container_reports_flags_without_the_key(self):
        result = readiness.configuration_check(environ={"GAPZERO_AI_API_KEY": "private-key-sentinel"})
        self.assertEqual(result, {"enabled": False, "data_policy_approved": False, "api_key_present": True,
                                  "configuration_ready": False, "code": "AI_DISABLED"})
        self.assertNotIn("private-key-sentinel", json.dumps(result))

    def test_approval_and_missing_key_are_distinguished(self):
        environment = self.enabled_environment()
        environment["GAPZERO_AI_DATA_POLICY_APPROVED"] = "false"
        result = readiness.configuration_check(environ=environment)
        self.assertEqual(result["code"], "AI_DATA_POLICY_NOT_APPROVED")
        self.assertTrue(result["enabled"])
        self.assertFalse(result["data_policy_approved"])
        del environment["GAPZERO_AI_API_KEY"]
        environment["GAPZERO_AI_DATA_POLICY_APPROVED"] = "true"
        result = readiness.configuration_check(environ=environment)
        self.assertEqual(result["code"], "AI_NOT_CONFIGURED")
        self.assertFalse(result["api_key_present"])

    def test_valid_settings_are_ready_without_printing_the_key(self):
        result = readiness.configuration_check(environ=self.enabled_environment())
        self.assertTrue(result["configuration_ready"])
        self.assertEqual(result["model"], "gpt-6-luna")
        self.assertEqual(result["daily_budget_usd"], 5)
        self.assertNotIn("private-key-sentinel", json.dumps(result))

    def test_invalid_budget_is_not_ready_and_does_not_echo_its_value(self):
        environment = {**self.enabled_environment(), "GAPZERO_AI_DAILY_BUDGET_USD": "private-budget-sentinel"}
        result = readiness.configuration_check(environ=environment)
        self.assertEqual(result["code"], "AI_NOT_CONFIGURED")
        self.assertFalse(result["configuration_ready"])
        self.assertNotIn("private-budget-sentinel", json.dumps(result))

    def test_config_only_does_not_contact_db_and_reports_failure(self):
        output = io.StringIO()
        with patch("sys.argv", ["ai_assist_check.py", "--config-only"]), patch.dict(os.environ, {}, clear=True), \
                patch.object(readiness, "schema_check") as db, redirect_stdout(output):
            self.assertEqual(readiness.main(), 1)
        db.assert_not_called()
        result = json.loads(output.getvalue())
        self.assertEqual(result["code"], "AI_DISABLED")
        self.assertFalse(result["ready"])
        self.assertFalse(result["provider_called"])

    def test_config_only_success_does_not_contact_db(self):
        output = io.StringIO()
        with patch("sys.argv", ["ai_assist_check.py", "--config-only"]), \
                patch.dict(os.environ, self.enabled_environment(), clear=True), \
                patch.object(readiness, "schema_check") as db, redirect_stdout(output):
            self.assertEqual(readiness.main(), 0)
        db.assert_not_called()
        result = json.loads(output.getvalue())
        self.assertTrue(result["ready"])
        self.assertFalse(result["provider_called"])
        self.assertNotIn("private-key-sentinel", output.getvalue())

    def test_full_readiness_requires_schema_and_configuration(self):
        for schema_ready, enabled in ((False, "true"), (True, "false"), (True, "true")):
            with self.subTest(schema_ready=schema_ready, enabled=enabled):
                output = io.StringIO()
                environment = {**self.enabled_environment(), "GAPZERO_AI_ENABLED": enabled}
                with patch("sys.argv", ["ai_assist_check.py"]), patch.dict(os.environ, environment, clear=True), \
                        patch.object(readiness, "schema_check", return_value={"schema_ready": schema_ready}), redirect_stdout(output):
                    expected = schema_ready and enabled == "true"
                    self.assertEqual(readiness.main(), 0 if expected else 1)
                self.assertEqual(json.loads(output.getvalue())["ready"], expected)
                self.assertNotIn("private-key-sentinel", output.getvalue())


if __name__ == "__main__":
    unittest.main()
