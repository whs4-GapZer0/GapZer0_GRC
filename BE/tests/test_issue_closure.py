"""POST /issues/{issueId}/closure and closure_eligibility on the real migration chain.

An Issue closes when it is pending_retest, a retest of it passed, and no
exception linked to it is in progress; a closed Issue never reopens.
"""
import tempfile
import unittest
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import domain_service
from app import create_app
from auth import AuthenticatedActor
from gapzero.auth import Caller
from domain_store import Store
from gapzero.errors import ApiProblem
from gapzero.evidence import service as evidence_service
from seed_demo import seed_demo
import test_framework_repository as pg
from test_framework_api import validate_schema


class SqliteClosureTest(unittest.TestCase):
    def test_local_sqlite_demo_answers_postgres_required(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / "closure.sqlite3")
            store.initialize_local()
            seed_demo(store)
            client = create_app(config={"TESTING": True, "LOCAL_DEMO": True, "DOMAIN_STORE": store}).test_client()
            response = client.post("/api/v1/issues/400000000001/closure", json={},
                                   headers={"Idempotency-Key": str(uuid.uuid4())})
        self.assertEqual(response.status_code, 501, response.json)
        self.assertEqual(response.json["code"], "RETEST_POSTGRES_REQUIRED")
        # The SQLite eligibility (always can_close false) is covered by test_domain_api.


@unittest.skipUnless(pg.ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class IssueClosureTest(unittest.TestCase):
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

    # -- helpers -----------------------------------------------------------

    def open_issue(self):
        self.instance = self.fixture.instance()
        control, alert = self.fixture.failure(self.instance)
        issue = self.fixture.post("/issues", {"instance_control_id": control, "alert_id": alert})
        self.assertEqual(issue.status_code, 201, issue.json)
        self.control, self.alert = control, alert
        return issue.json

    def headers(self, key=None, if_match=None):
        headers = {"Origin": "https://gapzero.test", "Idempotency-Key": key or str(uuid.uuid4())}
        if if_match is not None:
            headers["If-Match"] = if_match
        return headers

    def transition(self, issue_id, to_status):
        return self.client.post(f"/api/v1/issues/{issue_id}/status-transitions", json={"to_status": to_status},
                                headers=self.headers())

    def close(self, issue_id, body=None, key=None, if_match=None):
        return self.client.post(f"/api/v1/issues/{issue_id}/closure", json={} if body is None else body,
                                headers=self.headers(key, if_match))

    def pending_retest(self, issue_id):
        self.assertEqual(self.transition(issue_id, "in_progress").status_code, 200)
        self.assertEqual(self.transition(issue_id, "pending_retest").status_code, 200)

    def retest(self, issue_id, outcome):
        with self.factory() as db:
            db.row_factory = pg.dict_row
            return self.fixture.manual(db, issue_id, outcome)

    def passed_issue(self):
        issue = self.open_issue()
        self.pending_retest(issue["id"])
        retest = self.retest(issue["id"], "passed")
        return issue, retest

    def get(self, issue_id):
        response = self.client.get(f"/api/v1/issues/{issue_id}")
        self.assertEqual(response.status_code, 200, response.json)
        return response.json

    def row(self, issue_id):
        with self.factory() as db:
            db.row_factory = pg.dict_row
            return db.execute(
                """SELECT issue.status, issue.closed_at, issue.record_version, alert.retest_due_at, alert.resolution_state
                   FROM workflow.issues AS issue
                   LEFT JOIN workflow.verification_alerts AS alert ON alert.id = issue.alert_id
                   WHERE issue.id = %s""",
                (issue_id,),
            ).fetchone()

    def exception(self, issue_id, status, expires):
        self.exceptions = getattr(self, "exceptions", 0) + 1
        with self.factory() as db:
            db.execute(
                """INSERT INTO workflow.exceptions(id,instance_control_id,issue_id,rationale,status,expires_at)
                   VALUES (%s,%s,%s,'fixture',%s,now() + %s::interval)""",
                (f"500000000{self.exceptions:03d}", self.control, issue_id, status, expires),
            )

    def assert_not_closable(self, response, *blockers):
        self.assertEqual(response.status_code, 409, response.json)
        self.assertEqual(response.json["code"], "ISSUE_NOT_CLOSABLE")
        self.assertEqual(response.json["details"]["blockers"], list(blockers))

    def sign_in(self, email):
        with self.client.session_transaction() as session:
            session["actor"] = AuthenticatedActor(email, email, email).as_session_value()

    # -- closing -----------------------------------------------------------

    def test_passing_retest_closes_the_issue(self):
        issue, retest = self.passed_issue()
        before = self.get(issue["id"])
        self.assertEqual(before["closure_eligibility"], {"can_close": True, "passing_retest_id": retest["id"], "blockers": []})
        alert_before = self.row(issue["id"])

        closed = self.close(issue["id"], {"note": "재시험 통과 확인"})
        self.assertEqual(closed.status_code, 200, closed.json)
        validate_schema(closed.json, "Issue")
        self.assertEqual(closed.json["status"], "closed")
        self.assertIsNotNone(closed.json["closed_at"])
        self.assertEqual(closed.json["record_version"], before["record_version"] + 1)
        self.assertEqual(closed.headers["ETag"], f'"{closed.json["record_version"]}"')
        self.assertEqual(closed.json["closure_eligibility"],
                         {"can_close": False, "passing_retest_id": retest["id"], "blockers": ["issue_not_in_pending_retest"]})
        row = self.row(issue["id"])
        self.assertEqual(row["status"], "closed")
        self.assertIsNotNone(row["closed_at"])
        # The alert is left as the decided retest and the Issue creation set it.
        self.assertIsNone(alert_before["retest_due_at"])
        self.assertEqual(alert_before["resolution_state"], "resolved")
        self.assertEqual((row["retest_due_at"], row["resolution_state"]), (None, "resolved"))
        with self.factory() as db:
            event = db.execute(
                "SELECT id, summary, actor_id FROM workflow.control_events WHERE type='issue_status_changed' AND subject_id=%s ORDER BY occurred_at DESC LIMIT 1",
                (issue["id"],),
            ).fetchone()
        self.assertEqual(event[0], f"issue-status-{issue['id']}-{closed.json['record_version']}")
        self.assertEqual(event[1], "개선과제 종결 (재시험 대기 → 종결): 재시험 통과 확인")
        self.assertEqual(event[2], pg.ACTOR)

    def test_without_a_passing_retest_the_issue_cannot_close(self):
        issue = self.open_issue()
        self.pending_retest(issue["id"])
        self.assert_not_closable(self.close(issue["id"]), "no_passing_retest")
        self.assertEqual(self.get(issue["id"])["closure_eligibility"],
                         {"can_close": False, "passing_retest_id": None, "blockers": ["no_passing_retest"]})
        # A failed retest reopens remediation; it is not a passing retest either.
        self.retest(issue["id"], "failed")
        self.assert_not_closable(self.close(issue["id"]), "no_passing_retest", "issue_not_in_pending_retest")
        self.assertEqual(self.row(issue["id"])["status"], "in_progress")

    def test_open_and_in_progress_issues_cannot_close(self):
        issue = self.open_issue()
        self.assert_not_closable(self.close(issue["id"]), "no_passing_retest", "issue_not_in_pending_retest")
        self.assertEqual(self.transition(issue["id"], "in_progress").status_code, 200)
        self.assert_not_closable(self.close(issue["id"]), "no_passing_retest", "issue_not_in_pending_retest")
        self.assertEqual(self.row(issue["id"])["status"], "in_progress")

    def test_exception_in_progress_blocks_closing_but_an_expired_one_does_not(self):
        issue, _ = self.passed_issue()
        self.exception(issue["id"], "active", "-1 day")  # approved but expired: not in progress
        self.assertTrue(self.get(issue["id"])["closure_eligibility"]["can_close"])

        self.exception(issue["id"], "pending_approval", "30 days")
        self.assert_not_closable(self.close(issue["id"]), "exception_workstream_active")
        with self.factory() as db:
            db.execute("UPDATE workflow.exceptions SET status='rejected' WHERE issue_id=%s AND status='pending_approval'", (issue["id"],))

        self.exception(issue["id"], "active", "30 days")
        self.assert_not_closable(self.close(issue["id"]), "exception_workstream_active")
        self.assertEqual(self.get(issue["id"])["closure_eligibility"]["blockers"], ["exception_workstream_active"])
        with self.factory() as db:
            db.execute("UPDATE workflow.exceptions SET expires_at=now() - interval '1 minute' WHERE issue_id=%s", (issue["id"],))

        self.assertEqual(self.close(issue["id"]).status_code, 200)

    def test_only_the_issue_assignee_may_close(self):
        issue, _ = self.passed_issue()
        self.sign_in("reviewer@example.test")
        denied = self.close(issue["id"])
        self.assertEqual(denied.status_code, 403, denied.json)
        self.assertEqual(denied.json["code"], "ASSIGNEE_REQUIRED")
        self.assertEqual(self.row(issue["id"])["status"], "resolved")

    def test_if_match_must_name_the_current_version(self):
        issue, _ = self.passed_issue()
        version = self.get(issue["id"])["record_version"]
        stale = self.close(issue["id"], if_match=f'"{version - 1}"')
        self.assertEqual(stale.status_code, 412, stale.json)
        self.assertEqual(stale.json["code"], "ISSUE_VERSION_MISMATCH")
        self.assertEqual(self.row(issue["id"])["status"], "resolved")
        self.assertEqual(self.close(issue["id"], if_match=f'"{version}"').status_code, 200)

    def test_idempotency_key_replays_the_response_and_rejects_another_body(self):
        issue, _ = self.passed_issue()
        key = str(uuid.uuid4())
        first = self.close(issue["id"], {"note": "확인"}, key=key)
        replay = self.close(issue["id"], {"note": "확인"}, key=key)
        self.assertEqual(first.status_code, 200, first.json)
        self.assertEqual(replay.status_code, 200, replay.json)
        self.assertEqual(replay.json, first.json)
        self.assertEqual(self.row(issue["id"])["record_version"], first.json["record_version"])
        reused = self.close(issue["id"], {"note": "다른 메모"}, key=key)
        self.assertEqual(reused.status_code, 409, reused.json)
        self.assertEqual(reused.json["code"], "IDEMPOTENCY_KEY_REUSED")

    def test_request_fields_are_validated(self):
        issue, _ = self.passed_issue()
        for body in ({"status": "closed"}, {"note": 3}, {"note": "x" * 2001}):
            response = self.close(issue["id"], body)
            self.assertEqual(response.status_code, 422, response.json)
            self.assertEqual(response.json["code"], "INVALID_ISSUE_CLOSURE_REQUEST")
        missing_key = self.client.post(f"/api/v1/issues/{issue['id']}/closure", json={}, headers={"Origin": "https://gapzero.test"})
        self.assertEqual(missing_key.status_code, 422, missing_key.json)
        self.assertEqual(missing_key.json["code"], "IDEMPOTENCY_KEY_REQUIRED")
        self.assertEqual(self.close("400000000999").status_code, 404)

    # -- a closed Issue never reopens --------------------------------------

    def test_a_closed_issue_accepts_no_further_work(self):
        issue, _ = self.passed_issue()
        self.assertEqual(self.close(issue["id"]).status_code, 200)

        self.assert_not_closable(self.close(issue["id"]), "issue_not_in_pending_retest")
        for target in ("in_progress", "pending_retest"):
            reopened = self.transition(issue["id"], target)
            self.assertEqual(reopened.status_code, 409, reopened.json)
            self.assertEqual(reopened.json["code"], "INVALID_ISSUE_TRANSITION")
        with self.factory() as db:
            db.row_factory = pg.dict_row
            with self.assertRaises(ApiProblem) as manual:
                self.fixture.manual(db, issue["id"], "passed")
        self.assertEqual((manual.exception.status, manual.exception.code), (409, "ISSUE_NOT_PENDING_RETEST"))
        with self.factory() as db:
            db.row_factory = pg.dict_row
            with self.assertRaises(ApiProblem) as automated:
                self.fixture.automated(db, issue["id"])
        self.assertEqual((automated.exception.status, automated.exception.code), (409, "ISSUE_NOT_PENDING_RETEST"))

        converted = self.fixture.post("/issues", {"instance_control_id": self.control, "alert_id": self.alert,
                                                  "existing_issue_id": issue["id"]})
        self.assertEqual(converted.status_code, 409, converted.json)

        with self.factory() as db:
            db.row_factory = pg.dict_row
            with self.assertRaises(ApiProblem) as upload:
                evidence_service.authorize_upload(db, {"instance_control_id": self.control, "retest_issue_id": issue["id"]},
                                                  Caller(pg.ACTOR, "Admin"))
        self.assertEqual((upload.exception.status, upload.exception.code), (409, "ISSUE_CLOSED"))

        reassigned = self.client.post(f"/api/v1/issues/{issue['id']}/assignment", json={"assignee_id": pg.REVIEWER},
                                      headers=self.headers())
        self.assertEqual(reassigned.status_code, 409, reassigned.json)
        self.assertEqual(reassigned.json["code"], "ISSUE_CLOSED")
        self.assertEqual(self.row(issue["id"])["status"], "closed")

    def test_retest_evidence_and_assignment_stay_open_before_closing(self):
        issue, _ = self.passed_issue()
        with self.factory() as db:
            db.row_factory = pg.dict_row
            evidence_service.authorize_upload(db, {"instance_control_id": self.control, "retest_issue_id": issue["id"]},
                                              Caller(pg.ACTOR, "Admin"))
        reassigned = self.client.post(f"/api/v1/issues/{issue['id']}/assignment", json={"assignee_id": pg.REVIEWER},
                                      headers=self.headers())
        self.assertEqual(reassigned.status_code, 200, reassigned.json)

    # -- closure_eligibility and other calculations ------------------------

    def test_list_issues_computes_eligibility_with_one_batch_query(self):
        issue, retest = self.passed_issue()
        with self.factory() as db:
            db.execute(
                """INSERT INTO workflow.issues(id,instance_control_id,title,status,owner_id)
                   VALUES ('400000000901',%s,'Second issue','open',%s)""",
                (self.control, pg.ACTOR),
            )
        real = domain_service.issue_closure.eligibility
        with patch.object(domain_service.issue_closure, "eligibility", side_effect=real) as counted:
            listing = self.client.get("/api/v1/issues?instance_control_id=" + self.control)
        self.assertEqual(listing.status_code, 200, listing.json)
        validate_schema(listing.json, "IssuePage")
        self.assertEqual(counted.call_count, 1)
        self.assertEqual(sorted(counted.call_args.args[1]), sorted([issue["id"], "400000000901"]))
        by_id = {item["id"]: item["closure_eligibility"] for item in listing.json["data"]}
        self.assertEqual(by_id[issue["id"]], {"can_close": True, "passing_retest_id": retest["id"], "blockers": []})
        self.assertEqual(by_id["400000000901"],
                         {"can_close": False, "passing_retest_id": None, "blockers": ["no_passing_retest", "issue_not_in_pending_retest"]})

    def test_closing_lowers_open_issue_counts_and_keeps_the_control_state(self):
        issue, _ = self.passed_issue()
        instance_id = self.instance["id"]

        def counts():
            overview = self.client.get(f"/api/v1/instances/{instance_id}/overview")
            self.assertEqual(overview.status_code, 200, overview.json)
            detail = self.client.get(f"/api/v1/instances/{instance_id}")
            self.assertEqual(detail.status_code, 200, detail.json)
            return overview.json["issues"]["open"], detail.json["instance_summary"]["open_issues"]

        def state():
            with self.factory() as db:
                return db.execute(
                    "SELECT operational_state, state_group FROM grc.instance_control_states(%s) WHERE instance_control_id=%s",
                    (datetime.now(timezone.utc), self.control),
                ).fetchone()

        self.assertEqual(counts(), (1, 1))
        passed_resolved = state()
        self.assertEqual(self.close(issue["id"]).status_code, 200)
        self.assertEqual(counts(), (0, 0))
        self.assertEqual(state(), passed_resolved)


if __name__ == "__main__":
    unittest.main()
