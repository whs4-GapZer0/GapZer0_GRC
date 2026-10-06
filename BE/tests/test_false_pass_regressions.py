"""Seeded-defect regressions: a broken control must never be reported as passed.

Each case plants one known defect in an otherwise healthy provider fixture
and asserts the control-level judgment (the same aggregation that the
snapshot worker stores).  A matching healthy case proves the check is not
simply failing everything.  The defects mirror findings from the 2026-10-06
infrastructure review, where the GRC tool reported two of its own gaps as
passing (M-1 VPC Flow Log delivery, H-1 missing CloudTrail trail).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import os
import unittest
from unittest.mock import patch

from botocore.exceptions import ClientError

from gapzero.verification import live
from gapzero.verification.connectors.information_event import HttpResponse, collect_event_source_freshness
from gapzero.verification.snapshots import judgment_for


NOW = datetime(2026, 10, 6, 0, 0, tzinfo=UTC)
# The flow log from the review: ACTIVE, yet every delivery fails.
REVIEW_FLOW_LOG_ID = "fl-084ac29ef0f6d2b77"


def _client_error(code: str, operation: str) -> ClientError:
    return ClientError({"Error": {"Code": code, "Message": "fixture"}}, operation)


class _Paginator:
    def __init__(self, page):
        self.page = page

    def paginate(self, **_):
        return [self.page]


class _Ec2:
    def __init__(self, flow_logs, vpcs=("vpc-a",)):
        self.pages = {
            "describe_flow_logs": {"FlowLogs": list(flow_logs)},
            "describe_vpcs": {"Vpcs": [{"VpcId": vpc} for vpc in vpcs]},
            "describe_security_groups": {"SecurityGroups": []},
            "describe_network_acls": {"NetworkAcls": []},
            "describe_route_tables": {"RouteTables": []},
        }

    def get_paginator(self, name):
        return _Paginator(self.pages[name])


def _flow_log(**overrides):
    return {
        "FlowLogId": "fl-healthy",
        "ResourceId": "vpc-a",
        "FlowLogStatus": "ACTIVE",
        "TrafficType": "ALL",
        "LogDestinationType": "cloud-watch-logs",
        "DeliverLogsStatus": "SUCCESS",
        **overrides,
    }


def _baseline():
    return {"vpc-a": {
        "allow_internet_gateway": False,
        "allowed_public_tcp_ports": frozenset(),
        "allowed_public_udp_ports": frozenset(),
        "require_vpc_flow_logs": True,
    }}


class FlowLogDeliveryRegressionTest(unittest.TestCase):
    """M-1: ``FlowLogStatus`` is always ``ACTIVE``; delivery decides."""

    def sns_c_01(self, *flow_logs):
        ec2 = _Ec2(flow_logs)
        with patch.object(live, "_aws_client", return_value=ec2), \
                patch.object(live, "_netbox_network_baseline", return_value=(_baseline(), "7")):
            observations = live.collect("SNS-C-01")
        return [item for item in observations if item["source"] == "AWS VPC Flow Logs"], judgment_for(observations)

    def test_seeded_access_error_flow_log_fails_sns_c_01(self):
        flow_logs, control = self.sns_c_01(_flow_log(
            FlowLogId=REVIEW_FLOW_LOG_ID, DeliverLogsStatus="FAILED", DeliverLogsErrorMessage="Access error",
        ))

        self.assertEqual(control, "failed")
        self.assertEqual([item["judgment"] for item in flow_logs], ["failed"])
        self.assertEqual(flow_logs[0]["reference"], f"ec2:flow-log/{REVIEW_FLOW_LOG_ID}")
        self.assertIn("Access error", flow_logs[0]["summary"])
        self.assertIn("vpc-a", flow_logs[0]["target"])

    def test_healthy_delivering_flow_log_passes_sns_c_01(self):
        flow_logs, control = self.sns_c_01(_flow_log())

        self.assertEqual(control, "passed")
        self.assertIn("SUCCESS", flow_logs[0]["summary"])

    def test_missing_delivery_status_is_inconclusive_not_passed(self):
        flow_logs, control = self.sns_c_01(_flow_log(DeliverLogsStatus=None))

        self.assertEqual(control, "inconclusive")
        self.assertEqual(flow_logs[0]["judgment"], "inconclusive")

    def test_reject_only_flow_log_does_not_satisfy_all_traffic_requirement(self):
        flow_logs, control = self.sns_c_01(_flow_log(TrafficType="REJECT"))

        self.assertEqual(control, "failed")
        self.assertIn("REJECT", flow_logs[0]["summary"])

    def test_failed_beside_unknown_log_is_inconclusive_not_failed(self):
        flow_logs, control = self.sns_c_01(
            _flow_log(FlowLogId="fl-a", DeliverLogsStatus="FAILED", DeliverLogsErrorMessage="Access error"),
            _flow_log(FlowLogId="fl-b", DeliverLogsStatus=None),
        )

        self.assertEqual(control, "inconclusive")
        self.assertIn("fl-a", flow_logs[0]["summary"])

    def test_one_delivering_log_satisfies_the_vpc_even_beside_a_broken_one(self):
        _, control = self.sns_c_01(
            _flow_log(FlowLogId="fl-broken", DeliverLogsStatus="FAILED", DeliverLogsErrorMessage="Rate limited"),
            _flow_log(),
        )

        self.assertEqual(control, "passed")

    def test_unknown_provider_error_text_is_not_surfaced_verbatim(self):
        flow_logs, _ = self.sns_c_01(_flow_log(DeliverLogsStatus="FAILED", DeliverLogsErrorMessage="arn:aws:iam::111111111111:role/x denied"))

        self.assertNotIn("111111111111", flow_logs[0]["summary"])
        self.assertIn("전달 실패", flow_logs[0]["summary"])

    def test_seeded_access_error_flow_log_fails_ast_e_01_vpc_row(self):
        ec2 = _Ec2([_flow_log(FlowLogId=REVIEW_FLOW_LOG_ID, DeliverLogsStatus="FAILED", DeliverLogsErrorMessage="Access error")])

        observations = live._aws_network_observations(ec2)

        flow = [item for item in observations if item["source"] == "AWS VPC Flow Logs"]
        self.assertEqual([item["judgment"] for item in flow], ["failed"])
        self.assertIn(REVIEW_FLOW_LOG_ID, flow[0]["reference"])

    def test_account_count_without_baseline_reports_delivery_split(self):
        ec2 = _Ec2([_flow_log(), _flow_log(FlowLogId="fl-b", DeliverLogsStatus="FAILED", DeliverLogsErrorMessage="Access error")])

        result = live._flow_log_observation(ec2)

        self.assertEqual(result["judgment"], "inconclusive")
        self.assertIn("전달 성공 1건, 전달 실패 1건", result["summary"])


class _CloudTrail:
    def __init__(self, trails, statuses=None, selectors=None, errors=None):
        self.trails = trails
        self.statuses = statuses or {}
        self.selectors = selectors or {}
        self.errors = errors or {}
        self.calls = []

    def describe_trails(self, **kwargs):
        self.calls.append(("describe_trails", kwargs))
        if "describe_trails" in self.errors:
            raise self.errors["describe_trails"]
        return {"trailList": self.trails}

    def get_trail_status(self, Name):
        self.calls.append(("get_trail_status", Name))
        if ("status", Name) in self.errors:
            raise self.errors[("status", Name)]
        return self.statuses[Name]

    def get_event_selectors(self, TrailName):
        self.calls.append(("get_event_selectors", TrailName))
        return self.selectors[TrailName]


class _S3:
    def __init__(self, missing=(), denied=()):
        self.missing, self.denied = set(missing), set(denied)

    def head_bucket(self, Bucket):
        # HeadBucket has no body, so botocore reports the HTTP status as the code.
        if Bucket in self.missing:
            raise _client_error("404", "HeadBucket")
        if Bucket in self.denied:
            raise _client_error("403", "HeadBucket")
        return {}


def _trail(name, **overrides):
    return {
        "Name": name,
        "TrailARN": f"arn:aws:cloudtrail:ap-northeast-2:111122223333:trail/{name}",
        "HomeRegion": "ap-northeast-2",
        "IsMultiRegionTrail": True,
        "S3BucketName": f"{name}-logs",
        **overrides,
    }


def _healthy_status(**overrides):
    return {"IsLogging": True, "LatestDeliveryTime": NOW - timedelta(minutes=7), **overrides}


ALL_MANAGEMENT = {"EventSelectors": [{"ReadWriteType": "All", "IncludeManagementEvents": True, "DataResources": []}]}


class CloudTrailCoverageRegressionTest(unittest.TestCase):
    """H-1: LookupEvents answers without any trail; the trail itself is judged."""

    def run_check(self, cloudtrail, s3=None, requested=None):
        clients = {"cloudtrail": cloudtrail, "s3": s3 or _S3()}

        def client(service, region=None):
            if requested is not None:
                requested.append((service, region))
            return clients[service]

        with patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2"}, clear=True), \
                patch.object(live, "_aws_client", side_effect=client):
            return live.aws_cloudtrail_trail_coverage(now=NOW)

    def test_seeded_account_without_any_trail_fails(self):
        observations = self.run_check(_CloudTrail([]))

        self.assertEqual(judgment_for(observations), "failed")
        self.assertIn("LookupEvents", observations[0]["summary"])

    def test_seeded_broken_lab_trail_fails_with_every_reason(self):
        trail = _trail("cloudsec-lab-trail")
        cloudtrail = _CloudTrail(
            [trail],
            statuses={trail["TrailARN"]: {"IsLogging": False, "LatestDeliveryError": "NoSuchBucket", "LatestDeliveryTime": NOW - timedelta(days=40)}},
            selectors={trail["TrailARN"]: ALL_MANAGEMENT},
        )

        observations = self.run_check(cloudtrail, _S3(missing={"cloudsec-lab-trail-logs"}))

        self.assertEqual(judgment_for(observations), "failed")
        summary = observations[0]["summary"]
        for reason in ("로깅이 중지", "NoSuchBucket", "960시간 전", "존재하지 않습니다"):
            self.assertIn(reason, summary)

    def test_data_event_only_single_region_trail_does_not_count(self):
        trail = _trail("resume-data", IsMultiRegionTrail=False)
        cloudtrail = _CloudTrail(
            [trail],
            statuses={trail["TrailARN"]: _healthy_status()},
            selectors={trail["TrailARN"]: {"EventSelectors": [{"ReadWriteType": "All", "IncludeManagementEvents": False, "DataResources": [{"Type": "AWS::S3::Object"}]}]}},
        )

        observations = self.run_check(cloudtrail)

        self.assertEqual(judgment_for(observations), "failed")
        self.assertIn("단일 리전", observations[0]["summary"])
        self.assertIn("관리 이벤트", observations[0]["summary"])

    def test_write_only_management_selector_is_not_complete(self):
        trail = _trail("write-only")
        cloudtrail = _CloudTrail(
            [trail],
            statuses={trail["TrailARN"]: _healthy_status()},
            selectors={trail["TrailARN"]: {"AdvancedEventSelectors": [{"FieldSelectors": [
                {"Field": "eventCategory", "Equals": ["Management"]},
                {"Field": "readOnly", "Equals": ["false"]},
            ]}]}},
        )

        self.assertEqual(judgment_for(self.run_check(cloudtrail)), "failed")

    def test_stale_delivery_fails_even_when_logging(self):
        trail = _trail("quiet")
        cloudtrail = _CloudTrail(
            [trail],
            statuses={trail["TrailARN"]: _healthy_status(LatestDeliveryTime=NOW - timedelta(hours=30))},
            selectors={trail["TrailARN"]: ALL_MANAGEMENT},
        )

        observations = self.run_check(cloudtrail)

        self.assertEqual(judgment_for(observations), "failed")
        self.assertIn("30시간 전", observations[0]["summary"])

    def test_healthy_multi_region_trail_passes_beside_a_broken_one(self):
        good, broken = _trail("gapzero-management"), _trail("cloudsec-lab-trail")
        cloudtrail = _CloudTrail(
            [good, broken],
            statuses={good["TrailARN"]: _healthy_status(), broken["TrailARN"]: {"IsLogging": False}},
            selectors={good["TrailARN"]: ALL_MANAGEMENT, broken["TrailARN"]: ALL_MANAGEMENT},
        )

        observations = self.run_check(cloudtrail)

        self.assertEqual(judgment_for(observations), "passed")
        self.assertEqual([item["target"] for item in observations], ["gapzero-management"])
        self.assertEqual(("describe_trails", {"includeShadowTrails": True}), cloudtrail.calls[0])

    def test_advanced_selector_for_all_management_events_passes(self):
        trail = _trail("advanced")
        cloudtrail = _CloudTrail(
            [trail],
            statuses={trail["TrailARN"]: _healthy_status()},
            selectors={trail["TrailARN"]: {"AdvancedEventSelectors": [{"FieldSelectors": [{"Field": "eventCategory", "Equals": ["Management"]}]}]}},
        )

        self.assertEqual(judgment_for(self.run_check(cloudtrail)), "passed")

    def test_unreadable_trail_status_is_inconclusive(self):
        trail = _trail("denied")
        cloudtrail = _CloudTrail([trail], errors={("status", trail["TrailARN"]): _client_error("AccessDeniedException", "GetTrailStatus")})

        observations = self.run_check(cloudtrail)

        self.assertEqual(judgment_for(observations), "inconclusive")
        self.assertIn("읽기 권한", observations[0]["summary"])

    def test_unreadable_central_bucket_is_settled_by_recent_error_free_delivery(self):
        trail = _trail("organization")
        cloudtrail = _CloudTrail([trail], statuses={trail["TrailARN"]: _healthy_status()}, selectors={trail["TrailARN"]: ALL_MANAGEMENT})

        self.assertEqual(judgment_for(self.run_check(cloudtrail, _S3(denied={"organization-logs"}))), "passed")

    def test_unreadable_bucket_does_not_rescue_a_stale_trail(self):
        trail = _trail("organization")
        cloudtrail = _CloudTrail(
            [trail],
            statuses={trail["TrailARN"]: _healthy_status(LatestDeliveryTime=NOW - timedelta(hours=26))},
            selectors={trail["TrailARN"]: ALL_MANAGEMENT},
        )

        self.assertEqual(judgment_for(self.run_check(cloudtrail, _S3(denied={"organization-logs"}))), "failed")

    def test_narrowed_management_selectors_do_not_qualify(self):
        narrowed = [
            {"AdvancedEventSelectors": [{"FieldSelectors": [
                {"Field": "eventCategory", "Equals": ["Management"]},
                {"Field": "eventSource", "Equals": ["s3.amazonaws.com"]},
            ]}]},
            {"AdvancedEventSelectors": [{"FieldSelectors": [
                {"Field": "eventCategory", "Equals": ["Management"]},
                {"Field": "eventSource", "NotEquals": ["kms.amazonaws.com"]},
            ]}]},
            {"EventSelectors": [{"ReadWriteType": "All", "IncludeManagementEvents": True, "ExcludeManagementEventSources": ["kms.amazonaws.com"]}]},
        ]
        for selectors in narrowed:
            with self.subTest(selectors=selectors):
                trail = _trail("narrowed")
                cloudtrail = _CloudTrail([trail], statuses={trail["TrailARN"]: _healthy_status()}, selectors={trail["TrailARN"]: selectors})

                observations = self.run_check(cloudtrail)

                self.assertEqual(judgment_for(observations), "failed")
                self.assertIn("일부", observations[0]["summary"])

    def test_reads_and_writes_split_across_selectors_qualify(self):
        split = [
            {"AdvancedEventSelectors": [
                {"FieldSelectors": [{"Field": "eventCategory", "Equals": ["Management"]}, {"Field": "readOnly", "Equals": ["true"]}]},
                {"FieldSelectors": [{"Field": "eventCategory", "Equals": ["Management"]}, {"Field": "readOnly", "Equals": ["false"]}]},
            ]},
            {"EventSelectors": [
                {"ReadWriteType": "ReadOnly", "IncludeManagementEvents": True},
                {"ReadWriteType": "WriteOnly", "IncludeManagementEvents": True},
            ]},
        ]
        for selectors in split:
            with self.subTest(selectors=selectors):
                trail = _trail("split")
                cloudtrail = _CloudTrail([trail], statuses={trail["TrailARN"]: _healthy_status()}, selectors={trail["TrailARN"]: selectors})

                self.assertEqual(judgment_for(self.run_check(cloudtrail)), "passed")

    def test_shadow_trail_status_is_read_in_its_home_region(self):
        trail = _trail("org-wide", HomeRegion="us-east-1", TrailARN="arn:aws:cloudtrail:us-east-1:111122223333:trail/org-wide")
        cloudtrail = _CloudTrail([trail], statuses={trail["TrailARN"]: _healthy_status()}, selectors={trail["TrailARN"]: ALL_MANAGEMENT})
        requested = []

        self.assertEqual(judgment_for(self.run_check(cloudtrail, requested=requested)), "passed")
        self.assertIn(("cloudtrail", "us-east-1"), requested)

    def test_describe_failure_is_inconclusive(self):
        observations = self.run_check(_CloudTrail([], errors={"describe_trails": _client_error("ThrottlingException", "DescribeTrails")}))

        self.assertEqual(judgment_for(observations), "inconclusive")

    def test_iem_c_07_runs_the_trail_check(self):
        self.assertIn(live.aws_cloudtrail_trail_coverage, live.COLLECTORS["IEM-C-07"])


GRAPH_CONFIG = {
    "ENTRA_TENANT_ID": "tenant", "ENTRA_CLIENT_ID": "id", "ENTRA_CLIENT_SECRET": "secret",
    "GRAPH_API_URL": "https://graph.example/v1.0",
    "WAZUH_INDEXER_URL": "https://wazuh-indexer.example", "WAZUH_INDEXER_USERNAME": "reader", "WAZUH_INDEXER_PASSWORD": "pass",
}


def _http(payload, url):
    import json
    return HttpResponse(200, json.dumps(payload).encode(), url)


class _Transport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        return self.responses.pop(0)


def _graph(values):
    return [
        _http({"access_token": "token"}, "https://login.microsoftonline.com/tenant/oauth2/v2.0/token"),
        _http({"value": values}, "https://graph.example/v1.0/auditLogs/signIns"),
    ]


def _wazuh(hits, total=None):
    return _http({"hits": {"total": {"value": len(hits) if total is None else total, "relation": "eq"}, "hits": hits}}, "https://wazuh-indexer.example/wazuh-alerts-*/_search")


class EventSourceFreshnessRegressionTest(unittest.TestCase):
    """IEM-C-07 previously passed whenever both APIs answered."""

    def run_check(self, responses, config=GRAPH_CONFIG):
        transport = _Transport(responses)
        return collect_event_source_freshness(config, transport=transport, now=NOW), transport

    def test_seeded_empty_wazuh_index_fails(self):
        observations, _ = self.run_check(_graph([{"createdDateTime": "2026-10-05T23:40:00Z"}]) + [_wazuh([])])

        self.assertEqual(judgment_for(observations), "failed")
        self.assertEqual([item["judgment"] for item in observations], ["passed", "failed"])

    def test_seeded_stale_wazuh_index_fails_with_its_last_alert_time(self):
        observations, _ = self.run_check(
            _graph([{"createdDateTime": "2026-10-05T23:40:00Z"}])
            + [_wazuh([{"_source": {"timestamp": "2026-10-03T00:00:00.000+0000"}}])],
        )

        self.assertEqual(observations[1]["judgment"], "failed")
        self.assertIn("2026-10-03T00:00Z", observations[1]["summary"])

    def test_provider_fault_outside_the_collector_contract_is_inconclusive(self):
        class Broken(_Transport):
            def __call__(self, request):
                raise RuntimeError("socket closed mid-body")

        observations = collect_event_source_freshness(GRAPH_CONFIG, transport=Broken([]), now=NOW)

        self.assertEqual([item["judgment"] for item in observations], ["inconclusive", "inconclusive"])
        self.assertNotIn("socket", str(observations))

    def test_unparseable_extreme_timestamp_is_inconclusive(self):
        observations, _ = self.run_check(_graph([{"createdDateTime": "0001-01-01T00:00:00+01:00"}]) + [_wazuh([{"_source": {"timestamp": "0001-01-01T00:00:00+01:00"}}])])

        self.assertEqual([item["judgment"] for item in observations], ["inconclusive", "inconclusive"])

    def test_empty_graph_window_is_inconclusive(self):
        observations, _ = self.run_check(_graph([]) + [_wazuh([{"_source": {"timestamp": "2026-10-05T23:59:00.000+0000"}}], total=40)])

        self.assertEqual(judgment_for(observations), "inconclusive")

    def test_fresh_sources_pass_and_query_only_the_newest_record(self):
        import json

        observations, transport = self.run_check(
            _graph([{"createdDateTime": "2026-10-05T23:40:00Z"}])
            + [_wazuh([{"_source": {"timestamp": "2026-10-05T23:59:00.000+0000"}}], total=40)],
        )

        self.assertEqual(judgment_for(observations), "passed")
        self.assertIn("$top=1", transport.requests[1].url)
        body = json.loads(transport.requests[2].body)
        self.assertEqual(body["size"], 1)
        # Newest alert across the whole index, so a stale index can say when it went quiet.
        self.assertEqual(body["query"], {"match_all": {}})
        self.assertNotIn("post_filter", body)

    def test_configured_threshold_is_validated(self):
        observations, _ = self.run_check([], config={**GRAPH_CONFIG, "IEM_C07_MAX_EVENT_AGE_HOURS": "0"})

        self.assertEqual(judgment_for(observations), "inconclusive")


if __name__ == "__main__":
    unittest.main()
