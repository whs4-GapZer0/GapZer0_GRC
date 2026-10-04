"""POST /issues/{issueId}/status-transitions on the real migration chain.

Covers the open → in_progress → pending_retest hand-over, the retest due date it
records on the Issue's verification alert, and how a decided retest clears it.
"""
import unittest
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from auth import AuthenticatedActor
from gapzero.retests.service import DEFAULT_RETEST_WINDOW, complete_automated
from gapzero.verification import service as verification
import test_framework_repository as pg
from test_framework_api import validate_schema


PASSED = [{"source": "fixture", "target": "fixture", "reference": "fixture", "observed_at": "2026-10-04T00:00:00Z",
           "judgment": "passed", "summary": "통과"}]


@unittest.skipUnless(pg.ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class IssueStatusTransitionTest(unittest.TestCase):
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
        instance = self.fixture.instance()
        control, alert = self.fixture.failure(instance)
        with self.factory() as db:
            # Give the failed run stored evidence so it appears among the control's verification results.
            db.execute(
                "INSERT INTO testing.test_run_evidence(test_run_id,evidence_version_id,purpose) VALUES ('200000000001','120000000000','fixture')"
            )
        issue = self.fixture.post("/issues", {"instance_control_id": control, "alert_id": alert})
        self.assertEqual(issue.status_code, 201, issue.json)
        self.assertEqual(issue.json["status"], "open")
        return issue.json, control

    def transition(self, issue_id, body, key=None, if_match=None):
        headers = {"Origin": "https://gapzero.test", "Idempotency-Key": key or str(uuid.uuid4())}
        if if_match is not None:
            headers["If-Match"] = if_match
        return self.client.post(f"/api/v1/issues/{issue_id}/status-transitions", json=body, headers=headers)

    def pending_retest(self, issue_id, **body):
        self.assertEqual(self.transition(issue_id, {"to_status": "in_progress"}).status_code, 200)
        response = self.transition(issue_id, {"to_status": "pending_retest", **body})
        self.assertEqual(response.status_code, 200, response.json)
        return response

    def row(self, issue_id):
        with self.factory() as db:
            db.row_factory = pg.dict_row
            return db.execute(
                """SELECT issue.status, issue.record_version, alert.retest_due_at
                   FROM workflow.issues AS issue
                   LEFT JOIN workflow.verification_alerts AS alert ON alert.id = issue.alert_id
                   WHERE issue.id = %s""",
                (issue_id,),
            ).fetchone()

    def retest_due(self, control):
        with self.factory() as db:
            db.row_factory = pg.dict_row
            return verification.response(db, control)["cycle"]["status"] == "retest_due"

    def sign_in(self, email):
        with self.client.session_transaction() as session:
            session["actor"] = AuthenticatedActor(email, email, email).as_session_value()

    # -- transitions -------------------------------------------------------

    def test_open_to_in_progress_to_pending_retest_records_the_default_due_date(self):
        issue, control = self.open_issue()

        started = self.transition(issue["id"], {"to_status": "in_progress", "note": "조치 시작"})
        self.assertEqual(started.status_code, 200, started.json)
        validate_schema(started.json, "Issue")
        self.assertEqual(started.json["status"], "in_progress")
        self.assertEqual(started.headers["ETag"], f'"{started.json["record_version"]}"')
        self.assertIsNone(self.row(issue["id"])["retest_due_at"])

        before = datetime.now(timezone.utc)
        handed = self.transition(issue["id"], {"to_status": "pending_retest"})
        after = datetime.now(timezone.utc)
        self.assertEqual(handed.status_code, 200, handed.json)
        validate_schema(handed.json, "Issue")
        self.assertEqual(handed.json["status"], "pending_retest")
        self.assertEqual(handed.json["record_version"], started.json["record_version"] + 1)
        row = self.row(issue["id"])
        self.assertEqual(row["status"], "resolved")
        self.assertGreaterEqual(row["retest_due_at"], before + DEFAULT_RETEST_WINDOW - timedelta(seconds=1))
        self.assertLessEqual(row["retest_due_at"], after + DEFAULT_RETEST_WINDOW + timedelta(seconds=1))
        with self.factory() as db:
            events = db.execute(
                "SELECT summary FROM workflow.control_events WHERE type='issue_status_changed' AND subject_id=%s ORDER BY occurred_at",
                (issue["id"],),
            ).fetchall()
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0][0], "개선 조치 시작: 조치 시작")
        self.assertTrue(events[1][0].startswith("재시험 요청 (기한 "))
        self.assertTrue(self.retest_due(control))

    def test_requested_due_date_is_used_and_a_past_one_is_rejected(self):
        issue, _ = self.open_issue()
        self.assertEqual(self.transition(issue["id"], {"to_status": "in_progress"}).status_code, 200)

        past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        rejected = self.transition(issue["id"], {"to_status": "pending_retest", "retest_due_at": past})
        self.assertEqual(rejected.status_code, 422, rejected.json)
        self.assertEqual(rejected.json["code"], "INVALID_ISSUE_TRANSITION_REQUEST")
        self.assertEqual(self.row(issue["id"])["status"], "in_progress")

        due = datetime(2030, 1, 15, 9, 0, tzinfo=timezone.utc)
        accepted = self.transition(issue["id"], {"to_status": "pending_retest", "retest_due_at": "2030-01-15T18:00:00+09:00"})
        self.assertEqual(accepted.status_code, 200, accepted.json)
        self.assertEqual(self.row(issue["id"])["retest_due_at"], due)

    def test_only_the_issue_assignee_may_transition(self):
        issue, _ = self.open_issue()
        self.sign_in("reviewer@example.test")
        denied = self.transition(issue["id"], {"to_status": "in_progress"})
        self.assertEqual(denied.status_code, 403, denied.json)
        self.assertEqual(denied.json["code"], "ASSIGNEE_REQUIRED")
        self.assertEqual(self.row(issue["id"])["status"], "open")

    def test_skipping_a_state_is_a_conflict(self):
        issue, _ = self.open_issue()
        skipped = self.transition(issue["id"], {"to_status": "pending_retest"})
        self.assertEqual(skipped.status_code, 409, skipped.json)
        self.assertEqual(skipped.json["code"], "INVALID_ISSUE_TRANSITION")
        row = self.row(issue["id"])
        self.assertEqual(row["status"], "open")
        self.assertIsNone(row["retest_due_at"])

    def test_idempotency_key_replays_the_same_response_and_rejects_another_body(self):
        issue, _ = self.open_issue()
        key = str(uuid.uuid4())
        first = self.transition(issue["id"], {"to_status": "in_progress"}, key=key)
        replay = self.transition(issue["id"], {"to_status": "in_progress"}, key=key)
        self.assertEqual(first.status_code, 200, first.json)
        self.assertEqual(replay.status_code, 200, replay.json)
        self.assertEqual(replay.json, first.json)
        self.assertEqual(self.row(issue["id"])["record_version"], first.json["record_version"])

        reused = self.transition(issue["id"], {"to_status": "pending_retest"}, key=key)
        self.assertEqual(reused.status_code, 409, reused.json)
        self.assertEqual(reused.json["code"], "IDEMPOTENCY_KEY_REUSED")

    def test_stale_if_match_is_rejected(self):
        issue, _ = self.open_issue()
        stale = self.transition(issue["id"], {"to_status": "in_progress"}, if_match='"999"')
        self.assertEqual(stale.status_code, 412, stale.json)
        self.assertEqual(stale.json["code"], "ISSUE_VERSION_MISMATCH")
        current = self.transition(issue["id"], {"to_status": "in_progress"}, if_match=f'"{issue["record_version"]}"')
        self.assertEqual(current.status_code, 200, current.json)

    def test_issue_without_a_verification_alert_cannot_get_a_due_date(self):
        issue, _ = self.open_issue()
        with self.factory() as db:
            db.execute("UPDATE workflow.issues SET alert_id=NULL WHERE id=%s", (issue["id"],))
        self.assertEqual(self.transition(issue["id"], {"to_status": "in_progress"}).status_code, 200)
        rejected = self.transition(issue["id"], {"to_status": "pending_retest"})
        self.assertEqual(rejected.status_code, 422, rejected.json)
        self.assertEqual(rejected.json["code"], "ISSUE_HAS_NO_ALERT")
        self.assertEqual(self.row(issue["id"])["status"], "in_progress")

    # -- a decided retest clears the due date ------------------------------

    def test_failed_manual_retest_reopens_the_issue_and_clears_the_due_date(self):
        issue, control = self.open_issue()
        self.pending_retest(issue["id"])
        with self.factory() as db:
            db.row_factory = pg.dict_row
            self.fixture.manual(db, issue["id"], "failed")
        row = self.row(issue["id"])
        self.assertEqual(row["status"], "in_progress")
        self.assertIsNone(row["retest_due_at"])
        self.assertFalse(self.retest_due(control))

    def test_passed_manual_retest_keeps_pending_retest_and_clears_the_due_date(self):
        issue, control = self.open_issue()
        self.pending_retest(issue["id"])
        self.assertTrue(self.retest_due(control))
        with self.factory() as db:
            db.row_factory = pg.dict_row
            self.fixture.manual(db, issue["id"], "passed")
        row = self.row(issue["id"])
        self.assertEqual(row["status"], "resolved")
        self.assertIsNone(row["retest_due_at"])
        self.assertFalse(self.retest_due(control))

    def test_completed_automated_retest_clears_the_due_date(self):
        issue, control = self.open_issue()
        with self.factory() as db:
            db.execute("UPDATE testing.test_definition_revisions SET collection_mode='automated_collection' WHERE test_definition_id='100000000001'")
        self.pending_retest(issue["id"])
        with self.factory() as db:
            db.row_factory = pg.dict_row
            queued = self.fixture.automated(db, issue["id"])
            complete_automated(db, queued["id"], PASSED)
        row = self.row(issue["id"])
        self.assertEqual(row["status"], "resolved")
        self.assertIsNone(row["retest_due_at"])
        self.assertFalse(self.retest_due(control))

    def test_decided_hybrid_retest_clears_the_due_date(self):
        issue, _ = self.open_issue()
        with self.factory() as db:
            db.execute("UPDATE testing.test_definition_revisions SET collection_mode='hybrid_collection' WHERE test_definition_id='100000000001'")
        self.pending_retest(issue["id"])
        with self.factory() as db:
            db.row_factory = pg.dict_row
            self.fixture.manual(db, issue["id"], "failed")  # any failed half decides a hybrid retest
        row = self.row(issue["id"])
        self.assertEqual(row["status"], "in_progress")
        self.assertIsNone(row["retest_due_at"])

    # -- cycle status ------------------------------------------------------

    def test_cycle_status_is_retest_due_only_while_the_issue_waits_without_a_passing_retest(self):
        issue, control = self.open_issue()
        with self.factory() as db:
            db.row_factory = pg.dict_row
            response = verification.response(db, control)
            self.assertEqual(response["cycle"]["status"], "improvement_required")
            self.assertTrue(all("_retest_pending" not in item for item in response["evidence_results"]))
            # A due date left on an Issue that is not pending_retest does not count
            # (the former rule treated any due date on a failed result as retest_due).
            db.execute(
                "UPDATE workflow.verification_alerts SET retest_due_at=now() + interval '1 day' WHERE id=%s",
                (issue["alert_id"],),
            )
            self.assertEqual(verification.response(db, control)["cycle"]["status"], "improvement_required")

        self.pending_retest(issue["id"])
        with self.factory() as db:
            db.row_factory = pg.dict_row
            self.assertEqual(verification.response(db, control)["cycle"]["status"], "retest_due")
            self.fixture.manual(db, issue["id"], "passed")
        with self.factory() as db:
            db.row_factory = pg.dict_row
            # Even if a due date were left behind, a passing retest ends the wait.
            db.execute(
                "UPDATE workflow.verification_alerts SET retest_due_at=now() + interval '1 day' WHERE id=%s",
                (issue["alert_id"],),
            )
            self.assertNotEqual(verification.response(db, control)["cycle"]["status"], "retest_due")


if __name__ == "__main__":
    unittest.main()
