"""Private S3 Prowler OCSF collection contract tests."""

from __future__ import annotations

import io
import json
import unittest
from datetime import UTC, datetime, timedelta

from gapzero.verification.connectors.prowler import collect_inf_c_01, collect_inf_e_01, collect_tvm_c_01


NOW = datetime(2026, 10, 3, 3, 30, tzinfo=UTC)
PREFIX = "exports/prowler/chibbo/"
CONFIG = {"EVIDENCE_BUCKET": "gapzero-evidence"}


def finding(*, check_id: str = "rds_instance_no_public_access", status: str = "FAIL", uid: str = "finding-1") -> dict[str, object]:
    return {
        "class_uid": 2001,
        "status": "New",
        "status_code": status,
        "severity": "High",
        "time": int(NOW.timestamp() * 1000),
        "cloud": {"provider": "aws", "account": {"uid": "account-a"}},
        "resources": [{"uid": "arn:aws:rds:ap-northeast-2:account-a:db:private"}],
        "finding_info": {"uid": uid, "analytic": {"uid": check_id}},
    }


class _Body(io.BytesIO):
    def __init__(self, value: bytes):
        super().__init__(value)
        self.was_closed = False

    def close(self) -> None:
        self.was_closed = True
        super().close()


class _S3:
    def __init__(self, objects: list[dict[str, object]], payloads: dict[str, bytes]):
        self.objects = objects
        self.payloads = payloads
        self.list_request: dict[str, object] | None = None
        self.get_request: dict[str, object] | None = None
        self.body: _Body | None = None

    def list_objects_v2(self, **request):
        self.list_request = request
        return {"Contents": self.objects, "IsTruncated": False}

    def get_object(self, **request):
        self.get_request = request
        self.body = _Body(self.payloads[request["Key"]])
        return {"Body": self.body, "VersionId": "version-1"}


class ProwlerConnectorTest(unittest.TestCase):
    def test_reads_newest_default_prefix_and_maps_tvm_check(self) -> None:
        old = PREFIX + "2026-10-02.json"
        latest = PREFIX + "2026-10-03.ocsf.json"
        client = _S3(
            [
                {"Key": old, "LastModified": NOW - timedelta(hours=2)},
                {"Key": latest, "LastModified": NOW - timedelta(minutes=10)},
            ],
            {old: json.dumps([finding(status="PASS")]).encode(), latest: json.dumps([finding()]).encode()},
        )

        result = collect_tvm_c_01(CONFIG, s3_client=client, now=NOW)

        self.assertEqual(client.list_request, {"Bucket": "gapzero-evidence", "Prefix": PREFIX, "MaxKeys": 1000})
        self.assertEqual(client.get_request, {"Bucket": "gapzero-evidence", "Key": latest})
        self.assertTrue(client.body and client.body.was_closed)
        self.assertEqual(result[0]["judgment"], "failed")
        self.assertIn("?versionId=version-1#finding-1", result[0]["reference"])
        self.assertEqual(result[0]["finding_id"], "finding-1")

    def test_absent_malformed_stale_or_unmapped_source_is_inconclusive(self) -> None:
        cases = [
            ([], {}, "없습니다"),
            ([{"Key": PREFIX + "latest.json", "LastModified": NOW - timedelta(hours=49)}], {PREFIX + "latest.json": b"[]"}, "최신성"),
            ([{"Key": PREFIX + "latest.json", "LastModified": NOW}], {PREFIX + "latest.json": b"not-json"}, "형식"),
            ([{"Key": PREFIX + "latest.json", "LastModified": NOW}], {PREFIX + "latest.json": json.dumps([finding(check_id="s3_bucket_default_encryption")]).encode()}, "허용 check"),
        ]
        for objects, payloads, expected in cases:
            with self.subTest(expected=expected):
                result = collect_tvm_c_01(CONFIG, s3_client=_S3(objects, payloads), now=NOW)
                self.assertEqual(result[0]["judgment"], "inconclusive")
                self.assertIn(expected, result[0]["summary"])

    def test_uses_latest_fresh_artifact_that_contains_a_tvm_check(self) -> None:
        tvm = PREFIX + "tvm.ocsf.json"
        newer_s3 = PREFIX + "s3.ocsf.json"
        client = _S3(
            [
                {"Key": tvm, "LastModified": NOW - timedelta(minutes=10)},
                {"Key": newer_s3, "LastModified": NOW - timedelta(minutes=1)},
            ],
            {
                tvm: json.dumps([finding(status="PASS")]).encode(),
                newer_s3: json.dumps([finding(check_id="s3_bucket_default_encryption")]).encode(),
            },
        )

        result = collect_tvm_c_01(CONFIG, s3_client=client, now=NOW)

        self.assertEqual((client.get_request or {})["Key"], tvm)
        self.assertEqual(result[0]["judgment"], "passed")

    def test_missing_bucket_is_unconnected_and_custom_uri_is_supported(self) -> None:
        no_config = collect_tvm_c_01({}, s3_client=_S3([], []), now=NOW)
        self.assertEqual(no_config[0]["connection_state"], "unconnected")

        key = "reports/prowler/latest.json"
        client = _S3([{"Key": key, "LastModified": NOW}], {key: json.dumps([finding(status="PASS")]).encode()})
        result = collect_tvm_c_01({"PROWLER_REPORT_S3_URI": "s3://another-bucket/reports/prowler/"}, s3_client=client, now=NOW)
        self.assertEqual((client.list_request or {})["Bucket"], "another-bucket")
        self.assertEqual(result[0]["judgment"], "passed")

    def test_non_ocsf_json_is_inconclusive(self) -> None:
        key = PREFIX + "latest.json"
        native = [{
            "FindingUniqueID": "native-1", "Provider": "aws", "AccountId": "account-a",
            "ResourceId": "resource-a", "CheckID": "rds_instance_no_public_access",
            "Status": "PASS", "Severity": "High", "Timestamp": NOW.isoformat(),
        }]
        result = collect_tvm_c_01(
            CONFIG,
            s3_client=_S3([{"Key": key, "LastModified": NOW}], {key: json.dumps(native).encode()}),
            now=NOW,
        )
        self.assertEqual(result[0]["judgment"], "inconclusive")
        self.assertIn("OCSF", result[0]["summary"])


def prowler_544_finding(check_id: str, status: str, resource: str, uid: str) -> dict[str, object]:
    """The OCSF shape Prowler 5.44 writes: the check ID is metadata.event_code."""

    return {
        "message": "fixture",
        "metadata": {"event_code": check_id, "product": {"name": "Prowler", "version": "5.44.0"}},
        "severity": "Medium",
        "status": "New",
        "status_code": status,
        "status_detail": "fixture",
        "finding_info": {"uid": uid, "title": check_id, "created_time": int(NOW.timestamp())},
        "resources": [{"uid": resource, "region": "ap-northeast-2"}],
        "cloud": {"provider": "aws", "account": {"uid": "account-a"}, "region": "ap-northeast-2"},
        "class_uid": 2004,
        "time": int(NOW.timestamp()),
        "time_dt": NOW.isoformat(),
    }


class ProwlerInformationProtectionTest(unittest.TestCase):
    def test_inf_c_01_reads_the_scheduled_s3_scan_even_when_a_tvm_export_is_newer(self) -> None:
        s3_scan = PREFIX + "chibbo-s3-inf-c-01-20261003T181500Z.ocsf.json"
        tvm_scan = PREFIX + "chibbo-tvm-c-01-20261003T184500Z.ocsf.json"
        bucket = "arn:aws:s3:::chibbofoundationdev-auditbucket"
        client = _S3(
            [
                {"Key": s3_scan, "LastModified": NOW - timedelta(hours=1)},
                {"Key": tvm_scan, "LastModified": NOW - timedelta(minutes=5)},
            ],
            {
                s3_scan: json.dumps([
                    prowler_544_finding("s3_bucket_level_public_access_block", "PASS", bucket, "s3-1"),
                    prowler_544_finding("s3_bucket_default_encryption", "PASS", bucket, "s3-2"),
                    prowler_544_finding("s3_bucket_secure_transport_policy", "FAIL", bucket, "s3-3"),
                ]).encode(),
                tvm_scan: json.dumps([finding(status="PASS")]).encode(),
            },
        )

        result = collect_inf_c_01(CONFIG, s3_client=client, now=NOW)

        self.assertEqual((client.get_request or {})["Key"], s3_scan)
        self.assertEqual([item["judgment"] for item in result], ["passed", "passed", "failed"])
        self.assertTrue(all(item["source"] == "Prowler OSS" and item["target"] == bucket for item in result))
        self.assertEqual(result[2]["summary"], "s3_bucket_secure_transport_policy: Prowler 허용 INF-C-01 check에서 실패 finding이 발견되었습니다.")
        self.assertEqual(result[0]["kind"], "storage_protection")

    def test_inf_e_01_maps_only_transport_checks(self) -> None:
        key = PREFIX + "chibbo-inf-e-01.ocsf.json"
        alb = "arn:aws:elasticloadbalancing:ap-northeast-2:account-a:loadbalancer/app/chibbo/1"
        client = _S3(
            [{"Key": key, "LastModified": NOW}],
            {key: json.dumps([
                prowler_544_finding("elbv2_ssl_listeners", "PASS", alb, "elb-1"),
                prowler_544_finding("elbv2_insecure_ssl_ciphers", "FAIL", alb, "elb-2"),
                prowler_544_finding("s3_bucket_default_encryption", "PASS", "arn:aws:s3:::other", "s3-1"),
            ]).encode()},
        )

        result = collect_inf_e_01(CONFIG, s3_client=client, now=NOW)

        self.assertEqual([(item["finding_id"], item["judgment"]) for item in result], [("elb-1", "passed"), ("elb-2", "failed")])
        self.assertEqual(result[0]["kind"], "transport_encryption")

    def test_controls_without_their_checks_stay_inconclusive(self) -> None:
        key = PREFIX + "chibbo-s3-inf-c-01.ocsf.json"
        payload = json.dumps([prowler_544_finding("s3_bucket_default_encryption", "PASS", "arn:aws:s3:::b", "s3-1")]).encode()
        for collect, control in ((collect_inf_e_01, "INF-E-01"), (collect_tvm_c_01, "TVM-C-01")):
            with self.subTest(control=control):
                result = collect(CONFIG, s3_client=_S3([{"Key": key, "LastModified": NOW}], {key: payload}), now=NOW)
                self.assertEqual(len(result), 1)
                self.assertEqual(result[0]["judgment"], "inconclusive")
                self.assertIn(f"{control} 허용 check", result[0]["summary"])

    def test_stale_s3_scan_is_inconclusive_not_passed(self) -> None:
        key = PREFIX + "chibbo-s3-inf-c-01.ocsf.json"
        payload = json.dumps([prowler_544_finding("s3_bucket_default_encryption", "PASS", "arn:aws:s3:::b", "s3-1")]).encode()
        result = collect_inf_c_01(CONFIG, s3_client=_S3([{"Key": key, "LastModified": NOW - timedelta(hours=49)}], {key: payload}), now=NOW)
        self.assertEqual(result[0]["judgment"], "inconclusive")
        self.assertIn("최신성", result[0]["summary"])
