import unittest
from unittest.mock import patch
from uuid import uuid4
import test_framework_repository as fixtures
from test_framework_repository import ADMIN_DSN, ACTOR, REVIEWER
from gapzero.auth import Caller
from gapzero.evidence import service
from gapzero.business_audit import record_event

@unittest.skipUnless(ADMIN_DSN, "Set loopback PostgreSQL FRAMEWORK_TEST_ADMIN_DSN")
class BusinessAuditTest(unittest.TestCase):
    drop_database=fixtures.PostgresCatalogTest.drop_database
    post=fixtures.PostgresCatalogTest.post
    instance=fixtures.PostgresCatalogTest.instance
    failure=fixtures.PostgresCatalogTest.failure

    def setUp(self):
        fixtures.PostgresCatalogTest.setUp(self)
        p=patch('gapzero.db._connection_kwargs',return_value={'conninfo':self.dsn});p.start();self.addCleanup(p.stop)
        self.scope=self.instance();self.control,_=self.failure(self.scope)

    def history(self,query=''):
        response=self.client.get('/api/v1/business-audit'+query)
        self.assertEqual(response.status_code,200,response.json)
        self.assertEqual(response.headers['Cache-Control'],'private, no-store')
        return response.json

    def event(self,connection):
        record_event(connection,self.scope['id'],ACTOR,'evidence.uploaded','evidence_version','120000000000',{'storage_reference':'SECRET_STORAGE','original_url':'SECRET_URL','sha256':'digest'})

    def test_upload_actor_target_no_sensitive_metadata_or_duplicate_on_read(self):
        with self.factory() as connection:self.event(connection)
        first=self.history();second=self.history()
        self.assertEqual(first,second)
        item=first['data'][0]
        self.assertEqual(item['actor']['id'],ACTOR)
        self.assertEqual(item['actor']['display_name'],'Admin')
        self.assertEqual(item['action'],'evidence.uploaded')
        self.assertEqual(item['subject']['id'],'120000000000')
        self.assertEqual(item['instance']['id'],self.scope['id'])
        self.assertTrue(item['occurred_at']);self.assertEqual(item['details'],{})
        self.assertNotIn('SECRET_',str(first))

    def test_assignment_api_records_old_new_and_actor(self):
        response=self.post('/instances/'+self.scope['id']+'/assignment',{'assignee_id':REVIEWER})
        self.assertEqual(response.status_code,200,response.json)
        entries=self.history('?action=assignment.changed')['data']
        self.assertEqual(len(entries),1)
        row=entries[0]
        self.assertEqual(row['actor']['id'],ACTOR)
        self.assertEqual(row['details'],{'previous_assignee_id':ACTOR,'assignee_id':REVIEWER})
        self.assertEqual(row['assignee_name'],'Reviewer')
        denied=self.post('/instances/'+self.scope['id']+'/assignment',{'assignee_id':ACTOR})
        self.assertEqual(denied.status_code,403)
        self.assertEqual(len(self.history('?action=assignment.changed')['data']),1)

    def test_request_creation_and_review_decision(self):
        from psycopg.rows import dict_row
        with self.factory() as connection:
            connection.row_factory=dict_row
            request=service.create_request(connection,Caller(ACTOR,'Admin'),{
                'instance_control_id':self.control,'title':'Request','acceptance_criteria':'PDF',
                'requested_from_ids':[REVIEWER],'due_at':'2030-01-01T00:00:00Z','classification':'internal'})
            connection.execute("INSERT INTO evidence.evidence_versions(id,evidence_asset_id,version_no,storage_reference,content_status,submitted_by,metadata) VALUES ('120000000002','110000000000',2,'test/file','available',%s,jsonb_build_object('reviewer_id',%s::text))",(ACTOR,REVIEWER))
        key=str(uuid4())
        for _ in range(2):
            with self.factory() as connection:
                connection.row_factory=dict_row
                service.review_version(connection,Caller(REVIEWER,'Reviewer'),'120000000002',{'decision':'accepted'},key)
        rows=self.history()['data']
        self.assertEqual(len(rows),2)
        review=next(row for row in rows if row['action']=='evidence.reviewed')
        self.assertEqual(review['actor']['id'],REVIEWER)
        self.assertEqual(review['details']['decision'],'accepted')
        req=next(row for row in rows if row['action']=='evidence_request.created')
        self.assertEqual(req['actor']['id'],ACTOR)
        self.assertEqual(req['subject']['id'],request['id'])

    def test_transaction_rollback_does_not_record_success(self):
        connection=self.factory();self.event(connection);connection.rollback();connection.close()
        self.assertEqual(self.history()['data'],[])

    def test_filters_pagination_and_invalid_cursor(self):
        with self.factory() as connection:
            for _ in range(3):self.event(connection)
        first=self.history('?limit=2');second=self.history('?limit=2&cursor='+first['page']['next_cursor'])
        self.assertEqual(len(first['data']),2);self.assertEqual(len(second['data']),1)
        self.assertEqual(len({r['id'] for r in first['data']+second['data']}),3)
        self.assertEqual(self.history('?actor_id='+REVIEWER)['data'],[])
        self.assertEqual(len(self.history('?instance_id='+self.scope['id'])['data']),3)
        for query in ['?cursor=bad','?limit=0','?actor_id=bad','?action=bad']:
            self.assertEqual(self.client.get('/api/v1/business-audit'+query).status_code,400)
        anonymous=self.app.test_client()
        self.assertEqual(anonymous.get('/api/v1/business-audit').status_code,401)
