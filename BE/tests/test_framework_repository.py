"""Real PostgreSQL integration tests using temporary databases, never RDS.

Set FRAMEWORK_TEST_ADMIN_DSN to a disposable PostgreSQL server with CREATEDB.
Every test creates its own random database, then drops only that database.
"""

import os
from pathlib import Path
import unittest
import uuid
from unittest.mock import patch

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app import create_app
from framework_api import CatalogAccess, CatalogUnavailable
from framework_repository import PostgresFrameworkReader
from test_framework_api import validate_schema, catalog_test_app, signed_in_client


ADMIN_DSN = os.environ.get("FRAMEWORK_TEST_ADMIN_DSN")
DDL = Path(__file__).resolve().parents[1] / "sql/framework_reader_contract.sql"


@unittest.skipUnless(ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable PostgreSQL tests")
class PostgresCatalogTest(unittest.TestCase):
    def setUp(self):
        self.database_name = "gapzero_catalog_test_" + uuid.uuid4().hex
        with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.database_name)))
        self.addCleanup(self.drop_database)
        self.dsn = make_conninfo(ADMIN_DSN, dbname=self.database_name)
        with psycopg.connect(self.dsn) as db:
            db.execute(DDL.read_text(encoding="utf-8"))
            for org, framework_id in (("a", "040001000001"), ("b", "040002000001")):
                db.execute("""INSERT INTO catalog.frameworks
                    (id, organization_id, framework_key, title, authority,
                     created_at, created_by, updated_at, updated_by, record_version)
                    VALUES (%s,%s,'gapzero','GapZer0','GapZer0',now(),'010001000001',now(),'010001000001',1)
                """, (framework_id, org))
            for rid, fid, org, version, status, day in (
                ("050001000001", "040001000001", "a", "0.1", "superseded", "2026-09-20"),
                ("050001000002", "040001000001", "a", "0.2", "published", "2026-09-21"),
                ("050001000003", "040001000001", "a", "0.3", "published", "2026-09-21"),
                ("050001000004", "040001000001", "a", "0.4", "draft", "2026-09-22"),
                ("050001000005", "040001000001", "a", "0.5", "review", "2026-09-23"),
                ("050001000006", "040001000001", "a", "0.6", "archived", "2026-09-24"),
                ("050002000001", "040002000001", "b", "0.1", "published", "2026-09-20"),
            ):
                db.execute("""INSERT INTO catalog.framework_releases
                    (id, organization_id, framework_id, version, source_uri, source_published_at,
                     effective_at, content_digest, status, created_at, created_by, updated_at, updated_by, record_version)
                    VALUES (%s,%s,%s,%s,'https://example.org/test-only.xlsx',%s,%s,%s,%s,
                            now(),'010001000001',now(),'010001000001',1)
                """, (rid, org, fid, version, day, day, "sha256:" + "a" * 64, status))
            db.execute("INSERT INTO catalog.common_controls VALUES ('080001000001','a','GOV-C-01')")
            for revision, rid, title in (("old", "050001000001", "기존 통제"), ("new", "050001000003", "개정 통제")):
                db.execute("""INSERT INTO catalog.common_control_revisions VALUES
                    (%s,'a',%s,'080001000001','common',%s,'운영 문장','Governance','CEO')
                """, (revision, rid, title))
            db.execute("""INSERT INTO catalog.requirements VALUES
                ('q1','a','ISMS-P','1.1.1'), ('q2','a','ISMS-P','1.1.1'),
                ('q3','a','NIST-CSF','GV.OV-01')""")
            db.execute("""INSERT INTO catalog.control_requirement_mappings VALUES
                ('a','old','q1'), ('a','old','q2'), ('a','old','q3')""")
            db.execute("""INSERT INTO grc.instance_controls VALUES
                ('090001000001','a','030001000001','old'),
                ('090001000002','a','030001000002','old'),
                ('090001000003','a','030001000001','new')""")
        self.access = CatalogAccess("a", ("030001000001",))
        self.reader = PostgresFrameworkReader(lambda: psycopg.connect(self.dsn))
        self.client = signed_in_client(catalog_test_app(config={
            "TESTING": True, "FRAMEWORK_READER": self.reader,
            "CATALOG_AUTHENTICATE": lambda: self.access,
        }))

    def drop_database(self):
        with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(self.database_name)))

    def test_framework_api_filters_tenants_and_unpublished_releases_and_orders_ties(self):
        response = self.client.get("/api/v1/frameworks")
        self.assertEqual(response.status_code, 200)
        validate_schema(response.json, "FrameworkPage")
        self.assertEqual(len(response.json["data"]), 1)
        item = response.json["data"][0]
        self.assertEqual(item["latest_release_id"], "050001000003")
        self.assertEqual([r["id"] for r in item["releases"]], [
            "050001000006", "050001000003", "050001000002", "050001000001"])

    def test_release_api_uses_historical_revision_deduplicates_maps_and_scopes_counts(self):
        response = self.client.get("/api/v1/framework-releases/050001000001")
        self.assertEqual(response.status_code, 200)
        validate_schema(response.json, "FrameworkRelease")
        item = response.json["common_controls"][0]
        self.assertEqual(item["title"], "기존 통제")
        self.assertEqual(item["mapped_isms_p_items"], ["1.1.1"])
        self.assertEqual(item["mapped_csf_items"], ["GV.OV-01"])
        self.assertEqual(item["instance_control_count"], 1)
        self.assertEqual(response.json["common_control_count"], 1)
        newer = self.reader.get_release(self.access, "050001000003")["common_controls"][0]
        self.assertEqual(newer["title"], "개정 통제")
        self.assertEqual(newer["mapped_isms_p_items"], [])

    def test_empty_authorized_instances_never_means_all(self):
        result = self.reader.get_release(CatalogAccess("a", ()), "050001000001")
        self.assertEqual(result["common_controls"][0]["instance_control_count"], 0)

    def test_other_tenant_missing_and_unpublished_are_not_found(self):
        for rid in ("050002000001", "050001999999", "050001000004", "050001000005"):
            with self.subTest(rid=rid):
                self.assertEqual(self.client.get("/api/v1/framework-releases/" + rid).status_code, 404)

    def test_empty_catalog_is_a_valid_release(self):
        response = self.client.get("/api/v1/framework-releases/050001000002")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["common_controls"], [])
        self.assertEqual(response.json["common_control_count"], 0)

    def test_keyset_pagination_real_database(self):
        with psycopg.connect(self.dsn) as db:
            db.execute("""INSERT INTO catalog.frameworks SELECT
                '040001000002',organization_id,'second',title,authority,source_license_note,
                created_at,created_by,updated_at,updated_by,record_version
                FROM catalog.frameworks WHERE id='040001000001'""")
        first = self.client.get("/api/v1/frameworks?limit=1").json
        self.assertIsNotNone(first["page"]["next_cursor"])
        second = self.client.get("/api/v1/frameworks", query_string={
            "limit": 1, "cursor": first["page"]["next_cursor"]}).json
        self.assertEqual(second["data"][0]["id"], "040001000002")
        self.assertIsNone(second["data"][0]["latest_release_id"])
        self.assertIsNone(second["page"]["next_cursor"])

    def test_parameters_do_not_interpolate_sql(self):
        self.assertEqual(self.reader.list_frameworks(
            CatalogAccess("a' OR TRUE --", ()), after=None, limit=10), [])
        self.assertIsNone(self.reader.get_release(self.access, "' OR TRUE --"))

    def test_transaction_is_read_only_repeatable_read_and_connections_close(self):
        opened = []
        def factory():
            connection = psycopg.connect(self.dsn)
            opened.append(connection)
            return connection
        reader = PostgresFrameworkReader(factory)
        with reader._snapshot() as cursor:
            cursor.execute("SHOW transaction_read_only")
            self.assertEqual(cursor.fetchone()["transaction_read_only"], "on")
            cursor.execute("SHOW transaction_isolation")
            self.assertEqual(cursor.fetchone()["transaction_isolation"], "repeatable read")
        self.assertTrue(opened[0].closed)
        with self.assertRaises(CatalogUnavailable):
            with reader._snapshot() as cursor:
                cursor.execute("DELETE FROM catalog.frameworks")
        self.assertTrue(opened[1].closed)

    def test_schema_mismatch_returns_503_without_internal_details(self):
        with psycopg.connect(self.dsn) as db:
            db.execute("ALTER TABLE catalog.frameworks RENAME TO private_table_name")
        response = self.client.get("/api/v1/frameworks")
        self.assertEqual(response.status_code, 503)
        for private_detail in ("private_table_name", "SELECT", "UndefinedTable", "password"):
            self.assertNotIn(private_detail, response.get_data(as_text=True))


class RepositoryConfigurationTest(unittest.TestCase):
    def test_app_registers_postgres_reader_without_connecting_at_import(self):
        self.assertIsInstance(create_app().config["FRAMEWORK_READER"], PostgresFrameworkReader)

    def test_connection_failure_is_sanitized(self):
        with patch("framework_repository.application_connection", side_effect=RuntimeError("private")) as connection:
            reader = PostgresFrameworkReader(connection)
            with self.assertRaises(CatalogUnavailable) as caught:
                reader.list_frameworks(CatalogAccess("a", ()), after=None, limit=1)
            self.assertNotIn("private", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
