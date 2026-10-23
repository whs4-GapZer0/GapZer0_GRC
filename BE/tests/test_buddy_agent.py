"""비서냥 agent pieces without a database: masking, the rule planner, page context cleaning, guideline search."""
import unittest

from gapzero.buddy import guards
from gapzero.buddy.agent import pages, rules
from gapzero.buddy.agent.masking import Masker
from gapzero.buddy.guideline import search as guideline


class MaskingTest(unittest.TestCase):
    def test_internal_names_become_stable_tokens_and_come_back(self):
        masker = Masker(["치뽀 채용관리 플랫폼(가상)", "육은서"], ["육은서", "김동료"])
        text = "TVM-C-01은(는) chibbo-prod-db와 10.0.3.15에서 실패했고 담당은 육은서, 치뽀 계정 123456789012, CON-C-02.5 규칙"
        masked = masker.mask(text)
        for secret in ("chibbo-prod-db", "10.0.3.15", "육은서", "치뽀", "123456789012"):
            self.assertNotIn(secret, masked)
        for public in ("TVM-C-01", "CON-C-02.5"):
            self.assertIn(public, masked)
        self.assertEqual(masker.mask("chibbo-prod-db"), "⟦HOST1⟧")  # same value, same token
        self.assertEqual(masker.unmask(masked), guards.normalize(text))
        self.assertEqual(masker.unknown_tokens("⟦HOST1⟧ ⟦HOST7⟧"), ["⟦HOST7⟧"])

    def test_korean_particles_do_not_hide_identifiers(self):
        found = guards.detect_internal("chibbo-prod-db와 example.com에 db.corp.local로 arn:aws:iam::123456789012:user/x를")
        self.assertEqual(found["hostname"][:2], ["example.com", "chibbo-prod-db"])
        self.assertIn("db.corp.local", found["internal_domain"])
        self.assertEqual(guards.detect_internal("Anywhere-IPv4 규칙과 log4j-core 2.14"), {})


class RulePlannerTest(unittest.TestCase):
    def tools(self, question, context=None, brief=None, focus=()):
        return [(step["tool"], step["args"]) for step in rules.plan(question, context or {"page": "overview"}, brief, list(focus))]

    def test_plans_follow_the_question_and_the_screen(self):
        self.assertEqual(self.tools("이 화면에서 연결 불안정한 거?", {"page": "internal_management"})[:2],
                         [("page_context", {}), ("connection_health", {})])
        self.assertIn(("control_guide", {"control_key": "IAM-C-03"}), self.tools("iam-c-03 왜 실패했어?"))
        self.assertIn(("public_lookup", {"id": "cve:CVE-2017-10271"}), self.tools("CVE-2017-10271 어떻게 막아?"))
        self.assertIn(("work_queue", {"filter": "overdue"}), self.tools("이번 주 기한 정리해 줘"))
        control = {"page": "control", "instance_control_id": "090001000001"}
        brief = {"records": {"guide": {"control_key": "SNS-C-01"}}}
        planned = self.tools("이 통제 증적 기준이 뭐야?", control, brief)
        self.assertIn(("control_guide", {"instance_control_id": "090001000001"}), planned)
        self.assertIn(("guideline_search", {"query": "이 통제 증적 기준이 뭐야?", "control_key": "SNS-C-01"}), planned)
        self.assertEqual(self.tools("아까 그거 이 화면 기준으로", {"page": "overview"}, None, ["IAM-C-03"])[0][0], "page_context")


class PageContextTest(unittest.TestCase):
    def test_only_known_keys_with_strict_formats_survive(self):
        cleaned = pages.clean_context({"page": "control", "instance_control_id": "090001000001", "evidence_id": "1; drop",
                                       "control_key": "iam-c-03", "tab": "test", "title": " 제목 ", "extra": "x"})
        self.assertEqual(cleaned, {"page": "control", "instance_control_id": "090001000001", "control_key": "IAM-C-03", "tab": "test", "title": "제목"})
        self.assertEqual(pages.clean_context("nope"), {"page": "other"})


class GuidelineSearchTest(unittest.TestCase):
    def test_every_control_is_indexed_with_a_docs_anchor(self):
        index = guideline.index()
        self.assertEqual(len(index["controls"]), 121)
        for key, entry in index["controls"].items():
            self.assertTrue(entry["url"].startswith("https://docs.whs4-gapzer0.kro.kr/controls/") and entry["url"].endswith("#" + key.lower()), key)
            self.assertTrue(entry["implementation"] and entry["evidence"], key)
        self.assertRegex(index["source"]["commit"], r"^[0-9a-f]{40}$")

    def test_search_finds_controls_terms_and_how_to(self):
        self.assertEqual(guideline.search("SNS-C-01 네트워크 접근", limit=1)[0]["control"], "SNS-C-01")
        self.assertIn("Control Class", guideline.search("Control Class가 뭐야", limit=1)[0]["title"])
        self.assertTrue(guideline.search("자가 진단 평가 기준", limit=1)[0]["url"].startswith("https://docs.whs4-gapzer0.kro.kr/self-assessment/"))
        self.assertIn("IAM-C-01", guideline.controls_for("퇴사한 사람 계정이 남아 있어"))
        self.assertTrue(all(hit["control"] == "CON-C-01" for hit in guideline.search("백업", control_key="CON-C-01")))


if __name__ == "__main__":
    unittest.main()
