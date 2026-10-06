"""Unit tests for the Asset management and HR security collectors.

Like test_live_verification.py, only the provider transport is faked. A
missing credential or provider failure must stay ``inconclusive``.
"""

from __future__ import annotations

import io
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch, sentinel
from urllib.parse import parse_qs

from botocore.exceptions import ClientError, EndpointConnectionError

from gapzero.verification import live


OBSERVATION_FIELDS = {"source", "target", "reference", "observed_at", "judgment", "summary"}
TRIVY_URI = "s3://fixture-reports/trivy/latest.json"
NETBOX = ("https://netbox.fixture.invalid", "fixture-token")


def _access_denied(operation: str) -> ClientError:
    return ClientError({"Error": {"Code": "AccessDenied", "Message": "fixture-only denied"}}, operation)


class _TrivyS3Client:
    def __init__(self, report, *, last_modified=None):
        self.report = report
        self.requested = None
        self.head_requested = None
        self.last_modified = last_modified or datetime.now(timezone.utc)

    def head_object(self, **kwargs):
        self.head_requested = kwargs
        return {"LastModified": self.last_modified}

    def get_object(self, **kwargs):
        self.requested = kwargs
        return {"Body": io.BytesIO(json.dumps(self.report).encode())}


class _Paginator:
    def __init__(self, pages):
        self.pages = pages
        self.kwargs = None

    def paginate(self, **kwargs):
        self.kwargs = kwargs
        return self.pages


class _NetworkEc2Client:
    """describe_* fixtures: one exposed default NACL, one VPC without Flow Logs, two instances."""

    PAGES = {
        "describe_network_acls": [{"NetworkAcls": [
            {"NetworkAclId": "acl-default", "Entries": [
                {"RuleNumber": 100, "Egress": False, "Protocol": "-1", "RuleAction": "allow", "CidrBlock": "0.0.0.0/0"},
                {"RuleNumber": 32767, "Egress": False, "Protocol": "-1", "RuleAction": "deny", "CidrBlock": "0.0.0.0/0"},
            ]},
            {"NetworkAclId": "acl-guarded", "Entries": [
                {"RuleNumber": 90, "Egress": False, "Protocol": "6", "RuleAction": "deny", "CidrBlock": "0.0.0.0/0", "PortRange": {"From": 22, "To": 22}},
                {"RuleNumber": 95, "Egress": False, "Protocol": "6", "RuleAction": "deny", "CidrBlock": "0.0.0.0/0", "PortRange": {"From": 3389, "To": 3389}},
                {"RuleNumber": 100, "Egress": False, "Protocol": "-1", "RuleAction": "allow", "CidrBlock": "0.0.0.0/0"},
            ]},
        ]}],
        "describe_flow_logs": [{"FlowLogs": [{"FlowLogId": "fl-a", "ResourceId": "vpc-a", "FlowLogStatus": "ACTIVE", "TrafficType": "ALL", "DeliverLogsStatus": "SUCCESS"}]}],
        "describe_vpcs": [{"Vpcs": [{"VpcId": "vpc-a"}, {"VpcId": "vpc-b", "Tags": [{"Key": "Name", "Value": "batch"}]}]}],
        "describe_instances": [{"Reservations": [{"Instances": [
            {"InstanceId": "i-db", "VpcId": "vpc-a", "State": {"Name": "running"}, "SecurityGroups": [{"GroupId": "sg-db"}],
             "Tags": [{"Key": "Name", "Value": "rds-proxy"}, {"Key": "gapzero:asset-scope", "Value": "chibbo"}]},
            {"InstanceId": "i-batch", "VpcId": "vpc-b", "State": {"Name": "running"}, "SecurityGroups": [{"GroupId": "sg-public"}],
             "Tags": [{"Key": "gapzero:asset-scope", "Value": "chibbo"}]},
            {"InstanceId": "i-old", "VpcId": "vpc-a", "State": {"Name": "terminated"}, "SecurityGroups": [],
             "Tags": [{"Key": "gapzero:asset-scope", "Value": "chibbo"}]},
        ]}]}],
    }

    def __init__(self):
        self.paginators = {}

    def get_paginator(self, name):
        return self.paginators.setdefault(name, _Paginator(self.PAGES[name]))


class TrivyEolScanTest(unittest.TestCase):
    def run_scan(self, report):
        client = _TrivyS3Client(report)
        with patch.object(live, "_configured", return_value=(TRIVY_URI,)), patch.object(live, "_direct_aws_client", return_value=client):
            return live.trivy_eol_scan(), client

    def test_eosl_os_is_failed_and_supported_os_is_passed(self):
        observations, client = self.run_scan([
            {"ArtifactName": "api:1.4", "Metadata": {"OS": {"Family": "debian", "Name": "9.13", "EOSL": True}}},
            {"ArtifactName": "web:2.0", "Metadata": {"OS": {"Family": "alpine", "Name": "3.20.3"}}},
        ])

        self.assertEqual(client.requested, {"Bucket": "fixture-reports", "Key": "trivy/latest.json"})
        self.assertEqual(client.head_requested, {"Bucket": "fixture-reports", "Key": "trivy/latest.json"})
        self.assertEqual([item["judgment"] for item in observations], ["failed", "passed"])
        self.assertEqual(observations[0]["target"], "api:1.4")
        self.assertIn("EOSL", observations[0]["summary"])
        self.assertEqual(observations[0]["reference"], f"{TRIVY_URI}#api:1.4")

    def test_artifact_without_os_metadata_is_inconclusive(self):
        observations, _ = self.run_scan({"ArtifactName": "requirements.txt", "Metadata": {}})

        self.assertEqual(observations[0]["judgment"], "inconclusive")

    def test_stale_report_is_inconclusive(self):
        client = _TrivyS3Client(
            {"ArtifactName": "api:1.4", "Metadata": {"OS": {"Family": "debian", "Name": "12"}}},
            last_modified=datetime.now(timezone.utc) - timedelta(hours=49),
        )
        with patch.object(live, "_configured", return_value=(TRIVY_URI,)), patch.object(live, "_direct_aws_client", return_value=client):
            observations = live.trivy_eol_scan()

        self.assertEqual(observations[0]["judgment"], "inconclusive")
        self.assertIn("48시간", observations[0]["summary"])
        self.assertIsNone(client.requested)

    def test_unreadable_report_and_bad_location_are_inconclusive(self):
        with patch.object(live, "_configured", return_value=("https://not-s3.invalid/report.json",)):
            self.assertEqual(live.trivy_eol_scan()[0]["judgment"], "inconclusive")
        client = Mock()
        client.get_object.return_value = {"Body": io.BytesIO(b"not json")}
        with patch.object(live, "_configured", return_value=(TRIVY_URI,)), patch.object(live, "_direct_aws_client", return_value=client):
            self.assertEqual(live.trivy_eol_scan()[0]["judgment"], "inconclusive")


class AwsNetworkConfigCheckTest(unittest.TestCase):
    def run_check(self, machines, *, token="fixture-token", context=sentinel.netbox_context):
        with patch.dict(os.environ, {"AWS_ASSET_SCOPE": "chibbo", "NETBOX_VM_TENANT_SLUG": "chibbo"}, clear=True), \
                patch.object(live, "_aws_client", return_value=_NetworkEc2Client()), \
                patch.object(live, "_configured", return_value=(NETBOX[0], token)), \
                patch.object(live, "_netbox_context", return_value=context), \
                patch.object(live, "_json_request", return_value={"results": machines, "next": None}) as request:
            return live.aws_network_config_check(), request

    def by_target(self, observations):
        return {item["target"]: item for item in observations}

    def test_nacl_flow_logs_and_register_comparison(self):
        observations, request = self.run_check([
            {"tenant": {"slug": "chibbo"}, "custom_fields": {"aws_instance_id": "i-db", "aws_vpc_id": "vpc-a", "aws_security_group_ids": ["sg-db"]}},
            {"tenant": {"slug": "chibbo"}, "custom_fields": {"aws_instance_id": "i-batch", "aws_vpc_id": "vpc-a", "aws_security_group_ids": ["sg-internal"]}},
            {"tenant": {"slug": "chibbo"}, "custom_fields": {"aws_instance_id": "i-gone", "aws_vpc_id": "vpc-a", "aws_security_group_ids": ["sg-db"]}},
            {"name": "invalid-vm", "tenant": {"slug": "chibbo"}, "custom_fields": {}},
        ])
        result = self.by_target(observations)

        self.assertEqual(request.call_args.kwargs["headers"]["Authorization"], "Token fixture-token")
        self.assertIs(request.call_args.kwargs["context"], sentinel.netbox_context)
        self.assertEqual(parse_qs(request.call_args.args[0].split("?", 1)[1])["tenant"], ["chibbo"])
        # NACLs are evaluated in rule order, so a lower-numbered deny wins over the broad allow.
        self.assertEqual(result["acl-default"]["judgment"], "failed")
        self.assertEqual(result["acl-guarded"]["judgment"], "passed")
        self.assertEqual(result["vpc-a"]["judgment"], "passed")
        self.assertEqual(result["batch"]["judgment"], "failed")
        self.assertEqual(result["rds-proxy"]["judgment"], "passed")
        self.assertEqual(result["i-batch"]["judgment"], "failed")
        self.assertIn("vpc-a · sg-internal", result["i-batch"]["summary"])
        self.assertIn("vpc-b · sg-public", result["i-batch"]["summary"])
        self.assertEqual(result["i-gone"]["judgment"], "failed")
        self.assertNotIn("i-old", result)

    def test_unregistered_instance_is_failed(self):
        observations, _ = self.run_check([])

        self.assertEqual(self.by_target(observations)["rds-proxy"]["judgment"], "failed")
        self.assertIn("등록되지 않은", self.by_target(observations)["rds-proxy"]["summary"])

    def test_nbt_token_uses_bearer_and_the_ca_aware_context(self):
        observations, request = self.run_check([], token="nbt_fixture", context=sentinel.private_ca)

        self.assertEqual(request.call_args.kwargs["headers"]["Authorization"], "Bearer nbt_fixture")
        self.assertIs(request.call_args.kwargs["context"], sentinel.private_ca)
        self.assertEqual(self.by_target(observations)["rds-proxy"]["judgment"], "failed")

    def test_register_requests_only_the_approved_asset_scope(self):
        client = _NetworkEc2Client()
        with patch.dict(os.environ, {"AWS_ASSET_SCOPE": "chibbo", "NETBOX_VM_TENANT_SLUG": "chibbo"}, clear=True), \
                patch.object(live, "_aws_client", return_value=client), \
                patch.object(live, "_configured", return_value=NETBOX), \
                patch.object(live, "_netbox_context", return_value=sentinel.netbox_context), \
                patch.object(live, "_json_request", return_value={"results": [], "next": None}):
            live.aws_network_config_check()

        self.assertEqual(client.paginators["describe_instances"].kwargs, {
            "Filters": [{"Name": "tag:gapzero:asset-scope", "Values": ["chibbo"]}],
        })

    def test_duplicate_or_invalid_netbox_records_are_failed(self):
        observations, _ = self.run_check([
            {"tenant": {"slug": "chibbo"}, "custom_fields": {"aws_instance_id": "i-db", "aws_vpc_id": "vpc-a", "aws_security_group_ids": ["sg-db"]}},
            {"tenant": {"slug": "chibbo"}, "custom_fields": {"aws_instance_id": "i-db", "aws_vpc_id": "vpc-a", "aws_security_group_ids": ["sg-db"]}},
            {"name": "invalid-vm", "tenant": {"slug": "chibbo"}, "custom_fields": {"aws_instance_id": "i-x", "aws_vpc_id": "vpc-a", "aws_security_group_ids": "sg-db"}},
        ])
        result = self.by_target(observations)
        self.assertEqual(result["i-db"]["judgment"], "failed")
        self.assertEqual(result["invalid-vm"]["judgment"], "failed")

    def test_register_comparison_ignores_virtual_machines_outside_configured_tenant(self):
        observations, _ = self.run_check([
            {"tenant": {"slug": "chibbo"}, "custom_fields": {"aws_instance_id": "i-db", "aws_vpc_id": "vpc-a", "aws_security_group_ids": ["sg-db"]}},
            {"tenant": {"slug": "platform"}, "custom_fields": {"aws_instance_id": "i-platform", "aws_vpc_id": "vpc-a", "aws_security_group_ids": ["sg-db"]}},
        ])

        self.assertNotIn("i-platform", self.by_target(observations))

    def test_missing_scope_is_inconclusive(self):
        with patch.dict(os.environ, {"NETBOX_VM_TENANT_SLUG": "chibbo"}, clear=True), \
                patch.object(live, "_aws_client", return_value=_NetworkEc2Client()), \
                patch.object(live, "_configured", return_value=NETBOX):
            observations = live.aws_network_config_check()
        register = [item for item in observations if item["source"] == "AWS EC2 · NetBox"]
        self.assertEqual([item["judgment"] for item in register], ["inconclusive"])

    def test_malformed_vm_pages_are_inconclusive_not_uncaught(self):
        malformed_pages = (
            [],
            {"results": {}, "next": None},
            {"results": ["not-a-machine"], "next": None},
            {"results": [], "next": 7},
        )
        for page in malformed_pages:
            with self.subTest(page=page), \
                    patch.dict(os.environ, {"AWS_ASSET_SCOPE": "chibbo", "NETBOX_VM_TENANT_SLUG": "chibbo"}, clear=True), \
                    patch.object(live, "_aws_client", return_value=_NetworkEc2Client()), \
                    patch.object(live, "_configured", return_value=NETBOX), \
                    patch.object(live, "_netbox_context", return_value=sentinel.netbox_context), \
                    patch.object(live, "_json_request", return_value=page):
                register = [item for item in live.aws_network_config_check() if item["source"] == "AWS EC2 · NetBox"]
            self.assertEqual([item["judgment"] for item in register], ["inconclusive"])

    def test_ca_error_is_inconclusive_while_aws_results_remain(self):
        with patch.dict(os.environ, {"AWS_ASSET_SCOPE": "chibbo", "NETBOX_VM_TENANT_SLUG": "chibbo"}, clear=True), \
                patch.object(live, "_aws_client", return_value=_NetworkEc2Client()), \
                patch.object(live, "_configured", return_value=NETBOX), \
                patch.object(live, "_netbox_context", side_effect=live.ConnectorError("NetBox CA 번들을 검증할 수 없습니다.")):
            observations = live.aws_network_config_check()

        register = [item for item in observations if item["source"] == "AWS EC2 · NetBox"]
        self.assertEqual([item["judgment"] for item in register], ["inconclusive"])
        self.assertTrue(any(item["source"] == "AWS EC2 Network ACL" for item in observations))

    def test_transport_error_is_inconclusive_while_aws_results_remain(self):
        with patch.dict(os.environ, {"AWS_ASSET_SCOPE": "chibbo", "NETBOX_VM_TENANT_SLUG": "chibbo"}, clear=True), \
                patch.object(live, "_aws_client", return_value=_NetworkEc2Client()), \
                patch.object(live, "_configured", return_value=NETBOX), \
                patch.object(live, "_netbox_context", return_value=sentinel.netbox_context), \
                patch.object(live, "_json_request", side_effect=live.ConnectorHTTPError(401)):
            observations = live.aws_network_config_check()

        register = [item for item in observations if item["source"] == "AWS EC2 · NetBox"]
        self.assertEqual([item["judgment"] for item in register], ["inconclusive"])
        self.assertTrue(any(item["source"] == "AWS EC2 Network ACL" for item in observations))

    @patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}, clear=True)
    def test_unconfigured_netbox_keeps_aws_observations_and_adds_inconclusive(self):
        with patch.object(live, "_aws_client", return_value=_NetworkEc2Client()):
            observations = live.aws_network_config_check()

        register = [item for item in observations if item["source"] == "AWS EC2 · NetBox"]
        self.assertEqual([item["judgment"] for item in register], ["inconclusive"])
        self.assertIn("자격증명", register[0]["summary"])
        self.assertTrue(any(item["source"] == "AWS EC2 Network ACL" for item in observations))

    def test_netbox_must_use_https_and_same_host_pagination(self):
        with patch.dict(os.environ, {"AWS_ASSET_SCOPE": "chibbo", "NETBOX_VM_TENANT_SLUG": "chibbo"}, clear=True), \
                patch.object(live, "_aws_client", return_value=_NetworkEc2Client()), \
                patch.object(live, "_configured", return_value=("http://netbox.fixture.invalid", "fixture-token")):
            register = [item for item in live.aws_network_config_check() if item["source"] == "AWS EC2 · NetBox"]
        self.assertEqual(register[0]["judgment"], "inconclusive")
        self.assertIn("HTTPS", register[0]["summary"])

        with patch.dict(os.environ, {"AWS_ASSET_SCOPE": "chibbo", "NETBOX_VM_TENANT_SLUG": "chibbo"}, clear=True), \
                patch.object(live, "_aws_client", return_value=_NetworkEc2Client()), \
                patch.object(live, "_configured", return_value=NETBOX), \
                patch.object(live, "_netbox_context", return_value=sentinel.netbox_context), \
                patch.object(live, "_json_request", return_value={"results": [], "next": "https://evil.invalid/api/"}):
            register = [item for item in live.aws_network_config_check() if item["source"] == "AWS EC2 · NetBox"]
        self.assertEqual(register[0]["judgment"], "inconclusive")


class AssetHrFailureRegressionTest(unittest.TestCase):
    def assert_inconclusive(self, observations):
        self.assertTrue(observations)
        for item in observations:
            self.assertSetEqual(set(item), OBSERVATION_FIELDS)
            self.assertEqual(item["judgment"], "inconclusive")

    @patch.dict(os.environ, {}, clear=True)
    def test_unconfigured_collectors_never_look_like_a_pass(self):
        for collector in (live.trivy_eol_scan,):
            with self.subTest(collector=collector.__name__):
                self.assert_inconclusive(collector())
        with self.subTest(collector="aws_network_config_check"):
            self.assert_inconclusive(live.aws_network_config_check())

    def test_aws_connectivity_and_access_denials_are_never_passed(self):
        with patch.object(live, "_configured", return_value=(TRIVY_URI,)), \
                patch.object(live, "_direct_aws_client", side_effect=EndpointConnectionError(endpoint_url="https://fixture.invalid")):
            self.assert_inconclusive(live.trivy_eol_scan())
        client = Mock()
        client.get_object.side_effect = _access_denied("GetObject")
        with patch.object(live, "_configured", return_value=(TRIVY_URI,)), patch.object(live, "_direct_aws_client", return_value=client):
            self.assert_inconclusive(live.trivy_eol_scan())

        client = Mock()
        client.get_paginator.side_effect = _access_denied("DescribeNetworkAcls")
        with patch.object(live, "_configured", return_value=NETBOX), patch.object(live, "_aws_client", return_value=client):
            self.assert_inconclusive(live.aws_network_config_check())

    def test_collectors_are_registered_for_asset_controls_only(self):
        expected = {
            "AST-C-06": (live.trivy_eol_scan,),
            "AST-E-01": (live.aws_network_config_check,),
        }
        self.assertEqual({key: live.COLLECTORS[key] for key in expected}, expected)
        self.assertNotIn("HRS-C-01", live.COLLECTORS)
        self.assertNotIn("HRS-C-02", live.COLLECTORS)


class HrsGoogleSheetContractTest(unittest.TestCase):
    def test_hrs_profiles_advertise_the_reviewed_drive_ledger_rules(self):
        for control_key, tab in (("HRS-C-01", "access_log"), ("HRS-C-02", "security_pledge_training")):
            with self.subTest(control_key=control_key):
                profile = live.control_profile(control_key)
                self.assertIsNotNone(profile)
                self.assertEqual(profile.required_sources[0].source, "Google Drive")
                self.assertEqual(profile.required_sources[0].reference, f"05_인원·권한_관리대장.xlsx / {tab}")
                # Judged by the shipped ledger rules on 치뽀컴퍼니, not a control-keyed collector.
                self.assertNotIn(control_key, live.COLLECTORS)
                self.assertTrue(live.has_instance_collector(control_key, "033957805657"))


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
