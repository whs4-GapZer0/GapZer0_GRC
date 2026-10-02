"""Read-only Google Sheets ledger collector for the 치뽀 PoC.

치뽀컴퍼니의 관리대장 5개(02·04·05·06·07)는 구글 시트로 운영된다.  이 모듈은
시트를 읽기만 하고, ``sheet_rules`` 판정 규칙 10개로 위반 행을 찾아
``connector_contract`` 형식의 observation을 만든다.

설계 원칙

* 열은 위치가 아니라 **머리글 이름**으로 찾는다 (열이 추가돼도 동작).
* '상태'·'기한 준수'·'위험등급'처럼 시트 수식이 계산한 값은 화면에 보이는
  값(FORMATTED_VALUE)을 그대로 읽는다.  날짜 비교는 별도로 읽은 원본 값
  (UNFORMATTED_VALUE, SERIAL_NUMBER)으로 해서 표시 형식에 흔들리지 않는다.
* 규칙마다 연결할 인스턴스는 ``google_sheets_targets.json``에서 고른다.
  목록이 비어 있으면 그 규칙은 **어느 인스턴스에도 적용하지 않는다**.
* 시트를 못 읽거나 머리글이 없으면 Fail이 아니라 ``inconclusive``다.

서버 설정(환경변수 또는 ``gapzero/security-connectors`` secret)

* ``GOOGLE_SERVICE_ACCOUNT_JSON``: 읽기 전용 서비스 계정 키 JSON 문자열.
  시트는 이 계정에 '뷰어'로만 공유한다.  키는 저장소에 두지 않는다.
* ``GOOGLE_SHEETS_TARGETS_JSON`` (선택): 저장소의 targets 파일 대신 쓸 JSON.

로컬 확인 (재윤님 xlsx로 판정 로직만 시험, openpyxl 필요)::

    cd BE
    python -m gapzero.verification.connectors.google_sheets --xlsx-dir "<xlsx 폴더>"
"""

from __future__ import annotations

import argparse
import base64
import json
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from gapzero.verification.connector_contract import normalize_observations
from gapzero.verification.connectors import runtime_settings


SOURCE = "Google Sheets"
SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"
SHEETS_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"
DEFAULT_TOKEN_URI = "https://oauth2.googleapis.com/token"
TIMEOUT_SECONDS = 10
MAX_BYTES = 5_000_000
# 시트의 TODAY()는 스프레드시트 시간대(한국)를 따르므로 판정 기준일도 KST로 맞춘다.
KST = timezone(timedelta(hours=9))
TARGETS_FILE = Path(__file__).with_name("google_sheets_targets.json")
SERIAL_EPOCH = date(1899, 12, 30)
DATE_FORMATS = ("%Y-%m-%d", "%Y. %m. %d", "%Y. %m. %d.", "%Y.%m.%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S")


class SheetsError(Exception):
    """화면에 그대로 보여도 되는(비밀값 없는) 수집 실패."""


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
    """1행 머리글, 2행부터 데이터인 탭 하나."""

    title: str  # 스프레드시트 이름 (예: 04_개인정보_처리현황표)
    tab: str
    headers: list[str]
    rows: list[tuple[int, dict[str, Cell]]]  # (시트 행 번호, 머리글 → 셀)
    link: Callable[[int | None], str] = field(repr=False)

    def require(self, *names: str) -> None:
        missing = [name for name in names if name not in self.headers]
        if missing:
            raise SheetsError(f"'{self.tab}' 탭에서 머리글 {', '.join(repr(n) for n in missing)}을(를) 찾지 못했습니다.")


def build_table(title: str, tab: str, formatted: Sequence[Sequence[Any]], raw: Sequence[Sequence[Any]], link: Callable[[int | None], str]) -> Table:
    if not formatted:
        raise SheetsError(f"'{tab}' 탭이 비어 있습니다.")
    headers = [_header(value) for value in formatted[0]]
    rows: list[tuple[int, dict[str, Cell]]] = []
    for index, text_row in enumerate(formatted[1:], start=2):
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


def _cell(row: Mapping[str, Cell], name: str) -> Cell:
    return row.get(name, EMPTY)


def _blank(row: Mapping[str, Cell], name: str) -> bool:
    return not _cell(row, name).text


def as_date(cell: Cell) -> date | None:
    value = cell.value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return SERIAL_EPOCH + timedelta(days=int(value))
    for text in (value if isinstance(value, str) else None, cell.text):
        if not text:
            continue
        for fmt in DATE_FORMATS:
            try:
                return datetime.strptime(text.strip(), fmt).date()
            except ValueError:
                continue
    return None


def _required_date(row_number: int, row: Mapping[str, Cell], name: str) -> date:
    parsed = as_date(_cell(row, name))
    if parsed is None:
        raise SheetsError(f"{row_number}행 '{name}' 값({_cell(row, name).text!r})을 날짜로 읽지 못했습니다.")
    return parsed


# ---------------------------------------------------------------------------
# 판정 규칙 (00_인스턴스_및_증적목록.xlsx · sheet_rules 탭)
# ---------------------------------------------------------------------------

Violation = tuple[int, str]


@dataclass(frozen=True)
class SheetRule:
    rule_id: str
    number: int
    priority: int
    spreadsheet: str
    tab: str
    control_key: str
    statement: str
    headers: tuple[str, ...]
    evaluate: Callable[[Table, date], list[Violation]] = field(repr=False)


def _retention_overdue(table: Table, today: date) -> list[Violation]:
    result = []
    for number, row in table.rows:
        status = _cell(row, "상태").text
        if status in {"기한 경과", "지연 파기"}:
            result.append((number, f"상태 '{status}' (공고 {_cell(row, '공고 ID').text}, 파기 예정일 {_cell(row, '파기 예정일').text or '-'}, 파기일 {_cell(row, '파기일').text or '공란'})"))
    return result


def _revocation_same_day(table: Table, today: date) -> list[Violation]:
    result = []
    for number, row in table.rows:
        if _cell(row, "구분").text != "회수":
            continue
        who = f"{_cell(row, '대상자').text} · {_cell(row, '시스템').text}"
        if _blank(row, "처리일"):
            result.append((number, f"회수 처리일 공란 ({who}, 요청일 {_cell(row, '요청일').text})"))
            continue
        requested, processed = _required_date(number, row, "요청일"), _required_date(number, row, "처리일")
        if processed > requested:
            result.append((number, f"요청일 {requested.isoformat()}보다 늦게 처리 ({processed.isoformat()}, {who})"))
    return result


def _vulnerability_deadline(table: Table, today: date) -> list[Violation]:
    result = []
    for number, row in table.rows:
        ident = _cell(row, "취약점 ID").text
        if _cell(row, "기한 준수").text == "초과":
            result.append((number, f"{ident} 조치 기한 초과 (기한 {_cell(row, '조치 기한').text}, 조치일 {_cell(row, '조치일').text})"))
        elif _blank(row, "조치일") and _required_date(number, row, "조치 기한") < today:
            result.append((number, f"{ident} 조치일 공란인데 조치 기한({_cell(row, '조치 기한').text})이 지남"))
    return result


def _risk_owner(table: Table, today: date) -> list[Violation]:
    return [(number, f"위험 {_cell(row, '위험ID').text} 담당자 공란") for number, row in table.rows if _blank(row, "담당자")]


def _latest_minutes_signed(table: Table, today: date) -> list[Violation]:
    if not table.rows:
        raise SheetsError(f"'{table.tab}' 탭에 회의록 행이 없습니다.")
    number, row = table.rows[-1]
    missing = [name for name in ("승인 서명", "서명일") if _blank(row, name)]
    if missing:
        return [(number, f"가장 최근 회의록({_cell(row, '분기').text or _cell(row, '회의일').text}) {'·'.join(missing)} 공란")]
    return []


def _high_risk_deadline(table: Table, today: date) -> list[Violation]:
    result = []
    for number, row in table.rows:
        if _cell(row, "위험등급").text != "높음" or _cell(row, "상태").text == "완료":
            continue
        deadline = as_date(_cell(row, "기한"))  # '상시'처럼 날짜가 아닌 기한은 기한 경과로 보지 않는다
        if deadline is not None and deadline < today:
            result.append((number, f"높음 위험 {_cell(row, '위험ID').text} 기한({_cell(row, '기한').text}) 경과, 상태 '{_cell(row, '상태').text}'"))
    return result


def _rights_request_deadline(table: Table, today: date) -> list[Violation]:
    result = []
    for number, row in table.rows:
        ident = _cell(row, "요청 ID").text
        if _cell(row, "기한 준수").text == "초과":
            result.append((number, f"{ident} 회신 기한 초과 (기한 {_cell(row, '처리 기한').text}, 회신일 {_cell(row, '회신일').text})"))
        elif _blank(row, "회신일") and _required_date(number, row, "처리 기한") < today:
            result.append((number, f"{ident} 회신일 공란인데 처리 기한({_cell(row, '처리 기한').text})이 지남"))
    return result


def _pledge_training(table: Table, today: date) -> list[Violation]:
    result = []
    for number, row in table.rows:
        problems = []
        if _blank(row, "보안서약일"):
            problems.append("보안서약일 공란")
        if _cell(row, "이수 여부").text != "이수":
            problems.append(f"이수 여부 '{_cell(row, '이수 여부').text or '공란'}'")
        if problems:
            result.append((number, f"{_cell(row, '이름').text}: {', '.join(problems)}"))
    return result


def _supplier_review(table: Table, today: date) -> list[Violation]:
    result = []
    for number, row in table.rows:
        if not _cell(row, "핵심 공급자").text.startswith("예") or "미계약" in _cell(row, "계약·약관").text:
            continue
        name = _cell(row, "공급자").text
        if _blank(row, "최근 평가일"):
            result.append((number, f"{name} 최근 평가일 공란"))
        elif _required_date(number, row, "최근 평가일") < today - timedelta(days=365):
            result.append((number, f"{name} 최근 평가일({_cell(row, '최근 평가일').text})이 1년을 넘음"))
    return result


def _change_segregation(table: Table, today: date) -> list[Violation]:
    result = []
    for number, row in table.rows:
        requester, approver = _cell(row, "요청자").text, _cell(row, "승인자").text
        if requester and approver.startswith(requester):
            result.append((number, f"{_cell(row, '변경 ID').text} 요청자와 승인자가 같음 ({requester})"))
    return result


RULES: tuple[SheetRule, ...] = (
    SheetRule("retention_overdue", 1, 1, "04_개인정보_처리현황표", "retention_log", "INF-L-03",
              "보유기간이 지난 지원서는 파기되어 있다", ("상태",), _retention_overdue),
    SheetRule("revocation_same_day", 2, 1, "05_인원·권한_관리대장", "access_log", "IAM-C-03",
              "권한 회수는 요청 당일 처리한다", ("구분", "요청일", "처리일"), _revocation_same_day),
    SheetRule("vulnerability_deadline", 3, 1, "07_변경·취약점_관리대장", "vulnerability_log", "TVM-E-02",
              "취약점은 기한 안에 조치한다", ("기한 준수", "조치일", "조치 기한"), _vulnerability_deadline),
    SheetRule("risk_owner", 4, 1, "02_통제운영대장", "risk_register", "GOV-C-10",
              "모든 위험에 담당자가 있다", ("담당자",), _risk_owner),
    SheetRule("latest_minutes_signed", 5, 1, "02_통제운영대장", "meeting_minutes", "GOV-C-09",
              "가장 최근 회의록에 대표 서명이 있다", ("승인 서명", "서명일"), _latest_minutes_signed),
    SheetRule("high_risk_deadline", 6, 2, "02_통제운영대장", "risk_register", "TVM-C-05",
              "높음 위험은 기한 안에 끝내거나 수용한다", ("위험등급", "기한", "상태"), _high_risk_deadline),
    SheetRule("rights_request_deadline", 7, 2, "04_개인정보_처리현황표", "rights_request_log", "LCM-L-06",
              "권리요청은 10일 안에 회신한다", ("기한 준수", "회신일", "처리 기한"), _rights_request_deadline),
    SheetRule("pledge_training", 8, 2, "05_인원·권한_관리대장", "security_pledge_training", "HRS-C-03",
              "전원이 보안서약·교육을 마쳤다", ("보안서약일", "이수 여부"), _pledge_training),
    SheetRule("supplier_review", 9, 2, "06_자산·공급자_관리대장", "supplier_register", "SUP-E-05",
              "계약한 핵심 공급자는 1년 안에 평가했다", ("핵심 공급자", "계약·약관", "최근 평가일"), _supplier_review),
    SheetRule("change_segregation", 10, 2, "07_변경·취약점_관리대장", "change_log", "AST-C-06",
              "요청자와 승인자가 다르다", ("요청자", "승인자"), _change_segregation),
)


def observation(target: str, reference: str, judgment: str, summary: str, **extra: str) -> dict[str, str]:
    item = {
        "source": SOURCE,
        "target": target,
        "reference": reference,
        "observed_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "judgment": judgment,
        "summary": summary,
    }
    item.update({key: value for key, value in extra.items() if value})
    return item


def evaluate_rule(rule: SheetRule, table: Table, today: date) -> list[dict[str, str]]:
    """규칙 하나를 판정한다. 위반 행마다 failed 1건, 위반이 없으면 passed 1건."""

    tab_target = f"{table.title} · {table.tab}"
    try:
        table.require(*rule.headers)
        violations = rule.evaluate(table, today)
    except SheetsError as error:
        return [observation(tab_target, table.link(None), "inconclusive", f"[규칙 {rule.number}] {error}", kind="sheet_rule")]
    if not violations:
        return [observation(tab_target, table.link(None), "passed",
                            f"[규칙 {rule.number}] {len(table.rows)}행 검사, 위반 0건 — {rule.statement}", kind="sheet_rule")]
    return [
        observation(f"{tab_target} · {number}행", table.link(number), "failed",
                    f"[규칙 {rule.number}] {number}행: {reason}", kind="sheet_rule_violation", finding_id=f"{rule.rule_id}:{number}")
        for number, reason in violations
    ]


# ---------------------------------------------------------------------------
# 읽기 (구글 시트 / 로컬 xlsx)
# ---------------------------------------------------------------------------


class Reader:
    def read(self, spreadsheet: str, tabs: Sequence[str]) -> dict[str, Table]:
        raise NotImplementedError


def _a1_range(tab: str) -> str:
    return "'" + tab.replace("'", "''") + "'"


class GoogleSheetsReader(Reader):
    """Sheets API v4를 서비스 계정(spreadsheets.readonly)으로 읽는다."""

    def __init__(self, spreadsheet_ids: Mapping[str, str], settings: Mapping[str, str] | None = None):
        self.spreadsheet_ids = spreadsheet_ids
        self.settings = runtime_settings.values(settings)
        self._token: tuple[str, float] | None = None

    # -- 인증 --------------------------------------------------------------
    def _service_account(self) -> dict[str, str]:
        raw = self.settings.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
        if not raw:
            raise SheetsError("GOOGLE_SERVICE_ACCOUNT_JSON이 구성되지 않았습니다.")
        try:
            account = json.loads(raw)
        except json.JSONDecodeError as error:
            raise SheetsError("GOOGLE_SERVICE_ACCOUNT_JSON 형식이 올바르지 않습니다.") from error
        if not isinstance(account, dict) or not account.get("client_email") or not account.get("private_key"):
            raise SheetsError("서비스 계정 키에 client_email 또는 private_key가 없습니다.")
        return account

    def _access_token(self) -> str:
        if self._token and self._token[1] - 60 > time.time():
            return self._token[0]
        account = self._service_account()
        token_uri = account.get("token_uri") or DEFAULT_TOKEN_URI
        now = int(time.time())

        def b64(data: bytes) -> str:
            return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

        header = b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
        claims = b64(json.dumps({"iss": account["client_email"], "scope": SHEETS_SCOPE, "aud": token_uri, "iat": now, "exp": now + 3600}).encode())
        signing_input = f"{header}.{claims}".encode()
        try:
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import padding

            key = serialization.load_pem_private_key(account["private_key"].encode(), password=None)
            signature = key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
        except Exception as error:  # 키 내용은 메시지에 넣지 않는다
            raise SheetsError("서비스 계정 키로 인증 토큰을 서명하지 못했습니다.") from error
        body = urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": f"{header}.{claims}.{b64(signature)}"}).encode()
        payload = self._request(token_uri, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
        token = payload.get("access_token") if isinstance(payload, dict) else None
        if not token:
            raise SheetsError("Google 인증 토큰을 받지 못했습니다.")
        self._token = (token, time.time() + float(payload.get("expires_in", 3600)))
        return token

    # -- HTTP --------------------------------------------------------------
    def _request(self, url: str, *, data: bytes | None = None, headers: Mapping[str, str] | None = None) -> Any:
        request = Request(url, data=data, headers=dict(headers or {}), method="POST" if data is not None else "GET")
        try:
            with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                return json.loads(response.read(MAX_BYTES))
        except HTTPError as error:
            hint = {403: "서비스 계정에 시트가 '뷰어'로 공유됐는지 확인하세요.", 404: "시트 ID를 확인하세요.",
                    400: "구글 시트로 변환된 파일인지(xlsx 그대로가 아닌지) 확인하세요."}.get(error.code, "")
            raise SheetsError(f"Google API가 HTTP {error.code}을(를) 반환했습니다. {hint}".strip()) from error
        except (URLError, TimeoutError, OSError) as error:
            raise SheetsError("Google API에 연결하지 못했습니다.") from error
        except json.JSONDecodeError as error:
            raise SheetsError("Google API 응답 형식이 올바르지 않습니다.") from error

    def _get(self, path: str, params: Sequence[tuple[str, str]]) -> Any:
        return self._request(f"{SHEETS_API}/{path}?{urlencode(params)}", headers={"Authorization": f"Bearer {self._access_token()}"})

    # -- 읽기 --------------------------------------------------------------
    def read(self, spreadsheet: str, tabs: Sequence[str]) -> dict[str, Table]:
        spreadsheet_id = (self.spreadsheet_ids.get(spreadsheet) or "").strip()
        if not spreadsheet_id:
            raise SheetsError(f"'{spreadsheet}' 시트 ID가 설정되지 않았습니다.")
        quoted = quote(spreadsheet_id, safe="")
        meta = self._get(quoted, [("fields", "properties.title,sheets.properties(sheetId,title)")])
        gids = {item["properties"]["title"]: item["properties"]["sheetId"] for item in meta.get("sheets", []) if "properties" in item}
        title = meta.get("properties", {}).get("title") or spreadsheet
        missing = [tab for tab in tabs if tab not in gids]
        if missing:
            raise SheetsError(f"'{title}'에서 탭 {', '.join(missing)}을(를) 찾지 못했습니다.")
        ranges = [("ranges", _a1_range(tab)) for tab in tabs]
        formatted = self._get(f"{quoted}/values:batchGet", ranges + [("valueRenderOption", "FORMATTED_VALUE")])
        raw = self._get(f"{quoted}/values:batchGet", ranges + [("valueRenderOption", "UNFORMATTED_VALUE"), ("dateTimeRenderOption", "SERIAL_NUMBER")])
        tables = {}
        for index, tab in enumerate(tabs):
            base = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit#gid={gids[tab]}"
            text_values = formatted.get("valueRanges", [{}])[index].get("values", [])
            raw_values = raw.get("valueRanges", [{}])[index].get("values", [])
            tables[tab] = build_table(title, tab, text_values, raw_values, lambda row, base=base: base if row is None else f"{base}&range=A{row}")
        return tables


class XlsxReader(Reader):
    """로컬 시험용: 재윤님 xlsx를 그대로 읽는다 (수식 값은 엑셀이 저장해 둔 값)."""

    def __init__(self, directory: str | Path, files: Mapping[str, str]):
        self.directory, self.files = Path(directory), files

    @staticmethod
    def _text(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, datetime):
            return value.date().isoformat() if value.time() == datetime.min.time() else value.isoformat(sep=" ")
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)

    def read(self, spreadsheet: str, tabs: Sequence[str]) -> dict[str, Table]:
        try:
            import openpyxl
        except ImportError as error:  # 운영 이미지에는 없다
            raise SheetsError("로컬 xlsx 시험에는 openpyxl이 필요합니다 (pip install openpyxl).") from error
        name = self.files.get(spreadsheet) or f"{spreadsheet}.xlsx"
        path = self.directory / name
        if not path.is_file():
            raise SheetsError(f"'{name}' 파일을 찾지 못했습니다.")
        workbook = openpyxl.load_workbook(path, data_only=True, read_only=True)
        tables = {}
        for tab in tabs:
            if tab not in workbook.sheetnames:
                raise SheetsError(f"'{name}'에서 탭 {tab}을(를) 찾지 못했습니다.")
            raw = [list(row) for row in workbook[tab].iter_rows(values_only=True)]
            text = [[self._text(value) for value in row] for row in raw]
            tables[tab] = build_table(spreadsheet, tab, text, raw, lambda row, name=name, tab=tab: f"{name} · {tab}" + ("" if row is None else f"!A{row}"))
        workbook.close()
        return tables


# ---------------------------------------------------------------------------
# 수집
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Targets:
    spreadsheet_ids: dict[str, str]
    local_files: dict[str, str]
    rule_instances: dict[str, tuple[str, ...]]


def load_targets(settings: Mapping[str, str] | None = None) -> Targets:
    """시트 ID·인스턴스 연결 설정. secret의 GOOGLE_SHEETS_TARGETS_JSON이 있으면 우선한다."""

    override = runtime_settings.values(settings).get("GOOGLE_SHEETS_TARGETS_JSON", "").strip() if settings is not None else ""
    try:
        payload = json.loads(override) if override else json.loads(TARGETS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SheetsError("구글 시트 targets 설정을 읽지 못했습니다.") from error
    sheets = payload.get("spreadsheets", {})
    instances = payload.get("rule_instances", {})
    return Targets(
        spreadsheet_ids={key: str(value.get("spreadsheet_id") or "") for key, value in sheets.items()},
        local_files={key: str(value.get("local_file") or "") for key, value in sheets.items()},
        rule_instances={key: tuple(str(item) for item in (value or []) if str(item).strip()) for key, value in instances.items()},
    )


def run_rules(reader: Reader, rules: Iterable[SheetRule] = RULES, *, today: date | None = None) -> dict[str, list[dict[str, Any]]]:
    """규칙들을 판정해 rule_id → observations를 돌려준다. 스프레드시트마다 한 번만 읽는다."""

    day = today or datetime.now(KST).date()
    selected = list(rules)
    by_sheet: dict[str, list[SheetRule]] = {}
    for rule in selected:
        by_sheet.setdefault(rule.spreadsheet, []).append(rule)
    results: dict[str, list[dict[str, Any]]] = {}
    for spreadsheet, sheet_rules in by_sheet.items():
        tabs = list(dict.fromkeys(rule.tab for rule in sheet_rules))
        try:
            tables = reader.read(spreadsheet, tabs)
        except SheetsError as error:
            for rule in sheet_rules:
                results[rule.rule_id] = [observation(f"{spreadsheet} · {rule.tab}", spreadsheet, "inconclusive", f"[규칙 {rule.number}] {error}", kind="sheet_rule")]
            continue
        for rule in sheet_rules:
            results[rule.rule_id] = normalize_observations(evaluate_rule(rule, tables[rule.tab], day))
    return results


def collect_for_instance(control_key: str, instance_id: str, *, settings: Mapping[str, str] | None = None,
                         reader: Reader | None = None, today: date | None = None) -> list[dict[str, Any]]:
    """한 인스턴스의 한 통제에 연결된 시트 규칙만 판정한다.

    targets의 rule_instances에 이 instance_id가 없는 규칙은 실행하지 않는다.
    (빈 목록 = 아무 인스턴스에도 적용 안 함)
    """

    targets = load_targets(settings)
    rules = [rule for rule in RULES if rule.control_key == control_key and instance_id in targets.rule_instances.get(rule.rule_id, ())]
    if not rules:
        return []
    active_reader = reader or GoogleSheetsReader(targets.spreadsheet_ids, settings)
    results = run_rules(active_reader, rules, today=today)
    return [item for rule in rules for item in results.get(rule.rule_id, [])]


# ---------------------------------------------------------------------------
# 로컬 실행
# ---------------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="구글 시트 판정 규칙을 로컬 xlsx로 시험합니다.")
    parser.add_argument("--xlsx-dir", required=True, help="관리대장 xlsx가 있는 폴더")
    parser.add_argument("--today", help="판정 기준일 YYYY-MM-DD (기본: 오늘, KST)")
    parser.add_argument("--priority", type=int, choices=(1, 2), help="이 우선순위 규칙만 실행")
    parser.add_argument("--json", action="store_true", help="observation JSON 출력")
    args = parser.parse_args(argv)
    today = date.fromisoformat(args.today) if args.today else None
    targets = load_targets()
    rules = [rule for rule in RULES if args.priority is None or rule.priority == args.priority]
    results = run_rules(XlsxReader(args.xlsx_dir, targets.local_files), rules, today=today)
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0
    label = {"passed": "Pass", "failed": "Fail", "inconclusive": "평가 불가"}
    for rule in rules:
        items = results.get(rule.rule_id, [])
        judgments = {item["judgment"] for item in items}
        overall = "failed" if "failed" in judgments else "passed" if judgments == {"passed"} else "inconclusive"
        print(f"[규칙 {rule.number}] {label[overall]:<5} {rule.control_key} · {rule.spreadsheet}/{rule.tab} — {rule.statement}")
        for item in items:
            if item["judgment"] != "passed":
                print(f"           - {item['summary']}  ({item['reference']})")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
