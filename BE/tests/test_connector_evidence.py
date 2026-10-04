"""AWS IAM Credential Report kept as evidence with its collection provenance."""
import json
import os
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

import psycopg
from gapzero.evidence import service as evidence_service
from gapzero.verification import connector_evidence, live, snapshots
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row

ADMIN_DSN = os.environ.get("FRAMEWORK_TEST_ADMIN_DSN")
ROOT = Path(__file__).resolve().parents[2]
ACTOR = "010002920001"
COMPANY = "030002920001"
PLATFORM = "030002920002"
IAM_01 = "090002920001"
IAM_02 = "090002920002"
UNRELATED = "090002920003"
NOW = datetime(2026, 10, 4, 3, tzinfo=timezone.utc)
ACCOUNT = "123456789012"
ROLE = f"arn:aws:sts::{ACCOUNT}:assumed-role/gapzero-read/gapzero-live-read"
REPORT = b"user,arn,password_enabled,mfa_active\n<root_account>,arn:aws:iam::123456789012:root,not_supported,true\nalice,arn:aws:iam::123456789012:user/alice,true,true\n"


class _Iam:
    def __init__(self, states=("COMPLETE",), content=REPORT):
        self.states, self.content, self.generated = list(states), content, 0

    def generate_credential_report(self):
        self.generated += 1
        return {"State": self.states.pop(0) if len(self.states) > 1 else self.states[0]}

    def get_credential_report(self):
        return {"Content": self.content, "GeneratedTime": datetime(2026, 10, 4, 2, 30, tzinfo=timezone.utc), "ReportFormat": "text/csv"}


class _Sts:
    def __init__(self, identity=None):
        self.identity = identity or {"Account": ACCOUNT, "Arn": ROLE, "UserId": "AROAFIXTURE:gapzero-live-read"}

    def get_caller_identity(self):
        return self.identity


class FetchCredentialReportTest(unittest.TestCase):
    def test_waits_for_aws_to_finish_and_records_who_read_the_report(self):
        sleep = Mock()
        report = connector_evidence.fetch_credential_report(iam_client=_Iam(("STARTED", "COMPLETE")), sts_client=_Sts(), sleep=sleep)

        self.assertEqual(report.content, REPORT)
        self.assertEqual(report.generated_at, "2026-10-04T02:30:00Z")
        self.assertEqual((report.account_id, report.principal_arn, report.row_count), (ACCOUNT, ROLE, 2))
        self.assertTrue(report.digest.startswith("sha256:"))
        sleep.assert_called_once_with(2)

    def test_report_without_an_identifiable_reader_is_not_evidence(self):
        with self.assertRaisesRegex(live.ConnectorError, "수집 주체"):
            connector_evidence.fetch_credential_report(iam_client=_Iam(), sts_client=_Sts({"Account": "", "Arn": ROLE}))

    def test_report_still_generating_after_retries_is_reported(self):
        with self.assertRaisesRegex(live.ConnectorError, "완료되지 않았습니다"):
            connector_evidence.fetch_credential_report(iam_client=_Iam(("STARTED",)), sts_client=_Sts(), sleep=Mock())


@unittest.skipUnless(ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class CredentialReportEvidenceRepositoryTest(unittest.TestCase):
    def setUp(self):
        if conninfo_to_dict(ADMIN_DSN).get("host") not in {"127.0.0.1", "localhost", "::1"}:
            self.skipTest("Only loopback PostgreSQL is supported")
        self.name = "gapzero_connector_test_" + uuid.uuid4().hex
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.name)))
        self.addCleanup(self.drop_database)
        self.dsn = make_conninfo(ADMIN_DSN, dbname=self.name)
        self.stored: dict[str, bytes] = {}
        self.controls = {}
        with self.connection() as db:
            for path in sorted((ROOT / "database/migrations").glob("*.sql")):
                db.execute(path.read_text(encoding="utf-8"))
            db.execute("INSERT INTO iam.users(id,email,display_name) VALUES (%s,'connector@example.test','Connector')", (ACTOR,))
            db.execute("INSERT INTO grc.instances(id,instance_type,name) VALUES (%s,'legal_entity','치뽀컴퍼니'), (%s,'system','플랫폼')",
                       (COMPANY, PLATFORM))
            for control_id, instance_id, key in ((IAM_01, COMPANY, "IAM-C-01"), (IAM_02, PLATFORM, "IAM-C-02"), (UNRELATED, COMPANY, "SCF-C-01")):
                common = db.execute("SELECT id FROM catalog.common_controls WHERE control_key=%s", (key,)).fetchone()["id"]
                db.execute("INSERT INTO grc.instance_controls(id,instance_id,common_control_id,owner_id) VALUES (%s,%s,%s,%s)",
                           (control_id, instance_id, common, ACTOR))
                self.controls[control_id] = snapshots.ScheduledControl(
                    id=control_id, instance_id=instance_id, common_control_id=common, control_key=key, title=key,
                    frequency="daily", created_at=NOW - timedelta(days=1),
                )
            self.snapshot(db, IAM_01, "AWS IAM Credential Report")
            self.snapshot(db, IAM_02, "AWS IAM Credential Report")
            self.snapshot(db, UNRELATED, "AWS S3 API")

    def connection(self):
        return psycopg.connect(self.dsn, row_factory=dict_row)

    def drop_database(self):
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(self.name)))

    def put(self, key, body, digest, media_type):
        self.stored[key] = body
        return "fixture-s3-version"

    def snapshot(self, db, control_id, source, *, at=NOW - timedelta(hours=1), source_versions=None):
        observation = {"source": source, "target": "fixture", "reference": "ref", "observed_at": "2026-10-04T02:00:00Z",
                       "judgment": "passed", "summary": "fixture"}
        with patch.object(snapshots.storage, "put_bytes", side_effect=self.put):
            return snapshots._materialize(
                db, self.controls[control_id], collected_at=at, scheduled_for=at, trigger="initial", requested_by=ACTOR,
                collect=lambda _key: [observation], instance_collect=lambda _key, _instance: [],
                instance_mode=lambda _key, _instance: None, source_evidence_versions=source_versions,
            )

    def report(self, content=REPORT, account=ACCOUNT):
        return connector_evidence.CredentialReport(content, "2026-10-04T02:30:00Z", account, ROLE.replace(ACCOUNT, account), 2)

    def sync(self, db, *, at=NOW, report=None, fetch=None):
        fetch = fetch or Mock(return_value=report or self.report())
        with patch.object(connector_evidence.storage, "put_bytes", side_effect=self.put):
            return connector_evidence.sync_credential_report(db, collected_at=at, fetch=fetch), fetch

    def versions(self, db):
        return db.execute(
            """SELECT asset.owner_instance_id, asset.title, asset.classification, asset.media_type, version.version_no,
                      version.sha256, version.metadata
               FROM evidence.evidence_versions AS version JOIN evidence.evidence_assets AS asset ON asset.id=version.evidence_asset_id
               WHERE asset.asset_key LIKE 'AWS-IAM-CRED-REPORT-%' ORDER BY asset.owner_instance_id, version.version_no""",
        ).fetchall()

    def test_report_is_stored_once_per_instance_with_provenance_and_linked_to_its_controls(self):
        with self.connection() as db:
            result, fetch = self.sync(db)
            versions = self.versions(db)
            links = db.execute(
                """SELECT link.instance_control_id, link.purpose, link.link_mode FROM evidence.control_evidence_links AS link
                   JOIN evidence.evidence_assets AS asset ON asset.id=link.evidence_asset_id
                   WHERE asset.asset_key LIKE 'AWS-IAM-CRED-REPORT-%' ORDER BY link.instance_control_id""",
            ).fetchall()
            checks = db.execute("SELECT after_state FROM audit.audit_events WHERE event_type='evidence.source_checked'").fetchall()

        fetch.assert_called_once()
        self.assertEqual(result["status"], "stored")
        self.assertEqual(sorted(result["versions"]), [COMPANY, PLATFORM])
        self.assertEqual([(row["owner_instance_id"], row["title"], row["classification"], row["media_type"]) for row in versions],
                         [(COMPANY, "AWS IAM Credential Report", "confidential", "text/csv"),
                          (PLATFORM, "AWS IAM Credential Report", "confidential", "text/csv")])
        metadata = versions[0]["metadata"]
        self.assertEqual(metadata["connector"], "aws_iam")
        self.assertEqual(metadata["aws_account_id"], ACCOUNT)
        self.assertEqual(metadata["collector_principal_arn"], ROLE)
        self.assertEqual(metadata["source_generated_at"], "2026-10-04T02:30:00Z")
        self.assertEqual(metadata["collected_at"], "2026-10-04T03:00:00Z")
        self.assertEqual(metadata["provider_api"], connector_evidence.PROVIDER_API)
        self.assertEqual(versions[0]["sha256"], self.report().digest)
        self.assertEqual(list(self.stored.values()).count(REPORT), 2)
        self.assertEqual([(row["instance_control_id"], row["purpose"], row["link_mode"]) for row in links],
                         [(IAM_01, "connector_source", "rolling"), (IAM_02, "connector_source", "rolling")])
        self.assertEqual([row["after_state"]["changed"] for row in checks], [True, True])

    def test_aws_is_not_read_again_within_the_interval_and_unchanged_bytes_add_no_version(self):
        with self.connection() as db:
            first, _ = self.sync(db)
            fresh, fetch = self.sync(db, at=NOW + timedelta(minutes=30))
            unchanged, refetch = self.sync(db, at=NOW + timedelta(hours=2))
            versions = self.versions(db)
            checks = db.execute("SELECT count(*) AS total FROM audit.audit_events WHERE event_type='evidence.source_checked'").fetchone()

        self.assertEqual(fresh["status"], "fresh")
        fetch.assert_not_called()
        self.assertEqual(fresh["versions"], first["versions"])
        self.assertEqual(unchanged["status"], "unchanged")
        refetch.assert_called_once()
        self.assertEqual(unchanged["versions"], first["versions"])
        self.assertEqual(len(versions), 2)
        self.assertEqual(checks["total"], 4)

    def test_changed_report_is_a_new_version_and_another_account_is_another_asset(self):
        changed = REPORT + b"bob,arn:aws:iam::123456789012:user/bob,true,false\n"
        with self.connection() as db:
            self.sync(db)
            second, _ = self.sync(db, at=NOW + timedelta(hours=2), report=self.report(changed))
            third, _ = self.sync(db, at=NOW + timedelta(hours=4), report=self.report(changed, "210987654321"))
            versions = self.versions(db)
            assets = db.execute("SELECT count(*) AS total FROM evidence.evidence_assets WHERE asset_key LIKE 'AWS-IAM-CRED-REPORT-%'").fetchone()

        self.assertEqual(second["status"], "stored")
        self.assertEqual(third["status"], "stored")
        self.assertEqual(assets["total"], 4)
        company = [(row["version_no"], row["metadata"]["aws_account_id"]) for row in versions if row["owner_instance_id"] == COMPANY]
        self.assertEqual(sorted(company), [(1, ACCOUNT), (1, "210987654321"), (2, ACCOUNT)])

    def test_unavailable_report_is_reported_and_stores_nothing(self):
        with self.connection() as db:
            result, _ = self.sync(db, fetch=Mock(side_effect=live.ConnectorError("AWS IAM 권한이 없습니다.")))
            versions = self.versions(db)

        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["error"], "AWS IAM 권한이 없습니다.")
        self.assertEqual(versions, [])

    def test_next_snapshot_points_at_the_report_version_and_the_screen_shows_it_as_evidence(self):
        with self.connection() as db:
            result, _ = self.sync(db)
            context = connector_evidence.source_evidence_context([result])
            receipt = self.snapshot(db, IAM_01, "AWS IAM Credential Report", at=NOW + timedelta(days=1), source_versions=context)
            pinned = db.execute("SELECT evidence_version_id FROM testing.test_run_evidence WHERE test_run_id=%s AND purpose='source_document'",
                                (receipt["test_run_id"],)).fetchone()
            asset_id = db.execute("SELECT evidence_asset_id FROM evidence.evidence_versions WHERE id=%s", (result["versions"][COMPANY],)).fetchone()["evidence_asset_id"]
            detail = evidence_service.get_evidence(db, asset_id, {"versions", "usages"})

        self.assertEqual(context, {("IAM-C-01", COMPANY): (result["versions"][COMPANY],), ("IAM-C-02", PLATFORM): (result["versions"][PLATFORM],)})
        self.assertEqual(pinned["evidence_version_id"], result["versions"][COMPANY])
        self.assertEqual(json.loads(self.stored[next(key for key in self.stored if receipt["evidence_version_id"] in key)])["source_evidence_version_ids"],
                         [result["versions"][COMPANY]])
        self.assertEqual(detail["source_type"], "connector")
        self.assertEqual(detail["connector"], "aws_iam")
        self.assertEqual(detail["versions"][0]["source_generated_at"], "2026-10-04T02:30:00Z")
        self.assertEqual([usage["instance_control_id"] for usage in detail["usages"]], [IAM_01])


if __name__ == "__main__":
    unittest.main()
