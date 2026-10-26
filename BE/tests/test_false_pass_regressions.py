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
import json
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
        self.assertEqual(body["query"], {"bool": {"must_not": [{"term": {"agent.id": "000"}}]}})
        self.assertNotIn("post_filter", body)

    def test_configured_threshold_is_validated(self):
        observations, _ = self.run_check([], config={**GRAPH_CONFIG, "IEM_C07_MAX_EVENT_AGE_HOURS": "0"})

        self.assertEqual(judgment_for(observations), "inconclusive")



# --- Connector audit: other "exists, answered, or missing data" passes -------

from gapzero.verification.connectors import continuity_physical, greenbone as greenbone_connector, vulnerability_supplier
from gapzero.verification.connectors.information_event import collect_wazuh_endpoint_alerts


def _dt_finding(severity, *, suppressed=False):
    return {
        "component": {"name": "lib", "version": "1.0"},
        "vulnerability": {"vulnId": "CVE-2026-0001", "severity": severity},
        "analysis": {"isSuppressed": suppressed},
    }


def _packages(count, prefix="pkg", version="1.0.0"):
    return frozenset((f"{prefix}{number}", version) for number in range(count))


def _components(packages):
    return [{"name": name, "version": version} for name, version in sorted(packages)]


DEPLOYED = _packages(200)


def _dt_routes(findings, *, metrics=None, project=None, inventory=None):
    """Route Dependency-Track GETs by path: findings, project, metrics and paged components."""

    from urllib.parse import parse_qs, urlparse

    fresh = int(NOW.timestamp() * 1000) - 3_600_000
    project = {"uuid": "project", "lastBomImport": fresh, "lastVulnerabilityAnalysis": fresh} if project is None else project
    metrics = {"critical": 0, "high": 0, "unassigned": 0} if metrics is None else metrics
    inventory = _components(DEPLOYED) if inventory is None else inventory

    def get(url, headers, **_):
        parsed = urlparse(url)
        if "/api/v1/finding/project/" in url:
            return findings
        if "/api/v1/metrics/project/" in url:
            return metrics
        if "/api/v1/component/project/" in url:
            query = parse_qs(parsed.query)
            page, size = int(query["pageNumber"][0]), int(query["pageSize"][0])
            return inventory[(page - 1) * size: page * size]
        if "/api/v1/project/" in url:
            return project
        raise AssertionError(url)

    return get


class DependencyTrackSeverityRegressionTest(unittest.TestCase):
    """Severity is nested under ``vulnerability``; the top-level key never existed."""

    def judge(self, findings, page_size="100", *, metrics=None, project=None, inventory=None, expected=DEPLOYED, flagged=frozenset()):
        with patch.dict(os.environ, {"DEPENDENCY_TRACK_FINDING_LIMIT": page_size}, clear=False), \
                patch.object(vulnerability_supplier, "_dependency_track_components", return_value=[{"name": "lib", "version": "1.0", "purl": "pkg:pypi/lib@1.0", "uuid": "u"}]), \
                patch.object(vulnerability_supplier, "_configured", return_value=("https://dt.example", "key", "project")), \
                patch.object(vulnerability_supplier, "_optional_configured", return_value=""), \
                patch.object(vulnerability_supplier, "_dependency_track_get_json", side_effect=_dt_routes(findings, metrics=metrics, project=project, inventory=inventory)):
            return vulnerability_supplier.dependency_track(expected_inventory=lambda: (expected, flagged), now=NOW)

    def test_seeded_critical_finding_fails(self):
        self.assertEqual(judgment_for(self.judge([_dt_finding("LOW"), _dt_finding("CRITICAL")])), "failed")

    def test_suppressed_finding_does_not_fail(self):
        self.assertEqual(judgment_for(self.judge([_dt_finding("HIGH", suppressed=True)])), "passed")

    def test_unreadable_or_unassigned_severity_is_inconclusive(self):
        for finding in ({"component": {}, "vulnerability": {}}, _dt_finding("UNASSIGNED")):
            with self.subTest(finding=finding):
                self.assertEqual(judgment_for(self.judge([finding])), "inconclusive")
        # A rated High or Critical finding is real whatever else is unrated.
        self.assertEqual(judgment_for(self.judge([_dt_finding("UNASSIGNED"), _dt_finding("HIGH")])), "failed")

    def test_full_page_without_severe_findings_is_inconclusive(self):
        self.assertEqual(judgment_for(self.judge([_dt_finding("LOW"), _dt_finding("MEDIUM")], page_size="2", metrics={})), "inconclusive")

    def test_full_page_is_settled_by_project_metrics(self):
        page = [_dt_finding("LOW"), _dt_finding("MEDIUM")]
        for metrics, expected in (
            ({"critical": 1, "high": 0, "unassigned": 0}, "failed"),
            ({"critical": 0, "high": 0, "unassigned": 2}, "inconclusive"),
            ({"critical": 0, "high": 0}, "inconclusive"),
            ({"critical": 0, "high": 0, "unassigned": 0}, "passed"),
        ):
            with self.subTest(metrics=metrics):
                self.assertEqual(judgment_for(self.judge(page, page_size="2", metrics=metrics)), expected)


class DependencyTrackCoverageRegressionTest(unittest.TestCase):
    """G1 (2026-10-06 evaluation): 8 of 213 deployed packages tracked, 0 findings, passed."""

    judge = DependencyTrackSeverityRegressionTest.judge
    deployed = _packages(213)

    def test_seeded_eight_package_inventory_is_not_a_pass(self):
        observations = self.judge([], inventory=_components(_packages(8)), expected=self.deployed)

        self.assertEqual(judgment_for(observations), "inconclusive")
        self.assertIn("213개 중 8개(4%)", observations[0]["summary"])

    def test_os_packages_or_an_older_release_do_not_count_as_coverage(self):
        os_packages = _components(_packages(300, prefix="libdeb"))
        older = _components(_packages(213, version="0.9.0"))
        for inventory in (_components(_packages(8)) + os_packages, older):
            with self.subTest(size=len(inventory)):
                self.assertEqual(judgment_for(self.judge([], inventory=inventory, expected=self.deployed)), "inconclusive")

    def test_full_inventory_across_pages_passes(self):
        inventory = _components(self.deployed) + _components(_packages(40, prefix="libdeb"))
        observations = self.judge([], inventory=inventory, expected=self.deployed)

        self.assertEqual(judgment_for(observations), "passed")
        self.assertIn("213개 중 213개(100%)", observations[0]["summary"])

    def test_scoped_npm_packages_match_dependency_track_groups(self):
        expected = frozenset({("@next/env", "16.0.0"), ("next", "16.0.0")})
        inventory = [{"group": "@next", "name": "env", "version": "16.0.0"}, {"name": "next", "version": "16.0.0"}]
        self.assertEqual(judgment_for(self.judge([], inventory=inventory, expected=expected)), "passed")

    def test_an_untracked_vulnerable_package_is_not_hidden_by_the_ratio(self):
        vulnerable = ("next", "16.0.0")
        deployed = _packages(212) | {vulnerable}
        observations = self.judge([], inventory=_components(_packages(212)), expected=deployed, flagged=frozenset({vulnerable}))

        self.assertEqual(judgment_for(observations), "inconclusive")
        self.assertIn("next@16.0.0", observations[0]["summary"])

    def test_a_bom_not_yet_analysed_is_not_a_pass(self):
        now = int(NOW.timestamp() * 1000)
        project = {"lastBomImport": now - 3_600_000, "lastVulnerabilityAnalysis": now - 3 * 86_400_000}
        observations = self.judge([], project=project)

        self.assertEqual(judgment_for(observations), "inconclusive")
        self.assertIn("분석하지 않아", observations[0]["summary"])

    def test_a_server_that_ignores_paging_is_not_read_forever(self):
        calls = []
        everything = _components(_packages(250))

        def get(url, headers, **_):
            calls.append(url)
            return everything if "/api/v1/component/project/" in url else _dt_routes([])(url, headers)

        with patch.dict(os.environ, {"DEPENDENCY_TRACK_FINDING_LIMIT": "100"}, clear=False), \
                patch.object(vulnerability_supplier, "_dependency_track_components", return_value=[{"name": "lib", "version": "1.0", "purl": "pkg:pypi/lib@1.0", "uuid": "u"}]), \
                patch.object(vulnerability_supplier, "_configured", return_value=("https://dt.example", "key", "project")), \
                patch.object(vulnerability_supplier, "_optional_configured", return_value=""), \
                patch.object(vulnerability_supplier, "_dependency_track_get_json", side_effect=get):
            observations = vulnerability_supplier.dependency_track(expected_inventory=lambda: (DEPLOYED, frozenset()), now=NOW)
        self.assertEqual(judgment_for(observations), "inconclusive")
        self.assertEqual(len([url for url in calls if "/component/project/" in url]), 1)

    def test_findings_still_fail_a_partial_inventory(self):
        observations = self.judge([_dt_finding("CRITICAL")], inventory=_components(_packages(8)), expected=self.deployed)

        self.assertEqual(judgment_for(observations), "failed")

    def test_stale_bom_or_analysis_is_not_a_pass(self):
        old = int((NOW - timedelta(days=60)).timestamp() * 1000)
        fresh = int(NOW.timestamp() * 1000)
        for project in ({"lastBomImport": old, "lastVulnerabilityAnalysis": fresh}, {"lastBomImport": fresh, "lastVulnerabilityAnalysis": old}, {}):
            with self.subTest(project=project):
                self.assertEqual(judgment_for(self.judge([], project=project)), "inconclusive")

    def test_unknown_expected_inventory_is_not_a_pass(self):
        def unavailable():
            raise vulnerability_supplier.ConnectorError("보고서 없음")

        with patch.dict(os.environ, {"DEPENDENCY_TRACK_FINDING_LIMIT": "100"}, clear=False), \
                patch.object(vulnerability_supplier, "_dependency_track_components", return_value=[{"name": "lib", "version": "1.0", "purl": "pkg:pypi/lib@1.0", "uuid": "u"}]), \
                patch.object(vulnerability_supplier, "_configured", return_value=("https://dt.example", "key", "project")), \
                patch.object(vulnerability_supplier, "_optional_configured", return_value=""), \
                patch.object(vulnerability_supplier, "_dependency_track_get_json", side_effect=_dt_routes([])):
            observations = vulnerability_supplier.dependency_track(expected_inventory=unavailable, now=NOW)
        self.assertEqual(judgment_for(observations), "inconclusive")
        self.assertIn("커버리지 기준", observations[0]["summary"])

    def test_sup_controls_use_the_same_coverage_gate(self):
        for key in ("SUP-C-02", "SUP-E-04"):
            with self.subTest(key=key):
                self.assertIn("95%", live.CONTROL_PROFILES[key].pass_criteria)
                self.assertIn("/api/v1/component/project/{uuid}", live.CONTROL_PROFILES[key].required_sources[0].reference)


ASSET = "arn:aws:ec2:ap-northeast-2:111122223333:volume/vol-1"


class _Backup:
    def __init__(self, *, backup_state="COMPLETED", restore=(), point_status="COMPLETED"):
        self.backup_state, self.restore, self.point_status = backup_state, list(restore), point_status

    def list_protected_resources(self, **_):
        return {"Results": [{"ResourceArn": ASSET}]}

    def list_backup_jobs(self, **_):
        return {"BackupJobs": [{"ResourceArn": ASSET, "State": self.backup_state}]}

    def list_restore_jobs(self, **_):
        return {"RestoreJobs": self.restore}

    def list_recovery_points_by_resource(self, **_):
        return {"RecoveryPoints": [{"CreationDate": NOW - timedelta(hours=1), "Status": self.point_status}]}


class ContinuityRegressionTest(unittest.TestCase):
    """CON-C-01 read restore jobs and Azure items through fields that do not exist."""

    def setUp(self):
        patcher = patch.dict(os.environ, {
            "AWS_REGION": "ap-northeast-2", "CONTINUITY_EXPECTED_ASSETS": json.dumps([ASSET]), "CONTINUITY_RPO_HOURS": "24",
            "AZURE_BACKUP_ACCESS_TOKEN": "token", "CONTINUITY_EXPECTED_AZURE_ASSETS": '["vm-1"]',
            "AZURE_BACKUP_VAULT_RESOURCE_ID": "/subscriptions/s/resourceGroups/r/providers/Microsoft.RecoveryServices/vaults/v",
        }, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)

    def aws(self, client):
        results = continuity_physical.collect_con_c_01(aws_client_factory=lambda *_a, **_k: client, azure_get=self.azure({"lastRecoveryPoint": "2026-10-05T23:00:00Z", "lastBackupStatus": "Completed", "protectionState": "Protected"}), now=lambda: NOW)
        return [item for item in results if item["source"] == "AWS Backup"]

    @staticmethod
    def azure(properties):
        def get(url, _headers):
            if "backupProtectedItems" in url:
                return {"value": [{"name": "vm-1", "properties": properties}]}
            return {"value": []}
        return get

    def azure_rows(self, properties):
        results = continuity_physical.collect_con_c_01(aws_client_factory=lambda *_a, **_k: _Backup(), azure_get=self.azure(properties), now=lambda: NOW)
        return [item for item in results if item["source"] == "Azure Backup"]

    def test_seeded_failed_restore_job_fails(self):
        rows = self.aws(_Backup(restore=[{"SourceResourceArn": ASSET, "Status": "FAILED"}]))
        self.assertEqual([item["judgment"] for item in rows], ["failed"])

    def test_partial_backup_job_fails(self):
        self.assertEqual(self.aws(_Backup(backup_state="PARTIAL"))[0]["judgment"], "failed")

    def test_partial_recovery_point_does_not_meet_rpo(self):
        self.assertEqual(self.aws(_Backup(point_status="PARTIAL"))[0]["judgment"], "failed")

    def test_healthy_aws_backup_passes(self):
        self.assertEqual(self.aws(_Backup())[0]["judgment"], "passed")

    def test_seeded_failed_azure_backup_with_recent_attempt_fails(self):
        rows = self.azure_rows({"lastBackupTime": "2026-10-05T23:00:00Z", "lastBackupStatus": "Failed"})
        self.assertEqual(rows[0]["judgment"], "failed")

    def test_stopped_azure_protection_fails(self):
        rows = self.azure_rows({"lastRecoveryPoint": "2026-10-05T23:00:00Z", "lastBackupStatus": "Completed", "protectionState": "ProtectionStopped"})
        self.assertEqual(rows[0]["judgment"], "failed")

    def test_azure_last_recovery_point_is_read(self):
        rows = self.azure_rows({"lastRecoveryPoint": "2026-10-05T23:00:00Z", "lastBackupStatus": "Completed", "protectionState": "Protected"})
        self.assertEqual(rows[0]["judgment"], "passed")


def _routes(routes):
    def request(url, **_):
        value = routes[url]
        if isinstance(value, Exception):
            raise value
        return value
    return request


class GitHubGateRegressionTest(unittest.TestCase):
    """APP-E-01 accepted reviews-only protection and any green workflow."""

    BASE = "https://api.github.com/repos/o/r"

    def protection(self, protection, rules=None):
        routes = {
            self.BASE: {"default_branch": "main"},
            f"{self.BASE}/commits/main": {"sha": "a" * 40},
            f"{self.BASE}/branches/main/protection": protection,
            f"{self.BASE}/rules/branches/main": rules or [],
        }
        with patch.object(live, "_configured", return_value=("o", "r", "token")), \
                patch.object(live, "_json_request", side_effect=_routes(routes)), \
                patch.object(live, "_github_branch_ci_observations", return_value=[]), \
                patch.object(live, "_github_open_pull_request_heads", return_value=()), \
                patch.object(live, "_github_security_alert_observation", return_value=live.observation("GitHub", "o/r", "x", "passed", "fixture")):
            return live.github_release_gate()[0]

    def test_reviews_only_protection_fails(self):
        result = self.protection({"required_pull_request_reviews": {"required_approving_review_count": 1}})
        self.assertEqual(result["judgment"], "failed")
        self.assertIn("필수 상태 검사", result["summary"])

    def test_empty_required_checks_fail(self):
        self.assertEqual(self.protection({"required_status_checks": {"strict": True, "contexts": [], "checks": []}})["judgment"], "failed")

    def test_required_checks_pass(self):
        self.assertEqual(self.protection({"required_status_checks": {"contexts": ["verify"], "checks": [{"context": "verify"}]}})["judgment"], "passed")

    def test_green_docs_run_does_not_hide_a_failed_security_workflow(self):
        sha = "b" * 40
        runs = {"workflow_runs": [
            {"id": 1, "workflow_id": 10, "name": "security", "head_sha": sha, "head_branch": "main", "status": "completed", "conclusion": "failure", "created_at": "2026-10-05T00:00:00Z"},
            {"id": 2, "workflow_id": 20, "name": "docs", "head_sha": sha, "head_branch": "main", "status": "completed", "conclusion": "success", "created_at": "2026-10-05T00:05:00Z"},
        ]}
        self.assertEqual(live._github_workflow_outcomes(runs, branch="main", commit_sha=sha), (["security"], 1))
        rerun = {"workflow_runs": runs["workflow_runs"] + [
            {"id": 3, "workflow_id": 10, "name": "security", "head_sha": sha, "head_branch": "main", "status": "completed", "conclusion": "success", "created_at": "2026-10-05T00:10:00Z"},
        ]}
        self.assertEqual(live._github_workflow_outcomes(rerun, branch="main", commit_sha=sha), ([], 2))

    def test_required_checks_from_a_ruleset_pass(self):
        rules = [{"type": "pull_request", "parameters": {}}, {"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "verify"}]}}]
        result = self.protection(live.ConnectorHTTPError(404), rules=rules)
        self.assertEqual(result["judgment"], "passed")
        self.assertIn("1개", result["summary"])

    def test_semgrep_errors_and_empty_sbom_are_not_clean_results(self):
        with self.assertRaises(live.ConnectorError):
            live._semgrep_findings({"version": "1.0", "results": [], "errors": [{"level": "error", "type": "RuleParseError"}]})
        self.assertFalse(live._valid_sbom({"bomFormat": "CycloneDX", "components": []}))
        self.assertTrue(live._valid_sbom({"bomFormat": "CycloneDX", "components": [{"name": "flask"}]}))


def _gmp(results, status="Done"):
    body = "".join(f"<result><severity>{severity}</severity><threat>{threat}</threat></result>" for severity, threat in results)
    return f'<get_reports_response status="200"><report id="r"><report id="r"><scan_run_status>{status}</scan_run_status><results>{body}</results></report></report></get_reports_response>'.encode()


class _GreenboneS3:
    def __init__(self, report, completed_at):
        import hashlib
        self.objects = {
            "exports/greenbone/latest.json": json.dumps({
                "schema_version": greenbone_connector.MANIFEST_SCHEMA_VERSION, "source": "greenbone-gmp", "report_id": "r",
                "completed_at": completed_at, "object_key": "exports/greenbone/reports/r.xml",
                "sha256": hashlib.sha256(report).hexdigest(), "report_format_id": greenbone_connector.GMP_XML_REPORT_FORMAT,
                "gmp_response_status": "200", "bytes": len(report),
            }).encode(),
            "exports/greenbone/reports/r.xml": report,
        }

    def get_object(self, Bucket, Key, **_):
        import io
        return {"Body": io.BytesIO(self.objects[Key]), "VersionId": "v1"}


class GreenboneRegressionTest(unittest.TestCase):
    """A clean report proves nothing when it is old or scanned no host."""

    def judge(self, report, completed_at="2026-10-05T12:00:00Z"):
        return greenbone_connector.collect_completed_report({"EVIDENCE_BUCKET": "evidence"}, s3_client=_GreenboneS3(report, completed_at), now=NOW)

    def test_seeded_stale_clean_report_is_inconclusive(self):
        self.assertEqual(judgment_for(self.judge(_gmp([("0.0", "Log")]), completed_at="2026-07-01T00:00:00Z")), "inconclusive")

    def test_report_without_any_result_is_inconclusive(self):
        self.assertEqual(judgment_for(self.judge(_gmp([]))), "inconclusive")

    def test_unfinished_scan_status_is_inconclusive(self):
        self.assertEqual(judgment_for(self.judge(_gmp([("0.0", "Log")], status="Stopped"))), "inconclusive")

    def test_recent_clean_report_passes_and_high_result_fails(self):
        self.assertEqual(judgment_for(self.judge(_gmp([("0.0", "Log")]))), "passed")
        self.assertEqual(judgment_for(self.judge(_gmp([("9.8", "High")]))), "failed")


class _Iam:
    def __init__(self, report, summary=None):
        self.report = report
        self.summary = summary or {"AccountPasswordPresent": 1, "AccountAccessKeysPresent": 0, "AccountSigningCertificatesPresent": 0}

    def get_account_summary(self):
        return {"SummaryMap": self.summary}

    def generate_credential_report(self):
        return {"State": "COMPLETE"}

    def get_credential_report(self):
        return {"Content": self.report.encode()}


class IdentityRegressionTest(unittest.TestCase):
    def iam(self, rows):
        report = "user,arn,password_enabled,mfa_active\n" + "\n".join(rows) + "\n"
        with patch.object(live, "_aws_client", return_value=_Iam(report)):
            return live.aws_iam_mfa()

    def test_seeded_root_without_mfa_fails_even_with_no_console_users(self):
        observations = self.iam(["<root_account>,arn:aws:iam::1:root,not_supported,false"])
        self.assertEqual(judgment_for(observations), "failed")
        self.assertEqual(observations[0]["target"], "root account")

    def test_member_account_without_root_credentials_passes(self):
        report = "user,arn,password_enabled,mfa_active\n<root_account>,arn:aws:iam::1:root,not_supported,false\n"
        client = _Iam(report, {"AccountPasswordPresent": 0, "AccountAccessKeysPresent": 0, "AccountSigningCertificatesPresent": 0})
        with patch.object(live, "_aws_client", return_value=client):
            self.assertEqual(judgment_for(live.aws_iam_mfa()), "passed")

    def test_console_user_without_mfa_fails(self):
        observations = self.iam(["<root_account>,arn:aws:iam::1:root,not_supported,true", "gapzero-platform,arn:aws:iam::1:user/gapzero-platform,true,false"])
        self.assertEqual(judgment_for(observations), "failed")

    def test_root_and_console_users_with_mfa_pass(self):
        self.assertEqual(judgment_for(self.iam(["<root_account>,arn:aws:iam::1:root,not_supported,true", "alice,arn:aws:iam::1:user/alice,true,true"])), "passed")

    def test_conditional_access_exclusions_and_or_grants_are_not_global(self):
        base = {
            "state": "enabled",
            "grantControls": {"operator": "OR", "builtInControls": ["mfa"]},
            "conditions": {"users": {"includeUsers": ["All"]}, "applications": {"includeApplications": ["All"]}, "clientAppTypes": ["all"]},
        }
        self.assertTrue(live._conditional_access_covers_all_users(base))
        for change in (
            {"grantControls": {"operator": "OR", "builtInControls": ["mfa", "compliantDevice"]}},
            {"conditions": {**base["conditions"], "users": {"includeUsers": ["All"], "excludeGroups": ["group-1"]}}},
            {"conditions": {**base["conditions"], "locations": {"includeLocations": ["All"], "excludeLocations": ["AllTrusted"]}}},
            {"conditions": {**base["conditions"], "applications": {"includeApplications": ["All"], "excludeApplications": ["app-1"]}}},
            {"conditions": {**base["conditions"], "clientAppTypes": ["browser"]}},
        ):
            with self.subTest(change=change):
                self.assertFalse(live._conditional_access_covers_all_users({**base, **change}))

    def test_conditional_access_scope_narrowing_and_approved_exclusions(self):
        base = {
            "state": "enabled",
            "grantControls": {"operator": "OR", "builtInControls": ["mfa"]},
            "conditions": {
                "users": {"includeUsers": ["All"], "excludeUsers": [], "excludeGroups": [], "excludeRoles": [], "excludeGuestsOrExternalUsers": None},
                "applications": {"includeApplications": ["All"], "excludeApplications": [], "includeUserActions": [], "applicationFilter": None},
                "clientAppTypes": ["all"], "platforms": None, "locations": None, "userRiskLevels": [], "signInRiskLevels": [],
                "devices": {"deviceFilter": None, "includeDevices": [], "excludeDevices": []},
            },
        }
        # Graph's default shape for a plain "require MFA for all users" policy is global.
        self.assertTrue(live._conditional_access_covers_all_users(base))
        narrowed = (
            {"conditions": {**base["conditions"], "locations": {"includeLocations": ["AllTrusted"], "excludeLocations": []}}},
            {"conditions": {**base["conditions"], "authenticationFlows": {"transferMethods": "deviceCodeFlow"}}},
            {"grantControls": {"operator": "OR", "builtInControls": ["mfa"], "termsOfUse": ["tou-1"]}},
        )
        for change in narrowed:
            with self.subTest(change=change):
                self.assertFalse(live._conditional_access_covers_all_users({**base, **change}))
        breakglass = {**base, "conditions": {**base["conditions"], "users": {"includeUsers": ["All"], "excludeUsers": ["breakglass-1"]}}}
        self.assertFalse(live._conditional_access_covers_all_users(breakglass))
        self.assertTrue(live._conditional_access_covers_all_users(breakglass, frozenset({"breakglass-1"})))
        strength = {**base, "grantControls": {"operator": "OR", "builtInControls": [], "authenticationStrength": {"id": "00000000-0000-0000-0000-000000000004"}}}
        self.assertTrue(live._conditional_access_covers_all_users(strength))

    def test_loopback_public_client_uri_is_allowed_and_empty_tenant_is_inconclusive(self):
        app = {"id": "1", "displayName": "cli", "publicClient": {"redirectUris": ["http://localhost:8400", "http://127.0.0.1"]}, "passwordCredentials": [], "keyCredentials": []}
        with patch.object(live, "_graph_token", return_value=("token", "https://graph.example/v1.0")), \
                patch.object(live, "_graph_items", return_value=[app]):
            self.assertEqual(judgment_for(live.graph_applications()), "passed")
        with patch.object(live, "_graph_token", return_value=("token", "https://graph.example/v1.0")), \
                patch.object(live, "_graph_items", return_value=[]):
            self.assertEqual(judgment_for(live.graph_applications()), "inconclusive")

    def test_http_spa_redirect_uri_fails(self):
        app = {"id": "1", "displayName": "portal", "web": {"redirectUris": ["https://ok.example/cb"]}, "spa": {"redirectUris": ["http://insecure.example/cb"]}, "passwordCredentials": [], "keyCredentials": []}
        with patch.object(live, "_graph_token", return_value=("token", "https://graph.example/v1.0")), \
                patch.object(live, "_graph_items", return_value=[app]) as items:
            observations = live.graph_applications()
        self.assertEqual(judgment_for(observations), "failed")
        self.assertIn("spa", items.call_args.args[0])


class WazuhRegressionTest(unittest.TestCase):
    def agents(self, data):
        with patch.object(live, "_wazuh_session", return_value=("https://wazuh.example", {}, None)), \
                patch.object(live, "_json_request", return_value={"data": data}):
            return live.wazuh_agents()

    def test_seeded_manager_only_agent_list_fails(self):
        observations = self.agents({"affected_items": [{"id": "000", "name": "wazuh-manager", "status": "active"}], "total_affected_items": 1})
        self.assertEqual(judgment_for(observations), "failed")

    def test_truncated_agent_list_is_inconclusive(self):
        observations = self.agents({"affected_items": [{"id": "001", "name": "web", "status": "active"}], "total_affected_items": 640})
        self.assertEqual(judgment_for(observations), "inconclusive")

    def test_seeded_silent_alert_window_is_not_a_clean_iem_c_06(self):
        empty = _http({"hits": {"total": {"value": 0, "relation": "eq"}, "hits": []}, "aggregations": {"below_min_level": {"doc_count": 0}}}, "https://wazuh-indexer.example/wazuh-alerts-*/_search")
        observations = collect_wazuh_endpoint_alerts(GRAPH_CONFIG, transport=_Transport([empty]), now=NOW)
        self.assertEqual(judgment_for(observations), "inconclusive")


class NetworkExposureRegressionTest(unittest.TestCase):
    def test_ipv6_deny_does_not_shadow_an_ipv4_allow(self):
        entries = [
            {"RuleNumber": 90, "Egress": False, "Protocol": "-1", "RuleAction": "deny", "Ipv6CidrBlock": "::/0"},
            {"RuleNumber": 100, "Egress": False, "Protocol": "-1", "RuleAction": "allow", "CidrBlock": "0.0.0.0/0"},
        ]
        self.assertTrue(live._nacl_first_match_allows(entries, 22))

    def test_nacl_return_traffic_rule_is_not_a_restricted_port_exposure(self):
        entries = [
            {"RuleNumber": 100, "Egress": False, "Protocol": "6", "RuleAction": "allow", "CidrBlock": "0.0.0.0/0", "PortRange": {"From": 443, "To": 443}},
            {"RuleNumber": 110, "Egress": False, "Protocol": "6", "RuleAction": "allow", "CidrBlock": "0.0.0.0/0", "PortRange": {"From": 1024, "To": 65535}},
        ]
        self.assertEqual(live._nacl_restricted_exposure(entries), [])
        entries.insert(0, {"RuleNumber": 90, "Egress": False, "Protocol": "6", "RuleAction": "allow", "CidrBlock": "0.0.0.0/0", "PortRange": {"From": 5432, "To": 5432}})
        self.assertEqual(live._nacl_restricted_exposure(entries), ["PostgreSQL"])

    def nacl_observations(self, entries):
        ec2 = _Ec2([])
        ec2.pages["describe_network_acls"] = {"NetworkAcls": [{"NetworkAclId": "acl-1", "VpcId": "vpc-a", "Entries": entries}]}
        return live._network_acl_observations(ec2, _baseline())

    def test_default_allow_behind_a_deny_all_rule_is_not_an_exposure(self):
        # A default NACL whose rule 1 denies everything: AWS's rule 100 allow-all
        # never matches, so it must not count against the NetBox baseline.
        entries = [
            {"RuleNumber": 1, "Egress": False, "Protocol": "-1", "RuleAction": "deny", "CidrBlock": "0.0.0.0/0"},
            {"RuleNumber": 100, "Egress": False, "Protocol": "-1", "RuleAction": "allow", "CidrBlock": "0.0.0.0/0"},
            {"RuleNumber": 32767, "Egress": False, "Protocol": "-1", "RuleAction": "deny", "CidrBlock": "0.0.0.0/0"},
        ]
        self.assertEqual(judgment_for(self.nacl_observations(entries)), "passed")

    def test_default_allow_still_fails_without_a_covering_deny(self):
        for earlier in (
            [],
            # A later deny matches only after the allow.
            [{"RuleNumber": 200, "Egress": False, "Protocol": "-1", "RuleAction": "deny", "CidrBlock": "0.0.0.0/0"}],
            # A port deny leaves every other port open.
            [{"RuleNumber": 1, "Egress": False, "Protocol": "6", "RuleAction": "deny", "CidrBlock": "0.0.0.0/0", "PortRange": {"From": 22, "To": 22}}],
            # A narrower source still lets the rest of the internet in.
            [{"RuleNumber": 1, "Egress": False, "Protocol": "-1", "RuleAction": "deny", "CidrBlock": "0.0.0.0/1"}],
            # An IPv6 deny does not shadow the IPv4 allow.
            [{"RuleNumber": 1, "Egress": False, "Protocol": "-1", "RuleAction": "deny", "Ipv6CidrBlock": "::/0"}],
            # Egress denies do not filter inbound traffic.
            [{"RuleNumber": 1, "Egress": True, "Protocol": "-1", "RuleAction": "deny", "CidrBlock": "0.0.0.0/0"}],
        ):
            entries = [*earlier, {"RuleNumber": 100, "Egress": False, "Protocol": "-1", "RuleAction": "allow", "CidrBlock": "0.0.0.0/0"}]
            with self.subTest(earlier=earlier):
                self.assertEqual(judgment_for(self.nacl_observations(entries)), "failed")

    def test_port_allow_shadowed_only_by_a_covering_port_deny(self):
        allow = {"RuleNumber": 100, "Egress": False, "Protocol": "6", "RuleAction": "allow", "CidrBlock": "0.0.0.0/0", "PortRange": {"From": 8080, "To": 8081}}
        covering = {"RuleNumber": 50, "Egress": False, "Protocol": "6", "RuleAction": "deny", "CidrBlock": "0.0.0.0/0", "PortRange": {"From": 8000, "To": 8100}}
        partial = {**covering, "PortRange": {"From": 8080, "To": 8080}}
        self.assertEqual(judgment_for(self.nacl_observations([covering, allow])), "passed")
        self.assertEqual(judgment_for(self.nacl_observations([partial, allow])), "failed")

    def test_baseline_cannot_approve_public_ssh(self):
        group = {"GroupId": "sg-1", "GroupName": "bastion", "VpcId": "vpc-a", "IpPermissions": [
            {"IpProtocol": "tcp", "FromPort": 22, "ToPort": 22, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]},
        ]}
        baseline = {"vpc-a": {**_baseline()["vpc-a"], "allowed_public_tcp_ports": frozenset({22, 443})}}
        ec2 = _Ec2([])
        ec2.pages["describe_security_groups"] = {"SecurityGroups": [group]}
        observations = live._security_group_observations(ec2, baseline)
        self.assertEqual([item["judgment"] for item in observations], ["failed"])
        self.assertIn("SSH", observations[0]["summary"])


class SupplierAndStorageRegressionTest(unittest.TestCase):
    def test_low_scorecard_fails_and_threshold_is_configurable(self):
        with patch.object(vulnerability_supplier, "_allowed_repositories", return_value=["o/r"]), \
                patch.object(vulnerability_supplier, "_get_json", return_value={"score": 2.0}), \
                patch.object(vulnerability_supplier, "_optional_configured", return_value=""):
            self.assertEqual(judgment_for(vulnerability_supplier.scorecard()), "failed")
        with patch.object(vulnerability_supplier, "_allowed_repositories", return_value=["o/r"]), \
                patch.object(vulnerability_supplier, "_get_json", return_value={"score": 2.0}), \
                patch.object(vulnerability_supplier, "_optional_configured", return_value="1.5"):
            self.assertEqual(judgment_for(vulnerability_supplier.scorecard()), "passed")

    def s3(self, *, account_block=None, buckets=("records",)):
        class Client:
            def get_caller_identity(self):
                return {"Account": "111122223333"}

            def list_buckets(self):
                return {"Buckets": [{"Name": name} for name in buckets]}

            def get_public_access_block(self, **kwargs):
                if "AccountId" in kwargs and account_block is None:
                    raise _client_error("NoSuchPublicAccessBlockConfiguration", "GetPublicAccessBlock")
                block = account_block if "AccountId" in kwargs else {field: True for field in live.S3_PUBLIC_ACCESS_BLOCK_FIELDS}
                return {"PublicAccessBlockConfiguration": block}

            def get_bucket_encryption(self, **_):
                return {}

        with patch.object(live, "_aws_client", return_value=Client()):
            return live.collect("SCF-C-01")

    def test_seeded_missing_account_public_access_block_fails(self):
        self.assertEqual(judgment_for(self.s3()), "failed")

    def test_scf_c_01_is_never_passed_without_the_prowler_baseline(self):
        observations = self.s3(account_block={field: True for field in live.S3_PUBLIC_ACCESS_BLOCK_FIELDS})
        self.assertEqual(judgment_for(observations), "inconclusive")
        self.assertIn("Prowler", [item["source"] for item in observations if item["judgment"] == "inconclusive"][0])

    def test_empty_bucket_listing_is_not_a_pass(self):
        observations = self.s3(account_block={field: True for field in live.S3_PUBLIC_ACCESS_BLOCK_FIELDS}, buckets=())
        bucket_rows = [item for item in observations if item["source"] == "AWS S3 API" and item["reference"] == "s3:ListBuckets"]
        self.assertEqual([item["judgment"] for item in bucket_rows], ["inconclusive"])



# --- TVM-C-01: the deployed image's own Trivy report -------------------------

from gapzero.verification.connectors import image_vulnerability
from pathlib import Path as _Path

TRIVY_FIXTURE = _Path(__file__).with_name("fixtures") / "trivy_image_next_16_0_0.json"
TRIVY_NOW = datetime(2026, 10, 7, 1, 0, tzinfo=UTC)


class _ReportS3:
    def __init__(self, payload):
        self.payload = payload
        self.requests = []

    def get_object(self, **request):
        import io
        self.requests.append(request)
        return {"Body": io.BytesIO(json.dumps(self.payload).encode()), "VersionId": "v-7"}


def _trivy_report(**overrides):
    payload = json.loads(TRIVY_FIXTURE.read_text(encoding="utf-8"))
    payload.update(overrides)
    return payload


class DeployedImageRegressionTest(unittest.TestCase):
    """G1 (2026-10-06 evaluation): Next.js 16.0.0 RCE in the running image passed TVM-C-01.

    The fixture is a trimmed report from Trivy 0.75 (the scanner's pinned
    version) for ``next@16.0.0``; it carries CVE-2025-55182, the advisory the
    evaluation tracked as CVE-2025-66478.
    """

    def collect(self, payload, **config):
        client = _ReportS3(payload)
        observations = image_vulnerability.collect_tvm_c_01({"EVIDENCE_BUCKET": "evidence", **config}, s3_client=client, now=TRIVY_NOW)
        return observations, client

    def test_seeded_next_16_0_0_rce_fails_tvm_c_01(self):
        observations, client = self.collect(_trivy_report())

        self.assertEqual(judgment_for(observations), "failed")
        self.assertEqual(client.requests, [{"Bucket": "evidence", "Key": "exports/trivy/chibbo/latest.json"}])
        next_row = next(item for item in observations if item["target"] == "next@16.0.0")
        self.assertEqual(next_row["severity"], "critical")
        self.assertIn("CVE-2025-55182", next_row["summary"])
        self.assertIn("16.0.7", next_row["summary"])
        self.assertIn("?versionId=v-7#next", next_row["reference"])

    def test_patched_image_passes(self):
        payload = _trivy_report()
        payload["Results"][1]["Vulnerabilities"] = [item for item in payload["Results"][1]["Vulnerabilities"] if item["Severity"] not in {"CRITICAL", "HIGH"}]

        observations, _ = self.collect(payload)

        self.assertEqual(judgment_for(observations), "passed")
        self.assertIn("애플리케이션 패키지 5개", observations[0]["summary"])

    def test_os_only_scan_is_not_a_pass(self):
        payload = _trivy_report()
        payload["Results"] = payload["Results"][:1]

        observations, _ = self.collect(payload)

        self.assertEqual(judgment_for(observations), "inconclusive")
        self.assertIn("애플리케이션 의존성", observations[0]["summary"])

    def test_a_critical_without_a_package_list_still_fails(self):
        payload = _trivy_report()
        for result in payload["Results"]:
            result.pop("Packages", None)

        observations, _ = self.collect(payload)

        self.assertEqual(judgment_for(observations), "failed")
        self.assertIn("next@16.0.0", [item["target"] for item in observations])

    def test_unrated_severity_is_not_a_pass(self):
        payload = _trivy_report()
        for vulnerability in payload["Results"][1]["Vulnerabilities"]:
            vulnerability["Severity"] = "UNKNOWN"
        observations, _ = self.collect(payload)
        self.assertEqual(judgment_for(observations), "inconclusive")
        self.assertIn("심각도", observations[0]["summary"])

        for vulnerability in payload["Results"][1]["Vulnerabilities"]:
            vulnerability.pop("Severity")
        self.assertEqual(judgment_for(self.collect(payload)[0]), "inconclusive")

    def test_vendor_or_cvss_rating_settles_an_unknown_severity(self):
        for rating in ({"VendorSeverity": {"nvd": 4}}, {"CVSS": {"nvd": {"V3Score": 9.8}}}, {"CVSS": {"ghsa": {"V40Score": 7.5}}}):
            payload = _trivy_report()
            for vulnerability in payload["Results"][1]["Vulnerabilities"]:
                vulnerability["Severity"] = "UNKNOWN"
            payload["Results"][1]["Vulnerabilities"][0].update(rating)
            payload["Results"][1]["Vulnerabilities"] = payload["Results"][1]["Vulnerabilities"][:1]
            with self.subTest(rating=rating):
                self.assertEqual(judgment_for(self.collect(payload)[0]), "failed")

    def test_os_package_vulnerabilities_fail_too(self):
        payload = _trivy_report()
        payload["Results"][1]["Vulnerabilities"] = []
        payload["Results"][0]["Vulnerabilities"] = [{
            "VulnerabilityID": "CVE-2026-0002", "PkgName": "libc6", "InstalledVersion": "2.36-9",
            "Severity": "HIGH", "Status": "will_not_fix",
        }]

        observations, _ = self.collect(payload)

        self.assertEqual(judgment_for(observations), "failed")
        self.assertIn("OS 패키지", observations[0]["summary"])
        self.assertIn("수정 버전이 아직 없습니다", observations[0]["summary"])

    def test_stale_report_is_not_a_pass(self):
        payload = _trivy_report(CreatedAt="2026-10-01T00:00:00Z")
        payload["Results"][1]["Vulnerabilities"] = []

        observations, _ = self.collect(payload)

        self.assertEqual(judgment_for(observations), "inconclusive")
        self.assertIn("48시간", observations[0]["summary"])

    def test_stale_report_still_says_what_it_found(self):
        observations, _ = self.collect(_trivy_report(CreatedAt="2026-10-01T00:00:00Z"))

        self.assertEqual(judgment_for(observations), "inconclusive")
        self.assertIn("패키지가 1개 있었습니다", observations[0]["summary"])

    def test_a_future_report_is_not_fresh(self):
        payload = _trivy_report(CreatedAt="2099-01-01T00:00:00Z")
        payload["Results"][1]["Vulnerabilities"] = []

        observations, _ = self.collect(payload)

        self.assertEqual(judgment_for(observations), "inconclusive")
        self.assertIn("미래", observations[0]["summary"])

    def test_report_must_name_the_image_by_digest(self):
        payload = _trivy_report(ArtifactName="chibbo-platform-dev:latest")
        payload["Results"][1]["Vulnerabilities"] = []
        self.assertEqual(judgment_for(self.collect(payload)[0]), "inconclusive")

        clean = _trivy_report()
        clean["Results"][1]["Vulnerabilities"] = []
        expected = clean["ArtifactName"].split("@", 1)[0]
        self.assertEqual(judgment_for(self.collect(clean, TVM_C01_TRIVY_EXPECTED_REPOSITORY=expected)[0]), "passed")
        self.assertEqual(judgment_for(self.collect(clean, TVM_C01_TRIVY_EXPECTED_REPOSITORY="other/repo")[0]), "inconclusive")

    def test_undated_or_foreign_schema_is_inconclusive(self):
        for payload in (_trivy_report(CreatedAt=None), _trivy_report(SchemaVersion=1), ["not", "a", "report"]):
            with self.subTest(payload=str(payload)[:40]):
                self.assertEqual(judgment_for(self.collect(payload)[0]), "inconclusive")

    def test_missing_location_is_setup_but_a_read_failure_is_not(self):
        observations = image_vulnerability.collect_tvm_c_01({}, s3_client=_ReportS3({}), now=TRIVY_NOW)
        self.assertEqual(observations[0]["connection_state"], "unconnected")

        class Broken:
            def get_object(self, **_):
                raise ValueError("Invalid endpoint: 설정")

        observations = image_vulnerability.collect_tvm_c_01({"EVIDENCE_BUCKET": "evidence"}, s3_client=Broken(), now=TRIVY_NOW)
        self.assertEqual((observations[0]["judgment"], observations[0]["connection_state"]), ("inconclusive", "unavailable"))

    def test_deployed_packages_are_the_dependency_track_coverage_basis(self):
        client = _ReportS3(_trivy_report())
        with patch.object(image_vulnerability, "_settings", return_value={"EVIDENCE_BUCKET": "evidence"}), \
                patch.object(image_vulnerability, "_s3_client", return_value=client), \
                patch.object(image_vulnerability, "_now", return_value=TRIVY_NOW):
            packages, flagged = vulnerability_supplier._deployed_application_packages()
        self.assertEqual(len(packages), 5)
        self.assertEqual(flagged, frozenset({("next", "16.0.0")}))

    def test_tvm_c_01_runs_the_image_check(self):
        self.assertIn(image_vulnerability.collect_tvm_c_01, live.COLLECTORS["TVM-C-01"])


if __name__ == "__main__":
    unittest.main()
