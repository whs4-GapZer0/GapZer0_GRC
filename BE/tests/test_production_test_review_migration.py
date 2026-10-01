"""Production-only Test & Review template migration contracts."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "database" / "migrations" / "0019_publish_eunsu_test_review_definitions.sql"


class ProductionTestReviewMigrationContractTest(unittest.TestCase):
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

    def test_migration_keeps_executed_revision_immutable(self) -> None:
        sql = MIGRATION.read_text(encoding="utf-8")

        self.assertIn("FROM testing.test_runs AS run", sql)
        self.assertIn("changed.revision_no + 1", sql)
        self.assertIn("ORDER BY definition.id, revision.revision_no DESC, revision.id DESC", sql)
        self.assertIn("jsonb_array_length(revision.manual_checklist) > 0", sql)


if __name__ == "__main__":
    unittest.main()
