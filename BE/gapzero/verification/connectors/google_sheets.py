"""Read-only Google Sheets / Drive ledger collector for the 치뽀 PoC.

치뽀컴퍼니의 Drive 문서와 대장을 읽어 GRC Evidence Version으로 보관한다.
기존 ``sheet_rules`` 탭은 원본 자료로 보존하지만, 현재 GRC 통제 판정에는 사용하지
않는다. 자동 판정 대상은 명시적인 Drive 문서·대장 검사뿐이며, 수동 검토용 보조
증적은 ``control_links`` 탭에서 인스턴스 통제에 연결한다.

설계 원칙

* 열은 위치가 아니라 **머리글 이름**으로 찾는다 (열이 추가돼도 동작).
* 수식이 계산한 칸('상태', '기한 준수' 등)은 화면에 보이는 값(FORMATTED_VALUE)으로,
  날짜 비교는 원본 값(UNFORMATTED_VALUE, SERIAL_NUMBER)으로 판정한다.
* docx는 문서 안의 표를 "표: 머리글1, 머리글2" 로 찾는다 (적은 머리글을 모두 가진 표 1개).
* Drive 판정 대상은 ``google_sheets_targets.json``의 명시 인스턴스 또는
  ``scope: all_active_instances``로 정한다. 후자는 실제 활성 Instance
  Control이 있는 범위에서만 동적으로 확장한다.
* Drive 문서를 못 읽으면 Fail이 아니라 ``inconclusive``다.

서버 설정(환경변수 또는 ``gapzero/security-connectors`` secret)

* Google 인증은 AWS Workload Identity Federation 구성으로 처리한다. 장기 서비스
  계정 키를 저장하거나 읽지 않는다.
* ``GOOGLE_SHEETS_TARGETS_JSON`` (선택): 저장소의 Sheet targets 파일 대신 쓸 JSON.
  제품에 고정된 Drive 존재 확인 대상은 이 override로 제거되지 않는다.
* ``GOOGLE_SHEETS_LOCAL_DIR`` (로컬 개발 전용): 구글 대신 이 폴더의 xlsx·docx를 읽는다.
  Drive에 업로드된 raw xlsx도 같은 in-memory parser로 읽는다.

로컬 확인 (증적 폴더의 xlsx·docx로 시험)::

    cd BE
    python -m gapzero.verification.connectors.google_sheets --local-dir "<증적 폴더>"
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from gapzero.verification.connector_contract import normalize_observations
from gapzero.verification.connectors import google_identity, runtime_settings


SOURCE = "Google Sheets"
SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"
DRIVE_API = "https://www.googleapis.com/drive/v3/files"
SCOPES = (
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
)
TIMEOUT_SECONDS = 15
MAX_BYTES = 20_000_000
MAX_XLSX_UNCOMPRESSED_BYTES = 100_000_000
MAX_DOCX_UNCOMPRESSED_BYTES = 100_000_000
MAX_OFFICE_ARCHIVE_ENTRIES = 2_000
CACHE_SECONDS = 300
KST = timezone(timedelta(hours=9))
TARGETS_FILE = Path(__file__).with_name("google_sheets_targets.json")
SERIAL_EPOCH = date(1899, 12, 30)
DATE_FORMATS = ("%Y-%m-%d", "%Y. %m. %d", "%Y. %m. %d.", "%Y.%m.%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S")
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
GOOGLE_SHEETS_MIME = "application/vnd.google-apps.spreadsheet"
HAANSOFT_DOCX_MIME = "application/haansoftdocx"
PDF_MIME = "application/pdf"
DOCUMENT_MIME_EXTENSIONS = {
    DOCX_MIME: ".docx",
    HAANSOFT_DOCX_MIME: ".docx",
    XLSX_MIME: ".xlsx",
    PDF_MIME: ".pdf",
}
DOCX_MIMES = frozenset((DOCX_MIME, HAANSOFT_DOCX_MIME))
WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
RULE_KINDS = ("필수칸", "값", "값아님", "값포함", "비교", "최근갱신", "행없음", "두열같음", "행에값필요", "다른탭대조")
RULE_HEADERS = ("통제 코드", "인스턴스", "파일", "탭 / 표", "규칙 종류", "검사 열")
EXPECTED_RESULT_HEADER = "지금 데이터 기대 결과"
V2_RULE_HEADERS = (
    "번호", "우선", "통제 코드", "통제명", "인스턴스", "파일", "탭 / 표", "규칙 종류", "검사 열",
    "값 / 비교 대상", "조건", "검사 범위", "Fail이 되는 경우", "검증 방식", EXPECTED_RESULT_HEADER,
)
CHIBBO_RULE_COUNT = 62
CHIBBO_FAILED_RULE_NUMBERS = frozenset({"1", "2", "3", "4", "5", "6", "7", "25", "29"})
CHIBBO_FAILED_CONTROL_KEYS = frozenset({"CON-C-05", "GOV-C-06", "GOV-C-09", "HRS-C-01", "TVM-C-05"})


class SheetsError(Exception):
    """화면에 그대로 보여도 되는(비밀값 없는) 수집 실패."""


class DocumentMissingError(SheetsError):
    """Drive reached the configured file, but it is not the required evidence."""


# ---------------------------------------------------------------------------
# 표 모델
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Cell:
    text: str  # 화면에 보이는 값 (FORMATTED_VALUE)
    value: Any  # 원본 값 (날짜는 date/datetime 또는 serial number)


EMPTY = Cell("", None)


def _header(value: Any) -> str:
    return " ".join(str(value or "").split())


@dataclass
class Table:
    """1행 머리글, 2행부터 데이터인 탭 또는 문서 표 하나."""

    title: str
    tab: str
    headers: list[str]
    rows: list[tuple[int, dict[str, Cell]]]  # (행 번호, 머리글 → 셀)
    link: Callable[[int | None], str] = field(repr=False)

    def missing(self, names: Sequence[str]) -> list[str]:
        return [name for name in names if name not in self.headers]


def _header_index(formatted: Sequence[Sequence[Any]]) -> int:
    """1행이 설명 한 줄(병합 셀)이면 그 아래 머리글 행을 쓴다. 그 외에는 1행이 머리글."""

    def filled(row: Sequence[Any]) -> int:
        return sum(1 for value in row if str(value or "").strip())

    if formatted and filled(formatted[0]) <= 1:
        for index in range(1, min(len(formatted), 5)):
            if filled(formatted[index]) >= 2:
                return index
    return 0


def build_table(title: str, tab: str, formatted: Sequence[Sequence[Any]], raw: Sequence[Sequence[Any]],
                link: Callable[[int | None], str]) -> Table:
    if not formatted:
        raise SheetsError(f"'{tab}'이(가) 비어 있습니다.")
    start = _header_index(formatted)
    headers = [_header(value) for value in formatted[start]]
    rows: list[tuple[int, dict[str, Cell]]] = []
    for index, text_row in enumerate(formatted[start + 1:], start=start + 2):
        raw_row = raw[index - 1] if index - 1 < len(raw) else []
        cells: dict[str, Cell] = {}
        for column, name in enumerate(headers):
            if not name or name in cells:
                continue
            text = text_row[column] if column < len(text_row) else ""
            value = raw_row[column] if column < len(raw_row) else None
            cells[name] = Cell("" if text is None else str(text).strip(), value)
        if any(cell.text for cell in cells.values()):
            rows.append((index, cells))
    return Table(title, tab, headers, rows, link)


def as_date(cell: Cell) -> date | None:
    value = cell.value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            return SERIAL_EPOCH + timedelta(days=int(value))
        except (OverflowError, ValueError):
            # e.g. 20260315 typed as a number: not a date, never a crash.
            return None
    for text in (value if isinstance(value, str) else None, cell.text):
        if not text:
            continue
        candidate = text.strip()
        for fmt in DATE_FORMATS:
            try:
                return datetime.strptime(candidate, fmt).date()
            except ValueError:
                continue
        try:
            return datetime.strptime(candidate[:10], "%Y-%m-%d").date()
        except ValueError:
            continue
    return None


def text_of(value: Any) -> str:
    """xlsx 원본 값을 화면 표시 값처럼 바꾼다 (로컬 시험용)."""

    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == datetime.min.time() else value.isoformat(sep=" ")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _check_office_archive(archive: zipfile.ZipFile, kind: str, maximum_bytes: int) -> None:
    """Reject ZIP bombs before any member is decompressed.

    ``zipfile`` never inflates a member beyond its declared size, so bounding
    the declared sizes and entry count bounds the parser's memory as well.
    """

    entries = archive.infolist()
    if len(entries) > MAX_OFFICE_ARCHIVE_ENTRIES:
        raise SheetsError(f"{kind} 압축 항목 수가 허용치({MAX_OFFICE_ARCHIVE_ENTRIES}개)를 초과했습니다.")
    if sum(entry.file_size for entry in entries) > maximum_bytes:
        raise SheetsError(f"{kind} 압축 해제 크기가 허용치({maximum_bytes} bytes)를 초과했습니다.")


def docx_tables(data: bytes) -> list[list[list[str]]]:
    """docx(HaanDocX 포함) 안의 표를 [표][행][칸] 문자열로 꺼낸다 (외부 라이브러리 없이).

    압축 해제 크기·항목 수를 먼저 제한하고, 손상·암호화·비 OOXML 페이로드는
    모두 ``SheetsError``로 정규화해 판정이 아닌 원본 읽기 실패로 남긴다.
    """

    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            _check_office_archive(archive, "docx", MAX_DOCX_UNCOMPRESSED_BYTES)
            root = ET.fromstring(archive.read("word/document.xml"))
    except SheetsError:
        raise
    except Exception as error:
        # Untrusted ZIP/XML fails in codec-specific ways (zlib, LZMA, Zstandard,
        # encryption, unknown XML encodings, ...).  Every one of them is a
        # source-read failure (inconclusive), never a crash or a verdict.
        raise SheetsError("docx 파일을 읽지 못했습니다.") from error
    tables = []
    for table in root.iter(f"{WORD_NS}tbl"):
        rows = []
        for row in table.findall(f"{WORD_NS}tr"):
            rows.append(["".join(node.text or "" for node in cell.iter(f"{WORD_NS}t")).strip() for cell in row.findall(f"{WORD_NS}tc")])
        if rows:
            tables.append(rows)
    return tables


def table_spec(tab: str) -> list[str] | None:
    """'표: 머리글1, 머리글2' → ['머리글1', '머리글2'] (시트 탭이면 None)."""

    match = re.match(r"^\s*표\s*:\s*(.+)$", tab)
    if not match:
        return None
    return [_header(part) for part in match.group(1).split(",") if part.strip()]


def docx_table(data: bytes, title: str, tab: str, link: Callable[[int | None], str]) -> Table:
    wanted = table_spec(tab)
    if not wanted:
        raise SheetsError(f"문서의 표는 '표: 머리글1, 머리글2' 형식으로 지정해야 합니다 ({tab}).")
    hits = [rows for rows in docx_tables(data) if all(name in [_header(h) for h in rows[0]] for name in wanted)]
    if len(hits) != 1:
        raise SheetsError(f"'{title}'에서 머리글 {', '.join(wanted)}을(를) 가진 표가 {len(hits)}개입니다 (1개여야 함).")
    return build_table(title, tab, hits[0], hits[0], link)


def xlsx_table(data: bytes, title: str, tab: str, link: Callable[[int | None], str]) -> Table:
    """Parse one raw XLSX worksheet without writing the evidence file to disk.

    openpyxl does not calculate formulas.  A missing cached formula value is
    therefore a source-read failure, rather than evidence of a rule failure.
    """

    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            _check_office_archive(archive, "xlsx", MAX_XLSX_UNCOMPRESSED_BYTES)
    except SheetsError:
        raise
    except Exception as error:
        raise SheetsError("xlsx 파일을 읽지 못했습니다.") from error
    try:
        import openpyxl
    except ImportError as error:
        raise SheetsError("xlsx 수집에는 openpyxl이 필요합니다.") from error
    try:
        cached = openpyxl.load_workbook(BytesIO(data), data_only=True, read_only=True)
        formulas = openpyxl.load_workbook(BytesIO(data), data_only=False, read_only=True)
    except Exception as error:
        raise SheetsError("xlsx 파일을 읽지 못했습니다.") from error
    try:
        if tab not in cached.sheetnames or tab not in formulas.sheetnames:
            raise SheetsError(f"'{title}'에서 탭 '{tab}'을(를) 찾지 못했습니다.")
        cached_sheet, formula_sheet = cached[tab], formulas[tab]
        raw = [list(row) for row in cached_sheet.iter_rows(values_only=True)]
        empty_results: set[str] | None = None
        for cached_row, formula_row in zip(raw, formula_sheet.iter_rows()):
            for cached_value, formula_cell in zip(cached_row, formula_row):
                if formula_cell.data_type == "f" and cached_value is None:
                    # openpyxl reports a calculated empty-string result (e.g.
                    # IF(x="","",…)) the same way as a never-calculated formula.
                    if empty_results is None:
                        empty_results = _empty_string_formula_cells(data, tab)
                    if formula_cell.coordinate not in empty_results:
                        raise SheetsError(f"'{title}'의 {tab}!{formula_cell.coordinate} 수식 결과가 계산되어 저장되지 않았습니다.")
    except SheetsError:
        raise
    except Exception as error:
        # read_only workbooks parse lazily: a corrupt worksheet surfaces only
        # while iterating, after load_workbook() already succeeded.
        raise SheetsError("xlsx 파일을 읽지 못했습니다.") from error
    finally:
        cached.close()
        formulas.close()
    text = [[text_of(value) for value in row] for row in raw]
    return build_table(title, tab, text, raw, link)


SPREADSHEET_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
OFFICE_RELATIONSHIP_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def _empty_string_formula_cells(data: bytes, tab: str) -> set[str]:
    """Return formula cells of ``tab`` whose calculated result is an empty string.

    Excel and LibreOffice store such a result as ``t="str"`` with a ``<v>``
    element.  A formula written by a library and never calculated has no
    ``t="str"`` (openpyxl writes a bare ``<v></v>``), so it stays uncalculated.
    An unresolvable worksheet part yields an empty set: the strict behaviour.
    """

    with zipfile.ZipFile(BytesIO(data)) as archive:
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        relationship_id = next(
            (sheet.get(OFFICE_RELATIONSHIP_ID) for sheet in workbook.iter(f"{SPREADSHEET_NS}sheet") if sheet.get("name") == tab),
            None,
        )
        target = next(
            (item.get("Target") for item in relationships if relationship_id and item.get("Id") == relationship_id),
            None,
        )
        if not target:
            return set()
        path = target.lstrip("/") if target.startswith("/") else f"xl/{target}"
        empty: set[str] = set()
        with archive.open(path) as worksheet:
            for _, element in ET.iterparse(worksheet):
                if element.tag == f"{SPREADSHEET_NS}c":
                    value = element.find(f"{SPREADSHEET_NS}v")
                    if (
                        element.get("t") == "str"
                        and element.find(f"{SPREADSHEET_NS}f") is not None
                        and value is not None
                        and not (value.text or "")
                    ):
                        empty.add(element.get("r") or "")
                    element.clear()
        return empty


def pdf_table_error(title: str) -> SheetsError:
    return SheetsError(f"'{title}'의 PDF는 표 규칙 검사에 사용할 수 없습니다 (보조 증적 전용).")


def document_table(data: bytes, media_type: str, title: str, tab: str, link: Callable[[int | None], str]) -> Table:
    """Parse downloaded or GRC-saved bytes by their recorded media type.

    The Drive/Evidence Version media type, not a filename or a fallback,
    selects the parser: a HaanDocX payload is always read as DOCX and never as
    XLSX.  PDF is retained only as supporting evidence and is never parsed
    into an automatic judgment.
    """

    if media_type in DOCX_MIMES:
        return docx_table(data, title, tab, link)
    if media_type == XLSX_MIME:
        return xlsx_table(data, title, tab, link)
    if media_type == PDF_MIME:
        raise pdf_table_error(title)
    raise SheetsError(f"'{title}'의 형식 '{media_type}'은(는) 표 규칙 검사에 지원하지 않습니다.")


# ---------------------------------------------------------------------------
# 설정 (어느 파일을 읽고, 결과를 어느 인스턴스에 붙일지)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FileTarget:
    key: str  # 규칙의 '파일' 칸과 같은 이름 (예: 02_통제운영대장, 08_...절차서.docx)
    drive_id: str  # 구글 시트/Drive 파일 ID (drive_folder_id가 있으면 쓰지 않음)
    local_file: str  # 로컬 시험용 파일 이름
    # 있으면 존재 확인·표 읽기·증적 보관 모두 이 폴더에서 local_file과 이름이
    # 정확히 같은 최신 파일을 찾는다. 교체 업로드로 Drive ID가 바뀌어도 따라간다.
    drive_folder_id: str = ""
    # 있으면 Drive가 아니라 증적 버킷의 이 prefix에서 원천 시스템이 내보낸
    # 가장 최근 파일을 읽는다 (s3_exports.S3ExportSource). Drive 칸과 함께 쓸 수 없다.
    s3_prefix: str = ""

    @property
    def local_media_type(self) -> str:
        extension = Path(self.local_file).suffix.lower()
        for media_type, supported_extension in DOCUMENT_MIME_EXTENSIONS.items():
            if extension == supported_extension:
                return media_type
        raise SheetsError(f"'{self.local_file}'의 파일 형식은 지원하지 않습니다.")


@dataclass(frozen=True)
class Targets:
    files: dict[str, FileTarget]
    rules_file: str
    rules_tab: str
    links_tab: str
    instances: dict[str, str]
    aliases: dict[str, str]
    document_presence_checks: tuple["DocumentPresenceCheck", ...] = ()
    ledger_due_date_checks: tuple["LedgerDueDateCheck", ...] = ()
    personnel_iam_lifecycle_checks: tuple["PersonnelIamLifecycleCheck", ...] = ()
    global_supporting_documents: tuple["GlobalSupportingDocument", ...] = ()
    tvm_checks: tuple[dict[str, Any], ...] = ()
    ledger_rule_checks: tuple["LedgerRuleCheck", ...] = ()

    def rule_instance_ids(self) -> set[str]:
        """Instances named explicitly by reviewed ledger rules."""

        return {instance for check in self.ledger_rule_checks for instance in (check.instance_ids or ())}

    def instance_id(self, name: str) -> str:
        name = _header(name)
        return (self.instances.get(self.aliases.get(name, name)) or "").strip()

    def configured_instance_ids(self) -> set[str]:
        return {value.strip() for value in self.instances.values() if value and value.strip()}

    def file(self, key: str) -> FileTarget:
        if key in self.files:
            return self.files[key]
        stem = file_stem(key)
        for target in self.files.values():
            if file_stem(target.key) == stem:
                return target
        raise SheetsError(f"'{key}' 파일이 구글 시트 수집 설정(files)에 없습니다.")


def file_stem(name: str) -> str:
    return re.sub(r"\.(xlsx|docx|pdf)$", "", _header(name), flags=re.IGNORECASE)


@dataclass(frozen=True)
class DocumentPresenceCheck:
    """A control whose evidence is one active Drive file.

    ``instance_id`` is ``None`` only for a product-owned check with
    ``scope: all_active_instances``.  The database, not the Drive targets
    file, resolves the active Instance Controls that receive that check.
    """

    control_key: str
    instance_id: str | None
    file: str

    @property
    def applies_to_all_active_instances(self) -> bool:
        return self.instance_id is None

    def applies_to(self, control_key: str, instance_id: str) -> bool:
        return self.control_key == control_key and (
            self.applies_to_all_active_instances or self.instance_id == instance_id
        )


@dataclass(frozen=True)
class LedgerDueDateCheck:
    """A ledger check for dates that must not be overdue."""

    control_key: str
    instance_id: str | None
    file: str
    tab: str
    date_column: str

    @property
    def applies_to_all_active_instances(self) -> bool:
        return self.instance_id is None

    def applies_to(self, control_key: str, instance_id: str) -> bool:
        return self.control_key == control_key and (
            self.applies_to_all_active_instances or self.instance_id == instance_id
        )


@dataclass(frozen=True)
class LedgerRuleCheck:
    """One reviewed rule over a Drive ledger tab or a DOCX table.

    The vocabulary is the existing rule engine (필수칸, 값, 비교, 행없음, …).
    Unlike the retired ``sheet_rules`` tab, these rules live in the reviewed
    targets file and are bound either to explicit instances or to every
    active instance that owns the control.  ``tab`` may be a worksheet name
    or a DOCX table spec such as ``표: 항목, 목표, 실제, 판정``.
    """

    control_key: str
    instance_ids: tuple[str, ...] | None  # None = every active instance with this control
    rule_id: str
    file: str
    tab: str
    kind: str
    columns: tuple[str, ...]
    value: str
    condition: str
    rows: str
    description: str
    lookup_files: tuple[str, ...] = ()
    # hybrid_collection: the rule is the automated half; a reviewer's
    # checklist (or another provider, AND-combined) completes the judgment.
    collection_mode: str = "automated_collection"

    @property
    def applies_to_all_active_instances(self) -> bool:
        return self.instance_ids is None

    def applies_to(self, control_key: str, instance_id: str) -> bool:
        return self.control_key == control_key and (
            self.instance_ids is None or instance_id in self.instance_ids
        )

    def sheet_rule(self) -> SheetRule:
        return SheetRule(self.rule_id, "", self.control_key, "", self.file, self.tab, self.kind,
                         self.columns, self.value, self.condition, self.rows, self.description)


LEDGER_RULE_VALUE_KINDS = frozenset(("값", "값아님", "값포함", "비교", "최근갱신", "두열같음", "행에값필요", "다른탭대조"))


def _ledger_rule_check(item: Mapping[str, Any], files: Mapping[str, FileTarget]) -> LedgerRuleCheck:
    """Validate one ``ledger_rule_checks`` entry at load time, not at judgment time."""

    control_key = _header(item.get("control_key")).upper()
    rule_id = _header(item.get("rule_id")).upper()
    scope = str(item.get("scope") or "").strip()
    raw_instance_ids = item.get("instance_ids")
    file = _header(item.get("file"))
    tab = _header(item.get("tab"))
    kind = _header(item.get("kind"))
    raw_columns = item.get("columns", [])
    value = str(item.get("value") or "").strip()
    condition = str(item.get("condition") or "").strip()
    rows = _header(item.get("rows") or "전체")
    description = _header(item.get("description"))
    collection_mode = _header(item.get("collection_mode") or "automated_collection")
    problem = (
        "ledger_rule_checks 항목의 control_key, rule_id, scope·instance_ids, file, tab, kind, "
        f"columns, value, rows, description 값이 올바르지 않습니다 ({rule_id or control_key or '?'})."
    )
    if not isinstance(raw_columns, list) or any(not isinstance(column, str) for column in raw_columns):
        raise SheetsError(problem)
    columns = tuple(_header(column) for column in raw_columns if _header(column))
    instance_ids: tuple[str, ...] | None
    if scope == "all_active_instances" and raw_instance_ids in (None, []):
        instance_ids = None
    elif (
        scope == "instances"
        and isinstance(raw_instance_ids, list)
        and raw_instance_ids
        and all(isinstance(value_id, str) and re.match(r"^\d{12}$", value_id.strip()) for value_id in raw_instance_ids)
    ):
        instance_ids = tuple(sorted({value_id.strip() for value_id in raw_instance_ids}))
    else:
        raise SheetsError(problem)
    if (
        not re.match(r"^[A-Z]{3}-[A-Z]-\d{2}$", control_key)
        or not re.match(rf"^{re.escape(control_key)}\.\d{{1,2}}$", rule_id)
        or not file
        or not tab
        or kind not in RULE_KINDS
        or (kind != "행없음" and not columns)
        or (kind in LEDGER_RULE_VALUE_KINDS and not value)
        or rows not in ("전체", "마지막 행")
        or not description
        or collection_mode not in ("automated_collection", "hybrid_collection")
    ):
        raise SheetsError(problem)
    if file not in files:
        raise SheetsError(f"ledger_rule_checks의 파일 '{file}'이(가) targets files 설정에 없습니다.")
    parse_condition(condition)
    lookup_files: tuple[str, ...] = ()
    if kind == "다른탭대조":
        parts = [part.strip() for part in value.split("/")]
        if len(parts) != 3 or not all(parts):
            raise SheetsError(f"ledger_rule_checks '{rule_id}'의 다른탭대조 값은 '파일/탭/열' 형식이어야 합니다.")
        if parts[0] not in files:
            raise SheetsError(f"ledger_rule_checks '{rule_id}'의 대조 파일 '{parts[0]}'이(가) targets files 설정에 없습니다.")
        lookup_files = (parts[0],)
    return LedgerRuleCheck(control_key, instance_ids, rule_id, file, tab, kind, columns, value, condition,
                           rows, description, lookup_files, collection_mode)


@dataclass(frozen=True)
class PersonnelIamLifecycleCheck:
    """Join a personnel ledger to tagged IAM human accounts.

    The ledger carries the authoritative employee ID and termination date.
    IAM tags provide the stable join key; neither names nor usernames are a
    safe substitute.  The AWS-side lookup lives in ``verification.live`` so
    this Drive connector remains read-only and free of AWS credentials.
    """

    control_key: str
    instance_id: str | None
    file: str
    tab: str
    employee_id_column: str
    termination_date_column: str
    employee_id_tag: str
    account_type_tag: str
    human_account_value: str
    service_account_value: str
    offboarding_sla_days: int

    @property
    def applies_to_all_active_instances(self) -> bool:
        return self.instance_id is None

    def applies_to(self, control_key: str, instance_id: str) -> bool:
        return self.control_key == control_key and (
            self.applies_to_all_active_instances or self.instance_id == instance_id
        )


@dataclass(frozen=True)
class PersonnelLifecycleRecord:
    """One non-empty personnel row, retained only during this collection."""

    employee_id: str
    termination_date: date | None
    row_number: int


@dataclass(frozen=True)
class PersonnelLifecycleLedger:
    """Validated personnel rows for one IAM lifecycle check."""

    check: PersonnelIamLifecycleCheck
    reference: str
    records: tuple[PersonnelLifecycleRecord, ...]


@dataclass(frozen=True)
class GlobalSupportingDocument:
    """A document made available to every active, applicable instance control.

    This is rolling evidence for a human review.  It deliberately is not an
    automatic collector or a source of a Test Run verdict.
    """

    file: str
    control_keys: tuple[str, ...]


def load_targets(settings: Mapping[str, str] | None = None) -> Targets:
    """targets 설정. secret/환경변수의 GOOGLE_SHEETS_TARGETS_JSON이 있으면 우선한다."""

    try:
        override = runtime_settings.values(settings).get("GOOGLE_SHEETS_TARGETS_JSON", "").strip()
    except runtime_settings.RuntimeSettingsError:
        override = ""
    try:
        bundled = json.loads(TARGETS_FILE.read_text(encoding="utf-8"))
        payload = json.loads(override) if override else bundled
    except (OSError, json.JSONDecodeError) as error:
        raise SheetsError("구글 시트 수집 설정(targets)을 읽지 못했습니다.") from error
    if override and isinstance(payload, dict) and isinstance(bundled, dict):
        # Runtime target overrides may add global checks, but may never make
        # an automatic Drive check instance-specific.  This keeps the
        # production policy reviewable and prevents an older secret from
        # silently restoring a stale per-instance collector.
        bundled_checks = bundled.get("document_presence_checks", [])
        bundled_due_checks = bundled.get("ledger_due_date_checks", [])
        bundled_personnel_checks = bundled.get("personnel_iam_lifecycle_checks", [])
        bundled_supporting_documents = bundled.get("global_supporting_documents", [])
        bundled_rule_checks = bundled.get("ledger_rule_checks", [])
        bundled_files = bundled.get("files", {})
        configured_checks = payload.get("document_presence_checks", [])
        configured_due_checks = payload.get("ledger_due_date_checks", [])
        configured_personnel_checks = payload.get("personnel_iam_lifecycle_checks", [])
        configured_supporting_documents = payload.get("global_supporting_documents", [])
        configured_rule_checks = payload.get("ledger_rule_checks", [])
        configured_files = payload.get("files", {})
        if (isinstance(bundled_checks, list) and isinstance(bundled_files, dict)
                and isinstance(bundled_due_checks, list) and isinstance(configured_checks, list)
                and isinstance(bundled_personnel_checks, list) and isinstance(configured_due_checks, list)
                and isinstance(configured_personnel_checks, list) and isinstance(bundled_supporting_documents, list)
                and isinstance(configured_supporting_documents, list) and isinstance(configured_files, dict)
                and isinstance(bundled_rule_checks, list) and isinstance(configured_rule_checks, list)):
            # Product-owned Drive presence checks define their own scope.  An
            # older runtime secret must not turn an all-active check back into
            # a single-instance check, nor replace its reviewed file mapping.
            def superseded_by_product_check(item: object) -> bool:
                if not isinstance(item, dict):
                    return False
                for product_check in bundled_checks:
                    if not isinstance(product_check, dict):
                        continue
                    if (product_check.get("control_key"), product_check.get("file")) != (
                        item.get("control_key"), item.get("file"),
                    ):
                        continue
                    # A product all-active check owns every instance of this
                    # control.  A scoped check owns only the same instance, so
                    # another explicitly configured instance remains valid.
                    if product_check.get("scope") == "all_active_instances":
                        return True
                    if (product_check.get("scope") or "") == (item.get("scope") or "") and (
                        product_check.get("instance_id") == item.get("instance_id")
                    ):
                        return True
                return False

            def is_legacy_instance_scoped_automatic_check(item: object) -> bool:
                """Return true only for a valid-shape legacy static target.

                Invalid scopes still flow to the normal parser so a broken
                runtime setting remains visible instead of being ignored.
                """

                return (
                    isinstance(item, dict)
                    and not str(item.get("scope") or "").strip()
                    and bool(str(item.get("instance_id") or "").strip())
                )

            merged_checks = [
                item for item in configured_checks
                if not is_legacy_instance_scoped_automatic_check(item)
                and not superseded_by_product_check(item)
            ]
            bundled_due_identities = {
                (item.get("control_key"), item.get("file"), item.get("tab"), item.get("date_column"))
                for item in bundled_due_checks if isinstance(item, dict)
            }
            merged_due_checks = [
                item for item in configured_due_checks
                if not is_legacy_instance_scoped_automatic_check(item)
                and (
                    not isinstance(item, dict)
                    or (item.get("control_key"), item.get("file"), item.get("tab"), item.get("date_column")) not in bundled_due_identities
                )
            ]
            bundled_personnel_identities = {
                (item.get("control_key"), item.get("file"), item.get("tab"))
                for item in bundled_personnel_checks if isinstance(item, dict)
            }
            merged_personnel_checks = [
                item for item in configured_personnel_checks
                if not isinstance(item, dict)
                or (item.get("control_key"), item.get("file"), item.get("tab")) not in bundled_personnel_identities
            ]
            def supporting_identity(item: object) -> tuple[object, tuple[str, ...]] | None:
                if not isinstance(item, dict) or not isinstance(item.get("control_keys"), list):
                    return None
                return (
                    item.get("file"),
                    tuple(sorted(str(key) for key in item["control_keys"])),
                )

            bundled_supporting_identities = {
                identity
                for item in bundled_supporting_documents
                if (identity := supporting_identity(item)) is not None
            }
            merged_supporting_documents = [
                item for item in configured_supporting_documents
                if not isinstance(item, dict)
                or supporting_identity(item) not in bundled_supporting_identities
            ]
            merged_files = dict(configured_files)
            for check in bundled_checks:
                if not isinstance(check, dict):
                    continue
                merged_checks.append(check)
                file = check.get("file")
                if isinstance(file, str) and file in bundled_files:
                    merged_files[file] = bundled_files[file]
            for check in bundled_due_checks:
                if not isinstance(check, dict):
                    continue
                merged_due_checks.append(check)
                file = check.get("file")
                if isinstance(file, str) and file in bundled_files:
                    merged_files[file] = bundled_files[file]
            for check in bundled_personnel_checks:
                if not isinstance(check, dict):
                    continue
                merged_personnel_checks.append(check)
                file = check.get("file")
                if isinstance(file, str) and file in bundled_files:
                    merged_files[file] = bundled_files[file]
            for document in bundled_supporting_documents:
                if not isinstance(document, dict):
                    continue
                merged_supporting_documents.append(document)
                file = document.get("file")
                if isinstance(file, str) and file in bundled_files:
                    merged_files[file] = bundled_files[file]
            # Product-owned TVM checks are instance-specific by contract, so
            # they carry the instance ID and source files they need.  A
            # runtime check for the same control and instance stays, because
            # an operator may point it at a different export; otherwise an
            # older secret without tvm_checks must not drop the product check.
            # One invalid TVM entry makes every Drive document link fail, so a
            # bundled check whose instance name the secret maps to another ID,
            # or whose files are unknown, is skipped instead of merged.
            bundled_tvm_checks = bundled.get("tvm_checks", [])
            configured_tvm_checks = payload.get("tvm_checks", [])
            merged_tvm_checks = configured_tvm_checks
            merged_instances = payload.get("instances", {})
            if (isinstance(bundled_tvm_checks, list) and isinstance(configured_tvm_checks, list)
                    and isinstance(merged_instances, dict)):
                configured_tvm_identities = {
                    (item.get("control_key"), item.get("instance_id"))
                    for item in configured_tvm_checks if isinstance(item, dict)
                }
                merged_tvm_checks = list(configured_tvm_checks)
                merged_instances = dict(merged_instances)
                bundled_instances = bundled.get("instances", {})
                if not isinstance(bundled_instances, dict):
                    bundled_instances = {}
                for check in bundled_tvm_checks:
                    if not isinstance(check, dict) or (check.get("control_key"), check.get("instance_id")) in configured_tvm_identities:
                        continue
                    instance_id = str(check.get("instance_id") or "").strip()
                    configured_instance_ids = {str(value or "").strip() for value in merged_instances.values()}
                    instance_name = None
                    if instance_id not in configured_instance_ids:
                        instance_name = next((
                            name for name, value in bundled_instances.items()
                            if instance_id and str(value or "").strip() == instance_id
                            and not str(merged_instances.get(name) or "").strip()
                        ), None)
                        if instance_name is None:
                            continue
                    sources = check.get("sources")
                    files = [
                        source.get("file") for source in (sources.values() if isinstance(sources, dict) else ())
                        if isinstance(source, dict)
                    ]
                    if any(not isinstance(file, str) or (file not in bundled_files and file not in merged_files)
                           for file in files):
                        continue
                    merged_tvm_checks.append(check)
                    configured_tvm_identities.add((check.get("control_key"), check.get("instance_id")))
                    if instance_name is not None:
                        merged_instances[instance_name] = instance_id
                    for file in files:
                        if file in bundled_files:
                            merged_files[file] = bundled_files[file]
            # Reviewed product rules always ship with the code: a runtime
            # secret may add rules, but never replace one with the same ID.
            bundled_rule_ids = {
                _header(item.get("rule_id")).upper()
                for item in bundled_rule_checks if isinstance(item, dict)
            }
            merged_rule_checks = [
                item for item in configured_rule_checks
                if not isinstance(item, dict) or _header(item.get("rule_id")).upper() not in bundled_rule_ids
            ]
            for check in bundled_rule_checks:
                if not isinstance(check, dict):
                    continue
                merged_rule_checks.append(check)
                referenced = [check.get("file")]
                if check.get("kind") == "다른탭대조":
                    referenced.append(str(check.get("value") or "").split("/")[0].strip())
                for file in referenced:
                    if isinstance(file, str) and file in bundled_files:
                        merged_files[file] = bundled_files[file]
            payload = {
                **payload,
                "files": merged_files,
                "instances": merged_instances,
                "document_presence_checks": merged_checks,
                "ledger_due_date_checks": merged_due_checks,
                "personnel_iam_lifecycle_checks": merged_personnel_checks,
                "global_supporting_documents": merged_supporting_documents,
                "tvm_checks": merged_tvm_checks,
                "ledger_rule_checks": merged_rule_checks,
            }
    if not isinstance(payload, dict):
        raise SheetsError("구글 시트 수집 설정(targets)의 최상위 형식이 올바르지 않습니다.")
    rules = payload.get("rules", {})
    raw_files = payload.get("files", {})
    if not isinstance(rules, dict) or not isinstance(raw_files, dict):
        raise SheetsError("구글 시트 수집 설정(targets)의 rules 또는 files 형식이 올바르지 않습니다.")
    files: dict[str, FileTarget] = {}
    for key, value in raw_files.items():
        if not isinstance(key, str) or not key.strip() or not isinstance(value, dict):
            raise SheetsError("구글 시트 수집 설정(targets)의 files 형식이 올바르지 않습니다.")
        target = FileTarget(
            key,
            str(value.get("drive_id") or "").strip(),
            str(value.get("local_file") or key),
            str(value.get("drive_folder_id") or "").strip(),
            str(value.get("s3_prefix") or "").strip(),
        )
        if target.s3_prefix and (
            target.drive_id or target.drive_folder_id
            or not re.fullmatch(r"(?:[A-Za-z0-9._-]+/)+", target.s3_prefix)
            or any(part in {".", ".."} for part in target.s3_prefix.split("/"))
        ):
            raise SheetsError(f"'{key}'의 s3_prefix는 Drive 칸 없이 'exports/name/' 형식이어야 합니다.")
        files[key] = target
    raw_instances = payload.get("instances", {})
    raw_aliases = payload.get("instance_aliases", {})
    if not isinstance(raw_instances, dict) or not isinstance(raw_aliases, dict):
        raise SheetsError("구글 시트 수집 설정(targets)의 인스턴스 형식이 올바르지 않습니다.")
    checks: list[DocumentPresenceCheck] = []
    raw_checks = payload.get("document_presence_checks", [])
    if not isinstance(raw_checks, list):
        raise SheetsError("document_presence_checks 형식이 올바르지 않습니다.")
    for item in raw_checks:
        if not isinstance(item, dict):
            raise SheetsError("document_presence_checks 항목 형식이 올바르지 않습니다.")
        control_key = _header(item.get("control_key")).upper()
        scope = str(item.get("scope") or "").strip()
        raw_instance_id = str(item.get("instance_id") or "").strip()
        instance_id = None if scope == "all_active_instances" else raw_instance_id
        file = _header(item.get("file"))
        valid_scope = scope in {"", "all_active_instances"}
        valid_instance = (
            scope == "all_active_instances" and not raw_instance_id
        ) or (
            not scope and bool(re.match(r"^\d{12}$", raw_instance_id))
        )
        if not valid_scope or not re.match(r"^[A-Z]{3}-[A-Z]-\d{2}$", control_key) or not valid_instance or not file:
            raise SheetsError(
                "document_presence_checks 항목의 control_key, file 및 instance_id 또는 scope=all_active_instances 값이 올바르지 않습니다."
            )
        if file not in files:
            raise SheetsError(f"document_presence_checks의 파일 '{file}'이(가) targets files 설정에 없습니다.")
        checks.append(DocumentPresenceCheck(control_key, instance_id, file))
    due_checks: list[LedgerDueDateCheck] = []
    raw_due_checks = payload.get("ledger_due_date_checks", [])
    if not isinstance(raw_due_checks, list):
        raise SheetsError("ledger_due_date_checks 형식이 올바르지 않습니다.")
    for item in raw_due_checks:
        if not isinstance(item, dict):
            raise SheetsError("ledger_due_date_checks 항목 형식이 올바르지 않습니다.")
        control_key = _header(item.get("control_key")).upper()
        scope = str(item.get("scope") or "").strip()
        raw_instance_id = str(item.get("instance_id") or "").strip()
        instance_id = None if scope == "all_active_instances" else raw_instance_id
        file = _header(item.get("file"))
        tab = _header(item.get("tab"))
        date_column = _header(item.get("date_column"))
        valid_scope = scope in {"", "all_active_instances"}
        valid_instance = (
            scope == "all_active_instances" and not raw_instance_id
        ) or (
            not scope and bool(re.match(r"^\d{12}$", raw_instance_id))
        )
        if (
            not valid_scope
            or not re.match(r"^[A-Z]{3}-[A-Z]-\d{2}$", control_key)
            or not valid_instance
            or not file
            or not tab
            or not date_column
        ):
            raise SheetsError(
                "ledger_due_date_checks 항목의 control_key, file, tab, date_column 및 instance_id 또는 scope=all_active_instances 값이 올바르지 않습니다."
            )
        if file not in files:
            raise SheetsError(f"ledger_due_date_checks의 파일 '{file}'이(가) targets files 설정에 없습니다.")
        due_checks.append(LedgerDueDateCheck(control_key, instance_id, file, tab, date_column))
    personnel_checks: list[PersonnelIamLifecycleCheck] = []
    raw_personnel_checks = payload.get("personnel_iam_lifecycle_checks", [])
    if not isinstance(raw_personnel_checks, list):
        raise SheetsError("personnel_iam_lifecycle_checks 형식이 올바르지 않습니다.")
    for item in raw_personnel_checks:
        if not isinstance(item, dict):
            raise SheetsError("personnel_iam_lifecycle_checks 항목 형식이 올바르지 않습니다.")
        control_key = _header(item.get("control_key")).upper()
        scope = str(item.get("scope") or "").strip()
        raw_instance_id = str(item.get("instance_id") or "").strip()
        instance_id = None if scope == "all_active_instances" else raw_instance_id
        file = _header(item.get("file"))
        tab = _header(item.get("tab"))
        employee_id_column = _header(item.get("employee_id_column"))
        termination_date_column = _header(item.get("termination_date_column"))
        employee_id_tag = _header(item.get("employee_id_tag") or "EmployeeId")
        account_type_tag = _header(item.get("account_type_tag") or "AccountType")
        human_account_value = _header(item.get("human_account_value") or "human")
        service_account_value = _header(item.get("service_account_value") or "service")
        raw_sla_days = item.get("offboarding_sla_days", 0)
        valid_scope = scope in {"", "all_active_instances"}
        valid_instance = (
            scope == "all_active_instances" and not raw_instance_id
        ) or (
            not scope and bool(re.match(r"^\d{12}$", raw_instance_id))
        )
        if isinstance(raw_sla_days, bool) or not isinstance(raw_sla_days, int) or raw_sla_days < 0 or raw_sla_days > 366:
            raise SheetsError("personnel_iam_lifecycle_checks의 offboarding_sla_days는 0부터 366까지의 정수여야 합니다.")
        if (
            not valid_scope
            or not re.match(r"^[A-Z]{3}-[A-Z]-\d{2}$", control_key)
            or not valid_instance
            or not file
            or not tab
            or not employee_id_column
            or not termination_date_column
            or not employee_id_tag
            or not account_type_tag
            or not human_account_value
            or not service_account_value
            or human_account_value.casefold() == service_account_value.casefold()
        ):
            raise SheetsError(
                "personnel_iam_lifecycle_checks 항목의 control_key, file, tab, 사번·퇴사일 열 및 IAM 태그 설정이 올바르지 않습니다."
            )
        if file not in files:
            raise SheetsError(f"personnel_iam_lifecycle_checks의 파일 '{file}'이(가) targets files 설정에 없습니다.")
        personnel_checks.append(PersonnelIamLifecycleCheck(
            control_key,
            instance_id,
            file,
            tab,
            employee_id_column,
            termination_date_column,
            employee_id_tag,
            account_type_tag,
            human_account_value,
            service_account_value,
            raw_sla_days,
        ))
    supporting_documents: list[GlobalSupportingDocument] = []
    raw_supporting_documents = payload.get("global_supporting_documents", [])
    if not isinstance(raw_supporting_documents, list):
        raise SheetsError("global_supporting_documents 형식이 올바르지 않습니다.")
    for item in raw_supporting_documents:
        if not isinstance(item, dict):
            raise SheetsError("global_supporting_documents 항목 형식이 올바르지 않습니다.")
        file = _header(item.get("file"))
        raw_control_keys = item.get("control_keys")
        if not isinstance(raw_control_keys, list):
            raise SheetsError("global_supporting_documents 항목의 control_keys 형식이 올바르지 않습니다.")
        control_keys = tuple(sorted({_header(value).upper() for value in raw_control_keys if _header(value)}))
        if not file or not control_keys or any(not re.match(r"^[A-Z]{3}-[A-Z]-\d{2}$", key) for key in control_keys):
            raise SheetsError("global_supporting_documents 항목의 file, control_keys 값이 올바르지 않습니다.")
        if file not in files:
            raise SheetsError(f"global_supporting_documents의 파일 '{file}'이(가) targets files 설정에 없습니다.")
        supporting_documents.append(GlobalSupportingDocument(file, control_keys))
    raw_tvm_checks = payload.get("tvm_checks", [])
    if not isinstance(raw_tvm_checks, list) or any(not isinstance(item, dict) for item in raw_tvm_checks):
        raise SheetsError("tvm_checks 형식이 올바르지 않습니다.")
    rule_checks: list[LedgerRuleCheck] = []
    raw_rule_checks = payload.get("ledger_rule_checks", [])
    if not isinstance(raw_rule_checks, list):
        raise SheetsError("ledger_rule_checks 형식이 올바르지 않습니다.")
    seen_rule_ids: set[str] = set()
    for item in raw_rule_checks:
        if not isinstance(item, dict):
            raise SheetsError("ledger_rule_checks 항목 형식이 올바르지 않습니다.")
        rule_check = _ledger_rule_check(item, files)
        if rule_check.rule_id in seen_rule_ids:
            raise SheetsError(f"ledger_rule_checks의 규칙 ID '{rule_check.rule_id}'가 중복됐습니다.")
        seen_rule_ids.add(rule_check.rule_id)
        rule_checks.append(rule_check)
    return Targets(
        files=files,
        rules_file=str(rules.get("file") or ""),
        rules_tab=str(rules.get("tab") or "sheet_rules"),
        links_tab=str(rules.get("links_tab") or "control_links"),
        instances={_header(key): str(value or "") for key, value in raw_instances.items()},
        aliases={_header(key): _header(value) for key, value in raw_aliases.items()},
        document_presence_checks=tuple(checks),
        ledger_due_date_checks=tuple(due_checks),
        personnel_iam_lifecycle_checks=tuple(personnel_checks),
        global_supporting_documents=tuple(supporting_documents),
        tvm_checks=tuple(raw_tvm_checks),
        ledger_rule_checks=tuple(rule_checks),
    )


# ---------------------------------------------------------------------------
# 규칙 (증적목록 스프레드시트 · sheet_rules 탭의 한 줄 = 규칙 하나)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SheetRule:
    number: str
    priority: str
    control_key: str
    instance: str
    file: str
    tab: str
    kind: str
    columns: tuple[str, ...]
    value: str
    condition: str
    scope: str
    description: str
    mode: str = "automated_collection"  # sheet_rules '검증 방식': 자동 → automated, 하이브리드 → hybrid

    @property
    def key(self) -> str:
        return f"R{self.number}" if self.number else f"{self.control_key}:{self.kind}"


def _cell_text(row: Mapping[str, Cell], name: str) -> str:
    return row.get(name, EMPTY).text


def parse_rules(table: Table) -> list[SheetRule]:
    missing = table.missing(RULE_HEADERS)
    if missing:
        raise SheetsError(f"규칙 탭 '{table.tab}'에 머리글 {', '.join(missing)}이(가) 없습니다.")
    rules = []
    for _, row in table.rows:
        control_key = _cell_text(row, "통제 코드").upper()
        if not re.match(r"^[A-Z]{3}-[A-Z]-\d{2}$", control_key):
            continue
        rules.append(SheetRule(
            number=_cell_text(row, "번호"),
            priority=_cell_text(row, "우선"),
            control_key=control_key,
            instance=_cell_text(row, "인스턴스"),
            file=_cell_text(row, "파일"),
            tab=_cell_text(row, "탭 / 표"),
            kind=_cell_text(row, "규칙 종류"),
            columns=tuple(_header(part) for part in _cell_text(row, "검사 열").split(",") if part.strip()),
            value=_cell_text(row, "값 / 비교 대상"),
            condition=_cell_text(row, "조건"),
            scope=_cell_text(row, "검사 범위") or "전체",
            description=_cell_text(row, "Fail이 되는 경우"),
            mode="hybrid_collection" if _cell_text(row, "검증 방식").startswith("하이브리드") else "automated_collection",
        ))
    return rules


@dataclass(frozen=True)
class ManifestIssue:
    """One non-sensitive validation error in a rules manifest."""

    code: str
    message: str
    rule_number: str | None = None

    def as_dict(self) -> dict[str, str | None]:
        return {"code": self.code, "message": self.message, "rule_number": self.rule_number}


@dataclass(frozen=True)
class RuleManifest:
    """Parsed v2 rules and their declared expected judgments, without I/O."""

    rules: tuple[SheetRule, ...]
    expected_judgments: tuple[tuple[str, str], ...]
    issues: tuple[ManifestIssue, ...]

    @property
    def valid(self) -> bool:
        return not self.issues

    def as_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "rule_count": len(self.rules),
            "expected_judgments": [{"rule_key": key, "judgment": judgment} for key, judgment in self.expected_judgments],
            "issues": [issue.as_dict() for issue in self.issues],
        }


def _expected_judgment(value: str) -> str | None:
    normalized = _header(value).casefold()
    if normalized.startswith("fail"):
        return "failed"
    if normalized.startswith("pass"):
        return "passed"
    return None


def _rule_number_sort_key(number: str) -> tuple[int, int | str]:
    return (0, int(number)) if number.isdecimal() else (1, number)


def validate_v2_rule_manifest(table: Table, *, expected_count: int = CHIBBO_RULE_COUNT,
                              expected_failed_numbers: Sequence[str] = (),
                              expected_failed_control_keys: Sequence[str] = ()) -> RuleManifest:
    """Parse and validate a v2 rule manifest without reading sources or storing evidence."""

    missing = table.missing(V2_RULE_HEADERS)
    if missing:
        return RuleManifest((), (), (ManifestIssue(
            "missing_headers", f"규칙 탭 '{table.tab}'에 머리글 {', '.join(missing)}이(가) 없습니다."
        ),))

    rule_rows = list(table.rows)
    rules = tuple(parse_rules(table))
    issues: list[ManifestIssue] = []
    if len(rule_rows) != expected_count:
        issues.append(ManifestIssue("rule_count", f"규칙 수가 {expected_count}개여야 하지만 {len(rule_rows)}개입니다."))
    for _, row in rule_rows:
        control_key = _cell_text(row, "통제 코드").upper()
        if not re.match(r"^[A-Z]{3}-[A-Z]-\d{2}$", control_key):
            issues.append(ManifestIssue(
                "invalid_control_key",
                "규칙 행의 통제 코드 형식이 올바르지 않습니다.",
            ))

    numbers = [rule.number.strip() for rule in rules]
    expected_numbers = {str(number) for number in range(1, expected_count + 1)}
    valid_numbers = {
        number for number in numbers
        if number.isdecimal() and int(number) > 0 and str(int(number)) == number
    }
    for number in sorted(set(numbers) - valid_numbers, key=_rule_number_sort_key):
        issues.append(ManifestIssue("invalid_rule_number", "규칙 행의 번호는 양의 정수여야 합니다."))
    for number in sorted({number for number in valid_numbers if numbers.count(number) > 1}, key=_rule_number_sort_key):
        issues.append(ManifestIssue("duplicate_rule_number", f"규칙 번호 '{number}'이(가) 중복되었습니다.", number))
    for number in sorted(expected_numbers - valid_numbers, key=_rule_number_sort_key):
        issues.append(ManifestIssue("missing_rule_number", f"규칙 번호 '{number}'이(가) 없습니다.", number))
    for number in sorted(valid_numbers - expected_numbers, key=_rule_number_sort_key):
        issues.append(ManifestIssue("unexpected_rule_number", f"규칙 번호 '{number}'은(는) 범위를 벗어납니다.", number))

    judgments: list[tuple[str, str]] = []
    failed_numbers: set[str] = set()
    failed_controls: set[str] = set()
    valid_rule_rows = [row for _, row in rule_rows if re.match(r"^[A-Z]{3}-[A-Z]-\d{2}$", _cell_text(row, "통제 코드").upper())]
    for rule, row in zip(rules, valid_rule_rows):
        judgment = _expected_judgment(_cell_text(row, EXPECTED_RESULT_HEADER))
        if judgment is None:
            issues.append(ManifestIssue(
                "invalid_expected_judgment",
                f"규칙 행의 '{EXPECTED_RESULT_HEADER}' 값은 Pass 또는 Fail이어야 합니다.",
            ))
            continue
        if rule.number not in valid_numbers:
            continue
        judgments.append((rule.key, judgment))
        if judgment == "failed":
            failed_numbers.add(rule.number)
            failed_controls.add(rule.control_key)

    required_failures = {str(number) for number in expected_failed_numbers}
    required_controls = {control.upper() for control in expected_failed_control_keys}
    if required_failures and failed_numbers != required_failures:
        issues.append(ManifestIssue("unexpected_failed_rules", "Fail 규칙 번호 집합이 기대값과 다릅니다."))
    if required_controls and failed_controls != required_controls:
        issues.append(ManifestIssue("unexpected_failed_controls", "Fail 통제 코드 집합이 기대값과 다릅니다."))
    return RuleManifest(rules, tuple(judgments), tuple(issues))


CONDITION = re.compile(r"^(.+?)\s+(!=|=|!포함|포함)\s+(.+)$")


def parse_condition(text: str) -> list[tuple[str, str, list[str]]]:
    parts = []
    for raw in (part.strip() for part in text.split(";")):
        if not raw:
            continue
        match = CONDITION.match(raw)
        if not match:
            raise SheetsError(f"조건 '{raw}'의 형식이 올바르지 않습니다 (예: 열 = 값).")
        column, op, values = match.groups()
        parts.append((_header(column), op, [value.strip() for value in values.split("|")]))
    return parts


def _matches(row: Mapping[str, Cell], conditions: list[tuple[str, str, list[str]]]) -> bool:
    for column, op, values in conditions:
        text = _cell_text(row, column)
        if op in ("=", "!="):
            hit = any(text == "" if value == "(공란)" else text == value for value in values)
            if (op == "=") != hit:
                return False
        else:
            hit = any(value in text for value in values)
            if (op == "포함") != hit:
                return False
    return True


def _target_date(text: str, today: date) -> date | None:
    match = re.match(r"^오늘\s*(?:([+-])\s*(\d+))?$", text.strip())
    if not match:
        return None
    days = int(match.group(2) or 0)
    return today - timedelta(days=days) if match.group(1) == "-" else today + timedelta(days=days)


def rule_columns(rule: SheetRule) -> list[str]:
    names = list(rule.columns)
    if rule.kind == "비교":
        names += re.findall(r"\[(.+?)\]", rule.value)
    if rule.kind == "두열같음" and rule.value:
        names.append(_header(rule.value))
    names += [column for column, _, _ in parse_condition(rule.condition)]
    return list(dict.fromkeys(names))


# ---------------------------------------------------------------------------
# 판정
# ---------------------------------------------------------------------------

Violation = tuple[int | None, str]
Lookup = Callable[[str, str], Table]
COMPARE = {"<": lambda a, b: a < b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, ">=": lambda a, b: a >= b}


def _violations(rule: SheetRule, table: Table, today: date, lookup: Lookup | None) -> tuple[list[Violation], int]:
    if rule.kind not in RULE_KINDS:
        raise SheetsError(f"알 수 없는 규칙 종류 '{rule.kind}'입니다.")
    if rule.kind not in ("행없음",) and not rule.columns:
        raise SheetsError("검사 열이 비어 있습니다.")
    missing = table.missing(rule_columns(rule))
    if missing:
        raise SheetsError(f"'{table.tab}'에서 머리글 {', '.join(repr(name) for name in missing)}을(를) 찾지 못했습니다.")
    conditions = parse_condition(rule.condition)
    rows = [(number, row) for number, row in table.rows if _matches(row, conditions)]
    if rule.scope == "마지막 행":
        rows = rows[-1:]
    elif rule.scope not in ("", "전체"):
        raise SheetsError(f"검사 범위는 '전체' 또는 '마지막 행'이어야 합니다 ({rule.scope}).")
    first = rule.columns[0] if rule.columns else ""
    values = [value.strip() for value in rule.value.split("|") if value.strip()]
    found: list[Violation] = []

    if rule.kind == "필수칸":
        for number, row in rows:
            blank = [name for name in rule.columns if not _cell_text(row, name)]
            if blank:
                found.append((number, f"{'·'.join(blank)} 공란"))
    elif rule.kind in ("값", "값아님", "값포함"):
        if not values:
            raise SheetsError("값 / 비교 대상이 비어 있습니다.")
        for number, row in rows:
            text = _cell_text(row, first)
            hit = any(value in text for value in values) if rule.kind == "값포함" else text in values
            if hit != (rule.kind == "값아님"):
                found.append((number, f"{first} '{text or '공란'}'"))
    elif rule.kind == "비교":
        match = re.match(r"^(<=|>=|<|>)\s*(.+)$", rule.value.strip())
        if not match:
            raise SheetsError(f"비교 대상 '{rule.value}'의 형식이 올바르지 않습니다 (예: < 오늘-365, > [요청일]).")
        op, target = match.groups()
        column = re.match(r"^\[(.+)\]$", target.strip())
        fixed = None if column else _target_date(target, today)
        if not column and fixed is None:
            raise SheetsError(f"비교 대상 '{target}'은(는) '오늘', '오늘-N', '[열 이름]' 중 하나여야 합니다.")
        for number, row in rows:
            left = as_date(row.get(first, EMPTY))
            right = as_date(row.get(_header(column.group(1)), EMPTY)) if column else fixed
            if left is None or right is None:
                continue  # 날짜가 아닌 값(예: 상시)과 빈 칸은 건너뛴다
            if COMPARE[op](left, right):
                found.append((number, f"{first} {left.isoformat()} {op} {right.isoformat() if column else target.strip()}"))
    elif rule.kind == "최근갱신":
        try:
            limit = int(rule.value)
        except ValueError as error:
            raise SheetsError("최근갱신의 값은 일 수(숫자)여야 합니다.") from error
        dates = [parsed for _, row in rows if (parsed := as_date(row.get(first, EMPTY))) is not None]
        if not dates:
            found.append((None, f"{first}에 날짜가 없음"))
        elif max(dates) < today - timedelta(days=limit):
            latest = max(dates)
            found.append((None, f"가장 최근 {first} {latest.isoformat()} ({(today - latest).days}일 경과, 기준 {limit}일)"))
    elif rule.kind == "행없음":
        if not rows:
            found.append((None, "조건에 맞는 기록이 없음"))
    elif rule.kind == "두열같음":
        other = _header(rule.value)
        for number, row in rows:
            left, right = _cell_text(row, first), _cell_text(row, other)
            if left and right.startswith(left):
                found.append((number, f"{first}·{other} 모두 '{left}'"))
    elif rule.kind == "행에값필요":
        if not values:
            raise SheetsError("값 / 비교 대상이 비어 있습니다.")
        for number, row in rows:
            if not any(value in _cell_text(row, name) for name in rule.columns for value in values):
                found.append((number, f"'{_cell_text(row, table.headers[0])}'에 {'/'.join(values)} 없음"))
    elif rule.kind == "다른탭대조":
        parts = [part.strip() for part in rule.value.split("/")]
        if len(parts) != 3 or lookup is None:
            raise SheetsError("다른탭대조의 값은 '파일/탭/열' 형식이어야 합니다.")
        other_table = lookup(parts[0], parts[1])
        other_column = _header(parts[2])
        if other_table.missing([other_column]):
            raise SheetsError(f"'{parts[1]}'에서 머리글 '{other_column}'을(를) 찾지 못했습니다.")
        known = {_cell_text(row, other_column) for _, row in other_table.rows}
        for number, row in rows:
            text = _cell_text(row, first)
            if text and text not in known:
                found.append((number, f"{first} '{text}'이(가) {parts[1]}에 없음"))
    return found, len(rows)


def observation(target: str, reference: str, judgment: str, summary: str, *, source: str = SOURCE,
                **extra: str) -> dict[str, str]:
    item = {
        "source": source,
        "target": target,
        "reference": reference,
        "observed_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "judgment": judgment,
        "summary": summary,
    }
    item.update({key: value for key, value in extra.items() if value})
    return item


def evaluate_rule(rule: SheetRule, table: Table, today: date, lookup: Lookup | None = None) -> list[dict[str, str]]:
    """규칙 하나를 판정한다. 위반 행마다 failed 1건, 위반이 없으면 passed 1건."""

    label = f"[규칙 {rule.number}]" if rule.number else f"[{rule.kind}]"
    tab_target = f"{table.title} · {table.tab}"
    try:
        found, checked = _violations(rule, table, today, lookup)
    except SheetsError as error:
        return [observation(tab_target, table.link(None), "inconclusive", f"{label} {error}", kind="sheet_rule", finding_id=rule.key)]
    if not found:
        detail = f" — {rule.description}" if rule.description else ""
        return [observation(tab_target, table.link(None), "passed", f"{label} {checked}행 검사, 위반 0건{detail}", kind="sheet_rule", finding_id=rule.key)]
    return [
        observation(
            f"{tab_target} · {number}행" if number else tab_target,
            table.link(number),
            "failed",
            f"{label} {f'{number}행: ' if number else ''}{reason}" + (f" ({rule.description})" if rule.description else ""),
            kind="sheet_rule_violation",
            finding_id=f"{rule.key}:{number}" if number else rule.key,
        )
        for number, reason in found
    ]


# ---------------------------------------------------------------------------
# 읽기 (구글 드라이브 / 로컬 폴더)
# ---------------------------------------------------------------------------


@dataclass
class DocumentRef:
    """증적으로 보관할 파일 한 개. fetch()는 내용이 바뀌었을 때만 부른다."""

    key: str
    filename: str
    media_type: str
    fingerprint: str  # 내용이 같으면 같은 값 (sha256)
    link: str
    fetch: Callable[[], bytes] = field(repr=False)


@dataclass(frozen=True)
class FilePresence:
    """The metadata needed to attest an active Drive evidence file exists.

    This intentionally does not fetch or parse document bytes: GOV-C-02 only
    asserts the configured policy file is present, irrespective of its native
    Drive MIME type.
    """

    key: str
    filename: str
    media_type: str
    link: str


class Source:
    def table(self, file: str, tab: str) -> Table:
        raise NotImplementedError

    def document(self, file: str) -> DocumentRef:
        raise NotImplementedError

    def presence(self, file: str) -> FilePresence:
        raise NotImplementedError


_CACHE: dict[tuple[str, ...], tuple[float, Any]] = {}


def _cached(key: tuple[str, ...], load: Callable[[], Any]) -> Any:
    now = time.monotonic()
    hit = _CACHE.get(key)
    if hit and hit[0] > now:
        return hit[1]
    value = load()
    _CACHE[key] = (now + CACHE_SECONDS, value)
    return value


def clear_cache() -> None:
    _CACHE.clear()


def _a1_range(tab: str) -> str:
    return "'" + tab.replace("'", "''") + "'"


class GoogleDriveSource(Source):
    """Sheets API v4 + Drive API v3를 AWS WIF의 단기 토큰으로 읽는다."""

    def __init__(self, targets: Targets, settings: Mapping[str, str] | None = None):
        self.targets = targets
        self.settings = runtime_settings.values(settings)
        self._identity_environment = self.settings
        self._token: tuple[str, float] | None = None

    # -- 인증 --------------------------------------------------------------
    def _access_token(self) -> str:
        if self._token and self._token[1] - 60 > time.time():
            return self._token[0]
        try:
            token, expires_at = google_identity.access_token(SCOPES, environment=self._identity_environment)
        except google_identity.GoogleIdentityError as error:
            raise SheetsError(str(error)) from None
        self._token = (token, expires_at)
        return token

    # -- HTTP --------------------------------------------------------------
    def _request(self, url: str, *, data: bytes | None = None, headers: Mapping[str, str] | None = None) -> bytes:
        request = Request(url, data=data, headers=dict(headers or {}), method="POST" if data is not None else "GET")
        try:
            with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                payload = response.read(MAX_BYTES + 1)
                if len(payload) > MAX_BYTES:
                    raise SheetsError(f"Google Drive 파일이 허용 크기({MAX_BYTES} bytes)를 초과했습니다.")
                return payload
        except HTTPError as error:
            hint = {403: "WIF가 impersonate한 서비스 계정에 폴더가 '뷰어'로 공유됐는지 확인하세요.", 404: "파일 ID 또는 폴더 범위를 확인하세요.",
                    400: "파일 ID와 요청 형식을 확인하세요."}.get(error.code, "")
            raise SheetsError(f"Google API가 HTTP {error.code}을(를) 반환했습니다. {hint}".strip()) from error
        except (URLError, TimeoutError, OSError) as error:
            raise SheetsError("Google API에 연결하지 못했습니다.") from error

    def _get(self, url: str, params: Sequence[tuple[str, str]] = ()) -> bytes:
        query = f"?{urlencode(params)}" if params else ""
        return self._request(f"{url}{query}", headers={"Authorization": f"Bearer {self._access_token()}"})

    def _json(self, url: str, params: Sequence[tuple[str, str]] = ()) -> Any:
        try:
            return json.loads(self._get(url, params))
        except json.JSONDecodeError as error:
            raise SheetsError("Google API 응답 형식이 올바르지 않습니다.") from error

    def _drive_id(self, file: str) -> tuple[FileTarget, str]:
        target = self.targets.file(file)
        if not target.drive_id:
            raise SheetsError(f"'{target.key}'의 드라이브 ID가 설정되지 않았습니다.")
        return target, quote(target.drive_id, safe="")

    def _drive_meta(self, file: str, *, enforce_download_size: bool = True) -> Mapping[str, Any]:
        target, quoted = self._drive_id(file)

        def load() -> Mapping[str, Any]:
            meta = self._json(
                f"{DRIVE_API}/{quoted}",
                [("fields", "id,name,mimeType,size,trashed"), ("supportsAllDrives", "true")],
            )
            if (
                not isinstance(meta, dict)
                or meta.get("id") != target.drive_id
                or not isinstance(meta.get("name"), str) or not meta["name"].strip()
                or not isinstance(meta.get("mimeType"), str) or not meta["mimeType"].strip()
                or not isinstance(meta.get("trashed"), bool)
            ):
                raise SheetsError("Google Drive 파일 메타데이터 형식이 올바르지 않습니다.")
            return meta

        meta = _cached(("drive-meta", target.drive_id), load)
        if enforce_download_size:
            size = meta.get("size")
            try:
                if size is not None and int(size) > MAX_BYTES:
                    raise SheetsError(f"Google Drive 파일이 허용 크기({MAX_BYTES} bytes)를 초과했습니다.")
            except (TypeError, ValueError) as error:
                raise SheetsError("Google Drive 파일 크기 메타데이터 형식이 올바르지 않습니다.") from error
        return meta

    @staticmethod
    def _drive_query_literal(value: str) -> str:
        """Escape a literal for the Google Drive v3 ``q`` parameter."""

        return value.replace("\\", "\\\\").replace("'", "\\'")

    def _presence_meta(self, file: str) -> Mapping[str, Any]:
        """Find the newest active exact-name file within its configured folder.

        Uploading a replacement through the Drive UI creates a new ID.  A
        folder target is intentionally bound to the evidence folder and exact
        filename instead of a stale previous upload ID.  The direct-ID lookup
        remains the safe legacy path for targets without a folder.
        """

        target = self.targets.file(file)
        if not target.drive_folder_id:
            return self._drive_meta(file, enforce_download_size=False)

        folder = quote(target.drive_folder_id, safe="")
        query = " and ".join((
            f"name = '{self._drive_query_literal(target.local_file)}'",
            "trashed = false",
            f"'{self._drive_query_literal(target.drive_folder_id)}' in parents",
        ))

        def load() -> Mapping[str, Any]:
            payload = self._json(
                DRIVE_API,
                (
                    ("q", query),
                    ("orderBy", "modifiedTime desc"),
                    ("pageSize", "100"),
                    ("fields", "files(id,name,mimeType,trashed,modifiedTime,parents)"),
                    ("supportsAllDrives", "true"),
                    ("includeItemsFromAllDrives", "true"),
                ),
            )
            candidates = payload.get("files") if isinstance(payload, dict) else None
            if not isinstance(candidates, list):
                raise SheetsError("Google Drive 파일 검색 응답 형식이 올바르지 않습니다.")
            if not candidates:
                raise DocumentMissingError(f"증적 폴더에서 필수 파일명 '{target.local_file}'을(를) 찾지 못했습니다.")
            validated: list[tuple[datetime, Mapping[str, Any]]] = []
            for item in candidates:
                if (
                    not isinstance(item, dict)
                    or not isinstance(item.get("id"), str) or not item["id"].strip()
                    or item.get("name") != target.local_file
                    or not isinstance(item.get("mimeType"), str) or not item["mimeType"].strip()
                    or item.get("trashed") is not False
                    or not isinstance(item.get("modifiedTime"), str) or not item["modifiedTime"].strip()
                    or not isinstance(item.get("parents"), list)
                    or target.drive_folder_id not in item["parents"]
                ):
                    raise SheetsError("Google Drive 파일 검색 응답 형식이 올바르지 않습니다.")
                try:
                    modified = datetime.fromisoformat(item["modifiedTime"].replace("Z", "+00:00"))
                except (TypeError, ValueError) as error:
                    raise SheetsError("Google Drive 파일 수정 시간 형식이 올바르지 않습니다.") from error
                if modified.tzinfo is None:
                    raise SheetsError("Google Drive 파일 수정 시간 형식이 올바르지 않습니다.")
                validated.append((modified, item))
            newest = max(modified for modified, _ in validated)
            matches = [item for modified, item in validated if modified == newest]
            if len(matches) != 1:
                raise SheetsError(f"증적 폴더에 '{target.local_file}' 이름과 최신 수정 시간이 같은 파일이 여러 개여서 선택할 수 없습니다.")
            return matches[0]

        return _cached(("drive-presence", folder, target.local_file), load)

    # -- 시트 --------------------------------------------------------------
    def _sheet_meta(self, target: FileTarget) -> tuple[str, dict[str, int]]:
        quoted = quote(target.drive_id, safe="")

        def load() -> tuple[str, dict[str, int]]:
            meta = self._json(f"{SHEETS_API}/{quoted}", [("fields", "properties.title,sheets.properties(sheetId,title)")])
            gids = {item["properties"]["title"]: item["properties"]["sheetId"] for item in meta.get("sheets", []) if "properties" in item}
            return meta.get("properties", {}).get("title") or target.key, gids

        return _cached(("meta", target.drive_id), load)

    def _sheet_values(self, target: FileTarget, tabs: Sequence[str]) -> list[tuple[list[list[Any]], list[list[Any]]]]:
        quoted = quote(target.drive_id, safe="")
        ranges = [("ranges", _a1_range(tab)) for tab in tabs]
        formatted = self._json(f"{SHEETS_API}/{quoted}/values:batchGet", ranges + [("valueRenderOption", "FORMATTED_VALUE")])
        raw = self._json(f"{SHEETS_API}/{quoted}/values:batchGet", ranges + [("valueRenderOption", "UNFORMATTED_VALUE"), ("dateTimeRenderOption", "SERIAL_NUMBER")])
        texts, raws = formatted.get("valueRanges", []), raw.get("valueRanges", [])
        return [((texts[i] if i < len(texts) else {}).get("values", []), (raws[i] if i < len(raws) else {}).get("values", [])) for i in range(len(tabs))]

    def table(self, file: str, tab: str) -> Table:
        target, meta = self._resolve(file)
        quoted = quote(target.drive_id, safe="")
        mime_type = meta["mimeType"]
        if mime_type == PDF_MIME:
            # Decided from metadata alone: a PDF is never downloaded for a rule.
            raise pdf_table_error(target.key)
        if mime_type in DOCX_MIMES or mime_type == XLSX_MIME:
            data = self._document_bytes(target, quoted)
            view = f"https://drive.google.com/file/d/{target.drive_id}/view"
            return document_table(data, mime_type, target.key, tab, lambda row: view)
        if mime_type != GOOGLE_SHEETS_MIME:
            raise SheetsError(f"'{target.key}'의 Drive MIME type '{mime_type}'은(는) 지원하지 않습니다.")

        def load() -> Table:
            title, gids = self._sheet_meta(target)
            if tab not in gids:
                raise SheetsError(f"'{title}'에서 탭 '{tab}'을(를) 찾지 못했습니다.")
            texts, raws = self._sheet_values(target, [tab])[0]
            base = f"https://docs.google.com/spreadsheets/d/{target.drive_id}/edit#gid={gids[tab]}"
            return build_table(target.key, tab, texts, raws, lambda row: base if row is None else f"{base}&range=A{row}")

        return _cached(("table", target.drive_id, tab), load)

    # -- 문서 --------------------------------------------------------------
    def _document_bytes(self, target: FileTarget, quoted: str) -> bytes:
        return _cached(("doc", target.drive_id), lambda: self._get(f"{DRIVE_API}/{quoted}", [("alt", "media"), ("supportsAllDrives", "true")]))

    def _resolve(self, file: str) -> tuple[FileTarget, Mapping[str, Any]]:
        """Resolve the exact Drive object that every read of ``file`` uses.

        A folder target follows a replacement upload by exact filename within
        its configured folder.  Presence judgments, ledger tables and evidence
        copies must all use that same resolved object, not the bootstrap
        ``drive_id``; otherwise a judgment could read one upload while the
        evidence version pins another.
        """

        target = self.targets.file(file)
        if not target.drive_folder_id:
            return target, self._drive_meta(file)
        meta = self._presence_meta(file)
        return FileTarget(target.key, str(meta["id"]), target.local_file), meta

    def document(self, file: str) -> DocumentRef:
        target, meta = self._resolve(file)
        quoted = quote(target.drive_id, safe="")
        mime_type = meta["mimeType"]
        if mime_type in DOCUMENT_MIME_EXTENSIONS:
            data = self._document_bytes(target, quoted)
            extension = DOCUMENT_MIME_EXTENSIONS[mime_type]
            filename = target.key if target.key.lower().endswith(extension) else f"{file_stem(target.key)}{extension}"
            return DocumentRef(target.key, filename, mime_type, hashlib.sha256(data).hexdigest(),
                               f"https://drive.google.com/file/d/{target.drive_id}/view", lambda: data)
        if mime_type != GOOGLE_SHEETS_MIME:
            raise SheetsError(f"'{target.key}'의 Drive MIME type '{mime_type}'은(는) 증적으로 지원하지 않습니다.")
        title, gids = self._sheet_meta(target)
        tabs = list(gids)
        values = self._sheet_values(target, tabs)
        fingerprint = hashlib.sha256(json.dumps([[tab, text] for tab, (text, _) in zip(tabs, values)], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        export = lambda: self._get(f"{DRIVE_API}/{quoted}/export", [("mimeType", XLSX_MIME)])
        return DocumentRef(target.key, f"{target.key}.xlsx", XLSX_MIME, fingerprint,
                           f"https://docs.google.com/spreadsheets/d/{target.drive_id}/edit", export)

    def presence(self, file: str) -> FilePresence:
        target = self.targets.file(file)
        meta = self._presence_meta(file)
        if meta["trashed"]:
            raise DocumentMissingError(f"'{target.key}' 파일이 휴지통에 있습니다.")
        if meta["name"] != target.local_file:
            raise DocumentMissingError(f"필수 파일명 '{target.local_file}'과(와) Drive 파일명이 일치하지 않습니다.")
        return FilePresence(
            target.key,
            meta["name"],
            meta["mimeType"],
            f"https://drive.google.com/file/d/{meta['id']}/view",
        )


class LocalSource(Source):
    """로컬 시험용: 증적 폴더의 xlsx·docx·pdf를 그대로 읽는다."""

    def __init__(self, directory: str | Path, targets: Targets):
        self.directory, self.targets = Path(directory), targets

    def _path(self, file: str) -> tuple[FileTarget, Path]:
        target = self.targets.file(file)
        path = self.directory / target.local_file
        if not path.is_file():
            raise SheetsError(f"'{target.local_file}' 파일을 찾지 못했습니다.")
        return target, path

    def table(self, file: str, tab: str) -> Table:
        target, path = self._path(file)
        media_type = target.local_media_type
        if media_type == PDF_MIME:
            raise pdf_table_error(target.local_file)
        if media_type == XLSX_MIME:
            link: Callable[[int | None], str] = (
                lambda row: f"{target.local_file} · {tab}" + ("" if row is None else f"!A{row}")
            )
        else:
            link = lambda row: target.local_file
        return document_table(path.read_bytes(), media_type, target.key, tab, link)

    def document(self, file: str) -> DocumentRef:
        target, path = self._path(file)
        data = path.read_bytes()
        media = target.local_media_type
        return DocumentRef(target.key, path.name, media, hashlib.sha256(data).hexdigest(), path.name, lambda: data)

    def presence(self, file: str) -> FilePresence:
        target, path = self._path(file)
        media = target.local_media_type
        return FilePresence(target.key, path.name, media, path.name)


# ---------------------------------------------------------------------------
# 수집 API (GRC에서 부르는 함수)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DocumentLink:
    file: str
    instance_id: str | None
    control_keys: tuple[str, ...]
    role: str
    scope: str = "instance"


def default_source(targets: Targets, settings: Mapping[str, str] | None = None) -> Source:
    """구글 드라이브. 로컬 개발에서는 GOOGLE_SHEETS_LOCAL_DIR(증적 폴더)를 대신 읽는다."""

    values = runtime_settings.values(settings)
    local_dir = values.get("GOOGLE_SHEETS_LOCAL_DIR", "").strip()
    if local_dir:
        # 로컬 시험은 S3 내보내기도 같은 폴더의 local_file로 읽는다.
        return LocalSource(local_dir, targets)
    drive = GoogleDriveSource(targets, values)
    if not any(target.s3_prefix for target in targets.files.values()):
        return drive
    from gapzero.verification.connectors import s3_exports

    return s3_exports.RoutedSource(drive, s3_exports.S3ExportSource(targets, values), targets)


def load_rules(source: Source, targets: Targets) -> list[SheetRule]:
    if not targets.rules_file:
        raise SheetsError("규칙 스프레드시트(rules.file)가 설정되지 않았습니다.")
    return parse_rules(source.table(targets.rules_file, targets.rules_tab))


def configured_targets(settings: Mapping[str, str] | None = None, source: Source | None = None) -> set[tuple[str, str]]:
    """Explicitly scoped Drive-ledger checks, never legacy ``sheet_rules``.

    The workbook remains available for a human's reference, but GRC's current
    controls and these explicit checks are the source of truth.
    """

    del source
    targets = load_targets(settings)
    configured_instances = targets.configured_instance_ids()
    pairs = {
        (check.control_key, check.instance_id)
        for check in (*targets.ledger_due_date_checks, *targets.personnel_iam_lifecycle_checks)
        if check.instance_id is not None and check.instance_id in configured_instances
    }
    # Reviewed rules name their instances explicitly (12-digit GRC IDs).
    return pairs | {
        (check.control_key, instance)
        for check in targets.ledger_rule_checks
        for instance in (check.instance_ids or ())
    }


def document_presence_targets(settings: Mapping[str, str] | None = None) -> set[tuple[str, str]]:
    """Explicitly scoped Drive-presence controls, independent of sheet rules."""

    targets = load_targets(settings)
    return {
        (check.control_key, check.instance_id)
        for check in targets.document_presence_checks
        if check.instance_id is not None
    }


def all_active_instance_document_presence_controls(settings: Mapping[str, str] | None = None) -> set[str]:
    """Control keys whose one Drive document applies to each active instance.

    Instance eligibility stays in the GRC database.  This function deliberately
    exposes no instance IDs, so the static targets file cannot broaden a
    supporting-evidence link to a future instance by accident.
    """

    targets = load_targets(settings)
    return {
        check.control_key
        for check in targets.document_presence_checks
        if check.applies_to_all_active_instances
    }


def all_active_instance_ledger_controls(settings: Mapping[str, str] | None = None) -> set[str]:
    """Control keys whose Drive ledger check applies to every active instance."""

    targets = load_targets(settings)
    return {
        check.control_key
        for check in (*targets.ledger_due_date_checks, *targets.ledger_rule_checks)
        if check.applies_to_all_active_instances
    }


def all_active_instance_personnel_iam_lifecycle_controls(settings: Mapping[str, str] | None = None) -> set[str]:
    """Control keys with an all-active personnel-to-IAM lifecycle check."""

    targets = load_targets(settings)
    return {
        check.control_key
        for check in targets.personnel_iam_lifecycle_checks
        if check.applies_to_all_active_instances
    }


def all_active_instance_collector_controls(settings: Mapping[str, str] | None = None) -> set[str]:
    """All Drive collector controls that dynamically fan out by active control."""

    return (
        all_active_instance_document_presence_controls(settings)
        | all_active_instance_ledger_controls(settings)
        | all_active_instance_personnel_iam_lifecycle_controls(settings)
    )


def personnel_iam_lifecycle_checks(control_key: str, instance_id: str,
                                   *, settings: Mapping[str, str] | None = None) -> tuple[PersonnelIamLifecycleCheck, ...]:
    """Return the explicit, instance-applicable personnel-to-IAM checks."""

    targets = load_targets(settings)
    return tuple(
        check for check in targets.personnel_iam_lifecycle_checks
        if check.applies_to(control_key, instance_id)
    )


def has_document_presence_target(control_key: str, instance_id: str,
                                 *, settings: Mapping[str, str] | None = None) -> bool:
    targets = load_targets(settings)
    return any(check.applies_to(control_key, instance_id) for check in targets.document_presence_checks)


def instance_collection_mode(control_key: str, instance_id: str, *, settings: Mapping[str, str] | None = None,
                             source: Source | None = None) -> str | None:
    """Return a mode only for explicitly configured Drive checks."""

    del source
    targets = load_targets(settings)
    if any(check.applies_to(control_key, instance_id) for check in targets.document_presence_checks):
        return "automated_collection"
    if any(check.applies_to(control_key, instance_id) for check in targets.ledger_due_date_checks):
        return "automated_collection"
    if any(check.applies_to(control_key, instance_id) for check in targets.personnel_iam_lifecycle_checks):
        # IAM-C-03's departure check is only its automated technical half.
        # Least privilege and separation-of-duties remain human-reviewed.
        return "hybrid_collection"
    rule_modes = {
        check.collection_mode for check in targets.ledger_rule_checks
        if check.applies_to(control_key, instance_id)
    }
    if rule_modes:
        return "hybrid_collection" if "hybrid_collection" in rule_modes else "automated_collection"
    return None


def run_rules(source: Source, rules: Sequence[SheetRule], *, today: date | None = None) -> dict[int, list[dict[str, Any]]]:
    """규칙 목록을 판정해 규칙 순서 → observations를 돌려준다."""

    day = today or datetime.now(KST).date()
    results: dict[int, list[dict[str, Any]]] = {}
    for index, rule in enumerate(rules):
        label = f"[규칙 {rule.number}]" if rule.number else f"[{rule.kind}]"
        try:
            table = source.table(rule.file, rule.tab)
        except SheetsError as error:
            results[index] = [observation(f"{rule.file} · {rule.tab}", rule.file or "-", "inconclusive", f"{label} {error}",
                                          kind="sheet_rule", finding_id=rule.key)]
            continue
        results[index] = normalize_observations(evaluate_rule(rule, table, day, source.table))
    return results


def collect_for_instance(control_key: str, instance_id: str, *, settings: Mapping[str, str] | None = None,
                         source: Source | None = None, today: date | None = None) -> list[dict[str, Any]]:
    """Collect explicit ledger due-date checks and reviewed ledger rules for one instance control."""

    try:
        targets = load_targets(settings)
    except SheetsError:
        return []
    checks = [
        check for check in targets.ledger_due_date_checks
        if check.applies_to(control_key, instance_id)
    ]
    rule_checks = [
        check for check in targets.ledger_rule_checks
        if check.applies_to(control_key, instance_id)
    ]
    if not checks and not rule_checks:
        return []
    active = source or default_source(targets, settings)
    day = today or datetime.now(KST).date()
    observations: list[dict[str, str]] = []
    for check in checks:
        label = f"{check.file} · {check.tab}"
        try:
            ledger = active.table(check.file, check.tab)
        except SheetsError as error:
            observations.append(observation(
                label, check.file, "inconclusive", f"반납일을 확인하지 못했습니다: {error}",
                source="Google Drive", kind="drive_ledger_due_date", finding_id=check.control_key,
            ))
            continue
        if missing := ledger.missing((check.date_column,)):
            observations.append(observation(
                label, ledger.link(None), "inconclusive", f"반납일 머리글 {', '.join(missing)}이(가) 없습니다.",
                source="Google Drive", kind="drive_ledger_due_date", finding_id=check.control_key,
            ))
            continue
        check_observations: list[dict[str, str]] = []
        for row_number, row in ledger.rows:
            cell = row[check.date_column]
            if not cell.text.strip() and (cell.value is None or (isinstance(cell.value, str) and not cell.value.strip())):
                continue
            due_date = as_date(cell)
            if due_date is None:
                check_observations.append(observation(
                    f"{label} · {row_number}행", ledger.link(row_number), "inconclusive",
                    f"{row_number}행의 반납일 형식을 해석하지 못했습니다.",
                    source="Google Drive", kind="drive_ledger_due_date", finding_id=f"{check.control_key}:{row_number}",
                ))
            elif due_date < day:
                check_observations.append(observation(
                    f"{label} · {row_number}행", ledger.link(row_number), "failed",
                    f"{row_number}행의 반납일 {due_date.isoformat()}이(가) 기준일 {day.isoformat()}보다 지났습니다.",
                    source="Google Drive", kind="drive_ledger_due_date", finding_id=f"{check.control_key}:{row_number}",
                ))
        if not check_observations:
            check_observations.append(observation(
                label, ledger.link(None), "passed", f"반납일이 기준일 {day.isoformat()}보다 지난 항목이 없습니다.",
                source="Google Drive", kind="drive_ledger_due_date", finding_id=check.control_key,
            ))
        observations.extend(check_observations)
    observations.extend(ledger_rule_observations(rule_checks, active, day))
    return normalize_observations(observations)


def ledger_rule_observations(checks: Sequence[LedgerRuleCheck], active: Source, day: date) -> list[dict[str, str]]:
    """Judge reviewed ledger rules: one failed row per violation, else one pass.

    A file, tab, header or table that cannot be read is inconclusive for that
    rule only; it never turns into a pass or blocks the other rules.
    """

    observations: list[dict[str, str]] = []
    for check in checks:
        label = f"{check.file} · {check.tab}"
        prefix = f"[{check.rule_id}] {check.description}"
        try:
            table = active.table(check.file, check.tab)
            found, checked = _violations(check.sheet_rule(), table, day, active.table)
        except SheetsError as error:
            observations.append(observation(
                label, check.file, "inconclusive", f"{prefix}: 원본을 읽거나 검사하지 못했습니다. {error}",
                source="Google Drive", kind="drive_ledger_rule", finding_id=check.rule_id,
            ))
            continue
        except Exception as error:  # noqa: BLE001 - isolate one malformed cell to its own rule
            # One malformed cell must not discard the control's other rules or
            # providers (Trivy, Entra) judged in the same Test Run.
            observations.append(observation(
                label, check.file, "inconclusive",
                f"{prefix}: 원본 값을 해석하지 못했습니다 ({type(error).__name__}).",
                source="Google Drive", kind="drive_ledger_rule", finding_id=check.rule_id,
            ))
            continue
        if not found:
            observations.append(observation(
                label, table.link(None), "passed", f"{prefix}: {checked}행 검사, 위반 0건",
                source="Google Drive", kind="drive_ledger_rule", finding_id=check.rule_id,
            ))
            continue
        for number, reason in found:
            observations.append(observation(
                f"{label} · {number}행" if number else label,
                table.link(number),
                "failed",
                f"{prefix}: {f'{number}행 ' if number else ''}{reason}",
                source="Google Drive",
                kind="drive_ledger_rule",
                finding_id=f"{check.rule_id}:{number}" if number else check.rule_id,
            ))
    return observations


def personnel_lifecycle_ledger(
    check: PersonnelIamLifecycleCheck,
    *,
    settings: Mapping[str, str] | None = None,
    source: Source | None = None,
) -> PersonnelLifecycleLedger:
    """Read a personnel tab without exposing its values in observations.

    A blank termination date means the person is still employed.  Any other
    unparseable date, blank employee ID, or duplicate employee ID makes the
    entire source inconclusive: the IAM join is no longer trustworthy.
    """

    targets = load_targets(settings)
    active = source or default_source(targets, settings)
    ledger = active.table(check.file, check.tab)
    required = (check.employee_id_column, check.termination_date_column)
    if missing := ledger.missing(required):
        raise SheetsError(f"personnel 머리글 {', '.join(missing)}이(가) 없습니다.")
    records: list[PersonnelLifecycleRecord] = []
    seen_employee_ids: set[str] = set()
    for row_number, row in ledger.rows:
        employee_id = row[check.employee_id_column].text.strip()
        if not employee_id:
            raise SheetsError(f"personnel {row_number}행의 사번이 비어 있습니다.")
        if employee_id in seen_employee_ids:
            raise SheetsError(f"personnel 사번이 중복되었습니다 ({row_number}행).")
        seen_employee_ids.add(employee_id)
        termination = row[check.termination_date_column]
        if not termination.text.strip() and (termination.value is None or (
            isinstance(termination.value, str) and not termination.value.strip()
        )):
            termination_date = None
        else:
            termination_date = as_date(termination)
            if termination_date is None:
                raise SheetsError(f"personnel {row_number}행의 퇴사일 형식을 해석하지 못했습니다.")
        records.append(PersonnelLifecycleRecord(employee_id, termination_date, row_number))
    return PersonnelLifecycleLedger(check, ledger.link(None), tuple(records))


@dataclass(frozen=True)
class IdentityBindingCheck:
    """Product-owned join of directory accounts to the personnel ledger.

    An active directory account is traceable when its employee ID is a
    personnel row, or when an approved, unexpired exception names it.  The
    configuration ships with the code (``identity_binding_checks`` in the
    bundled targets file) so a runtime override cannot silently drop it.
    """

    control_key: str
    personnel_file: str
    personnel_tab: str
    employee_id_column: str
    termination_date_column: str
    exception_file: str
    exception_tab: str
    exception_account_column: str
    exception_reason_column: str
    exception_approver_column: str
    exception_expiry_column: str


@dataclass(frozen=True)
class IdentityBindingLedger:
    """Validated personnel and exception rows, retained only during one collection."""

    check: IdentityBindingCheck
    personnel: Mapping[str, date | None]  # employee ID -> termination date (None while employed)
    exceptions: Mapping[str, date]  # case-folded account -> exception expiry date
    references: tuple[str, ...]


def _bundled_targets() -> Mapping[str, Any]:
    try:
        payload = json.loads(TARGETS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SheetsError("구글 시트 수집 설정(targets)을 읽지 못했습니다.") from error
    if not isinstance(payload, dict):
        raise SheetsError("구글 시트 수집 설정(targets)의 최상위 형식이 올바르지 않습니다.")
    return payload


def identity_binding_check(control_key: str) -> IdentityBindingCheck:
    """Return the bundled identity-binding configuration for one control."""

    items = _bundled_targets().get("identity_binding_checks", [])
    if not isinstance(items, list):
        raise SheetsError("identity_binding_checks 형식이 올바르지 않습니다.")
    names = tuple(IdentityBindingCheck.__dataclass_fields__)
    for item in items:
        if not isinstance(item, dict) or _header(item.get("control_key")) != control_key:
            continue
        values = {name: _header(item.get(name)) for name in names}
        if not all(values.values()):
            raise SheetsError("identity_binding_checks 항목의 파일·탭·열 설정이 비어 있습니다.")
        return IdentityBindingCheck(**values)
    raise SheetsError(f"{control_key}의 인사 대장 대조 설정(identity_binding_checks)이 없습니다.")


def _with_bundled_files(targets: Targets, keys: Sequence[str]) -> Targets:
    """Add product-owned file targets that a runtime override did not carry."""

    missing = [key for key in keys if key not in targets.files]
    if not missing:
        return targets
    bundled = _bundled_targets().get("files", {})
    files = dict(targets.files)
    for key in missing:
        value = bundled.get(key) if isinstance(bundled, dict) else None
        if not isinstance(value, dict):
            raise SheetsError(f"'{key}' 파일이 구글 시트 수집 설정(files)에 없습니다.")
        files[key] = FileTarget(
            key,
            str(value.get("drive_id") or "").strip(),
            str(value.get("local_file") or key),
            str(value.get("drive_folder_id") or "").strip(),
            str(value.get("s3_prefix") or "").strip(),
        )
    return replace(targets, files=files)


def identity_binding_ledger(
    check: IdentityBindingCheck,
    *,
    settings: Mapping[str, str] | None = None,
    source: Source | None = None,
) -> IdentityBindingLedger:
    """Read the personnel ledger and the account-exception ledger.

    Any blank or duplicate key, unparseable date, or exception without a
    reason and approver makes the whole join untrustworthy, so it raises and
    the caller reports the control as inconclusive.
    """

    targets = _with_bundled_files(load_targets(settings), (check.personnel_file, check.exception_file))
    active = source or default_source(targets, settings)

    people = active.table(check.personnel_file, check.personnel_tab)
    if missing := people.missing((check.employee_id_column, check.termination_date_column)):
        raise SheetsError(f"personnel 머리글 {', '.join(missing)}이(가) 없습니다.")
    personnel: dict[str, date | None] = {}
    for row_number, row in people.rows:
        employee_id = row[check.employee_id_column].text.strip()
        if not employee_id:
            raise SheetsError(f"personnel {row_number}행의 사번이 비어 있습니다.")
        if employee_id in personnel:
            raise SheetsError(f"personnel 사번이 중복되었습니다 ({row_number}행).")
        termination = row[check.termination_date_column]
        if not termination.text.strip() and (termination.value is None or (
            isinstance(termination.value, str) and not termination.value.strip()
        )):
            personnel[employee_id] = None
        else:
            termination_date = as_date(termination)
            if termination_date is None:
                raise SheetsError(f"personnel {row_number}행의 퇴사일 형식을 해석하지 못했습니다.")
            personnel[employee_id] = termination_date

    granted = active.table(check.exception_file, check.exception_tab)
    columns = (
        check.exception_account_column, check.exception_reason_column,
        check.exception_approver_column, check.exception_expiry_column,
    )
    if missing := granted.missing(columns):
        raise SheetsError(f"계정 예외 대장 머리글 {', '.join(missing)}이(가) 없습니다.")
    exceptions: dict[str, date] = {}
    for row_number, row in granted.rows:
        account = row[check.exception_account_column].text.strip().casefold()
        if not account:
            raise SheetsError(f"계정 예외 대장 {row_number}행의 계정이 비어 있습니다.")
        if account in exceptions:
            raise SheetsError(f"계정 예외 대장의 계정이 중복되었습니다 ({row_number}행).")
        if not row[check.exception_reason_column].text.strip() or not row[check.exception_approver_column].text.strip():
            raise SheetsError(f"계정 예외 대장 {row_number}행의 사유 또는 승인자가 비어 있습니다.")
        expiry = as_date(row[check.exception_expiry_column])
        if expiry is None:
            raise SheetsError(f"계정 예외 대장 {row_number}행의 만료일 형식을 해석하지 못했습니다.")
        exceptions[account] = expiry
    return IdentityBindingLedger(check, personnel, exceptions, (people.link(None), granted.link(None)))


def collect_document_presence_for_instance(
    control_key: str,
    instance_id: str,
    *,
    settings: Mapping[str, str] | None = None,
    source: Source | None = None,
) -> list[dict[str, str]]:
    """Collect metadata-only Drive document-presence observations.

    This collector never reads ``sheet_rules`` and never downloads document
    bytes.  A reachable but trashed/renamed evidence file is a control
    failure; credential, network and metadata-shape failures stay
    inconclusive so they cannot masquerade as an absence.
    """

    try:
        targets = load_targets(settings)
    except SheetsError:
        return []
    checks = [
        check for check in targets.document_presence_checks
        if check.applies_to(control_key, instance_id)
    ]
    if not checks:
        return []
    active = source or default_source(targets, settings)
    results: list[dict[str, str]] = []
    for check in checks:
        try:
            file = targets.file(check.file)
            present = active.presence(file.key)
        except DocumentMissingError as error:
            target = targets.file(check.file)
            reference = (
                f"https://drive.google.com/drive/folders/{target.drive_folder_id}"
                if target.drive_folder_id else
                f"https://drive.google.com/file/d/{target.drive_id}/view"
                if target.drive_id else check.file
            )
            results.append(observation(
                check.file,
                reference,
                "failed",
                f"필수 Drive 증적이 존재하지 않습니다: {error}",
                source="Google Drive",
                kind="drive_document_presence",
                finding_id=check.control_key,
            ))
        except SheetsError as error:
            results.append(observation(
                check.file,
                check.file,
                "inconclusive",
                f"Drive 증적 존재 여부를 확인하지 못했습니다: {error}",
                source="Google Drive",
                kind="drive_document_presence",
                finding_id=check.control_key,
            ))
        else:
            # A PDF exists, so it is not a failure; but PDF is supporting
            # evidence only and can never attest an automatic pass.
            supporting_only = present.media_type == PDF_MIME
            results.append(observation(
                present.filename,
                present.link,
                "inconclusive" if supporting_only else "passed",
                "필수 Drive 증적이 PDF입니다. PDF는 보조 증적으로만 보관하며 자동 판정 근거로 사용할 수 없습니다."
                if supporting_only else "필수 Drive 증적 파일이 활성 상태로 존재합니다.",
                source="Google Drive",
                kind="drive_document_presence",
                finding_id=check.control_key,
            ))
    return normalize_observations(results)


def document_links(settings: Mapping[str, str] | None = None, source: Source | None = None,
                   *, instance_id: str | None = None) -> list[DocumentLink]:
    """Return instance-scoped Drive evidence links.

    Explicit automatic checks, including personnel-to-IAM lifecycle checks,
    are judgment evidence.  Optional ``control_links`` rows and
    ``global_supporting_documents`` are supporting evidence for manual review;
    the latter expands only to active instances that actually have an
    applicable control.  The manual Test & Review flow attaches a selected
    version to its own Test Run.  Legacy ``sheet_rules`` rows are deliberately
    ignored.
    """

    targets = load_targets(settings)
    active = source or default_source(targets, settings)
    links: dict[tuple[str, str | None, str, str], set[str]] = {}

    def add(file: str, mapped_instance_id: str | None, control_key: str, role: str, *,
            scope: str = "instance", require_known_file: bool = False, explicit_instance: bool = False) -> None:
        if not file:
            return
        if scope == "instance":
            if not mapped_instance_id or (
                not explicit_instance and mapped_instance_id not in targets.configured_instance_ids()
            ):
                return
            if instance_id is not None and mapped_instance_id != instance_id:
                return
        elif scope in {"all_active_instances", "all_matching_instances"}:
            if instance_id is not None and mapped_instance_id not in {None, instance_id}:
                return
        else:
            raise SheetsError("알 수 없는 Drive 증적 연결 범위입니다.")
        try:
            key = targets.file(file).key
        except SheetsError as error:
            if require_known_file:
                raise SheetsError(f"control_links 탭의 파일 '{file}'이(가) targets files 설정에 없습니다.") from error
            return
        links.setdefault((key, mapped_instance_id, role, scope), set()).add(control_key)

    for check in targets.document_presence_checks:
        if check.applies_to_all_active_instances:
            add(
                check.file,
                instance_id,
                check.control_key,
                "judgment_basis",
                scope="all_active_instances",
                require_known_file=True,
            )
        elif check.instance_id in targets.configured_instance_ids():
            add(check.file, check.instance_id, check.control_key, "judgment_basis", require_known_file=True)
    for check in targets.ledger_due_date_checks:
        if check.applies_to_all_active_instances:
            add(
                check.file,
                instance_id,
                check.control_key,
                "judgment_basis",
                scope="all_active_instances",
                require_known_file=True,
            )
        elif check.instance_id in targets.configured_instance_ids():
            add(check.file, check.instance_id, check.control_key, "judgment_basis", require_known_file=True)

    for check in targets.personnel_iam_lifecycle_checks:
        if check.applies_to_all_active_instances:
            add(
                check.file,
                instance_id,
                check.control_key,
                "judgment_basis",
                scope="all_active_instances",
                require_known_file=True,
            )
        elif check.instance_id in targets.configured_instance_ids():
            add(check.file, check.instance_id, check.control_key, "judgment_basis", require_known_file=True)

    # Reviewed ledger rules judge their file (and any cross-checked file), so
    # those exact bytes are pinned to the Test Run as its judgment basis.
    for check in targets.ledger_rule_checks:
        for file in (check.file, *check.lookup_files):
            if check.applies_to_all_active_instances:
                add(file, instance_id, check.control_key, "judgment_basis",
                    scope="all_active_instances", require_known_file=True)
            else:
                for rule_instance_id in check.instance_ids or ():
                    add(file, rule_instance_id, check.control_key, "judgment_basis",
                        require_known_file=True, explicit_instance=True)

    for document in targets.global_supporting_documents:
        for control_key in document.control_keys:
            add(document.file, None, control_key, "supporting", scope="all_matching_instances", require_known_file=True)
    # TVM uses the same read-only Drive source and exact-version evidence path.
    from gapzero.verification.connectors import tvm
    for check in tvm.checks(targets):
        for file, _ in check.sources.values():
            add(file, check.instance_id, check.control_key, "judgment_basis", require_known_file=True)

    try:
        rules_target = targets.file(targets.rules_file)
    except SheetsError:
        rules_target = None
    # ``control_links`` is optional, manual supporting evidence.  An injected
    # source is used by the document sync path as well as tests, so it must not
    # turn an unconfigured legacy workbook into an external prerequisite for an
    # otherwise configured automatic Drive check.
    read_links = rules_target is not None and bool(rules_target.drive_id)
    if not read_links:
        return [DocumentLink(file, scoped_instance_id, tuple(sorted(keys)), role, scope)
                for (file, scoped_instance_id, role, scope), keys in sorted(
                    links.items(), key=lambda item: (item[0][0], item[0][1] or "", item[0][2], item[0][3]),
                )]
    try:
        table = active.table(targets.rules_file, targets.links_tab)
        required = ["파일", "통제 코드", "연결 인스턴스"]
        if missing := table.missing(required):
            raise SheetsError(f"control_links 탭에 머리글 {', '.join(missing)}이(가) 없습니다.")
        for row_number, row in table.rows:
            file = _cell_text(row, "파일")
            instance = _cell_text(row, "연결 인스턴스")
            control_key = _cell_text(row, "통제 코드").upper()
            if not any((file, instance, control_key)):
                continue
            missing_values = [header for header, value in (("파일", file), ("통제 코드", control_key), ("연결 인스턴스", instance)) if not value]
            if missing_values:
                raise SheetsError(f"control_links 탭 {row_number}행의 값 {', '.join(missing_values)}이(가) 비어 있습니다.")
            add(file, targets.instance_id(instance), control_key, "supporting", require_known_file=True)
    except SheetsError as error:
        message = str(error)
        absent = (f"/{targets.links_tab} 없음" in message or
                  (f"탭 '{targets.links_tab}'" in message and "찾지 못했습니다" in message))
        if not absent:
            raise
    return [DocumentLink(file, scoped_instance_id, tuple(sorted(keys)), role, scope)
            for (file, scoped_instance_id, role, scope), keys in sorted(
                links.items(), key=lambda item: (item[0][0], item[0][1] or "", item[0][2], item[0][3]),
            )]


# ---------------------------------------------------------------------------
# 로컬 실행
# ---------------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="원본 sheet_rules를 로컬에서 진단합니다. 이 결과는 현재 GRC 판정에 사용되지 않습니다."
    )
    parser.add_argument("--local-dir", required=True, help="증적목록·관리대장·문서가 있는 폴더")
    parser.add_argument("--today", help="판정 기준일 YYYY-MM-DD (기본: 오늘, KST)")
    parser.add_argument("--priority", help="이 우선순위 규칙만 실행 (예: 1)")
    parser.add_argument("--json", action="store_true", help="observation JSON 출력")
    parser.add_argument("--check-chibbo-contract", action="store_true", help="62개 규칙·기대 Pass/Fail 계약만 읽기 전용으로 검사")
    args = parser.parse_args(argv)
    if args.check_chibbo_contract:
        # This diagnostic must not resolve runtime settings: those may trigger a
        # Secrets Manager call in an otherwise local, read-only command.
        targets = load_targets({})
        source = LocalSource(args.local_dir, targets)
        manifest = validate_v2_rule_manifest(
            source.table(targets.rules_file, targets.rules_tab),
            expected_failed_numbers=tuple(CHIBBO_FAILED_RULE_NUMBERS),
            expected_failed_control_keys=tuple(CHIBBO_FAILED_CONTROL_KEYS),
        )
        print(json.dumps(manifest.as_dict(), ensure_ascii=False, indent=2))
        return 0 if manifest.valid else 2
    today = date.fromisoformat(args.today) if args.today else None
    targets = load_targets()
    source = LocalSource(args.local_dir, targets)
    rules = [rule for rule in load_rules(source, targets) if args.priority is None or rule.priority == args.priority]
    results = run_rules(source, rules, today=today)
    if args.json:
        print(json.dumps({rule.key: results[index] for index, rule in enumerate(rules)}, ensure_ascii=False, indent=2))
        return 0
    label = {"passed": "Pass", "failed": "Fail", "inconclusive": "평가 불가"}
    for index, rule in enumerate(rules):
        items = results.get(index, [])
        judgments = {item["judgment"] for item in items}
        overall = "failed" if "failed" in judgments else "passed" if judgments == {"passed"} else "inconclusive"
        instance_id = targets.instance_id(rule.instance) or "ID 미설정"
        print(f"[규칙 {rule.number}] {label[overall]:<5} {rule.control_key} · {rule.instance}({instance_id}) · {rule.file}/{rule.tab}")
        for item in items:
            if item["judgment"] != "passed":
                print(f"           - {item['summary']}  ({item['reference']})")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
