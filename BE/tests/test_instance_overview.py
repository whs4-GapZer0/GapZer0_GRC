"""GET /instances/{instanceId}/overview.

PostgreSQL cases use the real migration chain (FRAMEWORK_TEST_ADMIN_DSN); the
SQLite case checks the local-demo refusal.
"""
import tempfile
import unittest
from pathlib import Path

from app import create_app
from domain_store import Store
from gapzero.evidence import service as evidence_service
from seed_demo import seed_demo
import test_framework_repository as pg
from test_framework_api import validate_schema


class SqliteOverviewTest(unittest.TestCase):
    def test_local_sqlite_demo_answers_postgres_required(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / "overview.sqlite3")
            store.initialize_local()
            seed_demo(store)
            client = create_app(config={"TESTING": True, "LOCAL_DEMO": True, "DOMAIN_STORE": store}).test_client()
            response = client.get("/api/v1/instances/030001000001/overview")
        self.assertEqual(response.status_code, 501, response.json)
        self.assertEqual(response.json["code"], "OVERVIEW_POSTGRES_REQUIRED")


@unittest.skipUnless(pg.ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class PostgresOverviewTest(unittest.TestCase):
    def setUp(self):
        self.fixture = pg.PostgresCatalogTest("test_catalog_and_workflow_share_canonical_instances")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.client, self.factory = self.fixture.client, self.fixture.factory
        self.instance = self.fixture.instance()
        with self.factory() as db:
            db.row_factory = pg.dict_row
            self.controls = {row["control_key"]: row for row in db.execute(
                """SELECT ic.id, cc.control_key,
                          (SELECT revision.id FROM testing.test_definitions AS definition
                           JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
                           WHERE definition.common_control_id = cc.id AND definition.status = 'active'
                           ORDER BY revision.revision_no DESC, revision.id DESC LIMIT 1) AS revision_id
                   FROM grc.instance_controls AS ic JOIN catalog.common_controls AS cc ON cc.id = ic.common_control_id
                   WHERE ic.instance_id = %s""", (self.instance["id"],)).fetchall()}
        self.sequence = 0

    # -- fact helpers --------------------------------------------------------

    def next_id(self, kind):
        self.sequence += 1
        return f"{kind}77{self.sequence:08d}"

    def record_run(self, key, status, snapshot_mode=None):
        control = self.controls[key]
        run_id = self.next_id("16")
        with self.factory() as db:
            db.execute(
                """INSERT INTO testing.test_runs
                       (id,instance_control_id,test_definition_revision_id,executed_by,status,started_at,completed_at,created_at)
                   VALUES (%s,%s,%s,%s,%s,now()-interval '1 day',now()-interval '1 day',now()-interval '1 day')""",
                (run_id, control["id"], control["revision_id"], pg.ACTOR, status),
            )
            if snapshot_mode:
                asset_id, version_id = self.next_id("11"), self.next_id("12")
                db.execute(
                    """INSERT INTO evidence.evidence_assets(id,asset_key,owner_instance_id,owner_id,title,source_type,classification)
                       VALUES (%s,%s,%s,%s,'snapshot','connector','internal')""",
                    (asset_id, "OVERVIEW-SNAPSHOT-" + asset_id, self.instance["id"], pg.ACTOR),
                )
                db.execute(
                    """INSERT INTO evidence.evidence_versions(id,evidence_asset_id,version_no,storage_reference,content_status,submitted_by,submitted_at,metadata)
                       VALUES (%s,%s,1,%s,'available',%s,now()-interval '1 day',%s::jsonb)""",
                    (version_id, asset_id, "overview/" + version_id, pg.ACTOR, '{"instance_collection_mode": "%s"}' % snapshot_mode),
                )
                db.execute(
                    """INSERT INTO testing.live_verification_snapshots
                           (test_run_id,instance_control_id,evidence_version_id,scheduled_for,collected_at,snapshot_sha256)
                       VALUES (%s,%s,%s,now()-interval '1 day',now()-interval '1 day',%s)""",
                    (run_id, control["id"], version_id, "sha256:" + "0" * 64),
                )
        return run_id

    def usable_evidence(self, key):
        control = self.controls[key]
        asset_id, version_id = self.next_id("11"), self.next_id("12")
        with self.factory() as db:
            db.execute(
                """INSERT INTO evidence.evidence_assets(id,asset_key,owner_instance_id,owner_id,title,source_type,classification)
                   VALUES (%s,%s,%s,%s,'policy','manual_upload','internal')""",
                (asset_id, "OVERVIEW-" + asset_id, self.instance["id"], pg.ACTOR),
            )
            db.execute(
                """INSERT INTO evidence.evidence_versions(id,evidence_asset_id,version_no,storage_reference,content_status,submitted_by,submitted_at)
                   VALUES (%s,%s,1,%s,'available',%s,now()-interval '2 days')""",
                (version_id, asset_id, "overview/" + version_id, pg.ACTOR),
            )
            db.execute(
                "INSERT INTO evidence.evidence_version_reviews(evidence_version_id,reviewer_id,decision,reviewed_at) VALUES (%s,%s,'accepted',now()-interval '2 days')",
                (version_id, pg.REVIEWER),
            )
            db.execute(
                """INSERT INTO evidence.control_evidence_links(id,instance_control_id,evidence_asset_id,link_mode,linked_by,linked_at)
                   VALUES (%s,%s,%s,'rolling',%s,now()-interval '2 days')""",
                (self.next_id("14"), control["id"], asset_id, pg.ACTOR),
            )

    def issue(self, key, status, severity="medium", retest_due=None):
        control = self.controls[key]
        alert_id, issue_id = self.next_id("30"), self.next_id("40")
        with self.factory() as db:
            db.execute(
                """INSERT INTO workflow.verification_alerts
                       (id,instance_control_id,source_type,source_id,source_reference,title,finding_summary,detected_at,reported_by,retest_due_at,resolution_state)
                   VALUES (%s,%s,'test_run',%s,'fixture','fixture','fixture',now()-interval '3 days',%s,%s,'resolved')""",
                (alert_id, control["id"], "overview-" + alert_id, pg.ACTOR, retest_due),
            )
            db.execute(
                """INSERT INTO workflow.issues(id,instance_control_id,title,status,owner_id,opened_at,alert_id,severity,workstream,created_by,updated_by)
                   VALUES (%s,%s,'fixture',%s,%s,now()-interval '3 days',%s,%s,'remediation',%s,%s)""",
                (issue_id, control["id"], status, pg.ACTOR, alert_id, severity, pg.ACTOR, pg.ACTOR),
            )

    def overview(self, client=None):
        response = (client or self.client).get(f"/api/v1/instances/{self.instance['id']}/overview")
        self.assertEqual(response.status_code, 200, response.json)
        validate_schema(response.json, "InstanceOverview")
        return response.json

    # -- tests ---------------------------------------------------------------

    def test_overview_counts_follow_the_state_function_and_compliance(self):
        self.record_run("GOV-C-01", "passed")
        self.usable_evidence("GOV-C-01")                       # manual with usable evidence
        self.record_run("GOV-C-03", "passed")                         # manual without evidence
        self.record_run("GOV-C-04", "passed", "automated_collection")  # automated: out of the coverage denominator
        self.record_run("GOV-C-05", "passed", "hybrid_collection")     # hybrid: stays in the denominator
        self.record_run("GOV-C-06", "failed")
        self.record_run("GOV-C-07", "blocked")                        # neither passed nor failed: pending
        self.issue("GOV-C-06", "resolved", "high", retest_due=pg.datetime.now(pg.timezone.utc) - pg.timedelta(hours=1))
        self.issue("GOV-C-08", "open", "low")
        self.issue("GOV-C-09", "closed", "critical")

        overview = self.overview()
        self.assertNotIn("next_review_window", overview)
        with self.factory() as db:
            db.row_factory = pg.dict_row
            total = db.execute("SELECT count(*) AS n FROM grc.instance_controls WHERE instance_id=%s", (self.instance["id"],)).fetchone()["n"]
            modes = {row["instance_control_id"]: row["collection_mode"] for row in db.execute(
                "SELECT * FROM grc.instance_control_collection_modes(now())").fetchall()}
            evidence = evidence_service.summary(db, instance_id=self.instance["id"])

        linked = overview["linked_instance_controls"]
        self.assertEqual(linked["total"], total)
        self.assertEqual(linked["healthy"] + linked["needs_attention"] + linked["testing"], total)

        metric = overview["coverage"]["metrics"][0]
        self.assertEqual(metric["name"], "usable_evidence_control_coverage")
        self.assertEqual(metric["numerator"], 1)
        self.assertEqual(metric["excluded_count"], len(metric["exclusions"]))
        self.assertEqual(metric["denominator"], total - metric["excluded_count"])
        excluded_ids = {item.split("(")[1].split(")")[0] for item in metric["exclusions"]}
        self.assertIn(self.controls["GOV-C-04"]["id"], excluded_ids)
        self.assertNotIn(self.controls["GOV-C-05"]["id"], excluded_ids)
        self.assertTrue(all(modes[control_id] == "automated_collection" for control_id in excluded_ids))

        compliance = overview["compliance"]
        self.assertEqual((compliance["denominator"], compliance["numerator"], compliance["failed"]), (total, 4, 1))
        tests = overview["tests"]
        self.assertEqual((tests["passed"], tests["failed"], tests["retest_due"]), (4, 1, 1))
        self.assertEqual(tests["passed"] + tests["failed"] + tests["pending"], total)

        # open = not closed: resolved (pending_retest) and open count, closed does not.
        self.assertEqual(overview["issues"], {"open": 2, "high_critical": 1, "active_exceptions": 0})
        self.assertEqual(overview["evidence"], {"due": evidence["due_requests"], "overdue": evidence["overdue_requests"],
                                                "approved": evidence["approved_evidence"]})
        self.assertGreaterEqual(overview["evidence"]["approved"], 1)

        # The overview and the existing Instance summaries report the same numbers.
        summary = self.client.get(f"/api/v1/instances/{self.instance['id']}").json["instance_summary"]
        listed = next(item for item in self.client.get("/api/v1/instances?include=instance_summary&limit=100").json["data"]
                      if item["id"] == self.instance["id"])["instance_summary"]
        for value in (summary, listed, overview["instance"]["instance_summary"]):
            self.assertEqual({key: value["compliance"][key] for key in ("numerator", "denominator", "passed", "failed", "untested", "approved_exceptions")},
                             {key: compliance[key] for key in ("numerator", "denominator", "passed", "failed", "untested", "approved_exceptions")})
            self.assertEqual(value["open_issues"], overview["issues"]["open"])

    def test_an_approved_exception_stays_in_the_compliance_denominator(self):
        self.record_run("GOV-C-06", "failed")
        with self.factory() as db:
            db.execute(
                """INSERT INTO workflow.exceptions(id,instance_control_id,rationale,status,expires_at)
                   VALUES ('507700000001',%s,'fixture','active',now()+interval '30 days')""",
                (self.controls["GOV-C-06"]["id"],),
            )
            # Still marked active but no longer in force: neither counts.
            db.execute(
                """INSERT INTO workflow.exceptions(id,instance_control_id,rationale,status,expires_at)
                   VALUES ('507700000002',%s,'fixture','active',now()-interval '1 day'),
                          ('507700000003',%s,'fixture','active',NULL)""",
                (self.controls["GOV-C-07"]["id"], self.controls["GOV-C-08"]["id"]),
            )
        overview = self.overview()
        total = overview["linked_instance_controls"]["total"]
        self.assertEqual(overview["compliance"]["denominator"], total)
        self.assertEqual(overview["compliance"]["approved_exceptions"], 1)
        self.assertEqual(overview["compliance"]["failed"], 1)
        self.assertEqual(overview["issues"]["active_exceptions"], 1)
        listed = next(item for item in self.client.get("/api/v1/instances?include=instance_summary&limit=100").json["data"]
                      if item["id"] == self.instance["id"])["instance_summary"]["compliance"]
        self.assertEqual((listed["denominator"], listed["approved_exceptions"]), (total, 1))

    def test_missing_instance_is_not_found_and_reading_matches_instance_access(self):
        missing = self.client.get("/api/v1/instances/039999999999/overview")
        self.assertEqual(missing.status_code, 404)
        with self.client.session_transaction() as session:
            session["actor"] = pg.AuthenticatedActor("reviewer@example.test", "reviewer@example.test", "reviewer@example.test").as_session_value()
        self.assertEqual(self.client.get(f"/api/v1/instances/{self.instance['id']}").status_code, 200)
        self.overview()
        anonymous = self.fixture.app.test_client()
        self.assertEqual(anonymous.get(f"/api/v1/instances/{self.instance['id']}/overview").status_code, 401)


if __name__ == "__main__":
    unittest.main()
