"""Exercise the real migration chain and SAML HTTP boundary for assignee policy."""
import unittest
from contextlib import contextmanager
from unittest.mock import patch
from datetime import datetime, timezone
from uuid import uuid4

from auth import AuthenticatedActor
from gapzero.auth import Caller
from gapzero.errors import ApiProblem
from gapzero.authorization import can_execute, can_read, require_assignee
import test_framework_repository as pg


class PolicyTest(unittest.TestCase):
    def test_authenticated_read_is_independent_of_roles_and_scope(self):
        self.assertTrue(can_read({"actor_id": "member", "roles": [], "instance_ids": []}))
        self.assertFalse(can_read({"roles": ["tenant_admin"]}))

    def test_execution_requires_the_exact_nonempty_assignee(self):
        self.assertTrue(can_execute("member", "member"))
        for actor, assignee in [("member", "other"), ("member", None), (None, None)]:
            self.assertFalse(can_execute(actor, assignee))
        with self.assertRaises(ApiProblem) as denied:
            require_assignee("member", "other")
        self.assertEqual(denied.exception.code, "ASSIGNEE_REQUIRED")


@unittest.skipUnless(pg.ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class PostgresAssigneePolicyTest(unittest.TestCase):
    def setUp(self):
        self.fixture = pg.PostgresCatalogTest("test_catalog_and_workflow_share_canonical_instances")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.client, self.factory = self.fixture.client, self.fixture.factory
        @contextmanager
        def transaction():
            with self.factory() as db:
                db.row_factory = pg.dict_row
                yield db
        patcher = patch("gapzero.db.transaction", transaction)
        patcher.start()
        self.addCleanup(patcher.stop)

    def sign_in(self, email):
        with self.client.session_transaction() as session:
            session["actor"] = AuthenticatedActor(email, email, email).as_session_value()

    def test_unassigned_control_is_visible_and_inherits_instance_assignee(self):
        instance = self.fixture.instance()
        control, _ = self.fixture.failure(instance)
        with self.factory() as db:
            db.execute("UPDATE grc.instance_controls SET owner_id=NULL WHERE id=%s", (control,))
        # The fixture chooses an unpublished control, which can lie beyond
        # the first default page in the catalog's published display order.
        response = self.client.get(f"/api/v1/instances/{instance['id']}/instance-controls?limit=100")
        self.assertEqual(response.status_code, 200, response.json)
        row = next(row for row in response.json["data"] if row["instance_control_id"] == control)
        self.assertEqual(row["owner"]["id"], pg.ACTOR)
        self.assertTrue(row["permissions"]["can_execute"])
        self.sign_in("reviewer@example.test")
        row = next(row for row in self.client.get(f"/api/v1/instances/{instance['id']}/instance-controls?limit=100").json["data"] if row["instance_control_id"] == control)
        self.assertFalse(row["permissions"]["can_execute"])

    def test_retest_read_is_global_and_execution_follows_issue_not_control_owner(self):
        issue_id = self.fixture.pending_retest_issue("automated_collection")
        with self.factory() as db:
            db.execute("UPDATE workflow.issues SET owner_id=%s WHERE id=%s", (pg.REVIEWER, issue_id))
        for suffix in ("retests", "automated-retests", "retest-context"):
            response = self.client.get(f"/api/v1/issues/{issue_id}/{suffix}")
            self.assertEqual(response.status_code, 200, response.json)
        context = self.client.get(f"/api/v1/issues/{issue_id}/retest-context").json
        self.assertFalse(context["permissions"]["can_execute"])
        body = {"test_definition_id": "100000000001"}
        # The control owner also has a legacy global administrator grant.
        self.assertEqual(self.fixture.post(f"/issues/{issue_id}/automated-retests", body).status_code, 403)
        self.sign_in("reviewer@example.test")
        queued = self.fixture.post(f"/issues/{issue_id}/automated-retests", body)
        self.assertEqual(queued.status_code, 201, queued.json)
        self.assertEqual(queued.json["requested_by"], pg.REVIEWER)

    def test_reassignment_revokes_cached_retest_execution(self):
        issue_id = self.fixture.pending_retest_issue("manual_upload")
        key = str(uuid4())
        body = {"test_definition_id": "100000000001", "outcome": "failed",
                "executed_at": datetime.now(timezone.utc).isoformat(), "conclusion": "policy regression",
                "evidence_version_ids": ["120000000000"]}
        path = f"/issues/{issue_id}/retests"
        self.assertEqual(self.fixture.post(path, body, key).status_code, 201)
        self.assertEqual(self.fixture.post(path, body, key).status_code, 200)
        changed = self.fixture.post(f"/issues/{issue_id}/assignment", {"assignee_id": pg.REVIEWER})
        self.assertEqual(changed.status_code, 200, changed.json)
        self.assertEqual(self.fixture.post(path, body, key).status_code, 403)
        self.assertEqual(self.client.get("/api/v1" + path).status_code, 200)
        with self.factory() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM workflow.retests WHERE issue_id=%s", (issue_id,)).fetchone()[0], 1)

    def test_control_assignment_is_audited_and_legacy_admin_cannot_take_it_back(self):
        instance = self.fixture.instance()
        with self.factory() as db:
            control_id = db.execute("SELECT id FROM grc.instance_controls WHERE instance_id=%s LIMIT 1", (instance["id"],)).fetchone()[0]
        path = f"/instance-controls/{control_id}/assignment"
        changed = self.fixture.post(path, {"assignee_id": pg.REVIEWER})
        self.assertEqual(changed.status_code, 200, changed.json)
        self.assertFalse(changed.json["permissions"]["can_execute"])
        self.assertEqual(self.fixture.post(path, {"assignee_id": pg.ACTOR}).status_code, 403)
        with self.factory() as db:
            event = db.execute("SELECT previous_assignee_id,assignee_id,changed_by FROM workflow.assignment_events").fetchone()
            self.assertEqual(event, (pg.ACTOR, pg.REVIEWER, pg.ACTOR))
        denied = self.fixture.post(f"/instance-controls/{control_id}/verification-snapshots", {})
        self.assertEqual(denied.status_code, 403, denied.json)

    def test_assigned_submitter_can_review_self_but_unassigned_user_cannot(self):
        instance = self.fixture.instance()
        self.fixture.failure(instance)
        with self.factory() as db:
            db.execute("INSERT INTO evidence.evidence_versions (id,evidence_asset_id,version_no,storage_reference,content_status,submitted_by,metadata) VALUES ('120000000001','110000000000',2,'policy/self-review','available',%s,jsonb_build_object('reviewer_id',%s::text))", (pg.ACTOR, pg.ACTOR))
        path = "/evidence-versions/120000000001/reviews"
        self.sign_in("reviewer@example.test")
        denied = self.fixture.post(path, {"decision": "accepted"})
        self.assertEqual(denied.status_code, 403, denied.json)
        self.sign_in("admin@example.test")
        key = str(uuid4())
        accepted = self.fixture.post(path, {"decision": "accepted"}, key)
        self.assertEqual(accepted.status_code, 201, accepted.json)
        self.assertEqual(accepted.json["reviewed_by"]["id"], pg.ACTOR)
        self.assertEqual(self.fixture.post(path, {"decision": "accepted"}, key).json, accepted.json)
        self.assertEqual(self.fixture.post(path, {"decision": "rejected", "comment": "different"}, key).status_code, 409)
        with self.factory() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM evidence.evidence_version_reviews WHERE evidence_version_id='120000000001'").fetchone()[0], 1)

    def test_requested_evidence_submission_is_delegated_without_control_ownership(self):
        from gapzero.evidence.service import authorize_upload
        instance = self.fixture.instance()
        self.fixture.failure(instance)
        with self.factory() as db:
            db.row_factory = pg.dict_row
            control_id = db.execute("SELECT id FROM grc.instance_controls WHERE instance_id=%s LIMIT 1", (instance["id"],)).fetchone()["id"]
            db.execute("INSERT INTO evidence.evidence_requests (id,instance_control_id,assignee_id,requested_by,title,request_policy,state) VALUES ('130000000001',%s,%s,%s,'delegation','policy','open')", (control_id, pg.REVIEWER, pg.ACTOR))
            form = {"instance_control_id": control_id, "evidence_request_id": "130000000001"}
            authorize_upload(db, form, Caller(pg.REVIEWER, "assignee"))
            with self.assertRaises(ApiProblem) as denied:
                authorize_upload(db, form, Caller(pg.ACTOR, "requester"))
            self.assertEqual(denied.exception.code, "ASSIGNEE_REQUIRED")
