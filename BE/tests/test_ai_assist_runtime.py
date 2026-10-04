"""Validate secret transport and synthetic-only boundaries without paid calls."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
import unittest
from unittest.mock import patch

from ai_assist_runtime_env import render_env, main
from ai_assist_local import local_dsn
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


if __name__ == "__main__":
    unittest.main()
