"""Real PostgreSQL migration, transactional events and authenticated inbox tests.
Run with FRAMEWORK_TEST_ADMIN_DSN pointing at a disposable loopback PostgreSQL.
"""
import unittest
from unittest.mock import patch
from auth import AuthenticatedActor
import test_framework_repository as fixtures
from test_framework_repository import ADMIN_DSN, ACTOR, REVIEWER

@unittest.skipUnless(ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for local PostgreSQL")
class NotificationTest(unittest.TestCase):
    drop_database = fixtures.PostgresCatalogTest.drop_database
    post = fixtures.PostgresCatalogTest.post
    instance = fixtures.PostgresCatalogTest.instance
    failure = fixtures.PostgresCatalogTest.failure

    def setUp(self):
        fixtures.PostgresCatalogTest.setUp(self)
        p = patch("gapzero.db._connection_kwargs", return_value={"conninfo": self.dsn})
        p.start(); self.addCleanup(p.stop)
        self.scope = self.instance()
        self.control, _ = self.failure(self.scope)

    def inbox(self, suffix=""):
        response = self.client.get("/api/v1/notifications" + suffix)
        self.assertEqual(response.status_code, 200, response.json)
        return response.json

    def reviewer(self):
        with self.client.session_transaction() as session:
            session["actor"] = AuthenticatedActor("reviewer", "reviewer@example.test", "Reviewer").as_session_value()

    def asset_version(self, connection, no=2, status="available"):
        identifier = f"1200000000{no:02}"
        connection.execute("""INSERT INTO evidence.evidence_versions
            (id,evidence_asset_id,version_no,storage_reference,content_status,submitted_by,metadata)
            VALUES (%s,'110000000000',%s,'test/notification',%s,%s,jsonb_build_object('reviewer_id',%s::text))""", (identifier,no,status,ACTOR,REVIEWER))
        return identifier

    def test_failed_snapshot_and_read_is_not_business_completion(self):
        page = self.inbox()
        self.assertEqual([n["kind"] for n in page["data"]], ["verification_failed"])
        item = page["data"][0]
        self.assertEqual(item["instance_name"], self.scope["name"])
        self.assertTrue(item["control_name"])
        self.assertEqual(item["href"], f"/control-items/{self.control}?tab=test")
        for _ in range(2):
            self.assertEqual(self.post(f"/notifications/{item['id']}/read", {}).status_code,200)
        self.assertEqual(self.inbox("?filter=unread")["data"], [])
        with self.factory() as connection:
            self.assertEqual(connection.execute("SELECT status FROM testing.test_runs WHERE id='200000000001'").fetchone()[0], "failed")
            connection.execute("UPDATE testing.test_runs SET finding_summary='updated' WHERE id='200000000001'")
        self.assertEqual(len(self.inbox()["data"]), 1)

    def test_four_kinds_recipients_and_links(self):
        with self.factory() as connection:
            connection.execute("""INSERT INTO evidence.evidence_requests(id,instance_control_id,assignee_id,requested_by,title,state)
                VALUES ('150000000001',%s,%s,%s,'Submit evidence','open')""", (self.control,REVIEWER,ACTOR))
            version = self.asset_version(connection)
        self.reviewer()
        page=self.inbox()
        self.assertEqual({n['kind'] for n in page['data']}, {'evidence_requested','evidence_review_needed'})
        self.assertTrue(all(n['instance_name'] and n['control_name'] for n in page['data']))
        self.assertTrue(any('request=150000000001' in n['href'] for n in page['data']))
        self.assertTrue(any('version='+version in n['href'] for n in page['data']))
        with self.factory() as connection:
            connection.execute("INSERT INTO evidence.evidence_version_reviews(evidence_version_id,reviewer_id,decision,comment) VALUES (%s,%s,'needs_information','Please supplement')", (version,REVIEWER))
        with self.client.session_transaction() as session:
            session['actor']=AuthenticatedActor('test','admin@example.test','Admin').as_session_value()
        self.assertEqual({n['kind'] for n in self.inbox()['data']}, {'verification_failed','evidence_changes_needed'})

    def test_no_review_alert_for_accepted_same_transaction_and_rollback(self):
        with self.factory() as connection:
            version=self.asset_version(connection)
            connection.execute("INSERT INTO evidence.evidence_version_reviews(evidence_version_id,reviewer_id,decision) VALUES (%s,%s,'accepted')", (version,REVIEWER))
        connection=self.factory()
        self.asset_version(connection,3)
        connection.rollback(); connection.close()
        self.reviewer()
        self.assertEqual(self.inbox()['data'],[])

    def test_pending_to_available_and_rejection(self):
        with self.factory() as connection: version=self.asset_version(connection,status='pending')
        self.reviewer(); self.assertEqual(self.inbox()['data'],[])
        with self.factory() as connection:
            connection.execute("UPDATE evidence.evidence_versions SET content_status='available' WHERE id=%s",(version,))
        self.assertEqual(len(self.inbox()['data']),1)
        with self.factory() as connection:
            connection.execute("INSERT INTO evidence.evidence_version_reviews(evidence_version_id,reviewer_id,decision,comment) VALUES (%s,%s,'rejected','Wrong file')",(version,REVIEWER))
        with self.factory() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM workflow.notifications WHERE recipient_id=%s AND kind='evidence_changes_needed'",(ACTOR,)).fetchone()[0],1)

    def test_recipient_isolation_and_same_origin(self):
        identifier=self.inbox()['data'][0]['id']
        self.reviewer()
        self.assertEqual(self.inbox()['data'],[])
        self.assertEqual(self.post(f'/notifications/{identifier}/read',{}).status_code,404)
        self.assertEqual(self.client.post('/api/v1/notifications/read-all',json={'through_id':identifier}).status_code,403)
        self.assertEqual(self.post('/notifications/read-all',{'through_id':identifier}).status_code,200)
        with self.factory() as connection:
            self.assertIsNone(connection.execute('SELECT read_at FROM workflow.notifications WHERE id=%s',(identifier,)).fetchone()[0])
        with self.client.session_transaction() as session: session.clear()
        self.assertEqual(self.client.get('/api/v1/notifications').status_code,401)

    def test_pagination_boundary_and_invalid_inputs(self):
        boundary=self.inbox()['through_id']
        with self.factory() as connection:
            for n in range(3):
                connection.execute("INSERT INTO workflow.notifications(recipient_id,kind,event_key,title,href) VALUES (%s,'evidence_requested',%s,'Task','/evidence')",(ACTOR,str(n)))
        self.assertEqual(self.post('/notifications/read-all',{'through_id':boundary}).status_code,200)
        self.assertEqual(self.inbox()['unread_count'],3)
        first=self.inbox('?limit=2'); second=self.inbox('?limit=2&before='+first['next_cursor'])
        self.assertEqual(len({n['id'] for n in first['data']+second['data']}),4)
        for query in ['?filter=bad','?limit=0','?limit=101','?before=bad']:
            self.assertEqual(self.client.get('/api/v1/notifications'+query).status_code,400)
        self.assertEqual(self.post('/notifications/read-all',{'recipient_id':ACTOR}).status_code,400)

    def test_draft_request_activation_is_once_and_no_deadline_events(self):
        with self.factory() as connection:
            connection.execute("INSERT INTO evidence.evidence_requests(id,instance_control_id,assignee_id,requested_by,title,state,due_at) VALUES ('150000000001',%s,%s,%s,'Submit','draft',now()-interval '5 days')",(self.control,REVIEWER,ACTOR))
        self.reviewer(); self.assertEqual(self.inbox()['data'],[])
        for _ in range(2):
            with self.factory() as connection:
                connection.execute("UPDATE evidence.evidence_requests SET state='open' WHERE id='150000000001'")
        self.assertEqual(len(self.inbox()['data']),1)
        self.assertEqual(self.inbox()['data'][0]['kind'],'evidence_requested')

    def test_rejected_request_targets_original_submission(self):
        with self.factory() as connection:
            connection.execute("INSERT INTO evidence.evidence_requests(id,instance_control_id,assignee_id,requested_by,title,state) VALUES ('150000000001',%s,%s,%s,'Submit','open')",(self.control,ACTOR,REVIEWER))
            version=self.asset_version(connection)
            connection.execute("INSERT INTO evidence.evidence_request_submissions(request_id,evidence_version_id,submission_no,submitted_by) VALUES ('150000000001',%s,1,%s)",(version,ACTOR))
        with self.factory() as connection:
            connection.execute("INSERT INTO evidence.evidence_version_reviews(evidence_version_id,reviewer_id,decision,comment) VALUES (%s,%s,'rejected','Revise')",(version,REVIEWER))
        item=next(n for n in self.inbox()['data'] if n['kind']=='evidence_changes_needed')
        self.assertEqual(item['href'],f'/control-items/{self.control}?tab=evidence&request=150000000001')

    def test_failed_run_inherits_instance_owner_and_new_runs_notify(self):
        with self.factory() as connection:
            connection.execute('UPDATE grc.instance_controls SET owner_id=NULL WHERE id=%s',(self.control,))
            connection.execute("INSERT INTO testing.test_runs(id,instance_control_id,test_definition_revision_id,executed_by,status,completed_at) SELECT '200000000002',instance_control_id,test_definition_revision_id,executed_by,'failed',now() FROM testing.test_runs WHERE id='200000000001'")
        self.assertEqual(self.inbox()['unread_count'],2)
