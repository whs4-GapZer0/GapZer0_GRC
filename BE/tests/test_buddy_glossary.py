"""비서냥 용어 사전: technical words to plain Korean, without inventing anything."""
import json
import re
import unittest
from pathlib import Path

from gapzero.buddy import glossary
from gapzero.buddy.agent import pages
from gapzero.buddy.agent.runner import INSTRUCTIONS, output_schema

PLAYBOOKS = Path(glossary.__file__).resolve().parents[1] / "guide" / "playbooks"


class GlossaryTest(unittest.TestCase):
    def test_every_collection_source_and_cause_has_plain_words(self):
        sources = json.loads((PLAYBOOKS / "sources.json").read_text(encoding="utf-8"))["sources"]
        for name in sources:
            label = glossary.source_label(name)
            self.assertNotEqual(label, name, f"{name} needs a plain name in glossary/terms.json")
            self.assertRegex(label, r"[가-힣]", name)
        for code in list(pages.CAUSE_LABELS) + list(json.loads((PLAYBOOKS / "causes.json").read_text(encoding="utf-8"))["causes"]):
            self.assertNotEqual(glossary.cause_short(code), "상태를 확인해야 해요", code)
            self.assertIsNotNone(glossary.get(f"cause:{code}"), code)
        keys = {key for source in sources.values() for cause in source.get("by_cause", {}).values() for key in cause.get("settings", [])}
        for key in keys:
            system, name, _what = glossary._setting_parts(key)
            self.assertNotEqual(name, "설정 값", f"{key} needs a suffix rule in glossary/terms.json")

    def test_explanations_are_plain_and_carry_no_numbers_or_links(self):
        for entry in glossary._data()["entries"].values():
            if entry["kind"] == "guide":
                continue  # quoted from the published guideline
            self.assertTrue(entry["plain"].strip(), entry["id"])
            self.assertNotRegex(entry["plain"], r"https?://|www\.", entry["id"])
            if entry["kind"] != "cause":  # cause texts are the reviewed playbook explanations
                self.assertNotRegex(entry["plain"].replace("GapZer0", ""), r"\d", entry["id"])

    def test_find_reads_setting_keys_systems_and_korean_words_at_word_starts(self):
        found = glossary.find("NetBox 연동 설정 없음 · NETBOX_API_TOKEN, 보안 그룹과 KEV 취약점 리포트, AWS_REGION")
        ids = [entry["id"] for entry in found]
        self.assertEqual(ids[:2], ["set:NETBOX_API_TOKEN", "set:AWS_REGION"])  # setting keys first: people type them exactly
        for expected in ("sys:netbox", "sys:security-group", "sec:kev", "sec:vulnerability", "cause:config_missing"):
            self.assertIn(expected, ids)
        self.assertNotIn("sys:port", ids)  # "리포트" is not "포트"
        self.assertNotIn("sys:aws", ids)  # AWS only inside AWS_REGION
        self.assertEqual(glossary.get("set:NETBOX_API_TOKEN")["plain"].split(":")[0], "NetBox 접속 토큰")
        self.assertEqual(glossary.setting_label("IAM_C_01_POLICY_JSON"), "IAM-C-01 정책 설정")
        self.assertEqual(glossary.find("⟦HOST1⟧ ⟦IP1⟧"), [])
        common = glossary.find("증적과 인스턴스")
        self.assertEqual(common, [])  # everyday GRC words are not explained unless asked
        self.assertTrue(glossary.find("증적이 뭐야?", include_common=True))

    def test_guideline_terms_come_with_their_page(self):
        entry = next(entry for entry in glossary.find("Control Class 기준으로 봐 주세요") if entry["term"].startswith("Control Class"))
        self.assertTrue(entry["url"].startswith("https://docs.whs4-gapzer0.kro.kr/terms/"))
        self.assertIn("Common", entry["plain"])

    def test_unstable_source_reads_as_what_meaning_and_todo(self):
        item = {"source": "NetBox network baseline", "controls": ["SNS-C-01"],
                "problems": [{"cause": "stale_collection", "count": 1}, {"cause": "config_missing", "count": 4}],
                "setup_keys": ["SECURITY_CONNECTOR_SECRET_ID", "NETBOX_CA_BUNDLE", "NETBOX_API_TOKEN", "NETBOX_API_URL"]}
        plain = glossary.describe_health(item)
        self.assertEqual(plain["cause"], "config_missing")  # missing settings are fixed before anything else
        self.assertEqual(plain["keys"], ["NETBOX_API_URL", "NETBOX_API_TOKEN", "NETBOX_CA_BUNDLE"])
        self.assertEqual(plain["text"], "네트워크 자산 대장의 승인 기준선(NetBox): 접속 설정이 비어 있어 아직 확인을 못 하고 있어요. "
                                        "NetBox 접속 주소·접속 토큰·인증서 묶음 등을 연동 설정 화면에서 채워야 해요")
        self.assertIn("SNS-C-01", plain["meaning"])
        self.assertNotRegex(plain["text"], r"[A-Z]+_[A-Z]+")  # no raw setting keys in the sentence itself
        self.assertEqual(glossary.josa("토큰", "을", "를"), "토큰을")
        self.assertEqual(glossary.josa("주소", "을", "를"), "주소를")

    def test_the_agent_is_told_to_be_the_bridge(self):
        for rule in ("BRIDGE BETWEEN TECHNICAL RECORDS AND PEOPLE", "'할 일'", "`glossary`", "never invent a definition",
                     "Never paste raw lists", "Bad:", "Good:"):
            self.assertIn(rule, INSTRUCTIONS)
        INSTRUCTIONS.format(calls=5)  # stays a valid template
        schema = output_schema(["page_context"])
        self.assertIn("terms", schema["properties"]["action"]["required"])
        self.assertFalse(re.search(r"\{(?!calls\})", INSTRUCTIONS))


if __name__ == "__main__":
    unittest.main()
