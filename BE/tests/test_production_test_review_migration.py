"""Production-only Test & Review template migration contracts."""

from __future__ import annotations

from pathlib import Path
import unittest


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


if __name__ == "__main__":
    unittest.main()
