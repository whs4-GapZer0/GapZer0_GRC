"""Unit tests for real-provider Test & Review collectors.

These tests fake the provider transport only; the product collectors never
manufacture observations. A provider failure must remain visible as
``inconclusive`` rather than becoming a passing result.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch, sentinel
import zipfile

from botocore.exceptions import ClientError, EndpointConnectionError

from app import create_app
from domain_store import Store
from gapzero.auth import Caller
from gapzero.verification import live
from gapzero.verification import manual
from gapzero.verification import service
from gapzero.verification import snapshots
from gapzero.verification.connector_contract import normalize_observations
from gapzero.verification.connectors import google_sheets


INSTANCE_CONTROL_ID = "090001000001"
OBSERVATION_FIELDS = {"source", "target", "reference", "observed_at", "judgment", "summary"}
GITHUB_OWNER = "fixture-owner"
GITHUB_REPOSITORY = "fixture-repo"
GITHUB_SHA = "a" * 40
GITHUB_BASE = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPOSITORY}"


def _app_e01_bundle(
    *,
    commit_sha: str = GITHUB_SHA,
    trivy: object | None = None,
    semgrep: object | None = None,
    sbom: object | None = None,
) -> bytes:
    reports = {
        "trivy": ("trivy.json", {"Results": []} if trivy is None else trivy),
        "semgrep": ("semgrep.json", {"version": "fixture", "results": []} if semgrep is None else semgrep),
        "sbom": ("sbom.spdx.json", {"spdxVersion": "SPDX-2.3", "packages": [{"SPDXID": "SPDXRef-flask", "name": "flask", "versionInfo": "3.1.3"}]} if sbom is None else sbom),
    }
    files = {path: json.dumps(value, sort_keys=True).encode() for path, value in reports.values()}
    manifest = {
        "schema": live.APP_E01_MANIFEST_SCHEMA,
        "commit_sha": commit_sha,
        "reports": {
            kind: {"path": path, "sha256": sha256(files[path]).hexdigest()}
            for kind, (path, _value) in reports.items()
        },
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(live.APP_E01_MANIFEST_NAME, json.dumps(manifest, sort_keys=True))
        for path, body in files.items():
            archive.writestr(path, body)
    return buffer.getvalue()


def _github_routes(
    *,
    protection: object = None,
    runs: object = None,
    artifacts: object = None,
    pull_requests: object = None,
    code_alerts: object = None,
    secret_alerts: object = None,
    dependabot_alerts: object = None,
) -> dict[str, object]:
    run_payload = {"workflow_runs": []} if runs is None else runs
    artifact_payload = {"artifacts": []} if artifacts is None else artifacts
    return {
        GITHUB_BASE: {"default_branch": "main"},
        f"{GITHUB_BASE}/commits/main": {"sha": GITHUB_SHA},
        f"{GITHUB_BASE}/branches/main/protection": {"required_status_checks": {"contexts": ["verify"]}} if protection is None else protection,
        f"{GITHUB_BASE}/rules/branches/main": [],
        f"{GITHUB_BASE}/actions/runs?head_sha={GITHUB_SHA}&per_page=100": run_payload,
        f"{GITHUB_BASE}/actions/runs/42/artifacts?per_page=100": artifact_payload,
        f"{GITHUB_BASE}/pulls?state=open&per_page=100&page=1": [] if pull_requests is None else pull_requests,
        f"{GITHUB_BASE}/code-scanning/alerts?state=open&per_page=100": [] if code_alerts is None else code_alerts,
        f"{GITHUB_BASE}/secret-scanning/alerts?state=open&per_page=100": [] if secret_alerts is None else secret_alerts,
        f"{GITHUB_BASE}/dependabot/alerts?state=open&per_page=100": [] if dependabot_alerts is None else dependabot_alerts,
    }


def _github_run(
    *,
    conclusion: str = "success",
    run_id: int = 42,
    branch: str = "main",
    commit_sha: str = GITHUB_SHA,
) -> dict[str, object]:
    return {
        "id": run_id,
        "name": "verify",
        "head_sha": commit_sha,
        "head_branch": branch,
        "status": "completed",
        "conclusion": conclusion,
        "created_at": "2026-10-03T00:00:00Z",
        "html_url": f"https://github.com/fixture-owner/fixture-repo/actions/runs/{run_id}",
    }


def _route_response(routes: dict[str, object]):
    def response(url: str, **_kwargs):
        value = routes[url]
        if isinstance(value, Exception):
            raise value
        return value

    return response


def _access_denied(operation: str) -> ClientError:
    return ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "fixture-only denied"}}, operation
    )


class _S3Client:
    """S3, S3 Control and STS double: GetPublicAccessBlock exists on both S3 APIs."""

    def get_caller_identity(self):
        return {"Account": "111122223333"}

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


class _Paginator:
    def __init__(self, page):
        self.page = page

    def paginate(self):
        return [self.page]


class _Ec2Client:
    def __init__(self, security_groups, network_acls=None, route_tables=None, flow_logs=None, vpcs=None):
        self.pages = {
            "describe_security_groups": {"SecurityGroups": security_groups},
            "describe_network_acls": {"NetworkAcls": [] if network_acls is None else network_acls},
            "describe_route_tables": {"RouteTables": [] if route_tables is None else route_tables},
            "describe_flow_logs": {"FlowLogs": [{"FlowLogStatus": "ACTIVE"}] if flow_logs is None else flow_logs},
            "describe_vpcs": {"Vpcs": [] if vpcs is None else vpcs},
        }

    def get_paginator(self, name):
        return _Paginator(self.pages[name])


def _public_admin_group():
    return {
        "GroupId": "sg-123",
        "GroupName": "public-admin",
        "VpcId": "vpc-123",
        "IpPermissions": [{"IpProtocol": "tcp", "FromPort": 22, "ToPort": 22, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}],
    }


def _web_only_group():
    return {
        "GroupId": "sg-web",
        "GroupName": "public-web",
        "VpcId": "vpc-123",
        "IpPermissions": [
            {"IpProtocol": "tcp", "FromPort": 80, "ToPort": 80, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]},
            {"IpProtocol": "tcp", "FromPort": 443, "ToPort": 443, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]},
        ],
    }


def _netbox_baseline() -> dict[str, dict[str, object]]:
    return {
        "vpc-123": {
            "allow_internet_gateway": True,
            "allowed_public_tcp_ports": frozenset({80, 443}),
            "allowed_public_udp_ports": frozenset(),
            "require_vpc_flow_logs": True,
        }
    }


class _ConnectorSecretClient:
    def __init__(self, secret_string: str | None = None):
        self.secret_string = secret_string or '{"GITHUB_OWNER":"whs4-GapZer0","GITHUB_REPOSITORY":"GapZer0_GRC","GITHUB_TOKEN":"fixture-token"}'

    def get_secret_value(self, **_):
        return {"SecretString": self.secret_string}


class _StsClient:
    def __init__(self):
        self.calls = []

    def assume_role(self, **kwargs):
        self.calls.append(kwargs)
        return {"Credentials": {"AccessKeyId": "ASIAfixture", "SecretAccessKey": "fixture-secret", "SessionToken": "fixture-session"}}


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

    def __init__(self, latest_snapshot_at: datetime | None, manual_snapshot_at: datetime | None = None):
        self.latest_snapshot_at = latest_snapshot_at
        self.manual_snapshot_at = manual_snapshot_at
        self.executed: list[tuple[str, object]] = []

    def execute(self, statement, params=None):
        statement_text = str(statement)
        self.executed.append((statement_text, params))
        if "FROM testing.live_verification_snapshots" in statement_text:
            return _SnapshotQuery({"collected_at": self.latest_snapshot_at} if self.latest_snapshot_at else None)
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

        self.assertEqual([item["target"] for item in observations], ["AWS account", "private-records"])
        self.assertEqual({item["source"] for item in observations}, {"AWS S3 API"})
        self.assertEqual([item["judgment"] for item in observations], ["passed", "passed"])
        self.assertIn("계정 수준", observations[0]["summary"])

    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}, clear=True)
    @patch("gapzero.verification.live.boto3.client", return_value=_UnencryptedS3Client())
    def test_s3_baseline_reports_missing_encryption_as_failed(self, _client):
        observations = live.aws_s3_baseline()

        self.assertEqual(observations[1]["target"], "private-records")
        self.assertEqual(observations[1]["judgment"], "failed")

    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}, clear=True)
    @patch("gapzero.verification.live.boto3.client", return_value=_Ec2Client([_public_admin_group()]))
    def test_network_baseline_reports_public_ssh_as_failed(self, _client):
        observations = live.aws_network_baseline()

        self.assertEqual(observations[0]["target"], "public-admin")
        self.assertEqual(observations[0]["judgment"], "failed")

    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}, clear=True)
    @patch("gapzero.verification.live.boto3.client", return_value=_Ec2Client([_web_only_group()]))
    def test_network_baseline_does_not_treat_public_web_ports_as_admin(self, _client):
        observations = live.aws_network_baseline()

        self.assertEqual(observations[0]["judgment"], "passed")
        self.assertIn("SSH/RDP", observations[0]["summary"])

    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}, clear=True)
    @patch("gapzero.verification.live.boto3.client", return_value=_Ec2Client(
        [_web_only_group()],
        network_acls=[{"Entries": [{"Egress": False, "RuleAction": "allow", "Protocol": "-1", "CidrBlock": "0.0.0.0/0"}]}],
        route_tables=[{"Routes": [{"GatewayId": "igw-123", "DestinationCidrBlock": "0.0.0.0/0"}]}],
        flow_logs=[],
    ))
    def test_network_baseline_reads_nacl_route_and_flow_log_without_claiming_baseline_approval(self, _client):
        observations = live.aws_network_baseline()

        self.assertEqual([item["source"] for item in observations], [
            "AWS EC2 Security Groups", "NetBox network baseline", "AWS VPC Network ACLs", "AWS VPC Route Tables", "AWS VPC Flow Logs",
        ])
        self.assertEqual([item["judgment"] for item in observations], ["passed", "inconclusive", "inconclusive", "inconclusive", "inconclusive"])
        self.assertNotIn("igw-123", " ".join(item["summary"] for item in observations))

    def test_netbox_context_uses_read_only_token_and_validates_schema(self):
        response = {
            "is_active": True,
            "data": {
                "schema_version": live.NETBOX_NETWORK_BASELINE_SCHEMA,
                "aws_vpcs": {
                    "vpc-123": {
                        "allow_internet_gateway": True,
                        "allowed_public_tcp_ports": [80, 443],
                        "allowed_public_udp_ports": [],
                        "require_vpc_flow_logs": True,
                    }
                },
            },
        }
        with patch.object(live, "_configured", return_value=("https://netbox.fixture.invalid", "nbt_fixture", "42")), patch.object(
            live, "_netbox_context", return_value=sentinel.netbox_context
        ) as netbox_context, patch.object(
            live, "_json_request", return_value=response
        ) as request:
            baseline, context_id = live._netbox_network_baseline()

        self.assertEqual(context_id, "42")
        self.assertEqual(baseline["vpc-123"]["allowed_public_tcp_ports"], frozenset({80, 443}))
        self.assertEqual(request.call_args.args[0], "https://netbox.fixture.invalid/api/extras/config-contexts/42/")
        self.assertEqual(request.call_args.kwargs["headers"]["Authorization"], "Bearer nbt_fixture")
        self.assertIs(request.call_args.kwargs["context"], sentinel.netbox_context)
        netbox_context.assert_called_once_with()

    def test_netbox_private_ca_pem_extends_system_trust_without_disabling_tls(self):
        pem = "-----BEGIN CERTIFICATE-----\\nfixture\\n-----END CERTIFICATE-----"
        with patch.object(live, "_optional_configured", return_value=pem), patch(
            "gapzero.verification.live.ssl.create_default_context", return_value=sentinel.context
        ) as create_context:
            context = live._netbox_context()

        self.assertIs(context, sentinel.context)
        create_context.assert_called_once_with(cadata=pem)

    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}, clear=True)
    @patch("gapzero.verification.live.boto3.client")
    def test_netbox_baseline_evaluates_public_port_route_and_vpc_flow_log(self, client):
        client.return_value = _Ec2Client(
            [_web_only_group()],
            network_acls=[{
                "VpcId": "vpc-123",
                "NetworkAclId": "acl-123",
                "Entries": [
                    {"Egress": False, "RuleAction": "allow", "Protocol": "6", "CidrBlock": "0.0.0.0/0", "PortRange": {"From": 80, "To": 80}},
                    {"Egress": False, "RuleAction": "allow", "Protocol": "6", "CidrBlock": "0.0.0.0/0", "PortRange": {"From": 443, "To": 443}},
                ],
            }],
            route_tables=[{
                "VpcId": "vpc-123",
                "RouteTableId": "rtb-123",
                "Routes": [{"GatewayId": "igw-123", "DestinationCidrBlock": "0.0.0.0/0"}],
            }],
            flow_logs=[{"FlowLogId": "fl-123", "FlowLogStatus": "ACTIVE", "ResourceId": "vpc-123", "TrafficType": "ALL", "DeliverLogsStatus": "SUCCESS"}],
            vpcs=[{"VpcId": "vpc-123"}],
        )
        with patch.object(live, "_netbox_network_baseline", return_value=(_netbox_baseline(), "42")):
            observations = live.aws_network_baseline()

        self.assertTrue(all(item["judgment"] == "passed" for item in observations))
        self.assertIn("NetBox network baseline", [item["source"] for item in observations])
        baseline = [item for item in observations if item.get("kind") == "network_baseline"]
        self.assertEqual(len(baseline), 1)
        self.assertEqual(baseline[0]["target"], "vpc-123")
        self.assertIn("인터넷 게이트웨이 허용", baseline[0]["summary"])
        self.assertIn("공개 TCP 80, 443", baseline[0]["summary"])
        self.assertIn("공개 UDP 없음", baseline[0]["summary"])
        self.assertIn("VPC Flow Log(ACTIVE·ALL·전달 성공) 필수", baseline[0]["summary"])

    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}, clear=True)
    @patch("gapzero.verification.live.boto3.client")
    def test_netbox_baseline_fails_missing_required_vpc_flow_log(self, client):
        client.return_value = _Ec2Client([_web_only_group()], flow_logs=[], vpcs=[{"VpcId": "vpc-123"}])
        with patch.object(live, "_netbox_network_baseline", return_value=(_netbox_baseline(), "42")):
            observations = live.aws_network_baseline()

        flow_logs = [item for item in observations if item["source"] == "AWS VPC Flow Logs"]
        self.assertEqual([item["judgment"] for item in flow_logs], ["failed"])
        self.assertIn("ALL Traffic", flow_logs[0]["summary"])

    @patch.dict(os.environ, {}, clear=True)
    def test_unconfigured_github_never_looks_like_a_pass(self):
        observations = live.github_release_gate()

        self.assertEqual(observations[0]["judgment"], "inconclusive")
        self.assertIn("자격증명", observations[0]["summary"])

    def test_github_missing_default_branch_protection_is_failed_and_no_completed_action_is_inconclusive(self):
        routes = _github_routes(
            protection=live.ConnectorHTTPError(404),
            runs={"workflow_runs": [{"name": "fixture workflow", "status": "in_progress", "html_url": "https://fixture.invalid/actions/1"}]},
        )
        with patch.object(live, "_configured", return_value=(GITHUB_OWNER, GITHUB_REPOSITORY, "fixture-token")), patch.object(
            live, "_json_request", side_effect=_route_response(routes)
        ):
            observations = live.github_release_gate()

        self.assertEqual(observations[0]["judgment"], "failed")
        self.assertIn("기본 브랜치 보호가 설정되지", observations[0]["summary"])
        self.assertEqual(observations[1]["judgment"], "inconclusive")
        self.assertIn("완료된 GitHub Actions 실행", observations[1]["summary"])

    def test_github_branch_protection_denial_keeps_successful_actions_observation(self):
        routes = _github_routes(
            protection=live.ConnectorHTTPError(403),
            runs={"workflow_runs": [_github_run()]},
        )
        with patch.object(live, "_configured", return_value=(GITHUB_OWNER, GITHUB_REPOSITORY, "fixture-token")), patch.object(
            live, "_json_request", side_effect=_route_response(routes)
        ):
            observations = live.github_release_gate()

        self.assertEqual(observations[0]["judgment"], "inconclusive")
        self.assertEqual(observations[0]["summary"], "기본 브랜치 보호 상태를 조회하지 못했습니다.")
        self.assertEqual(observations[1]["judgment"], "passed")

    def test_github_plan_without_branch_protection_fails_instead_of_blaming_the_token(self):
        routes = _github_routes(
            protection=live.ConnectorHTTPError(403, live.GITHUB_PLAN_FEATURE_UNAVAILABLE),
            runs={"workflow_runs": [_github_run()]},
        )
        with patch.object(live, "_configured", return_value=(GITHUB_OWNER, GITHUB_REPOSITORY, "fixture-token")), patch.object(
            live, "_json_request", side_effect=_route_response(routes)
        ):
            observations = live.github_release_gate()

        self.assertEqual(observations[0]["judgment"], "failed")
        self.assertIn("GitHub 무료 요금제", observations[0]["summary"])
        self.assertEqual(observations[1]["judgment"], "passed")

    def test_github_plan_limit_body_maps_to_a_bounded_provider_code(self):
        import io
        from urllib.error import HTTPError

        body = b'{"message":"Upgrade to GitHub Pro or make this repository public to enable this feature.","status":"403"}'
        error = HTTPError("https://api.github.com/x", 403, "Forbidden", {}, io.BytesIO(body))
        self.assertEqual(live._provider_error_code(error), live.GITHUB_PLAN_FEATURE_UNAVAILABLE)
        other = HTTPError("https://api.github.com/x", 403, "Forbidden", {}, io.BytesIO(b'{"message":"Resource not accessible by personal access token"}'))
        self.assertIsNone(live._provider_error_code(other))

    def test_github_security_gates_do_not_expose_alert_details(self):
        routes = _github_routes(
            runs={"workflow_runs": [_github_run()]},
            artifacts={"artifacts": [{"id": 12, "name": live.APP_E01_ARTIFACT_NAME, "expired": False, "size_in_bytes": 1024}]},
            code_alerts=[{"rule": {"security_severity_level": "critical", "description": "do not expose"}}],
            dependabot_alerts=[{"security_advisory": {"severity": "high", "summary": "do not expose"}}],
        )
        with patch.object(live, "_configured", return_value=(GITHUB_OWNER, GITHUB_REPOSITORY, "fixture-token")), patch.object(
            live, "_json_request", side_effect=_route_response(routes)
        ), patch.object(live, "_bytes_request", return_value=_app_e01_bundle()):
            observations = live.github_release_gate()

        by_source = {item["source"]: item for item in observations}
        self.assertEqual(by_source["GitHub Code Scanning"]["judgment"], "failed")
        self.assertEqual(by_source["GitHub Secret Scanning"]["judgment"], "passed")
        self.assertEqual(by_source["GitHub Dependabot"]["judgment"], "failed")
        self.assertNotIn("do not expose", " ".join(item["summary"] for item in observations))

    def test_github_app_e01_artifacts_are_bound_to_the_default_branch_sha(self):
        routes = _github_routes(
            runs={"workflow_runs": [_github_run()]},
            artifacts={"artifacts": [{"id": 12, "name": live.APP_E01_ARTIFACT_NAME, "expired": False, "size_in_bytes": 1024}]},
        )
        with patch.object(live, "_configured", return_value=(GITHUB_OWNER, GITHUB_REPOSITORY, "fixture-token")), patch.object(
            live, "_json_request", side_effect=_route_response(routes)
        ), patch.object(live, "_bytes_request", return_value=_app_e01_bundle()):
            observations = live.github_release_gate()

        by_source = {item["source"]: item for item in observations}
        self.assertEqual(by_source["GitHub Actions"]["judgment"], "passed")
        self.assertEqual(
            [by_source[source]["judgment"] for source in ("GitHub Actions Trivy", "GitHub Actions Semgrep", "GitHub Actions SBOM")],
            ["passed", "passed", "passed"],
        )

    def test_github_app_e01_manages_an_open_pull_request_branch_and_persists_its_failure_context(self):
        feature_branch = "codex/app-e01-evidence-bundle"
        feature_sha = "b" * 40
        routes = _github_routes(
            runs={"workflow_runs": [_github_run()]},
            pull_requests=[{
                "number": 17,
                "head": {
                    "ref": feature_branch,
                    "sha": feature_sha,
                    "repo": {"full_name": f"{GITHUB_OWNER}/{GITHUB_REPOSITORY}"},
                },
            }],
        )
        routes.update({
            f"{GITHUB_BASE}/actions/runs?head_sha={feature_sha}&per_page=100": {
                "workflow_runs": [_github_run(
                    conclusion="failure", run_id=43, branch=feature_branch, commit_sha=feature_sha,
                )],
            },
            f"{GITHUB_BASE}/actions/runs/43/artifacts?per_page=100": {
                "artifacts": [{"id": 13, "name": live.APP_E01_ARTIFACT_NAME, "expired": False, "size_in_bytes": 1024}],
            },
        })
        trivy = {"Results": [{"Vulnerabilities": [{"Severity": "CRITICAL"}]}]}
        semgrep = {"version": "fixture", "results": [{"check_id": "fixture.rule"}]}
        with patch.object(
            live, "_configured", return_value=(GITHUB_OWNER, GITHUB_REPOSITORY, "fixture-token"),
        ), patch.object(live, "_json_request", side_effect=_route_response(routes)), patch.object(
            live, "_bytes_request", return_value=_app_e01_bundle(commit_sha=feature_sha, trivy=trivy, semgrep=semgrep),
        ):
            observations = live.github_release_gate()

        feature_observations = [item for item in observations if item.get("branch") == feature_branch]
        by_source = {item["source"]: item for item in feature_observations}
        self.assertEqual(by_source["GitHub Actions"]["judgment"], "failed")
        self.assertEqual(by_source["GitHub Actions Trivy"]["judgment"], "failed")
        self.assertEqual(by_source["GitHub Actions Semgrep"]["judgment"], "failed")
        self.assertEqual(by_source["GitHub Actions SBOM"]["judgment"], "passed")
        self.assertEqual(by_source["GitHub Actions Trivy"]["commit_sha"], feature_sha)
        self.assertEqual(by_source["GitHub Actions Trivy"]["workflow_run_id"], "43")
        self.assertEqual(normalize_observations([by_source["GitHub Actions Trivy"]])[0], by_source["GitHub Actions Trivy"])
        self.assertEqual(snapshots.judgment_for(observations), "failed")

    def test_github_app_e01_excludes_a_branch_without_an_open_pull_request(self):
        unreviewed_branch = "codex/unreviewed"
        unreviewed_sha = "c" * 40
        routes = _github_routes(runs={"workflow_runs": [
            _github_run(),
            _github_run(conclusion="failure", run_id=44, branch=unreviewed_branch, commit_sha=unreviewed_sha),
        ]})
        with patch.object(live, "_configured", return_value=(GITHUB_OWNER, GITHUB_REPOSITORY, "fixture-token")), patch.object(
            live, "_json_request", side_effect=_route_response(routes),
        ):
            observations = live.github_release_gate()

        self.assertNotIn(unreviewed_branch, {item.get("branch") for item in observations})

    def test_github_app_e01_artifact_sha_mismatch_is_inconclusive(self):
        routes = _github_routes(
            runs={"workflow_runs": [_github_run()]},
            artifacts={"artifacts": [{"id": 12, "name": live.APP_E01_ARTIFACT_NAME, "expired": False, "size_in_bytes": 1024}]},
        )
        with patch.object(live, "_configured", return_value=(GITHUB_OWNER, GITHUB_REPOSITORY, "fixture-token")), patch.object(
            live, "_json_request", side_effect=_route_response(routes)
        ), patch.object(live, "_bytes_request", return_value=_app_e01_bundle(commit_sha="b" * 40)):
            observations = live.github_release_gate()

        artifact_observations = [item for item in observations if item["source"].startswith("GitHub Actions ") and item["source"] != "GitHub Actions"]
        self.assertEqual([item["judgment"] for item in artifact_observations], ["inconclusive", "inconclusive", "inconclusive"])

    def test_github_app_e01_critical_trivy_finding_fails(self):
        routes = _github_routes(
            runs={"workflow_runs": [_github_run()]},
            artifacts={"artifacts": [{"id": 12, "name": live.APP_E01_ARTIFACT_NAME, "expired": False, "size_in_bytes": 1024}]},
        )
        trivy = {"Results": [{"Vulnerabilities": [{"Severity": "CRITICAL"}]}]}
        with patch.object(live, "_configured", return_value=(GITHUB_OWNER, GITHUB_REPOSITORY, "fixture-token")), patch.object(
            live, "_json_request", side_effect=_route_response(routes)
        ), patch.object(live, "_bytes_request", return_value=_app_e01_bundle(trivy=trivy)):
            observations = live.github_release_gate()

        by_source = {item["source"]: item for item in observations}
        self.assertEqual(by_source["GitHub Actions Trivy"]["judgment"], "failed")

    def test_github_app_e01_missing_or_expired_artifact_is_inconclusive(self):
        routes = _github_routes(
            runs={"workflow_runs": [_github_run()]},
            artifacts={"artifacts": [{"id": 12, "name": live.APP_E01_ARTIFACT_NAME, "expired": True, "size_in_bytes": 1024}]},
        )
        with patch.object(live, "_configured", return_value=(GITHUB_OWNER, GITHUB_REPOSITORY, "fixture-token")), patch.object(
            live, "_json_request", side_effect=_route_response(routes)
        ):
            observations = live.github_release_gate()

        artifact_observations = [item for item in observations if item["source"].startswith("GitHub Actions ") and item["source"] != "GitHub Actions"]
        self.assertEqual([item["judgment"] for item in artifact_observations], ["inconclusive", "inconclusive", "inconclusive"])

    def test_github_app_e01_artifact_access_denial_and_malformed_zip_are_inconclusive(self):
        cases = (
            (live.ConnectorHTTPError(403), None),
            ({"artifacts": [{"id": 12, "name": live.APP_E01_ARTIFACT_NAME, "expired": False, "size_in_bytes": 1024}]}, b"not-a-zip"),
        )
        for artifacts, bundle in cases:
            with self.subTest(artifacts=artifacts):
                routes = _github_routes(runs={"workflow_runs": [_github_run()]}, artifacts=artifacts)
                with patch.object(live, "_configured", return_value=(GITHUB_OWNER, GITHUB_REPOSITORY, "fixture-token")), patch.object(
                    live, "_json_request", side_effect=_route_response(routes)
                ), patch.object(live, "_bytes_request", return_value=bundle):
                    observations = live.github_release_gate()

                artifact_observations = [item for item in observations if item["source"].startswith("GitHub Actions ") and item["source"] != "GitHub Actions"]
                self.assertEqual([item["judgment"] for item in artifact_observations], ["inconclusive", "inconclusive", "inconclusive"])

    def test_graph_conditional_access_requires_an_enabled_global_mfa_policy(self):
        policy = {
            "state": "enabled",
            "grantControls": {"builtInControls": ["mfa"]},
            "conditions": {"users": {"includeUsers": ["All"], "excludeUsers": []}, "applications": {"includeApplications": ["All"]}},
        }
        with patch.object(live, "_graph_token", return_value=("fixture-token", "https://graph.microsoft.com/v1.0")), patch.object(
            live, "_json_request", return_value={"value": [policy]},
        ):
            observations = live.graph_conditional_access()

        self.assertEqual(observations[0]["judgment"], "passed")

    def test_graph_conditional_access_without_a_global_mfa_policy_fails(self):
        policy = {
            "state": "enabled",
            "grantControls": {"builtInControls": ["mfa"]},
            "conditions": {
                "users": {"includeUsers": ["All"], "excludeUsers": ["breakglass-user-id"]},
                "applications": {"includeApplications": ["All"]},
            },
        }
        with patch.object(live, "_graph_token", return_value=("fixture-token", "https://graph.microsoft.com/v1.0")), patch.object(
            live, "_json_request", return_value={"value": [policy]},
        ):
            observations = live.graph_conditional_access()

        self.assertEqual(observations[0]["judgment"], "failed")
        self.assertIn("정책이 없습니다", observations[0]["summary"])

    def test_graph_conditional_access_uses_security_defaults_on_entra_free(self):
        graph = "https://graph.microsoft.com/v1.0"
        ca_url = graph + "/identity/conditionalAccess/policies?$select=id,displayName,state,conditions,grantControls&$top=100"
        defaults_url = graph + "/policies/identitySecurityDefaultsEnforcementPolicy"
        for enabled, judgment in ((True, "passed"), (False, "failed")):
            with self.subTest(enabled=enabled):
                routes = {
                    ca_url: live.ConnectorHTTPError(403, live.GRAPH_NON_PREMIUM_TENANT_ERROR),
                    defaults_url: {"id": "00000000000000000000", "isEnabled": enabled},
                }
                with patch.object(live, "_graph_token", return_value=("fixture-token", graph)), patch.object(
                    live, "_json_request", side_effect=_route_response(routes),
                ):
                    observations = live.graph_conditional_access()
                self.assertEqual([item["judgment"] for item in observations], [judgment])
                self.assertEqual(observations[0]["reference"], "/policies/identitySecurityDefaultsEnforcementPolicy")
                self.assertIn("Entra ID Free", observations[0]["summary"])

    def test_graph_conditional_access_without_any_policy_checks_security_defaults(self):
        graph = "https://graph.microsoft.com/v1.0"
        routes = {
            graph + "/identity/conditionalAccess/policies?$select=id,displayName,state,conditions,grantControls&$top=100": {"value": []},
            graph + "/policies/identitySecurityDefaultsEnforcementPolicy": {"isEnabled": True},
        }
        with patch.object(live, "_graph_token", return_value=("fixture-token", graph)), patch.object(
            live, "_json_request", side_effect=_route_response(routes),
        ):
            observations = live.graph_conditional_access()
        self.assertEqual(observations[0]["judgment"], "passed")
        self.assertEqual(observations[0]["source"], "Microsoft Graph security defaults")

    def test_graph_conditional_access_permission_denial_stays_inconclusive(self):
        graph = "https://graph.microsoft.com/v1.0"
        with patch.object(live, "_graph_token", return_value=("fixture-token", graph)), patch.object(
            live, "_json_request", side_effect=live.ConnectorHTTPError(403, "AccessDenied"),
        ):
            observations = live.graph_conditional_access()
        self.assertEqual(observations[0]["judgment"], "inconclusive")

    def test_graph_mfa_reads_admin_authentication_methods_on_entra_free(self):
        graph = "https://graph.microsoft.com/v1.0"
        routes = {
            graph + "/reports/authenticationMethods/userRegistrationDetails?$select=userPrincipalName,isMfaRegistered,isAdmin&$top=100":
                live.ConnectorHTTPError(403, live.GRAPH_NON_PREMIUM_TENANT_ERROR),
            graph + "/directoryRoles?$select=id,displayName": {"value": [{"id": "role-1", "displayName": "Global Administrator"}]},
            graph + "/directoryRoles/role-1/members?$select=id,userPrincipalName": {"value": [
                {"@odata.type": "#microsoft.graph.user", "id": "user-1", "userPrincipalName": "admin@example.test"},
                {"@odata.type": "#microsoft.graph.user", "id": "user-2", "userPrincipalName": "ops@example.test"},
                {"@odata.type": "#microsoft.graph.servicePrincipal", "id": "sp-1"},
            ]},
            graph + "/users/user-1/authentication/methods": {"value": [
                {"@odata.type": "#microsoft.graph.passwordAuthenticationMethod"},
                {"@odata.type": "#microsoft.graph.microsoftAuthenticatorAuthenticationMethod"},
            ]},
            graph + "/users/user-2/authentication/methods": {"value": [
                {"@odata.type": "#microsoft.graph.passwordAuthenticationMethod"},
                {"@odata.type": "#microsoft.graph.emailAuthenticationMethod"},
            ]},
        }
        with patch.object(live, "_graph_token", return_value=("fixture-token", graph)), patch.object(
            live, "_json_request", side_effect=_route_response(routes),
        ):
            observations = live.graph_mfa()
        self.assertEqual(
            [(item["target"], item["judgment"]) for item in observations],
            [("admin@example.test", "passed"), ("ops@example.test", "failed")],
        )
        self.assertTrue(all(item["source"] == "Microsoft Graph authentication methods" for item in observations))

    def _iem_c_05_routes(self, audits: list[dict[str, object]]) -> dict[str, object]:
        graph = "https://graph.microsoft.com/v1.0"
        audit_filter = "activityDateTime%20ge%202026-10-02T00%3A00%3A00Z"
        return {
            graph + f"/auditLogs/directoryAudits?$filter={audit_filter}&$top=500": {"value": audits},
            graph + "/directoryRoles?$select=id,displayName": {"value": [
                {"id": "role-admin", "displayName": "Global Administrator"},
                {"id": "role-reader", "displayName": "Global Reader"},
                {"id": "role-device", "displayName": "Microsoft Entra Joined Device Local Administrator"},
                {"id": "role-guest", "displayName": "Guest Inviter"},
            ]},
            graph + "/directoryRoles/role-admin/members?$select=id,userPrincipalName,displayName": {"value": [
                {"@odata.type": "#microsoft.graph.user", "id": "admin-1", "userPrincipalName": "admin@example.test"},
                {"@odata.type": "#microsoft.graph.servicePrincipal", "id": "sp-admin", "displayName": "approved-automation"},
            ]},
        }

    def _iem_c_05(self, audits: list[dict[str, object]], settings: dict[str, str] | None = None) -> list[dict[str, str]]:
        graph = "https://graph.microsoft.com/v1.0"
        values = settings or {}
        with patch.object(live, "_graph_token", return_value=("fixture-token", graph)), patch.object(
            live, "_json_request", side_effect=_route_response(self._iem_c_05_routes(audits)),
        ), patch.object(live, "_connector_value", side_effect=lambda name: values.get(name, "")):
            return live.graph_iem_c_05_directory_audit_review(now=datetime(2026, 10, 3, tzinfo=timezone.utc))

    @staticmethod
    def _consent(audit_id: str, user_id: str, upn: str, *, admin_consent: bool) -> dict[str, object]:
        return {
            "id": audit_id, "category": "ApplicationManagement", "activityDisplayName": "Consent to application", "result": "success",
            "initiatedBy": {"user": {"id": user_id, "userPrincipalName": upn}},
            "targetResources": [{"modifiedProperties": [
                {"displayName": "ConsentContext.IsAdminConsent", "newValue": '"True"' if admin_consent else '"False"'},
                {"displayName": "ConsentContext.OnBehalfOfAll", "newValue": '"False"'},
            ]}],
        }

    def test_iem_c_05_ignores_self_consent_and_honours_approved_actors(self):
        audits = [
            self._consent("c1", "user-9", "dev@example.test", admin_consent=False),
            self._consent("c2", "user-9", "dev@example.test", admin_consent=True),
            {"id": "c3", "category": "ApplicationManagement", "activityDisplayName": "Add delegated permission grant", "result": "success",
             "initiatedBy": {"user": {"id": "user-9", "userPrincipalName": "dev@example.test"}},
             "targetResources": [{"modifiedProperties": [{"displayName": "DelegatedPermissionGrant.ConsentType", "newValue": '"Principal"'}]}]},
            {"id": "c4", "category": "ApplicationManagement", "activityDisplayName": "Add service principal credentials", "result": "success",
             "initiatedBy": {"app": {"servicePrincipalId": "sp-ci", "appId": "app-ci", "displayName": "deploy-automation"}}},
            {"id": "c5", "category": "UserManagement", "activityDisplayName": "Delete user", "result": "success",
             "initiatedBy": {"user": {"id": "device-admin", "userPrincipalName": "device@example.test"}}},
        ]
        routes_extra = {"https://graph.microsoft.com/v1.0/directoryRoles/role-device/members?$select=id,userPrincipalName,displayName": {"value": [
            {"@odata.type": "#microsoft.graph.user", "id": "device-admin", "userPrincipalName": "device@example.test"},
        ]}}
        graph = "https://graph.microsoft.com/v1.0"
        routes = {**self._iem_c_05_routes(audits), **routes_extra}
        with patch.object(live, "_graph_token", return_value=("fixture-token", graph)), patch.object(
            live, "_json_request", side_effect=_route_response(routes),
        ), patch.object(live, "_connector_value", side_effect=lambda name: {"IEM_C05_APPROVED_ACTORS": '["APP-CI"]'}.get(name, "")):
            observations = live.graph_iem_c_05_directory_audit_review(now=datetime(2026, 10, 3, tzinfo=timezone.utc))

        self.assertEqual(
            [(item["target"], item["finding_id"]) for item in observations],
            [("dev@example.test", "c2"), ("device@example.test", "c5")],
        )

    def test_iem_c_05_actorless_high_risk_records_are_inconclusive(self):
        audits = [{"id": "x1", "category": "RoleManagement", "activityDisplayName": "Add member to role", "result": "success", "initiatedBy": {}}]
        observations = self._iem_c_05(audits)
        self.assertEqual([item["judgment"] for item in observations], ["inconclusive"])
        self.assertIn("수행 주체", observations[0]["summary"])

    def test_iem_c_05_unexpected_read_errors_are_inconclusive(self):
        graph = "https://graph.microsoft.com/v1.0"
        with patch.object(live, "_graph_token", return_value=("fixture-token", graph)), patch.object(
            live, "_json_request", side_effect=ConnectionResetError("reset"),
        ), patch.object(live, "_connector_value", return_value=""):
            observations = live.graph_iem_c_05_directory_audit_review()
        self.assertEqual([item["judgment"] for item in observations], ["inconclusive"])

    def test_iem_c_05_flags_high_risk_directory_changes_by_non_administrators(self):
        audits = [
            {"id": "a1", "category": "RoleManagement", "activityDisplayName": "Add member to role", "result": "success",
             "initiatedBy": {"user": {"id": "admin-1", "userPrincipalName": "admin@example.test", "ipAddress": "198.51.100.7"}}},
            {"id": "a2", "category": "ApplicationManagement", "activityDisplayName": "Update application \u2013 Certificates and secrets management ", "result": "success",
             "initiatedBy": {"user": {"id": "user-9", "userPrincipalName": "dev@example.test", "ipAddress": "198.51.100.8"}}},
            {"id": "a3", "category": "Policy", "activityDisplayName": "Update policy", "result": "failure",
             "initiatedBy": {"app": {"servicePrincipalId": "sp-unknown", "displayName": "unknown-app"}}},
            {"id": "a4", "category": "UserManagement", "activityDisplayName": "Delete user", "result": "success",
             "initiatedBy": {"user": {"id": "reader-1", "userPrincipalName": "reader@example.test"}}},
            {"id": "a5", "category": "UserManagement", "activityDisplayName": "Update user", "result": "success",
             "initiatedBy": {"user": {"id": "user-9", "userPrincipalName": "dev@example.test"}}},
            {"id": "a6", "category": "ApplicationManagement", "activityDisplayName": "Consent to application", "result": "success",
             "initiatedBy": {"app": {"servicePrincipalId": "sp-admin", "displayName": "approved-automation"}}},
        ]

        observations = self._iem_c_05(audits)

        self.assertEqual(
            [(item["target"], item["judgment"], item["finding_id"]) for item in observations],
            [("dev@example.test", "failed", "a2"), ("unknown-app", "failed", "a3"), ("reader@example.test", "failed", "a4")],
        )
        self.assertIn("앱 비밀키·인증서 추가", observations[0]["summary"])
        self.assertIn("작업 시도", observations[1]["summary"])
        self.assertNotIn("198.51.100", str(observations))

    def test_iem_c_05_passes_when_high_risk_changes_came_from_administrators(self):
        audits = [
            {"id": "a1", "category": "RoleManagement", "activityDisplayName": "Add member to role", "result": "success",
             "initiatedBy": {"user": {"id": "admin-1", "userPrincipalName": "admin@example.test"}}},
            {"id": "a2", "category": "UserManagement", "activityDisplayName": "Update user", "result": "success",
             "initiatedBy": {"user": {"id": "user-9", "userPrincipalName": "dev@example.test"}}},
        ]

        observations = self._iem_c_05(audits)

        self.assertEqual([item["judgment"] for item in observations], ["passed"])
        self.assertIn("감사 기록 2건", observations[0]["summary"])
        self.assertIn("고위험 작업 1건", observations[0]["summary"])

    def test_iem_c_05_read_failures_stay_inconclusive(self):
        graph = "https://graph.microsoft.com/v1.0"
        with patch.object(live, "_graph_token", return_value=("fixture-token", graph)), patch.object(
            live, "_json_request", side_effect=live.ConnectorHTTPError(403, "Authorization_RequestDenied"),
        ):
            observations = live.graph_iem_c_05_directory_audit_review()
        self.assertEqual([item["judgment"] for item in observations], ["inconclusive"])

    def test_graph_mfa_other_permission_errors_stay_inconclusive(self):
        graph = "https://graph.microsoft.com/v1.0"
        with patch.object(live, "_graph_token", return_value=("fixture-token", graph)), patch.object(
            live, "_json_request", side_effect=live.ConnectorHTTPError(403, "Authorization_RequestDenied"),
        ):
            observations = live.graph_mfa()
        self.assertEqual([item["judgment"] for item in observations], ["inconclusive"])

    def test_json_request_keeps_only_the_provider_error_code(self):
        from urllib.error import HTTPError

        body = json.dumps({"error": {"code": live.GRAPH_NON_PREMIUM_TENANT_ERROR, "message": "tenant fixture-tenant-detail"}}).encode()
        failure = HTTPError("https://graph.microsoft.com/v1.0/auditLogs/signIns", 403, "Forbidden", {}, io.BytesIO(body))
        with patch.object(live, "urlopen", side_effect=failure):
            with self.assertRaises(live.ConnectorHTTPError) as raised:
                live._json_request("https://graph.microsoft.com/v1.0/auditLogs/signIns")
        self.assertEqual(raised.exception.status_code, 403)
        self.assertEqual(raised.exception.provider_code, live.GRAPH_NON_PREMIUM_TENANT_ERROR)
        self.assertNotIn("fixture-tenant-detail", str(raised.exception))

    @patch.dict(os.environ, {}, clear=True)
    def test_graph_missing_configuration_identifies_only_required_setting_names(self):
        observation = live.graph_mfa()[0]

        self.assertEqual(observation["judgment"], "inconclusive")
        self.assertIn("ENTRA_TENANT_ID, ENTRA_CLIENT_ID, ENTRA_CLIENT_SECRET", observation["summary"])
        self.assertNotIn("client_secret=", observation["summary"])

    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2", "SECURITY_CONNECTOR_SECRET_ID": "gapzero/security-connectors"}, clear=True)
    @patch("gapzero.verification.live._direct_aws_client", return_value=_ConnectorSecretClient())
    def test_connector_credentials_can_be_loaded_from_the_dedicated_secret(self, client):
        self.assertEqual(
            live._configured("GITHUB_OWNER", "GITHUB_REPOSITORY", "GITHUB_TOKEN"),
            ("whs4-GapZer0", "GapZer0_GRC", "fixture-token"),
        )
        client.assert_called_once_with("secretsmanager")

    @patch.dict(os.environ, {
        "AWS_REGION": "ap-northeast-2",
        "WAZUH_CONNECTOR_SECRET_ID": "gapzero/wazuh-connector",
    }, clear=True)
    @patch("gapzero.verification.live._direct_aws_client", return_value=_ConnectorSecretClient('{"WAZUH_API_URL":"https://wazuh.internal"}'))
    def test_wazuh_connector_value_uses_the_dedicated_wazuh_secret(self, client):
        self.assertEqual(live._connector_value("WAZUH_API_URL"), "https://wazuh.internal")
        client.assert_called_once_with("secretsmanager")

    @patch.dict(os.environ, {
        "AWS_REGION": "ap-northeast-2",
        "AWS_TARGET_ROLE_ARN": "arn:aws:iam::992764023398:role/GapZeroReadOnlyRole",
        "AWS_TARGET_ROLE_EXTERNAL_ID": "gapzero-chibbo-readonly-v1",
    }, clear=True)
    @patch("gapzero.verification.live.boto3.client")
    @patch("gapzero.verification.live._direct_aws_client")
    def test_aws_target_role_uses_short_lived_sts_credentials(self, direct_client, boto_client):
        sts = _StsClient()
        direct_client.return_value = sts
        target_client = sentinel.target_client
        boto_client.return_value = target_client

        self.assertIs(live._aws_client("ec2"), target_client)
        self.assertEqual(sts.calls, [{
            "RoleArn": "arn:aws:iam::992764023398:role/GapZeroReadOnlyRole",
            "RoleSessionName": "gapzero-live-read",
            "ExternalId": "gapzero-chibbo-readonly-v1",
        }])
        boto_client.assert_called_once_with(
            "ec2", region_name="ap-northeast-2", config=live.AWS_CONFIG,
            aws_access_key_id="ASIAfixture", aws_secret_access_key="fixture-secret", aws_session_token="fixture-session",
        )

    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2", "SECURITY_CONNECTOR_SECRET_ID": "gapzero/security-connectors"}, clear=True)
    @patch("gapzero.verification.live.boto3.client")
    @patch("gapzero.verification.live._direct_aws_client")
    def test_aws_target_role_from_connector_secret_uses_direct_secret_and_sts_clients(self, direct_client, boto_client):
        secret_client = _ConnectorSecretClient('{"AWS_TARGET_ROLE_ARN":"arn:aws:iam::992764023398:role/GapZeroReadOnlyRole","AWS_TARGET_ROLE_EXTERNAL_ID":"gapzero-chibbo-readonly-v1"}')
        sts = _StsClient()
        direct_client.side_effect = [secret_client, sts]
        target_client = sentinel.target_client
        boto_client.return_value = target_client

        self.assertIs(live._aws_client("s3"), target_client)
        self.assertEqual(direct_client.call_args_list, [call("secretsmanager"), call("sts")])
        self.assertEqual(sts.calls, [{
            "RoleArn": "arn:aws:iam::992764023398:role/GapZeroReadOnlyRole",
            "RoleSessionName": "gapzero-live-read",
            "ExternalId": "gapzero-chibbo-readonly-v1",
        }])
        boto_client.assert_called_once_with(
            "s3", region_name="ap-northeast-2", config=live.AWS_CONFIG,
            aws_access_key_id="ASIAfixture", aws_secret_access_key="fixture-secret", aws_session_token="fixture-session",
        )


class PersonnelIamLifecycleCollectorTest(unittest.TestCase):
    check = google_sheets.PersonnelIamLifecycleCheck(
        "IAM-C-03",
        None,
        "05_인원·권한_관리대장",
        "personnel",
        "사번",
        "퇴사일",
        "EmployeeId",
        "AccountType",
        "human",
        "service",
        0,
    )

    def ledger(self, *records):
        return google_sheets.PersonnelLifecycleLedger(
            self.check,
            "https://drive.example/personnel",
            tuple(
                google_sheets.PersonnelLifecycleRecord(employee_id, termination_date, index)
                for index, (employee_id, termination_date) in enumerate(records, start=2)
            ),
        )

    def client(self, report_rows, tags, *, access_keys=None, service_credentials=None,
               ssh_keys=None, signing_certificates=None):
        headers = [
            "user", "password_enabled", "access_key_1_active", "access_key_2_active",
            "cert_1_active", "cert_2_active",
        ]
        content = "\n".join([",".join(headers), *(
            ",".join(str(row.get(header, "false" if header != "user" else "")) for header in headers)
            for row in report_rows
        )]).encode()
        client = Mock()
        client.generate_credential_report.return_value = {"State": "COMPLETE"}
        client.get_credential_report.return_value = {
            "Content": content,
            "GeneratedTime": datetime(2026, 10, 3, tzinfo=timezone.utc),
        }
        client.list_user_tags.side_effect = lambda UserName, **_: {"Tags": tags.get(UserName, [])}
        client.list_access_keys.side_effect = lambda UserName, **_: {"AccessKeyMetadata": (access_keys or {}).get(UserName, [])}
        client.list_service_specific_credentials.side_effect = lambda UserName, **_: {
            "ServiceSpecificCredentials": (service_credentials or {}).get(UserName, []),
        }
        client.list_ssh_public_keys.side_effect = lambda UserName, **_: {"SSHPublicKeys": (ssh_keys or {}).get(UserName, [])}
        client.list_signing_certificates.side_effect = lambda UserName, **_: {
            "Certificates": (signing_certificates or {}).get(UserName, []),
        }
        return client

    def collect(self, ledger, client):
        with patch.object(google_sheets, "personnel_lifecycle_ledger", return_value=ledger):
            return live._personnel_iam_lifecycle_observations(
                self.check,
                today=datetime(2026, 10, 3, tzinfo=timezone.utc),
                iam_client=client,
            )

    def test_departed_human_with_active_iam_credential_fails_without_personal_identifiers(self):
        observations = self.collect(
            self.ledger(("EMP-0001", datetime(2026, 10, 2, tzinfo=timezone.utc).date())),
            self.client(
                [{"user": "former-user", "access_key_1_active": "true"}],
                {"former-user": [{"Key": "AccountType", "Value": "human"}, {"Key": "EmployeeId", "Value": "EMP-0001"}]},
            ),
        )

        self.assertEqual([item["judgment"] for item in observations], ["failed"])
        self.assertEqual(observations[0]["target"], live.IAM_LIFECYCLE_HUMAN_TARGET)
        self.assertEqual(observations[0]["credential_kinds"], "access_key")
        self.assertNotIn("former-user", observations[0]["target"])
        self.assertNotIn("former-user", observations[0]["reference"])
        self.assertNotIn("EMP-0001", observations[0]["summary"])

    def test_termination_date_itself_is_not_past_and_disabled_departed_account_passes(self):
        on_date = self.collect(
            self.ledger(("EMP-0001", datetime(2026, 10, 3, tzinfo=timezone.utc).date())),
            self.client(
                [{"user": "former-user", "password_enabled": "true"}],
                {"former-user": [{"Key": "AccountType", "Value": "human"}, {"Key": "EmployeeId", "Value": "EMP-0001"}]},
            ),
        )
        disabled = self.collect(
            self.ledger(("EMP-0001", datetime(2026, 10, 2, tzinfo=timezone.utc).date())),
            self.client(
                [{"user": "former-user"}],
                {"former-user": [{"Key": "AccountType", "Value": "human"}, {"Key": "EmployeeId", "Value": "EMP-0001"}]},
            ),
        )

        self.assertEqual([item["judgment"] for item in on_date], ["passed"])
        self.assertEqual([item["judgment"] for item in disabled], ["passed"])

    def test_unmatched_human_account_and_aws_read_failure_are_inconclusive(self):
        unmatched = self.collect(
            self.ledger(("EMP-0001", None)),
            self.client(
                [{"user": "unmatched-user"}],
                {"unmatched-user": [{"Key": "AccountType", "Value": "human"}]},
            ),
        )
        denied_client = self.client(
            [{"user": "former-user"}],
            {"former-user": [{"Key": "AccountType", "Value": "human"}, {"Key": "EmployeeId", "Value": "EMP-0001"}]},
        )
        denied_client.list_user_tags.side_effect = _access_denied("ListUserTags")
        denied = self.collect(self.ledger(("EMP-0001", None)), denied_client)

        self.assertEqual([item["judgment"] for item in unmatched], ["inconclusive"])
        self.assertEqual([item["judgment"] for item in denied], ["inconclusive"])

    def test_malformed_credential_status_is_inconclusive_not_a_false_pass(self):
        observations = self.collect(
            self.ledger(("EMP-0001", datetime(2026, 10, 2, tzinfo=timezone.utc).date())),
            self.client(
                [{"user": "former-user"}],
                {"former-user": [{"Key": "AccountType", "Value": "human"}, {"Key": "EmployeeId", "Value": "EMP-0001"}]},
                access_keys={"former-user": [{"Status": None}]},
            ),
        )

        self.assertEqual([item["judgment"] for item in observations], ["inconclusive"])
        self.assertIn("응답 형식", observations[0]["summary"])

    def test_known_failure_is_not_hidden_by_a_supplemental_credential_read_error(self):
        client = self.client(
            [{"user": "former-user", "password_enabled": "true"}],
            {"former-user": [{"Key": "AccountType", "Value": "human"}, {"Key": "EmployeeId", "Value": "EMP-0001"}]},
        )
        client.list_service_specific_credentials.side_effect = _access_denied("ListServiceSpecificCredentials")

        observations = self.collect(
            self.ledger(("EMP-0001", datetime(2026, 10, 2, tzinfo=timezone.utc).date())), client,
        )

        self.assertEqual([item["judgment"] for item in observations], ["failed", "inconclusive"])
        self.assertEqual(snapshots.judgment_for(observations), "failed")

    def test_service_accounts_are_not_compared_to_personnel_and_live_dispatch_is_instance_scoped(self):
        client = self.client(
            [{"user": "service-user", "access_key_1_active": "true"}],
            {"service-user": [{"Key": "AccountType", "Value": "service"}]},
        )
        service_observations = self.collect(self.ledger(("EMP-0001", None)), client)
        expected = [{"source": "fixture", "target": "fixture", "reference": "fixture", "observed_at": "2026-10-03T00:00:00Z", "judgment": "passed", "summary": "fixture"}]
        with patch.object(google_sheets, "personnel_iam_lifecycle_checks", return_value=(self.check,)), \
             patch.object(live, "_personnel_iam_lifecycle_observations", return_value=expected) as collector:
            self.assertEqual(live.collect_for_instance("IAM-C-03", INSTANCE_CONTROL_ID), expected)

        self.assertEqual([item["judgment"] for item in service_observations], ["passed"])
        collector.assert_called_once_with(self.check)


class IdentityBindingCollectorTest(unittest.TestCase):
    """IAM-E-01 joins Entra accounts to the personnel and account-exception ledgers."""

    today = datetime(2026, 10, 17).date()

    def collect(self, users, *, personnel=None, exceptions=None, ledger_error=None):
        check = sentinel.check
        ledger = google_sheets.IdentityBindingLedger(
            check, personnel or {}, exceptions or {}, ("link:personnel", "link:entra_exceptions"),
        )
        with patch.object(live, "_graph_token", return_value=("fixture-token", "https://graph.example/v1.0")), \
                patch.object(live, "_graph_items", return_value=users), \
                patch.object(live.google_sheets, "identity_binding_check", return_value=check), \
                patch.object(live.google_sheets, "identity_binding_ledger",
                             side_effect=ledger_error, return_value=ledger) as load:
            observations = live.graph_identity_binding_accounts(today=self.today)
        load.assert_called_once_with(check)
        return observations

    @staticmethod
    def user(upn, employee_id=None, enabled=True):
        return {"id": upn, "userPrincipalName": upn, "employeeId": employee_id, "accountEnabled": enabled}

    def test_employee_and_approved_exception_accounts_pass_without_naming_anyone(self):
        observations = self.collect(
            [self.user("worker@tenant.example", "EMP-0001"), self.user("Admin@Tenant.Example"),
             self.user("gone@tenant.example", "EMP-0002", enabled=False)],
            personnel={"EMP-0001": None, "EMP-0002": datetime(2026, 8, 14).date()},
            exceptions={"admin@tenant.example": datetime(2027, 1, 16).date()},
        )
        self.assertEqual([item["judgment"] for item in observations], ["passed"])
        self.assertIn("사번 1건, 승인된 계정 예외 1건", observations[0]["summary"])
        self.assertNotIn("tenant.example", json.dumps(observations, ensure_ascii=False).casefold())
        self.assertNotIn("EMP-000", json.dumps(observations, ensure_ascii=False))

    def test_unbound_departed_and_expired_accounts_fail(self):
        observations = self.collect(
            [self.user("stranger@tenant.example"), self.user("left@tenant.example", "EMP-0002"),
             self.user("old@tenant.example"), self.user("unknown-id@tenant.example", "EMP-9999")],
            personnel={"EMP-0002": datetime(2026, 8, 14).date()},
            exceptions={"old@tenant.example": datetime(2026, 10, 16).date()},
        )
        self.assertEqual([item["judgment"] for item in observations], ["failed", "failed"])
        self.assertIn("퇴사일이 지난", observations[0]["summary"])
        self.assertIn("1건", observations[0]["summary"])
        self.assertIn("연결되지 않은 활성 Entra 계정이 3건", observations[1]["summary"])
        self.assertIn("예외 기간이 끝난 계정 1건", observations[1]["summary"])

    def test_termination_day_and_exception_expiry_day_still_count_as_valid(self):
        observations = self.collect(
            [self.user("last-day@tenant.example", "EMP-0003"), self.user("expires@tenant.example")],
            personnel={"EMP-0003": self.today},
            exceptions={"expires@tenant.example": self.today},
        )
        self.assertEqual([item["judgment"] for item in observations], ["passed"])

    def test_unreadable_ledgers_are_inconclusive_not_passed(self):
        observations = self.collect(
            [self.user("worker@tenant.example", "EMP-0001")],
            ledger_error=google_sheets.SheetsError("fixture-only ledger failure"),
        )
        self.assertEqual([item["judgment"] for item in observations], ["inconclusive"])
        self.assertIn("fixture-only ledger failure", observations[0]["summary"])

    def test_missing_upn_still_fails_before_any_ledger_read(self):
        with patch.object(live, "_graph_token", return_value=("fixture-token", "https://graph.example/v1.0")), \
                patch.object(live, "_graph_items", return_value=[{"id": "x", "accountEnabled": True}]), \
                patch.object(live.google_sheets, "identity_binding_ledger") as load:
            observations = live.graph_identity_binding_accounts(today=self.today)
        load.assert_not_called()
        self.assertEqual([item["judgment"] for item in observations], ["failed"])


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

    def test_graph_github_wazuh_and_hr_failures_are_never_passed(self) -> None:
        cases = (
            ("IAM-C-02", live.graph_mfa, "_graph_token"),
            ("IAM-E-02", live.graph_applications, "_graph_token"),
            ("IAM-E-01", live.graph_identity_binding_accounts, "_graph_token"),
            ("APP-E-01", live.github_release_gate, "_json_request"),
            ("SCF-C-02", live.wazuh_agents, "_json_request"),
            ("IAM-L-01", live.wazuh_endpoint_collection, "_json_request"),
        )

        for control_key, collector, failing_boundary in cases:
            for condition in ("connection failure", "permission denied"):
                with self.subTest(control_key=control_key, condition=condition):
                    failure = live.ConnectorError(f"fixture-only {condition}")
                    if collector in (live.graph_mfa, live.graph_applications, live.graph_identity_binding_accounts):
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
            "SCF-C-01": (live.aws_s3_baseline, live.scf_c_01_prowler_baseline),
            "SCF-C-02": (live.wazuh_agents, live.wazuh_scf_c_02_inventory),
            "SNS-C-01": (live.aws_network_baseline,),
            "IAM-C-01": (live.iam_c_01_identity_join,),
            "IAM-C-02": (live.aws_iam_mfa, live.graph_mfa, live.graph_conditional_access),
            "IAM-E-01": (live.graph_identity_binding_accounts,),
            "IAM-E-02": (live.graph_applications,),
            "IAM-L-01": (live.wazuh_agents, live.wazuh_endpoint_collection),
            "APP-E-01": (live.github_release_gate,),
            "IEM-C-04": (live.aws_iem_c_04_flow_log_insights,),
        }
        self.assertEqual({key: live.COLLECTORS[key] for key in expected}, expected)
        self.assertEqual(live.COLLECTORS["CON-C-07"], (live.continuity_physical.collect_con_c_07,))
        self.assertEqual(live.COLLECTORS["INF-E-02"], (live.information_event.collect_inf_e_02,))

    def test_published_live_profiles_are_item_level_and_keep_import_only_controls_out_of_collectors(self) -> None:
        self.assertTrue(set(live.COLLECTORS).issubset(live.CONTROL_PROFILES))
        self.assertIn("INF-E-01", live.CONTROL_PROFILES)
        self.assertIn("CON-C-07", live.CONTROL_PROFILES)
        self.assertIn("INF-E-02", live.CONTROL_PROFILES)
        self.assertIn("IEM-C-04", live.CONTROL_PROFILES)
        self.assertIn("IAM-C-03", live.CONTROL_PROFILES)
        self.assertNotIn("IAM-C-03", live.COLLECTORS)

    def test_prowler_controls_read_scanner_exports_instead_of_a_manual_import(self) -> None:
        self.assertEqual(
            live.COLLECTORS["INF-C-01"],
            (live.information_event.collect_trivy_secret_report, live.prowler.collect_inf_c_01),
        )
        self.assertEqual(live.COLLECTORS["INF-E-01"], (live.prowler.collect_inf_e_01,))
        self.assertIn(live.prowler.collect_tvm_c_01, live.COLLECTORS["TVM-C-01"])
        for key in ("INF-C-01", "INF-E-01", "TVM-C-01"):
            with self.subTest(control=key):
                references = {source.reference for source in live.CONTROL_PROFILES[key].required_sources if source.source == "Prowler OSS"}
                self.assertEqual(references, {"PROWLER_REPORT_S3_URI 또는 EVIDENCE_BUCKET/exports/prowler/chibbo/"})

        identity_profile = live.control_profile("IAM-C-01")
        self.assertIsNotNone(identity_profile)
        self.assertEqual(
            [(source.source, source.reference) for source in identity_profile.required_sources],
            [
                ("Microsoft Graph Users", "/users?$select=id,userPrincipalName,mail,displayName,accountEnabled"),
                ("AWS IAM Credential Report", "iam:GetCredentialReport"),
                ("GitHub Organization Members", "/orgs/{owner}/members"),
            ],
        )
        lifecycle_profile = live.control_profile("IAM-C-03")
        self.assertIsNotNone(lifecycle_profile)
        self.assertEqual(
            [(source.source, source.reference) for source in lifecycle_profile.required_sources],
            [
                ("Google Drive personnel", "05_인원·권한_관리대장.xlsx / personnel"),
                ("AWS IAM Credential Report", "iam:GenerateCredentialReport, iam:GetCredentialReport"),
                ("AWS IAM User Tags", "iam:ListUserTags"),
                ("AWS IAM Credentials", "iam:ListAccessKeys, iam:ListServiceSpecificCredentials, iam:ListSSHPublicKeys, iam:ListSigningCertificates"),
            ],
        )

        network_event_profile = live.control_profile("IEM-C-04")
        self.assertIsNotNone(network_event_profile)
        self.assertEqual(
            [(source.source, source.reference) for source in network_event_profile.required_sources],
            [("CloudWatch Logs Insights", "logs:StartQuery")],
        )

    IEM_C04_SETTINGS = {
        "IEM_C04_AWS_FLOW_LOG_GROUPS": '["/chibbo/dev/flow", "/aws/vpc/other"]',
        "IEM_C04_MAX_LOG_AGE_MINUTES": "15",
        "IEM_C04_REJECT_FLOW_THRESHOLD": "1",
    }

    def _iem_c_04(self, client: Mock, settings: dict[str, str] | None = None) -> list[dict[str, str]]:
        values = self.IEM_C04_SETTINGS if settings is None else settings
        with patch.object(live, "_connector_value", side_effect=lambda name: values.get(name, "")), \
             patch.object(live, "_aws_client", return_value=client), \
             patch.object(live.time, "sleep") as sleep:
            result = live.aws_iem_c_04_flow_log_insights()
        self.sleep_calls = sleep.call_count
        return result

    def test_iem_c_04_judges_each_flow_log_group_for_freshness_and_rejected_flows(self) -> None:
        current = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.000")
        client = Mock()
        client.start_query.side_effect = [{"queryId": "latest"}, {"queryId": "rejected"}]
        client.get_query_results.side_effect = [
            {"status": "Complete", "results": [
                [{"field": "@log", "value": "992764023398:/chibbo/dev/flow"}, {"field": "latest", "value": current}],
            ]},
            {"status": "Complete", "results": [
                [{"field": "@log", "value": "992764023398:/chibbo/dev/flow"}, {"field": "rejected", "value": "2"}],
            ]},
        ]

        result = self._iem_c_04(client)

        self.assertEqual([item["target"] for item in result], ["/chibbo/dev/flow", "/aws/vpc/other"])
        self.assertEqual([item["judgment"] for item in result], ["failed", "failed"])
        self.assertIn("임계값 1건을 초과", result[0]["summary"])
        self.assertIn("Flow Log 기록이 없습니다", result[1]["summary"])
        self.assertEqual(client.start_query.call_count, 2)
        queries = [call.kwargs["queryString"] for call in client.start_query.call_args_list]
        self.assertTrue(all("by @log" in query for query in queries))
        self.assertEqual(client.start_query.call_args_list[0].kwargs["logGroupNames"], ["/chibbo/dev/flow", "/aws/vpc/other"])

    def test_iem_c_04_passes_a_fresh_group_within_the_threshold_and_accepts_epoch_timestamps(self) -> None:
        current_ms = str(int(datetime.now(timezone.utc).timestamp() * 1000))
        client = Mock()
        client.start_query.side_effect = [{"queryId": "latest"}, {"queryId": "rejected"}]
        client.get_query_results.side_effect = [
            {"status": "Complete", "results": [[{"field": "@log", "value": "992764023398:/chibbo/dev/flow"}, {"field": "latest", "value": current_ms}]]},
            {"status": "Complete", "results": []},
        ]

        result = self._iem_c_04(client, {**self.IEM_C04_SETTINGS, "IEM_C04_AWS_FLOW_LOG_GROUPS": '["/chibbo/dev/flow"]'})

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["judgment"], "passed")
        self.assertIn("거부 흐름 0건", result[0]["summary"])

    def test_iem_c_04_waits_for_running_logs_insights_queries(self) -> None:
        current = datetime.now(timezone.utc).isoformat()
        client = Mock()
        client.start_query.side_effect = [{"queryId": "latest"}, {"queryId": "rejected"}]
        client.get_query_results.side_effect = [
            {"status": "Running", "results": []},
            {"status": "Scheduled", "results": []},
            {"status": "Complete", "results": [[{"field": "@log", "value": "1:/chibbo/dev/flow"}, {"field": "latest", "value": current}]]},
            {"status": "Complete", "results": [[{"field": "@log", "value": "1:/chibbo/dev/flow"}, {"field": "rejected", "value": "0"}]]},
        ]

        result = self._iem_c_04(client, {**self.IEM_C04_SETTINGS, "IEM_C04_AWS_FLOW_LOG_GROUPS": '["/chibbo/dev/flow"]'})

        self.assertEqual(result[0]["judgment"], "passed")
        self.assertEqual(self.sleep_calls, 1)

    def test_iem_c_04_stops_queries_that_do_not_finish_in_time(self) -> None:
        client = Mock()
        client.start_query.side_effect = [{"queryId": "latest"}, {"queryId": "rejected"}]
        client.get_query_results.return_value = {"status": "Running", "results": []}
        clock = iter([0.0] + [float(second) for second in range(1, 100)])

        with patch.object(live.time, "monotonic", side_effect=lambda: next(clock)):
            result = self._iem_c_04(client)

        self.assertEqual(result[0]["judgment"], "inconclusive")
        self.assertIn("제한 시간", result[0]["summary"])
        self.assertEqual(client.stop_query.call_count, 2)

    def test_iem_c_04_failed_query_stops_the_other_query_and_stays_inconclusive(self) -> None:
        client = Mock()
        client.start_query.side_effect = [{"queryId": "latest"}, {"queryId": "rejected"}]
        client.get_query_results.side_effect = [
            {"status": "Failed", "results": []},
        ]

        result = self._iem_c_04(client)

        self.assertEqual(result[0]["judgment"], "inconclusive")
        self.assertEqual(sorted(call.kwargs["queryId"] for call in client.stop_query.call_args_list), ["latest", "rejected"])

    def test_iem_c_04_unset_flow_log_groups_are_reported_as_unconnected(self) -> None:
        result = self._iem_c_04(Mock(), {})

        self.assertEqual(result[0]["judgment"], "inconclusive")
        self.assertEqual(result[0]["connection_state"], "unconnected")
        self.assertIn("IEM_C04_AWS_FLOW_LOG_GROUPS가 설정되지 않았습니다", result[0]["summary"])

    @staticmethod
    def _console_login(event_id: str, *, ip: str, user: str | None, failed: bool = False, identity_type: str = "IAMUser") -> dict[str, object]:
        detail: dict[str, object] = {
            "eventID": event_id,
            "sourceIPAddress": ip,
            "userIdentity": {"type": identity_type, **({"userName": user} if user else {})},
            "responseElements": {"ConsoleLogin": "Failure" if failed else "Success"},
            **({"errorMessage": "Failed authentication"} if failed else {}),
        }
        return {"EventId": event_id, "EventName": "ConsoleLogin", "CloudTrailEvent": json.dumps(detail)}

    @staticmethod
    def _identity_center_sign_in(event_id: str, name: str, *, ip: str, user: str | None, failed: bool = False) -> dict[str, object]:
        # Current (2025+) IAM Identity Center shape: no userIdentity.userName;
        # the user name is only in additionalEventData.UserName.
        detail: dict[str, object] = {
            "eventID": event_id,
            "eventSource": "signin.amazonaws.com",
            "sourceIPAddress": ip,
            "userIdentity": {"type": "IdentityCenterUser", "accountId": "992764023398", "onBehalfOf": {"userId": "user-id"}},
            "serviceEventDetails": {name: "Failure" if failed else "Success"},
            **({"additionalEventData": {"UserName": user, "CredentialType": "PASSWORD"}} if user else {}),
        }
        return {"EventId": event_id, "EventName": name, "CloudTrailEvent": json.dumps(detail)}

    def _iem_c_01(self, events: dict[tuple[str, str], list[dict[str, object]]], alerts: list[dict[str, object]] | Exception, settings: dict[str, str] | None = None):
        lookups: list[tuple[str, str]] = []

        def client_for(service: str, region: str | None = None) -> Mock:
            self.assertEqual(service, "cloudtrail")
            client = Mock()

            def lookup_events(**arguments):
                name = arguments["LookupAttributes"][0]["AttributeValue"]
                self.assertEqual(arguments["LookupAttributes"][0]["AttributeKey"], "EventName")
                lookups.append((str(region), name))
                return {"Events": events.get((str(region), name), [])}

            client.lookup_events.side_effect = lookup_events
            return client

        window = Mock(side_effect=alerts) if isinstance(alerts, Exception) else Mock(return_value=("https://wazuh-indexer.example/wazuh-alerts-*/_search", alerts))
        values = settings or {}
        with patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}), \
             patch.object(live, "_connector_value", side_effect=lambda name: values.get(name, "")), \
             patch.object(live, "_aws_client", side_effect=client_for), \
             patch.object(live.information_event, "wazuh_alert_window", window), \
             patch.object(live.time, "sleep"):
            result = live.aws_cloudtrail_wazuh_correlation(now=datetime(2026, 10, 3, tzinfo=timezone.utc))
        return result, lookups, window

    def test_iem_c_01_reads_every_console_sign_in_region_and_identity_center(self) -> None:
        _result, lookups, window = self._iem_c_01({}, [])

        self.assertEqual(lookups, [
            ("ap-northeast-2", "ConsoleLogin"),
            ("us-east-1", "ConsoleLogin"),
            ("us-east-2", "ConsoleLogin"),
            ("us-west-2", "ConsoleLogin"),
            ("eu-north-1", "ConsoleLogin"),
            ("ap-southeast-2", "ConsoleLogin"),
            ("ap-northeast-2", "CredentialChallenge"),
            ("ap-northeast-2", "UserAuthentication"),
        ])
        self.assertEqual(window.call_args.kwargs["min_level"], 7)

    def test_iem_c_01_flags_wazuh_alerts_sharing_an_ip_or_user_with_an_aws_sign_in(self) -> None:
        events = {
            ("ap-southeast-2", "ConsoleLogin"): [
                self._console_login("e1", ip="198.51.100.7", user="alice", failed=True),
                self._console_login("e2", ip="203.0.113.9", user="bob"),
                self._console_login("e5", ip="192.0.2.99", user=None, identity_type="Root"),
            ],
            ("ap-northeast-2", "CredentialChallenge"): [self._identity_center_sign_in("e4", "CredentialChallenge", ip="2001:db8::1", user="dave")],
            ("ap-northeast-2", "UserAuthentication"): [self._identity_center_sign_in("e6", "UserAuthentication", ip="2001:db8::1", user=None)],
        }
        alerts = [
            {"id": "w1", "rule": {"id": "5712", "level": 10}, "agent": {"name": "app-01"}, "data": {"srcip": "198.51.100.7", "srcuser": "root"}},
            {"id": "w2", "rule": {"id": "5503", "level": 8}, "agent": {"name": "app-02"}, "data": {"srcuser": "dave", "srcip": "2001:0db8:0000:0000:0000:0000:0000:0001"}},
            {"id": "w3", "rule": {"id": "5710", "level": 7}, "agent": {"name": "app-03"}, "data": {"srcip": "192.0.2.1", "srcuser": "root"}},
        ]

        result, _lookups, _window = self._iem_c_01(events, alerts)

        self.assertEqual(
            [(item["target"], item["judgment"], item["finding_id"]) for item in result],
            [("alice", "failed", "w1"), ("dave", "failed", "w2"), ("IdentityCenterUser", "failed", "w2")],
        )
        self.assertIn("실패한 로그인(ConsoleLogin)과 같은 IP", result[0]["summary"])
        self.assertIn("같은 IP와 사용자", result[1]["summary"])

    def test_iem_c_01_passes_when_complete_windows_do_not_correlate(self) -> None:
        events = {("ap-northeast-2", "ConsoleLogin"): [self._console_login("e1", ip="198.51.100.7", user="alice")]}
        alerts = [{"id": "w1", "rule": {"id": "5712", "level": 10}, "data": {"srcip": "203.0.113.200", "srcuser": "root"}}]

        result, lookups, _window = self._iem_c_01(events, alerts, {
            "IEM_C01_MIN_ALERT_LEVEL": "10",
            "IEM_C01_CONSOLE_LOGIN_REGIONS": '["ap-northeast-2"]',
            "IEM_C01_IDENTITY_CENTER_REGIONS": '["ap-northeast-2"]',
        })

        self.assertEqual([item["judgment"] for item in result], ["passed"])
        self.assertIn("AWS 로그인 기록 1건", result[0]["summary"])
        self.assertIn("레벨 10 이상 Wazuh alert 1건", result[0]["summary"])
        self.assertEqual(len(lookups), 3)

    def test_iem_c_01_caps_individual_findings(self) -> None:
        events = {("ap-northeast-2", "ConsoleLogin"): [self._console_login("e1", ip="198.51.100.7", user="alice")]}
        alerts = [{"id": f"w{index}", "rule": {"id": "5712", "level": 10}, "data": {"srcip": "198.51.100.7"}} for index in range(120)]

        result, _lookups, _window = self._iem_c_01(events, alerts)

        self.assertEqual(len(result), live.IEM_C01_MAX_FINDINGS + 1)
        self.assertIn("120건 중 100건", result[0]["summary"])

    def test_iem_c_01_incomplete_sources_stay_inconclusive(self) -> None:
        result, _lookups, _window = self._iem_c_01({}, live.information_event.CollectorError("Wazuh indexer alert 목록 형식 또는 항목 제한이 올바르지 않습니다."))
        self.assertEqual([item["judgment"] for item in result], ["inconclusive"])

        endless = Mock()
        endless.lookup_events.return_value = {"Events": [], "NextToken": "more"}
        with patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}), \
             patch.object(live, "_connector_value", return_value=""), \
             patch.object(live, "_aws_client", return_value=endless), \
             patch.object(live.time, "sleep"):
            result = live.aws_cloudtrail_wazuh_correlation()
        self.assertEqual(result[0]["judgment"], "inconclusive")
        self.assertIn("페이지 제한", result[0]["summary"])

        denied = Mock()
        denied.lookup_events.side_effect = _access_denied("LookupEvents")
        with patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}), \
             patch.object(live, "_connector_value", return_value=""), \
             patch.object(live, "_aws_client", return_value=denied), \
             patch.object(live.time, "sleep"):
            result = live.aws_cloudtrail_wazuh_correlation()
        self.assertEqual(result[0]["judgment"], "inconclusive")
        self.assertIn("권한", result[0]["summary"])

    def test_iem_c_01_time_budget_keeps_the_request_inside_the_api_timeout(self) -> None:
        clock = iter([0.0] + [float(second) * 10 for second in range(1, 100)])
        slow = Mock()
        slow.lookup_events.return_value = {"Events": []}
        with patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}), \
             patch.object(live, "_connector_value", return_value=""), \
             patch.object(live, "_aws_client", return_value=slow), \
             patch.object(live.time, "sleep"), \
             patch.object(live.time, "monotonic", side_effect=lambda: next(clock)):
            result = live.aws_cloudtrail_wazuh_correlation()
        self.assertEqual(result[0]["judgment"], "inconclusive")
        self.assertIn("제한 시간", result[0]["summary"])

    def test_wazuh_endpoint_collection_reads_complete_inventory_and_a_recent_fim_scan(self) -> None:
        completed_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        with patch.object(
            live,
            "_wazuh_agents",
            return_value=("https://wazuh.fixture.invalid", {"Authorization": "Bearer fixture"}, sentinel.context, [{"id": "001", "name": "fixture-agent", "status": "active"}]),
        ), patch.object(live, "_json_request", side_effect=[
            {"data": {"affected_items": [{"name": "wazuh-agent"}], "total_affected_items": 1}},
            {"data": {"affected_items": [{"start": completed_at, "end": completed_at}]}},
        ]) as request:
            observations = live.wazuh_endpoint_collection()

        self.assertEqual([item["reference"] for item in observations], ["/syscollector/001/packages?limit=500&offset=0", "/syscheck/001/last_scan"])
        self.assertTrue(all(item["judgment"] == "passed" for item in observations))
        self.assertEqual([call.args[0] for call in request.call_args_list], [
            "https://wazuh.fixture.invalid/syscollector/001/packages?limit=500&offset=0",
            "https://wazuh.fixture.invalid/syscheck/001/last_scan",
        ])

    def test_scf_c_02_uses_an_approved_wazuh_policy_for_pass_and_fail(self) -> None:
        completed_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        policy = json.dumps({
            "schema": live.WAZUH_SCF_C02_POLICY_SCHEMA,
            "agents": {"fixture-agent": {"allowed_packages": ["wazuh-agent"], "fim_max_age_hours": 24}},
        })
        agents = ("https://wazuh.fixture.invalid", {"Authorization": "Bearer fixture"}, sentinel.context, [{"id": "001", "name": "fixture-agent", "status": "active"}])
        successful_reads = [
            {"data": {"affected_items": [{"name": "wazuh-agent"}], "total_affected_items": 1}},
            {"data": {"affected_items": [{"start": completed_at, "end": completed_at}]}},
        ]
        with patch.object(live, "_wazuh_agents", return_value=agents), patch.object(live, "_connector_value", return_value=policy), patch.object(live, "_json_request", side_effect=successful_reads):
            passed = live.wazuh_scf_c_02_inventory()
        self.assertTrue(all(item["judgment"] == "passed" for item in passed))

        unapproved_reads = [
            {"data": {"affected_items": [{"name": "wazuh-agent"}, {"name": "telnet"}], "total_affected_items": 2}},
            {"data": {"affected_items": [{"start": completed_at, "end": completed_at}]}},
        ]
        with patch.object(live, "_wazuh_agents", return_value=agents), patch.object(live, "_connector_value", return_value=policy), patch.object(live, "_json_request", side_effect=unapproved_reads):
            failed = live.wazuh_scf_c_02_inventory()
        self.assertEqual(failed[0]["judgment"], "failed")
        self.assertIn("승인 목록 밖 패키지 1건", failed[0]["summary"])

    def test_scf_c_02_accepts_repeated_package_names_from_multiple_versions(self) -> None:
        completed_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        policy = json.dumps({
            "schema": live.WAZUH_SCF_C02_POLICY_SCHEMA,
            "agents": {"fixture-agent": {"allowed_packages": ["kernel", "wazuh-agent"], "fim_max_age_hours": 24}},
        })
        agents = ("https://wazuh.fixture.invalid", {"Authorization": "Bearer fixture"}, sentinel.context, [{"id": "001", "name": "fixture-agent", "status": "active"}])
        reads = [
            {"data": {"affected_items": [{"name": "kernel", "version": "6.1.1"}, {"name": "kernel", "version": "6.1.2"}, {"name": "wazuh-agent"}], "total_affected_items": 3}},
            {"data": {"affected_items": [{"start": completed_at, "end": completed_at}]}},
        ]
        with patch.object(live, "_wazuh_agents", return_value=agents), patch.object(live, "_connector_value", return_value=policy), patch.object(live, "_json_request", side_effect=reads):
            observations = live.wazuh_scf_c_02_inventory()
        self.assertEqual([item["judgment"] for item in observations], ["passed", "passed"])

        nameless = [
            {"data": {"affected_items": [{"name": "kernel"}, {"version": "1"}], "total_affected_items": 2}},
            {"data": {"affected_items": [{"start": completed_at, "end": completed_at}]}},
        ]
        with patch.object(live, "_wazuh_agents", return_value=agents), patch.object(live, "_connector_value", return_value=policy), patch.object(live, "_json_request", side_effect=nameless):
            observations = live.wazuh_scf_c_02_inventory()
        self.assertEqual(observations[0]["judgment"], "inconclusive")

    def test_scf_c_02_missing_baseline_is_failed_not_inconclusive(self) -> None:
        agents = ("https://wazuh.fixture.invalid", {"Authorization": "Bearer fixture"}, sentinel.context, [{"id": "001", "name": "fixture-agent", "status": "active"}])
        with patch.object(live, "_wazuh_agents", return_value=agents), patch.object(live, "_connector_value", return_value=""):
            observations = live.wazuh_scf_c_02_inventory()
        self.assertEqual(observations[0]["judgment"], "failed")
        self.assertIn(live.WAZUH_SCF_C02_POLICY_KEY, observations[0]["summary"])


class ManualVerificationChecklistTest(unittest.TestCase):
    def test_manual_upload_uses_published_checklist_without_provider_collection(self) -> None:
        checklist = [
            {
                "question_id": "GOV-C-01-AQ-I-01",
                "perspective": "Design",
                "question": "직무별 최소권한과 상충 직무 분리 절차를 정하고 있는가?",
            },
            {
                "question_id": "GOV-C-01-AQ-O-01",
                "perspective": "Operating Effectiveness",
                "question": "불필요 권한의 회수가 완료되었음을 확인할 수 있는가?",
            },
        ]
        selected = {
            "control_key": "GOV-C-01",
            "title": "전략 결과 검토·방향 조정",
            "frequency": "quarterly",
            "assessment_question": "카탈로그 평가 질문",
            "evidence_requirements": "권한 목록과 승인 기록",
            "collection_mode": "manual_upload",
            "manual_checklist": checklist,
            "test_method": "증적 문서 수동 검토",
            "test_sample": "평가기간 권한·사용 표본",
            "test_pass_criteria": "체크리스트를 모두 충족해야 합니다.",
        }
        with patch.object(service, "control", return_value=selected), patch.object(service, "evidence_results", return_value=[]), patch.object(service, "manual_evidence_versions", return_value=[]), patch.object(live, "collect") as collect:
            payload = service.response(sentinel.connection, INSTANCE_CONTROL_ID)

        collect.assert_not_called()
        self.assertEqual(payload["definition"]["collection_mode"], "manual_upload")
        self.assertEqual(payload["definition"]["manual_checklist"], checklist)
        self.assertEqual(payload["definition"]["method"], "증적 문서 수동 검토")
        self.assertEqual(payload["manual_evidence_versions"], [])
        self.assertEqual(payload["live_observations"], [])


class ManualVerificationResultTest(unittest.TestCase):
    selected = {
        "id": INSTANCE_CONTROL_ID,
        "instance_id": "030001000001",
        "frequency": "monthly",
        "collection_mode": "manual_upload",
        "test_definition_revision_id": 9,
    }
    checklist = [
        {"question_id": "GOV-C-01-AQ-I-01", "perspective": "Design", "question": "design"},
        {"question_id": "GOV-C-01-AQ-O-01", "perspective": "Operating Effectiveness", "question": "operate"},
    ]

    class Connection:
        def __init__(self):
            self.executed = []

        def execute(self, statement, params=None):
            text = str(statement)
            self.executed.append((text, params))
            if "FROM evidence.control_evidence_links" in text:
                return _SnapshotQuery({"id": "120001000001", "evidence_asset_id": "110001000001"})
            if "FROM testing.manual_verification_results" in text:
                return _SnapshotQuery()
            return _SnapshotQuery()

    def test_all_checked_questions_create_a_passed_immutable_evidence_result(self) -> None:
        connection = self.Connection()
        at = datetime(2026, 9, 30, 1, 2, 3, tzinfo=timezone.utc)
        with patch.object(manual.ids, "next_id", return_value="160001000001"):
            receipt = manual.record_result(
                connection,
                self.selected,
                Caller(id="010001000001", display_name="fixture"),
                evidence_version_id="120001000001",
                checked_question_ids=[item["question_id"] for item in self.checklist],
                checklist=self.checklist,
                completed_at=at,
            )

        self.assertEqual(receipt["judgment"], "passed")
        self.assertEqual(receipt["checked_question_count"], 2)
        self.assertEqual(receipt["checklist_total"], 2)
        statements = "\n".join(statement for statement, _ in connection.executed)
        self.assertIn("INSERT INTO testing.test_runs", statements)
        self.assertIn("INSERT INTO testing.test_run_evidence", statements)
        self.assertIn("INSERT INTO testing.manual_verification_results", statements)
        run_params = next(params for statement, params in connection.executed if "INSERT INTO testing.test_runs" in statement)
        self.assertIn("수동 증적 체크리스트: 2/2개 확인", run_params)

    def test_partial_or_unknown_checked_questions_do_not_be_passed(self) -> None:
        connection = self.Connection()
        with patch.object(manual.ids, "next_id", return_value="160001000002"):
            receipt = manual.record_result(
                connection,
                self.selected,
                Caller(id="010001000001", display_name="fixture"),
                evidence_version_id="120001000001",
                checked_question_ids=[self.checklist[0]["question_id"]],
                checklist=self.checklist,
            )
        self.assertEqual(receipt["judgment"], "failed")
        with self.assertRaisesRegex(Exception, "발행된 체크리스트"):
            manual.record_result(
                self.Connection(),
                self.selected,
                Caller(id="010001000001", display_name="fixture"),
                evidence_version_id="120001000001",
                checked_question_ids=["UNKNOWN"],
                checklist=self.checklist,
            )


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

    def test_daily_cycle_preserves_the_scheduled_clock_time(self) -> None:
        latest = datetime(2026, 9, 30, 3, 45, tzinfo=timezone.utc)
        self.assertEqual(
            snapshots.next_scheduled_at("daily", latest),
            datetime(2026, 10, 1, 3, 45, tzinfo=timezone.utc),
        )

    def test_weekly_cycle_preserves_the_scheduled_clock_time(self) -> None:
        latest = datetime(2026, 9, 30, 3, 45, tzinfo=timezone.utc)
        self.assertEqual(
            snapshots.next_scheduled_at("weekly", latest),
            datetime(2026, 10, 7, 3, 45, tzinfo=timezone.utc),
        )

    def test_schedule_baseline_reads_only_prior_automatic_snapshot_not_manual_test_runs(self) -> None:
        previous = datetime(2026, 9, 29, 0, 0, tzinfo=timezone.utc)
        connection = _SnapshotConnection(previous)

        self.assertEqual(snapshots._latest_completed_at(connection, self.control.id), previous)

        statement = connection.executed[-1][0]
        self.assertIn("FROM testing.live_verification_snapshots", statement)
        self.assertNotIn("FROM testing.test_runs", statement)
        self.assertIn("collection_trigger' IN ('initial', 'scheduled', 'setup_retry', 'criteria_change')", statement)
        self.assertIn(f"'{snapshots.SETUP_RETRY_TRIGGER}'", statement)
        self.assertIn(f"'{snapshots.CRITERIA_CHANGE_TRIGGER}'", statement)

    def test_later_manual_snapshot_does_not_move_monthly_schedule_baseline(self) -> None:
        automatic = datetime(2026, 9, 29, 0, 0, tzinfo=timezone.utc)
        manual = datetime(2026, 10, 20, 0, 0, tzinfo=timezone.utc)
        connection = _SnapshotConnection(automatic, manual_snapshot_at=manual)

        baseline = snapshots._latest_completed_at(connection, self.control.id)

        self.assertEqual(baseline, automatic)
        self.assertEqual(snapshots.next_scheduled_at("monthly", baseline), datetime(2026, 10, 29, 0, 0, tzinfo=timezone.utc))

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

    def test_snapshot_preserves_iam_c03_safe_credential_provenance_without_account_identifiers(self) -> None:
        connection = _SnapshotConnection(datetime(2026, 8, 29, 0, 0, tzinfo=timezone.utc))
        observations = [{
            "source": "Google Drive personnel · AWS IAM",
            "target": live.IAM_LIFECYCLE_HUMAN_TARGET,
            "reference": "https://drive.example/personnel",
            "observed_at": "2026-10-03T00:00:00Z",
            "judgment": "failed",
            "summary": "퇴사일과 계정 회수 유예일이 지났지만 IAM 인증수단이 활성 상태입니다.",
            "credential_kinds": "access_key,ssh_public_key",
            "credential_report_sha256": "sha256:" + "a" * 64,
            "credential_report_generated_at": "2026-10-03T00:00:00Z",
        }]
        allocated = {
            snapshots.ids.TEST_DEFINITION: "150001000903",
            snapshots.ids.EVIDENCE_ASSET: "110001000903",
            snapshots.ids.EVIDENCE_VERSION: "120001000903",
            snapshots.ids.EVIDENCE_LINK: "140001000903",
            snapshots.ids.TEST_RUN: "160001000903",
        }
        stored = {}

        with patch.object(snapshots.ids, "next_id", side_effect=lambda _connection, kind: allocated[kind]), \
             patch.object(snapshots.storage, "put_bytes", side_effect=lambda _key, body, _digest, _media: stored.update(body=body) or "fixture-s3-version"):
            snapshots.materialize_control_if_due(
                connection,
                self.control,
                collected_at=self.due_at,
                collect=lambda _control_key: observations,
            )

        persisted = json.loads(stored["body"])["live_observations"][0]
        self.assertEqual(persisted["credential_kinds"], "access_key,ssh_public_key")
        self.assertEqual(persisted["credential_report_sha256"], "sha256:" + "a" * 64)
        self.assertEqual(persisted["credential_report_generated_at"], "2026-10-03T00:00:00Z")
        self.assertEqual(persisted["target"], live.IAM_LIFECYCLE_HUMAN_TARGET)
        self.assertNotIn("former-user", json.dumps(persisted, ensure_ascii=False))
        self.assertNotIn("EMP-0001", json.dumps(persisted, ensure_ascii=False))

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

    def test_explicit_failure_save_materializes_even_before_the_scheduled_cycle(self) -> None:
        connection = _SnapshotConnection(datetime(2026, 9, 29, 0, 0, tzinfo=timezone.utc))
        at = datetime(2026, 9, 30, 1, 2, 3, tzinfo=timezone.utc)
        allocated = {
            snapshots.ids.TEST_DEFINITION: "150001000903",
            snapshots.ids.EVIDENCE_ASSET: "110001000903",
            snapshots.ids.EVIDENCE_VERSION: "120001000903",
            snapshots.ids.EVIDENCE_LINK: "140001000903",
            snapshots.ids.TEST_RUN: "160001000903",
        }
        failed = [{
            "source": "AWS EC2 Security Groups", "target": "fixture-admin", "reference": "ec2:security-group/sg-fixture",
            "observed_at": "2026-09-30T01:02:03Z", "judgment": "failed", "summary": "fixture-only public SSH",
        }]

        with patch.object(snapshots.ids, "next_id", side_effect=lambda _connection, kind: allocated[kind]), \
             patch.object(snapshots.storage, "put_bytes", return_value="fixture-s3-version") as put_bytes:
            created = snapshots.materialize_control_now(connection, self.control, collected_at=at, collect=lambda _key: failed)

        self.assertEqual(created["judgment"], "failed")
        self.assertEqual(created["scheduled_for"], "2026-09-30T01:02:03Z")
        payload = json.loads(put_bytes.call_args.args[1])
        self.assertEqual(payload["collection_trigger"], "manual")
        run_params = next(params for statement, params in connection.executed if "INSERT INTO testing.test_runs" in statement)
        self.assertIn("failed", run_params)

    def test_explicit_save_of_an_ad_hoc_control_has_no_next_test(self) -> None:
        from dataclasses import replace

        connection = _SnapshotConnection(datetime(2026, 9, 29, 0, 0, tzinfo=timezone.utc))
        at = datetime(2026, 10, 3, 16, 4, 57, tzinfo=timezone.utc)
        allocated = {
            snapshots.ids.TEST_DEFINITION: "150001000904",
            snapshots.ids.EVIDENCE_ASSET: "110001000904",
            snapshots.ids.EVIDENCE_VERSION: "120001000904",
            snapshots.ids.EVIDENCE_LINK: "140001000904",
            snapshots.ids.TEST_RUN: "160001000904",
        }
        passed = [{
            "source": "Google Drive", "target": "08_침해사고대응_및_복구절차서.docx", "reference": "https://drive.example/08",
            "observed_at": "2026-10-03T16:04:57Z", "judgment": "passed", "summary": "fixture-only present",
        }]

        for frequency in ("ad_hoc", "event_driven"):
            with self.subTest(frequency=frequency), \
                 patch.object(snapshots.ids, "next_id", side_effect=lambda _connection, kind: allocated[kind]), \
                 patch.object(snapshots.storage, "put_bytes", return_value="fixture-s3-version"), \
                 patch.object(snapshots.live, "source_contract_gaps", return_value=[]), \
                 patch.object(snapshots.storage, "delete") as delete:
                created = snapshots.materialize_control_now(
                    connection, replace(self.control, frequency=frequency), collected_at=at, collect=lambda _key: passed,
                )
                self.assertEqual(created["judgment"], "passed")
                self.assertIsNone(created["next_test_at"])
                delete.assert_not_called()

    def test_missing_observation_keeps_an_empty_evidence_list_and_is_inconclusive(self) -> None:
        connection = _SnapshotConnection(datetime(2026, 8, 29, 0, 0, tzinfo=timezone.utc))
        allocated = {
            snapshots.ids.TEST_DEFINITION: "150001000902",
            snapshots.ids.EVIDENCE_ASSET: "110001000902",
            snapshots.ids.EVIDENCE_VERSION: "120001000902",
            snapshots.ids.EVIDENCE_LINK: "140001000902",
            snapshots.ids.TEST_RUN: "160001000902",
        }

        with patch.object(snapshots.ids, "next_id", side_effect=lambda _connection, kind: allocated[kind]), \
             patch.object(snapshots.storage, "put_bytes", return_value=None) as put_bytes:
            created = snapshots.materialize_control_if_due(
                connection,
                self.control,
                collected_at=self.due_at,
                collect=lambda _control_key: [],
            )

        self.assertEqual(created["judgment"], "inconclusive")
        payload = json.loads(put_bytes.call_args.args[1])
        self.assertEqual(payload["live_observations"], [])
        self.assertEqual(payload["judgment"], "inconclusive")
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

        with patch("gapzero.verification.handlers.db.transaction", transaction), patch("gapzero.verification.handlers.service.response", return_value=payload) as response, patch("gapzero.verification.handlers.control_assignee", return_value="100000000001"):
            result = self.client.get(f"/api/v1/instance-controls/{INSTANCE_CONTROL_ID}/verification")

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["definition"], payload["definition"])
        self.assertEqual(result.json["cycle"], payload["cycle"])
        self.assertEqual(result.json["evidence_results"], [])
        self.assertEqual(result.json["live_observations"], [observation])
        self.assertSetEqual(set(result.json["live_observations"][0]), OBSERVATION_FIELDS)
        response.assert_called_once()

    def test_automatic_control_response_exposes_the_published_source_contract_without_creating_observations(self) -> None:
        selected = {
            "id": INSTANCE_CONTROL_ID,
            "control_key": "IAM-C-01",
            "title": "Identity lifecycle",
            "assessment_question": "계정 수명주기를 관리하는가?",
            "evidence_requirements": "fixture",
            "collection_mode": "automated_collection",
            "manual_checklist": None,
            "test_method": None,
            "test_sample": None,
            "test_pass_criteria": None,
            "frequency": "daily",
        }
        connection = object()
        with patch.object(service, "control", return_value=selected), patch.object(service, "evidence_results", return_value=[]), patch.object(service, "latest_live_observations", return_value=([], "pending")) as latest:
            result = service.response(connection, INSTANCE_CONTROL_ID)

        self.assertEqual(result["live_observations"], [])
        self.assertEqual(result["live_observation_state"], "pending")
        latest.assert_called_once_with(connection, INSTANCE_CONTROL_ID)
        self.assertEqual(result["definition"]["method"], "Entra ID·AWS IAM·GitHub 계정 일일 대조")
        self.assertEqual(result["definition"]["required_sources"], [
            {"source": "Microsoft Graph Users", "reference": "/users?$select=id,userPrincipalName,mail,displayName,accountEnabled"},
            {"source": "AWS IAM Credential Report", "reference": "iam:GetCredentialReport"},
            {"source": "GitHub Organization Members", "reference": "/orgs/{owner}/members"},
        ])

    def test_response_excludes_a_retired_connector_from_a_retained_snapshot(self) -> None:
        selected = {
            "id": INSTANCE_CONTROL_ID,
            "control_key": "IAM-E-01",
            "title": "Identity binding",
            "assessment_question": "계정과 신원을 연결하는가?",
            "evidence_requirements": "fixture",
            "collection_mode": "automated_collection",
            "manual_checklist": None,
            "test_method": None,
            "test_sample": None,
            "test_pass_criteria": None,
            "frequency": "daily",
        }
        legacy = {
            "source": "Fr" "appe HR",
            "target": "legacy",
            "reference": "legacy",
            "observed_at": "2026-10-01T00:00:00Z",
            "judgment": "inconclusive", "summary": "retired connector",
        }
        current = {
            "source": "Microsoft Graph Users",
            "target": "current",
            "reference": "/users",
            "observed_at": "2026-10-03T00:00:00Z",
            "judgment": "passed", "summary": "current connector",
        }
        with patch.object(service, "control", return_value=selected), \
             patch.object(service, "evidence_results", return_value=[]), \
             patch.object(service, "latest_live_observations", return_value=([legacy, current], "available")), \
             patch.object(service.snapshots, "live_observation_basis", return_value="current"):
            result = service.response(object(), INSTANCE_CONTROL_ID)

        self.assertEqual(result["live_observations"], [current])
        self.assertEqual(result["live_observation_basis"], "current")

    def test_worker_collects_a_missing_initial_snapshot_before_waiting_for_the_next_cycle(self) -> None:
        controls = [
            snapshots.ScheduledControl(
                id="090001000001", instance_id="030001000001", common_control_id="080001000001",
                control_key="SUP-C-06", title="supplier", frequency="monthly",
                created_at=datetime(2026, 10, 1, tzinfo=timezone.utc),
            ),
            snapshots.ScheduledControl(
                id="090001000002", instance_id="030001000001", common_control_id="080001000002",
                control_key="CON-C-01", title="continuity", frequency="daily",
                created_at=datetime(2026, 10, 1, tzinfo=timezone.utc),
            ),
        ]
        initial = {"instance_control_id": controls[0].id, "judgment": "passed"}
        scheduled = {"instance_control_id": controls[1].id, "judgment": "inconclusive"}
        at = datetime(2026, 10, 2, tzinfo=timezone.utc)
        with patch.object(snapshots, "due_controls", return_value=controls), \
             patch.object(snapshots, "materialize_initial_snapshot_if_missing", side_effect=[initial, None]) as initial_snapshot, \
             patch.object(snapshots, "materialize_control_if_due", return_value=scheduled) as due_snapshot:
            actual = snapshots.run_due_snapshots(object(), collected_at=at)

        self.assertEqual(actual, [initial, scheduled])
        self.assertEqual(initial_snapshot.call_count, 2)
        due_snapshot.assert_called_once_with(unittest.mock.ANY, controls[1], collected_at=at)

    def test_explicit_snapshot_write_calls_all_registered_provider_controls_through_one_alertable_test_run_path(self) -> None:
        class Connection:
            def __init__(self):
                self.executed = []

            def execute(self, statement, params=None):
                self.executed.append((str(statement), params))
                return _SnapshotQuery()

        connection = Connection()
        controls = list(live.COLLECTORS)
        selected = [
            {
                "id": f"0900010000{index:02d}",
                "instance_id": "030001000001",
                "common_control_id": "080001000001",
                "control_key": control_key,
                "title": f"fixture {control_key}",
                "frequency": "daily",
                "created_at": datetime(2026, 9, 1, tzinfo=timezone.utc),
            }
            for index, control_key in enumerate(controls, start=1)
        ]

        def receipt_for(control: dict[str, object]) -> dict[str, str]:
            return {
                "instance_control_id": str(control["id"]),
                "test_run_id": "160001000001",
                "evidence_asset_id": "110001000001",
                "evidence_version_id": "120001000001",
                "judgment": "failed",
                "scheduled_for": "2026-09-30T00:00:00Z",
                "collected_at": "2026-09-30T00:00:00Z",
                "next_test_at": "2026-10-01T00:00:00Z",
            }

        def materialize_receipt(_connection, control, **_):
            return receipt_for({"id": control.id})

        @contextmanager
        def transaction():
            yield connection

        selections = [control for control in selected for _ in range(2)]
        with patch("gapzero.verification.handlers.db.transaction", transaction), \
             patch("gapzero.verification.handlers.current_user", return_value=Caller(id="010001000001", display_name="fixture")), \
             patch("gapzero.authorization.control_assignee", return_value="010001000001"), \
             patch("gapzero.verification.handlers.service.control", side_effect=selections), \
             patch("gapzero.verification.handlers.live.has_instance_collector", return_value=False), \
             patch("gapzero.verification.handlers.snapshots.materialize_control_now", side_effect=materialize_receipt) as materialize:
            for index, control in enumerate(selected, start=1):
                result = self.client.post(
                    f"/api/v1/instance-controls/{control['id']}/verification-snapshots",
                    headers={"Idempotency-Key": f"11111111-1111-4111-8111-{index:012d}"},
                )
                self.assertEqual(result.status_code, 201)
                self.assertEqual(result.json, receipt_for(control))

        self.assertEqual([call.args[1].control_key for call in materialize.call_args_list], controls)
        self.assertTrue(any("workflow.idempotency" in statement for statement, _ in connection.executed))

    def test_user_triggered_drive_check_forwards_only_its_exact_source_evidence_version(self) -> None:
        class Connection:
            def __init__(self):
                self.executed = []

            def execute(self, statement, params=None):
                self.executed.append((str(statement), params))
                return _SnapshotQuery()

        connection = Connection()
        selected = {
            "id": INSTANCE_CONTROL_ID,
            "instance_id": "031662278927",
            "common_control_id": "080001000004",
            "control_key": "GOV-C-02",
            "title": "정책서",
            "frequency": "monthly",
            "created_at": datetime(2026, 9, 1, tzinfo=timezone.utc),
        }
        receipt = {
            "instance_control_id": INSTANCE_CONTROL_ID,
            "test_run_id": "160001000001",
            "evidence_asset_id": "110001000001",
            "evidence_version_id": "120001000001",
            "judgment": "passed",
            "scheduled_for": "2026-10-03T00:00:00Z",
            "collected_at": "2026-10-03T00:00:00Z",
            "next_test_at": "2026-11-03T00:00:00Z",
        }
        documents = [
            {
                "instance_id": selected["instance_id"],
                "linked_controls": ["GOV-C-02"],
                "link_role": "judgment_basis",
                "evidence_version_id": "120001000099",
                "status": "unchanged",
            },
            {
                "instance_id": selected["instance_id"],
                "linked_controls": ["GOV-C-02"],
                "link_role": "supporting",
                "evidence_version_id": "120001000100",
                "status": "unchanged",
            },
        ]

        @contextmanager
        def transaction():
            yield connection

        with patch("gapzero.verification.handlers.db.transaction", transaction), \
             patch("gapzero.verification.handlers.current_user", return_value=Caller(id="010001000001", display_name="fixture")), \
             patch("gapzero.authorization.control_assignee", return_value="010001000001"), \
             patch("gapzero.verification.handlers.service.control", return_value=selected), \
             patch("gapzero.verification.handlers.live.has_instance_collector", return_value=True), \
             patch("gapzero.verification.handlers.sheet_documents.sync_documents", return_value=documents) as sync, \
             patch("gapzero.verification.handlers.snapshots.materialize_control_now", return_value=receipt) as materialize:
            result = self.client.post(
                f"/api/v1/instance-controls/{INSTANCE_CONTROL_ID}/verification-snapshots",
                headers={"Idempotency-Key": "11111111-1111-4111-8111-999999999999"},
            )

        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json, receipt)
        self.assertEqual(sync.call_args.kwargs["instance_id"], selected["instance_id"])
        # An interactive save copies only this control's Drive files.
        self.assertEqual(sync.call_args.kwargs["control_key"], selected["control_key"])
        self.assertEqual(materialize.call_args.kwargs["source_evidence_versions"], {("GOV-C-02", selected["instance_id"]): ("120001000099",)})
        self.assertEqual(materialize.call_args.kwargs["source_evidence_errors"], {})

    def test_user_triggered_snapshot_failure_does_not_rollback_committed_source_evidence(self) -> None:
        class Connection:
            def execute(self, _statement, _params=None):
                return _SnapshotQuery()

        transactions: list[Connection] = []
        committed: list[Connection] = []

        @contextmanager
        def transaction():
            connection = Connection()
            transactions.append(connection)
            try:
                yield connection
            except BaseException:
                raise
            else:
                committed.append(connection)

        selected = {
            "id": INSTANCE_CONTROL_ID,
            "instance_id": "031662278927",
            "common_control_id": "080001000004",
            "control_key": "GOV-C-02",
            "title": "정책서",
            "frequency": "monthly",
            "created_at": datetime(2026, 9, 1, tzinfo=timezone.utc),
        }
        documents = [{
            "instance_id": selected["instance_id"],
            "linked_controls": ["GOV-C-02"],
            "link_role": "judgment_basis",
            "evidence_version_id": "120001000099",
            "status": "stored",
        }]

        with patch("gapzero.verification.handlers.db.transaction", transaction), \
             patch("gapzero.verification.handlers.current_user", return_value=Caller(id="010001000001", display_name="fixture")), \
             patch("gapzero.authorization.control_assignee", return_value="010001000001"), \
             patch("gapzero.verification.handlers.service.control", return_value=selected), \
             patch("gapzero.verification.handlers.live.has_instance_collector", return_value=True), \
             patch("gapzero.verification.handlers.sheet_documents.sync_documents", return_value=documents) as sync, \
             patch("gapzero.verification.handlers.snapshots.materialize_control_now", side_effect=OSError("fixture storage write failure")):
            result = self.client.post(
                f"/api/v1/instance-controls/{INSTANCE_CONTROL_ID}/verification-snapshots",
                headers={"Idempotency-Key": "11111111-1111-4111-8111-888888888888"},
            )

        self.assertEqual(result.status_code, 503)
        self.assertEqual(len(transactions), 2)
        self.assertEqual(committed, [transactions[0]])
        self.assertIs(sync.call_args.args[0], transactions[0])

    def test_manual_checklist_write_records_the_selected_evidence_version_and_checked_count(self) -> None:
        class Connection:
            def __init__(self):
                self.executed = []

            def execute(self, statement, params=None):
                self.executed.append((str(statement), params))
                return _SnapshotQuery()

        connection = Connection()
        selected = {
            "id": INSTANCE_CONTROL_ID,
            "instance_id": "030001000001",
            "frequency": "monthly",
            "collection_mode": "manual_upload",
            "test_definition_revision_id": 9,
            "manual_checklist": [{"question_id": "GOV-C-01-AQ-I-01", "perspective": "Design", "question": "fixture"}],
        }
        receipt = {
            "instance_control_id": INSTANCE_CONTROL_ID,
            "test_run_id": "160001000001",
            "evidence_asset_id": "110001000001",
            "evidence_version_id": "120001000001",
            "judgment": "passed",
            "checked_question_count": 1,
            "checklist_total": 1,
            "completed_at": "2026-09-30T00:00:00Z",
            "next_test_at": "2026-10-30T00:00:00Z",
        }

        @contextmanager
        def transaction():
            yield connection

        with patch("gapzero.verification.handlers.db.transaction", transaction), \
             patch("gapzero.verification.handlers.current_user", return_value=Caller(id="010001000001", display_name="fixture")), \
             patch("gapzero.authorization.control_assignee", return_value="010001000001"), \
             patch("gapzero.verification.handlers.service.control", return_value=selected), \
             patch("gapzero.verification.handlers.manual.record_result", return_value=receipt) as record:
            result = self.client.post(
                f"/api/v1/instance-controls/{INSTANCE_CONTROL_ID}/manual-verification-results",
                json={"evidence_version_id": "120001000001", "checked_question_ids": ["GOV-C-01-AQ-I-01"]},
                headers={"Idempotency-Key": "11111111-1111-4111-8111-000000000001"},
            )

        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json, receipt)
        self.assertEqual(record.call_args.kwargs["evidence_version_id"], "120001000001")
        self.assertEqual(record.call_args.kwargs["checked_question_ids"], ["GOV-C-01-AQ-I-01"])
        self.assertTrue(any("workflow.idempotency" in statement for statement, _ in connection.executed))


class _DefinitionConnection:
    """Answers the definition lookups by substring and records every statement."""

    def __init__(self, *, revision=None, active=None):
        self.revision, self.active, self.executed = revision, active, []

    def execute(self, statement, params=None):
        text = str(statement)
        self.executed.append((text, params))
        if "SELECT revision.id" in text:
            return _SnapshotQuery({"id": self.revision} if self.revision else None)
        if "SELECT id FROM testing.test_definitions" in text:
            return _SnapshotQuery({"id": self.active} if self.active else None)
        if "RETURNING id" in text:
            return _SnapshotQuery({"id": 902})
        return _SnapshotQuery()

    def inserted_definitions(self):
        return [params for text, params in self.executed if "INSERT INTO testing.test_definitions" in text]


class SnapshotDefinitionConstraintTest(unittest.TestCase):
    """testing.test_definitions allows one active definition per common control (0007)."""

    control = snapshots.ScheduledControl(
        id="090001000001", instance_id="030001000001", common_control_id="080000000041",
        control_key="CON-C-01", title="continuity", frequency="daily",
        created_at=datetime(2026, 10, 1, tzinfo=timezone.utc),
    )

    def test_snapshot_reuses_a_published_active_definition(self) -> None:
        connection = _DefinitionConnection(revision=777)

        self.assertEqual(snapshots._ensure_definition(connection, self.control), 777)
        self.assertEqual(connection.inserted_definitions(), [])
        lookup = next(text for text, _ in connection.executed if "SELECT revision.id" in text)
        self.assertNotIn("definition.title", lookup)

    def test_active_definition_without_revision_gets_a_revision_not_a_second_definition(self) -> None:
        connection = _DefinitionConnection(active="150000000041")

        self.assertEqual(snapshots._ensure_definition(connection, self.control), 902)
        self.assertEqual(connection.inserted_definitions(), [])
        revision = next(params for text, params in connection.executed if "INSERT INTO testing.test_definition_revisions" in text)
        self.assertEqual(revision[0], "150000000041")

    def test_control_without_any_definition_still_gets_the_snapshot_definition(self) -> None:
        connection = _DefinitionConnection()
        with patch.object(snapshots.ids, "next_id", return_value="150001000999"):
            self.assertEqual(snapshots._ensure_definition(connection, self.control), 902)
        self.assertEqual(connection.inserted_definitions(), [("150001000999", "080000000041", snapshots.SNAPSHOT_DEFINITION_TITLE)])


class RunDueSnapshotsIsolationTest(unittest.TestCase):
    def controls(self):
        return [
            snapshots.ScheduledControl(
                id=f"09000100000{number}", instance_id="030001000001", common_control_id=f"08000100000{number}",
                control_key=key, title=key, frequency="daily", created_at=datetime(2026, 10, 1, tzinfo=timezone.utc),
            )
            for number, key in ((1, "CON-C-01"), (2, "APP-E-01"), (3, "IAM-C-02"))
        ]

    def test_one_failing_control_does_not_roll_back_the_others(self) -> None:
        class Connection:
            def __init__(self):
                self.savepoints = 0

            @contextmanager
            def transaction(self):
                self.savepoints += 1
                yield

        def initial(connection, control, **kwargs):
            if control.control_key == "CON-C-01":
                raise RuntimeError('duplicate key value violates unique constraint "one_active_test_definition_per_common_control"')
            return {"instance_control_id": control.id, "judgment": "passed"}

        connection = Connection()
        with patch.object(snapshots, "due_controls", return_value=self.controls()), \
             patch.object(snapshots, "materialize_initial_snapshot_if_missing", side_effect=initial):
            actual = snapshots.run_due_snapshots(connection, collected_at=datetime(2026, 10, 3, tzinfo=timezone.utc))

        self.assertEqual(connection.savepoints, 3)
        self.assertEqual(actual[0]["error"], "RuntimeError")
        self.assertEqual(actual[0]["control_key"], "CON-C-01")
        self.assertEqual([item["instance_control_id"] for item in actual[1:]], ["090001000002", "090001000003"])



def _continuity_observation(source: str, judgment: str, summary: str, connection_state: str) -> dict[str, str]:
    return {
        "source": source,
        "target": "AWS account" if source == "AWS Backup" else "Azure vault",
        "reference": "backup:ListProtectedResources" if source == "AWS Backup" else "Microsoft.RecoveryServices/vaults/backupProtectedItems",
        "observed_at": "2026-10-03T05:15:26Z",
        "judgment": judgment,
        "summary": summary,
        "connection_state": connection_state,
    }


class SetupRetrySnapshotTest(unittest.TestCase):
    """CON-C-01 kept its "설정이 없습니다" snapshot for a full day after the
    connector settings were added; a setup-only result is now re-collected."""

    control = snapshots.ScheduledControl(
        id="090001000001", instance_id="030001000001", common_control_id="080001000001",
        control_key="CON-C-01", title="continuity", frequency="daily",
        created_at=datetime(2026, 10, 1, tzinfo=timezone.utc),
    )
    at = datetime(2026, 10, 3, 21, 0, tzinfo=timezone.utc)

    def stored(self) -> list[dict[str, str]]:
        return normalize_observations([
            _continuity_observation("AWS Backup", "inconclusive", "CONTINUITY_EXPECTED_ASSETS 설정이 없습니다.", "unconnected"),
            _continuity_observation("Azure Backup", "inconclusive", "CONTINUITY_EXPECTED_AZURE_ASSETS 설정이 없습니다.", "unconnected"),
        ])

    def passed(self) -> list[dict[str, str]]:
        return [
            _continuity_observation("AWS Backup", "passed", "최신 recovery point가 구성된 RPO 26시간 이내입니다.", "connected"),
            _continuity_observation("Azure Backup", "passed", "최신 backup/recovery point가 구성된 RPO 26시간 이내입니다.", "connected"),
        ]

    def test_worker_retries_a_not_due_control_whose_settings_were_missing(self) -> None:
        stored = self.stored()
        receipt = {"instance_control_id": self.control.id, "judgment": "passed"}
        with patch.object(snapshots, "due_controls", return_value=[self.control]), \
             patch.object(snapshots, "materialize_initial_snapshot_if_missing", return_value=None), \
             patch.object(snapshots, "materialize_control_if_due", return_value=None), \
             patch.object(snapshots, "pending_setup_observations", return_value=stored) as pending, \
             patch.object(snapshots, "materialize_setup_retry", return_value=receipt) as retry:
            actual = snapshots.run_due_snapshots(object(), collected_at=self.at)

        self.assertEqual(actual, [receipt])
        pending.assert_called_once_with(unittest.mock.ANY, self.control, at=self.at)
        retry.assert_called_once_with(unittest.mock.ANY, self.control, stored, collected_at=self.at)

    def test_due_and_complete_controls_are_not_retried(self) -> None:
        scheduled = {"instance_control_id": self.control.id, "judgment": "inconclusive"}
        with patch.object(snapshots, "due_controls", return_value=[self.control, self.control]), \
             patch.object(snapshots, "materialize_initial_snapshot_if_missing", return_value=None), \
             patch.object(snapshots, "materialize_control_if_due", side_effect=[scheduled, None]), \
             patch.object(snapshots, "pending_setup_observations", return_value=None) as pending, \
             patch.object(snapshots, "latest_judgment_basis", return_value=(True, live.judgment_basis("CON-C-01"))), \
             patch.object(snapshots, "materialize_criteria_change") as recollect, \
             patch.object(snapshots, "materialize_setup_retry") as retry:
            actual = snapshots.run_due_snapshots(object(), collected_at=self.at)

        self.assertEqual(actual, [scheduled])
        pending.assert_called_once()
        retry.assert_not_called()
        recollect.assert_not_called()

    def test_canary_never_retries_control_keyed_providers(self) -> None:
        with patch.object(snapshots, "due_controls", return_value=[self.control]), \
             patch.object(snapshots.live, "instance_collector_targets", return_value={("CON-C-01", self.control.instance_id)}), \
             patch.object(snapshots, "materialize_initial_snapshot_if_missing", return_value=None), \
             patch.object(snapshots, "materialize_control_if_due", return_value=None), \
             patch.object(snapshots, "pending_setup_observations") as pending:
            self.assertEqual(snapshots.run_due_snapshots(object(), collected_at=self.at, only_instance_rules=True), [])

        pending.assert_not_called()

    def test_retries_per_run_are_bounded(self) -> None:
        controls = [
            snapshots.ScheduledControl(**{**self.control.__dict__, "id": f"09000100000{number}"})
            for number in (1, 2, 3)
        ]
        with patch.object(snapshots, "MAX_SETUP_RETRIES_PER_RUN", 2), \
             patch.object(snapshots, "due_controls", return_value=controls), \
             patch.object(snapshots, "materialize_initial_snapshot_if_missing", return_value=None), \
             patch.object(snapshots, "materialize_control_if_due", return_value=None), \
             patch.object(snapshots, "pending_setup_observations", return_value=self.stored()) as pending, \
             patch.object(snapshots, "materialize_setup_retry", return_value=None) as retry:
            snapshots.run_due_snapshots(object(), collected_at=self.at)

        expected = [control.id for control in snapshots.setup_retry_order(controls, self.at)][:2]
        self.assertEqual([item.args[1].id for item in retry.call_args_list], expected)
        self.assertEqual(pending.call_count, 2)

    def test_retry_order_rotates_so_no_pending_control_is_starved(self) -> None:
        controls = [
            snapshots.ScheduledControl(**{**self.control.__dict__, "id": f"09000100000{number}"})
            for number in (1, 2, 3)
        ]
        first = [
            snapshots.setup_retry_order(controls, self.at + timedelta(minutes=15 * step))[0].id
            for step in range(3)
        ]
        self.assertEqual(sorted(first), ["090001000001", "090001000002", "090001000003"])
        self.assertEqual(snapshots.setup_retry_order([], self.at), [])

    def test_retries_stop_at_the_time_budget_after_due_work(self) -> None:
        controls = [
            snapshots.ScheduledControl(**{**self.control.__dict__, "id": f"09000100000{number}"})
            for number in (1, 2)
        ]
        due = {"instance_control_id": controls[0].id, "judgment": "passed"}
        ticks = iter([0.0, snapshots.SETUP_RETRY_TIME_BUDGET_SECONDS])
        with patch.object(snapshots, "due_controls", return_value=controls), \
             patch.object(snapshots, "materialize_initial_snapshot_if_missing", return_value=None), \
             patch.object(snapshots, "materialize_control_if_due", side_effect=[None, due]), \
             patch.object(snapshots, "pending_setup_observations") as pending:
            actual = snapshots.run_due_snapshots(object(), collected_at=self.at, clock=lambda: next(ticks))

        self.assertEqual(actual, [due])
        pending.assert_not_called()

    def test_unchanged_setup_result_writes_nothing(self) -> None:
        still_missing = [{**item, "observed_at": "2026-10-03T21:00:00Z"} for item in self.stored()]
        with patch.object(snapshots, "_materialize") as write, \
             patch.object(snapshots, "latest_judgment_basis", return_value=(True, live.judgment_basis("CON-C-01"))):
            actual = snapshots.materialize_setup_retry(
                object(), self.control, self.stored(), collected_at=self.at,
                collect=lambda _key: still_missing, instance_collect=lambda _key, _instance: [],
            )

        self.assertIsNone(actual)
        write.assert_not_called()

    def test_a_different_missing_setting_is_a_new_outcome(self) -> None:
        other = [
            _continuity_observation("AWS Backup", "inconclusive", "양수 CONTINUITY_RPO_HOURS를 구성해야 합니다.", "unconnected"),
            self.stored()[1],
        ]
        with patch.object(snapshots, "_materialize", return_value=sentinel.receipt) as write:
            actual = snapshots.materialize_setup_retry(
                object(), self.control, self.stored(), collected_at=self.at,
                collect=lambda _key: other, instance_collect=lambda _key, _instance: [],
            )

        self.assertIs(actual, sentinel.receipt)
        write.assert_called_once()

    def test_connected_summaries_alone_do_not_create_snapshots(self) -> None:
        first = self.passed()
        later = [{**item, "summary": item["summary"] + " (재확인)"} for item in first]
        self.assertEqual(snapshots._outcome_signature(first), snapshots._outcome_signature(later))
        self.assertNotEqual(snapshots._outcome_signature(self.stored()), snapshots._outcome_signature(first))

    def test_settings_added_after_the_cycle_write_a_setup_retry_snapshot(self) -> None:
        connection = _SnapshotConnection(datetime(2026, 10, 3, 5, 14, tzinfo=timezone.utc))
        observations = self.passed()
        allocated = {
            snapshots.ids.TEST_DEFINITION: "150001000901",
            snapshots.ids.EVIDENCE_ASSET: "110001000901",
            snapshots.ids.EVIDENCE_VERSION: "120001000901",
            snapshots.ids.EVIDENCE_LINK: "140001000901",
            snapshots.ids.TEST_RUN: "160001000901",
        }
        with patch.object(snapshots.ids, "next_id", side_effect=lambda _connection, kind: allocated[kind]), \
             patch.object(snapshots.storage, "put_bytes", return_value="fixture-s3-version") as put_bytes:
            created = snapshots.materialize_setup_retry(
                connection, self.control, self.stored(), collected_at=self.at,
                collect=lambda _key: observations, instance_collect=lambda _key, _instance: [],
                instance_mode=lambda _key, _instance: None,
            )

        self.assertEqual(created["judgment"], "passed")
        self.assertEqual(created["scheduled_for"], "2026-10-03T21:00:00Z")
        self.assertEqual(created["next_test_at"], "2026-10-04T21:00:00Z")
        payload = json.loads(put_bytes.call_args.args[1])
        self.assertEqual(payload["collection_trigger"], snapshots.SETUP_RETRY_TRIGGER)
        self.assertEqual(payload["live_observations"], normalize_observations(observations))
        version = next(params for statement, params in connection.executed if "INSERT INTO evidence.evidence_versions" in statement)
        self.assertEqual(json.loads(version[-1])["collection_trigger"], "setup_retry")
        self.assertEqual(json.loads(version[-1])["unconnected_observation_count"], 0)
        run = next(params for statement, params in connection.executed if "INSERT INTO testing.test_runs" in statement)
        self.assertIn("자동 수집 Test & Review 스냅샷: 2건 (passed)", run)

    def pending_connection(self, status: str | None, observations: list[dict[str, str]], *, collected_at=None, unconnected=None):
        body = json.dumps({"schema_version": snapshots.SNAPSHOT_SCHEMA, "live_observations": observations}).encode()
        latest = {
            "status": status,
            "collected_at": collected_at or datetime(2026, 10, 3, 5, 15, tzinfo=timezone.utc),
            "unconnected_observation_count": unconnected,
        }

        class Connection:
            def __init__(self):
                self.executed: list[str] = []

            def execute(self, statement, params=None):
                text = str(statement)
                self.executed.append(text)
                if "JOIN testing.test_runs" in text:
                    return _SnapshotQuery(latest if status else None)
                if "version.storage_reference" in text:
                    return _SnapshotQuery({"storage_reference": "evidence/live.json", "storage_version_id": "v1", "sha256": "sha256:" + sha256(body).hexdigest()})
                return _SnapshotQuery()

        return Connection(), body

    def test_pending_setup_reads_only_an_incomplete_latest_snapshot(self) -> None:
        connection, body = self.pending_connection("inconclusive", self.stored())
        with patch.object(snapshots.storage, "get_bytes", return_value=body):
            self.assertEqual(snapshots.pending_setup_observations(connection, self.control), self.stored())
        self.assertIn("pg_advisory_xact_lock", connection.executed[0])

        connection, body = self.pending_connection("passed", self.passed())
        with patch.object(snapshots.storage, "get_bytes", return_value=body) as get_bytes:
            self.assertIsNone(snapshots.pending_setup_observations(connection, self.control))
        get_bytes.assert_not_called()

        connection, body = self.pending_connection(None, [])
        with patch.object(snapshots.storage, "get_bytes", return_value=body) as get_bytes:
            self.assertIsNone(snapshots.pending_setup_observations(connection, self.control))
        get_bytes.assert_not_called()

        # Newer snapshots record the count, so a complete one is not re-read.
        connection, body = self.pending_connection("failed", self.passed(), unconnected="0")
        with patch.object(snapshots.storage, "get_bytes", return_value=body) as get_bytes:
            self.assertIsNone(snapshots.pending_setup_observations(connection, self.control, at=self.at))
        get_bytes.assert_not_called()

        connection, body = self.pending_connection("inconclusive", self.stored(), unconnected="2")
        with patch.object(snapshots.storage, "get_bytes", return_value=body):
            self.assertEqual(snapshots.pending_setup_observations(connection, self.control, at=self.at), self.stored())

    def test_a_snapshot_dated_after_the_run_is_not_retried(self) -> None:
        connection, body = self.pending_connection("inconclusive", self.stored(), collected_at=self.at + timedelta(days=1))
        with patch.object(snapshots.storage, "get_bytes", return_value=body) as get_bytes:
            self.assertIsNone(snapshots.pending_setup_observations(connection, self.control, at=self.at))
        get_bytes.assert_not_called()

    def test_unreadable_evidence_storage_is_unavailable_not_an_error(self) -> None:
        connection, _body = self.pending_connection("inconclusive", self.stored())
        denied = ClientError({"Error": {"Code": "AccessDenied", "Message": "denied"}}, "GetObject")
        with patch.object(snapshots.storage, "get_bytes", side_effect=denied):
            self.assertIsNone(snapshots.pending_setup_observations(connection, self.control, at=self.at))
            self.assertEqual(snapshots.latest_stored_observations(connection, self.control.id), ([], "unavailable"))

    def test_provider_failures_wait_for_the_regular_cycle(self) -> None:
        unavailable = [_continuity_observation("Azure Backup", "inconclusive", "외부 API에 연결하거나 응답을 읽지 못했습니다.", "unavailable")]
        connection, body = self.pending_connection("inconclusive", unavailable)
        with patch.object(snapshots.storage, "get_bytes", return_value=body):
            self.assertIsNone(snapshots.pending_setup_observations(connection, self.control))

        connection, body = self.pending_connection("inconclusive", self.stored())
        with patch.object(snapshots.storage, "get_bytes", return_value=body + b"tampered"):
            self.assertIsNone(snapshots.pending_setup_observations(connection, self.control))


class CriteriaChangeSnapshotTest(unittest.TestCase):
    """A stored result answers the criteria it was judged under.  The
    2026-10-06 evaluation read an IEM-C-07 "passed" collected before the
    CloudTrail check was deployed; the worker now re-judges such snapshots."""

    at = datetime(2026, 10, 6, 0, 0, tzinfo=timezone.utc)

    def controls(self, count: int, key: str = "IEM-C-07") -> list[snapshots.ScheduledControl]:
        return [
            snapshots.ScheduledControl(
                id=f"09000100000{number}", instance_id="030001000001", common_control_id="080001000001",
                control_key=key, title="events", frequency="monthly",
                created_at=datetime(2026, 9, 1, tzinfo=timezone.utc),
            )
            for number in range(1, count + 1)
        ]

    def run_worker(self, controls, *, bases, clock=None, started=None):
        receipts = iter(range(1000))
        recollect = Mock(side_effect=lambda _connection, control, **_kw: {"instance_control_id": control.id, "n": next(receipts)})
        with patch.object(snapshots, "due_controls", return_value=controls), \
             patch.object(snapshots, "latest_judgment_basis", side_effect=lambda _connection, control_id: bases[control_id]), \
             patch.object(snapshots, "materialize_criteria_change", recollect):
            options = {"clock": clock} if clock else {}
            created = snapshots.run_criteria_recollections(object(), collected_at=self.at, started=started, **options)
        return created, [item.args[1].id for item in recollect.call_args_list]

    def test_basis_tracks_the_published_criteria_and_the_collectors(self) -> None:
        basis = live.judgment_basis("IEM-C-07")
        self.assertRegex(basis, r"^sha256:[0-9a-f]{64}$")
        self.assertEqual(basis, live.judgment_basis("IEM-C-07"))
        self.assertNotEqual(basis, live.judgment_basis("IEM-C-06"))
        self.assertIsNone(live.judgment_basis("XXX-C-99"))

        profile = live.CONTROL_PROFILES["IEM-C-07"]
        for change in (
            {"pass_criteria": profile.pass_criteria + " "},
            {"revision": "2026-10-07"},
            {"required_sources": profile.required_sources[:-1]},
        ):
            with patch.dict(live.CONTROL_PROFILES, {"IEM-C-07": live.ControlProfile(**{**profile.__dict__, **change})}):
                self.assertNotEqual(live.judgment_basis("IEM-C-07"), basis, change)
        with patch.dict(live.COLLECTORS, {"IEM-C-07": live.COLLECTORS["IEM-C-07"][:1]}):
            self.assertNotEqual(live.judgment_basis("IEM-C-07"), basis)
        supplier = live.judgment_basis("SUP-C-02")
        with patch.dict(live.COLLECTORS, {"SUP-C-02": (live.partial(live.vulnerability_supplier.collect, "SUP-C-06"),)}):
            self.assertNotEqual(live.judgment_basis("SUP-C-02"), supplier)

    def test_written_snapshots_record_the_basis(self) -> None:
        connection = _SnapshotConnection(None)
        control = self.controls(1)[0]
        with patch.object(snapshots.ids, "next_id", side_effect=lambda _connection, kind: "160001000901"), \
             patch.object(snapshots.storage, "put_bytes", return_value="fixture-s3-version") as put_bytes:
            snapshots._materialize(
                connection, control, collected_at=self.at, scheduled_for=self.at,
                trigger=snapshots.CRITERIA_CHANGE_TRIGGER, requested_by=snapshots.SYSTEM_ACTOR_ID,
                collect=lambda _key: [_continuity_observation("AWS Backup", "failed", "fixture", "connected")],
                instance_collect=lambda _key, _instance: [], instance_mode=lambda _key, _instance: None,
            )

        payload = json.loads(put_bytes.call_args.args[1])
        self.assertEqual(payload["judgment_basis"], live.judgment_basis("IEM-C-07"))
        self.assertEqual(payload["collection_trigger"], "criteria_change")
        version = next(params for statement, params in connection.executed if "INSERT INTO evidence.evidence_versions" in statement)
        self.assertEqual(json.loads(version[-1])["judgment_basis"], live.judgment_basis("IEM-C-07"))
        run = next(params for statement, params in connection.executed if "INSERT INTO testing.test_runs" in statement)
        self.assertIn("판정 기준 변경 후 재수집 Test & Review 스냅샷: 1건 (failed)", run)

    def test_only_outdated_or_unrecorded_bases_are_re_collected(self) -> None:
        current = live.judgment_basis("IEM-C-07")
        controls = self.controls(4)
        bases = {
            controls[0].id: (True, current),
            controls[1].id: (True, None),             # written before the basis was recorded
            controls[2].id: (True, "sha256:" + "0" * 64),
            controls[3].id: (False, None),            # no snapshot: the initial path owns it
        }
        created, recollected = self.run_worker(controls, bases=bases)

        self.assertEqual(sorted(recollected), [controls[1].id, controls[2].id])
        self.assertEqual(len(created), 2)

    def test_re_collections_per_run_are_bounded_and_rotate(self) -> None:
        controls = self.controls(3)
        bases = {control.id: (True, None) for control in controls}
        with patch.object(snapshots, "MAX_CRITERIA_RECOLLECTIONS_PER_RUN", 2):
            _created, recollected = self.run_worker(controls, bases=bases)
        expected = [control.id for control in snapshots.setup_retry_order(controls, self.at)][:2]
        self.assertEqual(recollected, expected)

    def test_re_collection_stops_at_the_worker_deadline(self) -> None:
        controls = self.controls(3)
        bases = {control.id: (True, None) for control in controls}
        ticks = iter([1.0])
        _created, recollected = self.run_worker(
            controls, bases=bases, started=0.0,
            clock=lambda: next(ticks, snapshots.CRITERIA_RECOLLECTION_DEADLINE_SECONDS),
        )
        self.assertEqual(len(recollected), 1)

        # A worker that already spent its time collects nothing.
        _created, recollected = self.run_worker(
            controls, bases=bases, started=0.0, clock=lambda: snapshots.CRITERIA_RECOLLECTION_DEADLINE_SECONDS,
        )
        self.assertEqual(recollected, [])

    def test_regular_runs_leave_criteria_to_their_own_phase(self) -> None:
        control = self.controls(1)[0]
        with patch.object(snapshots, "due_controls", return_value=[control]), \
             patch.object(snapshots, "materialize_initial_snapshot_if_missing", return_value=None), \
             patch.object(snapshots, "materialize_control_if_due", return_value=None), \
             patch.object(snapshots, "pending_setup_observations", return_value=None), \
             patch.object(snapshots, "materialize_criteria_change") as recollect:
            self.assertEqual(snapshots.run_due_snapshots(object(), collected_at=self.at), [])
        recollect.assert_not_called()

    def test_canary_snapshots_do_not_record_the_basis_of_skipped_providers(self) -> None:
        control = self.controls(1)[0]
        for collect, recorded in ((snapshots._skip_control_keyed_collectors, False), (lambda _key: [], True)):
            with patch.object(snapshots, "_write_snapshot", return_value=sentinel.receipt) as write:
                snapshots._materialize(
                    object(), control, collected_at=self.at, scheduled_for=self.at, trigger="initial",
                    requested_by=snapshots.SYSTEM_ACTOR_ID, collect=collect,
                    instance_collect=lambda _key, _instance: [], instance_mode=lambda _key, _instance: None,
                )
            self.assertEqual(write.call_args.kwargs["record_basis"], recorded)
        # A Drive-only control loses nothing in a canary run.
        drive = snapshots.ScheduledControl(**{**control.__dict__, "control_key": "GOV-C-02"})
        with patch.object(snapshots, "_write_snapshot", return_value=sentinel.receipt) as write:
            snapshots._materialize(
                object(), drive, collected_at=self.at, scheduled_for=self.at, trigger="initial",
                requested_by=snapshots.SYSTEM_ACTOR_ID, collect=snapshots._skip_control_keyed_collectors,
                instance_collect=lambda _key, _instance: [], instance_mode=lambda _key, _instance: None,
            )
        self.assertTrue(write.call_args.kwargs["record_basis"])

    def test_an_unchanged_setup_retry_still_records_new_criteria(self) -> None:
        control = self.controls(1, "CON-C-01")[0]
        stored = normalize_observations([
            _continuity_observation("AWS Backup", "inconclusive", "CONTINUITY_EXPECTED_ASSETS 설정이 없습니다.", "unconnected"),
        ])
        with patch.object(snapshots, "_materialize", return_value=sentinel.receipt) as write, \
             patch.object(snapshots, "latest_judgment_basis", return_value=(True, None)):
            actual = snapshots.materialize_setup_retry(
                object(), control, stored, collected_at=self.at,
                collect=lambda _key: stored, instance_collect=lambda _key, _instance: [],
            )

        self.assertIs(actual, sentinel.receipt)
        self.assertEqual(write.call_args.kwargs["trigger"], snapshots.CRITERIA_CHANGE_TRIGGER)

    def test_criteria_change_re_checks_under_the_control_lock(self) -> None:
        control = self.controls(1)[0]
        current = live.judgment_basis("IEM-C-07")
        for stored, newer, writes in (
            ((True, current), None, False), ((False, None), None, False),
            ((True, None), None, True), ((True, None), {"?column?": 1}, False),
        ):
            with patch.object(snapshots, "_materialize", return_value=sentinel.receipt) as write, \
                 patch.object(snapshots, "latest_judgment_basis", return_value=stored):
                connection = Mock()
                connection.execute.return_value.fetchone.return_value = newer
                actual = snapshots.materialize_criteria_change(connection, control, collected_at=self.at)
            self.assertIn("pg_advisory_xact_lock", connection.execute.call_args_list[0].args[0])
            self.assertEqual(actual is sentinel.receipt, writes, stored)
            if writes:
                self.assertEqual(write.call_args.kwargs["trigger"], snapshots.CRITERIA_CHANGE_TRIGGER)

    def test_screen_basis_states(self) -> None:
        current = live.judgment_basis("IEM-C-07")
        for stored, expected in (((True, current), "current"), ((True, None), "outdated"), ((False, None), "unknown")):
            with patch.object(snapshots, "latest_judgment_basis", return_value=stored):
                self.assertEqual(snapshots.live_observation_basis(object(), "090001000001", "IEM-C-07"), expected)
        self.assertEqual(snapshots.live_observation_basis(object(), "090001000001", "XXX-C-99"), "unknown")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
