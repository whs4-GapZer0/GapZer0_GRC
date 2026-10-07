"""Declared-source contract: a pass needs every source its criteria declare (WS3).

The 2026-10-06 evaluation read IEM-C-07 as passed without the CloudTrail
signal its pass criteria require.  Each control's ``RequiredSource`` now
names the observation labels its collectors emit, and a result whose rows
all pass but miss a declared source is completed with an inconclusive row.

``EMITTED_LABELS`` is the audited inventory (2026-10-07) of every ``source``
label each control's collectors can emit, on success and error paths.  The
tests tie it to the code both ways: every inventoried label must still occur
as a literal in the collector modules (a renamed label fails), and every
label literal found there must be inventoried (a new label fails).  Update the
inventory and the control's ``observed_as`` together.
"""

from __future__ import annotations

import ast
from datetime import datetime, timezone
import os
from pathlib import Path
import socket
import unittest
from unittest.mock import patch
from urllib.error import URLError

import boto3
from botocore.exceptions import EndpointConnectionError

from gapzero.verification import live, snapshots


EMITTED_LABELS: dict[str, set[str]] = {
    "SCF-C-01": {"AWS S3 API", "Prowler OSS"},
    "SCF-C-02": {"Wazuh API", "SCF-C-02 approved baseline", "Wazuh Syscollector", "Wazuh Syscheck"},
    "SNS-C-01": {"NetBox network baseline", "AWS VPC inventory", "AWS EC2 Security Groups", "AWS VPC Network ACLs", "AWS VPC Route Tables", "AWS VPC Flow Logs"},
    "IAM-C-01": {"Microsoft Graph Users", "AWS IAM Credential Report", "GitHub Organization Members"},
    "IAM-C-02": {"AWS IAM Credential Report", "Microsoft Graph", "Microsoft Graph authentication methods", "Microsoft Graph security defaults"},
    "IAM-E-01": {"Microsoft Graph Users"},
    "IAM-E-02": {"Microsoft Graph"},
    "IAM-L-01": {"Wazuh API", "Wazuh Syscollector", "Wazuh Syscheck"},
    "APP-E-01": {
        "GitHub REST API", "GitHub Actions", "GitHub Pull Requests",
        "GitHub Actions Trivy", "GitHub Actions Semgrep", "GitHub Actions SBOM",
        "GitHub Code Scanning", "GitHub Secret Scanning", "GitHub Dependabot",
    },
    "AST-C-06": {"Trivy"},
    "AST-E-01": {"AWS EC2 Network", "AWS EC2 Network ACL", "AWS VPC Flow Logs", "AWS EC2 · NetBox"},
    "CON-C-01": {"AWS Backup", "Azure Backup"},
    "CON-C-07": {"AWS Backup"},
    "INF-C-01": {"Trivy secret scan", "Prowler OSS"},
    "INF-E-01": {"Prowler OSS"},
    "INF-E-02": {"Google Drive"},
    "IEM-C-01": {"AWS CloudTrail + Wazuh"},
    "IEM-C-04": {"CloudWatch Logs Insights"},
    "IEM-C-05": {"Microsoft Graph directory audits"},
    "IEM-C-06": {"Wazuh indexer alerts"},
    "IEM-C-07": {"AWS CloudTrail", "Microsoft Graph sign-ins", "Microsoft Graph directory audits", "Wazuh indexer alerts", "Graph + Wazuh freshness"},
    "PHY-C-01": {"NetBox physical door binding", "ThingsBoard simulated door"},
    "TVM-C-01": {"Greenbone", "Dependency-Track", "Trivy image scan", "Prowler OSS"},
    "SUP-C-02": {"Dependency-Track"},
    "SUP-C-06": {"OpenSSF Scorecard", "OpenSourceMalware"},
    "SUP-E-04": {"Dependency-Track", "OpenSSF Scorecard", "OpenSourceMalware"},
}


# Labels of instance-scoped rows (Drive ledgers, TVM exports, personnel IAM
# lifecycle): they never stand in for a declared control-keyed source.
INSTANCE_LABELS = {
    "Google Drive", "Google Sheets", "TVM evidence exports",
    "Google Drive personnel", "Google Drive personnel · AWS IAM", "AWS IAM User Tags", "AWS IAM Credentials",
}
VERIFICATION = Path(__file__).resolve().parents[1] / "gapzero" / "verification"
COLLECTOR_FILES = [
    VERIFICATION / "live.py", VERIFICATION / "iam_c_01.py",
    *sorted(path for path in (VERIFICATION / "connectors").glob("*.py") if path.name != "google_identity.py"),
]
BUILDERS = {"observation", "_observation", "_obs", "obs"}


def _label_literals() -> dict[str, str]:
    """String literals used as a row's ``source`` in the collector modules."""

    found: dict[str, str] = {}
    for path in COLLECTOR_FILES:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            labels: list[ast.AST] = []
            if isinstance(node, ast.Call):
                name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
                if name in BUILDERS and node.args:
                    labels.append(node.args[0])
                labels += [keyword.value for keyword in node.keywords if keyword.arg == "source"]
            elif isinstance(node, ast.Dict):
                labels += [value for key, value in zip(node.keys, node.values) if isinstance(key, ast.Constant) and key.value == "source"]
            elif isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id.endswith(("SOURCE", "SOURCES")) for target in node.targets):
                labels += node.value.values if isinstance(node.value, ast.Dict) else [node.value]
            for label in labels:
                if isinstance(label, ast.Constant) and isinstance(label.value, str):
                    found.setdefault(label.value, f"{path.name}:{node.lineno}")
    return found


def _code_without_profiles(path: Path) -> str:
    """Module source without the published profiles, which repeat the labels."""

    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    for node in ast.parse(text).body:
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        if any(isinstance(target, ast.Name) and target.id == "CONTROL_PROFILES" for target in targets):
            lines[node.lineno - 1:node.end_lineno] = [""] * (node.end_lineno - node.lineno + 1)
    return "\n".join(lines)


def _declared_labels(key: str) -> set[str]:
    return {label for source in live.CONTROL_PROFILES[key].required_sources for label in source.labels}


def _row(source: str, judgment: str = "passed", **extra: str) -> dict[str, str]:
    return {
        "source": source, "target": "fixture", "reference": "fixture", "observed_at": "2026-10-07T00:00:00Z",
        "judgment": judgment, "summary": "fixture", **extra,
    }


class _OfflineClient:
    def __getattr__(self, _name):
        def unavailable(*_args, **_kwargs):
            raise EndpointConnectionError(endpoint_url="https://offline.invalid")
        return unavailable


def _offline(*_args, **_kwargs):
    raise URLError("offline contract test")


def _no_socket(*_args, **_kwargs):
    raise OSError("network disabled in contract test")


class SourceContractMappingTest(unittest.TestCase):
    """Static half: the declared mapping and the audited inventory agree."""

    def test_inventory_covers_exactly_the_control_keyed_collectors(self):
        self.assertEqual(set(EMITTED_LABELS), set(live.COLLECTORS))
        self.assertTrue(set(live.COLLECTORS) <= set(live.CONTROL_PROFILES))

    def test_every_emitted_label_belongs_to_a_declared_source(self):
        for key, labels in EMITTED_LABELS.items():
            with self.subTest(key=key):
                self.assertEqual(labels - _declared_labels(key), set())

    def test_every_declared_source_is_emitted_by_a_collector(self):
        for key, labels in EMITTED_LABELS.items():
            for required in live.CONTROL_PROFILES[key].required_sources:
                with self.subTest(key=key, source=required.source, reference=required.reference):
                    self.assertTrue(labels & set(required.labels), "declared source no collector emits")

    def test_every_inventoried_label_is_still_in_the_collector_code(self):
        code = "\n".join(_code_without_profiles(path) for path in COLLECTOR_FILES)
        for label in sorted(set().union(*EMITTED_LABELS.values())):
            with self.subTest(label=label):
                self.assertTrue(f'"{label}"' in code or f"'{label}'" in code, "label renamed or removed in code")

    def test_every_label_literal_in_the_collector_code_is_inventoried(self):
        known = set().union(*EMITTED_LABELS.values()) | INSTANCE_LABELS
        unknown = {label: where for label, where in _label_literals().items() if label not in known}
        self.assertEqual(unknown, {}, "new source label: add it to EMITTED_LABELS and the control's observed_as")

    def test_error_paths_emit_only_inventoried_labels(self):
        """Run every control-keyed collector unconfigured and offline."""

        environment = {"AWS_EC2_METADATA_DISABLED": "true", "AWS_REGION": "ap-northeast-2"}
        with patch.dict(os.environ, environment, clear=True), \
                patch("boto3.client", side_effect=lambda *_a, **_k: _OfflineClient()), \
                patch.object(boto3.session.Session, "client", lambda *_a, **_k: _OfflineClient()), \
                patch("urllib.request.urlopen", side_effect=_offline), \
                patch.object(socket.socket, "connect", _no_socket):
            for key, collectors in live.COLLECTORS.items():
                with self.subTest(key=key):
                    rows = [row for collector in collectors for row in collector()]
                    self.assertTrue(rows, "an unconfigured collector must still report")
                    self.assertEqual({row["source"] for row in rows} - EMITTED_LABELS[key], set())
                    self.assertNotIn("passed", {row["judgment"] for row in rows})

    def test_instance_ledger_bases_do_not_carry_the_contract(self):
        profile = live.CONTROL_PROFILES["TVM-C-06"]
        relabelled = live.ControlProfile(**{
            **profile.__dict__,
            "required_sources": tuple(live.RequiredSource(item.source, item.reference, observed_as=("x",)) for item in profile.required_sources),
        })
        basis = live.judgment_basis("TVM-C-06")
        with patch.dict(live.CONTROL_PROFILES, {"TVM-C-06": relabelled}):
            self.assertEqual(live.judgment_basis("TVM-C-06"), basis)

    def test_the_mapping_is_part_of_the_judgment_basis(self):
        basis = live.judgment_basis("IEM-C-06")
        profile = live.CONTROL_PROFILES["IEM-C-06"]
        relabelled = live.ControlProfile(**{
            **profile.__dict__,
            "required_sources": (live.RequiredSource("Wazuh Indexer", "wazuh-alerts-*/_search"),),
        })
        with patch.dict(live.CONTROL_PROFILES, {"IEM-C-06": relabelled}):
            self.assertNotEqual(live.judgment_basis("IEM-C-06"), basis)


class SourceContractRuntimeTest(unittest.TestCase):
    """Runtime half: a would-be pass without a declared source is inconclusive."""

    at = datetime(2026, 10, 7, tzinfo=timezone.utc)

    def test_iem_c_07_without_the_cloudtrail_signal_is_not_passed(self):
        rows = [_row("Microsoft Graph sign-ins"), _row("Wazuh indexer alerts")]
        gaps = live.source_contract_gaps("IEM-C-07", rows, observed_at=self.at)

        self.assertEqual([gap["source"] for gap in gaps], ["AWS CloudTrail"])
        self.assertEqual(gaps[0]["judgment"], "inconclusive")
        self.assertEqual(gaps[0]["kind"], "source_contract")
        self.assertEqual(snapshots.judgment_for([*rows, *gaps]), "inconclusive")

    def test_every_declared_source_observed_keeps_the_pass(self):
        rows = [_row("AWS CloudTrail"), _row("Microsoft Graph directory audits"), _row("Wazuh indexer alerts")]
        self.assertEqual(live.source_contract_gaps("IEM-C-07", rows), [])

    def test_failed_or_inconclusive_results_are_left_alone(self):
        for judgment in ("failed", "inconclusive"):
            with self.subTest(judgment=judgment):
                self.assertEqual(live.source_contract_gaps("IEM-C-07", [_row("Wazuh indexer alerts", judgment)]), [])
        self.assertEqual(live.source_contract_gaps("IEM-C-07", []), [])

    def test_aliases_and_shared_names(self):
        # IAM-L-01's "Wazuh Agents" is emitted as "Wazuh API".
        rows = [_row("Wazuh API"), _row("Wazuh Syscheck"), _row("Wazuh Syscollector")]
        self.assertEqual(live.source_contract_gaps("IAM-L-01", rows), [])
        # IEM-C-05 declares "Microsoft Graph" twice; one gap row per reference.
        gaps = live.source_contract_gaps("IEM-C-05", [_row("Unrelated")])
        self.assertEqual([(gap["source"], gap["reference"]) for gap in gaps], [
            ("Microsoft Graph", "/auditLogs/directoryAudits"), ("Microsoft Graph", "/directoryRoles"),
        ])

    def test_iam_c_02_graph_sources_are_told_apart_by_reference(self):
        mfa = _row("Microsoft Graph", reference="/reports/authenticationMethods/userRegistrationDetails")
        policy = _row("Microsoft Graph", reference="/identity/conditionalAccess/policies")
        aws = _row("AWS IAM Credential Report")
        gaps = live.source_contract_gaps("IAM-C-02", [aws, mfa])
        self.assertEqual([gap["reference"] for gap in gaps], ["/identity/conditionalAccess/policies"])
        gaps = live.source_contract_gaps("IAM-C-02", [aws, policy])
        self.assertEqual([gap["reference"] for gap in gaps], ["/reports/authenticationMethods/userRegistrationDetails"])
        self.assertEqual(live.source_contract_gaps("IAM-C-02", [aws, mfa, policy]), [])
        # Entra ID Free fallbacks carry their own labels.
        fallback = [aws, _row("Microsoft Graph authentication methods", reference="/users/x/authentication/methods"),
                    _row("Microsoft Graph security defaults", reference="/policies/identitySecurityDefaultsEnforcementPolicy")]
        self.assertEqual(live.source_contract_gaps("IAM-C-02", fallback), [])

    def test_an_instance_ledger_row_cannot_stand_in_for_a_declared_source(self):
        control = snapshots.ScheduledControl(
            id="090001000001", instance_id="030001000001", common_control_id="080001000001",
            control_key="INF-E-02", title="drive", frequency="daily", created_at=self.at,
        )
        observations, _versions = snapshots._collect_observations(
            object(), control, collected_at=self.at,
            collect=lambda _key: [], instance_collect=lambda _key, _instance: [_row("Google Drive")],
        )

        self.assertEqual(snapshots.judgment_for(observations), "inconclusive")
        self.assertIn("Google Drive Files", {row["source"] for row in observations})

    def test_instance_ledger_controls_are_not_checked(self):
        self.assertEqual(live.source_contract_gaps("TVM-C-06", [_row("TVM evidence exports")]), [])
        self.assertEqual(live.source_contract_gaps("GOV-C-02", [_row("Google Drive")]), [])

    def test_scheduled_snapshots_apply_the_contract(self):
        control = snapshots.ScheduledControl(
            id="090001000001", instance_id="030001000001", common_control_id="080001000001",
            control_key="IEM-C-07", title="events", frequency="monthly", created_at=self.at,
        )
        observations, _versions = snapshots._collect_observations(
            object(), control, collected_at=self.at,
            collect=lambda _key: [_row("Microsoft Graph sign-ins"), _row("Wazuh indexer alerts")],
            instance_collect=lambda _key, _instance: [],
        )

        self.assertEqual(snapshots.judgment_for(observations), "inconclusive")
        self.assertIn("AWS CloudTrail", {row["source"] for row in observations})

    def test_automated_retests_apply_the_contract(self):
        from gapzero.retests import service as retests

        class Connection:
            def execute(self, *_args, **_kwargs):
                class Rows:
                    def fetchall(self):
                        return [{"test_run_id": "160001000001", "control_key": "IEM-C-07", "instance_id": "030001000001"}]
                return Rows()

        with patch.object(live, "instance_collector_targets", return_value=set()), \
                patch.object(live, "has_instance_collector", return_value=False), \
                patch.object(retests, "complete_automated", return_value={"ok": True}) as complete:
            retests.run_pending_automated_retests(
                Connection(), collect=lambda _key: [_row("Microsoft Graph sign-ins"), _row("Wazuh indexer alerts")],
                instance_collect=lambda _key, _instance: [], completed_at=self.at,
            )

        observations = complete.call_args.args[2]
        self.assertEqual(snapshots.judgment_for(observations), "inconclusive")

        # Rows are normalized first, as a snapshot would store them: a row
        # without a target is dropped, not counted as passed evidence.
        with patch.object(live, "instance_collector_targets", return_value=set()), \
                patch.object(live, "has_instance_collector", return_value=False), \
                patch.object(retests, "complete_automated", return_value={"ok": True}) as complete:
            retests.run_pending_automated_retests(
                Connection(), collect=lambda _key: [
                    _row("AWS CloudTrail", target=None), _row("Microsoft Graph sign-ins"), _row("Wazuh indexer alerts"),
                ],
                instance_collect=lambda _key, _instance: [], completed_at=self.at,
            )
        observations = complete.call_args.args[2]
        self.assertNotIn(None, [row.get("target") for row in observations])
        self.assertEqual(snapshots.judgment_for(observations), "inconclusive")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
