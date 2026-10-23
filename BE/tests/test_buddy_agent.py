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


    def test_control_keys_and_identifiers_with_a_korean_particle_are_recognised(self):
        self.assertIn(("control_guide", {"control_key": "IAM-C-03"}), self.tools("IAM-C-03은 왜 실패했어?"))
        both = self.tools("TVM-C-01이랑 IAM-C-03 중에 뭐가 더 급해?")
        self.assertIn(("control_guide", {"control_key": "TVM-C-01"}), both)
        self.assertIn(("control_guide", {"control_key": "IAM-C-03"}), both)
        self.assertIn(("work_queue", {"filter": "all"}), both)  # the queue order answers which comes first
        cve = self.tools("CVE-2017-10271을 어떻게 막아?")
        self.assertIn(("public_lookup", {"id": "cve:CVE-2017-10271"}), cve)
        self.assertNotIn("guideline_search", [tool for tool, _ in cve])  # 어떻게 + CVE is the public record, not a guideline passage

    def test_greetings_references_and_deadlines_get_their_own_plans(self):
        self.assertEqual(self.tools("안녕"), [("page_context", {})])
        for not_greeting in ("감사 준비 뭐부터 해?", "감사 일정 기한 언제야?", "하이브리드 클라우드 통제는?"):
            self.assertFalse(rules.is_greeting(not_greeting), not_greeting)  # 감사 is an audit, 하이브리드 is not 하이
        self.assertEqual(self.tools("아까 그거 말고 오늘 할 일 알려줘", focus=["IAM-C-03"]), [("work_queue", {"filter": "all"})])
        self.assertIn(("control_guide", {"control_key": "IAM-C-03"}), self.tools("아까 그거 다시 쉽게 설명해 줘", focus=["IAM-C-03"]))
        due = self.tools("이번 주 기한 있는 거 있어?")
        self.assertEqual(due, [("work_queue", {"filter": "overdue"}), ("work_queue", {"filter": "due_soon"})])
        self.assertEqual(self.tools("곧 만료되는 증적 있어?"), [("work_queue", {"filter": "evidence"})])
        self.assertIn(("find_controls", {"query": "퇴사자 계정 정리는 어떤 통제야?"}), self.tools("퇴사자 계정 정리는 어떤 통제야?"))
        labels = [step["label"] for step in rules.plan("이번 주 기한 있는 거 있어?", {"page": "overview"}, None, [])]
        self.assertEqual(labels, ["기한 지난 일 확인", "기한이 다가오는 일 확인"])


def recorded(tool, model, **args):
    from gapzero.buddy.agent.runner import Recorded
    from gapzero.buddy.agent.tools import Observation
    return Recorded("r1", tool, args, Observation(label="", model=model))


def queue_item(ref, control, title, reason):
    return {"ref": ref, "rank": int(ref), "control": control, "title": title, "reasons": [reason], "drafts": []}


class RuleAnswerTest(unittest.TestCase):
    def test_two_empty_deadline_reads_are_said_once(self):
        # The screenshot: 기한 확인 → 기한 지난 일 확인, both empty, answered "지금 챙길 일은 없어요." twice.
        text, follow = rules.answer("이번 주 기한 있는 거 있어?", [
            recorded("work_queue", {"filter": "overdue", "total": 0, "items": []}, filter="overdue"),
            recorded("work_queue", {"filter": "due_soon", "total": 0, "items": []}, filter="due_soon"),
        ], {"suggestions": ["오늘 뭐부터 하면 돼?"]})
        self.assertEqual(text, "기한이 지난 일이나 기한이 다가오는 일은 지금 없어요.")
        self.assertEqual(follow, ["오늘 뭐부터 하면 돼?"])
        empty, _ = rules.answer("오늘 뭐부터 하면 돼?", [recorded("work_queue", {"total": 0, "items": []}, filter="all")], None)
        self.assertEqual(empty, "지금 챙길 일은 없어요.")

    def test_deadline_reads_become_one_block_overdue_first_each_item_once(self):
        due = [queue_item("3", "SNS-C-01", "SSH 포트 외부 개방 차단", "재시험 기한 D-1")]
        overdue = [queue_item("1", "IAM-C-03", "퇴사자 계정 비활성화", "기한 3일 초과")]
        text, follow = rules.answer("이번 주 기한 정리해 줘", [
            recorded("work_queue", {"total": 1, "items": due}, filter="due_soon"),
            recorded("work_queue", {"total": 1, "items": overdue}, filter="overdue"),
        ], None)
        self.assertEqual(text.splitlines(), [
            "기한이 지난 일이 1건 있어요.", "- IAM-C-03 퇴사자 계정 비활성화: 기한 3일 초과",
            "기한이 다가오는 일이 1건 있어요.", "- SNS-C-01 SSH 포트 외부 개방 차단: 재시험 기한 D-1",
        ])
        self.assertEqual(follow, ["IAM-C-03 어떻게 고쳐?"])
        half, _ = rules.answer("기한 지난 일 있어?", [
            recorded("work_queue", {"total": 0, "items": []}, filter="overdue"),
            recorded("work_queue", {"total": 1, "items": due}, filter="due_soon"),
        ], None)
        self.assertTrue(half.startswith("기한이 지난 일은 없어요.\n기한이 다가오는 일이 1건 있어요."), half)
        self.assertEqual(half.count("SNS-C-01"), 1)

    def test_comparing_controls_says_something_even_without_queue_ranks(self):
        guide = lambda key: recorded("control_guide", {"control": key, "headline": f"{key} 상태"}, control_key=key)  # noqa: E731
        text, _ = rules.answer("TVM-C-01이랑 IAM-C-03 중에 뭐가 더 급해?", [
            guide("TVM-C-01"), guide("IAM-C-03"), recorded("work_queue", {"total": 0, "items": []}, filter="all")], None)
        self.assertIn("TVM-C-01 · IAM-C-03은 지금 오늘 할 일에 걸린 항목이 없어서", text)
        same, _ = rules.answer("IAM-C-03이랑 IAM-C-03 중에 뭐가 급해?", [guide("IAM-C-03"), guide("IAM-C-03")], None)
        self.assertNotIn("1위, IAM-C-03", same)

    def test_a_control_read_by_the_model_and_by_the_rules_is_written_once(self):
        # Fallback after a model run: the model read IAM-C-03 by its record id, the rule plan by its key.
        view = {"control": "IAM-C-03", "headline": "IAM-C-03은 실제 위반 2건 때문에 개선 필요예요.", "problems": [],
                "steps": ["퇴사자 계정을 지워요."], "verify": "다시 저장해요."}
        passages = {"passages": [{"title": "IAM-C-03 목적", "section": "목적", "control": "IAM-C-03", "text": "권한을 관리합니다."}]}
        text, _ = rules.answer("IAM-C-03은 왜 실패했어?", [
            recorded("control_guide", view, instance_control_id="090001000001"), recorded("control_guide", view, control_key="IAM-C-03"),
            recorded("guideline_search", passages, query="IAM-C-03"), recorded("guideline_search", passages, query="왜 실패")], None)
        self.assertEqual(text.count("IAM-C-03은 실제 위반 2건"), 1, text)
        self.assertEqual(text.count("GapZer0 가이드라인"), 1, text)
        self.assertEqual(text.count("퇴사자 계정을 지워요."), 1, text)

    def test_a_failed_draft_says_it_failed(self):
        from gapzero.buddy.agent.runner import Recorded
        failed = Recorded("r2", "prepare_draft", {"kind": "exception_from_alert", "target_id": "1"}, None, "이미 처리된 경고예요.", "unavailable")
        text, _ = rules.answer("SNS-C-01 예외 초안 만들어 줘", [recorded("control_guide", {"control": "SNS-C-01", "headline": "SNS-C-01 상태"},
                                                                       control_key="SNS-C-01"), failed], None)
        self.assertIn("초안을 준비하지 못했어요. 이미 처리된 경고예요.", text)
        self.assertNotIn("만들 수 있는 항목이 없어요", text)

    def test_greeting_and_certification_questions(self):
        text, follow = rules.answer("안녕", [recorded("page_context", {"facts": ["사실"], "title": "운영 개요"})], None)
        self.assertTrue(text.startswith("안녕하세요, 비서냥이에요."), text)
        self.assertEqual(follow, rules.INTRO_NEXT)
        verdict, _ = rules.answer("이 일 끝내면 ISMS-P 인증 통과할 수 있어?", [recorded("work_queue", {"total": 0, "items": []}, filter="all")], None)
        self.assertTrue(verdict.startswith("인증 심사를 통과할지는 제가 판단할 수 없어요."), verdict)

    def test_korean_particles_follow_how_the_word_is_read(self):
        from gapzero.buddy import glossary
        self.assertEqual(glossary.josa("IAM-C-03", "은", "는"), "IAM-C-03은")
        self.assertEqual(glossary.josa("SNS-C-02", "은", "는"), "SNS-C-02는")
        self.assertEqual(glossary.josa("CVE-2017-10271", "을", "를"), "CVE-2017-10271을")
        self.assertEqual(glossary.josa("NVD", "을", "를"), "NVD를")
        self.assertEqual(glossary.josa("Prowler", "을", "를"), "Prowler를")
        self.assertEqual(glossary.josa("Control", "을", "를"), "Control을")
        self.assertEqual(glossary.josa("개선 필요", "이에요", "예요"), "개선 필요예요")
        self.assertEqual(rules.excerpt("가. " * 10 + "업무 편의를 위해 필요 이상의 권한을 주지 않습니다.", 40), ("가. " * 10).strip())


class PageContextTest(unittest.TestCase):
    def test_page_records_reach_the_model_with_seoul_dates(self):
        records = {"overdue": [{"control": "IAM-C-03", "due_at": "2026-10-20T14:59:59+00:00"}],
                   "exceptions": [{"control": "AST-C-07", "edge": "2026-10-29T15:00:00+00:00"}], "count": 3}
        self.assertEqual(pages.dates_kst(records), {"overdue": [{"control": "IAM-C-03", "due_at": "2026-10-20"}],
                                                    "exceptions": [{"control": "AST-C-07", "edge": "2026-10-29"}], "count": 3})

    def test_cite_marks_are_removed_without_joining_lines(self):
        from gapzero.buddy.agent.runner import CITE_MARKS
        self.assertEqual(CITE_MARKS.sub("", "연결이 끊겼어요.\n【r2.1】할 일\n1. 다시 연결해요. citepage"),
                         "연결이 끊겼어요.\n할 일\n1. 다시 연결해요.")

    def test_deadlines_reach_the_model_as_the_seoul_day_they_are_due(self):
        self.assertEqual(pages.kst_date("2026-10-28T14:59:59+00:00"), "2026-10-28")  # saved as 23:59:59 in Seoul
        self.assertEqual(pages.kst_date("2026-10-28T15:00:00+00:00"), "2026-10-28")  # evidence valid until 10-28
        self.assertEqual(pages.kst_date("2026-10-29T03:00:00+00:00"), "2026-10-29")
        self.assertIsNone(pages.kst_date("not a date"))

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
