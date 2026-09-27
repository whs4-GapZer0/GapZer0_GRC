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
MIGRATIONS = Path(__file__).resolve().parents[2] / "database/migrations"

@unittest.skipUnless(ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable PostgreSQL tests")
class PostgresCatalogTest(unittest.TestCase):
    def setUp(self):
        self.database_name = "gapzero_catalog_test_" + uuid.uuid4().hex
        with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.database_name)))
        self.addCleanup(self.drop_database)
        self.dsn = make_conninfo(ADMIN_DSN, dbname=self.database_name)
        with psycopg.connect(self.dsn) as db:
            for path in sorted(MIGRATIONS.glob("000*.sql")):
                db.execute(path.read_text(encoding="utf-8"))
            db.execute("""INSERT INTO iam.users(id,email,display_name) VALUES ('010000000001','test@example.com','Owner');
                INSERT INTO grc.instances(id,instance_type,name) VALUES
                ('030000000001','organization','Allowed'),('030000000002','service','Hidden');
                INSERT INTO grc.instance_controls(id,instance_id,common_control_id,frequency,owner_id) VALUES
                ('090000000001','030000000001','080000000001','monthly','010000000001'),
                ('090000000002','030000000001','080000000002','monthly',NULL),
                ('090000000003','030000000002','080000000001','monthly',NULL);
                INSERT INTO catalog.framework_releases(id,framework_id,version,content_digest,status)
                VALUES ('050000000002','040000000001','0.2',repeat('a',64),'draft')""")
        self.access = CatalogAccess('verified-organization', ('030000000001',))
        self.reader = PostgresFrameworkReader(lambda: psycopg.connect(self.dsn))
        self.client = signed_in_client(catalog_test_app(config={
            'FRAMEWORK_READER':self.reader, 'CATALOG_AUTHENTICATE': lambda:self.access}))
        self.base = '/api/v1/framework-releases/050000000001'

    def drop_database(self):
        with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(self.database_name)))

    def test_seed_list_release_and_detail_validate_contract(self):
        listing = self.client.get('/api/v1/frameworks')
        self.assertEqual(listing.status_code,200)
        validate_schema(listing.json,'FrameworkPage')
        self.assertEqual(listing.json['data'][0]['latest_release_id'],'050000000001')
        release = self.client.get(self.base)
        self.assertEqual(release.status_code,200)
        validate_schema(release.json,'FrameworkRelease')
        self.assertEqual(release.json['common_control_count'],121)
        self.assertIsNone(release.json['effective_at'])
        detail = self.client.get(self.base+'/080000000001')
        self.assertEqual(detail.status_code,200)
        validate_schema(detail.json,'CommonControl')
        self.assertEqual(detail.json['instance_control_count'],1)
        self.assertEqual(detail.json['framework_release_id'],'050000000001')

    def test_scoped_rows_filters_owner_null_and_empty_access(self):
        path=self.base+'/080000000001/instance-controls'
        response=self.client.get(path)
        self.assertEqual(response.status_code,200)
        validate_schema(response.json,'CommonInstanceControlPage')
        self.assertEqual([r['instance_control_id'] for r in response.json['data']],['090000000001'])
        self.assertEqual(response.json['data'][0]['latest_judgment'],'untested')
        self.assertEqual(response.json['data'][0]['evidence_link_count'],0)
        self.assertEqual(self.client.get(path+'?status=operating').json['data'],[])
        self.assertEqual(len(self.client.get(path+'?owner_id=010000000001').json['data']),1)
        other=self.client.get(self.base+'/080000000002/instance-controls')
        self.assertIsNone(other.json['data'][0]['owner'])
        validate_schema(other.json,'CommonInstanceControlPage')
        self.access=CatalogAccess('verified-organization',())
        self.assertEqual(self.client.get(path).json['data'],[])
        self.assertEqual(self.client.get(self.base+'/080000000001').json['instance_control_count'],0)

    def test_missing_unpublished_and_wrong_release(self):
        for path in ['/050000000002','/050000000002/080000000001','/050000000001/080000999999',
                     '/050000000001/080000999999/instance-controls']:
            self.assertEqual(self.client.get('/api/v1/framework-releases'+path).status_code,404)
        with psycopg.connect(self.dsn) as db:
            db.execute("UPDATE catalog.framework_releases SET status='archived' WHERE id='050000000002'")
        self.assertEqual(self.client.get('/api/v1/framework-releases/050000000002/080000000001').status_code,404)

    def test_pagination_and_cursor_filter_binding(self):
        self.access=CatalogAccess('verified-organization',('030000000001','030000000002'))
        path=self.base+'/080000000001/instance-controls'
        first=self.client.get(path+'?limit=1').json
        token=first['page']['next_cursor']
        self.assertIsNotNone(token)
        second=self.client.get(path,query_string={'limit':1,'cursor':token}).json
        self.assertEqual(second['data'][0]['instance_control_id'],'090000000003')
        self.assertIsNone(second['page']['next_cursor'])
        self.assertEqual(self.client.get(path,query_string={'cursor':token,'status':'operating'}).status_code,400)
        for query in ['limit=0','limit=101','limit=1&limit=2','cursor=bad','status=bad','owner_id=']:
            self.assertEqual(self.client.get(path+'?'+query).status_code,400)

    def test_read_only_and_sanitized_failure(self):
        with self.reader._snapshot() as cursor:
            cursor.execute('SHOW transaction_read_only')
            self.assertEqual(cursor.fetchone()['transaction_read_only'],'on')
        with self.assertRaises(CatalogUnavailable):
            with self.reader._snapshot() as cursor:
                cursor.execute('DELETE FROM catalog.frameworks')
        with psycopg.connect(self.dsn) as db:
            db.execute('ALTER TABLE catalog.frameworks RENAME TO private_table_name')
        response=self.client.get('/api/v1/frameworks')
        self.assertEqual(response.status_code,503)
        self.assertNotIn('private_table_name',response.get_data(as_text=True))

    def test_judgment_and_active_link_counts_follow_database(self):
        with psycopg.connect(self.dsn) as db:
            db.execute("""INSERT INTO evidence.evidence_assets
                (id,asset_key,owner_instance_id,title,source_type,classification)
                VALUES ('100000000001','test','030000000001','Test','manual_upload','internal');
                INSERT INTO evidence.control_evidence_links
                (id,instance_control_id,evidence_asset_id,link_mode)
                VALUES ('120000000001','090000000001','100000000001','rolling');
                INSERT INTO testing.test_definitions(id,common_control_id,title)
                VALUES ('150000000001','080000000001','Test');
                INSERT INTO testing.test_definition_revisions
                (test_definition_id,revision_no,description,method,pass_criteria)
                VALUES ('150000000001',1,'Test','manual','Pass');
                INSERT INTO testing.test_runs(id,instance_control_id,test_definition_revision_id,status,completed_at)
                SELECT '160000000001','090000000001',id,'failed',now()
                FROM testing.test_definition_revisions WHERE test_definition_id='150000000001'""")
        path = self.base+'/080000000001/instance-controls'
        row = self.client.get(path+'?status=issue_open').json['data'][0]
        self.assertEqual(row['latest_judgment'], 'failed')
        self.assertEqual(row['evidence_link_count'], 1)
        with psycopg.connect(self.dsn) as db:
            db.execute("UPDATE evidence.control_evidence_links SET unlinked_at=now(),unlinked_by='010000000001'")
            db.execute("INSERT INTO iam.users(id,email,display_name) VALUES ('external-user','external@example.com','External')")
            db.execute("UPDATE grc.instance_controls SET owner_id='external-user' WHERE id='090000000001'")
        self.assertEqual(self.client.get(path).json['data'][0]['evidence_link_count'], 0)
        response = self.client.get(path+'?owner_id=external-user')
        validate_schema(response.json, 'CommonInstanceControlPage')
        self.assertEqual(response.json['data'][0]['owner']['id'], 'external-user')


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
