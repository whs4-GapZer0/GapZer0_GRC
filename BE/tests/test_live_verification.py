"""Unit tests for real-provider Test & Review collectors.

These tests fake the provider transport only; the product collectors never
manufacture observations. A provider failure must remain visible as
``inconclusive`` rather than becoming a passing result.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from botocore.exceptions import ClientError, EndpointConnectionError

from app import create_app
from domain_store import Store
from gapzero.verification import live
from gapzero.verification import snapshots


INSTANCE_CONTROL_ID = "090001000001"
OBSERVATION_FIELDS = {"source", "target", "reference", "observed_at", "judgment", "summary"}


def _access_denied(operation: str) -> ClientError:
    return ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "fixture-only denied"}}, operation
    )


class _S3Client:
    def list_buckets(self):
        return {"Buckets": [{"Name": "private-records"}]}

    def get_public_access_block(self, **_):
        return {"PublicAccessBlockConfiguration": {
            "BlockPublicAcls": True,
            "IgnorePublicAcls": True,
            "BlockPublicPolicy": True,
            "RestrictPublicBuckets": True,
        }}

    def get_bucket_encryption(self, **_):
        return {"ServerSideEncryptionConfiguration": {"Rules": []}}


class _UnencryptedS3Client(_S3Client):
    def get_bucket_encryption(self, **_):
        raise ClientError({"Error": {"Code": "ServerSideEncryptionConfigurationNotFoundError"}}, "GetBucketEncryption")


class _SecurityGroupPaginator:
    def paginate(self):
        return [{"SecurityGroups": [{
            "GroupId": "sg-123",
            "GroupName": "public-admin",
            "IpPermissions": [{"FromPort": 22, "ToPort": 22, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}],
        }]}]


class _Ec2Client:
    def get_paginator(self, name):
        assert name == "describe_security_groups"
        return _SecurityGroupPaginator()


class _WebOnlySecurityGroupPaginator:
    def paginate(self):
        return [{"SecurityGroups": [{
            "GroupId": "sg-web",
            "GroupName": "public-web",
            "IpPermissions": [
                {"FromPort": 80, "ToPort": 80, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]},
                {"FromPort": 443, "ToPort": 443, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]},
            ],
        }]}]


class _WebOnlyEc2Client:
    def get_paginator(self, name):
        assert name == "describe_security_groups"
        return _WebOnlySecurityGroupPaginator()


class _ConnectorSecretClient:
    def get_secret_value(self, **_):
        return {"SecretString": '{"GITHUB_OWNER":"whs4-GapZer0","GITHUB_REPOSITORY":"GapZer0_GRC","GITHUB_TOKEN":"fixture-token"}'}


class _SnapshotQuery:
    def __init__(self, row=None, rows=None):
        self.row = row
        self.rows = rows or []

    def fetchone(self):
        return self.row

    def fetchall(self):
        return self.rows


class _SnapshotConnection:
    """Minimal transaction double; provider and object storage stay mocked in tests."""

    def __init__(self, latest_completed_at: datetime | None):
        self.latest_completed_at = latest_completed_at
        self.executed: list[tuple[str, object]] = []

    def execute(self, statement, params=None):
        statement_text = str(statement)
        self.executed.append((statement_text, params))
        if "FROM testing.test_runs" in statement_text:
            return _SnapshotQuery({"completed_at": self.latest_completed_at} if self.latest_completed_at else None)
        if "FROM testing.test_definitions" in statement_text:
            return _SnapshotQuery()
        if "RETURNING id" in statement_text:
            return _SnapshotQuery({"id": 901})
        if "FROM evidence.evidence_assets" in statement_text:
            return _SnapshotQuery()
        if "max(version_no)" in statement_text:
            return _SnapshotQuery({"version_no": 0})
        if "FROM evidence.control_evidence_links" in statement_text:
            return _SnapshotQuery()
        return _SnapshotQuery()


class LiveVerificationCollectorTest(unittest.TestCase):
    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}, clear=True)
    @patch("gapzero.verification.live.boto3.client", return_value=_S3Client())
    def test_s3_baseline_reports_a_real_passed_observation(self, _client):
        observations = live.aws_s3_baseline()

        self.assertEqual(observations[0]["source"], "AWS S3 API")
        self.assertEqual(observations[0]["target"], "private-records")
        self.assertEqual(observations[0]["judgment"], "passed")

    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}, clear=True)
    @patch("gapzero.verification.live.boto3.client", return_value=_UnencryptedS3Client())
    def test_s3_baseline_reports_missing_encryption_as_failed(self, _client):
        observations = live.aws_s3_baseline()

        self.assertEqual(observations[0]["judgment"], "failed")

    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}, clear=True)
    @patch("gapzero.verification.live.boto3.client", return_value=_Ec2Client())
    def test_network_baseline_reports_public_ssh_as_failed(self, _client):
        observations = live.aws_network_baseline()

        self.assertEqual(observations[0]["target"], "public-admin")
        self.assertEqual(observations[0]["judgment"], "failed")

    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}, clear=True)
    @patch("gapzero.verification.live.boto3.client", return_value=_WebOnlyEc2Client())
    def test_network_baseline_does_not_treat_public_web_ports_as_admin(self, _client):
        observations = live.aws_network_baseline()

        self.assertEqual(observations[0]["judgment"], "passed")
        self.assertIn("SSH/RDP", observations[0]["summary"])

    @patch.dict(os.environ, {}, clear=True)
    def test_unconfigured_github_never_looks_like_a_pass(self):
        observations = live.github_release_gate()

        self.assertEqual(observations[0]["judgment"], "inconclusive")
        self.assertIn("자격증명", observations[0]["summary"])

    def test_github_missing_default_branch_protection_is_failed_and_incomplete_action_is_inconclusive(self):
        with patch.object(live, "_configured", return_value=("fixture-owner", "fixture-repo", "fixture-token")), patch.object(
            live,
            "_json_request",
            side_effect=(
                {"default_branch": "main"},
                live.ConnectorHTTPError(404),
                {"workflow_runs": [{"name": "fixture workflow", "status": "in_progress", "html_url": "https://fixture.invalid/actions/1"}]},
            ),
        ):
            observations = live.github_release_gate()

        self.assertEqual(observations[0]["judgment"], "failed")
        self.assertIn("기본 브랜치 보호가 설정되지", observations[0]["summary"])
        self.assertEqual(observations[1]["judgment"], "inconclusive")
        self.assertIn("아직 완료되지", observations[1]["summary"])

    def test_github_branch_protection_denial_keeps_successful_actions_observation(self):
        with patch.object(live, "_configured", return_value=("fixture-owner", "fixture-repo", "fixture-token")), patch.object(
            live,
            "_json_request",
            side_effect=(
                {"default_branch": "main"},
                live.ConnectorHTTPError(403),
                {"workflow_runs": [{"name": "fixture workflow", "status": "completed", "conclusion": "success", "html_url": "https://fixture.invalid/actions/1"}]},
            ),
        ):
            observations = live.github_release_gate()

        self.assertEqual(observations[0]["judgment"], "inconclusive")
        self.assertEqual(observations[0]["summary"], "기본 브랜치 보호 상태를 조회하지 못했습니다.")
        self.assertEqual(observations[1]["judgment"], "passed")

    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2", "SECURITY_CONNECTOR_SECRET_ID": "gapzero/security-connectors"}, clear=True)
    @patch("gapzero.verification.live._aws_client", return_value=_ConnectorSecretClient())
    def test_connector_credentials_can_be_loaded_from_the_dedicated_secret(self, client):
        self.assertEqual(
            live._configured("GITHUB_OWNER", "GITHUB_REPOSITORY", "GITHUB_TOKEN"),
            ("whs4-GapZer0", "GapZer0_GRC", "fixture-token"),
        )
        client.assert_called_once_with("secretsmanager")


class LiveVerificationFailureRegressionTest(unittest.TestCase):
    def assert_inconclusive(self, observations: list[dict[str, str]]) -> None:
        self.assertTrue(observations)
        for item in observations:
            self.assertSetEqual(set(item), OBSERVATION_FIELDS)
            self.assertEqual(item["judgment"], "inconclusive")
            self.assertNotEqual(item["judgment"], "passed")

    def test_aws_connectivity_and_access_denials_are_never_passed(self) -> None:
        collectors = {
            "SCF-C-01": (live.aws_s3_baseline, "list_buckets"),
            "SNS-C-01": (live.aws_network_baseline, "get_paginator"),
            "IAM-C-02": (live.aws_iam_mfa, "generate_credential_report"),
        }

        for control_key, (collector, failing_method) in collectors.items():
            with self.subTest(control_key=control_key, condition="connection failure"):
                with patch.object(live, "_aws_client", side_effect=EndpointConnectionError(endpoint_url="https://fixture.invalid")):
                    self.assert_inconclusive(collector())

            with self.subTest(control_key=control_key, condition="access denied"):
                client = Mock()
                getattr(client, failing_method).side_effect = _access_denied(failing_method)
                with patch.object(live, "_aws_client", return_value=client):
                    self.assert_inconclusive(collector())

    def test_graph_github_and_wazuh_failures_are_never_passed(self) -> None:
        cases = (
            ("IAM-C-02", live.graph_mfa, "_graph_token"),
            ("IAM-E-02", live.graph_applications, "_graph_token"),
            ("APP-E-01", live.github_release_gate, "_json_request"),
            ("SCF-C-02", live.wazuh_agents, "_json_request"),
        )

        for control_key, collector, failing_boundary in cases:
            for condition in ("connection failure", "permission denied"):
                with self.subTest(control_key=control_key, condition=condition):
                    failure = live.ConnectorError(f"fixture-only {condition}")
                    if collector in (live.graph_mfa, live.graph_applications):
                        with patch.object(live, "_graph_token", side_effect=failure):
                            self.assert_inconclusive(collector())
                    elif collector is live.github_release_gate:
                        with patch.object(live, "_configured", return_value=("fixture-owner", "fixture-repo", "fixture-token")), patch.object(live, failing_boundary, side_effect=failure):
                            self.assert_inconclusive(collector())
                    else:
                        with patch.object(live, "_configured", return_value=("https://fixture.invalid", "fixture-user", "fixture-password")), patch.object(live, failing_boundary, side_effect=failure):
                            self.assert_inconclusive(collector())

    def test_real_provider_collectors_are_registered_for_target_controls(self) -> None:
        expected = {
            "SCF-C-01": (live.aws_s3_baseline,),
            "SNS-C-01": (live.aws_network_baseline,),
            "IAM-C-02": (live.aws_iam_mfa, live.graph_mfa),
            "IAM-E-02": (live.graph_applications,),
            "APP-E-01": (live.github_release_gate,),
        }
        self.assertEqual({key: live.COLLECTORS[key] for key in expected}, expected)


class LiveVerificationSnapshotTest(unittest.TestCase):
    control = snapshots.ScheduledControl(
        id="090001000901",
        instance_id="030001000901",
        common_control_id="080001000901",
        control_key="SCF-C-01",
        title="Secure configuration: AWS S3",
        frequency="monthly",
        created_at=datetime(2026, 8, 1, 0, 0, tzinfo=timezone.utc),
    )
    due_at = datetime(2026, 9, 29, 0, 0, tzinfo=timezone.utc)

    def test_monthly_cycle_uses_calendar_date_and_clock_time(self) -> None:
        latest = datetime(2026, 9, 29, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(
            snapshots.next_scheduled_at("monthly", latest),
            datetime(2026, 10, 29, 0, 0, tzinfo=timezone.utc),
        )

    def test_due_cycle_persists_json_evidence_version_test_run_and_library_link(self) -> None:
        connection = _SnapshotConnection(datetime(2026, 8, 29, 0, 0, tzinfo=timezone.utc))
        observations = [
            {
                "source": "AWS S3 API",
                "target": "fixture-bucket",
                "reference": "s3://fixture-bucket",
                "observed_at": "2026-09-30T00:00:00Z",
                "judgment": "failed",
                "summary": "fixture-only insecure configuration",
            },
            {
                "source": "AWS S3 API",
                "target": "fixture-unavailable-bucket",
                "reference": "s3://fixture-unavailable-bucket",
                "observed_at": "2026-09-30T00:00:00Z",
                "judgment": "inconclusive",
                "summary": "fixture-only permission denied",
            },
        ]
        allocated = {
            snapshots.ids.TEST_DEFINITION: "150001000901",
            snapshots.ids.EVIDENCE_ASSET: "110001000901",
            snapshots.ids.EVIDENCE_VERSION: "120001000901",
            snapshots.ids.EVIDENCE_LINK: "140001000901",
            snapshots.ids.TEST_RUN: "160001000901",
        }

        with patch.object(snapshots.ids, "next_id", side_effect=lambda _connection, kind: allocated[kind]), \
             patch.object(snapshots.storage, "put_bytes", return_value="fixture-s3-version") as put_bytes:
            created = snapshots.materialize_control_if_due(
                connection,
                self.control,
                collected_at=self.due_at,
                collect=lambda _control_key: observations,
            )

        self.assertEqual(created["judgment"], "failed")
        self.assertEqual(created["evidence_asset_id"], "110001000901")
        self.assertEqual(created["evidence_version_id"], "120001000901")
        self.assertEqual(created["test_run_id"], "160001000901")
        self.assertEqual(created["scheduled_for"], "2026-09-29T00:00:00Z")
        self.assertEqual(created["next_test_at"], "2026-10-29T00:00:00Z")
        payload = json.loads(put_bytes.call_args.args[1])
        self.assertEqual(payload["schema_version"], snapshots.SNAPSHOT_SCHEMA)
        self.assertEqual(payload["live_observations"], observations)
        self.assertEqual(payload["judgment"], "failed")
        statements = "\n".join(statement for statement, _ in connection.executed)
        self.assertIn("INSERT INTO evidence.evidence_assets", statements)
        self.assertIn("INSERT INTO evidence.evidence_versions", statements)
        self.assertIn("INSERT INTO evidence.control_evidence_links", statements)
        self.assertIn("INSERT INTO testing.test_runs", statements)
        self.assertIn("INSERT INTO testing.test_run_evidence", statements)
        self.assertIn("INSERT INTO testing.live_verification_snapshots", statements)
        self.assertIn("INSERT INTO audit.audit_events", statements)
        run_params = next(params for statement, params in connection.executed if "INSERT INTO testing.test_runs" in statement)
        self.assertIn("failed", run_params)

    def test_not_due_cycle_does_not_contact_provider_or_create_evidence(self) -> None:
        connection = _SnapshotConnection(datetime(2026, 9, 29, 0, 0, tzinfo=timezone.utc))
        collect = Mock(return_value=[])

        with patch.object(snapshots.storage, "put_bytes") as put_bytes:
            created = snapshots.materialize_control_if_due(
                connection,
                self.control,
                collected_at=datetime(2026, 10, 28, 23, 59, tzinfo=timezone.utc),
                collect=collect,
            )

        self.assertIsNone(created)
        collect.assert_not_called()
        put_bytes.assert_not_called()

    def test_missing_observation_is_stored_as_inconclusive_not_passed(self) -> None:
        connection = _SnapshotConnection(datetime(2026, 8, 29, 0, 0, tzinfo=timezone.utc))
        allocated = {
            snapshots.ids.TEST_DEFINITION: "150001000902",
            snapshots.ids.EVIDENCE_ASSET: "110001000902",
            snapshots.ids.EVIDENCE_VERSION: "120001000902",
            snapshots.ids.EVIDENCE_LINK: "140001000902",
            snapshots.ids.TEST_RUN: "160001000902",
        }

        with patch.object(snapshots.ids, "next_id", side_effect=lambda _connection, kind: allocated[kind]), \
             patch.object(snapshots.storage, "put_bytes", return_value=None):
            created = snapshots.materialize_control_if_due(
                connection,
                self.control,
                collected_at=self.due_at,
                collect=lambda _control_key: [],
            )

        self.assertEqual(created["judgment"], "inconclusive")
        run_params = next(params for statement, params in connection.executed if "INSERT INTO testing.test_runs" in statement)
        self.assertIn("inconclusive", run_params)


class LiveVerificationHttpContractTest(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = Store(Path(self.directory.name) / "test.sqlite3")
        self.store.initialize_local()
        self.app = create_app(config={"TESTING": True, "LOCAL_DEMO": True, "DOMAIN_STORE": self.store})
        self.client = self.app.test_client()

    def test_verification_response_keeps_live_observation_contract(self) -> None:
        observation = {
            "source": "AWS S3 API",
            "target": "fixture-secure-bucket",
            "reference": "s3://fixture-secure-bucket",
            "observed_at": "2026-09-30T00:00:00Z",
            "judgment": "inconclusive",
            "summary": "fixture-only provider result",
        }
        payload = {
            "instance_control_id": INSTANCE_CONTROL_ID,
            "definition": {"description": "fixture", "method": "fixture", "sample": "fixture", "pass_criteria": "fixture"},
            "cycle": {"evidence_total": 0, "passed_count": 0, "failed_count": 0, "inconclusive_count": 0, "status": "operating", "latest_tested_at": None, "next_test_at": None},
            "evidence_results": [],
            "live_observations": [observation],
        }

        @contextmanager
        def transaction():
            yield object()

        with patch("gapzero.verification.handlers.db.transaction", transaction), patch("gapzero.verification.handlers.service.response", return_value=payload) as response:
            result = self.client.get(f"/api/v1/instance-controls/{INSTANCE_CONTROL_ID}/verification")

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["definition"], payload["definition"])
        self.assertEqual(result.json["cycle"], payload["cycle"])
        self.assertEqual(result.json["evidence_results"], [])
        self.assertEqual(result.json["live_observations"], [observation])
        self.assertSetEqual(set(result.json["live_observations"][0]), OBSERVATION_FIELDS)
        response.assert_called_once()


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
