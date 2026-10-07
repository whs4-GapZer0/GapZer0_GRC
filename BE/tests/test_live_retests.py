"""A retest re-runs the control's existing live verification (real migration chain).

"재시험 요청" (POST /issues/{issueId}/status-transitions to pending_retest) runs
the same immutable snapshot as the control's explicit verification save and
records its judgment as the Issue's retest.  POST /issues/{issueId}/
verification-retests does the same for an Issue already in pending_retest.
Providers and object storage are faked; everything else is PostgreSQL.
"""
import json
import unittest
import uuid
from contextlib import contextmanager
from unittest.mock import patch

from auth import AuthenticatedActor
from botocore.exceptions import EndpointConnectionError
from gapzero.verification import live, snapshots
import test_framework_repository as pg
from test_framework_api import validate_schema


def observation(judgment, target="fixture-target", summary="fixture"):
    return {"source": "fixture", "target": target, "reference": "fixture", "observed_at": "2026-10-06T00:00:00Z",
            "judgment": judgment, "summary": summary}


@unittest.skipUnless(pg.ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class LiveRetestTest(unittest.TestCase):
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

        self.observations = [observation("passed")]
        self.calls = 0
        self.collector_enabled = True
        self.mode = None

        def collector():
            self.calls += 1
            return list(self.observations)

        self.collector = collector
        patches = [
            patch("gapzero.db.transaction", transaction),
            patch.object(snapshots.storage, "put_bytes", return_value="fixture-s3-version"),
            patch.object(live, "has_instance_collector", return_value=False),
            patch.object(live, "all_active_instance_collector_controls", return_value=set()),
            patch.object(live, "collect_for_instance", return_value=[]),
            patch.object(live, "instance_collection_mode", side_effect=lambda *_: self.mode),
            # The fixture control may have a published profile whose declared
            # sources the stand-in collector does not emit; the contract has
            # its own tests (test_source_contract).
            patch.object(live, "source_contract_gaps", return_value=[]),
        ]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    # -- helpers -----------------------------------------------------------

    def open_issue(self):
        instance = self.fixture.instance()
        control, alert = self.fixture.failure(instance)
        issue = self.fixture.post("/issues", {"instance_control_id": control, "alert_id": alert})
        self.assertEqual(issue.status_code, 201, issue.json)
        with self.factory() as db:
            self.control_key = db.execute(
                """SELECT common.control_key FROM grc.instance_controls AS control
                   JOIN catalog.common_controls AS common ON common.id = control.common_control_id
                   WHERE control.id = %s""",
                (control,),
            ).fetchone()[0]
        self.assertNotIn(self.control_key, live.COLLECTORS)
        return issue.json, control

    @contextmanager
    def collector_for_control(self):
        with patch.dict(live.COLLECTORS, {self.control_key: (self.collector,)}):
            yield

    def post(self, path, body=None, key=None):
        headers = {"Origin": "https://gapzero.test", "Idempotency-Key": key or str(uuid.uuid4())}
        return self.client.post("/api/v1" + path, json=body, headers=headers)

    def request_retest(self, issue_id, key=None):
        self.assertEqual(self.post(f"/issues/{issue_id}/status-transitions", {"to_status": "in_progress"}).status_code, 200)
        return self.post(f"/issues/{issue_id}/status-transitions", {"to_status": "pending_retest"}, key)

    def query(self, statement, params=()):
        with self.factory() as db:
            db.row_factory = pg.dict_row
            return db.execute(statement, params).fetchall()

    def context(self, issue_id):
        response = self.client.get(f"/api/v1/issues/{issue_id}/retest-context")
        self.assertEqual(response.status_code, 200, response.json)
        return response.json

    def sign_in(self, email):
        with self.client.session_transaction() as session:
            session["actor"] = AuthenticatedActor(email, email, email).as_session_value()

    # -- 재시험 요청 runs the existing verification --------------------------

    def test_passing_rerun_is_the_retest_and_the_issue_can_close(self):
        issue, control = self.open_issue()
        with self.collector_for_control():
            self.assertTrue(self.context(issue["id"])["live_verification"])
            response = self.request_retest(issue["id"])
        self.assertEqual(response.status_code, 200, response.json)
        validate_schema(response.json, "Issue")
        self.assertEqual(response.headers["ETag"], f'"{response.json["record_version"]}"')
        self.assertEqual(response.json["status"], "pending_retest")
        self.assertTrue(response.json["closure_eligibility"]["can_close"])
        retest = response.json["retest"]
        validate_schema(retest, "Retest")
        self.assertEqual(retest["outcome"], "passed")
        self.assertEqual(retest["executed_by"], pg.ACTOR)
        self.assertTrue(retest["conclusion"].startswith("기존 검증 재실행 · 자동 수집 1건: 통과 1"))
        self.assertEqual(self.calls, 1)

        # The retest's run is the snapshot the verification wrote, and the snapshot is its evidence.
        [snapshot] = self.query(
            """SELECT snapshot.test_run_id, snapshot.evidence_version_id, version.metadata
               FROM testing.live_verification_snapshots AS snapshot
               JOIN evidence.evidence_versions AS version ON version.id = snapshot.evidence_version_id
               WHERE snapshot.instance_control_id = %s""",
            (control,),
        )
        self.assertEqual(snapshot["metadata"]["collection_trigger"], "retest")
        [stored] = self.query("SELECT test_run_id FROM workflow.retests WHERE id=%s", (retest["id"],))
        self.assertEqual(stored["test_run_id"], snapshot["test_run_id"])
        self.assertIn(snapshot["evidence_version_id"], retest["evidence_version_ids"])
        [alert] = self.query("SELECT alert.retest_due_at FROM workflow.issues AS issue JOIN workflow.verification_alerts AS alert ON alert.id=issue.alert_id WHERE issue.id=%s", (issue["id"],))
        self.assertIsNone(alert["retest_due_at"])
        history = self.client.get(f"/api/v1/issues/{issue['id']}/retests")
        self.assertEqual([item["id"] for item in history.json["data"]], [retest["id"]])

        closed = self.post(f"/issues/{issue['id']}/closure", {})
        self.assertEqual(closed.status_code, 200, closed.json)
        self.assertEqual(closed.json["status"], "closed")

    def assert_rerun_reopens(self, judgment):
        issue, _ = self.open_issue()
        self.observations = [observation("passed", "a"), observation(judgment, "b", "여전히 문제")]
        with self.collector_for_control():
            response = self.request_retest(issue["id"])
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json["status"], "in_progress")
        self.assertEqual(response.headers["ETag"], f'"{response.json["record_version"]}"')
        self.assertEqual(response.json["retest"]["outcome"], judgment)
        self.assertIn("b: 여전히 문제", response.json["retest"]["conclusion"])
        [row] = self.query("SELECT status FROM workflow.issues WHERE id=%s", (issue["id"],))
        self.assertEqual(row["status"], "in_progress")
        # Back in progress, the next 재시험 요청 runs the verification again.
        self.observations = [observation("passed")]
        with self.collector_for_control():
            again = self.post(f"/issues/{issue['id']}/status-transitions", {"to_status": "pending_retest"})
        self.assertEqual(again.status_code, 200, again.json)
        self.assertEqual((again.json["status"], again.json["retest"]["outcome"]), ("pending_retest", "passed"))

    def test_failed_rerun_reopens_the_issue(self):
        self.assert_rerun_reopens("failed")

    def test_inconclusive_rerun_reopens_the_issue(self):
        self.assert_rerun_reopens("inconclusive")

    def test_replayed_request_returns_the_saved_retest_without_collecting_again(self):
        issue, _ = self.open_issue()
        key = str(uuid.uuid4())
        with self.collector_for_control():
            first = self.request_retest(issue["id"], key)
            again = self.post(f"/issues/{issue['id']}/status-transitions", {"to_status": "pending_retest"}, key)
        self.assertEqual(first.status_code, 200, first.json)
        self.assertEqual(again.status_code, 200, again.json)
        self.assertEqual(again.json["retest"], first.json["retest"])
        self.assertEqual(self.calls, 1)
        self.assertEqual(len(self.query("SELECT id FROM workflow.retests WHERE issue_id=%s", (issue["id"],))), 1)

    def test_control_without_a_collector_only_moves_to_pending_retest(self):
        issue, _ = self.open_issue()
        self.assertFalse(self.context(issue["id"])["live_verification"])
        response = self.request_retest(issue["id"])
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json["status"], "pending_retest")
        self.assertIsNone(response.json["retest"])
        self.assertEqual(self.calls, 0)
        [alert] = self.query("SELECT alert.retest_due_at FROM workflow.issues AS issue JOIN workflow.verification_alerts AS alert ON alert.id=issue.alert_id WHERE issue.id=%s", (issue["id"],))
        self.assertIsNotNone(alert["retest_due_at"])
        # The hand-recorded retest is still the way for this control.
        manual = self.post(f"/issues/{issue['id']}/retests", {
            "test_definition_id": "100000000001", "outcome": "passed", "executed_at": "2026-10-01T00:00:00Z",
            "conclusion": "수동 확인", "evidence_version_ids": ["120000000000"],
        })
        self.assertEqual(manual.status_code, 201, manual.json)

    def test_storage_failure_leaves_the_issue_in_progress(self):
        issue, _ = self.open_issue()
        with self.collector_for_control(), \
             patch.object(snapshots.storage, "put_bytes", side_effect=EndpointConnectionError(endpoint_url="https://s3.invalid")):
            response = self.request_retest(issue["id"])
        self.assertEqual(response.status_code, 503, response.json)
        self.assertEqual(response.json["code"], "LIVE_VERIFICATION_STORAGE_UNAVAILABLE")
        [row] = self.query("SELECT status FROM workflow.issues WHERE id=%s", (issue["id"],))
        self.assertEqual(row["status"], "in_progress")
        self.assertEqual(self.query("SELECT id FROM workflow.retests WHERE issue_id=%s", (issue["id"],)), [])

    def test_hybrid_rerun_is_the_automated_half_and_the_manual_half_completes_it(self):
        issue, _ = self.open_issue()
        self.mode = "hybrid_collection"
        with self.collector_for_control():
            response = self.request_retest(issue["id"])
        self.assertEqual(response.status_code, 200, response.json)
        self.assertEqual(response.json["status"], "pending_retest")
        component = response.json["retest"]
        validate_schema(component, "RetestComponent")
        self.assertEqual((component["component"], component["outcome"], component["awaiting"]), ("automated", "passed", "manual"))
        progress = self.context(issue["id"])["hybrid_progress"]
        self.assertEqual(progress, {"manual_passed": False, "automated_passed": True})

        manual = self.post(f"/issues/{issue['id']}/retests", {
            "test_definition_id": component["test_definition_id"], "outcome": "passed",
            "executed_at": "2026-10-06T00:00:00Z", "conclusion": "수동 증적 확인", "evidence_version_ids": ["120000000000"],
        })
        self.assertEqual(manual.status_code, 201, manual.json)
        self.assertEqual(manual.json["outcome"], "passed")

    # -- POST /issues/{issueId}/verification-retests -------------------------

    def test_issue_already_pending_retest_reruns_the_verification(self):
        issue, _ = self.open_issue()
        # Reached pending_retest before the control had a collector.
        self.assertIsNone(self.request_retest(issue["id"]).json["retest"])
        key = str(uuid.uuid4())
        with self.collector_for_control():
            created = self.post(f"/issues/{issue['id']}/verification-retests", key=key)
            replay = self.post(f"/issues/{issue['id']}/verification-retests", key=key)
            again = self.post(f"/issues/{issue['id']}/verification-retests")
        self.assertEqual(created.status_code, 201, created.json)
        validate_schema(created.json, "Retest")
        self.assertEqual(created.json["outcome"], "passed")
        self.assertEqual(replay.status_code, 200, replay.json)
        self.assertEqual(replay.json, created.json)
        self.assertEqual(again.status_code, 409, again.json)
        self.assertEqual(again.json["code"], "PASSING_RETEST_ALREADY_RECORDED")
        self.assertEqual(self.calls, 1)

    def test_rerun_endpoint_rejects_wrong_state_missing_collector_and_non_assignee(self):
        issue, _ = self.open_issue()
        with self.collector_for_control():
            not_pending = self.post(f"/issues/{issue['id']}/verification-retests")
        self.assertEqual(not_pending.status_code, 409, not_pending.json)
        self.assertEqual(not_pending.json["code"], "ISSUE_NOT_PENDING_RETEST")

        self.request_retest(issue["id"])
        no_collector = self.post(f"/issues/{issue['id']}/verification-retests")
        self.assertEqual(no_collector.status_code, 409, no_collector.json)
        self.assertEqual(no_collector.json["code"], "LIVE_PROVIDER_NOT_CONFIGURED")

        self.sign_in("reviewer@example.test")
        with self.collector_for_control():
            denied = self.post(f"/issues/{issue['id']}/verification-retests")
        self.assertEqual(denied.status_code, 403, denied.json)
        self.assertEqual(self.calls, 0)

    def test_rerun_endpoint_rejects_a_key_used_for_another_issue(self):
        first, _ = self.open_issue()
        self.request_retest(first["id"])
        key = str(uuid.uuid4())
        with self.collector_for_control():
            created = self.post(f"/issues/{first['id']}/verification-retests", key=key)
        self.assertEqual(created.status_code, 201, created.json)
        with self.factory() as db:
            db.execute(
                """INSERT INTO workflow.issues (id, instance_control_id, title, description, owner_id, status, created_by)
                   SELECT '180001009999', instance_control_id, 'second', 'second', owner_id, 'resolved', created_by
                   FROM workflow.issues WHERE id=%s""",
                (first["id"],),
            )
        with self.collector_for_control():
            reused = self.post("/issues/180001009999/verification-retests", key=key)
        self.assertEqual(reused.status_code, 409, reused.json)
        self.assertEqual(reused.json["code"], "IDEMPOTENCY_KEY_REUSED")
        self.assertEqual(self.calls, 1)

    def test_storage_failure_on_rerun_endpoint_records_nothing(self):
        issue, _ = self.open_issue()
        self.request_retest(issue["id"])
        with self.collector_for_control(), \
             patch.object(snapshots.storage, "put_bytes", side_effect=EndpointConnectionError(endpoint_url="https://s3.invalid")):
            response = self.post(f"/issues/{issue['id']}/verification-retests")
        self.assertEqual(response.status_code, 503, response.json)
        self.assertEqual(response.json["code"], "LIVE_VERIFICATION_STORAGE_UNAVAILABLE")
        self.assertEqual(self.query("SELECT id FROM workflow.retests WHERE issue_id=%s", (issue["id"],)), [])

    def test_a_rolled_back_retest_deletes_the_snapshot_object_it_stored(self):
        issue, _ = self.open_issue()
        self.assertEqual(self.post(f"/issues/{issue['id']}/status-transitions", {"to_status": "in_progress"}).status_code, 200)
        with self.collector_for_control(), \
             patch("gapzero.retests.service._issue_resource", side_effect=RuntimeError("after the snapshot")), \
             patch("gapzero.retests.handlers.storage.delete") as delete:
            with self.assertRaises(RuntimeError):
                self.post(f"/issues/{issue['id']}/status-transitions", {"to_status": "pending_retest"})
        [key] = [call.args[0] for call in delete.call_args_list]
        self.assertTrue(key.startswith("evidence/0001/live-verification/"))
        self.assertEqual(self.query("SELECT 1 FROM testing.live_verification_snapshots"), [])
        [row] = self.query("SELECT status FROM workflow.issues WHERE id=%s", (issue["id"],))
        self.assertEqual(row["status"], "in_progress")

    def test_retest_does_not_wait_for_the_snapshot_worker_and_asks_to_retry(self):
        issue, control = self.open_issue()
        self.assertEqual(self.post(f"/issues/{issue['id']}/status-transitions", {"to_status": "in_progress"}).status_code, 200)
        # A worker run in progress holds the control's snapshot lock until it commits.
        worker = self.factory()
        self.addCleanup(worker.close)
        worker.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"live-verification-snapshot:{control}",))
        with self.collector_for_control(), \
             patch("gapzero.retests.service.LIVE_RETEST_LOCK_ATTEMPTS", 2), \
             patch("gapzero.retests.service.LIVE_RETEST_LOCK_RETRY_SECONDS", 0.01):
            busy = self.post(f"/issues/{issue['id']}/status-transitions", {"to_status": "pending_retest"})
        self.assertEqual(busy.status_code, 409, busy.json)
        self.assertEqual(busy.json["code"], "LIVE_VERIFICATION_BUSY")
        self.assertEqual(self.calls, 0)
        [row] = self.query("SELECT status FROM workflow.issues WHERE id=%s", (issue["id"],))
        self.assertEqual(row["status"], "in_progress")

        worker.rollback()  # the worker run ended
        with self.collector_for_control():
            retried = self.post(f"/issues/{issue['id']}/status-transitions", {"to_status": "pending_retest"})
        self.assertEqual(retried.status_code, 200, retried.json)
        self.assertEqual(retried.json["retest"]["outcome"], "passed")

    def test_a_held_id_allocation_lock_is_busy_too(self):
        from gapzero import ids
        issue, _ = self.open_issue()
        self.request_retest(issue["id"])
        worker = self.factory()
        self.addCleanup(worker.close)
        worker.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (ids.lock_key(ids.TEST_RUN),))
        with self.collector_for_control(), \
             patch("gapzero.retests.service.LIVE_RETEST_LOCK_ATTEMPTS", 1):
            busy = self.post(f"/issues/{issue['id']}/verification-retests")
        self.assertEqual(busy.status_code, 409, busy.json)
        self.assertEqual(busy.json["code"], "LIVE_VERIFICATION_BUSY")
        worker.rollback()

    def test_hybrid_rerun_cancels_a_queued_worker_request(self):
        issue, _ = self.open_issue()
        self.request_retest(issue["id"])
        self.queue_worker_request(issue["id"])
        self.mode = "hybrid_collection"
        with self.collector_for_control():
            half = self.post(f"/issues/{issue['id']}/verification-retests")
        self.assertEqual(half.status_code, 202, half.json)
        [request] = self.query("SELECT status FROM workflow.automated_retest_requests WHERE test_run_id='160009000001'")
        self.assertEqual(request["status"], "cancelled")

    def queue_worker_request(self, issue_id):
        with self.factory() as db:
            db.execute(
                """INSERT INTO testing.test_runs (id, instance_control_id, test_definition_revision_id, status, finding_summary)
                   SELECT '160009000001', instance_control_id, (SELECT id FROM testing.test_definition_revisions WHERE test_definition_id='100000000001'), 'planned', '자동 검증 대기'
                   FROM workflow.issues WHERE id=%s""",
                (issue_id,),
            )
            db.execute(
                """INSERT INTO workflow.automated_retest_requests (test_run_id, issue_id, test_definition_id, status, requested_by)
                   VALUES ('160009000001', %s, '100000000001', 'pending_automation', %s)""",
                (issue_id, pg.ACTOR),
            )

    def test_rerun_cancels_a_queued_worker_request(self):
        issue, _ = self.open_issue()
        self.request_retest(issue["id"])
        with self.factory() as db:
            db.execute(
                """INSERT INTO testing.test_runs (id, instance_control_id, test_definition_revision_id, status, finding_summary)
                   SELECT '160009000001', instance_control_id, (SELECT id FROM testing.test_definition_revisions WHERE test_definition_id='100000000001'), 'planned', '자동 검증 대기'
                   FROM workflow.issues WHERE id=%s""",
                (issue["id"],),
            )
            db.execute(
                """INSERT INTO workflow.automated_retest_requests (test_run_id, issue_id, test_definition_id, status, requested_by)
                   VALUES ('160009000001', %s, '100000000001', 'pending_automation', %s)""",
                (issue["id"], pg.ACTOR),
            )
        with self.collector_for_control():
            created = self.post(f"/issues/{issue['id']}/verification-retests")
        self.assertEqual(created.status_code, 201, created.json)
        [request] = self.query("SELECT status FROM workflow.automated_retest_requests WHERE test_run_id='160009000001'")
        self.assertEqual(request["status"], "cancelled")
        listed = self.client.get(f"/api/v1/issues/{issue['id']}/automated-retests")
        self.assertEqual(listed.json["data"], [])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
