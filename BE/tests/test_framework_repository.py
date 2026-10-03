"""Use the actual migration chain, never an alternate reference schema.
FRAMEWORK_TEST_ADMIN_DSN must target a disposable local PostgreSQL with CREATEDB.
"""
import os
from pathlib import Path
import unittest
import uuid
from datetime import datetime,timedelta,timezone
from unittest.mock import Mock, patch
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo,conninfo_to_dict
from psycopg.rows import dict_row
from app import create_app
from auth import AuthenticatedActor
from domain_store import Store
from framework_api import CatalogAccess,CatalogUnavailable
from framework_repository import PostgresFrameworkReader
from gapzero.auth import Caller
from gapzero.errors import ApiProblem
from gapzero.retests.service import (
    complete_automated,
    list_automated_for_issue,
    list_for_issue,
    record as record_retest,
    request_automated,
    retest_context,
    run_pending_automated_retests,
)
from test_app import FakeAuthenticator
from test_framework_api import validate_schema, catalog_test_app, signed_in_client

ADMIN_DSN=os.environ.get("FRAMEWORK_TEST_ADMIN_DSN")
ROOT=Path(__file__).resolve().parents[2]
ACTOR="010001000001"
REVIEWER="010000000002"
MIGRATIONS = ROOT / "database/migrations"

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
            db.execute("INSERT INTO iam.users(id,email,display_name) VALUES (%s,'reviewer@example.test','Reviewer')",(REVIEWER,))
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
            # The fixture owns definition 100000000001, so pick a control that has no
            # published active definition (migrations 0019/0024 publish some).
            ic=db.execute("""SELECT ic.id FROM grc.instance_controls ic WHERE ic.instance_id=%s
                AND NOT EXISTS (SELECT 1 FROM testing.test_definitions d WHERE d.common_control_id=ic.common_control_id AND d.status='active')
                ORDER BY ic.id LIMIT 1""",(instance["id"],)).fetchone()[0]
            db.execute("INSERT INTO testing.test_definitions(id,common_control_id,title) SELECT '100000000001',common_control_id,'Test' FROM grc.instance_controls WHERE id=%s ON CONFLICT DO NOTHING",(ic,))
            revision=db.execute("INSERT INTO testing.test_definition_revisions(test_definition_id,revision_no,description,method,pass_criteria) VALUES ('100000000001',1,'Test','manual','pass') RETURNING id").fetchone()[0]
            db.execute("INSERT INTO testing.test_runs(id,instance_control_id,test_definition_revision_id,executed_by,status,completed_at) VALUES ('200000000001',%s,%s,%s,'failed',now())",(ic,revision,ACTOR))
            db.execute("""
                INSERT INTO evidence.evidence_assets
                    (id,asset_key,owner_instance_id,owner_id,title,source_type,classification)
                VALUES ('110000000000','RETEST-FIXTURE',%s,%s,'재시험 증적','manual_upload','internal')
            """,(instance['id'],ACTOR))
            db.execute("""
                INSERT INTO evidence.evidence_versions
                    (id,evidence_asset_id,version_no,storage_reference,content_status,submitted_by)
                VALUES ('120000000000','110000000000',1,'test/retest-fixture','available',%s)
            """,(ACTOR,))
            db.execute("""
                INSERT INTO evidence.evidence_version_reviews(evidence_version_id,reviewer_id,decision)
                VALUES ('120000000000',%s,'accepted')
            """,(REVIEWER,))
            db.execute("""
                INSERT INTO evidence.control_evidence_links
                    (id,instance_control_id,evidence_asset_id,link_mode,purpose,linked_by)
                VALUES ('140000000000',%s,'110000000000','rolling','supporting',%s)
            """,(ic,ACTOR))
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
        # A legal entity is provisioned only with the 74 controls mapped to its type.
        self.assertEqual(sum(c['instance_control_count'] for c in release.json['common_controls']),74)
        summary=self.client.get('/api/v1/instances/'+instance['id']+'/control-summary')
        self.assertEqual(summary.status_code,200,summary.json)
        self.assertEqual(summary.json['compliance']['untested'],74)
        first=self.client.get('/api/v1/instances/'+instance['id']+'/instance-controls?limit=50')
        self.assertEqual(first.status_code,200,first.json)
        self.assertEqual(len(first.json['data']),50)
        self.assertEqual(first.json['page']['total_estimate'],74)
        second=self.client.get('/api/v1/instances/'+instance['id']+'/instance-controls?limit=50&cursor='+first.json['page']['next_cursor'])
        self.assertEqual(second.status_code,200,second.json)
        self.assertEqual(len(second.json['data']),24)
        self.assertIsNone(second.json['page']['next_cursor'])

    def test_instance_register_preserves_catalog_control_order(self):
        """The operational register follows the published GOV-first catalog order."""

        instance_id = '039999999999'
        expected = ['GOV-C-01', 'GOV-C-02', 'APP-E-01']
        with self.factory() as db:
            db.execute("""INSERT INTO grc.instances
                (id,instance_type,name,owner_id,provisioned_count,created_by)
                VALUES (%s,'system','Catalog order test',%s,3,%s)""", (instance_id, ACTOR, ACTOR))
            for control_key, instance_control_id in zip(expected, ['099999999903', '099999999901', '099999999902']):
                db.execute("""INSERT INTO grc.instance_controls
                    (id,instance_id,common_control_id,owner_id,frequency)
                    SELECT %s,%s,id,%s,'ad_hoc' FROM catalog.common_controls WHERE control_key=%s""",
                           (instance_control_id, instance_id, ACTOR, control_key))

        control_keys, cursor = [], None
        for _ in expected:
            page = self.client.get('/api/v1/instances/' + instance_id + '/instance-controls',
                                   query_string={'limit': 1, **({'cursor': cursor} if cursor else {})})
            self.assertEqual(page.status_code, 200, page.json)
            control_keys.extend(row['common_control']['control_key'] for row in page.json['data'])
            cursor = page.json['page']['next_cursor']

        self.assertEqual(control_keys, expected)
        self.assertIsNone(cursor)

    def test_verification_plan_keeps_catalog_names_and_uses_notion_collection_modes(self):
        plan = ROOT / "database" / "seeds" / "retest_template_plan.sql"
        with self.factory() as db:
            db.execute(plan.read_text(encoding="utf-8"))
            configured = db.execute("""
                SELECT control.control_key, control.title, definition.title, revision.collection_mode, revision.manual_checklist
                FROM testing.test_definitions AS definition
                JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
                JOIN testing.test_definition_revisions AS revision
                  ON revision.test_definition_id = definition.id AND revision.revision_no = 1
                WHERE definition.status = 'active'
                ORDER BY control.control_key
            """).fetchall()
        self.assertEqual(len(configured), 121)
        by_key = {row[0]: row for row in configured}
        self.assertEqual(by_key['GOV-C-01'][2], 'GOV-C-01 · 전략 결과 검토·방향 조정')
        self.assertEqual(by_key['GOV-C-01'][3], 'manual_upload')
        self.assertEqual(by_key['IAM-C-01'][3], 'automated_collection')
        self.assertEqual(by_key['IAM-C-03'][3], 'hybrid_collection')
        self.assertEqual(
            [item['question_id'] for item in by_key['IAM-C-03'][4]],
            ['IAM-C-03-AQ-D-01', 'IAM-C-03-AQ-I-01', 'IAM-C-03-AQ-I-02', 'IAM-C-03-AQ-O-01'],
        )
        self.assertEqual(by_key['SCF-C-01'][4], [])
        self.assertEqual(by_key['AST-C-06'][3], 'hybrid_collection')
        self.assertEqual(by_key['AST-E-01'][3], 'hybrid_collection')
        self.assertEqual(by_key['CON-C-01'][3], 'hybrid_collection')
        self.assertEqual(by_key['CON-C-03'][3], 'automated_collection')
        self.assertEqual(by_key['INF-C-01'][3], 'automated_collection')
        self.assertEqual(by_key['LCM-L-08'][3], 'manual_upload')

    def test_iam_c03_lifecycle_migration_preserves_a_used_revision_and_publishes_a_hybrid_successor(self):
        """A historical Test Run must never be rewritten when IAM-C-03 changes."""

        instance_id, control_id = '039999999999', '099999999999'
        with self.factory() as db:
            db.execute(
                """INSERT INTO grc.instances
                   (id,instance_type,name,owner_id,provisioned_count,created_by)
                   VALUES (%s,'system','IAM lifecycle migration test',%s,1,%s)""",
                (instance_id, ACTOR, ACTOR),
            )
            db.execute(
                """INSERT INTO grc.instance_controls(id,instance_id,common_control_id,owner_id,frequency)
                   SELECT %s,%s,id,%s,'daily' FROM catalog.common_controls WHERE control_key='IAM-C-03'""",
                (control_id, instance_id, ACTOR),
            )
            prior = db.execute(
                """SELECT revision.id,revision.revision_no,revision.collection_mode,revision.manual_checklist
                   FROM testing.test_definitions AS definition
                   JOIN catalog.common_controls AS control ON control.id=definition.common_control_id
                   JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id=definition.id
                   WHERE definition.status='active' AND control.control_key='IAM-C-03'
                   ORDER BY revision.revision_no DESC,revision.id DESC LIMIT 1""",
            ).fetchone()
            self.assertEqual(prior[2], 'hybrid_collection')
            db.execute(
                """INSERT INTO testing.test_runs
                   (id,instance_control_id,test_definition_revision_id,executed_by,status,started_at,completed_at)
                   VALUES ('169999999999',%s,%s,%s,'passed',now(),now())""",
                (control_id, prior[0], ACTOR),
            )
            db.execute((MIGRATIONS / '0029_publish_iam_c_03_personnel_iam_lifecycle.sql').read_text(encoding='utf-8'))
            retained = db.execute(
                "SELECT collection_mode,manual_checklist FROM testing.test_definition_revisions WHERE id=%s",
                (prior[0],),
            ).fetchone()
            successor = db.execute(
                """SELECT revision.revision_no,revision.collection_mode,revision.manual_checklist
                   FROM testing.test_definitions AS definition
                   JOIN catalog.common_controls AS control ON control.id=definition.common_control_id
                   JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id=definition.id
                   WHERE definition.status='active' AND control.control_key='IAM-C-03'
                   ORDER BY revision.revision_no DESC,revision.id DESC LIMIT 1""",
            ).fetchone()

        self.assertEqual(retained, (prior[2], prior[3]))
        self.assertEqual(successor[0], prior[1] + 1)
        self.assertEqual(successor[1], 'hybrid_collection')
        self.assertEqual(successor[2], prior[3])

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

    def test_retest_record_is_immutable_and_reopens_after_failure(self):
        instance=self.instance();ic,alert=self.failure(instance)
        issue=self.post('/issues',dict(instance_control_id=ic,alert_id=alert)).json
        with self.factory() as db:
            db.row_factory = dict_row
            db.execute("UPDATE workflow.issues SET status='resolved' WHERE id=%s",(issue['id'],))
            result,replayed=record_retest(
                db, Caller(ACTOR,'Admin'), {'actor_id':ACTOR,'roles':['tester'],'instance_roles':{}}, issue['id'],
                {'test_definition_id':'100000000001','outcome':'failed',
                 'executed_at':datetime.now(timezone.utc).isoformat(),'conclusion':'재시험에서도 실패',
                 'evidence_version_ids':['120000000000']},
                str(uuid.uuid4()),
            )
            self.assertFalse(replayed)
            validate_schema(result,'Retest')
            self.assertEqual(result['outcome'],'failed')
            self.assertEqual(db.execute("SELECT status FROM workflow.issues WHERE id=%s",(issue['id'],)).fetchone()['status'],'in_progress')
            self.assertEqual(db.execute("SELECT status FROM testing.test_runs WHERE id=%s",(
                db.execute("SELECT test_run_id FROM workflow.retests WHERE id=%s",(result['id'],)).fetchone()['test_run_id'],
            )).fetchone()['status'],'failed')
            history = list_for_issue(db, {'actor_id':ACTOR,'roles':['tenant_admin'],'instance_roles':{}}, issue['id'], None, 50)
            validate_schema(history, 'PageRetest')
            self.assertEqual([item['id'] for item in history['data']], [result['id']])
            with self.assertRaises(ApiProblem) as forbidden:
                list_for_issue(db, {'roles':[],'instance_roles':{}}, issue['id'], None, 50)
            self.assertEqual(forbidden.exception.code, 'RETEST_HISTORY_FORBIDDEN')

        with self.factory() as db:
            db.row_factory = dict_row
            db.execute("UPDATE workflow.issues SET status='resolved' WHERE id=%s",(issue['id'],))
            key=str(uuid.uuid4())
            body={'test_definition_id':'100000000001','outcome':'passed',
                  'executed_at':datetime.now(timezone.utc).isoformat(),'conclusion':'재시험 통과',
                  'evidence_version_ids':['120000000000']}
            passed,replayed=record_retest(db, Caller(ACTOR,'Admin'), {'actor_id':ACTOR,'roles':['tester'],'instance_roles':{}}, issue['id'],body,key)
            replay,replayed_again=record_retest(db, Caller(ACTOR,'Admin'), {'actor_id':ACTOR,'roles':['tester'],'instance_roles':{}}, issue['id'],body,key)
            self.assertFalse(replayed)
            self.assertTrue(replayed_again)
            self.assertEqual(replay,passed)
            newest = list_for_issue(db, {'actor_id':ACTOR,'roles':['tenant_admin'],'instance_roles':{}}, issue['id'], None, 1)
            self.assertEqual([item['id'] for item in newest['data']], [passed['id']])
            self.assertIsNotNone(newest['page']['next_cursor'])
            previous = list_for_issue(db, {'actor_id':ACTOR,'roles':['tenant_admin'],'instance_roles':{}}, issue['id'], newest['page']['next_cursor'], 1)
            self.assertEqual([item['id'] for item in previous['data']], [result['id']])
            with self.assertRaises(ApiProblem) as raised:
                record_retest(db, Caller(ACTOR,'Admin'), {'actor_id':ACTOR,'roles':['tester'],'instance_roles':{}}, issue['id'],body,str(uuid.uuid4()))
            self.assertEqual(raised.exception.code, 'PASSING_RETEST_ALREADY_RECORDED')

    def test_retest_context_resolves_control_definition_and_usable_evidence(self):
        instance=self.instance();ic,alert=self.failure(instance)
        issue=self.post('/issues',dict(instance_control_id=ic,alert_id=alert)).json
        with self.factory() as db:
            db.execute("""
                INSERT INTO evidence.evidence_assets
                    (id,asset_key,owner_instance_id,owner_id,title,source_type,classification)
                VALUES ('110000000001','RETEST-EVD',%s,%s,'재시험 승인 증적','manual_upload','internal')
            """,(instance['id'],ACTOR))
            db.execute("""
                INSERT INTO evidence.evidence_versions
                    (id,evidence_asset_id,version_no,storage_reference,content_status,submitted_by)
                VALUES ('120000000001','110000000001',1,'test/retest-evidence','available',%s)
            """,(ACTOR,))
            db.execute("""
                INSERT INTO evidence.evidence_version_reviews(evidence_version_id,reviewer_id,decision)
                VALUES ('120000000001',%s,'accepted')
            """,(REVIEWER,))
            db.execute("""
                INSERT INTO evidence.control_evidence_links
                    (id,instance_control_id,evidence_asset_id,link_mode,purpose,linked_by)
                VALUES ('140000000001',%s,'110000000001','rolling','supporting',%s)
            """,(ic,ACTOR))

        with self.factory() as db:
            db.row_factory=dict_row
            context=retest_context(db,{'actor_id':ACTOR,'roles':['tenant_admin'],'instance_roles':{}},issue['id'])
            validate_schema(context,'RetestContext')
            self.assertEqual(context['control']['id'],ic)
            self.assertEqual(context['test_template']['id'],'100000000001')
            self.assertEqual(context['test_template']['collection_mode'],'manual_upload')
            self.assertIn('120000000001',[item['id'] for item in context['evidence_versions']])
            db.execute("UPDATE workflow.issues SET status='resolved' WHERE id=%s",(issue['id'],))
            with self.assertRaises(ApiProblem) as missing_evidence:
                record_retest(
                    db,Caller(ACTOR,'Admin'),{'actor_id':ACTOR,'roles':['tester'],'instance_roles':{}},issue['id'],
                    {'test_definition_id':'100000000001','outcome':'passed',
                     'executed_at':datetime.now(timezone.utc).isoformat(),'conclusion':'증적 없이 기록'},str(uuid.uuid4()),
                )
            self.assertEqual(missing_evidence.exception.code,'RETEST_EVIDENCE_REQUIRED')
            result,_=record_retest(
                db,Caller(ACTOR,'Admin'),{'actor_id':ACTOR,'roles':['tester'],'instance_roles':{}},issue['id'],
                {'test_definition_id':'100000000001','outcome':'passed',
                 'executed_at':datetime.now(timezone.utc).isoformat(),'conclusion':'승인된 증적으로 재시험 통과',
                 'evidence_version_ids':['120000000001']},str(uuid.uuid4()),
            )
            self.assertEqual(result['evidence_version_ids'],['120000000001'])
            db.execute("UPDATE workflow.issues SET status='resolved' WHERE id=%s",(issue['id'],))
            with self.assertRaises(ApiProblem) as rejected:
                record_retest(
                    db,Caller(ACTOR,'Admin'),{'actor_id':ACTOR,'roles':['tester'],'instance_roles':{}},issue['id'],
                    {'test_definition_id':'100000000001','outcome':'failed',
                     'executed_at':datetime.now(timezone.utc).isoformat(),'conclusion':'범위 밖 증적',
                     'evidence_version_ids':['129999999999']},str(uuid.uuid4()),
                )
            self.assertEqual(rejected.exception.code,'EVIDENCE_VERSION_NOT_RETEST_ELIGIBLE')

    def test_automated_collection_retest_waits_without_fabricating_a_result(self):
        instance=self.instance();ic,alert=self.failure(instance)
        issue=self.post('/issues',dict(instance_control_id=ic,alert_id=alert)).json
        with self.factory() as db:
            db.row_factory=dict_row
            db.execute("""
                UPDATE testing.test_definition_revisions
                SET collection_mode='automated_collection'
                WHERE test_definition_id='100000000001'
            """)
            db.execute("UPDATE workflow.issues SET status='resolved' WHERE id=%s",(issue['id'],))

            context=retest_context(db,{'actor_id':ACTOR,'roles':['tenant_admin'],'instance_roles':{}},issue['id'])
            self.assertEqual(context['test_template']['id'],'100000000001')
            self.assertEqual(context['test_template']['collection_mode'],'automated_collection')
            key=str(uuid.uuid4())
            result,replayed=request_automated(
                db,Caller(ACTOR,'Admin'),{'actor_id':ACTOR,'roles':['tester'],'instance_roles':{}},issue['id'],
                {'test_definition_id':'100000000001'},key,
            )
            self.assertFalse(replayed)
            validate_schema(result,'AutomatedRetestRequest')
            self.assertEqual(result['status'],'pending_automation')
            self.assertNotIn('evidence_version_ids', result)
            run=db.execute("SELECT status,completed_at FROM testing.test_runs WHERE id=%s",(result['id'],)).fetchone()
            self.assertEqual(run['status'],'planned')
            self.assertIsNone(run['completed_at'])
            self.assertEqual(db.execute("SELECT count(*) AS count FROM workflow.retests WHERE issue_id=%s",(issue['id'],)).fetchone()['count'],0)
            queued=list_automated_for_issue(db,{'actor_id':ACTOR,'roles':['tenant_admin'],'instance_roles':{}},issue['id'])
            validate_schema(queued,'PageAutomatedRetestRequest')
            self.assertEqual([item['id'] for item in queued['data']],[result['id']])
            replay,replayed_again=request_automated(
                db,Caller(ACTOR,'Admin'),{'actor_id':ACTOR,'roles':['tester'],'instance_roles':{}},issue['id'],
                {'test_definition_id':'100000000001'},key,
            )
            self.assertTrue(replayed_again)
            self.assertEqual(replay,result)
            with self.assertRaises(ApiProblem) as duplicate:
                request_automated(
                    db,Caller(ACTOR,'Admin'),{'actor_id':ACTOR,'roles':['tester'],'instance_roles':{}},issue['id'],
                    {'test_definition_id':'100000000001'},str(uuid.uuid4()),
                )
            self.assertEqual(duplicate.exception.code,'AUTOMATED_RETEST_ALREADY_PENDING')
            with self.assertRaises(ApiProblem) as direct_auto_result:
                record_retest(
                    db,Caller(ACTOR,'Admin'),{'actor_id':ACTOR,'roles':['tester'],'instance_roles':{}},issue['id'],
                    {'test_definition_id':'100000000001','outcome':'passed',
                     'executed_at':datetime.now(timezone.utc).isoformat(),'conclusion':'임의 판정',
                     'evidence_version_ids':['120000000000']},str(uuid.uuid4()),
                )
            self.assertEqual(direct_auto_result.exception.code,'AUTOMATED_RETEST_REQUEST_REQUIRED')

    PASSED_OBSERVATION=[{'source':'fixture','target':'asset','reference':'fixture:1','observed_at':'2026-09-30T00:00:00Z','judgment':'passed','summary':'ok'}]
    FAILED_OBSERVATION=[{'source':'fixture','target':'asset','reference':'fixture:1','observed_at':'2026-09-30T00:00:00Z','judgment':'failed','summary':'EOL'}]

    def pending_retest_issue(self,collection_mode):
        instance=self.instance();ic,alert=self.failure(instance)
        issue=self.post('/issues',dict(instance_control_id=ic,alert_id=alert)).json
        with self.factory() as db:
            db.execute("UPDATE testing.test_definition_revisions SET collection_mode=%s WHERE test_definition_id='100000000001'",(collection_mode,))
            db.execute("UPDATE workflow.issues SET status='resolved' WHERE id=%s",(issue['id'],))
        return issue['id']

    def manual(self,db,issue_id,outcome='passed'):
        return record_retest(
            db,Caller(ACTOR,'Admin'),{'actor_id':ACTOR,'roles':['tester'],'instance_roles':{}},issue_id,
            {'test_definition_id':'100000000001','outcome':outcome,
             'executed_at':datetime.now(timezone.utc).isoformat(),'conclusion':'수동 증적 검토 '+outcome,
             'evidence_version_ids':['120000000000']},str(uuid.uuid4()),
        )[0]

    def automated(self,db,issue_id):
        return request_automated(
            db,Caller(ACTOR,'Admin'),{'actor_id':ACTOR,'roles':['tester'],'instance_roles':{}},issue_id,
            {'test_definition_id':'100000000001'},str(uuid.uuid4()),
        )[0]

    def retests(self,db,issue_id):
        return db.execute("SELECT outcome FROM workflow.retests WHERE issue_id=%s ORDER BY created_at",(issue_id,)).fetchall()

    def issue_status(self,db,issue_id):
        return db.execute("SELECT status FROM workflow.issues WHERE id=%s",(issue_id,)).fetchone()['status']

    def test_hybrid_manual_pass_alone_keeps_the_retest_open(self):
        issue_id=self.pending_retest_issue('hybrid_collection')
        with self.factory() as db:
            db.row_factory=dict_row
            recorded=self.manual(db,issue_id)
            validate_schema(recorded,'RetestComponent')
            self.assertEqual((recorded['component'],recorded['outcome'],recorded['awaiting']),('manual','passed','automated'))
            self.assertEqual(self.retests(db,issue_id),[])
            self.assertEqual(self.issue_status(db,issue_id),'resolved')
            context=retest_context(db,{'actor_id':ACTOR,'roles':['tenant_admin'],'instance_roles':{}},issue_id)
            validate_schema(context,'RetestContext')
            self.assertEqual(context['hybrid_progress'],{'manual_passed':True,'automated_passed':False})
            with self.assertRaises(ApiProblem) as again:
                self.manual(db,issue_id)
            self.assertEqual(again.exception.code,'MANUAL_COMPONENT_ALREADY_PASSED')
            # The remaining automated half may still be requested.
            self.assertEqual(self.automated(db,issue_id)['status'],'pending_automation')

    def test_hybrid_automated_pass_alone_keeps_the_retest_open(self):
        issue_id=self.pending_retest_issue('hybrid_collection')
        with self.factory() as db:
            db.row_factory=dict_row
            requested=self.automated(db,issue_id)
            completed=complete_automated(db,requested['id'],self.PASSED_OBSERVATION)
            validate_schema(completed,'RetestComponent')
            self.assertEqual((completed['component'],completed['outcome'],completed['awaiting']),('automated','passed','manual'))
            self.assertEqual(self.retests(db,issue_id),[])
            self.assertEqual(self.issue_status(db,issue_id),'resolved')
            self.assertEqual(list_automated_for_issue(db,{'actor_id':ACTOR,'roles':['tenant_admin'],'instance_roles':{}},issue_id)['data'],[])
            with self.assertRaises(ApiProblem) as again:
                self.automated(db,issue_id)
            self.assertEqual(again.exception.code,'AUTOMATED_COMPONENT_ALREADY_PASSED')

    def test_hybrid_both_halves_passed_completes_the_retest(self):
        issue_id=self.pending_retest_issue('hybrid_collection')
        with self.factory() as db:
            db.row_factory=dict_row
            requested=self.automated(db,issue_id)
            self.manual(db,issue_id)
            final=complete_automated(db,requested['id'],self.PASSED_OBSERVATION)
            validate_schema(final,'Retest')
            self.assertEqual(final['outcome'],'passed')
            self.assertEqual(final['evidence_version_ids'],['120000000000'])
            self.assertEqual(self.retests(db,issue_id),[{'outcome':'passed'}])
            self.assertEqual(self.issue_status(db,issue_id),'resolved')
            self.assertEqual(db.execute("SELECT count(*) AS count FROM workflow.retest_components WHERE issue_id=%s AND retest_id IS NULL",(issue_id,)).fetchone()['count'],0)
            with self.assertRaises(ApiProblem) as rerun:
                self.automated(db,issue_id)
            self.assertEqual(rerun.exception.code,'PASSING_RETEST_ALREADY_RECORDED')
            with self.assertRaises(ApiProblem) as rerecord:
                self.manual(db,issue_id)
            self.assertEqual(rerecord.exception.code,'PASSING_RETEST_ALREADY_RECORDED')

    def test_hybrid_failed_half_decides_the_retest_and_cancels_the_other(self):
        issue_id=self.pending_retest_issue('hybrid_collection')
        with self.factory() as db:
            db.row_factory=dict_row
            requested=self.automated(db,issue_id)
            final=self.manual(db,issue_id,'failed')
            self.assertEqual(final['outcome'],'failed')
            self.assertEqual(self.retests(db,issue_id),[{'outcome':'failed'}])
            self.assertEqual(self.issue_status(db,issue_id),'in_progress')
            self.assertEqual(db.execute("SELECT status FROM workflow.automated_retest_requests WHERE test_run_id=%s",(requested['id'],)).fetchone()['status'],'cancelled')
            self.assertIsNone(complete_automated(db,requested['id'],self.PASSED_OBSERVATION))

    def test_hybrid_failed_automated_half_after_manual_pass_fails_the_retest(self):
        issue_id=self.pending_retest_issue('hybrid_collection')
        with self.factory() as db:
            db.row_factory=dict_row
            self.manual(db,issue_id)
            final=complete_automated(db,self.automated(db,issue_id)['id'],self.FAILED_OBSERVATION)
            self.assertEqual(final['outcome'],'failed')
            self.assertEqual(self.issue_status(db,issue_id),'in_progress')

    def test_pure_automated_collection_completes_from_the_collector_result(self):
        issue_id=self.pending_retest_issue('automated_collection')
        with self.factory() as db:
            db.row_factory=dict_row
            requested=self.automated(db,issue_id)
            final=complete_automated(db,requested['id'],self.PASSED_OBSERVATION)
            validate_schema(final,'Retest')
            self.assertEqual(final['outcome'],'passed')
            self.assertEqual(self.retests(db,issue_id),[{'outcome':'passed'}])
            self.assertEqual(db.execute("SELECT status FROM testing.test_runs WHERE id=%s",(requested['id'],)).fetchone()['status'],'passed')
            self.assertEqual(db.execute("SELECT count(*) AS count FROM workflow.retest_components").fetchone()['count'],0)
            with self.assertRaises(ApiProblem) as rerun:
                self.automated(db,issue_id)
            self.assertEqual(rerun.exception.code,'PASSING_RETEST_ALREADY_RECORDED')

    def test_pure_automated_collection_without_observations_is_inconclusive(self):
        issue_id=self.pending_retest_issue('automated_collection')
        with self.factory() as db:
            db.row_factory=dict_row
            final=complete_automated(db,self.automated(db,issue_id)['id'],[])
            self.assertEqual(final['outcome'],'inconclusive')
            self.assertEqual(self.issue_status(db,issue_id),'in_progress')

    def test_pure_manual_upload_still_records_a_terminal_retest(self):
        issue_id=self.pending_retest_issue('manual_upload')
        with self.factory() as db:
            db.row_factory=dict_row
            final=self.manual(db,issue_id)
            validate_schema(final,'Retest')
            self.assertEqual(final['outcome'],'passed')
            self.assertEqual(self.retests(db,issue_id),[{'outcome':'passed'}])
            self.assertIsNone(retest_context(db,{'actor_id':ACTOR,'roles':['tenant_admin'],'instance_roles':{}},issue_id)['hybrid_progress'])
            with self.assertRaises(ApiProblem) as automated:
                self.automated(db,issue_id)
            self.assertEqual(automated.exception.code,'MANUAL_RETEST_RESULT_REQUIRED')

    def test_worker_leaves_requests_without_a_collector_pending(self):
        issue_id=self.pending_retest_issue('automated_collection')
        with self.factory() as db:
            db.row_factory=dict_row
            requested=self.automated(db,issue_id)
            control_key=db.execute("""
                SELECT common.control_key FROM workflow.issues AS issue
                JOIN grc.instance_controls AS control ON control.id=issue.instance_control_id
                JOIN catalog.common_controls AS common ON common.id=control.common_control_id
                WHERE issue.id=%s
            """,(issue_id,)).fetchone()['control_key']
            collect=Mock(return_value=self.PASSED_OBSERVATION)
            with patch.dict('gapzero.verification.live.COLLECTORS',{},clear=True):
                self.assertEqual(run_pending_automated_retests(db,collect=collect),[])
            collect.assert_not_called()
            self.assertEqual(db.execute("SELECT status FROM workflow.automated_retest_requests WHERE test_run_id=%s",(requested['id'],)).fetchone()['status'],'pending_automation')
            with patch.dict('gapzero.verification.live.COLLECTORS',{control_key:(collect,)},clear=True):
                results=run_pending_automated_retests(db,collect=collect)
            collect.assert_called_once_with(control_key)
            self.assertEqual([item['outcome'] for item in results],['passed'])

    def test_snapshot_guards_reject_only_snapshot_rows_and_keep_other_updates(self):
        instance=self.instance();ic,_=self.failure(instance)
        with self.factory() as db:
            db.row_factory=dict_row
            # Ordinary rows: the UPDATE must actually be stored, not silently dropped.
            db.execute("UPDATE testing.test_runs SET finding_summary='갱신된 판정 사유' WHERE id='200000000001'")
            db.execute("""UPDATE evidence.evidence_versions SET metadata=metadata||'{"checked":true}'::jsonb WHERE id='120000000000'""")
            self.assertEqual(db.execute("SELECT finding_summary FROM testing.test_runs WHERE id='200000000001'").fetchone()['finding_summary'],'갱신된 판정 사유')
            self.assertEqual(db.execute("SELECT metadata->>'checked' AS checked FROM evidence.evidence_versions WHERE id='120000000000'").fetchone()['checked'],'true')

            db.execute("""
                INSERT INTO testing.live_verification_snapshots
                    (test_run_id,instance_control_id,evidence_version_id,scheduled_for,collected_at,snapshot_sha256)
                VALUES ('200000000001',%s,'120000000000',now(),now(),%s)
            """,(ic,'sha256:'+'0'*64))
            db.commit()
        # Snapshot rows stay immutable.
        for statement in (
            "UPDATE testing.test_runs SET finding_summary='변조' WHERE id='200000000001'",
            "UPDATE evidence.evidence_versions SET metadata='{}'::jsonb WHERE id='120000000000'",
        ):
            with self.subTest(statement=statement), self.factory() as db:
                with self.assertRaises(psycopg.errors.RaiseException):
                    db.execute(statement)

    def test_manual_verification_guard_rejects_only_manual_result_rows(self):
        instance=self.instance();ic,_=self.failure(instance)
        with self.factory() as db:
            db.row_factory=dict_row
            # A test run without a manual verification result must accept its UPDATE.
            db.execute("UPDATE testing.test_runs SET status='inconclusive', finding_summary='재판정' WHERE id='200000000001'")
            self.assertEqual(
                db.execute("SELECT status,finding_summary FROM testing.test_runs WHERE id='200000000001'").fetchone(),
                {'status':'inconclusive','finding_summary':'재판정'},
            )
            db.execute("""
                INSERT INTO testing.manual_verification_results
                    (test_run_id,instance_control_id,evidence_version_id,checked_question_ids,checklist_total)
                VALUES ('200000000001',%s,'120000000000','["Q-1"]'::jsonb,1)
            """,(ic,))
            db.commit()
        # A test run that carries a manual verification result stays immutable.
        for statement in (
            "UPDATE testing.test_runs SET finding_summary='변조' WHERE id='200000000001'",
            "DELETE FROM testing.test_runs WHERE id='200000000001'",
        ):
            with self.subTest(statement=statement), self.factory() as db:
                with self.assertRaises(psycopg.errors.RaiseException):
                    db.execute(statement)

    def test_legacy_organization_instances_are_stored_as_legal_entity(self):
        migration=(MIGRATIONS/"0018_instance_type_legal_entity.sql").read_text(encoding="utf-8")
        with self.factory() as db:
            db.row_factory=dict_row
            db.execute("""INSERT INTO grc.instances(id,instance_type,name,owner_id)
                VALUES ('030000000901','organization','레거시 법인',%s),('030000000902','system','시스템',%s)""",(ACTOR,ACTOR))
            db.execute(migration)
            stored={row['id']:row['instance_type'] for row in db.execute(
                "SELECT id,instance_type FROM grc.instances WHERE id IN ('030000000901','030000000902')").fetchall()}
            self.assertEqual(stored,{'030000000901':'legal_entity','030000000902':'system'})
            self.assertEqual(db.execute("SELECT count(*) AS n FROM grc.instances WHERE instance_type='organization'").fetchone()['n'],0)

    def test_member_read_access_and_scoped_writes_are_live(self):
        a=self.instance();b=self.instance();ic,alert=self.failure(b)
        detail_path = '/api/v1/framework-releases/050000000001/080000000001'
        related_path = detail_path + '/instance-controls'
        self.assertEqual(self.client.get(detail_path).json['instance_control_count'], 2)
        self.assertEqual(len(self.client.get(related_path).json['data']), 2)
        with self.factory() as db:
            db.execute('DELETE FROM iam.global_role_assignments WHERE user_id=%s',(ACTOR,))
            db.execute("INSERT INTO iam.instance_role_assignments(instance_id,user_id,role_id) VALUES (%s,%s,'owner'),(%s,%s,'reader')",(a['id'],ACTOR,b['id'],ACTOR))
        with self.factory() as db:
            db.execute('UPDATE grc.instance_controls SET owner_id=%s WHERE id=%s',(REVIEWER,ic))
        self.assertEqual(self.post('/issues',dict(instance_control_id=ic,alert_id=alert)).status_code,403)
        # Approved active members may create/read instances; operational writes
        # still require the DB role for the target instance.
        created=self.post('/instances',dict(name='Member-created',type='service',owner_id=ACTOR))
        self.assertEqual(created.status_code,201,created.json)
        with self.factory() as db:
            db.execute('DELETE FROM iam.instance_role_assignments WHERE user_id=%s',(ACTOR,))
        expected_ids={a['id'],b['id'],created.json['id']}
        self.assertEqual({row['id'] for row in self.client.get('/api/v1/instances').json['data']},expected_ids)
        self.assertEqual(self.client.get('/api/v1/instances/'+a['id']).status_code,200)
        self.assertEqual(self.client.get(detail_path).json['instance_control_count'], 2)
        self.assertEqual({row['instance']['id'] for row in self.client.get(related_path).json['data']},{a['id'],b['id']})
        self.assertEqual(self.post('/issues',dict(instance_control_id=ic,alert_id=alert)).status_code,403)
        with self.factory() as db:
            db.execute("UPDATE iam.users SET status='inactive' WHERE id=%s",(ACTOR,))
        self.assertEqual(self.client.get('/api/v1/frameworks').status_code,200)
        self.assertEqual(self.client.get(detail_path).status_code, 200)
        self.assertEqual(self.client.get(related_path).status_code, 200)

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
        self.assertIsNone(self.reader.get_control(CatalogAccess('other',()),'050000000001','080000000001'))
        self.assertIsNone(self.reader.list_instance_controls(CatalogAccess('other',()),
            '050000000001','080000000001',after=None,limit=50,status=None,owner_id=None))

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

@unittest.skipUnless(ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable PostgreSQL tests")
class PostgresCatalogDetailTest(unittest.TestCase):
    def setUp(self):
        if conninfo_to_dict(ADMIN_DSN).get("host") not in ("127.0.0.1", "localhost", "::1"):
            self.skipTest("These tests only create databases on loopback")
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
        self.access = CatalogAccess('workspace', ('030000000001',))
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
        self.access=CatalogAccess('workspace',())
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
        self.access=CatalogAccess('workspace',('030000000001','030000000002'))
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
        self.assertIsInstance(create_app().config['FRAMEWORK_READER'],PostgresFrameworkReader)
    def test_connection_failure_is_sanitized(self):
        with patch('framework_repository.application_connection',side_effect=RuntimeError('private')) as connection:
            with self.assertRaises(CatalogUnavailable):
                PostgresFrameworkReader(connection).list_frameworks(CatalogAccess('workspace',()),after=None,limit=1)
