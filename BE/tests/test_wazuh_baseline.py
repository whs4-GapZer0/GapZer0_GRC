from __future__ import annotations

from datetime import datetime, timezone
import json
import unittest
from unittest.mock import patch, sentinel

from gapzero.verification import live, wazuh_baseline


AGENTS = (
    "https://wazuh.fixture.invalid",
    {"Authorization": "Bearer fixture"},
    sentinel.context,
    [
        {"id": "000", "name": "wazuh.manager", "status": "active"},
        {"id": "001", "name": "gapzero-web", "status": "active"},
        {"id": "002", "name": "retired", "status": "disconnected"},
    ],
)


class WazuhBaselineTest(unittest.TestCase):
    def test_baseline_candidate_round_trips_through_the_scf_c_02_policy_parser(self) -> None:
        packages = {
            "000": [{"name": "openssl"}],
            "001": [{"name": "kernel", "version": "1"}, {"name": "kernel", "version": "2"}, {"name": "nginx"}],
        }
        scanned = datetime(2026, 10, 3, tzinfo=timezone.utc)
        with patch.object(live, "_wazuh_agents", return_value=AGENTS), patch.object(
            live, "_wazuh_packages", side_effect=lambda *_args: ("/packages", packages[_args[3]]),
        ), patch.object(live, "_wazuh_last_scan", return_value=("/last_scan", scanned)):
            policy, notes = wazuh_baseline.build_scf_c_02_baseline(24)

        self.assertEqual(policy["agents"]["gapzero-web"], {"allowed_packages": ["kernel", "nginx"], "fim_max_age_hours": 24})
        self.assertEqual(sorted(policy["agents"]), ["gapzero-web", "wazuh.manager"])
        self.assertIn("packages=3 unique=2", notes[0])
        with patch.object(live, "_connector_value", return_value=json.dumps(policy)):
            parsed = live._wazuh_scfc02_policies()
        self.assertEqual(parsed["gapzero-web"].allowed_packages, frozenset({"kernel", "nginx"}))

    def test_invalid_window_and_missing_agents_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            wazuh_baseline.build_scf_c_02_baseline(0)
        with patch.object(live, "_wazuh_agents", return_value=(*AGENTS[:3], [])):
            with self.assertRaises(live.ConnectorError):
                wazuh_baseline.build_scf_c_02_baseline(24)


if __name__ == "__main__":
    unittest.main()
