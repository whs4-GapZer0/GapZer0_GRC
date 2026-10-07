import unittest
from psycopg.rows import dict_row
import test_business_audit as audit_tests
from test_framework_repository import ADMIN_DSN, ACTOR, REVIEWER, validate_schema
from gapzero.business_audit import record_event
from gapzero.evidence import service
from gapzero.auth import Caller

@unittest.skipUnless(ADMIN_DSN, 'Requires disposable loopback PostgreSQL')
class ControlHistoryTest(unittest.TestCase):
    setUp=audit_tests.BusinessAuditTest.setUp
    drop_database=audit_tests.BusinessAuditTest.drop_database
    post=audit_tests.BusinessAuditTest.post
    instance=audit_tests.BusinessAuditTest.instance
    failure=audit_tests.BusinessAuditTest.failure

    def history(self, control=None, query=''):
        response=self.client.get('/api/v1/instance-controls/'+(control or self.control)+'/timeline'+query)
        self.assertEqual(response.status_code,200,response.json)
        validate_schema(response.json,'TimelineEventPage')
        return response.json

    def test_scoped_audit_assignment_request_review_and_existing_workflow(self):
        with self.factory() as db:
            db.row_factory=dict_row
            req=service.create_request(db,Caller(ACTOR,'Admin'),{'instance_control_id':self.control,
                'title':'Test request','acceptance_criteria':'PDF','requested_from_ids':[REVIEWER],
                'due_at':'2030-01-01T00:00:00Z','classification':'internal'})
            record_event(db,self.scope['id'],ACTOR,'evidence.uploaded','evidence_version','120000000000',
                         {'instance_control_ids':[self.control],'storage_reference':'SECRET'})
            record_event(db,self.scope['id'],REVIEWER,'evidence.reviewed','evidence_version','120000000000',
                         {'decision':'needs_information','comment':'SECRET'})
            db.execute("INSERT INTO workflow.control_events(id,instance_control_id,type,subject_type,subject_id,summary,actor_id,occurred_at) VALUES ('700000000099',%s,'issue_created','issue','170000000099','Existing event',%s,now())",(self.control,ACTOR))
            other=db.execute('SELECT id FROM grc.instance_controls WHERE instance_id=%s AND id<>%s LIMIT 1',(self.scope['id'],self.control)).fetchone()['id']
        response=self.post('/instance-controls/'+self.control+'/assignment',{'assignee_id':REVIEWER})
        self.assertEqual(response.status_code,200,response.json)
        rows=self.history()['data']
        actions={r['type'] for r in rows}
        self.assertTrue({'evidence.uploaded','evidence.reviewed','assignment.changed','evidence_request.created','issue_created'}<=actions)
        change=next(r for r in rows if r['type']=='assignment.changed')
        self.assertEqual(change['transition'],{'from':'Admin','to':'Reviewer'})
        review=next(r for r in rows if r['type']=='evidence.reviewed')
        self.assertEqual(review['summary'],'증적 보완 요청')
        self.assertEqual(review['href'],'/evidence?evidence=110000000000&version=120000000000')
        self.assertNotIn('SECRET',str(rows))
        self.assertFalse(any(r['source']=='business' for r in self.history(other)['data']))
        self.assertEqual(rows,self.history()['data'])
        self.assertEqual(len(rows),len({r['id'] for r in rows}))

    def test_links_are_scoped_by_event_time_and_unlink(self):
        with self.factory() as db:
            record_event(db,self.scope['id'],ACTOR,'evidence.reviewed','evidence_version','120000000000',{'decision':'accepted'})
            db.execute("""INSERT INTO audit.audit_events(audit_stream_id,actor_id,event_type,subject_type,subject_id,after_state,occurred_at)
                SELECT id,%s,'evidence.reviewed','evidence_version','120000000000','{}',now()-interval '1 day'
                FROM audit.audit_streams WHERE instance_id=%s""",(ACTOR,self.scope['id']))
        self.assertEqual(sum(r['type']=='evidence.reviewed' for r in self.history()['data']),1)
        with self.factory() as db:
            db.execute("UPDATE evidence.control_evidence_links SET unlinked_at=now(),unlinked_by=%s WHERE id='140000000000'",(ACTOR,))
        with self.factory() as db:
            record_event(db,self.scope['id'],ACTOR,'evidence.reviewed','evidence_version','120000000000',{'decision':'rejected'})
        # Preserve the event recorded while linked; exclude earlier/later reviews.
        self.assertEqual(sum(r['type']=='evidence.reviewed' for r in self.history()['data']),1)

    def test_pagination_scope_and_authentication(self):
        with self.factory() as db:
            for _ in range(5):record_event(db,self.scope['id'],ACTOR,'evidence.uploaded','evidence_version','120000000000',{'instance_control_ids':[self.control]})
        full=self.history()['data'];result=[];query='?limit=2'
        while True:
            page=self.history(query=query);result+=page['data']
            if not page['page']['next_cursor']:break
            query='?limit=2&cursor='+page['page']['next_cursor']
        self.assertEqual(result,full)
        cursor=self.history(query='?limit=1')['page']['next_cursor']
        with self.factory() as db:
            other=db.execute('SELECT id FROM grc.instance_controls WHERE id<>%s LIMIT 1',(self.control,)).fetchone()[0]
        self.assertEqual(self.client.get('/api/v1/instance-controls/'+other+'/timeline?cursor='+cursor).status_code,422)
        for query in ['?limit=0','?cursor=bad']:
            self.assertEqual(self.client.get('/api/v1/instance-controls/'+self.control+'/timeline'+query).status_code,422)
        self.assertEqual(self.app.test_client().get('/api/v1/instance-controls/'+self.control+'/timeline').status_code,401)
        self.assertEqual(self.client.get('/api/v1/instance-controls/099999999999/timeline').status_code,404)

    def test_non_test_instance_snapshot_links_and_parent_assignment(self):
        # A separate, ordinarily named instance must work without any test ID/name rule.
        other_scope=self.instance()
        with self.factory() as db:
            db.row_factory=dict_row
            other=db.execute('SELECT id FROM grc.instance_controls WHERE instance_id=%s ORDER BY id LIMIT 1',
                             (other_scope['id'],)).fetchone()['id']
            link=service.link_evidence(db,Caller(ACTOR,'Admin'),other,
                                      {'evidence_asset_id':'110000000000','link_mode':'rolling','purpose':'supporting'})
            record_event(db,self.scope['id'],None,'verification.snapshot_collected','test_run','200000000001',
                         {'judgment':'failed','storage_reference':'SECRET'})
        other_rows=self.history(other)['data']
        linked=next(r for r in other_rows if r['type']=='evidence.linked')
        self.assertEqual(linked['href'],'/evidence?evidence=110000000000')
        self.assertFalse(any(r['type']=='evidence.linked' for r in self.history()['data']))
        self.assertFalse(any(r['type']=='verification.snapshot_collected' for r in other_rows))
        snapshot=next(r for r in self.history()['data'] if r['type']=='verification.snapshot_collected')
        self.assertIsNone(snapshot['actor'])
        self.assertEqual(snapshot['href'],'/control-items/'+self.control+'?tab=test')
        self.assertNotIn('SECRET',str(snapshot))
        with self.factory() as db:
            db.row_factory=dict_row
            link_id=db.execute('SELECT id FROM evidence.control_evidence_links WHERE instance_control_id=%s',
                               (other,)).fetchone()['id']
            service.unlink_evidence(db,Caller(ACTOR,'Admin'),link_id)
        response=self.post('/instances/'+other_scope['id']+'/assignment',{'assignee_id':REVIEWER})
        self.assertEqual(response.status_code,200,response.json)
        rows=self.history(other)['data']
        self.assertTrue({'evidence.linked','evidence.unlinked','assignment.changed'}<={r['type'] for r in rows})
        parent=next(r for r in rows if r['subject_type']=='instance')
        self.assertEqual(parent['summary'],'인스턴스 담당자 변경')
        self.assertEqual(parent['href'],'/instances/'+other_scope['id'])
        self.assertFalse(any(r['subject_type']=='instance' for r in self.history()['data']))
        self.assertEqual(rows,self.history(other)['data'])
        self.assertEqual(len(rows),len({r['id'] for r in rows}))
