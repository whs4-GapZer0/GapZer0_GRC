"""Failed/inconclusive observation index (0044) behind 비서냥 길잡이."""
import json
import os
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import psycopg
from botocore.exceptions import EndpointConnectionError
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row

from gapzero.verification import findings, snapshots
from gapzero.verification.connector_contract import normalize_observation

ADMIN_DSN = os.environ.get("FRAMEWORK_TEST_ADMIN_DSN")
ROOT = Path(__file__).resolve().parents[2]
ACTOR = "010002920001"
COMPANY = "030002920001"
CONTROL = "090002920001"
NOW = datetime(2026, 10, 4, 3, tzinfo=timezone.utc)


def obs(source, judgment, summary, **extra):
    return {"source": source, "target": "fixture-target", "reference": f"ref:{source}", "observed_at": "2026-10-04T03:00:00Z",
            "judgment": judgment, "summary": summary, **extra}


class ClassifyTest(unittest.TestCase):
    def cause(self, item):
        return findings.classify(item)

    def test_failed_rows_are_violations_except_a_missing_required_file(self):
        self.assertEqual(self.cause(obs("AWS EC2 Security Groups", "failed", "인터넷 전체에 관리·DB 포트(SSH) 인바운드가 열려 있습니다.")), ("violation", []))
        self.assertEqual(self.cause(obs("Google Drive", "failed", "[GOV-C-03.1] 정책서 최근 개정이 1년 이내: 2행 일자 2025-01-02")), ("violation", []))
        self.assertEqual(self.cause(obs("Google Drive", "failed", "증적 폴더에서 필수 파일명 '08_침해사고대응_및_복구절차서.docx'을(를) 찾지 못했습니다.")),
                         ("evidence_missing", []))

    def test_inconclusive_rows_are_split_by_what_the_person_must_fix(self):
        unconnected = obs("NetBox network baseline", "inconclusive",
                          "NetBox 승인 기준선을 읽지 못했습니다: 연동 자격증명이 아직 구성되지 않았습니다. NETBOX_API_URL, NETBOX_API_TOKEN, NETBOX_NETWORK_BASELINE_CONTEXT_ID를 런타임 환경 변수 또는 SECURITY_CONNECTOR_SECRET_ID의 JSON에 설정하세요.",
                          connection_state="unconnected")
        cause, keys = self.cause(unconnected)
        self.assertEqual(cause, "config_missing")
        self.assertEqual(keys, ["NETBOX_API_URL", "NETBOX_API_TOKEN", "NETBOX_NETWORK_BASELINE_CONTEXT_ID", "SECURITY_CONNECTOR_SECRET_ID"])
        cases = {
            "TVM_C01_TRIVY_MAX_AGE_HOURS에 1~336 범위의 정수를 설정해야 합니다.": "config_missing",
            "AWS 읽기 권한이 부족합니다.": "permission_denied",
            "AWS 자격증명 또는 네트워크에 연결할 수 없습니다.": "network_unreachable",
            "Microsoft Graph directory role 응답 형식이 올바르지 않습니다.": "format_error",
            "Microsoft Graph 관리자 역할 구성원 수가 허용 범위를 초과했습니다.": "scope_incomplete",
            "IAM 자격증명 보고서 생성이 아직 완료되지 않았습니다. 잠시 후 다시 조회하세요.": "source_stale",
            "활성 NetBox network baseline context를 찾지 못했습니다.": "evidence_missing",
            "알 수 없는 상태": "unknown",
        }
        for summary, expected in cases.items():
            with self.subTest(summary=summary):
                self.assertEqual(self.cause(obs("X", "inconclusive", summary))[0], expected)
        self.assertEqual(self.cause(obs("Microsoft Graph", "inconclusive", "선언된 검증 원천의 관측 결과가 없어 통과로 판정하지 않습니다.",
                                        kind="source_contract", connection_state="unavailable"))[0], "source_absent")

    def test_a_collector_may_state_the_cause(self):
        stated = normalize_observation(obs("PHY", "inconclusive", "x", cause="config_missing", setup_keys=["PHYSICAL_DOOR_BINDINGS_JSON", "bad key"]))
        self.assertEqual(stated["setup_keys"], ["PHYSICAL_DOOR_BINDINGS_JSON"])
        self.assertEqual(self.cause(stated), ("config_missing", ["PHYSICAL_DOOR_BINDINGS_JSON"]))
        self.assertEqual(self.cause(obs("X", "inconclusive", "x", cause="not-a-cause"))[0], "unknown")

    def test_rows_keep_failed_first_and_cap_the_count(self):
        many = [obs("X", "inconclusive", "알 수 없는 상태")] * 5 + [obs("Y", "failed", "위반")] + [obs("Z", "passed", "ok")]
        with patch.object(findings, "MAX_FINDINGS", 3):
            rows, omitted = findings.problem_rows(many)
        self.assertEqual([row["judgment"] for row in rows], ["failed", "inconclusive", "inconclusive"])
        self.assertEqual(omitted, 3)


@unittest.skipUnless(ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class FindingIndexRepositoryTest(unittest.TestCase):
    def setUp(self):
        if conninfo_to_dict(ADMIN_DSN).get("host") not in {"127.0.0.1", "localhost", "::1"}:
            self.skipTest("Only loopback PostgreSQL is supported")
        self.name = "gapzero_findings_test_" + uuid.uuid4().hex
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.name)))
        self.addCleanup(self.drop_database)
        self.dsn = make_conninfo(ADMIN_DSN, dbname=self.name)
        self.stored: dict[str, bytes] = {}
        with self.connection() as db:
            for path in sorted((ROOT / "database/migrations").glob("*.sql")):
                db.execute(path.read_text(encoding="utf-8"))
            db.execute("INSERT INTO iam.users(id,email,display_name) VALUES (%s,'findings@example.test','Findings')", (ACTOR,))
            db.execute("INSERT INTO grc.instances(id,instance_type,name) VALUES (%s,'legal_entity','치뽀컴퍼니')", (COMPANY,))
            self.key = db.execute("SELECT id, control_key FROM catalog.common_controls WHERE control_key='SNS-C-01'").fetchone()
            db.execute("INSERT INTO grc.instance_controls(id,instance_id,common_control_id,owner_id) VALUES (%s,%s,%s,%s)",
                       (CONTROL, COMPANY, self.key["id"], ACTOR))

    def connection(self):
        return psycopg.connect(self.dsn, row_factory=dict_row)

    def drop_database(self):
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(self.name)))

    def put(self, key, body, _digest, _media):
        self.stored[key] = body
        return "fixture-version"

    def get(self, key, *, version_id=None):
        return self.stored[key]

    def snapshot(self, db, observations, at=NOW):
        control = snapshots.ScheduledControl(
            id=CONTROL, instance_id=COMPANY, common_control_id=self.key["id"], control_key="SNS-C-01",
            title="fixture", frequency="daily", created_at=NOW,
        )
        with patch.object(snapshots.storage, "put_bytes", side_effect=self.put), \
                patch.object(snapshots.live, "source_contract_gaps", return_value=[]):
            return snapshots._materialize(
                db, control, collected_at=at, scheduled_for=at, trigger="initial", requested_by=ACTOR,
                collect=lambda _key: observations, instance_collect=lambda _key, _instance: [],
                instance_mode=lambda _key, _instance: None,
            )

    def findings(self, db, test_run_id):
        return db.execute("""SELECT source, judgment, cause, setup_keys, summary FROM testing.live_verification_snapshot_findings
                             WHERE test_run_id=%s ORDER BY ordinal""", (test_run_id,)).fetchall()

    def test_snapshot_indexes_only_problem_rows_with_their_cause(self):
        with self.connection() as db:
            receipt = self.snapshot(db, [
                obs("AWS EC2 Security Groups", "failed", "인터넷 전체에 관리·DB 포트(SSH) 인바운드가 열려 있습니다."),
                obs("AWS VPC Flow Logs", "passed", "ok"),
                obs("NetBox network baseline", "inconclusive", "연동 자격증명이 아직 구성되지 않았습니다. NETBOX_API_URL를 설정하세요.", connection_state="unconnected"),
            ])
            rows = self.findings(db, receipt["test_run_id"])
            scan = db.execute("SELECT status, finding_count FROM testing.live_verification_snapshot_finding_scans WHERE test_run_id=%s",
                              (receipt["test_run_id"],)).fetchone()
        self.assertEqual([(row["source"], row["cause"]) for row in rows],
                         [("AWS EC2 Security Groups", "violation"), ("NetBox network baseline", "config_missing")])
        self.assertEqual(rows[1]["setup_keys"], ["NETBOX_API_URL"])
        self.assertEqual((scan["status"], scan["finding_count"]), ("indexed", 2))

    def test_index_failure_keeps_the_snapshot_and_the_worker_backfills_it_once(self):
        def broken(connection, *_args, **_kwargs):
            connection.execute("SELECT * FROM testing.no_such_index_table")

        with self.connection() as db:
            with patch.object(findings, "record_snapshot_findings", side_effect=broken):
                receipt = self.snapshot(db, [obs("AWS EC2 Security Groups", "failed", "위반")])
            self.assertEqual(self.findings(db, receipt["test_run_id"]), [])
            with patch.object(snapshots.storage, "get_bytes", side_effect=self.get):
                self.assertEqual(snapshots.index_missing_snapshot_findings(db), {"indexed": 1, "unavailable": 0, "deferred": 0})
                self.assertEqual(snapshots.index_missing_snapshot_findings(db), {"indexed": 0, "unavailable": 0, "deferred": 0})
            self.assertEqual([row["cause"] for row in self.findings(db, receipt["test_run_id"])], ["violation"])

    def test_backfill_defers_transport_errors_and_rows_are_append_only(self):
        with self.connection() as db:
            with patch.object(findings, "storage_ready", return_value=False):
                receipt = self.snapshot(db, [obs("AWS EC2 Security Groups", "failed", "위반")])
            with patch.object(snapshots.storage, "get_bytes", side_effect=EndpointConnectionError(endpoint_url="https://s3.fixture.invalid")):
                self.assertEqual(snapshots.index_missing_snapshot_findings(db), {"indexed": 0, "unavailable": 0, "deferred": 1})
            with patch.object(snapshots.storage, "get_bytes", side_effect=self.get):
                snapshots.index_missing_snapshot_findings(db)
            with self.assertRaises(psycopg.errors.RaiseException):
                db.execute("UPDATE testing.live_verification_snapshot_findings SET cause='unknown' WHERE test_run_id=%s",
                           (receipt["test_run_id"],))

    def test_only_each_controls_latest_snapshot_is_backfilled(self):
        with self.connection() as db:
            with patch.object(findings, "storage_ready", return_value=False):
                older = self.snapshot(db, [obs("AWS EC2 Security Groups", "failed", "위반")])
                newer = self.snapshot(db, [obs("AWS EC2 Security Groups", "failed", "위반 2")], at=NOW + timedelta(days=1))
            with patch.object(snapshots.storage, "get_bytes", side_effect=self.get):
                snapshots.index_missing_snapshot_findings(db)
            scanned = {row["test_run_id"] for row in db.execute("SELECT test_run_id FROM testing.live_verification_snapshot_finding_scans").fetchall()}
        self.assertEqual(scanned, {newer["test_run_id"]})
        self.assertNotIn(older["test_run_id"], scanned)


if __name__ == "__main__":
    unittest.main()
