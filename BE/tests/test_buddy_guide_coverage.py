"""Every one of the 121 controls gets a usable 길잡이 from the reviewed playbooks."""
import re
import unittest
from datetime import datetime, timezone

from gapzero.buddy.guide import engine, locations, playbook_schema, playbooks
import test_framework_repository as pg

PRINCIPAL = {"actor_id": "010001000001", "instance_ids": ["030001000001"]}


class PlaybookFilesTest(unittest.TestCase):
    def test_reviewed_playbooks_pass_the_validator(self):
        self.assertEqual(playbook_schema.validate_all(), [])
        self.assertEqual(len(playbooks.controls()), 121)
        self.assertEqual((playbooks.seed().get("repo") or {}).get("commit"), "fe3ed5de1793a94a7f2367c6a3d1d984b1985b0c")


@unittest.skipUnless(pg.ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class GuideCoverageTest(unittest.TestCase):
    def setUp(self):
        self.fixture = pg.PostgresCatalogTest(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        with self.fixture.factory() as db:
            self.rows = [dict(zip(("control_key", "title", "domain", "objective", "evidence_requirements", "mapped_isms_p_items"), row)) for row in db.execute(
                """SELECT cc.control_key, cc.title, rev.domain, rev.objective, rev.evidence_requirements, rev.mapped_isms_p_items
                   FROM catalog.common_controls cc
                   JOIN LATERAL (SELECT r.* FROM catalog.common_control_revisions r WHERE r.common_control_id = cc.id
                                 ORDER BY r.id DESC LIMIT 1) rev ON true ORDER BY cc.control_key""").fetchall()]

    def build(self, row, run):
        control = {**row, "id": "090001000001", "instance_id": "030001000001", "instance_name": "치뽀", "frequency": "monthly",
                   "assignee_id": PRINCIPAL["actor_id"], "assignee_name": "담당자"}
        data = {"now": datetime(2026, 10, 22, 1, tzinfo=timezone.utc), "control": control, "unavailable": [], "latest_run": run,
                "findings": [], "sources": [], "locations": locations.list_for_defaults(row["control_key"]), "next_collection_at": None}
        return engine.build(data, PRINCIPAL)

    def test_every_control_explains_where_to_fix_and_how_it_is_rechecked(self):
        self.assertEqual(len(self.rows), 121)
        thin = []
        for row in self.rows:
            key = row["control_key"]
            with self.subTest(control=key):
                playbook = playbooks.controls().get(key) or {}
                self.assertTrue(playbook.get("why_it_matters"))
                self.assertTrue(playbook.get("common_reasons"))
                failed = self.build(row, {"status": "failed", "is_snapshot": False, "manual_checklist": []})
                self.assertTrue(failed["headline"].startswith(key))
                self.assertTrue(failed["steps"] and all(step["text"] for step in failed["steps"]))
                self.assertTrue(failed["verify"]["text"])
                self.assertNotRegex(" ".join([failed["verify"]["text"], *[step["text"] for step in failed["steps"]],
                                              *[problem["explain"] for problem in failed["problems"]]]), r"\{[a-z_]+\}")
                self.assertTrue(failed["criteria"])
                self.assertTrue(failed["fix_locations"], "no fix location in the seed map")
                self.assertTrue(failed["guideline"]["url"].endswith("#" + key.lower()))
                self.assertTrue(failed["guideline"]["implementation"])
                self.assertTrue(all(ref["kind"] in {"cve", "ghsa", "cwe", "prowler"} for ref in failed["references"] if ref["type"] == "public_id"))
                if row["mapped_isms_p_items"]:
                    self.assertTrue(any(ref["type"] == "isms_p" and ref["title"] for ref in failed["references"]))
                passed = self.build(row, {"status": "passed", "is_snapshot": False})
                self.assertEqual(passed["problems"], [])
                self.assertTrue(passed["criteria"])
                if len(failed["steps"]) < 2:
                    thin.append(key)
        # Generic fallbacks are allowed, but most controls should have more than one concrete step.
        self.assertLess(len(thin), 30, thin)

    def test_every_source_and_cause_fits_the_screen_contract(self):
        """The FE validates guides strictly; every playbook path must stay inside its limits."""
        row = next(item for item in self.rows if item["control_key"] == "SNS-C-01")
        checked = 0
        for source, entry in playbooks.sources().items():
            for cause in (entry.get("by_cause") or {}):
                finding = {"ordinal": 0, "source": source, "judgment": "failed" if cause == "violation" else "inconclusive", "cause": cause,
                           "target": "대상", "reference": "", "summary": "요약", "kind": None, "finding_id": None,
                           "connection_state": None, "severity": None, "setup_keys": []}
                control = {**row, "id": "090001000001", "instance_id": "030001000001", "instance_name": "치뽀", "frequency": "monthly",
                           "assignee_id": PRINCIPAL["actor_id"], "assignee_name": "담당자"}
                data = {"now": datetime(2026, 10, 22, 1, tzinfo=timezone.utc), "control": control, "unavailable": [],
                        "latest_run": {"status": finding["judgment"], "is_snapshot": True}, "snapshot": {"scan_status": "indexed"},
                        "findings": [finding], "sources": [], "locations": locations.list_for_defaults("SNS-C-01"), "next_collection_at": None}
                guide = engine.build(data, PRINCIPAL)
                with self.subTest(source=source, cause=cause):
                    self.assertLessEqual(len(guide["steps"]), 12)
                    shown = [guide["headline"], guide["verify"]["text"]] + [step["text"] for step in guide["steps"]] + \
                        [problem["explain"] for problem in guide["problems"]]
                    self.assertFalse([text for text in shown if re.search(r"\{[a-z_]+\}", text)])
                    self.assertTrue(all(len(step["text"]) <= 600 for step in guide["steps"]))
                    self.assertTrue(all(len(problem["explain"]) <= 400 and len(problem["label"]) <= 60 for problem in guide["problems"]))
                    self.assertLessEqual(len(guide["verify"]["text"]), 400)
                    self.assertLessEqual(len(guide["references"]), 30)
                    self.assertTrue(all(ref["kind"] in {"cve", "ghsa", "cwe", "prowler"} for ref in guide["references"] if ref["type"] == "public_id"))
                    self.assertTrue(all(len(ref["label"]) <= 120 and ref["url"].startswith("https://") for ref in guide["references"] if ref["type"] == "link"))
                    self.assertTrue(all(len(problem["setup_keys"]) <= 24 and len(problem["permissions"]) <= 12 for problem in guide["problems"]))
                checked += 1
        self.assertGreater(checked, 200)


if __name__ == "__main__":
    unittest.main()
