import unittest
from uuid import uuid4
import test_integration_auth
from test_domain_api import ACTOR, CONTROL, SCOPE

class OwnerWorkflowTest(unittest.TestCase):
    def setUp(self):
        self.fixture = test_integration_auth.SignedInAccessTest()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.sign_in()
        self.client = self.fixture.client
        self.store = self.fixture.fixture.store
        with self.store.transaction(write=True) as s:
            s.insert("grc_actors", {"id":"199999999999", "display_name":"Other owner"})
            s.execute("UPDATE grc_instances SET owner_id=? WHERE id=?", (ACTOR, SCOPE))
            s.execute("UPDATE grc_instance_controls SET owner_id=? WHERE id=?", (ACTOR, CONTROL))

    def post(self, path, body, key=None):
        return self.client.post('/api/v1/'+path, json=body, headers={
            'Origin':'https://gapzero.test', 'Idempotency-Key':key or str(uuid4())})

    def test_owner_without_roles_registers_issue_and_replays(self):
        key = str(uuid4())
        body = self.fixture.fixture.issue_body()
        response = self.post('issues', body, key)
        self.assertEqual(response.status_code,201,response.json)
        self.assertEqual(response.json['owner_id'], ACTOR)
        self.assertEqual(self.post('issues',body,key).json,response.json)

    def test_owner_without_roles_requests_exception(self):
        response = self.post('exceptions',self.fixture.fixture.exception_body())
        self.assertEqual(response.status_code,201,response.json)
        self.assertEqual(response.json['status'],'open')

    def test_other_member_cannot_use_request_owner_to_gain_access(self):
        with self.store.transaction(write=True) as s:
            s.execute("UPDATE grc_instances SET owner_id='199999999999' WHERE id=?", (SCOPE,))
            s.execute("UPDATE grc_instance_controls SET owner_id='199999999999' WHERE id=?", (CONTROL,))
        response = self.post('issues',{**self.fixture.fixture.issue_body(),'owner_id':ACTOR})
        self.assertEqual(response.status_code,403,response.json)

    def test_control_owner_can_register_without_instance_ownership(self):
        with self.store.transaction(write=True) as s:
            s.execute("UPDATE grc_instances SET owner_id='199999999999' WHERE id=?", (SCOPE,))
        response = self.post('issues',self.fixture.fixture.issue_body())
        self.assertEqual(response.status_code,201,response.json)

    def test_reassigned_owner_cannot_replay_prior_request(self):
        key=str(uuid4()); body=self.fixture.fixture.issue_body()
        self.assertEqual(self.post('issues',body,key).status_code,201)
        with self.store.transaction(write=True) as s:
            s.execute("UPDATE grc_instances SET owner_id='199999999999' WHERE id=?", (SCOPE,))
            s.execute("UPDATE grc_instance_controls SET owner_id='199999999999' WHERE id=?", (CONTROL,))
        self.assertEqual(self.post('issues',body,key).status_code,403)

    def test_instance_owner_cannot_override_an_explicit_control_assignee(self):
        with self.store.transaction(write=True) as s:
            s.execute("UPDATE grc_instance_controls SET owner_id='199999999999' WHERE id=?", (CONTROL,))
        self.assertEqual(self.post('issues', self.fixture.fixture.issue_body()).status_code, 403)

    def test_legacy_admin_role_cannot_override_the_assignee(self):
        self.fixture.resolver.return_value["roles"] = ["tenant_admin", "tester"]
        with self.store.transaction(write=True) as s:
            s.execute("UPDATE grc_instance_controls SET owner_id='199999999999' WHERE id=?", (CONTROL,))
        self.assertEqual(self.post('issues', self.fixture.fixture.issue_body()).status_code, 403)

    def test_assignment_handoff_changes_execution_and_retains_global_read(self):
        path = f'instance-controls/{CONTROL}/assignment'
        before = self.client.get('/api/v1/' + path)
        self.assertTrue(before.json['permissions']['can_execute'])
        changed = self.post(path, {'assignee_id': '199999999999'})
        self.assertEqual(changed.status_code, 200, changed.json)
        self.assertFalse(changed.json['permissions']['can_execute'])
        self.assertTrue(changed.json['permissions']['can_read'])
        self.assertEqual(self.post('issues', self.fixture.fixture.issue_body()).status_code, 403)
        # The former assignee cannot take it back by sending their own ID.
        self.assertEqual(self.post(path, {'assignee_id': ACTOR}).status_code, 403)
        self.assertEqual(self.client.get('/api/v1/instance-controls/' + CONTROL).status_code, 200)
        self.fixture.resolver.return_value['actor_id'] = '199999999999'
        self.assertEqual(self.post('issues', self.fixture.fixture.issue_body()).status_code, 201)
        with self.store.transaction() as s:
            changes = s.all('SELECT * FROM grc_assignment_events')
        self.assertEqual(len(changes), 1)
        self.assertEqual((changes[0]['previous_assignee_id'], changes[0]['assignee_id'], changes[0]['changed_by']),
                         (ACTOR, '199999999999', ACTOR))

    def test_unknown_assignment_is_rejected_without_changing_responsibility(self):
        path = f'instance-controls/{CONTROL}/assignment'
        response = self.post(path, {'assignee_id': '199999999998'})
        self.assertEqual(response.status_code, 422, response.json)
        current = self.client.get('/api/v1/' + path).json
        self.assertEqual(current['permissions']['assignee_id'], ACTOR)
        with self.store.transaction() as s:
            self.assertEqual(s.all('SELECT * FROM grc_assignment_events'), [])
