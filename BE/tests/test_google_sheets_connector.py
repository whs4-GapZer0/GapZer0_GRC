from __future__ import annotations

import json
import time
import unittest
import zipfile
from dataclasses import replace
from datetime import date, datetime, timezone
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from gapzero.verification import live, sheet_documents, snapshots
from gapzero.verification.connectors import google_sheets as sheets
from gapzero.retests import service as retests


TODAY = date(2026, 10, 3)
COMPANY = "033957805657"
SERVICE = "031662278928"
POLICY_FILE_ID = "12isZXD46L8xgPXJnCThUfiRyHj_-Eb44"
POLICY_FOLDER_ID = "1rUwCNFcTfw7c9KPVfUveZ8eDyteRn2bm"
DEVICE_LEDGER_FILE_ID = "1n3teCXwya7jxQgbpzvJmLtL2_rc6sbO5"
RECOVERY_REPORT_FILE = "09_점검·훈련·복구시험_결과보고서.docx"
PLATFORM = "038485873836"
TVM_C_06_FILE = "11_TVM-C-06_변경·예외_검증원본"
TVM_E_03_FILE = "12_TVM-E-03_도입·무결성_검증원본"
TVM_E_04_FILE = "13_TVM-E-04_보안이벤트_분석원본"
INCIDENT_PROCEDURE_FILE = "08_침해사고대응_및_복구절차서.docx"
PRODUCT_PRESENCE_CONTROLS = {"GOV-C-02", "IEM-C-03", "IEM-C-18", "IEM-E-04"}


def table(tab, headers, *rows, title="시험시트"):
    raw = [list(headers)] + [list(row) for row in rows]
    text = [[sheets.text_of(value) for value in row] for row in raw]
    return sheets.build_table(title, tab, text, raw, lambda row: f"link:{tab}" + ("" if row is None else f"!A{row}"))


def rule(kind, columns, value="", condition="", scope="전체", number="1", control="GOV-C-06", instance="치뽀컴퍼니 주식회사", file="02_통제운영대장", tab="risk_register"):
    return sheets.SheetRule(number, "1", control, instance, file, tab, kind, tuple(c.strip() for c in columns.split(",") if c.strip()),
                            value, condition, scope, "설명")


def judge(rule_, tab, lookup=None):
    return sheets.evaluate_rule(rule_, tab, TODAY, lookup)


RULE_HEADERS = ["번호", "우선", "통제 코드", "통제명", "인스턴스", "파일", "탭 / 표", "규칙 종류", "검사 열", "값 / 비교 대상", "조건", "검사 범위", "Fail이 되는 경우", "검증 방식"]


def rules_table(*rows):
    formatted = [["설명 한 줄 (병합 셀)"], RULE_HEADERS] + [list(row) for row in rows]
    return sheets.build_table("00_인스턴스_및_증적목록", "sheet_rules", formatted, formatted, lambda row: "rules")


def contract_rules_table(*rows):
    headers = [*RULE_HEADERS, sheets.EXPECTED_RESULT_HEADER]
    formatted = [["설명 한 줄 (병합 셀)"], headers] + [list(row) for row in rows]
    return sheets.build_table("00_인스턴스_및_증적목록", "sheet_rules", formatted, formatted, lambda row: "rules")


def chibbo_contract_rows():
    failed = sheets.CHIBBO_FAILED_RULE_NUMBERS
    controls = {
        "1": "CON-C-05", "2": "GOV-C-06", "3": "GOV-C-09", "4": "HRS-C-01", "5": "TVM-C-05",
        "6": "CON-C-05", "7": "GOV-C-06", "25": "GOV-C-09", "29": "HRS-C-01",
    }
    rows = []
    for number in range(1, sheets.CHIBBO_RULE_COUNT + 1):
        value = str(number)
        rows.append([value, "1", controls.get(value, "GOV-C-01"), "", "치뽀컴퍼니 주식회사", "02_통제운영대장",
                     "risk_register", "필수칸", "담당자", "", "", "전체", "", "자동", "Fail" if value in failed else "Pass"])
    return rows


TARGETS = {
    "rules": {"file": "00_인스턴스_및_증적목록", "tab": "sheet_rules", "links_tab": "control_links"},
    "files": {
        "00_인스턴스_및_증적목록": {"drive_id": "rules-id"},
        "02_통제운영대장": {"drive_id": "sheet-02"},
        "08_침해사고대응_및_복구절차서.docx": {"drive_id": "doc-08"},
    },
    "instances": {"치뽀컴퍼니 주식회사": COMPANY, "치뽀 채용지원 서비스": SERVICE, "치뽀 사내 HR 시스템": ""},
    "instance_aliases": {"치뽀 채용 서비스": "치뽀 채용지원 서비스"},
}


def settings(**overrides):
    payload = {**TARGETS, **overrides}
    return {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload, ensure_ascii=False)}


def presence_settings(**overrides):
    payload = json.loads(json.dumps(TARGETS))
    policy = "01_정보보호및개인정보보호_정책서.docx"
    payload["files"][policy] = {
        "drive_id": POLICY_FILE_ID,
        "drive_folder_id": POLICY_FOLDER_ID,
        "local_file": policy,
    }
    payload["document_presence_checks"] = [{
        "control_key": "GOV-C-02",
        "instance_id": COMPANY,
        "file": policy,
    }]
    payload.update(overrides)
    return {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload, ensure_ascii=False)}


def all_active_presence_settings(**overrides):
    payload = json.loads(presence_settings()["GOOGLE_SHEETS_TARGETS_JSON"])
    payload["document_presence_checks"] = [{
        "control_key": "GOV-C-02",
        "scope": "all_active_instances",
        "file": "01_정보보호및개인정보보호_정책서.docx",
    }]
    payload["files"]["00_인스턴스_및_증적목록"]["drive_id"] = ""
    payload.update(overrides)
    return {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload, ensure_ascii=False)}


def incident_procedure_presence_settings(**overrides):
    payload = json.loads(json.dumps(TARGETS))
    payload["files"][INCIDENT_PROCEDURE_FILE] = {
        "drive_id": "",
        "drive_folder_id": POLICY_FOLDER_ID,
        "local_file": INCIDENT_PROCEDURE_FILE,
    }
    payload["document_presence_checks"] = [
        {
            "control_key": "IEM-C-03",
            "scope": "all_active_instances",
            "file": INCIDENT_PROCEDURE_FILE,
        },
        {
            "control_key": "IEM-E-04",
            "scope": "all_active_instances",
            "file": INCIDENT_PROCEDURE_FILE,
        },
        {
            "control_key": "IEM-C-18",
            "scope": "all_active_instances",
            "file": INCIDENT_PROCEDURE_FILE,
        },
    ]
    payload["files"]["00_인스턴스_및_증적목록"]["drive_id"] = ""
    payload.update(overrides)
    return {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload, ensure_ascii=False)}


def policy_search(*files):
    return {"files": list(files)}


def policy_file(file_id=POLICY_FILE_ID, *, modified="2026-10-03T04:49:13.093Z", **overrides):
    return {
        "id": file_id,
        "name": "01_정보보호및개인정보보호_정책서.docx",
        "mimeType": "application/haansoftdocx",
        "trashed": False,
        "modifiedTime": modified,
        "parents": [POLICY_FOLDER_ID],
        **overrides,
    }


def device_due_date_settings(**overrides):
    payload = json.loads(json.dumps(TARGETS))
    ledger = "05_인원·권한_관리대장"
    payload["files"][ledger] = {"drive_id": DEVICE_LEDGER_FILE_ID, "local_file": f"{ledger}.xlsx"}
    payload["ledger_due_date_checks"] = [{
        "control_key": "AST-C-07",
        "instance_id": COMPANY,
        "file": ledger,
        "tab": "device_assignment",
        "date_column": "반납일",
    }]
    payload.update(overrides)
    return {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload, ensure_ascii=False)}


def all_active_device_due_settings(**overrides):
    payload = json.loads(device_due_date_settings()["GOOGLE_SHEETS_TARGETS_JSON"])
    payload["ledger_due_date_checks"][0].pop("instance_id")
    payload["ledger_due_date_checks"][0]["scope"] = "all_active_instances"
    payload.update(overrides)
    return {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload, ensure_ascii=False)}


def personnel_iam_lifecycle_settings(**overrides):
    payload = json.loads(json.dumps(TARGETS))
    ledger = "05_인원·권한_관리대장"
    payload["files"][ledger] = {"drive_id": DEVICE_LEDGER_FILE_ID, "local_file": f"{ledger}.xlsx"}
    payload["personnel_iam_lifecycle_checks"] = [{
        "control_key": "IAM-C-03",
        "scope": "all_active_instances",
        "file": ledger,
        "tab": "personnel",
        "employee_id_column": "사번",
        "termination_date_column": "퇴사일",
        "employee_id_tag": "EmployeeId",
        "account_type_tag": "AccountType",
        "human_account_value": "human",
        "service_account_value": "service",
        "offboarding_sla_days": 0,
    }]
    payload.update(overrides)
    return {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload, ensure_ascii=False)}


def global_supporting_settings(**overrides):
    payload = json.loads(json.dumps(TARGETS))
    payload["files"][RECOVERY_REPORT_FILE] = {
        "drive_id": "recovery-report-id",
        "drive_folder_id": POLICY_FOLDER_ID,
        "local_file": RECOVERY_REPORT_FILE,
    }
    payload["global_supporting_documents"] = [{
        "file": RECOVERY_REPORT_FILE,
        "control_keys": ["CON-C-02", "CON-C-08", "CON-E-02"],
    }]
    payload["files"]["00_인스턴스_및_증적목록"]["drive_id"] = ""
    payload.update(overrides)
    return {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload, ensure_ascii=False)}


class FakeSource(sheets.Source):
    def __init__(self, tables, documents=None, presences=None):
        self.tables, self.documents, self.presences, self.calls = tables, documents or {}, presences or {}, []

    def table(self, file, tab):
        self.calls.append((file, tab))
        if (file, tab) not in self.tables:
            raise sheets.SheetsError(f"{file}/{tab} 없음")
        return self.tables[(file, tab)]

    def document(self, file):
        self.calls.append((file, "document"))
        data = self.documents[file]
        if isinstance(data, sheets.DocumentRef):
            return data
        return sheets.DocumentRef(file, file, sheets.DOCX_MIME, sheets.hashlib.sha256(data).hexdigest(), f"https://drive.example/{file}", lambda: data)

    def presence(self, file):
        self.calls.append((file, "presence"))
        value = self.presences[file]
        if isinstance(value, Exception):
            raise value
        return value


def docx_bytes(*tables):
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    def cell(text):
        return f"<w:tc><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:tc>"
    body = "".join("<w:tbl>" + "".join("<w:tr>" + "".join(cell(c) for c in row) + "</w:tr>" for row in rows) + "</w:tbl>" for rows in tables)
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", f'<?xml version="1.0"?><w:document {ns}><w:body>{body}</w:body></w:document>')
    return buffer.getvalue()


def rewritten_zip(data, replace=None, *, flags=None, method=None):
    """Copy an Office ZIP, optionally replacing members or corrupting the first member's headers."""

    replace = replace or {}
    source, buffer = zipfile.ZipFile(BytesIO(data)), BytesIO()
    with source, zipfile.ZipFile(buffer, "w") as target:
        for item in source.infolist():
            target.writestr(zipfile.ZipInfo(item.filename, item.date_time), replace.get(item.filename, source.read(item.filename)))
    payload = bytearray(buffer.getvalue())
    for value, local_offset, central_offset in ((flags, 6, 8), (method, 8, 10)):
        if value is None:
            continue
        for signature, offset in ((b"PK\x03\x04", local_offset), (b"PK\x01\x02", central_offset)):
            start = payload.find(signature)
            payload[start + offset:start + offset + 2] = value.to_bytes(2, "little")
    return bytes(payload)


def docx_with(method, document):
    """A one-member DOCX compressed with ``method`` whose payload is ``document``."""

    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=method) as archive:
        archive.writestr("word/document.xml", document)
    return buffer.getvalue()


def corrupt_first_member(data):
    payload = bytearray(data)
    start = 30 + int.from_bytes(payload[26:28], "little") + int.from_bytes(payload[28:30], "little")
    for index in range(start + 12, start + 40):
        payload[index] ^= 0x5A
    return bytes(payload)


def xlsx_bytes(rows, *, tab="risk_register"):
    import openpyxl

    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = tab
    for row in rows:
        sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


# The reviewed product rule layer (ledger_rule_checks and its PDF supporting
# links) always merges into runtime overrides.  Mechanics tests below use small
# configurations, so they run against the bundled file without that layer; the
# shipped rules are covered by ProductLedgerRuleTest against the real file.
PRODUCT_TARGETS_FILE = sheets.TARGETS_FILE
PRODUCT_COMPANY, PRODUCT_SERVICE = "033957805657", "036282962276"
PRODUCT_PLATFORM, PRODUCT_HR, PRODUCT_ASSET = "038485873836", "033659450142", "032037214549"
_MECHANICS_DIRECTORY = TemporaryDirectory()
_MECHANICS_PATCH = None


def setUpModule():
    global _MECHANICS_PATCH
    payload = json.loads(PRODUCT_TARGETS_FILE.read_text(encoding="utf-8"))
    payload.pop("ledger_rule_checks", None)
    payload["global_supporting_documents"] = [
        item for item in payload["global_supporting_documents"] if item["file"].endswith(".docx")
    ]
    payload["files"] = {key: value for key, value in payload["files"].items() if not key.endswith(".pdf")}
    path = Path(_MECHANICS_DIRECTORY.name, "google_sheets_targets.json")
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    _MECHANICS_PATCH = patch.object(sheets, "TARGETS_FILE", path)
    _MECHANICS_PATCH.start()


def tearDownModule():
    _MECHANICS_PATCH.stop()


def ledger_rule(rule_id, **fields):
    item = {
        "rule_id": rule_id,
        "control_key": rule_id.split(".")[0],
        "scope": "instances",
        "instance_ids": [COMPANY],
        "file": "02_통제운영대장",
        "tab": "risk_register",
        "kind": "필수칸",
        "columns": ["담당자"],
        "description": "fixture rule",
    }
    item.update(fields)
    return item


def rule_settings(*rules, files=None, instances=None):
    payload = json.loads(json.dumps(TARGETS))
    payload["ledger_rule_checks"] = list(rules)
    payload["files"].update(files or {})
    if instances is not None:
        payload["instances"] = instances
    return {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload, ensure_ascii=False)}


class RuleKindTest(unittest.TestCase):
    def test_required_fields_with_condition_and_last_row_scope(self):
        tab = table("access_log", ["대상자", "구분", "처리일"], ["A", "부여", None], ["B", "회수", None], ["C", "회수", datetime(2026, 8, 14)])
        result = judge(rule("필수칸", "처리일", condition="구분 = 회수"), tab)
        self.assertEqual([item["finding_id"] for item in result], ["R1:3"])
        self.assertEqual(result[0]["reference"], "link:access_log!A3")
        minutes = table("meeting_minutes", ["분기", "승인 서명"], ["Q1", "칠은서"], ["Q3", None])
        self.assertEqual(judge(rule("필수칸", "승인 서명", scope="마지막 행"), minutes)[0]["finding_id"], "R1:3")

    def test_value_kinds(self):
        tab = table("t", ["상태", "판단"], ["기한 내 파기", "해당 없음"], ["기한 경과", "해당 없음 / 검토(임직원)"])
        self.assertEqual([i["finding_id"] for i in judge(rule("값", "상태", "기한 경과|지연 파기"), tab)], ["R1:3"])
        self.assertEqual([i["finding_id"] for i in judge(rule("값아님", "상태", "기한 내 파기"), tab)], ["R1:3"])
        self.assertEqual([i["finding_id"] for i in judge(rule("값포함", "판단", "검토"), tab)], ["R1:3"])

    def test_compare_with_today_and_other_column_skips_non_dates(self):
        tab = table("t", ["기한", "상태", "요청일", "처리일"],
                    [datetime(2026, 9, 30), "진행중", datetime(2026, 8, 14), datetime(2026, 8, 15)],
                    ["상시", "진행중", datetime(2026, 8, 14), datetime(2026, 8, 14)],
                    [datetime(2026, 10, 30), "진행중", None, None])
        self.assertEqual([i["finding_id"] for i in judge(rule("비교", "기한", "< 오늘", "상태 != 완료"), tab)], ["R1:2"])
        self.assertEqual([i["finding_id"] for i in judge(rule("비교", "처리일", "> [요청일]"), tab)], ["R1:2"])
        self.assertEqual(judge(rule("비교", "기한", "< 오늘-365"), tab)[0]["judgment"], "passed")

    def test_recent_update_and_no_rows(self):
        tab = table("t", ["구분", "요청일"], ["검토", datetime(2026, 6, 30)], ["부여", datetime(2026, 9, 1)])
        stale = judge(rule("최근갱신", "요청일", "92", "구분 = 검토"), tab)
        self.assertEqual((stale[0]["judgment"], stale[0]["finding_id"]), ("failed", "R1"))
        self.assertIn("95일 경과", stale[0]["summary"])
        self.assertEqual(judge(rule("최근갱신", "요청일", "120", "구분 = 검토"), tab)[0]["judgment"], "passed")
        self.assertEqual(judge(rule("행없음", "", condition="구분 = 회수"), tab)[0]["judgment"], "failed")

    def test_segregation_row_value_and_cross_tab(self):
        changes = table("change_log", ["요청자", "승인자"], ["두경금", "정세일"], ["삼재윤", "삼재윤(긴급)"])
        self.assertEqual([i["finding_id"] for i in judge(rule("두열같음", "요청자", "승인자"), changes)], ["R1:3"])
        raci = table("raci_matrix", ["활동", "칠은서", "정세일"], ["정책 승인", "A", "R"], ["파기", "I", "R"])
        self.assertEqual([i["finding_id"] for i in judge(rule("행에값필요", "칠은서, 정세일", "A"), raci)], ["R1:3"])
        people = table("personnel", ["이름"], ["칠은서"])
        owners = table("risk", ["담당자"], ["칠은서"], ["백하나"])
        lookup = lambda file, tab: people
        self.assertEqual([i["finding_id"] for i in judge(rule("다른탭대조", "담당자", "05_인원·권한_관리대장/personnel/이름"), owners, lookup)], ["R1:3"])

    def test_problems_are_inconclusive_not_failed(self):
        tab = table("t", ["담당자"], ["A"])
        for bad in (rule("없는종류", "담당자"), rule("필수칸", "담당"), rule("필수칸", "담당자", condition="담당자 같다 A"), rule("비교", "담당자", "< 어제")):
            with self.subTest(kind=bad.kind, columns=bad.columns, condition=bad.condition, value=bad.value):
                self.assertEqual(judge(bad, tab)[0]["judgment"], "inconclusive")

    def test_dates_from_serial_and_text(self):
        self.assertEqual(sheets.as_date(sheets.Cell("2026. 8. 27", 46261)), date(2026, 8, 27))
        self.assertEqual(sheets.as_date(sheets.Cell("2026-08-27", "2026-08-27")), date(2026, 8, 27))
        self.assertIsNone(sheets.as_date(sheets.Cell("상시", "상시")))


class RuleTableAndDocxTest(unittest.TestCase):
    def test_rules_table_skips_description_row_and_non_control_rows(self):
        parsed = sheets.parse_rules(rules_table(
            ["1", "1", "GOV-C-06", "위험 대응", "치뽀컴퍼니 주식회사", "02_통제운영대장", "risk_register", "필수칸", "대응방식, 담당자", "", "", "전체", "빈 칸"],
            ["", "", "참고 메모", "", "", "", "", "", "", "", "", "", ""],
        ))
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].columns, ("대응방식", "담당자"))
        self.assertEqual(parsed[0].key, "R1")

    def test_docx_table_found_by_headers(self):
        data = docx_bytes([["구분", "성명", "서명", "일자"], ["승인", "칠은서", "", "2026-09-25"]], [["항목", "목표", "실제", "판정"], ["RPO", "1시간", "11시간", "부적합"]])
        sign = sheets.docx_table(data, "01.docx", "표: 구분, 성명, 서명, 일자", lambda row: "doc")
        self.assertEqual(judge(rule("필수칸", "서명", tab="표: 구분, 성명, 서명, 일자"), sign)[0]["finding_id"], "R1:2")
        result = sheets.docx_table(data, "09.docx", "표: 판정", lambda row: "doc")
        self.assertEqual(judge(rule("값", "판정", "부적합"), result)[0]["judgment"], "failed")
        with self.assertRaisesRegex(sheets.SheetsError, "0개"):
            sheets.docx_table(data, "09.docx", "표: 없는머리글", lambda row: "doc")


class RuleManifestPreflightTest(unittest.TestCase):
    def manifest(self, table_):
        return sheets.validate_v2_rule_manifest(
            table_,
            expected_failed_numbers=tuple(sheets.CHIBBO_FAILED_RULE_NUMBERS),
            expected_failed_control_keys=tuple(sheets.CHIBBO_FAILED_CONTROL_KEYS),
        )

    def test_legacy_headers_are_reported_without_interpreting_rows(self):
        legacy = table("sheet_rules", ["번호", "우선", "스프레드시트", "탭", "판정 규칙", "Fail 조건(열 이름 기준)", "연결 통제 · 인스턴스"],
                       ["1", "1", "04_개인정보_처리현황표", "retention_log", "보유기간", "상태 = 기한 경과", "INF-L-03 · 치뽀 채용 서비스"])
        manifest = self.manifest(legacy)
        self.assertFalse(manifest.valid)
        self.assertEqual(manifest.rules, ())
        self.assertEqual(manifest.issues[0].code, "missing_headers")
        self.assertIn(sheets.EXPECTED_RESULT_HEADER, manifest.issues[0].message)

    def test_reports_missing_v2_columns_before_parsing_rows(self):
        incomplete = table("sheet_rules", [*sheets.RULE_HEADERS, sheets.EXPECTED_RESULT_HEADER],
                           ["GOV-C-06", "치뽀컴퍼니 주식회사", "02_통제운영대장", "risk_register", "필수칸", "담당자", "Pass"])
        manifest = self.manifest(incomplete)
        self.assertFalse(manifest.valid)
        self.assertEqual(manifest.rules, ())
        self.assertEqual(manifest.issues[0].code, "missing_headers")
        self.assertIn("번호", manifest.issues[0].message)

    def test_validates_the_documented_62_rule_contract(self):
        manifest = self.manifest(contract_rules_table(*chibbo_contract_rows()))
        self.assertTrue(manifest.valid)
        self.assertEqual(len(manifest.rules), 62)
        self.assertEqual({key for key, judgment in manifest.expected_judgments if judgment == "failed"},
                         {f"R{number}" for number in sheets.CHIBBO_FAILED_RULE_NUMBERS})

    def test_reports_duplicate_and_missing_rule_numbers(self):
        rows = chibbo_contract_rows()
        rows[25][0] = "25"
        manifest = self.manifest(contract_rules_table(*rows))
        self.assertFalse(manifest.valid)
        self.assertIn("duplicate_rule_number", [issue.code for issue in manifest.issues])
        self.assertIn("missing_rule_number", [issue.code for issue in manifest.issues])

    def test_reports_invalid_expected_judgment_and_failed_control_set(self):
        rows = chibbo_contract_rows()
        rows[0][-1] = "검토"
        rows[1][2] = "GOV-C-01"
        manifest = self.manifest(contract_rules_table(*rows))
        self.assertFalse(manifest.valid)
        self.assertIn("invalid_expected_judgment", [issue.code for issue in manifest.issues])
        self.assertIn("unexpected_failed_rules", [issue.code for issue in manifest.issues])
        self.assertIn("unexpected_failed_controls", [issue.code for issue in manifest.issues])

    def test_rejects_malformed_extra_rule_instead_of_ignoring_it(self):
        rows = chibbo_contract_rows()
        rows.append(["63", "1", "NOT-A-CONTROL", "", "치뽀컴퍼니 주식회사", "02_통제운영대장",
                     "risk_register", "필수칸", "담당자", "", "", "전체", "", "자동", "Pass"])
        manifest = self.manifest(contract_rules_table(*rows))
        self.assertFalse(manifest.valid)
        self.assertIn("rule_count", [issue.code for issue in manifest.issues])
        self.assertIn("invalid_control_key", [issue.code for issue in manifest.issues])

    def test_never_includes_malformed_cell_values_in_manifest_output(self):
        rows = chibbo_contract_rows()
        rows.append(["secret-rule-number", "1", "secret@example.invalid", "", "치뽀컴퍼니 주식회사", "02_통제운영대장",
                     "risk_register", "필수칸", "담당자", "", "", "전체", "", "자동", "not-a-judgment"])
        output = json.dumps(self.manifest(contract_rules_table(*rows)).as_dict(), ensure_ascii=False)
        self.assertNotIn("secret-rule-number", output)
        self.assertNotIn("secret@example.invalid", output)
        self.assertNotIn("not-a-judgment", output)

    def test_contract_cli_bypasses_runtime_settings(self):
        targets = sheets.Targets({}, "00_인스턴스_및_증적목록", "sheet_rules", "control_links", {}, {})
        source = FakeSource({("00_인스턴스_및_증적목록", "sheet_rules"): contract_rules_table(*chibbo_contract_rows())})
        with patch.object(sheets, "load_targets", return_value=targets) as load_targets, \
             patch.object(sheets, "LocalSource", return_value=source), \
             patch("builtins.print"):
            result = sheets.main(["--local-dir", "evidence", "--check-chibbo-contract"])
        self.assertEqual(result, 0)
        load_targets.assert_called_once_with({})


class InstanceScopeTest(unittest.TestCase):
    def source(self):
        return FakeSource({
            ("00_인스턴스_및_증적목록", "sheet_rules"): rules_table(
                ["1", "1", "GOV-C-06", "", "치뽀컴퍼니 주식회사", "02_통제운영대장", "risk_register", "필수칸", "담당자", "", "", "전체", ""],
                ["2", "1", "LCM-L-06", "", "치뽀 채용 서비스", "02_통제운영대장", "risk_register", "필수칸", "담당자", "", "", "전체", ""],
                ["3", "2", "IAM-C-03", "", "치뽀 사내 HR 시스템", "02_통제운영대장", "risk_register", "필수칸", "담당자", "", "", "전체", ""],
            ),
            ("02_통제운영대장", "risk_register"): table("risk_register", ["위험ID", "담당자"], ["R-08", None]),
            ("00_인스턴스_및_증적목록", "control_links"): table("control_links", ["파일", "통제 코드", "연결 인스턴스"],
                                                            ["08_침해사고대응_및_복구절차서.docx", "IEM-C-02", "치뽀 채용 서비스"]),
        })

    def test_unconfigured_instance_reads_nothing(self):
        source = self.source()
        self.assertEqual(sheets.collect_for_instance("GOV-C-06", "030001000001", settings=settings(), source=source), [])
        self.assertEqual(source.calls, [])
        empty = settings(instances={"치뽀컴퍼니 주식회사": ""})
        self.assertEqual(sheets.configured_targets(empty, source), set())
        self.assertEqual(source.calls, [])

    def test_global_supporting_document_does_not_depend_on_instance_ids_or_sheet_rules(self):
        links = sheets.document_links(global_supporting_settings(), FakeSource({}), instance_id="039999999999")

        self.assertEqual([(link.file, link.instance_id, link.control_keys, link.role, link.scope) for link in links if link.role == "supporting"], [
            (RECOVERY_REPORT_FILE, None, ("CON-C-02", "CON-C-08", "CON-E-02"), "supporting", "all_matching_instances"),
        ])

    def test_legacy_sheet_rules_never_run_or_create_targets(self):
        source = self.source()
        self.assertEqual(sheets.collect_for_instance("GOV-C-06", COMPANY, settings=settings(), source=source, today=TODAY), [])
        self.assertEqual(sheets.collect_for_instance("LCM-L-06", COMPANY, settings=settings(), source=source, today=TODAY), [])
        self.assertEqual(sheets.collect_for_instance("LCM-L-06", SERVICE, settings=settings(), source=source, today=TODAY), [])
        self.assertEqual(
            sheets.configured_targets(settings(), source),
            set(),
        )
        self.assertEqual(source.calls, [])

    def test_missing_legacy_sheet_rules_do_not_create_an_inconclusive_result(self):
        self.assertEqual(sheets.collect_for_instance("GOV-C-06", COMPANY, settings=settings(), source=FakeSource({})), [])

    def test_document_links_use_control_links_without_reading_sheet_rules(self):
        source = self.source()
        links = sheets.document_links(settings(), source)
        self.assertEqual([(l.file, l.instance_id, l.control_keys, l.role) for l in links], [
            ("01_정보보호및개인정보보호_정책서.docx", None, ("GOV-C-02",), "judgment_basis"),
            ("05_인원·권한_관리대장", None, ("IAM-C-03",), "judgment_basis"),
            ("08_침해사고대응_및_복구절차서.docx", None, ("IEM-C-03", "IEM-C-18", "IEM-E-04"), "judgment_basis"),
            ("08_침해사고대응_및_복구절차서.docx", SERVICE, ("IEM-C-02",), "supporting"),
            (RECOVERY_REPORT_FILE, None, ("CON-C-02", "CON-C-08", "CON-E-02"), "supporting"),
            (TVM_C_06_FILE, PRODUCT_ASSET, ("TVM-C-06",), "judgment_basis"),
            (TVM_C_06_FILE, PRODUCT_HR, ("TVM-C-06",), "judgment_basis"),
            (TVM_C_06_FILE, COMPANY, ("TVM-C-06",), "judgment_basis"),
            (TVM_C_06_FILE, PLATFORM, ("TVM-C-06",), "judgment_basis"),
            (TVM_E_03_FILE, PRODUCT_ASSET, ("TVM-E-03",), "judgment_basis"),
            (TVM_E_03_FILE, PRODUCT_HR, ("TVM-E-03",), "judgment_basis"),
            (TVM_E_03_FILE, PLATFORM, ("TVM-E-03",), "judgment_basis"),
            (TVM_E_04_FILE, PRODUCT_ASSET, ("TVM-E-04",), "judgment_basis"),
            (TVM_E_04_FILE, PRODUCT_HR, ("TVM-E-04",), "judgment_basis"),
            (TVM_E_04_FILE, PLATFORM, ("TVM-E-04",), "judgment_basis"),
        ])
        self.assertNotIn(("00_인스턴스_및_증적목록", "sheet_rules"), source.calls)

    def test_document_links_canary_filter_excludes_other_instances(self):
        links = sheets.document_links(settings(), self.source(), instance_id=COMPANY)
        self.assertEqual([(link.file, link.instance_id, link.role) for link in links], [
            ("01_정보보호및개인정보보호_정책서.docx", COMPANY, "judgment_basis"),
            ("05_인원·권한_관리대장", COMPANY, "judgment_basis"),
            ("08_침해사고대응_및_복구절차서.docx", COMPANY, "judgment_basis"),
            (RECOVERY_REPORT_FILE, None, "supporting"),
            (TVM_C_06_FILE, COMPANY, "judgment_basis"),
        ])

    def test_unconfigured_control_links_do_not_block_automatic_document_check(self):
        values = presence_settings()
        payload = json.loads(values["GOOGLE_SHEETS_TARGETS_JSON"])
        payload["files"]["00_인스턴스_및_증적목록"]["drive_id"] = ""
        source = FakeSource({})

        links = sheets.document_links(
            {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload, ensure_ascii=False)},
            source,
            instance_id=COMPANY,
        )

        self.assertEqual([(link.file, link.instance_id, link.role) for link in links], [
            ("01_정보보호및개인정보보호_정책서.docx", COMPANY, "judgment_basis"),
            ("05_인원·권한_관리대장", COMPANY, "judgment_basis"),
            ("08_침해사고대응_및_복구절차서.docx", COMPANY, "judgment_basis"),
            (RECOVERY_REPORT_FILE, None, "supporting"),
            (TVM_C_06_FILE, COMPANY, "judgment_basis"),
        ])
        self.assertEqual(source.calls, [])

    def test_control_link_provider_error_is_not_silently_ignored(self):
        source = self.source()
        original = source.table

        def table_with_provider_failure(file, tab):
            if tab == "control_links":
                raise sheets.SheetsError("Google API에 연결하지 못했습니다.")
            return original(file, tab)

        source.table = table_with_provider_failure
        with self.assertRaisesRegex(sheets.SheetsError, "연결"):
            sheets.document_links(settings(), source)

    def test_control_link_format_error_is_not_silently_ignored(self):
        source = self.source()
        source.tables[("00_인스턴스_및_증적목록", "control_links")] = table(
            "control_links", ["파일", "통제 코드"], ["02_통제운영대장", "GOV-C-06"],
        )
        with self.assertRaisesRegex(sheets.SheetsError, "머리글"):
            sheets.document_links(settings(), source)

    def test_control_link_unknown_file_is_not_silently_ignored(self):
        source = self.source()
        source.tables[("00_인스턴스_및_증적목록", "control_links")] = table(
            "control_links", ["파일", "통제 코드", "연결 인스턴스"],
            ["99_없는파일.pdf", "GOV-C-01", "치뽀컴퍼니 주식회사"],
        )
        with self.assertRaisesRegex(sheets.SheetsError, "targets files"):
            sheets.document_links(settings(), source)


class InstanceModeTest(unittest.TestCase):
    def source(self):
        return FakeSource({("00_인스턴스_및_증적목록", "sheet_rules"): rules_table(
            ["1", "1", "GOV-C-09", "", "치뽀컴퍼니 주식회사", "02_통제운영대장", "meeting_minutes", "필수칸", "승인 서명", "", "", "마지막 행", "", "하이브리드"],
            ["2", "2", "GOV-C-09", "", "치뽀컴퍼니 주식회사", "02_통제운영대장", "officer_appointment", "필수칸", "성명", "", "", "전체", "", "자동"],
            ["3", "2", "GOV-C-05", "", "치뽀컴퍼니 주식회사", "02_통제운영대장", "risk_appetite", "필수칸", "승인자", "", "", "전체", "", "자동"],
        )})

    def test_mode_never_comes_from_legacy_sheet_rules(self):
        source = self.source()
        self.assertIsNone(sheets.instance_collection_mode("GOV-C-09", COMPANY, settings=settings(), source=source))
        self.assertIsNone(sheets.instance_collection_mode("GOV-C-05", COMPANY, settings=settings(), source=source))
        self.assertIsNone(sheets.instance_collection_mode("GOV-C-04", COMPANY, settings=settings(), source=source))
        self.assertIsNone(sheets.instance_collection_mode("GOV-C-09", "030001000001", settings=settings(), source=source))

    def test_snapshot_records_mode_and_creates_a_missing_published_definition(self):
        control = snapshots.ScheduledControl(id="090001000009", instance_id=COMPANY, common_control_id="080001000009",
                                             control_key="GOV-C-09", title="경영진 책임", frequency="daily",
                                             created_at=datetime(2026, 9, 1, tzinfo=timezone.utc))
        inserted = []

        def answer(text, params):
            if "INSERT INTO testing.test_definitions" in text:
                inserted.append(params)
            if "title <> %s" in text or "control_evidence_links" in text:
                return []
            if "SELECT revision.id" in text or "SELECT id FROM evidence.evidence_assets" in text:
                return [{"id": "150001000001"}]
            if "COALESCE(max(version_no)" in text:
                return [{"version_no": 0}]
            return []

        connection = ScriptedConnection(answer)
        with patch.object(snapshots.storage, "put_bytes", return_value="v1"):
            snapshots.materialize_control_now(connection, control, collected_at=datetime(2026, 10, 3, tzinfo=timezone.utc), collect=lambda key: [],
                                              instance_collect=lambda key, instance: [], instance_mode=lambda key, instance: "hybrid_collection")
        self.assertEqual(inserted[0][2], "GOV-C-09 · 경영진 책임")
        version = next(params for text, params in connection.executed if "INSERT INTO evidence.evidence_versions" in text)
        self.assertEqual(json.loads(version[-1])["instance_collection_mode"], "hybrid_collection")

    def test_latest_snapshot_mode_overrides_the_published_mode_for_that_instance_control(self):
        hybrid = ScriptedConnection(lambda text, params: [{"mode": "hybrid_collection"}])
        self.assertEqual(snapshots.effective_collection_mode(hybrid, "090001000009", "manual_upload"), "hybrid_collection")
        none = ScriptedConnection(lambda text, params: [{"mode": None}])
        self.assertEqual(snapshots.effective_collection_mode(none, "090001000009", "manual_upload"), "manual_upload")
        self.assertEqual(snapshots.effective_collection_mode(ScriptedConnection(lambda text, params: []), "090001000009", None), None)


class DocumentPresenceCollectorTest(unittest.TestCase):
    file = "01_정보보호및개인정보보호_정책서.docx"

    def source(self, value):
        return FakeSource({}, presences={
            self.file: value,
        })

    def test_active_native_drive_file_passes_without_loading_sheet_rules_or_content(self):
        source = self.source(sheets.FilePresence(
            self.file,
            self.file,
            "application/haansoftdocx",
            f"https://drive.google.com/file/d/{POLICY_FILE_ID}/view",
        ))

        observations = sheets.collect_document_presence_for_instance(
            "GOV-C-02", COMPANY, settings=presence_settings(), source=source,
        )

        self.assertEqual(sheets.document_presence_targets(presence_settings()), set())
        self.assertEqual(sheets.all_active_instance_document_presence_controls(presence_settings()), PRODUCT_PRESENCE_CONTROLS)
        self.assertEqual(sheets.instance_collection_mode("GOV-C-02", COMPANY, settings=presence_settings()), "automated_collection")
        self.assertEqual([(item["source"], item["judgment"], item["finding_id"]) for item in observations], [
            ("Google Drive", "passed", "GOV-C-02"),
        ])
        self.assertEqual(source.calls, [(self.file, "presence")])

    def test_pdf_presence_is_supporting_only_and_never_an_automatic_pass(self):
        source = self.source(sheets.FilePresence(
            self.file, "01_정보보호및개인정보보호_정책서.pdf", sheets.PDF_MIME, "https://drive.example/policy.pdf",
        ))

        observations = sheets.collect_document_presence_for_instance(
            "GOV-C-02", COMPANY, settings=presence_settings(), source=source,
        )

        self.assertEqual([item["judgment"] for item in observations], ["inconclusive"])
        self.assertIn("보조 증적", observations[0]["summary"])
        self.assertEqual(source.calls, [(self.file, "presence")])

    def test_all_active_scope_applies_to_each_instance_control_without_static_ids(self):
        presence = sheets.FilePresence(self.file, self.file, "application/haansoftdocx", "https://drive.example/policy")
        settings = all_active_presence_settings()

        company = sheets.collect_document_presence_for_instance(
            "GOV-C-02", COMPANY, settings=settings, source=self.source(presence),
        )
        service = sheets.collect_document_presence_for_instance(
            "GOV-C-02", SERVICE, settings=settings, source=self.source(presence),
        )

        self.assertEqual(sheets.document_presence_targets(settings), set())
        self.assertEqual(sheets.all_active_instance_document_presence_controls(settings), PRODUCT_PRESENCE_CONTROLS)
        self.assertEqual(sheets.instance_collection_mode("GOV-C-02", COMPANY, settings=settings), "automated_collection")
        self.assertEqual(sheets.instance_collection_mode("GOV-C-02", SERVICE, settings=settings), "automated_collection")
        self.assertEqual([item["judgment"] for item in company], ["passed"])
        self.assertEqual([item["judgment"] for item in service], ["passed"])

    def test_all_active_scope_rejects_an_instance_id_or_unknown_scope(self):
        invalid = json.loads(all_active_presence_settings()["GOOGLE_SHEETS_TARGETS_JSON"])
        invalid["files"]["invalid.docx"] = {"drive_id": "invalid-file"}
        invalid["document_presence_checks"][0]["control_key"] = "GOV-C-77"
        invalid["document_presence_checks"][0]["file"] = "invalid.docx"
        invalid["document_presence_checks"][0]["instance_id"] = COMPANY
        with self.assertRaisesRegex(sheets.SheetsError, "all_active_instances"):
            sheets.load_targets({"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(invalid, ensure_ascii=False)})
        invalid["document_presence_checks"][0].pop("instance_id")
        invalid["document_presence_checks"][0]["scope"] = "everywhere"
        with self.assertRaisesRegex(sheets.SheetsError, "all_active_instances"):
            sheets.load_targets({"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(invalid, ensure_ascii=False)})

    def test_presence_check_creates_only_its_instance_judgment_evidence_link(self):
        source = FakeSource({})

        links = sheets.document_links(presence_settings(), source, instance_id=COMPANY)

        self.assertIn(
            (self.file, COMPANY, ("GOV-C-02",), "judgment_basis"),
            [(link.file, link.instance_id, link.control_keys, link.role) for link in links],
        )
        self.assertNotIn(("00_인스턴스_및_증적목록", "sheet_rules"), source.calls)

    def test_reachable_missing_evidence_is_failed_but_provider_failures_are_inconclusive(self):
        for error, judgment in (
            (sheets.DocumentMissingError("휴지통"), "failed"),
            (sheets.SheetsError("HTTP 403"), "inconclusive"),
            (sheets.SheetsError("HTTP 404"), "inconclusive"),
            (sheets.SheetsError("연결하지 못했습니다"), "inconclusive"),
            (sheets.SheetsError("메타데이터 형식"), "inconclusive"),
        ):
            with self.subTest(error=str(error)):
                observations = sheets.collect_document_presence_for_instance(
                    "GOV-C-02", COMPANY, settings=presence_settings(), source=self.source(error),
                )
                self.assertEqual([item["judgment"] for item in observations], [judgment])

    def test_missing_folder_evidence_uses_the_folder_reference_not_a_stale_file_id(self):
        values = presence_settings()
        payload = json.loads(values["GOOGLE_SHEETS_TARGETS_JSON"])
        payload["files"][self.file]["drive_id"] = ""
        values["GOOGLE_SHEETS_TARGETS_JSON"] = json.dumps(payload, ensure_ascii=False)

        observation = sheets.collect_document_presence_for_instance(
            "GOV-C-02", COMPANY, settings=values,
            source=self.source(sheets.DocumentMissingError("파일 없음")),
        )[0]

        self.assertEqual(observation["judgment"], "failed")
        self.assertEqual(observation["reference"], f"https://drive.google.com/drive/folders/{POLICY_FOLDER_ID}")

    def test_live_dispatch_covers_explicit_presence_and_ledger_checks_without_rules(self):
        expected = [{"source": "Google Drive", "target": self.file, "reference": "drive", "observed_at": "2026-10-03T00:00:00Z", "judgment": "passed", "summary": "fixture"}]
        with patch.object(live.google_sheets, "has_document_presence_target", return_value=True), \
             patch.object(live.google_sheets, "collect_document_presence_for_instance", return_value=expected) as presence, \
             patch.object(live.google_sheets, "collect_for_instance") as ledger:
            self.assertEqual(live.collect_for_instance("GOV-C-02", COMPANY), expected)
        presence.assert_called_once_with("GOV-C-02", COMPANY)
        ledger.assert_not_called()
        with patch.object(live.google_sheets, "has_document_presence_target", return_value=False), \
             patch.object(live.google_sheets, "configured_targets", return_value={("AST-C-07", COMPANY)}), \
             patch.object(live.google_sheets, "collect_for_instance", return_value=expected) as ledger:
            self.assertEqual(live.collect_for_instance("AST-C-07", COMPANY), expected)
        ledger.assert_called_once_with("AST-C-07", COMPANY)
        with patch.object(live.google_sheets, "configured_targets", side_effect=sheets.SheetsError("rules unavailable")), \
             patch.object(live.google_sheets, "document_presence_targets", return_value={("GOV-C-02", COMPANY)}), \
             patch.object(live.tvm, "configured_targets", return_value=set()):
            self.assertEqual(live.instance_collector_targets(), set())

    def test_live_target_discovery_unions_presence_and_ledger_checks(self):
        with patch.object(live.google_sheets, "document_presence_targets", return_value={("GOV-C-02", COMPANY)}), \
             patch.object(live.google_sheets, "configured_targets", return_value={("AST-C-07", COMPANY)}), \
             patch.object(live.tvm, "configured_targets", return_value=set()):
            self.assertEqual(live.instance_collector_targets(), {
                ("GOV-C-02", COMPANY),
                ("AST-C-07", COMPANY),
            })

    def test_other_instances_receive_the_global_policy_presence_observation(self):
        observations = sheets.collect_document_presence_for_instance(
            "GOV-C-02", SERVICE, settings=presence_settings(), source=self.source(sheets.FilePresence(self.file, self.file, sheets.DOCX_MIME, "drive")),
        )
        self.assertEqual([item["judgment"] for item in observations], ["passed"])


class IncidentProcedurePresenceCollectorTest(unittest.TestCase):
    controls = ("IEM-C-03", "IEM-C-18", "IEM-E-04")

    def source(self, presence):
        return FakeSource({}, presences={INCIDENT_PROCEDURE_FILE: presence})

    def test_active_procedure_passes_for_each_configured_active_control(self):
        values = incident_procedure_presence_settings()
        presence = sheets.FilePresence(
            INCIDENT_PROCEDURE_FILE,
            INCIDENT_PROCEDURE_FILE,
            "application/haansoftdocx",
            "https://drive.example/incident-procedure",
        )

        for control_key in self.controls:
            with self.subTest(control_key=control_key):
                observations = sheets.collect_document_presence_for_instance(
                    control_key, COMPANY, settings=values, source=self.source(presence),
                )
                self.assertEqual([item["judgment"] for item in observations], ["passed"])
                self.assertEqual(observations[0]["finding_id"], control_key)
        self.assertEqual(
            sheets.all_active_instance_document_presence_controls(values),
            PRODUCT_PRESENCE_CONTROLS,
        )

    def test_missing_procedure_is_failed_but_drive_errors_are_inconclusive(self):
        values = incident_procedure_presence_settings()
        cases = (
            (sheets.DocumentMissingError("파일 없음"), "failed"),
            (sheets.SheetsError("Google API에 연결하지 못했습니다."), "inconclusive"),
            (sheets.SheetsError("Google Drive 파일 검색 응답 형식이 올바르지 않습니다."), "inconclusive"),
        )

        for presence, expected in cases:
            with self.subTest(expected=expected):
                observations = sheets.collect_document_presence_for_instance(
                    "IEM-E-04", COMPANY, settings=values, source=self.source(presence),
                )
                self.assertEqual([item["judgment"] for item in observations], [expected])

    def test_one_document_is_judgment_basis_for_only_the_three_configured_controls(self):
        links = sheets.document_links(
            incident_procedure_presence_settings(), FakeSource({}), instance_id=COMPANY,
        )

        self.assertIn(
            sheets.DocumentLink(
                INCIDENT_PROCEDURE_FILE,
                COMPANY,
            self.controls,
                "judgment_basis",
                "all_active_instances",
            ),
            links,
        )


class LedgerDueDateCollectorTest(unittest.TestCase):
    file = "05_인원·권한_관리대장"
    tab = "device_assignment"

    def source(self, *rows, headers=("자산", "반납일")):
        return FakeSource({(self.file, self.tab): table(self.tab, headers, *rows)})

    def test_overdue_returns_fail_and_current_or_future_dates_pass(self):
        source = self.source(
            ("노트북-A", date(2026, 10, 2)),
            ("노트북-B", date(2026, 10, 3)),
            ("노트북-C", date(2026, 10, 4)),
            ("노트북-D", ""),
        )

        observations = sheets.collect_for_instance(
            "AST-C-07", COMPANY, settings=all_active_device_due_settings(), source=source, today=TODAY,
        )

        self.assertEqual([item["judgment"] for item in observations], ["failed"])
        self.assertIn("2026-10-02", observations[0]["summary"])
        self.assertEqual(observations[0]["reference"], "link:device_assignment!A2")
        self.assertEqual(source.calls, [(self.file, self.tab)])

    def test_no_overdue_return_date_is_passed(self):
        observations = sheets.collect_for_instance(
            "AST-C-07", COMPANY,
            settings=all_active_device_due_settings(),
            source=self.source(("노트북-B", date(2026, 10, 3)), ("노트북-C", date(2026, 10, 4))),
            today=TODAY,
        )

        self.assertEqual([item["judgment"] for item in observations], ["passed"])

    def test_read_header_and_date_format_failures_are_inconclusive(self):
        cases = (
            (FakeSource({}), "반납일을 확인하지 못했습니다"),
            (self.source(("노트북-A", "2026년 10월 2일")), "반납일 형식을 해석하지 못했습니다"),
            (self.source(("노트북-A", "2026-10-02"), headers=("자산", "예정일")), "반납일 머리글"),
        )
        for source, detail in cases:
            with self.subTest(detail=detail):
                observations = sheets.collect_for_instance(
                    "AST-C-07", COMPANY, settings=all_active_device_due_settings(), source=source, today=TODAY,
                )
                self.assertEqual([item["judgment"] for item in observations], ["inconclusive"])
                self.assertIn(detail, observations[0]["summary"])

    def test_overdue_return_is_not_hidden_by_another_row_with_an_invalid_date(self):
        observations = sheets.collect_for_instance(
            "AST-C-07", COMPANY,
            settings=all_active_device_due_settings(),
            source=self.source(("노트북-A", "2026-10-02"), ("노트북-B", "날짜 미정")),
            today=TODAY,
        )

        self.assertEqual([item["judgment"] for item in observations], ["failed", "inconclusive"])
        self.assertEqual(snapshots.judgment_for(observations), "failed")

    def test_legacy_instance_scoped_ledger_override_is_ignored(self):
        source = self.source(("노트북-A", date(2026, 10, 2)))

        self.assertEqual(sheets.collect_for_instance("AST-C-07", COMPANY, settings=device_due_date_settings(), source=source, today=TODAY), [])
        links = sheets.document_links(device_due_date_settings(), source=source, instance_id=COMPANY)
        device_links = [link for link in links if link.file == self.file and "AST-C-07" in link.control_keys]
        self.assertEqual(device_links, [])
        self.assertEqual(sheets.configured_targets(device_due_date_settings()), set())

    def test_all_active_ledger_scope_applies_without_an_instance_id(self):
        settings = all_active_device_due_settings()
        source = self.source(("노트북-A", date(2026, 10, 2)))

        company = sheets.collect_for_instance("AST-C-07", COMPANY, settings=settings, source=source, today=TODAY)
        service = sheets.collect_for_instance("AST-C-07", SERVICE, settings=settings, source=source, today=TODAY)
        links = sheets.document_links(settings, source=source)

        self.assertEqual(sheets.configured_targets(settings), set())
        self.assertEqual(sheets.all_active_instance_ledger_controls(settings), {"AST-C-07"})
        self.assertEqual([item["judgment"] for item in company], ["failed"])
        self.assertEqual([item["judgment"] for item in service], ["failed"])
        self.assertEqual(
            [(link.file, link.instance_id, link.scope) for link in links if link.file == self.file],
            [(self.file, None, "all_active_instances")],
        )


class PersonnelIamLifecycleLedgerTest(unittest.TestCase):
    file = "05_인원·권한_관리대장"
    tab = "personnel"

    def source(self, *rows, headers=("사번", "이름", "퇴사일")):
        return FakeSource({(self.file, self.tab): table(self.tab, headers, *rows)})

    def check(self, values=None):
        configured = values or personnel_iam_lifecycle_settings()
        return sheets.personnel_iam_lifecycle_checks("IAM-C-03", COMPANY, settings=configured)[0]

    def test_all_active_check_is_judgment_basis_for_each_active_iam_c03_instance(self):
        values = personnel_iam_lifecycle_settings()
        source = self.source(("EMP-0001", "Fixture", date(2026, 10, 2)))

        self.assertEqual(sheets.configured_targets(values), set())
        self.assertEqual(sheets.all_active_instance_personnel_iam_lifecycle_controls(values), {"IAM-C-03"})
        self.assertEqual(sheets.instance_collection_mode("IAM-C-03", SERVICE, settings=values), "hybrid_collection")
        lifecycle_links = [
            link for link in sheets.document_links(values, source=source, instance_id=SERVICE)
            if link.file == self.file and link.control_keys == ("IAM-C-03",)
        ]
        self.assertEqual(
            lifecycle_links,
            [sheets.DocumentLink(self.file, SERVICE, ("IAM-C-03",), "judgment_basis", "all_active_instances")],
        )

    def test_reads_employee_id_and_optional_termination_date_without_exposing_row_values(self):
        ledger = sheets.personnel_lifecycle_ledger(
            self.check(),
            settings=personnel_iam_lifecycle_settings(),
            source=self.source(("EMP-0001", "Fixture", date(2026, 10, 2)), ("EMP-0002", "Fixture", "")),
        )

        self.assertEqual(ledger.reference, "link:personnel")
        self.assertEqual(
            [(record.employee_id, record.termination_date, record.row_number) for record in ledger.records],
            [("EMP-0001", date(2026, 10, 2), 2), ("EMP-0002", None, 3)],
        )

    def test_missing_or_ambiguous_personnel_identifiers_are_inconclusive_inputs(self):
        cases = (
            (self.source(("", "Fixture", "2026-10-01")), "사번이 비어"),
            (self.source(("EMP-0001", "Fixture", "2026년 10월 1일")), "퇴사일 형식"),
            (self.source(("EMP-0001", "Fixture", ""), ("EMP-0001", "Fixture", "2026-10-01")), "사번이 중복"),
            (self.source(("EMP-0001", "Fixture", ""), headers=("사번", "이름", "퇴직일")), "머리글"),
        )
        for source, detail in cases:
            with self.subTest(detail=detail):
                with self.assertRaisesRegex(sheets.SheetsError, detail):
                    sheets.personnel_lifecycle_ledger(
                        self.check(), settings=personnel_iam_lifecycle_settings(), source=source,
                    )


class IdentityBindingLedgerTest(unittest.TestCase):
    personnel = ("05_인원·권한_관리대장", "personnel")
    exceptions = ("15_계정_예외_대장", "entra_exceptions")
    exception_headers = ("계정(UPN)", "사유", "승인자", "만료일")

    def source(self, people=(), granted=(), *, exception_headers=None):
        return FakeSource({
            self.personnel: table("personnel", ("사번", "이름", "퇴사일"), *people),
            self.exceptions: table("entra_exceptions", exception_headers or self.exception_headers, *granted),
        })

    def test_bundled_configuration_names_the_personnel_and_exception_ledgers(self):
        check = sheets.identity_binding_check("IAM-E-01")
        self.assertEqual((check.personnel_file, check.personnel_tab), self.personnel)
        self.assertEqual((check.exception_file, check.exception_tab), self.exceptions)
        with self.assertRaisesRegex(sheets.SheetsError, "identity_binding_checks"):
            sheets.identity_binding_check("IAM-C-03")

    def test_reads_people_and_case_folded_exceptions_even_when_an_override_omits_the_files(self):
        ledger = sheets.identity_binding_ledger(
            sheets.identity_binding_check("IAM-E-01"),
            settings=settings(),  # the runtime override does not list either ledger file
            source=self.source(
                (("EMP-0001", "Fixture", ""), ("EMP-0002", "Fixture", date(2026, 8, 14))),
                (("Admin@Tenant.Example", "fixture reason", "fixture approver", "2027-01-16"),),
            ),
        )
        self.assertEqual(dict(ledger.personnel), {"EMP-0001": None, "EMP-0002": date(2026, 8, 14)})
        self.assertEqual(dict(ledger.exceptions), {"admin@tenant.example": date(2027, 1, 16)})
        self.assertEqual(ledger.references, ("link:personnel", "link:entra_exceptions"))

    def test_incomplete_or_ambiguous_rows_make_the_join_untrustworthy(self):
        person = ("EMP-0001", "Fixture", "")
        valid = ("a@tenant.example", "reason", "approver", "2027-01-16")
        cases = (
            (self.source((("", "Fixture", ""),)), "사번이 비어"),
            (self.source((person, person)), "사번이 중복"),
            (self.source((("EMP-0001", "Fixture", "언젠가"),)), "퇴사일 형식"),
            (self.source((person,), (("", "reason", "approver", "2027-01-16"),)), "계정이 비어"),
            (self.source((person,), (valid, ("A@tenant.example", "reason", "approver", "2027-01-16"))), "계정이 중복"),
            (self.source((person,), (("a@tenant.example", "", "approver", "2027-01-16"),)), "사유 또는 승인자"),
            (self.source((person,), (("a@tenant.example", "reason", "", "2027-01-16"),)), "사유 또는 승인자"),
            (self.source((person,), (("a@tenant.example", "reason", "approver", "곧"),)), "만료일 형식"),
            (self.source((person,), (valid,), exception_headers=("계정", "사유", "승인자", "만료일")), "머리글"),
        )
        for source, detail in cases:
            with self.subTest(detail=detail):
                with self.assertRaisesRegex(sheets.SheetsError, detail):
                    sheets.identity_binding_ledger(sheets.identity_binding_check("IAM-E-01"), settings=settings(), source=source)


class GoogleDriveSourceTest(unittest.TestCase):
    def setUp(self):
        sheets.clear_cache()

    def test_reads_sheet_values_and_builds_row_links(self):
        responses = [
            {"id": "sheet-02", "name": "02_통제운영대장", "mimeType": sheets.GOOGLE_SHEETS_MIME, "size": "123", "trashed": False},
            {"properties": {"title": "02_통제운영대장"}, "sheets": [{"properties": {"title": "risk_register", "sheetId": 77}}]},
            {"valueRanges": [{"values": [["위험ID", "기한"], ["R-1", "2026. 9. 30"]]}]},
            {"valueRanges": [{"values": [["위험ID", "기한"], ["R-1", 46295]]}]},
        ]
        values = settings()
        payload = json.loads(values["GOOGLE_SHEETS_TARGETS_JSON"])
        payload["files"]["fixture-procedure.docx"] = {"drive_id": "doc-08", "local_file": "fixture-procedure.docx"}
        values["GOOGLE_SHEETS_TARGETS_JSON"] = json.dumps(payload, ensure_ascii=False)
        source = sheets.GoogleDriveSource(sheets.load_targets(values), values)
        urls = []
        with patch.object(source, "_access_token", return_value="token"), \
             patch.object(source, "_request", side_effect=lambda url, **_: urls.append(url) or json.dumps(responses.pop(0)).encode()):
            risk = source.table("02_통제운영대장", "risk_register")
        self.assertEqual(risk.link(2), "https://docs.google.com/spreadsheets/d/sheet-02/edit#gid=77&range=A2")
        self.assertEqual(sheets.as_date(risk.rows[0][1]["기한"]), date(2026, 9, 30))
        self.assertIn("valueRenderOption=FORMATTED_VALUE", urls[2])
        self.assertIn("dateTimeRenderOption=SERIAL_NUMBER", urls[3])

    def test_docx_is_downloaded_from_drive(self):
        data = docx_bytes([["대상", "기한", "담당", "근거"], ["고객사", "24시간", "칠은서", "계약"]])
        values = settings(files={
            **TARGETS["files"],
            "fixture-procedure.docx": {"drive_id": "doc-08", "local_file": "fixture-procedure.docx"},
        })
        source = sheets.GoogleDriveSource(sheets.load_targets(values), values)
        responses = [
            json.dumps({"id": "doc-08", "name": "08.docx", "mimeType": sheets.DOCX_MIME, "size": str(len(data)), "trashed": False}).encode(),
            data,
        ]
        with patch.object(source, "_access_token", return_value="token"), patch.object(source, "_request", side_effect=responses) as request:
            notice = source.table("fixture-procedure.docx", "표: 대상, 기한")
            ref = source.document("fixture-procedure.docx")
        self.assertIn("doc-08?alt=media", request.call_args_list[1].args[0])
        self.assertEqual(notice.link(2), "https://drive.google.com/file/d/doc-08/view")
        self.assertEqual(ref.fingerprint, sheets.hashlib.sha256(data).hexdigest())

    def test_haansoft_docx_is_parsed_and_copied_as_evidence(self):
        data = docx_bytes([["대상", "기한"], ["고객사", "24시간"]])
        values = settings(files={
            **TARGETS["files"],
            "fixture-procedure.docx": {"drive_id": "doc-08", "local_file": "fixture-procedure.docx"},
        })
        source = sheets.GoogleDriveSource(sheets.load_targets(values), values)
        responses = [
            json.dumps({"id": "doc-08", "name": "08.docx", "mimeType": sheets.HAANSOFT_DOCX_MIME, "size": str(len(data)), "trashed": False}).encode(),
            data,
        ]
        with patch.object(source, "_access_token", return_value="token"), patch.object(source, "_request", side_effect=responses):
            notice = source.table("fixture-procedure.docx", "표: 대상, 기한")
            ref = source.document("fixture-procedure.docx")

        self.assertEqual(notice.rows[0][1]["대상"].text, "고객사")
        self.assertEqual(ref.media_type, sheets.HAANSOFT_DOCX_MIME)
        self.assertEqual(ref.filename, "fixture-procedure.docx")
        self.assertEqual(ref.fetch(), data)

        sheets.clear_cache()
        source = sheets.GoogleDriveSource(sheets.load_targets(values), values)
        bad_metadata = json.dumps({"id": "doc-08", "name": "08.docx", "mimeType": sheets.HAANSOFT_DOCX_MIME, "size": "13", "trashed": False}).encode()
        with patch.object(source, "_access_token", return_value="token"), \
             patch.object(source, "_request", side_effect=[bad_metadata, b"not a docx"]), \
             self.assertRaisesRegex(sheets.SheetsError, "docx 파일을 읽지 못했습니다"):
            source.table("fixture-procedure.docx", "표: 대상, 기한")

    def test_pdf_is_copied_as_evidence_but_not_used_for_table_rules(self):
        data = b"%PDF-1.7\\nfixture\\n%%EOF"
        values = settings(files={
            **TARGETS["files"],
            "fixture-report.pdf": {"drive_id": "report-09", "local_file": "fixture-report.pdf"},
        })
        source = sheets.GoogleDriveSource(sheets.load_targets(values), values)
        metadata = json.dumps({"id": "report-09", "name": "09.pdf", "mimeType": sheets.PDF_MIME, "size": str(len(data)), "trashed": False}).encode()
        with patch.object(source, "_access_token", return_value="token"), patch.object(source, "_request", side_effect=[metadata, data]) as request:
            ref = source.document("fixture-report.pdf")

        self.assertEqual(ref.media_type, sheets.PDF_MIME)
        self.assertEqual(ref.filename, "fixture-report.pdf")
        self.assertEqual(ref.fetch(), data)
        self.assertIn("report-09?alt=media", request.call_args_list[1].args[0])

        sheets.clear_cache()
        source = sheets.GoogleDriveSource(sheets.load_targets(values), values)
        with patch.object(source, "_access_token", return_value="token"), \
             patch.object(source, "_request", return_value=metadata) as request, \
             self.assertRaisesRegex(sheets.SheetsError, "PDF는 표 규칙"):
            source.table("fixture-report.pdf", "표: 대상")
        request.assert_called_once()

    def test_raw_xlsx_is_downloaded_and_parsed_from_drive(self):
        data = xlsx_bytes([["위험ID", "기한"], ["R-1", datetime(2026, 9, 30)]])
        source = sheets.GoogleDriveSource(sheets.load_targets(settings()), settings())
        responses = [
            json.dumps({"id": "sheet-02", "name": "02.xlsx", "mimeType": sheets.XLSX_MIME, "size": str(len(data)), "trashed": False}).encode(),
            data,
        ]
        with patch.object(source, "_access_token", return_value="token"), patch.object(source, "_request", side_effect=responses) as request:
            risk = source.table("02_통제운영대장", "risk_register")
            ref = source.document("02_통제운영대장")
        self.assertEqual(risk.rows[0][1]["위험ID"].text, "R-1")
        self.assertEqual(sheets.as_date(risk.rows[0][1]["기한"]), date(2026, 9, 30))
        self.assertEqual(ref.media_type, sheets.XLSX_MIME)
        self.assertIn("sheet-02?alt=media", request.call_args_list[1].args[0])

    def test_policy_presence_accepts_native_drive_mime_without_content_download(self):
        source = sheets.GoogleDriveSource(sheets.load_targets(presence_settings()), presence_settings())
        with patch.object(source, "_access_token", return_value="token"), \
             patch.object(source, "_request", return_value=json.dumps(policy_search(
                 policy_file(size=str(sheets.MAX_BYTES + 1)),
             )).encode()) as request:
            found = source.presence("01_정보보호및개인정보보호_정책서.docx")
        self.assertEqual(found.media_type, "application/haansoftdocx")
        self.assertEqual(found.link, f"https://drive.google.com/file/d/{POLICY_FILE_ID}/view")
        request.assert_called_once()
        metadata_url = request.call_args.args[0]
        self.assertIn("/drive/v3/files?", metadata_url)
        self.assertIn("orderBy=modifiedTime+desc", metadata_url)
        self.assertIn("includeItemsFromAllDrives=true", metadata_url)
        self.assertIn("fields=files%28id%2Cname%2CmimeType%2Ctrashed%2CmodifiedTime%2Cparents%29", metadata_url)
        self.assertNotIn("size", metadata_url)
        self.assertNotIn("alt=media", metadata_url)

    def test_policy_presence_follows_the_newest_same_name_upload_in_the_evidence_folder(self):
        values = presence_settings()
        payload = json.loads(values["GOOGLE_SHEETS_TARGETS_JSON"])
        # A replacement upload changes its Drive ID.  Folder-name mode must not
        # retain the previous direct ID as a hidden prerequisite.
        payload["files"]["01_정보보호및개인정보보호_정책서.docx"]["drive_id"] = ""
        values["GOOGLE_SHEETS_TARGETS_JSON"] = json.dumps(payload, ensure_ascii=False)
        source = sheets.GoogleDriveSource(sheets.load_targets(values), values)
        with patch.object(source, "_access_token", return_value="token"), \
             patch.object(source, "_request", return_value=json.dumps(policy_search(
                 policy_file(POLICY_FILE_ID, modified="2026-10-02T00:00:00Z"),
                 policy_file("replacement-upload-id", modified="2026-10-03T00:00:00Z"),
             )).encode()) as request:
            found = source.presence("01_정보보호및개인정보보호_정책서.docx")
        self.assertEqual(found.filename, "01_정보보호및개인정보보호_정책서.docx")
        self.assertEqual(found.link, "https://drive.google.com/file/d/replacement-upload-id/view")
        self.assertNotIn("alt=media", request.call_args.args[0])

    def test_policy_document_copy_uses_the_same_replacement_id_as_the_presence_judgment(self):
        data = docx_bytes([["승인", "일자"], ["대표", "2026-10-03"]])
        source = sheets.GoogleDriveSource(sheets.load_targets(presence_settings()), presence_settings())
        search = policy_search(
            policy_file(POLICY_FILE_ID, modified="2026-10-02T00:00:00Z", mimeType=sheets.DOCX_MIME),
            policy_file("replacement-upload-id", modified="2026-10-03T00:00:00Z", mimeType=sheets.DOCX_MIME),
        )
        urls: list[str] = []
        with patch.object(source, "_access_token", return_value="token"), \
             patch.object(source, "_request", side_effect=lambda url, **_: urls.append(url) or (json.dumps(search).encode() if len(urls) == 1 else data)):
            found = source.presence("01_정보보호및개인정보보호_정책서.docx")
            ref = source.document("01_정보보호및개인정보보호_정책서.docx")
            self.assertEqual(ref.fetch(), data)

        self.assertEqual(ref.link, found.link)
        self.assertIn("/drive/v3/files/replacement-upload-id?alt=media", urls[1])
        self.assertNotIn(POLICY_FILE_ID, urls[1])

    def test_policy_presence_rejects_malformed_or_ambiguous_latest_timestamp(self):
        for payload in (
            policy_search(policy_file(modified="not-a-timestamp")),
            policy_search(
                policy_file("first-upload", modified="2026-10-03T00:00:00Z"),
                policy_file("second-upload", modified="2026-10-03T00:00:00+00:00"),
            ),
        ):
            with self.subTest(payload=payload):
                sheets.clear_cache()
                source = sheets.GoogleDriveSource(sheets.load_targets(presence_settings()), presence_settings())
                with patch.object(source, "_access_token", return_value="token"), \
                     patch.object(source, "_request", return_value=json.dumps(payload).encode()), \
                     self.assertRaises(sheets.SheetsError):
                    source.presence("01_정보보호및개인정보보호_정책서.docx")

    def test_policy_presence_distinguishes_confirmed_absence_from_malformed_metadata(self):
        for payload, expected in (
            (policy_search(), sheets.DocumentMissingError),
            (policy_search(policy_file(trashed=True)), sheets.SheetsError),
            (policy_search(policy_file(name="renamed.docx")), sheets.SheetsError),
            (policy_search(policy_file(parents=[])), sheets.SheetsError),
            ({"files": {}}, sheets.SheetsError),
        ):
            with self.subTest(payload=payload):
                sheets.clear_cache()
                source = sheets.GoogleDriveSource(sheets.load_targets(presence_settings()), presence_settings())
                with patch.object(source, "_access_token", return_value="token"), \
                     patch.object(source, "_request", return_value=json.dumps(payload).encode()), \
                     self.assertRaises(expected):
                    source.presence("01_정보보호및개인정보보호_정책서.docx")

    def ledger_folder_settings(self):
        values = personnel_iam_lifecycle_settings()
        payload = json.loads(values["GOOGLE_SHEETS_TARGETS_JSON"])
        payload["files"]["05_인원·권한_관리대장"] = {
            "drive_id": DEVICE_LEDGER_FILE_ID,
            "drive_folder_id": POLICY_FOLDER_ID,
            "local_file": "05_인원·권한_관리대장.xlsx",
        }
        values["GOOGLE_SHEETS_TARGETS_JSON"] = json.dumps(payload, ensure_ascii=False)
        return values

    @staticmethod
    def ledger_file(file_id, *, modified, **overrides):
        return policy_file(file_id, modified=modified, **{
            "name": "05_인원·권한_관리대장.xlsx", "mimeType": sheets.XLSX_MIME, **overrides,
        })

    def test_ledger_table_follows_the_newest_same_name_upload_in_the_evidence_folder(self):
        data = xlsx_bytes([["사번", "퇴사일"], ["E01", None]], tab="personnel")
        search = policy_search(
            self.ledger_file(DEVICE_LEDGER_FILE_ID, modified="2026-10-01T06:54:40Z"),
            self.ledger_file("replacement-ledger-id", modified="2026-10-04T00:46:53Z"),
        )
        values = self.ledger_folder_settings()
        source = sheets.GoogleDriveSource(sheets.load_targets(values), values)
        urls: list[str] = []
        with patch.object(source, "_access_token", return_value="token"), \
             patch.object(source, "_request", side_effect=lambda url, **_: urls.append(url) or (json.dumps(search).encode() if len(urls) == 1 else data)):
            ledger = source.table("05_인원·권한_관리대장", "personnel")
            ref = source.document("05_인원·권한_관리대장")

        self.assertEqual(ledger.rows[0][1]["사번"].text, "E01")
        self.assertEqual(ledger.link(2), "https://drive.google.com/file/d/replacement-ledger-id/view")
        self.assertIn("/drive/v3/files?", urls[0])
        self.assertIn("/drive/v3/files/replacement-ledger-id?alt=media", urls[1])
        self.assertFalse(any(DEVICE_LEDGER_FILE_ID in url for url in urls))
        # The judgment and the pinned evidence copy read the same upload.
        self.assertEqual(ref.link, "https://drive.google.com/file/d/replacement-ledger-id/view")
        self.assertEqual(len(urls), 2)

    def test_ledger_table_treats_a_renamed_copy_as_missing(self):
        values = self.ledger_folder_settings()
        source = sheets.GoogleDriveSource(sheets.load_targets(values), values)
        with patch.object(source, "_access_token", return_value="token"), \
             patch.object(source, "_request", return_value=json.dumps(policy_search()).encode()) as request, \
             self.assertRaisesRegex(sheets.DocumentMissingError, "05_인원·권한_관리대장.xlsx"):
            source.table("05_인원·권한_관리대장", "personnel")
        request.assert_called_once()
        self.assertNotIn(DEVICE_LEDGER_FILE_ID, request.call_args.args[0])

    def test_folder_native_sheet_reads_the_resolved_spreadsheet_id(self):
        values = self.ledger_folder_settings()
        source = sheets.GoogleDriveSource(sheets.load_targets(values), values)
        responses = [
            policy_search(self.ledger_file("native-ledger-id", modified="2026-10-04T00:00:00Z", mimeType=sheets.GOOGLE_SHEETS_MIME)),
            {"properties": {"title": "05"}, "sheets": [{"properties": {"title": "personnel", "sheetId": 5}}]},
            {"valueRanges": [{"values": [["사번", "퇴사일"], ["E01", ""]]}]},
            {"valueRanges": [{"values": [["사번", "퇴사일"], ["E01", ""]]}]},
        ]
        urls: list[str] = []
        with patch.object(source, "_access_token", return_value="token"), \
             patch.object(source, "_request", side_effect=lambda url, **_: urls.append(url) or json.dumps(responses.pop(0)).encode()):
            ledger = source.table("05_인원·권한_관리대장", "personnel")

        self.assertEqual(ledger.link(2), "https://docs.google.com/spreadsheets/d/native-ledger-id/edit#gid=5&range=A2")
        self.assertTrue(all("/spreadsheets/native-ledger-id" in url for url in urls[1:]))

    def test_bundled_personnel_ledger_is_resolved_by_folder_and_name(self):
        bundled = json.loads(sheets.TARGETS_FILE.read_text(encoding="utf-8"))
        ledger = bundled["files"]["05_인원·권한_관리대장"]
        self.assertEqual(ledger["drive_folder_id"], POLICY_FOLDER_ID)
        self.assertEqual(ledger["local_file"], "05_인원·권한_관리대장.xlsx")
        self.assertEqual(ledger["drive_id"], "")
        # An older runtime secret that still pins the previous upload ID must
        # not take the bundled personnel ledger back to direct-ID mode.
        target = sheets.load_targets(personnel_iam_lifecycle_settings()).file("05_인원·권한_관리대장")
        self.assertEqual((target.drive_id, target.drive_folder_id), ("", POLICY_FOLDER_ID))

    def test_xlsx_with_an_uncalculated_formula_is_not_a_false_rule_failure(self):
        import openpyxl

        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.title = "risk_register"
        sheet.append(["위험ID", "기한"])
        sheet.append(["R-1", "=DATE(2026,9,30)"])
        buffer = BytesIO()
        workbook.save(buffer)
        workbook.close()

        with self.assertRaisesRegex(sheets.SheetsError, "수식 결과"):
            sheets.xlsx_table(buffer.getvalue(), "02_통제운영대장", "risk_register", lambda row: "link")

    def test_xlsx_archive_expansion_limit_is_a_safe_source_failure(self):
        data = xlsx_bytes([["위험ID"], ["R-1"]])

        with patch.object(sheets, "MAX_XLSX_UNCOMPRESSED_BYTES", 1), \
             self.assertRaisesRegex(sheets.SheetsError, "압축 해제 크기"):
            sheets.xlsx_table(data, "02_통제운영대장", "risk_register", lambda row: "link")

    def test_docx_archive_limits_are_safe_source_failures(self):
        data = docx_bytes([["대상", "기한"], ["고객사", "24시간"]])

        with patch.object(sheets, "MAX_DOCX_UNCOMPRESSED_BYTES", 1), \
             self.assertRaisesRegex(sheets.SheetsError, "docx 압축 해제 크기"):
            sheets.docx_table(data, "08.docx", "표: 대상, 기한", lambda row: "doc")
        with patch.object(sheets, "MAX_OFFICE_ARCHIVE_ENTRIES", 0), \
             self.assertRaisesRegex(sheets.SheetsError, "docx 압축 항목 수"):
            sheets.docx_table(data, "08.docx", "표: 대상, 기한", lambda row: "doc")
        with patch.object(sheets, "MAX_OFFICE_ARCHIVE_ENTRIES", 0), \
             self.assertRaisesRegex(sheets.SheetsError, "xlsx 압축 항목 수"):
            sheets.xlsx_table(xlsx_bytes([["위험ID"], ["R-1"]]), "02_통제운영대장", "risk_register", lambda row: "link")

    def test_malformed_docx_and_haansoft_payloads_are_normalized_to_sheets_errors(self):
        data = docx_bytes([["대상", "기한"], ["고객사", "24시간"]])
        cases = {
            "encrypted": rewritten_zip(data, flags=0x1),
            "unsupported compression": rewritten_zip(data, method=99),
            "missing document": rewritten_zip(data, {"word/document.xml": b""}).replace(b"word/document.xml", b"word/documenX.xml"),
            "malformed xml": rewritten_zip(data, {"word/document.xml": b"<w:document"}),
            "not a zip": b"native-haansoft-payload",
            "corrupt lzma": corrupt_first_member(docx_with(zipfile.ZIP_LZMA, data)),
            "unknown xml encoding": docx_with(zipfile.ZIP_DEFLATED, b'<?xml version="1.0" encoding="x-unknown"?><w:document/>'),
        }
        if hasattr(zipfile, "ZIP_ZSTANDARD"):  # Python 3.14+, as in the production image
            cases["corrupt zstandard"] = corrupt_first_member(docx_with(zipfile.ZIP_ZSTANDARD, data))
        for name, payload in cases.items():
            for media_type in sorted(sheets.DOCX_MIMES):
                with self.subTest(case=name, media_type=media_type), \
                     self.assertRaisesRegex(sheets.SheetsError, "docx 파일을 읽지 못했습니다"):
                    sheets.document_table(payload, media_type, "08.docx", "표: 대상, 기한", lambda row: "doc")

    def test_lazy_xlsx_worksheet_corruption_is_a_safe_source_failure(self):
        # The dimension header parses at load time; the truncated row fails only
        # once the read-only worksheet is iterated.
        truncated = (b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                     b'<dimension ref="A1:A2"/><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>x</t></is></c></row><row')
        data = rewritten_zip(xlsx_bytes([["위험ID"], ["R-1"]]), {"xl/worksheets/sheet1.xml": truncated})

        with self.assertRaisesRegex(sheets.SheetsError, "xlsx 파일을 읽지 못했습니다"):
            sheets.xlsx_table(data, "02_통제운영대장", "risk_register", lambda row: "link")

    def test_recorded_media_type_selects_the_parser(self):
        docx = docx_bytes([["대상", "기한"], ["고객사", "24시간"]])
        xlsx = xlsx_bytes([["위험ID"], ["R-1"]])

        with patch.object(sheets, "xlsx_table", wraps=sheets.xlsx_table) as xlsx_parser:
            parsed = sheets.document_table(docx, sheets.HAANSOFT_DOCX_MIME, "08.docx", "표: 대상, 기한", lambda row: "doc")
            # A HaanDocX label never falls back to the XLSX parser, even for XLSX bytes.
            with self.assertRaisesRegex(sheets.SheetsError, "docx 파일을 읽지 못했습니다"):
                sheets.document_table(xlsx, sheets.HAANSOFT_DOCX_MIME, "08.docx", "표: 위험ID", lambda row: "doc")
        self.assertEqual(parsed.rows[0][1]["대상"].text, "고객사")
        xlsx_parser.assert_not_called()
        self.assertEqual(
            sheets.document_table(xlsx, sheets.XLSX_MIME, "02", "risk_register", lambda row: "link").rows[0][1]["위험ID"].text,
            "R-1",
        )
        with patch.object(sheets, "docx_table") as docx_parser, patch.object(sheets, "xlsx_table") as xlsx_parser:
            with self.assertRaisesRegex(sheets.SheetsError, "PDF는 표 규칙"):
                sheets.document_table(b"%PDF-1.7", sheets.PDF_MIME, "09.pdf", "표: 대상", lambda row: "doc")
            with self.assertRaisesRegex(sheets.SheetsError, "지원하지 않습니다"):
                sheets.document_table(xlsx, "application/x-hwp", "09.hwp", "risk_register", lambda row: "doc")
        docx_parser.assert_not_called()
        xlsx_parser.assert_not_called()

    def test_local_xlsx_and_docx_are_read_as_binary_files(self):
        docx = docx_bytes([["대상", "기한"], ["고객사", "24시간"]])
        xlsx = xlsx_bytes([["위험ID", "담당자"], ["R-1", "담당자"]])
        payload = json.loads(settings()["GOOGLE_SHEETS_TARGETS_JSON"])
        payload["files"]["02_통제운영대장"]["local_file"] = "ledger.xlsx"
        payload["files"]["fixture-procedure.docx"] = {"drive_id": "doc-08", "local_file": "procedure.docx"}
        with TemporaryDirectory() as directory:
            from pathlib import Path

            Path(directory, "ledger.xlsx").write_bytes(xlsx)
            Path(directory, "procedure.docx").write_bytes(docx)
            source = sheets.LocalSource(directory, sheets.load_targets({"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload)}))
            self.assertEqual(source.table("02_통제운영대장", "risk_register").rows[0][1]["위험ID"].text, "R-1")
            self.assertEqual(source.table("fixture-procedure.docx", "표: 대상, 기한").rows[0][1]["대상"].text, "고객사")

    def test_local_pdf_is_retained_as_evidence_but_cannot_be_a_table_rule(self):
        payload = json.loads(settings()["GOOGLE_SHEETS_TARGETS_JSON"])
        payload["files"]["fixture-report.pdf"] = {"drive_id": "report-09", "local_file": "report.pdf"}
        with TemporaryDirectory() as directory:
            from pathlib import Path

            data = b"%PDF-1.7\\nfixture\\n%%EOF"
            Path(directory, "report.pdf").write_bytes(data)
            source = sheets.LocalSource(directory, sheets.load_targets({"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(payload)}))
            self.assertEqual(source.document("fixture-report.pdf").media_type, sheets.PDF_MIME)
            self.assertEqual(source.document("fixture-report.pdf").fetch(), data)
            with self.assertRaisesRegex(sheets.SheetsError, "PDF는 표 규칙"):
                source.table("fixture-report.pdf", "표: 대상")

        self.assertEqual(sheet_documents.EXTENSIONS[sheets.HAANSOFT_DOCX_MIME], ".docx")
        self.assertEqual(sheet_documents.EXTENSIONS[sheets.PDF_MIME], ".pdf")

    def test_local_directory_setting_replaces_google_drive(self):
        targets = sheets.load_targets(settings())
        self.assertIsInstance(sheets.default_source(targets, {"GOOGLE_SHEETS_LOCAL_DIR": "/tmp/evidence"}), sheets.LocalSource)
        self.assertIsInstance(sheets.default_source(targets, {}), sheets.GoogleDriveSource)

    def test_configuration_errors_are_display_safe(self):
        missing = settings(files={"02_통제운영대장": {"drive_id": ""}})
        source = sheets.GoogleDriveSource(sheets.load_targets(missing), missing)
        with self.assertRaisesRegex(sheets.SheetsError, "드라이브 ID"):
            source.table("02_통제운영대장", "risk_register")
        with patch.object(
            sheets.google_identity,
            "access_token",
            side_effect=sheets.google_identity.GoogleIdentityError("Google WIF 자격증명 구성이 없습니다."),
        ):
            with self.assertRaisesRegex(sheets.SheetsError, "Google WIF"):
                source._access_token()

    def test_wif_access_token_is_cached_until_one_minute_before_expiry(self):
        source = sheets.GoogleDriveSource(sheets.load_targets(settings()), settings())
        with patch.object(sheets.google_identity, "access_token", return_value=("short-lived-token", time.time() + 120)) as token:
            self.assertEqual(source._access_token(), "short-lived-token")
            self.assertEqual(source._access_token(), "short-lived-token")
        token.assert_called_once_with(sheets.SCOPES, environment=source._identity_environment)

    def test_runtime_sheet_target_override_cannot_remove_mandatory_policy_presence_target(self):
        override = {
            "rules": TARGETS["rules"],
            "files": {"00_인스턴스_및_증적목록": {"drive_id": "override-rules-id"}},
            "instances": {},
            "instance_aliases": {},
        }
        targets = sheets.load_targets({"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(override, ensure_ascii=False)})

        settings = {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(override, ensure_ascii=False)}
        self.assertEqual(sheets.document_presence_targets(settings), set())
        self.assertEqual(sheets.all_active_instance_document_presence_controls(settings), PRODUCT_PRESENCE_CONTROLS)
        self.assertEqual(sheets.all_active_instance_personnel_iam_lifecycle_controls(settings), {"IAM-C-03"})
        self.assertEqual(targets.file("01_정보보호및개인정보보호_정책서.docx").drive_id, POLICY_FILE_ID)
        self.assertEqual(targets.file("01_정보보호및개인정보보호_정책서.docx").drive_folder_id, POLICY_FOLDER_ID)
        lifecycle = targets.personnel_iam_lifecycle_checks[0]
        self.assertEqual((lifecycle.employee_id_tag, lifecycle.account_type_tag), ("EmployeeId", "AccountType"))
        self.assertEqual(targets.file(lifecycle.file).drive_id, "")
        self.assertEqual(targets.file(lifecycle.file).drive_folder_id, POLICY_FOLDER_ID)

    def test_runtime_presence_override_for_another_instance_does_not_replace_chibbo_policy_target(self):
        override = {
            "rules": TARGETS["rules"],
            "files": {},
            "instances": {},
            "instance_aliases": {},
            "document_presence_checks": [{
                "control_key": "GOV-C-02",
                "instance_id": "031662278928",
                "file": "01_정보보호및개인정보보호_정책서.docx",
            }],
        }
        settings = {"GOOGLE_SHEETS_TARGETS_JSON": json.dumps(override, ensure_ascii=False)}

        self.assertEqual(sheets.document_presence_targets(settings), set())
        self.assertEqual(sheets.all_active_instance_document_presence_controls(settings), PRODUCT_PRESENCE_CONTROLS)


class Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


class ScriptedConnection:
    """Answers SQL by substring; records every statement."""

    def __init__(self, answer):
        self.answer, self.executed = answer, []

    def execute(self, statement, params=None):
        text = str(statement)
        self.executed.append((text, params))
        if "max(substr(id" in text:
            return Result([{"last": 0}])
        return Result(self.answer(text, params))


class DriveDocumentSyncTest(unittest.TestCase):
    def test_google_drive_supported_document_mimes_sync_once_and_keep_extensions(self):
        for filename, media_type, data, extension in (
            # A HaanDocX document is retained as its original bytes.  Rules that
            # need a table still use the separate DOCX parser and become
            # inconclusive if the native payload is not DOCX-compatible.
            ("fixture-procedure.docx", sheets.HAANSOFT_DOCX_MIME, b"native-haansoft-payload", ".docx"),
            ("fixture-report.pdf", sheets.PDF_MIME, b"%PDF-1.7\\nfixture\\n%%EOF", ".pdf"),
        ):
            with self.subTest(media_type=media_type):
                # Each payload is its own Drive object; never reuse cached metadata.
                sheets.clear_cache()
                values = settings(files={
                    **TARGETS["files"],
                    filename: {"drive_id": "fixture-file", "local_file": filename},
                })
                source = sheets.GoogleDriveSource(sheets.load_targets(values), values)
                state = {"asset": None, "fingerprint": None, "links": set()}

                def answer(text, params, state=state):
                    if "FROM evidence.evidence_assets WHERE asset_key" in text:
                        return [{"id": state["asset"]}] if state["asset"] else []
                    if "INSERT INTO evidence.evidence_assets" in text:
                        state["asset"] = params[0]
                    if "FROM evidence.evidence_versions WHERE evidence_asset_id" in text:
                        return [{"id": "120001000001", "version_no": 1, "fingerprint": state["fingerprint"]}] if state["fingerprint"] else []
                    if "INSERT INTO evidence.evidence_versions" in text:
                        state["fingerprint"] = json.loads(params[-1])["content_fingerprint"]
                    if "FROM evidence.control_evidence_links" in text:
                        return [{"?column?": 1}] if (params[0], params[1]) in state["links"] else []
                    if "INSERT INTO evidence.control_evidence_links" in text:
                        state["links"].add((params[1], params[2]))
                    return []

                connection = ScriptedConnection(answer)
                link = sheets.DocumentLink(filename, COMPANY, ("CON-C-02",), "judgment_basis", "instance")
                controls = [{"id": "090001000001", "control_key": "CON-C-02"}]
                metadata = json.dumps({"id": "fixture-file", "name": filename, "mimeType": media_type, "size": str(len(data)), "trashed": False}).encode()
                with patch.object(source, "_access_token", return_value="token"), \
                     patch.object(source, "_request", side_effect=[metadata, data]) as request, \
                     patch.object(sheets, "document_links", return_value=[link]), \
                     patch.object(sheet_documents, "_controls_for_link", return_value={COMPANY: controls}), \
                     patch.object(sheet_documents.storage, "put_bytes", return_value="s3-version") as put:
                    first = sheet_documents.sync_documents(
                        connection, collected_at=datetime(2026, 10, 3, tzinfo=timezone.utc), settings=values, source=source,
                    )
                    second = sheet_documents.sync_documents(
                        connection, collected_at=datetime(2026, 10, 4, tzinfo=timezone.utc), settings=values, source=source,
                    )

                self.assertEqual([item["status"] for item in first], ["stored"])
                self.assertEqual([item["status"] for item in second], ["unchanged"])
                self.assertEqual(put.call_count, 1)
                self.assertTrue(put.call_args.args[0].endswith(extension))
                self.assertEqual(put.call_args.args[3], media_type)
                self.assertEqual(request.call_count, 2)
                self.assertEqual({item["media_type"] for item in first + second}, {media_type})
                versions, errors = sheet_documents.source_evidence_context(first + second)
                self.assertEqual(errors, {})
                if media_type == sheets.PDF_MIME:
                    # Retained and linked for a reviewer, never pinned as a judgment source.
                    self.assertEqual({item["link_role"] for item in first + second}, {"supporting"})
                    self.assertEqual({item["judgment_excluded"] for item in first + second}, {"pdf_supporting_only"})
                    self.assertEqual(versions, {})
                else:
                    self.assertEqual({item["link_role"] for item in first + second}, {"judgment_basis"})
                    self.assertEqual(set(versions), {("CON-C-02", COMPANY)})

    def test_changed_document_is_stored_once_and_linked_to_every_control(self):
        data = docx_bytes([["대상", "기한"], ["고객사", "24시간"]])
        source = FakeSource({
            ("00_인스턴스_및_증적목록", "control_links"): table(
                "control_links", ["파일", "통제 코드", "연결 인스턴스"],
                ["08_침해사고대응_및_복구절차서.docx", "IEM-C-12", "치뽀컴퍼니 주식회사"],
                ["08_침해사고대응_및_복구절차서.docx", "IEM-E-02", "치뽀컴퍼니 주식회사"],
            ),
        }, documents={"08_침해사고대응_및_복구절차서.docx": data})
        state = {"asset": None, "fingerprint": None, "links": set()}

        def answer(text, params):
            if "FROM grc.instance_controls" in text:
                return [{"id": "090001000012", "control_key": "IEM-C-12"}, {"id": "090001000013", "control_key": "IEM-E-02"}]
            if "FROM evidence.evidence_assets WHERE asset_key" in text:
                return [{"id": state["asset"]}] if state["asset"] else []
            if "INSERT INTO evidence.evidence_assets" in text:
                state["asset"] = params[0]
            if "FROM evidence.evidence_versions WHERE evidence_asset_id" in text:
                return [{"id": "120001000001", "version_no": 1, "fingerprint": state["fingerprint"]}] if state["fingerprint"] else []
            if "INSERT INTO evidence.evidence_versions" in text:
                state["fingerprint"] = json.loads(params[-1])["content_fingerprint"]
            if "FROM evidence.control_evidence_links" in text:
                return [{"?column?": 1}] if (params[0], params[1]) in state["links"] else []
            if "INSERT INTO evidence.control_evidence_links" in text:
                state["links"].add((params[1], params[2]))
            return []

        connection = ScriptedConnection(answer)
        targets = replace(
            sheets.load_targets(settings()),
            document_presence_checks=(),
            ledger_due_date_checks=(),
            personnel_iam_lifecycle_checks=(),
            global_supporting_documents=(),
            tvm_checks=(),
        )
        with patch.object(sheets, "load_targets", return_value=targets), \
             patch.object(sheet_documents.storage, "put_bytes", return_value="s3-version") as put:
            first = sheet_documents.sync_documents(connection, collected_at=datetime(2026, 10, 3, tzinfo=timezone.utc), settings=settings(), source=source)
            second = sheet_documents.sync_documents(connection, collected_at=datetime(2026, 10, 4, tzinfo=timezone.utc), settings=settings(), source=source)
        self.assertEqual([item["status"] for item in first], ["stored"])
        self.assertEqual(first[0]["new_links"], 2)
        self.assertEqual([item["status"] for item in second], ["unchanged"])
        self.assertEqual(second[0]["evidence_version_id"], "120001000001")
        self.assertEqual(put.call_count, 1)
        self.assertEqual(put.call_args.args[3], sheets.DOCX_MIME)

    def test_nothing_happens_without_configured_or_all_active_document_targets(self):
        connection = ScriptedConnection(lambda text, params: [])
        targets = replace(
            sheets.load_targets(settings(instances={})),
            instances={},
            document_presence_checks=(),
            ledger_due_date_checks=(),
            personnel_iam_lifecycle_checks=(),
            global_supporting_documents=(),
            tvm_checks=(),
        )
        with patch.object(sheets, "load_targets", return_value=targets):
            self.assertEqual(sheet_documents.sync_documents(connection, settings=settings(instances={})), [])
        self.assertEqual(connection.executed, [])

    def test_an_instance_named_only_by_a_ledger_rule_is_synced_not_rejected(self):
        platform = "038485873836"
        values = rule_settings(
            ledger_rule("CON-C-02.1", instance_ids=[platform], file="08_침해사고대응_및_복구절차서.docx",
                        tab="표: 항목, 판정", kind="값", columns=["판정"], value="부적합"),
            instances={},
        )
        targets = replace(sheets.load_targets(values), document_presence_checks=(), ledger_due_date_checks=(),
                          personnel_iam_lifecycle_checks=(), global_supporting_documents=(), tvm_checks=())
        connection = ScriptedConnection(lambda text, params: [])

        with patch.object(sheets, "load_targets", return_value=targets):
            result = sheet_documents.sync_documents(
                connection, settings=values, source=FakeSource({}), instance_id=platform,
            )

        self.assertEqual([(item["file"], item["instance_id"], item["link_role"], item["status"]) for item in result], [
            ("08_침해사고대응_및_복구절차서.docx", platform, "judgment_basis", "no_matching_controls"),
        ])

    def test_a_control_scoped_save_syncs_only_that_controls_files(self):
        platform = "038485873836"
        values = rule_settings(
            ledger_rule("CON-C-02.1", instance_ids=[platform], file="08_침해사고대응_및_복구절차서.docx",
                        tab="표: 항목, 판정", kind="값", columns=["판정"], value="부적합"),
            ledger_rule("AST-C-06.1", instance_ids=[platform], columns=["담당자"]),
            instances={},
        )
        targets = replace(sheets.load_targets(values), document_presence_checks=(), ledger_due_date_checks=(),
                          personnel_iam_lifecycle_checks=(), global_supporting_documents=(), tvm_checks=())

        with patch.object(sheets, "load_targets", return_value=targets):
            result = sheet_documents.sync_documents(
                ScriptedConnection(lambda text, params: []), settings=values, source=FakeSource({}),
                instance_id=platform, control_key="AST-C-06",
            )

        self.assertEqual([item["file"] for item in result], ["02_통제운영대장"])

    def test_all_active_judgment_document_creates_one_scoped_version_per_active_control(self):
        settings_value = all_active_presence_settings()
        targets = replace(
            sheets.load_targets(settings_value),
            document_presence_checks=(sheets.DocumentPresenceCheck("GOV-C-02", None, "01_정보보호및개인정보보호_정책서.docx"),),
            personnel_iam_lifecycle_checks=(),
            global_supporting_documents=(),
            tvm_checks=(),
        )

        def answer(text, params):
            if "instance.lifecycle_status = 'active'" in text:
                self.assertEqual(params, [["GOV-C-02"]])
                return [
                    {"id": "090001000001", "control_key": "GOV-C-02", "instance_id": COMPANY},
                    {"id": "090001000002", "control_key": "GOV-C-02", "instance_id": SERVICE},
                ]
            return []

        connection = ScriptedConnection(answer)

        def store(_connection, link, controls, _source, _at):
            return {
                "status": "stored",
                "evidence_version_id": "120001000001" if link.instance_id == COMPANY else "120001000002",
                "new_links": len(controls),
            }

        with patch.object(sheets, "load_targets", return_value=targets), \
             patch.object(sheet_documents, "_sync_one", side_effect=store):
            result = sheet_documents.sync_documents(connection, settings=settings_value, source=FakeSource({}))

        self.assertEqual([(item["instance_id"], item["linked_controls"], item["link_role"], item["status"]) for item in result], [
            (COMPANY, ["GOV-C-02"], "judgment_basis", "stored"),
            (SERVICE, ["GOV-C-02"], "judgment_basis", "stored"),
        ])
        versions, errors = sheet_documents.source_evidence_context(result)
        self.assertEqual(versions, {
            ("GOV-C-02", COMPANY): ("120001000001",),
            ("GOV-C-02", SERVICE): ("120001000002",),
        })
        self.assertEqual(errors, {})

    def test_global_supporting_report_links_only_active_applicable_controls_and_never_creates_a_test_run(self):
        system = "030001000001"
        data = docx_bytes([["대상", "결과"], ["복구시험", "완료"]])
        state = {"assets": {}, "versions": {}, "links": set()}

        def answer(text, params):
            if "common_control_instance_types" in text:
                self.assertEqual(set(params[0]), {"CON-C-02", "CON-C-08", "CON-E-02"})
                return [
                    {"id": "090001000001", "control_key": "CON-C-02", "instance_id": system},
                    {"id": "090001000002", "control_key": "CON-C-08", "instance_id": system},
                    {"id": "090001000003", "control_key": "CON-E-02", "instance_id": system},
                    {"id": "090001000004", "control_key": "CON-C-08", "instance_id": SERVICE},
                ]
            if "FROM evidence.evidence_assets WHERE asset_key" in text:
                asset_id = state["assets"].get(params[0])
                return [{"id": asset_id}] if asset_id else []
            if "INSERT INTO evidence.evidence_assets" in text:
                state["assets"][params[1]] = params[0]
            if "FROM evidence.evidence_versions WHERE evidence_asset_id" in text:
                version = state["versions"].get(params[0])
                return [version] if version else []
            if "INSERT INTO evidence.evidence_versions" in text:
                state["versions"][params[1]] = {"id": params[0], "version_no": params[2], "fingerprint": json.loads(params[-1])["content_fingerprint"]}
            if "FROM evidence.control_evidence_links" in text:
                return [{"?column?": 1}] if (params[0], params[1]) in state["links"] else []
            if "INSERT INTO evidence.control_evidence_links" in text:
                state["links"].add((params[1], params[2]))
            return []

        connection = ScriptedConnection(answer)
        targets = replace(
            sheets.load_targets(global_supporting_settings()),
            document_presence_checks=(),
            ledger_due_date_checks=(),
            personnel_iam_lifecycle_checks=(),
            tvm_checks=(),
        )
        with patch.object(sheets, "load_targets", return_value=targets), \
             patch.object(sheet_documents.ids, "next_id", side_effect=[
                 "110001000001", "140001000001", "140001000002", "140001000003", "120001000001",
                 "110001000002", "140001000004", "120001000002",
             ]), \
             patch.object(sheet_documents.storage, "put_bytes", return_value="s3-version") as put:
            result = sheet_documents.sync_documents(
                connection,
                collected_at=datetime(2026, 10, 3, tzinfo=timezone.utc),
                settings=global_supporting_settings(),
                source=FakeSource({}, documents={RECOVERY_REPORT_FILE: data}),
            )

        self.assertEqual([(item["instance_id"], tuple(item["linked_controls"]), item["link_role"], item["status"]) for item in result], [
            (system, ("CON-C-02", "CON-C-08", "CON-E-02"), "supporting", "stored"),
            (SERVICE, ("CON-C-08",), "supporting", "stored"),
        ])
        self.assertEqual(put.call_count, 2)
        self.assertEqual(sheet_documents.source_evidence_context(result), ({}, {}))
        self.assertFalse(any("testing.test_run_evidence" in text for text, _ in connection.executed))

    def test_global_supporting_report_excludes_the_latest_non_applicable_decision(self):
        link = sheets.DocumentLink(
            RECOVERY_REPORT_FILE,
            None,
            ("CON-C-08",),
            "supporting",
            "all_matching_instances",
        )
        connection = ScriptedConnection(lambda text, _params: [
            {"id": "090001000004", "control_key": "CON-C-08", "instance_id": SERVICE},
        ] if "FROM grc.instance_controls" in text else [])

        grouped = sheet_documents._controls_for_link(connection, link, instance_id=None)

        self.assertEqual(grouped, {
            SERVICE: [{"id": "090001000004", "control_key": "CON-C-08", "instance_id": SERVICE}],
        })
        query, params = connection.executed[0]
        self.assertEqual(params, [["CON-C-08"]])
        self.assertIn("grc.applicability_decisions", query)
        self.assertIn("ORDER BY decision.decided_at DESC, decision.id DESC", query)
        self.assertIn("latest_applicability.decision IS NULL", query)
        self.assertIn("latest_applicability.decision = 'applicable'", query)

    def test_control_links_error_is_returned_as_an_observable_document_failure(self):
        source = FakeSource({
            ("00_인스턴스_및_증적목록", "sheet_rules"): rules_table(
                ["1", "1", "IEM-C-12", "", "치뽀컴퍼니 주식회사", "08_침해사고대응_및_복구절차서.docx", "표: 대상, 기한", "필수칸", "기한", "", "", "전체", ""],
            ),
            ("00_인스턴스_및_증적목록", "control_links"): table(
                "control_links", ["파일", "통제 코드", "연결 인스턴스"],
                ["99_없는파일.pdf", "IEM-C-12", "치뽀컴퍼니 주식회사"],
            ),
        })
        connection = ScriptedConnection(lambda text, params: [])

        result = sheet_documents.sync_documents(connection, settings=settings(), source=source, instance_id=COMPANY)

        self.assertEqual(result[0]["status"], "unavailable")
        self.assertEqual(result[0]["instance_id"], COMPANY)
        self.assertIn("targets files", result[0]["error"])
        self.assertEqual(connection.executed, [])

    def test_instance_filter_never_queries_or_stores_other_instance(self):
        source = FakeSource({
            ("00_인스턴스_및_증적목록", "control_links"): table(
                "control_links", ["파일", "통제 코드", "연결 인스턴스"],
                ["08_침해사고대응_및_복구절차서.docx", "IEM-C-12", "치뽀컴퍼니 주식회사"],
                ["08_침해사고대응_및_복구절차서.docx", "IEM-C-12", "치뽀 채용지원 서비스"],
            ),
        }, documents={"08_침해사고대응_및_복구절차서.docx": docx_bytes([["대상", "기한"], ["고객사", "24시간"]])})

        def answer(text, params):
            if "FROM grc.instance_controls" in text:
                self.assertEqual(params[0], COMPANY)
                return [{"id": "090001000012", "control_key": "IEM-C-12"}]
            if "FROM evidence.evidence_assets WHERE asset_key" in text or "FROM evidence.evidence_versions" in text or "FROM evidence.control_evidence_links" in text:
                return []
            return []

        connection = ScriptedConnection(answer)
        targets = replace(
            sheets.load_targets(settings()),
            document_presence_checks=(),
            ledger_due_date_checks=(),
            personnel_iam_lifecycle_checks=(),
            global_supporting_documents=(),
            tvm_checks=(),
        )
        with patch.object(sheets, "load_targets", return_value=targets), \
             patch.object(sheet_documents.storage, "put_bytes", return_value="s3-version"):
            result = sheet_documents.sync_documents(connection, settings=settings(), source=source, instance_id=COMPANY)
        self.assertEqual([(item["file"], item["instance_id"]) for item in result], [("08_침해사고대응_및_복구절차서.docx", COMPANY)])
        self.assertFalse(any(SERVICE in params for _, params in connection.executed if params))


class SnapshotIntegrationTest(unittest.TestCase):
    def row(self, control_id, key, instance, frequency):
        return {"id": control_id, "instance_id": instance, "common_control_id": "080001000001", "control_key": key, "title": key,
                "frequency": frequency, "created_at": datetime(2026, 9, 1, tzinfo=timezone.utc)}

    def test_due_controls_adds_only_targeted_instance_controls_with_daily_cadence(self):
        def answer(text, params):
            if "instance.lifecycle_status = 'active'" in text:
                return [self.row("090001000002", "GOV-C-06", COMPANY, "daily"), self.row("090001000003", "GOV-C-06", "030001000009", "daily")]
            return [self.row("090001000001", "SCF-C-01", "030001000001", "daily")]

        connection = ScriptedConnection(answer)
        controls = snapshots.due_controls(connection, targets={("GOV-C-06", COMPANY)})
        self.assertEqual([control.id for control in controls], ["090001000001", "090001000002"])
        self.assertEqual(len(snapshots.due_controls(ScriptedConnection(answer), targets=set())), 1)

    def test_due_controls_keeps_a_legacy_explicit_policy_check_instance_scoped(self):
        def answer(text, params):
            if "instance.lifecycle_status = 'active'" in text:
                return [
                    self.row("090001000004", "GOV-C-02", COMPANY, "monthly"),
                    self.row("090001000005", "GOV-C-02", "030001000009", "monthly"),
                ]
            return []

        controls = snapshots.due_controls(
            ScriptedConnection(answer), targets={("GOV-C-02", COMPANY)}, all_active_controls=set(),
        )
        self.assertEqual([(control.instance_id, control.control_key, control.frequency) for control in controls], [
            (COMPANY, "GOV-C-02", "monthly"),
        ])

    def test_due_controls_expands_an_all_active_drive_item_to_each_active_matching_control(self):
        def answer(text, params):
            if "instance.lifecycle_status = 'active'" in text:
                self.assertEqual(params, (sorted(snapshots.VALID_FREQUENCIES), ["GOV-C-02"]))
                return [
                    self.row("090001000004", "GOV-C-02", COMPANY, "monthly"),
                    self.row("090001000005", "GOV-C-02", SERVICE, "daily"),
                ]
            return []

        with patch.object(live, "all_active_instance_collector_controls", return_value={"GOV-C-02"}):
            controls = snapshots.due_controls(ScriptedConnection(answer), targets=set())

        self.assertEqual([(control.instance_id, control.control_key, control.frequency) for control in controls], [
            (COMPANY, "GOV-C-02", "monthly"),
            (SERVICE, "GOV-C-02", "daily"),
        ])

    def test_due_controls_schedules_incident_procedure_presence_daily_for_each_active_control(self):
        keys = ["IEM-C-03", "IEM-C-18", "IEM-E-04"]

        def answer(text, params):
            if "instance.lifecycle_status = 'active'" in text:
                self.assertEqual(params, (sorted(snapshots.VALID_FREQUENCIES), keys))
                return [
                    self.row("090001000007", "IEM-C-03", COMPANY, "ad_hoc"),
                    self.row("090001000008", "IEM-C-18", COMPANY, "ad_hoc"),
                    self.row("090001000009", "IEM-E-04", SERVICE, "event_driven"),
                ]
            return []

        controls = snapshots.due_controls(
            ScriptedConnection(answer), targets=set(), all_active_controls=set(keys),
        )
        self.assertEqual([(control.instance_id, control.control_key, control.frequency) for control in controls], [
            (COMPANY, "IEM-C-03", "daily"),
            (COMPANY, "IEM-C-18", "daily"),
            (SERVICE, "IEM-E-04", "daily"),
        ])

    def test_due_controls_keeps_device_ledger_check_daily_and_instance_scoped(self):
        def answer(text, params):
            if "instance.lifecycle_status = 'active'" in text:
                return [
                    self.row("090001000006", "AST-C-07", COMPANY, "daily"),
                    self.row("090001000007", "AST-C-07", "030001000009", "daily"),
                ]
            return []

        controls = snapshots.due_controls(
            ScriptedConnection(answer), targets={("AST-C-07", COMPANY)},
        )
        self.assertEqual([(control.instance_id, control.control_key, control.frequency) for control in controls], [
            (COMPANY, "AST-C-07", "daily"),
        ])

    def test_snapshot_combines_control_and_instance_observations(self):
        control = snapshots.ScheduledControl(id="090001000002", instance_id=COMPANY, common_control_id="080001000001",
                                             control_key="GOV-C-06", title="위험 대응", frequency="daily",
                                             created_at=datetime(2026, 9, 1, tzinfo=timezone.utc))
        observation = sheets.observation("02 · risk_register · 9행", "https://docs.google.com/x", "failed", "[규칙 4] 9행: 담당자 공란")

        def answer(text, params):
            if "control_evidence_links" in text:
                return []
            if "SELECT revision.id" in text or "SELECT id FROM evidence.evidence_assets" in text:
                return [{"id": "150001000001"}]
            if "COALESCE(max(version_no)" in text:
                return [{"version_no": 0}]
            return []

        stored = {}
        with patch.object(snapshots.storage, "put_bytes", side_effect=lambda key, body, digest, media: stored.update(body=body) or "v1"):
            result = snapshots.materialize_control_now(ScriptedConnection(answer), control, collected_at=datetime(2026, 10, 3, tzinfo=timezone.utc),
                                                       collect=lambda key: [], instance_collect=lambda key, instance: [observation])
        payload = json.loads(stored["body"])
        self.assertEqual(result["judgment"], "failed")
        self.assertEqual(payload["live_observations"][0]["reference"], "https://docs.google.com/x")

    def test_policy_presence_snapshot_preserves_google_drive_source_and_pass(self):
        control = snapshots.ScheduledControl(id="090001000004", instance_id=COMPANY, common_control_id="080001000004",
                                             control_key="GOV-C-02", title="정책", frequency="monthly",
                                             created_at=datetime(2026, 9, 1, tzinfo=timezone.utc))
        observation = sheets.observation(
            "01_정보보호및개인정보보호_정책서.docx", "https://drive.google.com/file/d/policy-file-id/view", "passed",
            "필수 정책서 파일이 활성 상태로 존재합니다.", source="Google Drive", kind="drive_document_presence", finding_id="GOV-C-02",
        )

        def answer(text, params):
            if "control_evidence_links" in text:
                return []
            if "SELECT revision.id" in text or "SELECT id FROM evidence.evidence_assets" in text:
                return [{"id": "150001000004"}]
            if "COALESCE(max(version_no)" in text:
                return [{"version_no": 0}]
            return []

        stored = {}
        connection = ScriptedConnection(answer)
        with patch.object(snapshots.storage, "put_bytes", side_effect=lambda key, body, digest, media: stored.update(body=body) or "v1"):
            result = snapshots.materialize_control_now(
                connection, control, collected_at=datetime(2026, 10, 3, tzinfo=timezone.utc),
                collect=lambda key: [], instance_collect=lambda key, instance: [observation],
                source_evidence_versions={("GOV-C-02", COMPANY): ("120001000004",)},
            )
        self.assertEqual(result["judgment"], "passed")
        payload = json.loads(stored["body"])
        self.assertEqual(payload["live_observations"][0]["source"], "Google Drive")
        self.assertEqual(payload["source_evidence_version_ids"], ["120001000004"])
        evidence = [(text, params) for text, params in connection.executed if "INSERT INTO testing.test_run_evidence" in text]
        self.assertTrue(any(params[1] == "120001000004" and "source_document" in text for text, params in evidence))

    def test_source_evidence_copy_error_keeps_an_actual_failure_failed(self):
        control = snapshots.ScheduledControl(id="090001000004", instance_id=COMPANY, common_control_id="080001000004",
                                             control_key="GOV-C-02", title="정책", frequency="monthly",
                                             created_at=datetime(2026, 9, 1, tzinfo=timezone.utc))
        failed = sheets.observation("정책서", "drive", "failed", "필수 정책서 파일이 존재하지 않습니다.", source="Google Drive")

        def answer(text, params):
            if "control_evidence_links" in text:
                return []
            if "SELECT revision.id" in text or "SELECT id FROM evidence.evidence_assets" in text:
                return [{"id": "150001000004"}]
            if "COALESCE(max(version_no)" in text:
                return [{"version_no": 0}]
            return []

        stored = {}
        with patch.object(snapshots.storage, "put_bytes", side_effect=lambda key, body, digest, media: stored.update(body=body) or "v1"):
            result = snapshots.materialize_control_now(
                ScriptedConnection(answer), control, collected_at=datetime(2026, 10, 3, tzinfo=timezone.utc),
                collect=lambda key: [], instance_collect=lambda key, instance: [failed],
                source_evidence_errors={("GOV-C-02", COMPANY): "unavailable"},
            )
        self.assertEqual(result["judgment"], "failed")
        self.assertEqual([item["judgment"] for item in json.loads(stored["body"])["live_observations"]], ["failed", "inconclusive"])

    def test_default_instance_collector_ignores_unconfigured_instances(self):
        self.assertEqual(live.collect_for_instance("GOV-C-06", "030001000001"), [])


def _drive_row(instance: str) -> dict[str, str]:
    """A contract-shaped Drive rule row; retests normalize rows like snapshots."""

    return {
        "source": "Google Drive", "target": f"ledger-{instance}", "reference": "fixture",
        "observed_at": "2026-10-07T00:00:00Z", "judgment": "passed", "summary": "fixture",
    }


class RetestIntegrationTest(unittest.TestCase):
    def test_pending_retest_uses_instance_rules_only_for_their_instance(self):
        def answer(text, params):
            if "automated_retest_requests" in text:
                return [{"test_run_id": "160001000001", "control_key": "GOV-C-06", "instance_id": COMPANY},
                        {"test_run_id": "160001000002", "control_key": "GOV-C-06", "instance_id": "030001000009"}]
            return []

        seen = []
        with patch.object(live, "instance_collector_targets", return_value={("GOV-C-06", COMPANY)}), \
             patch.object(retests, "complete_automated", side_effect=lambda conn, run, observations, at: seen.append((run, observations)) or {"test_run_id": run}):
            results = retests.run_pending_automated_retests(ScriptedConnection(answer), collect=lambda key: [],
                                                            instance_collect=lambda key, instance: [_drive_row(instance)])
        self.assertEqual(results, [{"test_run_id": "160001000001"}])
        self.assertEqual(seen, [("160001000001", [_drive_row(COMPANY)])])

    def test_pending_policy_retest_recollects_only_the_chibbo_drive_presence_target(self):
        def answer(text, params):
            if "automated_retest_requests" in text:
                return [
                    {"test_run_id": "160001000003", "control_key": "GOV-C-02", "instance_id": COMPANY},
                    {"test_run_id": "160001000004", "control_key": "GOV-C-02", "instance_id": SERVICE},
                ]
            return []

        observation = {"source": "Google Drive", "target": "01_정보보호및개인정보보호_정책서.docx",
                       "reference": "drive", "observed_at": "2026-10-03T00:00:00Z", "judgment": "passed", "summary": "활성 파일"}
        seen = []
        with patch.object(live, "instance_collector_targets", return_value={("GOV-C-02", COMPANY)}), \
             patch.object(live, "all_active_instance_collector_controls", return_value=set()), \
             patch.object(retests, "complete_automated", side_effect=lambda conn, run, observations, at: seen.append((run, observations)) or {"test_run_id": run}):
            results = retests.run_pending_automated_retests(
                ScriptedConnection(answer), collect=lambda key: [], instance_collect=lambda key, instance: [observation],
            )
        self.assertEqual(results, [{"test_run_id": "160001000003"}])
        self.assertEqual(seen, [("160001000003", [observation])])

    def test_pending_retest_recollects_an_all_active_drive_item_for_each_active_instance(self):
        def answer(text, params):
            self.assertIn("instance.lifecycle_status = 'active'", text)
            return [
                {"test_run_id": "160001000005", "control_key": "GOV-C-02", "instance_id": COMPANY},
                {"test_run_id": "160001000006", "control_key": "GOV-C-02", "instance_id": SERVICE},
            ]

        seen = []
        with patch.object(live, "instance_collector_targets", return_value=set()), \
             patch.object(live, "all_active_instance_collector_controls", return_value={"GOV-C-02"}), \
             patch.object(retests, "complete_automated", side_effect=lambda conn, run, observations, at: seen.append((run, observations)) or {"test_run_id": run}):
            results = retests.run_pending_automated_retests(
                ScriptedConnection(answer),
                collect=lambda key: [],
                instance_collect=lambda key, instance: [_drive_row(instance)],
            )

        self.assertEqual(results, [{"test_run_id": "160001000005"}, {"test_run_id": "160001000006"}])
        self.assertEqual(seen, [
            ("160001000005", [_drive_row(COMPANY)]),
            ("160001000006", [_drive_row(SERVICE)]),
        ])


class DefinitionConstraintTest(unittest.TestCase):
    """testing.test_definitions allows one active definition per common control."""

    control = snapshots.ScheduledControl(id="090001000001", instance_id=COMPANY, common_control_id="080000000041",
                                         control_key="IAM-C-01", title="계정 관리", frequency="daily",
                                         created_at=datetime(2026, 9, 1, tzinfo=timezone.utc))

    def test_snapshot_reuses_the_existing_active_definition(self):
        connection = ScriptedConnection(lambda text, params: [{"id": "130000000041"}] if "SELECT revision.id" in text else [])
        self.assertEqual(snapshots._ensure_definition(connection, self.control), "130000000041")
        self.assertFalse(any("INSERT INTO testing.test_definitions" in text for text, _ in connection.executed))

    def test_active_definition_without_revision_gets_one_instead_of_a_second_definition(self):
        def answer(text, params):
            if "SELECT id FROM testing.test_definitions" in text:
                return [{"id": "120000000041"}]
            if "RETURNING id" in text:
                return [{"id": "130000000099"}]
            return []

        connection = ScriptedConnection(answer)
        self.assertEqual(snapshots._ensure_definition(connection, self.control), "130000000099")
        self.assertFalse(any("INSERT INTO testing.test_definitions" in text for text, _ in connection.executed))
        revision = next(params for text, params in connection.executed if "INSERT INTO testing.test_definition_revisions" in text)
        self.assertEqual(revision[0], "120000000041")

    def test_published_definition_adopts_a_snapshot_only_definition(self):
        def answer(text, params):
            if "definition.title" in text and "has_revision" in text:
                return [{"id": "120000000041", "title": snapshots.SNAPSHOT_DEFINITION_TITLE, "has_revision": True}]
            return []

        connection = ScriptedConnection(answer)
        snapshots._ensure_published_definition(connection, self.control)
        update = next(params for text, params in connection.executed if "UPDATE testing.test_definitions" in text)
        self.assertEqual(update, ("IAM-C-01 · 계정 관리", "120000000041"))
        self.assertFalse(any("INSERT INTO testing" in text for text, _ in connection.executed))

    def test_published_definition_keeps_an_existing_published_one(self):
        connection = ScriptedConnection(lambda text, params: [{"id": "120000000041", "title": "IAM-C-01 · 계정", "has_revision": True}]
                                        if "has_revision" in text else [])
        snapshots._ensure_published_definition(connection, self.control)
        self.assertFalse(any("UPDATE testing" in text or "INSERT INTO testing" in text for text, _ in connection.executed))


class RunDueSnapshotsTest(unittest.TestCase):
    def controls(self):
        make = lambda control_id, key: snapshots.ScheduledControl(id=control_id, instance_id=COMPANY, common_control_id="0800" + control_id[4:],
                                                                  control_key=key, title=key, frequency="daily",
                                                                  created_at=datetime(2026, 9, 1, tzinfo=timezone.utc))
        return [make("090001000001", "IAM-C-01"), make("090001000002", "GOV-C-06"), make("090001000003", "SCF-C-01")]

    def test_one_failing_control_does_not_discard_the_others(self):
        calls = []

        def initial(connection, control, **kwargs):
            calls.append(control.control_key)
            if control.control_key == "IAM-C-01":
                raise RuntimeError("unique violation")
            return {"instance_control_id": control.id}

        with patch.object(snapshots, "due_controls", return_value=self.controls()), \
             patch.object(snapshots, "materialize_initial_snapshot_if_missing", side_effect=initial):
            result = snapshots.run_due_snapshots(ScriptedConnection(lambda text, params: []))
        self.assertEqual(calls, ["IAM-C-01", "GOV-C-06", "SCF-C-01"])
        self.assertEqual(result[0]["error"], "RuntimeError")
        self.assertEqual([item["instance_control_id"] for item in result[1:]], ["090001000002", "090001000003"])

    def test_only_instance_rules_skips_providers_and_untargeted_controls(self):
        seen = []

        def initial(connection, control, **kwargs):
            seen.append((control.control_key, kwargs["collect"]("ANY")))
            return {"instance_control_id": control.id}

        with patch.object(snapshots, "due_controls", return_value=self.controls()), \
             patch.object(snapshots.live, "instance_collector_targets", return_value={("IAM-C-01", COMPANY), ("GOV-C-06", COMPANY)}), \
             patch.object(snapshots, "materialize_initial_snapshot_if_missing", side_effect=initial):
            snapshots.run_due_snapshots(ScriptedConnection(lambda text, params: []), only_instance_rules=True)
        self.assertEqual(seen, [("IAM-C-01", []), ("GOV-C-06", [])])

    def test_instance_canary_never_materializes_another_instance(self):
        other = snapshots.ScheduledControl(
            id="090001000004", instance_id=SERVICE, common_control_id="080001000004",
            control_key="LCM-L-06", title="LCM-L-06", frequency="daily",
            created_at=datetime(2026, 9, 1, tzinfo=timezone.utc),
        )
        seen = []

        def initial(connection, control, **kwargs):
            seen.append((control.instance_id, control.control_key))
            return {"instance_control_id": control.id}

        with patch.object(snapshots, "due_controls", return_value=[*self.controls(), other]), \
             patch.object(snapshots.live, "instance_collector_targets", return_value={
                 ("GOV-C-06", COMPANY), ("LCM-L-06", SERVICE),
             }), \
             patch.object(snapshots, "materialize_initial_snapshot_if_missing", side_effect=initial):
            snapshots.run_due_snapshots(
                ScriptedConnection(lambda text, params: []), only_instance_rules=True, instance_id=COMPANY,
            )
        self.assertEqual(seen, [(COMPANY, "GOV-C-06")])



class LedgerRuleCheckTest(unittest.TestCase):
    """Reviewed per-control rules reuse the rule engine with explicit scope."""

    def register(self):
        return table(
            "risk_register", ["위험ID", "담당자", "기한", "대응방식"],
            ["R-1", "정세일", "2026-10-31", "감소"],
            ["R-2", "", "2026-10-31", "감소"],
            ["R-3", "", "", "활용"],
            title="02_통제운영대장",
        )

    def test_violations_fail_by_row_and_only_for_the_named_instance(self):
        values = rule_settings(ledger_rule("GOV-C-06.1", columns=["담당자", "기한"], condition="대응방식 != 활용"))
        source = FakeSource({("02_통제운영대장", "risk_register"): self.register()})

        company = sheets.collect_for_instance("GOV-C-06", COMPANY, settings=values, source=source, today=TODAY)
        service = sheets.collect_for_instance("GOV-C-06", SERVICE, settings=values, source=source, today=TODAY)

        self.assertEqual([(item["judgment"], item["finding_id"], item["kind"]) for item in company], [
            ("failed", "GOV-C-06.1:3", "drive_ledger_rule"),
        ])
        self.assertIn("3행 담당자 공란", company[0]["summary"])
        self.assertEqual(service, [])
        self.assertIn(("GOV-C-06", COMPANY), sheets.configured_targets(values))
        self.assertNotIn(("GOV-C-06", SERVICE), sheets.configured_targets(values))
        self.assertEqual(sheets.instance_collection_mode("GOV-C-06", COMPANY, settings=values), "automated_collection")
        self.assertIsNone(sheets.instance_collection_mode("GOV-C-06", SERVICE, settings=values))

    def test_a_readable_pass_and_an_unreadable_rule_stay_separate(self):
        values = rule_settings(
            ledger_rule("GOV-C-04.1", columns=["위험ID"]),
            ledger_rule("GOV-C-04.2", tab="risk_appetite", columns=["승인자"]),
        )
        source = FakeSource({("02_통제운영대장", "risk_register"): self.register()})

        observations = sheets.collect_for_instance("GOV-C-04", COMPANY, settings=values, source=source, today=TODAY)

        self.assertEqual([(item["judgment"], item["finding_id"]) for item in observations], [
            ("passed", "GOV-C-04.1"),
            ("inconclusive", "GOV-C-04.2"),
        ])
        # The snapshot judgment is an AND over observations: never a pass here.
        self.assertEqual(snapshots.judgment_for(observations), "inconclusive")

    def test_an_unexpected_value_error_is_inconclusive_for_that_rule_only(self):
        values = rule_settings(
            ledger_rule("GOV-C-04.1", columns=["위험ID"]),
            ledger_rule("GOV-C-04.2", columns=["담당자"], condition="대응방식 != 활용"),
        )
        source = FakeSource({("02_통제운영대장", "risk_register"): self.register()})
        real = sheets._violations

        def flaky(rule, *args):
            if rule.number == "GOV-C-04.1":
                raise OverflowError("date value out of range")
            return real(rule, *args)

        with patch.object(sheets, "_violations", side_effect=flaky):
            observations = sheets.collect_for_instance("GOV-C-04", COMPANY, settings=values, source=source, today=TODAY)

        self.assertEqual([(item["judgment"], item["finding_id"]) for item in observations], [
            ("inconclusive", "GOV-C-04.1"),
            ("failed", "GOV-C-04.2:3"),
        ])
        self.assertIn("OverflowError", observations[0]["summary"])
        # A date typed as a plain number is "not a date", never an exception.
        self.assertIsNone(sheets.as_date(sheets.Cell("20260315", 20260315)))

    def test_docx_table_rules_and_cross_file_lookup(self):
        contacts = table("표: 역할, 담당, 대리", ["역할", "담당", "대리"],
                         ["지휘", "칠은서", "정세일"], ["실무", "정세일", "정세일"], ["연락", "외부인", "정세일"],
                         title="08.docx")
        personnel = table("personnel", ["사번", "이름"], ["E01", "칠은서"], ["E04", "정세일"], title="05")
        values = rule_settings(
            ledger_rule("IEM-C-16.1", file="08_침해사고대응_및_복구절차서.docx", tab="표: 역할, 담당, 대리",
                        kind="두열같음", columns=["담당"], value="대리"),
            ledger_rule("IEM-C-16.2", file="08_침해사고대응_및_복구절차서.docx", tab="표: 역할, 담당, 대리",
                        kind="다른탭대조", columns=["담당"], value="05_인원·권한_관리대장/personnel/이름"),
            files={"05_인원·권한_관리대장": {"drive_id": "ledger-05"}},
        )
        source = FakeSource({
            ("08_침해사고대응_및_복구절차서.docx", "표: 역할, 담당, 대리"): contacts,
            ("05_인원·권한_관리대장", "personnel"): personnel,
        })

        observations = sheets.collect_for_instance("IEM-C-16", COMPANY, settings=values, source=source, today=TODAY)

        self.assertEqual([(item["judgment"], item["finding_id"]) for item in observations], [
            ("failed", "IEM-C-16.1:3"),
            ("failed", "IEM-C-16.2:4"),
        ])
        links = sheets.document_links(values, FakeSource({}), instance_id=COMPANY)
        self.assertIn(
            sheets.DocumentLink("05_인원·권한_관리대장", COMPANY, ("IEM-C-16",), "judgment_basis", "instance"), links,
        )

    def test_explicit_rule_instances_are_pinned_without_an_instances_map_entry(self):
        platform = "038485873836"
        values = rule_settings(
            ledger_rule("CON-C-02.1", instance_ids=[platform], file="08_침해사고대응_및_복구절차서.docx",
                        tab="표: 항목, 판정", kind="값", columns=["판정"], value="부적합"),
            ledger_rule("IAM-E-01.1", scope="all_active_instances", instance_ids=None,
                        file="02_통제운영대장", tab="personnel", columns=["사번"]),
        )

        own = sheets.document_links(values, FakeSource({}), instance_id=platform)
        other = sheets.document_links(values, FakeSource({}), instance_id=COMPANY)

        self.assertIn(sheets.DocumentLink("08_침해사고대응_및_복구절차서.docx", platform, ("CON-C-02",),
                                          "judgment_basis", "instance"), own)
        self.assertFalse(any(link.control_keys == ("CON-C-02",) for link in other))
        self.assertIn(sheets.DocumentLink("02_통제운영대장", platform, ("IAM-E-01",), "judgment_basis",
                                          "all_active_instances"), own)
        self.assertEqual(sheets.all_active_instance_ledger_controls(values), {"IAM-E-01"})
        self.assertEqual(sheets.load_targets(values).rule_instance_ids(), {platform})

    def test_hybrid_rule_keeps_the_instance_hybrid(self):
        values = rule_settings(ledger_rule("AST-C-06.1", collection_mode="hybrid_collection"),
                               ledger_rule("AST-C-06.2"))

        self.assertEqual(sheets.instance_collection_mode("AST-C-06", COMPANY, settings=values), "hybrid_collection")

    def test_invalid_rules_are_rejected_when_the_targets_load(self):
        cases = {
            "unknown kind": ledger_rule("GOV-C-06.1", kind="모름"),
            "unknown file": ledger_rule("GOV-C-06.1", file="99_없는파일"),
            "malformed condition": ledger_rule("GOV-C-06.1", condition="대응방식 활용"),
            "id of another control": ledger_rule("GOV-C-06.1", control_key="GOV-C-07"),
            "bad instance id": ledger_rule("GOV-C-06.1", instance_ids=["123"]),
            "missing scope": ledger_rule("GOV-C-06.1", scope=""),
            "all-active with ids": ledger_rule("GOV-C-06.1", scope="all_active_instances"),
            "missing description": ledger_rule("GOV-C-06.1", description=""),
            "value required": ledger_rule("GOV-C-06.1", kind="값", value=""),
            "bad lookup": ledger_rule("GOV-C-06.1", kind="다른탭대조", value="02_통제운영대장/personnel"),
            "unknown lookup file": ledger_rule("GOV-C-06.1", kind="다른탭대조", value="99_없는파일/personnel/이름"),
            "bad rows": ledger_rule("GOV-C-06.1", rows="첫 행"),
            "bad mode": ledger_rule("GOV-C-06.1", collection_mode="manual"),
        }
        for name, item in cases.items():
            with self.subTest(case=name), self.assertRaises(sheets.SheetsError):
                sheets.load_targets(rule_settings(item))
        with self.assertRaisesRegex(sheets.SheetsError, "중복"):
            sheets.load_targets(rule_settings(ledger_rule("GOV-C-06.1"), ledger_rule("GOV-C-06.1")))

    def test_drive_table_follows_the_newest_upload_in_the_evidence_folder(self):
        values = settings(files={
            **TARGETS["files"],
            "02_통제운영대장": {"drive_id": "stale-id", "drive_folder_id": "folder-1", "local_file": "02_통제운영대장.xlsx"},
        })
        source = sheets.GoogleDriveSource(sheets.load_targets(values), values)
        search = json.dumps({"files": [{
            "id": "fresh-id", "name": "02_통제운영대장.xlsx", "mimeType": sheets.XLSX_MIME, "trashed": False,
            "modifiedTime": "2026-10-03T00:00:00Z", "parents": ["folder-1"],
        }]}).encode()
        data = xlsx_bytes([["위험ID", "담당자"], ["R-1", "정세일"]])

        with patch.object(source, "_access_token", return_value="token"), \
             patch.object(source, "_request", side_effect=[search, data]) as request:
            parsed = source.table("02_통제운영대장", "risk_register")

        self.assertEqual(parsed.rows[0][1]["담당자"].text, "정세일")
        self.assertIn("fresh-id?alt=media", request.call_args_list[1].args[0])
        self.assertFalse(any("stale-id" in call.args[0] for call in request.call_args_list))

    def test_calculated_empty_string_formula_is_not_an_uncalculated_formula(self):
        data = xlsx_bytes([["공고 ID", "파기 예정일", "상태"], ["JP-1", None, "전형 진행 중"]], tab="retention_log")
        with zipfile.ZipFile(BytesIO(data)) as archive:
            worksheet = archive.read("xl/worksheets/sheet1.xml").decode()
        calculated = worksheet.replace(
            '<c r="B2"',
            '<c r="B2" t="str"><f>IF(A2="x","",1)</f><v/></c><c r="Z2"', 1,
        )
        data = rewritten_zip(data, {"xl/worksheets/sheet1.xml": calculated.encode()})

        parsed = sheets.xlsx_table(data, "04", "retention_log", lambda row: "link")

        self.assertEqual(parsed.rows[0][1]["파기 예정일"].text, "")
        self.assertEqual(parsed.rows[0][1]["상태"].text, "전형 진행 중")


class ProductLedgerRuleTest(unittest.TestCase):
    """The shipped rule set (docs: 1003 수동 점검 매핑) against the real bundled file."""

    def setUp(self):
        patcher = patch.object(sheets, "TARGETS_FILE", PRODUCT_TARGETS_FILE)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_shipped_rules_cover_the_planned_controls_on_their_evidence_instances(self):
        targets = sheets.load_targets({})
        controls = {check.control_key for check in targets.ledger_rule_checks}

        self.assertEqual(len(controls), 89)
        self.assertTrue({"GOV-C-06", "CON-C-05", "LCM-L-09", "IAM-E-01", "AST-C-06", "HRS-C-01"} <= controls)
        self.assertTrue({"GOV-E-01", "SUP-C-01", "SUP-C-04", "CON-C-03", "IEM-C-09", "PHY-C-02"} <= controls)
        self.assertEqual(targets.rule_instance_ids(),
                         {PRODUCT_COMPANY, PRODUCT_SERVICE, PRODUCT_PLATFORM, PRODUCT_HR, PRODUCT_ASSET})
        pairs = sheets.configured_targets({})
        self.assertIn(("CON-C-02", PRODUCT_PLATFORM), pairs)
        self.assertIn(("CON-C-02", PRODUCT_HR), pairs)
        self.assertIn(("CON-C-02", PRODUCT_ASSET), pairs)
        self.assertEqual(sheets.all_active_instance_ledger_controls({}), {"IAM-E-01"})
        self.assertEqual(sheets.instance_collection_mode("AST-C-06", PRODUCT_PLATFORM, settings={}), "hybrid_collection")
        self.assertEqual(sheets.instance_collection_mode("GOV-C-06", PRODUCT_COMPANY, settings={}), "hybrid_collection")
        self.assertEqual(sheets.instance_collection_mode("CON-C-05", PRODUCT_COMPANY, settings={}), "automated_collection")
        self.assertEqual(sheets.instance_collection_mode("IAM-C-03", PRODUCT_HR, settings={}), "hybrid_collection")
        # Ledgers resolve through the evidence folder, never the 백업 copy.
        for key in ("02_통제운영대장", "04_개인정보_처리현황표", "05_인원·권한_관리대장", "06_자산·공급자_관리대장",
                    "07_변경·취약점_관리대장"):
            self.assertEqual(targets.file(key).drive_folder_id, POLICY_FOLDER_ID, key)
        self.assertNotEqual(targets.file("05_인원·권한_관리대장").drive_id, DEVICE_LEDGER_FILE_ID)

    def test_every_instance_control_left_without_a_provider_on_1004_is_now_judged(self):
        """The 33 (control, instance) pairs GRC refused as LIVE_PROVIDER_NOT_CONFIGURED.

        System controls on the HR and asset-management systems read their own
        rows in 14_시스템_운영기록 or the TVM exports (instance_id), never the
        platform's evidence.
        """

        from gapzero.verification.connectors import tvm

        system = ("CON-C-02", "CON-C-03", "CON-C-08", "CON-E-02", "SUP-C-01", "TVM-C-06", "TVM-E-03", "TVM-E-04")
        refused = {
            *((control, PRODUCT_ASSET) for control in system),
            *((control, PRODUCT_HR) for control in (*system, "AST-C-07", "AST-E-02")),
            *((control, PRODUCT_COMPANY) for control in ("GOV-E-01", "CON-E-01", "ISA-C-04", "IEM-C-09", "IEM-C-10",
                                                         "IEM-C-13", "IEM-E-03", "PHY-C-02", "SUP-C-04")),
            ("CON-C-08", PRODUCT_SERVICE),
            *((control, PRODUCT_PLATFORM) for control in ("AST-C-07", "AST-E-02", "CON-C-03", "CON-C-08", "SUP-C-01")),
        }
        self.assertEqual(len(refused), 33)
        judged = sheets.configured_targets({}) | tvm.configured_targets({})
        self.assertEqual(refused - judged, set())

        targets = sheets.load_targets({})
        operations = targets.file("14_시스템_운영기록")
        self.assertEqual((operations.drive_id, operations.drive_folder_id, operations.local_file),
                         ("", POLICY_FOLDER_ID, "14_시스템_운영기록.xlsx"))
        names = {PRODUCT_PLATFORM: "치뽀 채용관리 플랫폼 시스템", PRODUCT_HR: "치뽀 사내 HR 시스템",
                 PRODUCT_ASSET: "치뽀 자산관리 시스템"}
        for check in targets.ledger_rule_checks:
            if check.file == "14_시스템_운영기록":
                # One instance per rule, and only that instance's rows.
                self.assertEqual(len(check.instance_ids), 1, check.rule_id)
                self.assertIn(f"관련 인스턴스 = {names[check.instance_ids[0]]}", check.condition, check.rule_id)

    def test_rules_never_drop_a_published_manual_checklist(self):
        """A control published with Test & Review questions stays hybrid.

        An automated rule mode would replace the published mode on the
        snapshot and hide the checklist (and refuse manual results).
        """

        import re
        from pathlib import Path

        migrations = Path(__file__).resolve().parents[2] / "database" / "migrations"
        published = set()
        for path in migrations.glob("*.sql"):
            published |= set(re.findall(r"'question_id', '([A-Z]{3}-[A-Z]-\d{2})-", path.read_text(encoding="utf-8")))
        targets = sheets.load_targets({})
        ruled = {check.control_key: check for check in targets.ledger_rule_checks}
        covered = sorted(set(ruled) & published)

        self.assertGreaterEqual(len(covered), 38)
        for control in covered:
            instance = (ruled[control].instance_ids or (PRODUCT_PLATFORM,))[0]
            self.assertEqual(sheets.instance_collection_mode(control, instance, settings={}), "hybrid_collection", control)

    def test_blank_dates_fail_instead_of_passing_a_one_year_check(self):
        revision = table("표: 버전, 일자, 내용, 승인", ["버전", "일자", "내용", "승인"],
                         ["1.0", "2026-03-27", "최초 제정", "칠은서"], ["1.1", "", "개정", "칠은서"],
                         title="01_정보보호및개인정보보호_정책서.docx")
        signature = table("표: 구분, 성명, 직위, 서명, 일자", ["구분", "성명", "직위", "서명", "일자"],
                          ["승인", "칠은서", "대표", "칠은서 (서명)", "2026-09-25"],
                          title="01_정보보호및개인정보보호_정책서.docx")
        source = FakeSource({
            ("01_정보보호및개인정보보호_정책서.docx", "표: 버전, 일자, 내용, 승인"): revision,
            ("01_정보보호및개인정보보호_정책서.docx", "표: 구분, 성명, 직위, 서명, 일자"): signature,
        })

        observations = sheets.collect_for_instance("GOV-C-03", PRODUCT_COMPANY, settings={}, source=source, today=TODAY)

        self.assertIn(("failed", "GOV-C-03.3:3"), [(item["judgment"], item["finding_id"]) for item in observations])
        self.assertEqual(snapshots.judgment_for(observations), "failed")

    def test_runtime_override_cannot_drop_or_replace_a_shipped_rule(self):
        bundled = {check.rule_id: check for check in sheets.load_targets({}).ledger_rule_checks}
        shadow = ledger_rule("GOV-C-06.1", columns=["위험ID"], description="shadow")
        extra = ledger_rule("GOV-C-01.9", tab="meeting_minutes", columns=["회의일"])

        targets = sheets.load_targets(rule_settings(shadow, extra))
        merged = {check.rule_id: check for check in targets.ledger_rule_checks}

        self.assertEqual(len(merged), len(targets.ledger_rule_checks))
        self.assertEqual(merged["GOV-C-06.1"], bundled["GOV-C-06.1"])
        self.assertIn("GOV-C-01.9", merged)
        self.assertEqual(set(bundled) | {"GOV-C-01.9"}, set(merged))
        # The reviewed folder mapping wins over the override's static Drive ID.
        self.assertEqual(targets.file("02_통제운영대장").drive_folder_id, POLICY_FOLDER_ID)

    def test_shipped_rule_files_are_judgment_basis_and_pdfs_are_supporting(self):
        platform = sheets.document_links({}, FakeSource({}), instance_id=PRODUCT_PLATFORM)
        roles = {(link.file, link.role) for link in platform}

        self.assertIn((RECOVERY_REPORT_FILE, "judgment_basis"), roles)
        self.assertIn(("07_변경·취약점_관리대장", "judgment_basis"), roles)
        self.assertIn(("09_점검·훈련·복구시험_결과보고서.pdf", "supporting"), roles)
        self.assertFalse(any(link.file.endswith(".pdf") and link.role == "judgment_basis" for link in platform))


if __name__ == "__main__":
    unittest.main()
