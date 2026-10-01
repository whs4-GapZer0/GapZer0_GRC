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
