"""Unit tests for the Asset management and HR security collectors.

Like test_live_verification.py, only the provider transport is faked. A
missing credential or provider failure must stay ``inconclusive``.
"""

from __future__ import annotations

import io
import json
import os
import unittest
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
    def __init__(self, report):
        self.report = report
        self.requested = None

    def get_object(self, **kwargs):
        self.requested = kwargs
        return {"Body": io.BytesIO(json.dumps(self.report).encode())}


class _Paginator:
    def __init__(self, pages):
        self.pages = pages

    def paginate(self):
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
        "describe_flow_logs": [{"FlowLogs": [{"ResourceId": "vpc-a", "FlowLogStatus": "ACTIVE"}]}],
        "describe_vpcs": [{"Vpcs": [{"VpcId": "vpc-a"}, {"VpcId": "vpc-b", "Tags": [{"Key": "Name", "Value": "batch"}]}]}],
        "describe_instances": [{"Reservations": [{"Instances": [
            {"InstanceId": "i-db", "VpcId": "vpc-a", "State": {"Name": "running"}, "SecurityGroups": [{"GroupId": "sg-db"}],
             "Tags": [{"Key": "Name", "Value": "rds-proxy"}]},
            {"InstanceId": "i-batch", "VpcId": "vpc-b", "State": {"Name": "running"}, "SecurityGroups": [{"GroupId": "sg-public"}]},
            {"InstanceId": "i-old", "VpcId": "vpc-a", "State": {"Name": "terminated"}, "SecurityGroups": []},
        ]}]}],
    }

    def get_paginator(self, name):
        return _Paginator(self.PAGES[name])


class TrivyEolScanTest(unittest.TestCase):
    def run_scan(self, report):
        client = _TrivyS3Client(report)
        with patch.object(live, "_configured", return_value=(TRIVY_URI,)), patch.object(live, "_aws_client", return_value=client):
            return live.trivy_eol_scan(), client

    def test_eosl_os_is_failed_and_supported_os_is_passed(self):
        observations, client = self.run_scan([
            {"ArtifactName": "api:1.4", "Metadata": {"OS": {"Family": "debian", "Name": "9.13", "EOSL": True}}},
            {"ArtifactName": "web:2.0", "Metadata": {"OS": {"Family": "alpine", "Name": "3.20.3"}}},
        ])

        self.assertEqual(client.requested, {"Bucket": "fixture-reports", "Key": "trivy/latest.json"})
        self.assertEqual([item["judgment"] for item in observations], ["failed", "passed"])
        self.assertEqual(observations[0]["target"], "api:1.4")
        self.assertIn("EOSL", observations[0]["summary"])
        self.assertEqual(observations[0]["reference"], f"{TRIVY_URI}#api:1.4")

    def test_artifact_without_os_metadata_is_inconclusive(self):
        observations, _ = self.run_scan({"ArtifactName": "requirements.txt", "Metadata": {}})

        self.assertEqual(observations[0]["judgment"], "inconclusive")

    def test_unreadable_report_and_bad_location_are_inconclusive(self):
        with patch.object(live, "_configured", return_value=("https://not-s3.invalid/report.json",)):
            self.assertEqual(live.trivy_eol_scan()[0]["judgment"], "inconclusive")
        client = Mock()
        client.get_object.return_value = {"Body": io.BytesIO(b"not json")}
        with patch.object(live, "_configured", return_value=(TRIVY_URI,)), patch.object(live, "_aws_client", return_value=client):
            self.assertEqual(live.trivy_eol_scan()[0]["judgment"], "inconclusive")


class AwsNetworkConfigCheckTest(unittest.TestCase):
    def run_check(self, machines, *, token="fixture-token", context=sentinel.netbox_context):
        with patch.object(live, "_aws_client", return_value=_NetworkEc2Client()), \
                patch.object(live, "_configured", return_value=(NETBOX[0], token)), \
                patch.object(live, "_netbox_context", return_value=context), \
                patch.object(live, "_json_request", return_value={"results": machines, "next": None}) as request:
            return live.aws_network_config_check(), request

    def by_target(self, observations):
        return {item["target"]: item for item in observations}

    def test_nacl_flow_logs_and_register_comparison(self):
        observations, request = self.run_check([
            {"custom_fields": {"aws_instance_id": "i-db", "aws_vpc_id": "vpc-a", "aws_security_group_ids": "sg-db"}},
            {"custom_fields": {"aws_instance_id": "i-batch", "aws_vpc_id": "vpc-a", "aws_security_group_ids": ["sg-internal"]}},
            {"custom_fields": {"aws_instance_id": "i-gone", "aws_vpc_id": "vpc-a", "aws_security_group_ids": "sg-db"}},
            {"custom_fields": {}},
        ])
        result = self.by_target(observations)

        self.assertEqual(request.call_args.kwargs["headers"]["Authorization"], "Token fixture-token")
        self.assertIs(request.call_args.kwargs["context"], sentinel.netbox_context)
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

    def test_malformed_vm_pages_are_inconclusive_not_uncaught(self):
        malformed_pages = (
            [],
            {"results": {}, "next": None},
            {"results": ["not-a-machine"], "next": None},
            {"results": [], "next": 7},
        )
        for page in malformed_pages:
            with self.subTest(page=page), \
                    patch.object(live, "_aws_client", return_value=_NetworkEc2Client()), \
                    patch.object(live, "_configured", return_value=NETBOX), \
                    patch.object(live, "_netbox_context", return_value=sentinel.netbox_context), \
                    patch.object(live, "_json_request", return_value=page):
                register = [item for item in live.aws_network_config_check() if item["source"] == "AWS EC2 · NetBox"]
            self.assertEqual([item["judgment"] for item in register], ["inconclusive"])

    def test_ca_error_is_inconclusive_while_aws_results_remain(self):
        with patch.object(live, "_aws_client", return_value=_NetworkEc2Client()), \
                patch.object(live, "_configured", return_value=NETBOX), \
                patch.object(live, "_netbox_context", side_effect=live.ConnectorError("NetBox CA 번들을 검증할 수 없습니다.")):
            observations = live.aws_network_config_check()

        register = [item for item in observations if item["source"] == "AWS EC2 · NetBox"]
        self.assertEqual([item["judgment"] for item in register], ["inconclusive"])
        self.assertTrue(any(item["source"] == "AWS EC2 Network ACL" for item in observations))

    def test_transport_error_is_inconclusive_while_aws_results_remain(self):
        with patch.object(live, "_aws_client", return_value=_NetworkEc2Client()), \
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
        with patch.object(live, "_aws_client", return_value=_NetworkEc2Client()), \
                patch.object(live, "_configured", return_value=("http://netbox.fixture.invalid", "fixture-token")):
            register = [item for item in live.aws_network_config_check() if item["source"] == "AWS EC2 · NetBox"]
        self.assertEqual(register[0]["judgment"], "inconclusive")
        self.assertIn("HTTPS", register[0]["summary"])

        with patch.object(live, "_aws_client", return_value=_NetworkEc2Client()), \
                patch.object(live, "_configured", return_value=NETBOX), \
                patch.object(live, "_json_request", return_value={"results": [], "next": "https://evil.invalid/api/"}):
            register = [item for item in live.aws_network_config_check() if item["source"] == "AWS EC2 · NetBox"]
        self.assertEqual(register[0]["judgment"], "inconclusive")


class FrappeHrOffboardingTest(unittest.TestCase):
    def run_check(self, employees, graph_responses):
        def request(url, **kwargs):
            if "/api/resource/Employee" in url:
                request.frappe = (url, kwargs)
                return {"data": employees}
            response = graph_responses[url.split("/users/", 1)[1].split("?", 1)[0]]
            if isinstance(response, Exception):
                raise response
            return response

        with patch.object(live, "_configured", return_value=("https://hr.fixture.invalid", "fixture-key", "fixture-secret")), \
                patch.object(live, "_graph_token", return_value=("fixture-graph-token", "https://graph.fixture.invalid/v1.0")), \
                patch.object(live, "_json_request", side_effect=request):
            return live.frappe_hr_offboarding(), request

    def test_left_employee_accounts_are_compared_with_entra(self):
        observations, request = self.run_check(
            [
                {"name": "HR-EMP-0142", "employee_name": "김퇴사", "user_id": "left@corp.test", "relieving_date": "2026-09-01"},
                {"name": "HR-EMP-0150", "employee_name": "이비활", "company_email": "off@corp.test", "relieving_date": "2026-08-01"},
                {"name": "HR-EMP-0151", "employee_name": "박삭제", "user_id": "gone@corp.test"},
                {"name": "HR-EMP-0152", "employee_name": "최미기재"},
            ],
            {
                "left@corp.test": {"userPrincipalName": "left@corp.test", "accountEnabled": True},
                "off@corp.test": {"userPrincipalName": "off@corp.test", "accountEnabled": False},
                "gone@corp.test": live.ConnectorHTTPError(404),
            },
        )

        url, kwargs = request.frappe
        self.assertEqual(json.loads(parse_qs(url.split("?", 1)[1])["filters"][0]), [["status", "=", "Left"]])
        self.assertEqual(kwargs["headers"]["Authorization"], "token fixture-key:fixture-secret")
        self.assertEqual([item["judgment"] for item in observations], ["failed", "passed", "passed", "inconclusive"])
        self.assertIn("2026-09-01", observations[0]["summary"])
        self.assertEqual(observations[0]["reference"], "frappe:Employee/HR-EMP-0142")

    def test_no_left_employee_is_passed(self):
        observations, _ = self.run_check([], {})

        self.assertEqual(observations[0]["judgment"], "passed")

    def test_graph_denial_for_one_employee_is_inconclusive(self):
        observations, _ = self.run_check(
            [{"name": "HR-EMP-0142", "employee_name": "김퇴사", "user_id": "left@corp.test"}],
            {"left@corp.test": live.ConnectorHTTPError(403)},
        )

        self.assertEqual(observations[0]["judgment"], "inconclusive")


class MoodleCompletionRateTest(unittest.TestCase):
    def run_check(self, users, statuses):
        calls = []

        def request(url, **kwargs):
            body = {key: values[0] for key, values in parse_qs(kwargs["data"].decode()).items()}
            calls.append((url, body))
            if body["wsfunction"] == "core_enrol_get_enrolled_users":
                return users
            return statuses[body["userid"]]

        with patch.object(live, "_configured", return_value=("https://lms.fixture.invalid", "fixture-token", "7")), \
                patch.object(live, "_json_request", side_effect=request):
            return live.moodle_completion_rate(), calls

    def test_each_enrolled_user_is_judged_by_course_completion(self):
        observations, calls = self.run_check(
            [{"id": 11, "fullname": "김이수"}, {"id": 12, "fullname": "이미이수"}, {"id": 13, "fullname": "박오류"}],
            {
                "11": {"completionstatus": {"completed": True}},
                "12": {"completionstatus": {"completed": False}},
                "13": {"exception": "moodle_exception", "errorcode": "nocriteriaset"},
            },
        )

        self.assertEqual([item["judgment"] for item in observations], ["passed", "failed", "inconclusive"])
        self.assertIn("nocriteriaset", observations[2]["summary"])
        url, body = calls[0]
        # The token travels in the POST body, never in the URL.
        self.assertNotIn("fixture-token", url)
        self.assertEqual(body["wstoken"], "fixture-token")
        self.assertEqual(body["courseid"], "7")

    def test_course_without_enrolments_is_inconclusive(self):
        observations, _ = self.run_check([], {})

        self.assertEqual(observations[0]["judgment"], "inconclusive")


class AssetHrFailureRegressionTest(unittest.TestCase):
    def assert_inconclusive(self, observations):
        self.assertTrue(observations)
        for item in observations:
            self.assertSetEqual(set(item), OBSERVATION_FIELDS)
            self.assertEqual(item["judgment"], "inconclusive")

    @patch.dict(os.environ, {}, clear=True)
    def test_unconfigured_collectors_never_look_like_a_pass(self):
        for collector in (live.trivy_eol_scan, live.frappe_hr_offboarding, live.moodle_completion_rate):
            with self.subTest(collector=collector.__name__):
                self.assert_inconclusive(collector())
        with self.subTest(collector="aws_network_config_check"):
            self.assert_inconclusive(live.aws_network_config_check())

    def test_aws_connectivity_and_access_denials_are_never_passed(self):
        with patch.object(live, "_configured", return_value=(TRIVY_URI,)), \
                patch.object(live, "_aws_client", side_effect=EndpointConnectionError(endpoint_url="https://fixture.invalid")):
            self.assert_inconclusive(live.trivy_eol_scan())
        client = Mock()
        client.get_object.side_effect = _access_denied("GetObject")
        with patch.object(live, "_configured", return_value=(TRIVY_URI,)), patch.object(live, "_aws_client", return_value=client):
            self.assert_inconclusive(live.trivy_eol_scan())

        client = Mock()
        client.get_paginator.side_effect = _access_denied("DescribeNetworkAcls")
        with patch.object(live, "_configured", return_value=NETBOX), patch.object(live, "_aws_client", return_value=client):
            self.assert_inconclusive(live.aws_network_config_check())

    def test_provider_http_failures_are_never_passed(self):
        failure = live.ConnectorError("fixture-only connection failure")
        with patch.object(live, "_configured", return_value=("https://fixture.invalid", "key", "secret")), \
                patch.object(live, "_json_request", side_effect=failure):
            self.assert_inconclusive(live.frappe_hr_offboarding())
        with patch.object(live, "_configured", return_value=("https://fixture.invalid", "token", "7")), \
                patch.object(live, "_json_request", side_effect=failure):
            self.assert_inconclusive(live.moodle_completion_rate())
        with patch.object(live, "_configured", return_value=("https://fixture.invalid", "key", "secret")), \
                patch.object(live, "_json_request", return_value={"data": [{"name": "HR-EMP-1", "user_id": "a@corp.test"}]}), \
                patch.object(live, "_graph_token", side_effect=failure):
            self.assert_inconclusive(live.frappe_hr_offboarding())

    def test_collectors_are_registered_for_asset_and_hr_controls(self):
        expected = {
            "AST-C-06": (live.trivy_eol_scan,),
            "AST-E-01": (live.aws_network_config_check,),
            "HRS-C-01": (live.frappe_hr_offboarding,),
            "HRS-C-02": (live.moodle_completion_rate,),
        }
        self.assertEqual({key: live.COLLECTORS[key] for key in expected}, expected)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
