"""Use the actual migration chain, never an alternate reference schema.
FRAMEWORK_TEST_ADMIN_DSN must target a disposable local PostgreSQL with CREATEDB.
"""
import os
from pathlib import Path
import unittest
import uuid
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo,conninfo_to_dict
from app import create_app
from auth import AuthenticatedActor
from domain_store import Store
from framework_api import CatalogAccess,CatalogUnavailable
from framework_repository import PostgresFrameworkReader
from test_app import FakeAuthenticator
from test_framework_api import validate_schema

ADMIN_DSN=os.environ.get("FRAMEWORK_TEST_ADMIN_DSN")
ROOT=Path(__file__).resolve().parents[2]
ACTOR="010001000001"

@unittest.skipUnless(ADMIN_DSN,"Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class PostgresCatalogTest(unittest.TestCase):
    def setUp(self):
        if conninfo_to_dict(ADMIN_DSN).get("host") not in ("127.0.0.1","localhost","::1"):
            self.skipTest("These tests only create databases on loopback")
        self.name="gapzero_test_"+uuid.uuid4().hex
        with psycopg.connect(ADMIN_DSN,autocommit=True) as db:
            db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.name)))
        self.addCleanup(self.drop_database)
        self.dsn=make_conninfo(ADMIN_DSN,dbname=self.name)
        self.factory=lambda:psycopg.connect(self.dsn)
        with self.factory() as db:
            for file in sorted((ROOT/"database/migrations").glob("*.sql")):
                db.execute(file.read_text(encoding="utf-8"))
            db.execute("INSERT INTO iam.users(id,email,display_name) VALUES (%s,'admin@example.test','Admin')",(ACTOR,))
            db.execute("INSERT INTO iam.roles(id,role_key,display_name) VALUES ('admin','tenant_admin','Admin'),('owner','control_owner','Owner'),('reader','reader','Reader')")
            db.execute("INSERT INTO iam.global_role_assignments(user_id,role_id) VALUES (%s,'admin')",(ACTOR,))
        patcher=patch("framework_repository.application_connection",self.factory)
        patcher.start();self.addCleanup(patcher.stop)
        self.reader=PostgresFrameworkReader(self.factory)
        self.app=create_app(config={"TESTING":True,"SESSION_SECRET":"test-only","AUTH_ALLOWED_EMAIL_DOMAINS":"example.test",
            "AUTH_EXPECTED_ORIGIN":"https://gapzero.test","DOMAIN_STORE":Store(connection_factory=self.factory),"FRAMEWORK_READER":self.reader},authenticator=FakeAuthenticator())
        self.client=self.app.test_client()
        with self.client.session_transaction() as session:
            session["actor"]=AuthenticatedActor("test","admin@example.test","Admin").as_session_value()

    def drop_database(self):
        with psycopg.connect(ADMIN_DSN,autocommit=True) as db:
            db.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(self.name)))

    def post(self,path,data,key=None):
        return self.client.post("/api/v1"+path,json=data,headers={"Origin":"https://gapzero.test","Idempotency-Key":key or str(uuid.uuid4())})

    def instance(self):
        r=self.post("/instances",{"name":"Integration scope","type":"legal_entity","owner_id":ACTOR})
        self.assertEqual(r.status_code,201,r.json)
        validate_schema(r.json,"Instance")
        return r.json

    def failure(self,instance):
        with self.factory() as db:
            ic=db.execute("SELECT id FROM grc.instance_controls WHERE instance_id=%s ORDER BY id LIMIT 1",(instance["id"],)).fetchone()[0]
            db.execute("INSERT INTO testing.test_definitions(id,common_control_id,title) SELECT '100000000001',common_control_id,'Test' FROM grc.instance_controls WHERE id=%s ON CONFLICT DO NOTHING",(ic,))
            revision=db.execute("INSERT INTO testing.test_definition_revisions(test_definition_id,revision_no,description,method,pass_criteria) VALUES ('100000000001',1,'Test','manual','pass') RETURNING id").fetchone()[0]
            db.execute("INSERT INTO testing.test_runs(id,instance_control_id,test_definition_revision_id,executed_by,status,completed_at) VALUES ('200000000001',%s,%s,%s,'failed',now())",(ic,revision,ACTOR))
        alerts=self.client.get('/api/v1/instance-controls/'+ic+'/verification-alerts')
        self.assertEqual(alerts.status_code,200,alerts.json)
        validate_schema(alerts.json,"PageVerificationAlert")
        return ic,alerts.json['data'][0]['id']

    def test_catalog_and_workflow_share_canonical_instances(self):
        instance=self.instance()
        listing=self.client.get('/api/v1/frameworks')
        self.assertEqual(listing.status_code,200,listing.json)
        validate_schema(listing.json,'FrameworkPage')
        rid=listing.json['data'][0]['latest_release_id']
        release=self.client.get('/api/v1/framework-releases/'+rid)
        self.assertEqual(release.status_code,200,release.json)
        validate_schema(release.json,'FrameworkRelease')
        self.assertEqual(release.json['common_control_count'],121)
        self.assertEqual(sum(c['instance_control_count'] for c in release.json['common_controls']),121)
        summary=self.client.get('/api/v1/instances/'+instance['id']+'/control-summary')
        self.assertEqual(summary.status_code,200,summary.json)
        self.assertEqual(summary.json['compliance']['untested'],121)

    def test_failure_issue_exception_conversion_and_idempotency(self):
        instance=self.instance();ic,alert=self.failure(instance)
        body=dict(instance_control_id=ic,alert_id=alert)
        key=str(uuid.uuid4());issue=self.post('/issues',body,key)
        self.assertEqual(issue.status_code,201,issue.json);validate_schema(issue.json,'Issue')
        self.assertEqual(self.post('/issues',body,key).json,issue.json)
        at=datetime.now(timezone.utc)
        ex=self.post('/exceptions',{**body,'existing_issue_id':issue.json['id'],'exception_type':'risk_acceptance','risk_rationale':'Review','compensating_controls':'Monitor','review_at':(at+timedelta(days=2)).isoformat(),'expiry_at':(at+timedelta(days=5)).isoformat()})
        self.assertEqual(ex.status_code,201,ex.json);validate_schema(ex.json,'Exception')
        with self.factory() as db:
            self.assertEqual(db.execute('SELECT status FROM workflow.exceptions WHERE id=%s',(ex.json['id'],)).fetchone()[0],'pending_approval')
        resumed=self.post('/issues',{**body,'existing_issue_id':issue.json['id']})
        self.assertEqual(resumed.status_code,201,resumed.json)
        self.assertEqual(self.client.get('/api/v1/exceptions').json['data'][0]['status'],'closed')
        timeline=self.client.get('/api/v1/instance-controls/'+ic+'/timeline')
        validate_schema(timeline.json,'TimelineEventPage')
        self.assertGreaterEqual(len(timeline.json['data']),4)

    def test_permissions_are_live_and_scoped(self):
        a=self.instance();b=self.instance();ic,alert=self.failure(b)
        with self.factory() as db:
            db.execute('DELETE FROM iam.global_role_assignments WHERE user_id=%s',(ACTOR,))
            db.execute("INSERT INTO iam.instance_role_assignments(instance_id,user_id,role_id) VALUES (%s,%s,'owner'),(%s,%s,'reader')",(a['id'],ACTOR,b['id'],ACTOR))
        self.assertEqual(self.post('/issues',dict(instance_control_id=ic,alert_id=alert)).status_code,403)
        self.assertEqual(self.post('/instances',dict(name='Denied',type='service',owner_id=ACTOR)).status_code,403)
        with self.factory() as db:
            db.execute('DELETE FROM iam.instance_role_assignments WHERE user_id=%s',(ACTOR,))
        self.assertEqual(self.client.get('/api/v1/instances').json['data'],[])
        self.assertEqual(self.client.get('/api/v1/instances/'+a['id']).status_code,404)
        with self.factory() as db:
            db.execute("UPDATE iam.users SET status='inactive' WHERE id=%s",(ACTOR,))
        self.assertEqual(self.client.get('/api/v1/frameworks').status_code,403)

    def test_historical_release_and_scope_counts(self):
        self.instance()
        access=CatalogAccess('workspace',())
        result=self.reader.get_release(access,'050000000001')
        self.assertEqual(sum(c['instance_control_count'] for c in result['common_controls']),0)
        with self.factory() as db:
            db.execute("UPDATE catalog.framework_releases SET status='superseded' WHERE id='050000000001'")
            db.execute("INSERT INTO catalog.framework_releases(id,framework_id,version,content_digest,status) VALUES ('050000000002','040000000001','0.2',%s,'published')",('a'*64,))
        old=self.reader.get_release(access,'050000000001')
        new=self.reader.get_release(access,'050000000002')
        self.assertEqual(old['common_control_count'],121);self.assertEqual(new['common_control_count'],0)
        self.assertIsNone(self.reader.get_release(CatalogAccess('other',()),'050000000001'))

    def test_legacy_nullable_records_remain_readable(self):
        scope=self.instance()
        with self.factory() as db:
            ic=db.execute('SELECT id FROM grc.instance_controls WHERE instance_id=%s LIMIT 1',(scope['id'],)).fetchone()[0]
            db.execute("INSERT INTO workflow.issues(id,instance_control_id,title,status) VALUES ('400000000099',%s,'Legacy','open')",(ic,))
            db.execute("INSERT INTO workflow.exceptions(id,instance_control_id,rationale,status) VALUES ('500000000099',%s,'Legacy expired','expired')",(ic,))
        issues=self.client.get('/api/v1/issues')
        validate_schema(issues.json,'IssuePage')
        exceptions=self.client.get('/api/v1/exceptions')
        validate_schema(exceptions.json,'ExceptionPage')
        self.assertEqual(exceptions.json['data'][0]['status'],'expired')
        self.assertIsNone(exceptions.json['data'][0]['expiry_at'])

    def test_transaction_read_only_and_sanitized_schema_error(self):
        with self.assertRaises(CatalogUnavailable):
            with self.reader._snapshot() as cursor:
                cursor.execute('DELETE FROM catalog.frameworks')
        with self.factory() as db:
            db.execute('ALTER TABLE catalog.frameworks RENAME COLUMN authority TO hidden_column')
        r=self.client.get('/api/v1/frameworks')
        self.assertEqual(r.status_code,503)
        self.assertNotIn('hidden_column',r.get_data(as_text=True))

class RepositoryConfigurationTest(unittest.TestCase):
    def test_app_registers_postgres_reader_without_connecting_at_import(self):
        self.assertIsInstance(create_app().config['FRAMEWORK_READER'],PostgresFrameworkReader)
    def test_connection_failure_is_sanitized(self):
        with patch('framework_repository.application_connection',side_effect=RuntimeError('private')) as connection:
            with self.assertRaises(CatalogUnavailable):
                PostgresFrameworkReader(connection).list_frameworks(CatalogAccess('workspace',()),after=None,limit=1)
