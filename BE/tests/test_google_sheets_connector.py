from __future__ import annotations

import json
import unittest
from datetime import date, datetime
from unittest.mock import patch

from gapzero.verification.connectors import google_sheets as sheets


TODAY = date(2026, 10, 2)


def table(tab, headers, *rows, title="시험시트"):
    raw = [list(headers)] + [list(row) for row in rows]
    text = [[sheets.XlsxReader._text(value) for value in row] for row in raw]
    return sheets.build_table(title, tab, text, raw, lambda row: f"link:{tab}" + ("" if row is None else f"!A{row}"))


def rule(rule_id):
    return next(item for item in sheets.RULES if item.rule_id == rule_id)


class FakeReader(sheets.Reader):
    def __init__(self, tables):
        self.tables, self.calls = tables, []

    def read(self, spreadsheet, tabs):
        self.calls.append((spreadsheet, tuple(tabs)))
        if spreadsheet not in self.tables:
            raise sheets.SheetsError(f"'{spreadsheet}' 시트 ID가 설정되지 않았습니다.")
        return {tab: self.tables[spreadsheet][tab] for tab in tabs}


class SheetRuleTest(unittest.TestCase):
    def judge(self, rule_id, tab):
        return sheets.evaluate_rule(rule(rule_id), tab, TODAY)

    def test_retention_overdue_fails_on_expired_row_and_finds_columns_by_header_name(self):
        tab = table("retention_log", ["메모", "상태", "공고 ID", "파기 예정일", "파기일"],
                    ["", "기한 내 파기", "JP-1", datetime(2026, 1, 15), datetime(2026, 1, 15)],
                    ["새 열", "기한 경과", "JP-2", datetime(2026, 8, 27), None])
        result = self.judge("retention_overdue", tab)
        self.assertEqual([item["judgment"] for item in result], ["failed"])
        self.assertIn("3행", result[0]["summary"])
        self.assertEqual(result[0]["reference"], "link:retention_log!A3")
        self.assertEqual(result[0]["finding_id"], "retention_overdue:3")

    def test_retention_passes_with_one_summary_observation(self):
        tab = table("retention_log", ["상태"], ["기한 내 파기"], ["보관 중"])
        result = self.judge("retention_overdue", tab)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["judgment"], "passed")
        self.assertIn("2행 검사, 위반 0건", result[0]["summary"])

    def test_revocation_requires_same_day_processing(self):
        tab = table("access_log", ["대상자", "시스템", "구분", "요청일", "처리일"],
                    ["A", "GitHub", "부여", datetime(2026, 3, 1), None],
                    ["B", "Entra", "회수", datetime(2026, 8, 14), datetime(2026, 8, 14)],
                    ["C", "GitHub", "회수", datetime(2026, 8, 14), None],
                    ["D", "AWS", "회수", datetime(2026, 8, 14), datetime(2026, 8, 15)])
        result = self.judge("revocation_same_day", tab)
        self.assertEqual([item["finding_id"] for item in result], ["revocation_same_day:4", "revocation_same_day:5"])

    def test_vulnerability_deadline_uses_status_and_open_deadline(self):
        tab = table("vulnerability_log", ["취약점 ID", "조치 기한", "조치일", "기한 준수"],
                    ["V1", datetime(2026, 4, 16), datetime(2026, 4, 15), "준수"],
                    ["V2", datetime(2026, 8, 19), datetime(2026, 9, 15), "초과"],
                    ["V3", datetime(2026, 9, 1), None, "진행 중"],
                    ["V4", datetime(2026, 10, 20), None, "진행 중"])
        result = self.judge("vulnerability_deadline", tab)
        self.assertEqual([item["finding_id"] for item in result], ["vulnerability_deadline:3", "vulnerability_deadline:4"])

    def test_risk_owner_and_latest_minutes(self):
        risks = table("risk_register", ["위험ID", "담당자"], ["R-1", "정세일"], ["R-2", None])
        self.assertEqual([item["finding_id"] for item in self.judge("risk_owner", risks)], ["risk_owner:3"])
        minutes = table("meeting_minutes", ["분기", "승인 서명", "서명일"],
                        ["Q1", "칠은서", datetime(2026, 3, 27)], ["Q3", None, None], ["", "", ""])
        result = self.judge("latest_minutes_signed", minutes)
        self.assertEqual(result[0]["finding_id"], "latest_minutes_signed:3")
        self.assertIn("승인 서명·서명일", result[0]["summary"])

    def test_high_risk_ignores_non_date_deadline(self):
        tab = table("risk_register", ["위험ID", "위험등급", "기한", "상태"],
                    ["R-1", "높음", datetime(2026, 9, 30), "진행중"],
                    ["R-2", "높음", "상시", "진행중"],
                    ["R-3", "높음", datetime(2026, 9, 1), "완료"],
                    ["R-4", "보통", datetime(2026, 9, 1), "진행중"])
        self.assertEqual([item["finding_id"] for item in self.judge("high_risk_deadline", tab)], ["high_risk_deadline:2"])

    def test_supplier_review_skips_uncontracted_suppliers(self):
        tab = table("supplier_register", ["공급자", "핵심 공급자", "계약·약관", "최근 평가일"],
                    ["AWS", "예", "약관", datetime(2026, 7, 2)],
                    ["Old", "예", "약관", datetime(2025, 9, 1)],
                    ["New", "예(도입 시)", "검토 중(미계약)", None],
                    ["Minor", "아니오", "약관", None])
        self.assertEqual([item["finding_id"] for item in self.judge("supplier_review", tab)], ["supplier_review:3"])

    def test_change_segregation_and_pledge(self):
        changes = table("change_log", ["변경 ID", "요청자", "승인자"], ["C1", "두경금", "정세일"], ["C2", "삼재윤", "삼재윤(긴급)"])
        self.assertEqual([item["finding_id"] for item in self.judge("change_segregation", changes)], ["change_segregation:3"])
        pledge = table("security_pledge_training", ["이름", "보안서약일", "이수 여부"], ["A", datetime(2026, 3, 20), "이수"], ["B", None, "미이수"])
        result = self.judge("pledge_training", pledge)
        self.assertEqual(result[0]["finding_id"], "pledge_training:3")
        self.assertIn("보안서약일 공란", result[0]["summary"])

    def test_missing_header_or_bad_date_is_inconclusive_not_failed(self):
        missing = table("risk_register", ["위험ID", "담당"], ["R-1", "정세일"])
        result = self.judge("risk_owner", missing)
        self.assertEqual(result[0]["judgment"], "inconclusive")
        self.assertIn("'담당자'", result[0]["summary"])
        bad = table("access_log", ["구분", "요청일", "처리일"], ["회수", "언젠가", "2026-08-15"])
        self.assertEqual(self.judge("revocation_same_day", bad)[0]["judgment"], "inconclusive")

    def test_dates_from_serial_and_text(self):
        self.assertEqual(sheets.as_date(sheets.Cell("2026. 8. 27", 46261)), date(2026, 8, 27))
        self.assertEqual(sheets.as_date(sheets.Cell("2026. 8. 27", "2026. 8. 27")), date(2026, 8, 27))
        self.assertIsNone(sheets.as_date(sheets.Cell("상시", "상시")))


class CollectTest(unittest.TestCase):
    def settings(self, instances):
        return {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps({
            "spreadsheets": {"02_통제운영대장": {"spreadsheet_id": "sheet-02"}},
            "rule_instances": instances,
        })}

    def reader(self):
        return FakeReader({"02_통제운영대장": {"risk_register": table("risk_register", ["위험ID", "담당자"], ["R-8", None])}})

    def test_blank_instance_list_runs_nothing(self):
        reader = self.reader()
        result = sheets.collect_for_instance("GOV-C-10", "030000000001", settings=self.settings({"risk_owner": []}), reader=reader, today=TODAY)
        self.assertEqual(result, [])
        self.assertEqual(reader.calls, [])

    def test_only_configured_instance_receives_result(self):
        settings = self.settings({"risk_owner": ["030000000001"]})
        hit = sheets.collect_for_instance("GOV-C-10", "030000000001", settings=settings, reader=self.reader(), today=TODAY)
        self.assertEqual([item["judgment"] for item in hit], ["failed"])
        self.assertEqual(sheets.collect_for_instance("GOV-C-10", "030000000002", settings=settings, reader=self.reader(), today=TODAY), [])

    def test_unreadable_spreadsheet_is_inconclusive(self):
        result = sheets.run_rules(FakeReader({}), [rule("risk_owner")], today=TODAY)
        self.assertEqual(result["risk_owner"][0]["judgment"], "inconclusive")

    def test_reads_each_spreadsheet_once(self):
        reader = FakeReader({"02_통제운영대장": {
            "risk_register": table("risk_register", ["위험ID", "담당자", "위험등급", "기한", "상태"], ["R-1", "A", "보통", "", "완료"]),
            "meeting_minutes": table("meeting_minutes", ["분기", "승인 서명", "서명일"], ["Q1", "칠은서", datetime(2026, 3, 27)]),
        }})
        sheets.run_rules(reader, [rule("risk_owner"), rule("latest_minutes_signed"), rule("high_risk_deadline")], today=TODAY)
        self.assertEqual(reader.calls, [("02_통제운영대장", ("risk_register", "meeting_minutes"))])


class GoogleReaderTest(unittest.TestCase):
    def test_reads_formatted_and_raw_values_and_builds_row_links(self):
        responses = [
            {"properties": {"title": "02_통제운영대장"}, "sheets": [{"properties": {"title": "risk_register", "sheetId": 77}}]},
            {"valueRanges": [{"values": [["위험ID", "담당자", "기한"], ["R-1", "정세일", "2026. 9. 30"], ["R-8", "", "2026. 10. 31"]]}]},
            {"valueRanges": [{"values": [["위험ID", "담당자", "기한"], ["R-1", "정세일", 46295], ["R-8", "", 46326]]}]},
        ]
        reader = sheets.GoogleSheetsReader({"02_통제운영대장": "sheet-02"}, settings={})
        urls = []
        with patch.object(reader, "_access_token", return_value="token"), \
             patch.object(reader, "_request", side_effect=lambda url, **_: urls.append(url) or responses.pop(0)):
            tables = reader.read("02_통제운영대장", ["risk_register"])
        risk = tables["risk_register"]
        self.assertEqual(risk.link(3), "https://docs.google.com/spreadsheets/d/sheet-02/edit#gid=77&range=A3")
        self.assertEqual(sheets.as_date(risk.rows[0][1]["기한"]), date(2026, 9, 30))
        self.assertIn("valueRenderOption=FORMATTED_VALUE", urls[1])
        self.assertIn("dateTimeRenderOption=SERIAL_NUMBER", urls[2])
        result = sheets.evaluate_rule(rule("risk_owner"), risk, TODAY)
        self.assertEqual(result[0]["reference"], "https://docs.google.com/spreadsheets/d/sheet-02/edit#gid=77&range=A3")

    def test_missing_service_account_and_spreadsheet_id_are_display_safe(self):
        reader = sheets.GoogleSheetsReader({"02_통제운영대장": ""}, settings={})
        with self.assertRaisesRegex(sheets.SheetsError, "시트 ID"):
            reader.read("02_통제운영대장", ["risk_register"])
        with self.assertRaisesRegex(sheets.SheetsError, "GOOGLE_SERVICE_ACCOUNT_JSON"):
            reader._access_token()


if __name__ == "__main__":
    unittest.main()
