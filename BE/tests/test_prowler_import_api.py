"""Loopback PostgreSQL API E2E for importing an existing Evidence Version.

Run explicitly because it creates a temporary local PostgreSQL database:

    GAPZERO_POSTGRES_E2E=1 PYTHONPATH=BE python -m unittest BE/tests/test_prowler_import_api.py
"""

from __future__ import annotations

from contextlib import contextmanager
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import unittest
import uuid
from unittest.mock import patch

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


POSTGRES_E2E = os.environ.get("GAPZERO_POSTGRES_E2E") == "1"
ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = (
    "0001_grc_core_without_s3.sql",
    "0002_rename_scope_role_assignments.sql",
    "0003_grc_evidence_governance_without_storage_or_connectors.sql",
    "0005_workflow_api_integration.sql",
    "0008_prowler_imports.sql",
    "001_create_gapzero_schema.sql",
)
ORIGIN = "https://gapzero.test"


def source_document(*, finding_id: str = "test-api-finding") -> bytes:
    return json.dumps(
        [
            {
                "FindingUniqueID": finding_id,
                "Provider": "test-provider",
                "AccountId": "test-account-0001",
                "ResourceId": "test-resource-0001",
                "CheckID": "s3_bucket_level_public_access_block",
                "Status": "FAIL",
                "Severity": "high",
                "AssessmentStartTime": "2026-09-30T00:00:00Z",
                "CheckTitle": "TEST ONLY API import finding",
            }
        ],
        separators=(",", ":"),
    ).encode()


@unittest.skipUnless(POSTGRES_E2E, "set GAPZERO_POSTGRES_E2E=1 to run local PostgreSQL API E2E")
class ProwlerEvidenceImportApiE2ETest(unittest.TestCase):
    actor_id = "019998000001"
    framework_id = "029998000001"
    release_id = "039998000001"
    common_control_id = "049998000001"
    instance_id = "039998000001"
    other_instance_id = "039998000002"
    instance_control_id = "099998000001"
    other_instance_control_id = "099998000002"
    test_definition_id = "079998000001"
    evidence_asset_id = "119998000001"
    evidence_version_id = "129998000001"

    @classmethod
    def setUpClass(cls) -> None:
        cls.database_name = "gapzero_prowler_api_" + uuid.uuid4().hex
        cls.dsn = f"postgresql:///{cls.database_name}"
        cls._database_created = False
        with psycopg.connect("postgresql:///postgres", autocommit=True) as admin:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(cls.database_name)))
        cls._database_created = True
        try:
            for migration in MIGRATIONS:
                with psycopg.connect(cls.dsn, autocommit=True) as connection:
                    connection.execute((ROOT / "database" / "migrations" / migration).read_text(encoding="utf-8"))
            cls.payload = source_document()
            cls._seed()

            from app import create_app
            from auth import AuthenticatedActor

            cls.actor = AuthenticatedActor("prowler-api@example.invalid", "prowler-api@example.invalid", "TEST ONLY API Importer")
            cls.app = create_app(
                config={
                    "TESTING": True,
                    "PROPAGATE_EXCEPTIONS": False,
                    "SESSION_SECRET": "test-only-session-secret",
                    "AUTH_ALLOWED_EMAIL_DOMAINS": "example.invalid",
                    "AUTH_EXPECTED_ORIGIN": ORIGIN,
                    "PRINCIPAL_RESOLVER": lambda _actor: {
                        "actor_id": cls.actor_id,
                        "roles": [],
                        "instance_ids": [cls.instance_id],
                        "instance_roles": {cls.instance_id: ["tester"]},
                    },
                },
                authenticator=object(),
            )
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls) -> None:
        if getattr(cls, "_database_created", False):
            with psycopg.connect("postgresql:///postgres", autocommit=True) as admin:
                admin.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(cls.database_name)))
            cls._database_created = False

    @classmethod
    def _seed(cls) -> None:
        digest = "sha256:" + sha256(cls.payload).hexdigest()
        with psycopg.connect(cls.dsn, row_factory=dict_row) as connection:
            connection.execute(
                "INSERT INTO iam.users (id,email,display_name,status) VALUES (%s,%s,%s,'active')",
                (cls.actor_id, "prowler-api@example.invalid", "TEST ONLY API Importer"),
            )
            connection.execute(
                "INSERT INTO catalog.frameworks (id,framework_key,title,authority,source_license_note) VALUES (%s,%s,%s,%s,%s)",
                (cls.framework_id, "TEST-PROWLER-API", "TEST ONLY Prowler API", "test fixture", "test-only"),
            )
            connection.execute(
                """INSERT INTO catalog.framework_releases
                   (id,framework_id,version,source_uri,content_digest,change_summary,status)
                   VALUES (%s,%s,'test-1','urn:gapzero:test:prowler-api','sha256:test','test-only','published')""",
                (cls.release_id, cls.framework_id),
            )
            connection.execute(
                """INSERT INTO catalog.common_controls
                   (id,framework_release_id,control_key,control_class,title,status)
                   VALUES (%s,%s,'INF-C-01','common','TEST ONLY · Information protection','published')""",
                (cls.common_control_id, cls.release_id),
            )
            connection.execute(
                """INSERT INTO catalog.common_control_revisions
                   (common_control_id,version,domain,objective,statement,responsible_role,assessment_question,evidence_requirements,content_digest)
                   VALUES (%s,'test-1','Secure configuration','Test API import','Test-only fixture','tester','Was the Prowler result imported?','Stored test-only Prowler evidence.','sha256:test')""",
                (cls.common_control_id,),
            )
            connection.execute(
                "INSERT INTO grc.instances (id,instance_type,name,owner_id,lifecycle_status,created_by) VALUES (%s,'service','TEST ONLY · Prowler API',%s,'active',%s)",
                (cls.instance_id, cls.actor_id, cls.actor_id),
            )
            connection.execute(
                "INSERT INTO grc.instances (id,instance_type,name,owner_id,lifecycle_status,created_by) VALUES (%s,'service','TEST ONLY · Other instance',%s,'active',%s)",
                (cls.other_instance_id, cls.actor_id, cls.actor_id),
            )
            connection.execute(
                "INSERT INTO grc.instance_controls (id,instance_id,common_control_id,owner_id,frequency) VALUES (%s,%s,%s,%s,'monthly')",
                (cls.instance_control_id, cls.instance_id, cls.common_control_id, cls.actor_id),
            )
            connection.execute(
                "INSERT INTO grc.instance_controls (id,instance_id,common_control_id,owner_id,frequency) VALUES (%s,%s,%s,%s,'monthly')",
                (cls.other_instance_control_id, cls.other_instance_id, cls.common_control_id, cls.actor_id),
            )
            connection.execute(
                "INSERT INTO testing.test_definitions (id,common_control_id,title,status) VALUES (%s,%s,'TEST ONLY · Prowler import','active')",
                (cls.test_definition_id, cls.common_control_id),
            )
            cls.test_definition_revision_id = connection.execute(
                """INSERT INTO testing.test_definition_revisions
                   (test_definition_id,revision_no,description,method,sample,pass_criteria)
                   VALUES (%s,1,'Test-only Prowler import','Prowler JSON import','Synthetic fixture','FAIL creates a failed test run.')
                   RETURNING id""",
                (cls.test_definition_id,),
            ).fetchone()["id"]
            connection.execute(
                """INSERT INTO evidence.evidence_assets
                   (id,asset_key,owner_instance_id,owner_id,title,media_type,source_type,classification,status)
                   VALUES (%s,'TEST-ONLY-PROWLER-API',%s,%s,'TEST ONLY · Prowler API source','application/json','manual_upload','internal','active')""",
                (cls.evidence_asset_id, cls.instance_id, cls.actor_id),
            )
            connection.execute(
                """INSERT INTO evidence.evidence_versions
                   (id,evidence_asset_id,version_no,storage_reference,sha256,content_status,submitted_by,metadata)
                   VALUES (%s,%s,1,'test-only/prowler-api.json',%s,'available',%s,%s)""",
                (cls.evidence_version_id, cls.evidence_asset_id, digest, cls.actor_id, Jsonb({"storage_version_id": "test-version-1"})),
            )
            connection.execute(
                """INSERT INTO evidence.control_evidence_links
                   (id,instance_control_id,evidence_asset_id,link_mode,purpose,linked_by)
                   VALUES ('149998000001',%s,%s,'rolling','source',%s)""",
                (cls.instance_control_id, cls.evidence_asset_id, cls.actor_id),
            )

    @classmethod
    @contextmanager
    def transaction(cls):
        with psycopg.connect(cls.dsn, row_factory=dict_row) as connection:
            try:
                yield connection
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    @contextmanager
    def _open_source(self, _source: object):
        yield io.BytesIO(self.source)

    def setUp(self) -> None:
        self.client = self.app.test_client()
        with self.client.session_transaction() as browser_session:
            browser_session["actor"] = self.actor.as_session_value()
        self.source = self.payload
        from gapzero.prowler import handlers

        self.transaction_patch = patch.object(handlers.db, "transaction", self.transaction)
        self.storage_patch = patch.object(handlers, "_open_evidence_object", self._open_source)
        self.transaction_patch.start()
        self.storage_patch.start()
        self.addCleanup(self.storage_patch.stop)
        self.addCleanup(self.transaction_patch.stop)

    def post_import(
        self,
        control_id: str | None = None,
        *,
        evidence_version_id: str | None = None,
        idempotency_key: str | None = None,
        mapped_check_ids: list[str] | None = None,
    ):
        return self.client.post(
            f"/api/v1/instance-controls/{control_id or self.instance_control_id}/prowler-imports",
            headers={"Origin": ORIGIN, "Idempotency-Key": idempotency_key or str(uuid.uuid4())},
            json={
                "source_evidence_version_id": evidence_version_id or self.evidence_version_id,
                "test_definition_revision_id": self.test_definition_revision_id,
                "mapped_check_ids": mapped_check_ids or ["s3_bucket_level_public_access_block"],
            },
        )

    def test_existing_evidence_version_imports_to_evidence_backed_test_run(self) -> None:
        response = self.post_import()

        self.assertEqual(response.status_code, 201, response.get_json())
        body = response.get_json()
        self.assertSetEqual(
            set(body),
            {"id", "status", "source_evidence_version_id", "instance_id", "instance_control_id", "summary", "materialized_test_runs"},
        )
        self.assertEqual(body["summary"], {
            "source_format": "prowler_json",
            "finding_count": 1,
            "materialized_finding_count": 1,
            "passed_count": 0,
            "failed_count": 1,
            "inconclusive_count": 0,
        })
        self.assertEqual(body["materialized_test_runs"], [{
            "test_run_id": "150001000001",
            "check_id": "s3_bucket_level_public_access_block",
            "judgment": "failed",
        }])
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            evidence = connection.execute(
                "SELECT evidence_version_id FROM testing.test_run_evidence WHERE test_run_id = %s",
                ("150001000001",),
            ).fetchone()
        self.assertEqual(evidence["evidence_version_id"], self.evidence_version_id)

    def test_digest_rejection_commits_a_safe_rejected_import_record(self) -> None:
        self.source = source_document(finding_id="test-secret-finding-must-not-leak")
        response = self.post_import()

        self.assertEqual((response.status_code, response.mimetype, response.get_json()["code"]), (422, "application/problem+json", "EVIDENCE_DIGEST_MISMATCH"))
        self.assertNotIn("test-secret-finding-must-not-leak", response.get_data(as_text=True))
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            rejected = connection.execute(
                "SELECT validation_error_code FROM prowler.imports WHERE status = 'rejected' ORDER BY imported_at DESC LIMIT 1"
            ).fetchone()
        self.assertEqual(rejected["validation_error_code"], "EVIDENCE_DIGEST_MISMATCH")

    def test_instance_outside_callers_write_grant_is_hidden(self) -> None:
        response = self.post_import(self.other_instance_control_id)

        self.assertEqual((response.status_code, response.get_json()["code"]), (404, "INSTANCE_CONTROL_NOT_FOUND"))

    def test_idempotent_retry_returns_the_original_receipt_without_new_test_runs(self) -> None:
        key = str(uuid.uuid4())
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            before = connection.execute("SELECT count(*) AS count FROM testing.test_runs").fetchone()["count"]

        first = self.post_import(idempotency_key=key)
        second = self.post_import(idempotency_key=key)

        self.assertEqual((first.status_code, second.status_code), (201, 201))
        self.assertEqual(first.get_json(), second.get_json())
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            after = connection.execute("SELECT count(*) AS count FROM testing.test_runs").fetchone()["count"]
        self.assertEqual(after, before + 1)

        conflict = self.post_import(
            idempotency_key=key,
            mapped_check_ids=["s3_bucket_default_encryption"],
        )
        self.assertEqual((conflict.status_code, conflict.get_json()["code"]), (409, "IDEMPOTENCY_KEY_REUSED"))

    def test_unallowed_prowler_check_is_rejected_before_storage_access(self) -> None:
        response = self.post_import(mapped_check_ids=["not-an-information-protection-check"])

        self.assertEqual((response.status_code, response.get_json()["code"]), (422, "PROWLER_IMPORT_CHECK_NOT_ALLOWED"))

    def test_snapshot_evidence_link_does_not_authorize_a_newer_version(self) -> None:
        snapshot_asset_id = "119998000002"
        linked_version_id = "129998000002"
        newer_version_id = "129998000003"
        digest = "sha256:" + sha256(self.payload).hexdigest()
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            connection.execute(
                """INSERT INTO evidence.evidence_assets
                   (id,asset_key,owner_instance_id,owner_id,title,media_type,source_type,classification,status)
                   VALUES (%s,'TEST-ONLY-PROWLER-SNAPSHOT',%s,%s,'TEST ONLY · Prowler snapshot','application/json','manual_upload','internal','active')""",
                (snapshot_asset_id, self.instance_id, self.actor_id),
            )
            for version_id, version_no in ((linked_version_id, 1), (newer_version_id, 2)):
                connection.execute(
                    """INSERT INTO evidence.evidence_versions
                       (id,evidence_asset_id,version_no,storage_reference,sha256,content_status,submitted_by,metadata)
                       VALUES (%s,%s,%s,%s,%s,'available',%s,%s)""",
                    (
                        version_id,
                        snapshot_asset_id,
                        version_no,
                        f"test-only/prowler-snapshot-v{version_no}.json",
                        digest,
                        self.actor_id,
                        Jsonb({"storage_version_id": f"test-snapshot-version-{version_no}"}),
                    ),
                )
            connection.execute(
                """INSERT INTO evidence.control_evidence_links
                   (id,instance_control_id,evidence_asset_id,link_mode,snapshot_version_id,purpose,linked_by)
                   VALUES ('149998000002',%s,%s,'snapshot',%s,'source',%s)""",
                (self.instance_control_id, snapshot_asset_id, linked_version_id, self.actor_id),
            )

        response = self.post_import(evidence_version_id=newer_version_id)

        self.assertEqual((response.status_code, response.get_json()["code"]), (404, "EVIDENCE_VERSION_NOT_FOUND"))


if __name__ == "__main__":
    unittest.main()
