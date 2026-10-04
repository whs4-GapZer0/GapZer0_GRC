"""Production-only Test & Review template migration contracts."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import unittest
import uuid


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "database" / "migrations" / "0019_publish_eunsu_test_review_definitions.sql"
CADENCE_MIGRATION = ROOT / "database" / "migrations" / "0021_schedule_eunsu_live_verification_controls.sql"
PUBLISHED_CADENCE_MIGRATION = ROOT / "database" / "migrations" / "0022_align_instance_control_cadences_to_published_plan.sql"
CADENCE_FOLLOW_UP_MIGRATION = ROOT / "database" / "migrations" / "0023_reconcile_published_cadence_followups.sql"
CON_C_07_MIGRATION = ROOT / "database" / "migrations" / "0024_publish_con_c_07_aws_backup_verification.sql"
ISA_CHECKLIST_MIGRATION = ROOT / "database" / "migrations" / "0025_publish_isa_test_review_checklists.sql"
CHIBBO_POLICY_PRESENCE_RETARGET_MIGRATION = ROOT / "database" / "migrations" / "0028_retarget_chibbo_gov_c_02_policy_presence.sql"
IEM_C_04_MIGRATION = ROOT / "database" / "migrations" / "0029_publish_iem_c_04_flow_log_verification.sql"
IAM_C_03_MIGRATION = ROOT / "database" / "migrations" / "0029_publish_iam_c_03_personnel_iam_lifecycle.sql"
INF_E_02_MIGRATION = ROOT / "database" / "migrations" / "0025_publish_inf_e_02_google_drive_document_verification.sql"
IAM_LIVE_IDENTITY_MIGRATION = ROOT / "database" / "migrations" / "0031_reconcile_iam_live_identity_definitions.sql"
IEM_C_04_AWS_MIGRATION = ROOT / "database" / "migrations" / "0034_publish_iem_c_04_aws_flow_log_only.sql"
IEM_ENTRA_FREE_MIGRATION = ROOT / "database" / "migrations" / "0035_publish_iem_entra_free_definitions.sql"
PHY_C_03_MIGRATION = ROOT / "database" / "migrations" / "0040_publish_phy_c_03_test_review_definition.sql"
PHY_C_03_QUESTION_IDS = (
    "PHY-C-03-AQ-D-01", "PHY-C-03-AQ-I-01", "PHY-C-03-AQ-I-02", "PHY-C-03-AQ-O-01", "PHY-C-03-AQ-O-02",
)
ADMIN_DSN = os.environ.get("FRAMEWORK_TEST_ADMIN_DSN")


class ProductionTestReviewMigrationContractTest(unittest.TestCase):
    def test_connector_controls_created_after_catalog_setup_receive_the_published_cadence(self) -> None:
        sql = CADENCE_MIGRATION.read_text(encoding="utf-8")

        self.assertIn("instance_control.frequency = 'ad_hoc'", sql)
        self.assertIn("WHEN 'PHY-C-01' THEN 'quarterly'", sql)
        for control_key in (
            "CON-C-01", "INF-C-01", "IEM-C-01", "IEM-C-05", "IEM-C-06", "IEM-C-07",
            "PHY-C-01", "TVM-C-01", "SUP-C-02", "SUP-C-06", "SUP-E-04",
        ):
            self.assertIn(f"'{control_key}'", sql)

    def test_connector_scope_is_published_without_the_development_seed(self) -> None:
        sql = MIGRATION.read_text(encoding="utf-8")

        expected_modes = {
            "CON-C-01": "hybrid_collection",
            "INF-C-01": "automated_collection",
            "INF-E-01": "automated_collection",
            "IEM-C-01": "automated_collection",
            "IEM-C-05": "automated_collection",
            "IEM-C-06": "automated_collection",
            "IEM-C-07": "automated_collection",
            "PHY-C-01": "hybrid_collection",
            "TVM-C-01": "automated_collection",
            "SUP-C-02": "hybrid_collection",
            "SUP-C-06": "automated_collection",
            "SUP-E-04": "hybrid_collection",
        }
        for control_key, collection_mode in expected_modes.items():
            self.assertIn(f"('{control_key}',", sql)
            self.assertIn(collection_mode, sql)

        self.assertNotIn("database/seeds", sql)
        self.assertIn("INSERT INTO testing.test_definitions", sql)

    def test_published_plan_migration_keeps_each_item_cadence_distinct(self) -> None:
        sql = PUBLISHED_CADENCE_MIGRATION.read_text(encoding="utf-8")

        for control_key, frequency in {
            "INF-C-01": "weekly",
            "SUP-C-02": "event_driven",
            "SUP-C-06": "monthly",
            "TVM-C-01": "daily",
            "PHY-C-01": "quarterly",
            "IEM-E-01": "monthly",
        }.items():
            self.assertIn(f"('{control_key}', '{frequency}')", sql)
        self.assertIn("instance_control.frequency IS DISTINCT FROM cadence.frequency", sql)

    def test_con_c_07_is_published_as_a_daily_automated_backup_resource_check(self) -> None:
        sql = CON_C_07_MIGRATION.read_text(encoding="utf-8")

        self.assertIn("('CON-C-07', '150002700013', 'automated_collection'", sql)
        self.assertIn("AWS Backup 보호 리소스", sql)
        self.assertIn("SET frequency = 'daily'", sql)
        self.assertIn("FROM testing.test_runs AS run", sql)
        self.assertIn("instance_control.frequency IS DISTINCT FROM 'daily'", sql)

    def test_migration_keeps_executed_revision_immutable(self) -> None:
        sql = MIGRATION.read_text(encoding="utf-8")

        self.assertIn("FROM testing.test_runs AS run", sql)
        self.assertIn("changed.revision_no + 1", sql)
        self.assertIn("ORDER BY definition.id, revision.revision_no DESC, revision.id DESC", sql)
        self.assertIn("jsonb_array_length(revision.manual_checklist) > 0", sql)

    def test_follow_up_migration_corrects_already_deployed_cadence_defaults(self) -> None:
        sql = CADENCE_FOLLOW_UP_MIGRATION.read_text(encoding="utf-8")

        for control_key, frequency in {
            "IAM-C-01": "daily",
            "IAM-C-02": "daily",
            "IAM-E-01": "daily",
            "IAM-E-02": "daily",
            "SUP-E-04": "ad_hoc",
        }.items():
            self.assertIn(f"('{control_key}', '{frequency}')", sql)
        self.assertIn("instance_control.frequency IS DISTINCT FROM cadence.frequency", sql)

    def test_isa_checklists_are_published_without_the_development_seed(self) -> None:
        sql = ISA_CHECKLIST_MIGRATION.read_text(encoding="utf-8")

        for number in range(1, 6):
            control_key = f"ISA-C-0{number}"
            self.assertIn(f"('{control_key}', '15000290000{number}'", sql)
            self.assertIn(f"'{control_key}-AQ-I-01'", sql)
            self.assertIn(f"'{control_key}-AQ-O-01'", sql)
        self.assertNotIn("database/seeds", sql.split("CREATE TEMP TABLE")[1])
        self.assertIn("INSERT INTO testing.test_definitions", sql)
        # Executed revisions stay immutable; authored values are never overwritten.
        self.assertIn("FROM testing.test_runs AS run", sql)
        self.assertIn("latest.revision_no + 1", sql)
        self.assertIn("ORDER BY definition.id, revision.revision_no DESC, revision.id DESC", sql)
        self.assertIn("jsonb_array_length(coalesce(revision.manual_checklist, '[]'::jsonb)) > 0", sql)

    def test_chibbo_policy_presence_schedule_is_monthly_and_does_not_fan_out(self) -> None:
        sql = CHIBBO_POLICY_PRESENCE_RETARGET_MIGRATION.read_text(encoding="utf-8")

        self.assertIn("common_control.control_key = 'GOV-C-02'", sql)
        self.assertIn("instance_control.instance_id = '033957805657'", sql)
        self.assertIn("SET frequency = 'monthly'", sql)
        self.assertIn("IS DISTINCT FROM 'monthly'", sql)

    def test_con_c_07_is_published_as_a_daily_automated_backup_resource_check(self) -> None:
        sql = CON_C_07_MIGRATION.read_text(encoding="utf-8")

        self.assertIn("('CON-C-07', '150002700013', 'automated_collection'", sql)
        self.assertIn("AWS Backup 보호 리소스", sql)
        self.assertIn("SET frequency = 'daily'", sql)
        self.assertIn("FROM testing.test_runs AS run", sql)
        self.assertIn("instance_control.frequency IS DISTINCT FROM 'daily'", sql)

    def test_iem_c_04_is_published_as_a_daily_automated_flow_log_check(self) -> None:
        sql = IEM_C_04_MIGRATION.read_text(encoding="utf-8")

        self.assertIn("('IEM-C-04', '150002700014', 'automated_collection'", sql)
        self.assertIn("CloudWatch Logs Insights와 Azure Flow Log", sql)
        self.assertIn("FROM testing.test_runs AS run", sql)
        self.assertIn("SET frequency = 'daily'", sql)
        self.assertIn("instance_control.frequency IS DISTINCT FROM 'daily'", sql)

    def test_iam_l_01_wazuh_collection_health_is_scheduled_daily(self) -> None:
        sql = (ROOT / "database" / "migrations" / "0032_schedule_iam_l_01_daily_collection.sql").read_text(encoding="utf-8")

        self.assertIn("control.control_key = 'IAM-L-01'", sql)
        self.assertIn("SET frequency = 'daily'", sql)
        self.assertIn("instance_control.frequency IS DISTINCT FROM 'daily'", sql)

    def test_iem_c_04_active_definition_requires_only_aws_flow_logs(self) -> None:
        sql = IEM_C_04_AWS_MIGRATION.read_text(encoding="utf-8")

        self.assertIn("'IEM-C-04',\n        '150002700014'", sql)
        self.assertIn("AWS VPC Flow Log", sql)
        self.assertNotIn("Azure", sql.split("VALUES", 1)[1])
        # Revisions already referenced by Test Runs are versioned, not rewritten.
        self.assertIn("FROM testing.test_runs AS run", sql)
        self.assertIn("changed.revision_no + 1", sql)

    def test_iem_c_01_and_c_05_definitions_no_longer_require_graph_sign_ins(self) -> None:
        sql = IEM_ENTRA_FREE_MIGRATION.read_text(encoding="utf-8")
        plan = sql.split("VALUES", 1)[1].split(";", 1)[0]

        self.assertIn("'IEM-C-01',\n        '150002700004'", plan)
        self.assertIn("'IEM-C-05',\n        '150002700005'", plan)
        self.assertIn("AWS CloudTrail", plan)
        self.assertIn("디렉터리 감사", plan)
        self.assertNotIn("sign-in", plan)
        self.assertIn("FROM testing.test_runs AS run", sql)

    def test_supplier_live_collectors_are_scheduled_daily(self) -> None:
        sql = (ROOT / "database" / "migrations" / "0033_schedule_supplier_live_collectors_daily.sql").read_text(encoding="utf-8")

        self.assertIn("control.control_key IN ('SUP-C-02', 'SUP-E-04')", sql)
        self.assertIn("SET frequency = 'daily'", sql)
        self.assertIn("instance_control.frequency IS DISTINCT FROM 'daily'", sql)

    def test_iam_c_03_and_iem_c_04_use_distinct_test_definition_ids(self) -> None:
        iem_sql = IEM_C_04_MIGRATION.read_text(encoding="utf-8")
        iam_sql = IAM_C_03_MIGRATION.read_text(encoding="utf-8")

        self.assertIn("'150002700014'", iem_sql)
        self.assertIn("'150002700016'", iam_sql)
        self.assertNotIn("'150002700014'", iam_sql)

    def test_inf_e_02_is_published_as_a_daily_google_drive_document_check(self) -> None:
        sql = INF_E_02_MIGRATION.read_text(encoding="utf-8")

        self.assertIn("'INF-E-02'", sql)
        self.assertIn("'automated_collection'", sql)
        self.assertIn("개인정보_처리현황표", sql)
        self.assertIn("정보보호및개인정보보호_정책서", sql)
        self.assertIn("FROM testing.test_runs AS run", sql)
        self.assertIn("instance_control.frequency IS DISTINCT FROM 'daily'", sql)

    def test_iam_live_identity_definitions_replace_the_retired_collection_contract(self) -> None:
        sql = IAM_LIVE_IDENTITY_MIGRATION.read_text(encoding="utf-8")

        for control_key in ("IAM-C-01", "IAM-E-01"):
            self.assertIn(f"'{control_key}'", sql)
        self.assertIn("'automated_collection'", sql)
        self.assertIn("FROM testing.test_runs AS run", sql)
        self.assertIn("changed.revision_no + 1", sql)
        self.assertIn("Entra ID 신원·자격증명 연결 일일 점검", sql)

    def test_phy_c_03_is_published_as_a_hybrid_checklist_without_the_development_seed(self) -> None:
        self.assertTrue(PHY_C_03_MIGRATION.exists())
        sql = PHY_C_03_MIGRATION.read_text(encoding="utf-8")

        self.assertIn("('PHY-C-03', '150003300001'", sql)
        self.assertIn("'hybrid_collection'", sql)
        self.assertNotIn("'manual_upload'", sql)
        for question_id in PHY_C_03_QUESTION_IDS:
            self.assertIn(f"'{question_id}'", sql)
        for perspective in ("'Design'", "'Implementation'", "'Operating Effectiveness'"):
            self.assertIn(perspective, sql)
        self.assertNotIn("database/seeds", sql.split("CREATE TEMP TABLE")[1])
        self.assertIn("INSERT INTO testing.test_definitions", sql)
        # Executed revisions stay immutable; authored values are never overwritten.
        self.assertIn("FROM testing.test_runs AS run", sql)
        self.assertIn("latest.revision_no + 1", sql)
        self.assertIn("ORDER BY definition.id, revision.revision_no DESC, revision.id DESC", sql)
        self.assertIn("jsonb_array_length(coalesce(revision.manual_checklist, '[]'::jsonb)) > 0", sql)
        # The snapshot worker's neutral templates count as "not authored".
        for generic in (
            "'관리대장 자동 판정 + 필요 시 수동 증적 검토'",
            "'주기 실행 API 조회 및 JSON 스냅샷 보관'",
            "revision.sample = '현재 접근 가능한 대상 전체'",
            "'항목별 PASS/FAIL 기준은 검증 기획 산출물의 상세 기준%'",
            "'실패가 없고, 수집 불가 또는 권한 거부가 없는 경우 통과'",
            "'관리대장·문서 판정 규칙(sheet_rules)을 적용한 기본 재시험 템플릿.'",
            "'%의 연결된 보안 제공자 관측값을 고정 증적으로 보관합니다.'",
        ):
            self.assertIn(generic, sql)
        # A worker snapshot definition is ignored by the verification view until retitled.
        self.assertIn("definition.title IS DISTINCT FROM control.control_key || ' · ' || control.title", sql)


@unittest.skipUnless(ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class PhyC03MigrationPostgresTest(unittest.TestCase):
    """Run 0040 on the real migration chain, before and after the snapshot worker."""

    ACTOR = "010003300001"
    INSTANCE = "030003300001"
    CONTROL = "090003300001"
    TEST_RUN = "160003300001"

    def setUp(self) -> None:
        import psycopg
        from psycopg import sql
        from psycopg.conninfo import conninfo_to_dict, make_conninfo

        if conninfo_to_dict(ADMIN_DSN).get("host") not in {"127.0.0.1", "localhost", "::1"}:
            self.skipTest("Only loopback PostgreSQL is supported")
        self.psycopg, self.sql = psycopg, sql
        self.name = "gapzero_phy_c_03_migration_test_" + uuid.uuid4().hex
        with psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.name)))
        self.addCleanup(self.drop_database)
        self.dsn = make_conninfo(ADMIN_DSN, dbname=self.name)
        with self.connection() as db:
            for path in sorted((ROOT / "database/migrations").glob("*.sql")):
                if path != PHY_C_03_MIGRATION:
                    db.execute(path.read_text(encoding="utf-8"))
            db.execute("INSERT INTO iam.users(id,email,display_name) VALUES (%s,'facility@example.test','Facility owner')", (self.ACTOR,))
            db.execute("INSERT INTO grc.instances(id,instance_type,name) VALUES (%s,'legal_entity','Facility scope')", (self.INSTANCE,))
            db.execute("""INSERT INTO grc.instance_controls(id,instance_id,common_control_id,owner_id,frequency)
                          SELECT %s,%s,id,%s,'quarterly' FROM catalog.common_controls WHERE control_key='PHY-C-03'""",
                       (self.CONTROL, self.INSTANCE, self.ACTOR))

    def connection(self):
        from psycopg.rows import dict_row

        return self.psycopg.connect(self.dsn, row_factory=dict_row)

    def drop_database(self) -> None:
        with self.psycopg.connect(ADMIN_DSN, autocommit=True) as db:
            db.execute(self.sql.SQL("DROP DATABASE {} WITH (FORCE)").format(self.sql.Identifier(self.name)))

    def migrate(self) -> None:
        with self.connection() as db:
            db.execute(PHY_C_03_MIGRATION.read_text(encoding="utf-8"))

    def scheduled_control(self, db):
        from gapzero.verification import snapshots

        row = db.execute(
            """SELECT control.id, control.instance_id, control.common_control_id, common.control_key,
                      common.title, control.frequency, control.created_at
               FROM grc.instance_controls AS control
               JOIN catalog.common_controls AS common ON common.id = control.common_control_id
               WHERE control.id = %s""",
            (self.CONTROL,),
        ).fetchone()
        return snapshots.ScheduledControl(**row)

    def record_run(self, db, revision_id: int) -> None:
        at = datetime(2026, 10, 4, 0, 0, tzinfo=timezone.utc)
        db.execute(
            """INSERT INTO testing.test_runs
                   (id, instance_control_id, test_definition_revision_id, executed_by, status, finding_summary, started_at, completed_at)
               VALUES (%s, %s, %s, %s, 'passed', '자동 수집 Test & Review 스냅샷: 1건 (passed)', %s, %s)""",
            (self.TEST_RUN, self.CONTROL, revision_id, self.ACTOR, at, at),
        )

    def definitions(self, db):
        return db.execute(
            """SELECT definition.id, definition.title
               FROM testing.test_definitions AS definition
               JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
               WHERE control.control_key = 'PHY-C-03' AND definition.status = 'active'"""
        ).fetchall()

    def revisions(self, db, definition_id: str):
        return db.execute(
            """SELECT id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist
               FROM testing.test_definition_revisions WHERE test_definition_id = %s ORDER BY revision_no""",
            (definition_id,),
        ).fetchall()

    def assert_published(self, revision) -> None:
        self.assertEqual(revision["collection_mode"], "hybrid_collection")
        self.assertEqual([item["question_id"] for item in revision["manual_checklist"]], list(PHY_C_03_QUESTION_IDS))
        self.assertTrue(revision["method"].startswith("공급자 관리대장의 클라우드 데이터센터 보안 인증 자동 판정"))
        self.assertTrue(revision["sample"].startswith("관리대장의 클라우드 데이터센터 공급자 전건"))
        self.assertTrue(revision["pass_criteria"].startswith("PASS: 클라우드 데이터센터 공급자의 보안 인증"))

    def test_empty_database_receives_the_reserved_definition_and_first_revision(self) -> None:
        with self.connection() as db:
            self.assertEqual(self.definitions(db), [])

        self.migrate()
        self.migrate()  # Re-running publishes nothing new.

        with self.connection() as db:
            definitions = self.definitions(db)
            self.assertEqual([row["id"] for row in definitions], ["150003300001"])
            self.assertTrue(definitions[0]["title"].startswith("PHY-C-03 · "))
            revisions = self.revisions(db, "150003300001")
        self.assertEqual([row["revision_no"] for row in revisions], [1])
        self.assert_published(revisions[0])

    def test_executed_worker_template_receives_a_successor_revision(self) -> None:
        from gapzero.verification import snapshots

        with self.connection() as db:
            control = self.scheduled_control(db)
            snapshots._ensure_published_definition(db, control)
            revision_id = snapshots._ensure_definition(db, control)
            self.record_run(db, revision_id)
            [definition] = self.definitions(db)
            [before] = self.revisions(db, definition["id"])
        self.assertEqual(before["collection_mode"], "manual_upload")
        self.assertEqual(before["manual_checklist"], [])

        self.migrate()
        self.migrate()

        with self.connection() as db:
            self.assertEqual(self.definitions(db), [definition])
            revisions = self.revisions(db, definition["id"])
            referenced = db.execute(
                "SELECT test_definition_revision_id FROM testing.test_runs WHERE id = %s", (self.TEST_RUN,)
            ).fetchone()["test_definition_revision_id"]
            # The worker keeps writing snapshots against the newest revision.
            latest = snapshots._ensure_definition(db, self.scheduled_control(db))
        self.assertEqual([row["revision_no"] for row in revisions], [1, 2])
        self.assertEqual(revisions[0], before)
        self.assertEqual(referenced, before["id"])
        self.assert_published(revisions[1])
        self.assertEqual(latest, revisions[1]["id"])

    def test_executed_snapshot_only_definition_is_retitled_and_versioned(self) -> None:
        from gapzero.verification import snapshots

        with self.connection() as db:
            revision_id = snapshots._ensure_definition(db, self.scheduled_control(db))
            self.record_run(db, revision_id)
            [definition] = self.definitions(db)
        self.assertEqual(definition["title"], snapshots.SNAPSHOT_DEFINITION_TITLE)

        self.migrate()

        with self.connection() as db:
            [retitled] = self.definitions(db)
            revisions = self.revisions(db, definition["id"])
        self.assertEqual(retitled["id"], definition["id"])
        self.assertTrue(retitled["title"].startswith("PHY-C-03 · "))
        self.assertEqual([row["revision_no"] for row in revisions], [1, 2])
        self.assertEqual(revisions[0]["method"], "주기 실행 API 조회 및 JSON 스냅샷 보관")
        self.assert_published(revisions[1])

    def test_unexecuted_authored_values_are_kept_and_the_rest_corrected_in_place(self) -> None:
        with self.connection() as db:
            db.execute(
                """INSERT INTO testing.test_definitions (id, common_control_id, title)
                   SELECT '150001000901', id, 'PHY-C-03 · authored' FROM catalog.common_controls WHERE control_key = 'PHY-C-03'"""
            )
            db.execute(
                """INSERT INTO testing.test_definition_revisions
                       (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
                   VALUES ('150001000901', 1, '담당자가 작성한 설명', '담당자가 작성한 방법', '현재 접근 가능한 대상 전체',
                           '실패가 없고, 수집 불가 또는 권한 거부가 없는 경우 통과', 'manual_upload', %s::jsonb)""",
                (json.dumps([{"question_id": "PHY-C-03-OWN-01", "perspective": "Design", "question": "작성된 질문"}], ensure_ascii=False),),
            )

        self.migrate()

        with self.connection() as db:
            [revision] = self.revisions(db, "150001000901")
        self.assertEqual(revision["revision_no"], 1)
        self.assertEqual(revision["description"], "담당자가 작성한 설명")
        self.assertEqual(revision["method"], "담당자가 작성한 방법")
        self.assertEqual([item["question_id"] for item in revision["manual_checklist"]], ["PHY-C-03-OWN-01"])
        self.assertTrue(revision["sample"].startswith("관리대장의 클라우드 데이터센터 공급자 전건"))
        self.assertTrue(revision["pass_criteria"].startswith("PASS: "))
        self.assertEqual(revision["collection_mode"], "hybrid_collection")


if __name__ == "__main__":
    unittest.main()
