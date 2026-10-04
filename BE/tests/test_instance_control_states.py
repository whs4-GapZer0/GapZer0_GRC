"""grc.instance_control_states on the real migration chain.

The vectors live in fixtures/instance_control_state_vectors.json so a later
adapter can be checked against exactly the same facts and expectations.
FRAMEWORK_TEST_ADMIN_DSN must target a disposable local PostgreSQL with CREATEDB.
"""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest
import uuid

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row


ADMIN_DSN = os.environ.get("FRAMEWORK_TEST_ADMIN_DSN")
ROOT = Path(__file__).resolve().parents[2]
VECTORS = json.loads((Path(__file__).parent / "fixtures" / "instance_control_state_vectors.json").read_text(encoding="utf-8"))
ACTOR = "010009900001"
KST = timezone(timedelta(hours=9))
MODES = ("manual_upload", "automated_collection", "hybrid_collection")
REGISTER_COLUMNS = [
    "instance_control_id", "instance_id", "common_control_id", "control_key", "title", "domain", "owner_id",
    "latest_judgment", "latest_tested_at", "usable_evidence_count", "operational_state",
]


def _at(base, seconds):
    return None if seconds is None else base + timedelta(seconds=seconds)


@unittest.skipUnless(ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class InstanceControlStateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if conninfo_to_dict(ADMIN_DSN).get("host") not in {"127.0.0.1", "localhost", "::1"}:
            raise unittest.SkipTest("Only loopback PostgreSQL is supported")
        cls.name = "gapzero_state_test_" + uuid.uuid4().hex
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(cls.name)))
        cls.dsn = make_conninfo(ADMIN_DSN, dbname=cls.name)
        cls.base = datetime.fromisoformat(VECTORS["base_time"].replace("Z", "+00:00"))
        cls.base_day = cls.base.astimezone(KST).date()
        cls.controls = {}
        try:
            with cls.connection() as db:
                for path in sorted((ROOT / "database/migrations").glob("*.sql")):
                    db.execute(path.read_text(encoding="utf-8"))
                db.execute("INSERT INTO iam.users(id,email,display_name) VALUES (%s,'state@example.test','State tester')", (ACTOR,))
                cls.definitions = cls._publish_definitions(db)
                for index, case in enumerate(VECTORS["cases"], start=1):
                    cls.controls[case["id"]] = cls._load_case(db, index, case)
        except Exception:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(cls.name)))

    @classmethod
    def connection(cls):
        return psycopg.connect(cls.dsn, row_factory=dict_row)

    # -- fixture loading ---------------------------------------------------

    @classmethod
    def _publish_definitions(cls, db):
        """One common control per collection mode, each with a published definition."""

        rows = db.execute(
            """SELECT common.id FROM catalog.common_controls AS common
               WHERE NOT EXISTS (SELECT 1 FROM testing.test_definitions AS definition
                                 WHERE definition.common_control_id = common.id AND definition.status = 'active')
               ORDER BY common.id LIMIT 4"""
        ).fetchall()
        # The last control gets only the worker's snapshot definition, whose
        # revision keeps the column default mode exactly as _ensure_definition does.
        kinds = [(mode, f"state fixture {mode}", mode) for mode in MODES]
        kinds.append(("snapshot_only", "자동 Test & Review 스냅샷", None))
        definitions = {}
        for number, ((kind, title, mode), row) in enumerate(zip(kinds, rows), start=1):
            definition_id = f"1500990000{number:02d}"
            db.execute(
                "INSERT INTO testing.test_definitions(id,common_control_id,title,created_at) VALUES (%s,%s,%s,%s)",
                (definition_id, row["id"], title, cls.base - timedelta(days=60)),
            )
            revision = db.execute(
                """INSERT INTO testing.test_definition_revisions
                       (test_definition_id,revision_no,description,method,pass_criteria,collection_mode,created_at)
                   VALUES (%s,1,'fixture','fixture','fixture',COALESCE(%s,'manual_upload'),%s) RETURNING id""",
                (definition_id, mode, cls.base - timedelta(days=60)),
            ).fetchone()["id"]
            definitions[kind] = {"common_control_id": row["id"], "definition_id": definition_id, "revision_id": revision}
        return definitions

    @classmethod
    def _load_case(cls, db, index, case):
        base, created = cls.base, cls.base - timedelta(days=30)
        definition = cls.definitions["snapshot_only" if case.get("definition") == "snapshot_only" else case["mode"]]
        prefix = f"99{index:04d}"
        instance_id, control_id = "03" + prefix + "0001", "09" + prefix + "0001"
        db.execute("INSERT INTO grc.instances(id,instance_type,name,owner_id) VALUES (%s,'legal_entity',%s,%s)",
                   (instance_id, case["id"], ACTOR))
        db.execute(
            "INSERT INTO grc.instance_controls(id,instance_id,common_control_id,owner_id,frequency,created_at) VALUES (%s,%s,%s,%s,'monthly',%s)",
            (control_id, instance_id, definition["common_control_id"], ACTOR, created),
        )
        sequence = iter(range(1, 1000))

        def next_id(kind):
            return kind + prefix + f"{next(sequence):04d}"

        def run(status, completed, created_at):
            run_id = next_id("16")
            db.execute(
                """INSERT INTO testing.test_runs
                       (id,instance_control_id,test_definition_revision_id,executed_by,status,started_at,completed_at,created_at)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                (run_id, control_id, definition["revision_id"], ACTOR, status, completed, completed, created_at),
            )
            return run_id

        def version(asset_title, metadata=None, source_type="manual_upload", valid_until=None, submitted=created):
            asset_id, version_id = next_id("11"), next_id("12")
            db.execute(
                """INSERT INTO evidence.evidence_assets(id,asset_key,owner_instance_id,owner_id,title,source_type,classification,created_at)
                   VALUES (%s,%s,%s,%s,%s,%s,'internal',%s)""",
                (asset_id, "STATE-" + asset_id, instance_id, ACTOR, asset_title, source_type, created),
            )
            db.execute(
                """INSERT INTO evidence.evidence_versions
                       (id,evidence_asset_id,version_no,storage_reference,content_status,submitted_by,submitted_at,valid_until,metadata)
                   VALUES (%s,%s,1,%s,'available',%s,%s,%s,%s)""",
                (version_id, asset_id, "state/" + version_id, ACTOR, submitted, valid_until, json.dumps(metadata or {})),
            )
            return asset_id, version_id

        def review(version_id, decision):
            db.execute(
                "INSERT INTO evidence.evidence_version_reviews(evidence_version_id,reviewer_id,decision,reviewed_at) VALUES (%s,%s,%s,%s)",
                (version_id, ACTOR, decision, created + timedelta(days=1)),
            )

        for item in case.get("runs", []):
            completed = _at(base, item.get("completed_offset_seconds"))
            created_offset = item.get("created_offset_seconds", item.get("completed_offset_seconds", -3600))
            run_id = run(item["status"], completed, _at(base, created_offset))
            if item.get("snapshot") or item.get("snapshot_mode"):
                metadata = {"instance_collection_mode": item["snapshot_mode"]} if item.get("snapshot_mode") else {}
                _, version_id = version("snapshot", metadata, "connector", submitted=completed)
                db.execute(
                    """INSERT INTO testing.live_verification_snapshots
                           (test_run_id,instance_control_id,evidence_version_id,scheduled_for,collected_at,snapshot_sha256)
                       VALUES (%s,%s,%s,%s,%s,%s)""",
                    (run_id, control_id, version_id, completed, completed, "sha256:" + "0" * 64),
                )

        for item in case.get("evidence", []):
            valid_until = None if item.get("valid_until_offset_days") is None else cls.base_day + timedelta(days=item["valid_until_offset_days"])
            asset_id, version_id = version("linked evidence", valid_until=valid_until)
            if item.get("review"):
                review(version_id, item["review"])
            db.execute(
                """INSERT INTO evidence.control_evidence_links(id,instance_control_id,evidence_asset_id,link_mode,linked_by,linked_at)
                   VALUES (%s,%s,%s,'rolling',%s,%s)""",
                (next_id("14"), control_id, asset_id, ACTOR, created),
            )

        for item in case.get("issues", []):
            alert_id, issue_id = next_id("30"), next_id("40")
            db.execute(
                """INSERT INTO workflow.verification_alerts
                       (id,instance_control_id,source_type,source_id,source_reference,title,finding_summary,detected_at,reported_by,retest_due_at,resolution_state)
                   VALUES (%s,%s,'test_run',%s,'fixture','fixture','fixture',%s,%s,%s,'resolved')""",
                (alert_id, control_id, "fixture-" + alert_id, created, ACTOR, _at(base, item.get("retest_due_offset_seconds"))),
            )
            db.execute(
                """INSERT INTO workflow.issues
                       (id,instance_control_id,title,status,owner_id,opened_at,alert_id,workstream,created_by,updated_by)
                   VALUES (%s,%s,'fixture',%s,%s,%s,%s,%s,%s,%s)""",
                (issue_id, control_id, item["status"], ACTOR, created + timedelta(days=10), alert_id,
                 item.get("workstream", "remediation"), ACTOR, ACTOR),
            )
            if item.get("passed_retest_offset_seconds") is not None:
                executed = _at(base, item["passed_retest_offset_seconds"])
                run_id = run("passed", executed, executed)
                db.execute(
                    """INSERT INTO workflow.retests
                           (id,issue_id,test_run_id,test_definition_id,outcome,executed_at,executed_by,conclusion,created_by,created_at)
                       VALUES (%s,%s,%s,%s,'passed',%s,%s,'fixture',%s,%s)""",
                    (next_id("21"), issue_id, run_id, definition["definition_id"], executed, ACTOR, ACTOR, executed),
                )

        for item in case.get("exceptions", []):
            db.execute(
                """INSERT INTO workflow.exceptions(id,instance_control_id,rationale,status,expires_at,created_at)
                   VALUES (%s,%s,'fixture',%s,%s,%s)""",
                (next_id("50"), control_id, item["status"], _at(base, item.get("expires_offset_seconds")), created),
            )

        for item in case.get("requests", []):
            request_id = next_id("18")
            db.execute(
                """INSERT INTO evidence.evidence_requests(id,instance_control_id,assignee_id,requested_by,title,due_at,state,created_at)
                   VALUES (%s,%s,%s,%s,'fixture',%s,'open',%s)""",
                (request_id, control_id, ACTOR, ACTOR, _at(base, item["due_offset_seconds"]), created),
            )
            if item.get("submission"):
                _, version_id = version("request submission")
                db.execute(
                    """INSERT INTO evidence.evidence_request_submissions(request_id,evidence_version_id,submission_no,submitted_by,submitted_at)
                       VALUES (%s,%s,1,%s,%s)""",
                    (request_id, version_id, ACTOR, created + timedelta(days=1)),
                )
                if item["submission"] == "rejected":
                    review(version_id, "rejected")
        return control_id

    # -- vectors -----------------------------------------------------------

    def states(self, as_of):
        with self.connection() as db:
            return {row["instance_control_id"]: row for row in db.execute(
                "SELECT * FROM grc.instance_control_states(%s)", (as_of,)).fetchall()}

    def test_vectors(self):
        cache = {}
        for case in VECTORS["cases"]:
            with self.subTest(case=case["id"]):
                as_of = self.base + timedelta(seconds=case.get("as_of_offset_seconds", 0))
                rows = cache.setdefault(as_of, self.states(as_of))
                row = rows[self.controls[case["id"]]]
                self.assertEqual(row["operational_state"], case["expected_state"])
                self.assertEqual(row["state_group"], case["expected_group"])
                self.assertEqual(VECTORS["groups"][row["operational_state"]], row["state_group"])

    def test_every_control_has_exactly_one_state_and_group(self):
        rows = list(self.states(self.base).values())
        with self.connection() as db:
            total = db.execute("SELECT count(*) AS n FROM grc.instance_controls").fetchone()["n"]
            listed = db.execute("SELECT count(*) AS n, count(DISTINCT instance_control_id) AS d FROM grc.instance_control_states(%s)",
                                (self.base,)).fetchone()
        self.assertEqual(listed["n"], total)
        self.assertEqual(listed["d"], total)
        groups = {"healthy": 0, "needs_attention": 0, "testing": 0}
        for row in rows:
            self.assertIn(row["operational_state"], VECTORS["states"])
            self.assertEqual(row["state_group"], VECTORS["groups"][row["operational_state"]])
            groups[row["state_group"]] += 1
        self.assertEqual(sum(groups.values()), total)

    def test_collector_only_controls_match_the_python_effective_mode(self):
        """Python returns no mode for a collector-only control and does not treat it as manual."""

        from gapzero.verification.snapshots import effective_collection_mode

        expected = {
            "18_rule_snapshot_mode_overrides_published_manual": "automated_collection",
            "24_snapshot_only_definition_collector_passed_without_evidence": None,
            "26_snapshot_only_definition_without_snapshot_requires_evidence": None,
            "27_published_manual_wins_over_collector_snapshot_without_mode": "manual_upload",
        }
        with self.connection() as db:
            for case_id, mode in expected.items():
                control_id = self.controls[case_id]
                # The published mode exactly as verification/service.py:control() selects it.
                published = db.execute(
                    """SELECT revision.collection_mode
                       FROM grc.instance_controls AS control
                       JOIN testing.test_definitions AS definition ON definition.common_control_id = control.common_control_id
                       JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
                       WHERE control.id = %s AND definition.status = 'active' AND definition.title <> '자동 Test & Review 스냅샷'
                       ORDER BY revision.revision_no DESC, revision.id DESC LIMIT 1""",
                    (control_id,),
                ).fetchone()
                with self.subTest(case=case_id):
                    self.assertEqual(effective_collection_mode(db, control_id, published and published["collection_mode"]), mode)

    # -- compatibility of the existing views ---------------------------------

    def test_register_view_keeps_its_columns_and_reads_the_function_now(self):
        with self.connection() as db:
            columns = [row["column_name"] for row in db.execute(
                """SELECT column_name FROM information_schema.columns
                   WHERE table_schema='grc' AND table_name='v_instance_control_register' ORDER BY ordinal_position""").fetchall()]
            self.assertEqual(columns, REGISTER_COLUMNS)
            view = db.execute("SELECT * FROM grc.v_instance_control_register ORDER BY instance_control_id").fetchall()
            function = db.execute(
                f"SELECT {', '.join(REGISTER_COLUMNS)} FROM grc.instance_control_states(now()) ORDER BY instance_control_id").fetchall()
        self.assertEqual(view, function)

    def test_dependent_coverage_views_still_aggregate_the_register(self):
        # The views read the register at now(), so this control's facts are dated
        # relative to the real clock rather than the vectors' base_time.
        instance_id, control_id = "039988000001", "099988000001"
        manual = self.definitions["manual_upload"]
        with self.connection() as db:
            db.execute("INSERT INTO grc.instances(id,instance_type,name,owner_id) VALUES (%s,'legal_entity','coverage',%s)", (instance_id, ACTOR))
            db.execute("INSERT INTO grc.instance_controls(id,instance_id,common_control_id,owner_id,frequency,created_at) VALUES (%s,%s,%s,%s,'monthly',now() - interval '3 days')",
                       (control_id, instance_id, manual["common_control_id"], ACTOR))
            db.execute("""INSERT INTO testing.test_runs(id,instance_control_id,test_definition_revision_id,executed_by,status,started_at,completed_at,created_at)
                          VALUES ('169988000001',%s,%s,%s,'passed',now() - interval '1 day',now() - interval '1 day',now() - interval '1 day')""",
                       (control_id, manual["revision_id"], ACTOR))
            db.execute("""INSERT INTO evidence.evidence_assets(id,asset_key,owner_instance_id,owner_id,title,source_type,classification)
                          VALUES ('119988000001','STATE-COVERAGE',%s,%s,'coverage','manual_upload','internal')""", (instance_id, ACTOR))
            db.execute("""INSERT INTO evidence.evidence_versions(id,evidence_asset_id,version_no,storage_reference,content_status,submitted_by,submitted_at)
                          VALUES ('129988000001','119988000001',1,'state/coverage','available',%s,now() - interval '2 days')""", (ACTOR,))
            db.execute("""INSERT INTO evidence.evidence_version_reviews(evidence_version_id,reviewer_id,decision,reviewed_at)
                          VALUES ('129988000001',%s,'accepted',now() - interval '2 days')""", (ACTOR,))
            db.execute("""INSERT INTO evidence.control_evidence_links(id,instance_control_id,evidence_asset_id,link_mode,linked_by,linked_at)
                          VALUES ('149988000001',%s,'119988000001','rolling',%s,now() - interval '2 days')""", (control_id, ACTOR))
        with self.connection() as db:
            coverage = db.execute(
                "SELECT total_controls, passed_controls, usable_evidence_controls FROM grc.v_instance_coverage WHERE instance_id=%s",
                (instance_id,),
            ).fetchone()
            domain = db.execute(
                "SELECT total_controls, passed_controls FROM grc.v_instance_domain_coverage WHERE instance_id=%s", (instance_id,),
            ).fetchone()
            state = db.execute("SELECT operational_state FROM grc.v_instance_control_register WHERE instance_control_id=%s",
                               (control_id,)).fetchone()["operational_state"]
        self.assertEqual(coverage, {"total_controls": 1, "passed_controls": 1, "usable_evidence_controls": 1})
        self.assertEqual(domain, {"total_controls": 1, "passed_controls": 1})
        self.assertEqual(state, "operating")

    def test_usable_versions_view_is_the_function_at_now(self):
        with self.connection() as db:
            view = db.execute("SELECT * FROM evidence.v_usable_versions ORDER BY evidence_asset_id").fetchall()
            function = db.execute("SELECT * FROM evidence.usable_versions_at(now()) ORDER BY evidence_asset_id").fetchall()
            at_base = db.execute("SELECT count(*) AS n FROM evidence.usable_versions_at(%s)", (self.base,)).fetchone()["n"]
        self.assertEqual(view, function)
        self.assertGreater(at_base, 0)


if __name__ == "__main__":
    unittest.main()
