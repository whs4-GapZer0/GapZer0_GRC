"""Instance-scoped TVM verification over existing Drive evidence exports.

The exports are judgment inputs, not a claim that GRC executed a signature
verifier or a SIEM. Source provenance and substantive assessment remain part
of the published manual checklist. Legacy sheet_rules are never consulted.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha1, sha256
import re
from typing import Any, Mapping

from botocore.exceptions import BotoCoreError, ClientError

from gapzero.verification.connector_contract import normalize_observations
from gapzero.verification.connectors import google_sheets as sheets


VERSION = "gapzero.tvm/v1"
HEADERS = {
    "changes": "change_id asset_id risk_ref assessed_at approver approved_at executed_at result_ref",
    "executions": "execution_id change_id asset_id executed_at source_ref",
    "exceptions": "exception_id asset_id risk_ref approver approved_at expires_at compensating_control review_at status closure_ref",
    "intakes": "intake_id kind asset_id supplier_id artifact_id inspected_at first_used_at inspection_ref",
    "suppliers": "supplier_id status source_ref",
    "verifications": "intake_id artifact_id verified_at method expected_sha256 actual_sha256 trusted_source_ref report_ref result sbom_ref",
    "hardware": "intake_id asset_id serial expected_serial manufacturer_ref seal_result inspected_at inspection_ref",
    "deployments": "deployment_id intake_id artifact_id deployed_at source_ref",
    "events": "event_id asset_id cti_id rule_id analyzed_at priority response_level analysis_ref response_ref outcome",
    "cti": "cti_id source_ref approved_by valid_from expires_at indicator_ref threat_level",
    "assets": "asset_id criticality business_impact vulnerability_level vulnerability_ref context_ref",
    "rules": "rule_id criticality business_impact vulnerability_level threat_level priority response_level version rule_ref approved_by approved_at",
    "tuning": "event_id rule_id reviewed_at disposition rule_version evidence_ref",
    "coverage": "source period_start period_end collected_at status source_ref",
}
ROLES = {
    "TVM-C-06": ("changes", "executions", "exceptions"),
    "TVM-E-03": ("intakes", "suppliers", "verifications", "hardware", "deployments"),
    "TVM-E-04": ("events", "cti", "assets", "rules", "tuning"),
}


@dataclass(frozen=True)
class Check:
    control_key: str
    instance_id: str
    sources: dict[str, tuple[str, str]]
    window_days: int
    max_age_hours: int


def checks(targets: sheets.Targets) -> tuple[Check, ...]:
    parsed = []
    seen = set()
    for raw in targets.tvm_checks:
        key, instance = raw.get("control_key"), raw.get("instance_id")
        sources = raw.get("sources")
        days, age = raw.get("window_days", 30), raw.get("max_age_hours", 24)
        if (raw.get("schema") != VERSION or key not in ROLES
                or not isinstance(instance, str) or not re.fullmatch(r"\d{12}", instance)
                or instance not in targets.configured_instance_ids()
                or not isinstance(sources, dict)
                or set(sources) != {*ROLES[key], "coverage"}
                or type(days) is not int or not 1 <= days <= 365
                or type(age) is not int or not 1 <= age <= 168):
            raise sheets.SheetsError("tvm_checks의 스키마·대상·수집원·기간 설정이 올바르지 않습니다.")
        refs = {}
        for role, ref in sources.items():
            if (not isinstance(ref, dict) or not isinstance(ref.get("file"), str)
                    or not isinstance(ref.get("tab"), str) or not ref["tab"].strip()):
                raise sheets.SheetsError("TVM 수집원은 file과 tab을 지정해야 합니다.")
            refs[role] = (targets.file(ref["file"]).key, ref["tab"].strip())
        if (key, instance) in seen:
            raise sheets.SheetsError("같은 통제·인스턴스의 TVM 설정이 중복되었습니다.")
        seen.add((key, instance))
        parsed.append(Check(key, instance, refs, days, age))
    return tuple(parsed)


def configured_targets(settings: Mapping[str, str] | None = None) -> set[tuple[str, str]]:
    return {(item.control_key, item.instance_id) for item in checks(sheets.load_targets(settings))}


def _text(row: Mapping[str, sheets.Cell], field: str) -> str:
    return row[field].text.strip()


def _at(row: Mapping[str, sheets.Cell], field: str) -> datetime | None:
    cell = row[field]
    if not cell.text.strip() and (cell.value is None or (isinstance(cell.value, str) and not cell.value.strip())):
        return None
    value = cell.value
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        parsed = datetime.combine(value, time.min)
    elif isinstance(value, (float, int)) and not isinstance(value, bool):
        try:
            parsed = datetime(1899, 12, 30) + timedelta(days=value)
        except (OverflowError, ValueError) as error:
            raise sheets.SheetsError(f"{field} 날짜 형식을 해석하지 못했습니다.") from error
    else:
        try:
            parsed = datetime.fromisoformat(str(value or cell.text).strip().replace("Z", "+00:00"))
        except ValueError as error:
            raise sheets.SheetsError(f"{field} 날짜 형식을 해석하지 못했습니다.") from error
    return (parsed.replace(tzinfo=sheets.KST) if parsed.tzinfo is None else parsed).astimezone(timezone.utc)


class Evaluation:
    def __init__(self, check: Check, source: sheets.Source, now: datetime):
        self.check, self.now = check, now
        # Verify completed KST calendar days; a daily export cannot prove the
        # completeness of events that have not happened yet today.
        self.end = datetime.combine(now.astimezone(sheets.KST).date(), time.min, sheets.KST).astimezone(timezone.utc)
        self.start = self.end - timedelta(days=check.window_days)
        self.tables = {}
        self.rows = {}
        self.results: list[dict[str, Any]] = []
        for role, (file, tab) in check.sources.items():
            table = source.table(file, tab)
            required = ("instance_id", *HEADERS[role].split())
            if table.missing(required):
                raise sheets.SheetsError(f"TVM {role} 원본에 필수 머리글이 없습니다.")
            if any(not re.fullmatch(r"\d{12}", _text(row, "instance_id")) for _, row in table.rows):
                raise sheets.SheetsError(f"TVM {role} 원본 행의 인스턴스 범위를 확인하지 못했습니다.")
            self.tables[role] = table
            # No cross-instance matching, including coverage and approval data.
            self.rows[role] = [(n, row) for n, row in table.rows if _text(row, "instance_id") == check.instance_id]

    def emit(self, role: str, number: int | None, judgment: str, reason: str) -> None:
        table = self.tables[role]
        self.results.append(sheets.observation(
            f"{self.check.control_key} · {role}" + (f" · {number}행" if number else ""),
            table.link(number), judgment, reason, source="TVM evidence exports",
            kind="tvm_verification", finding_id=f"{self.check.control_key}:{role}:{number or 'all'}",
            rule_version=VERSION,
        ))

    def required(self, role: str, number: int, row: Mapping[str, sheets.Cell], fields: str) -> bool:
        missing = [name for name in fields.split() if not _text(row, name)]
        if missing:
            self.emit(role, number, "failed", f"필수 기록 누락: {', '.join(missing)}")
        return not missing

    def index(self, role: str, key: str) -> dict[str, tuple[int, Mapping[str, sheets.Cell]]]:
        result = {}
        for n, row in self.rows[role]:
            value = _text(row, key)
            if not value or value in result:
                raise sheets.SheetsError(f"TVM {role} 식별자가 비어 있거나 중복되었습니다.")
            result[value] = (n, row)
        return result

    def before(self, role: str, number: int, row: Mapping[str, sheets.Cell], earlier: str, later: str, *, future: bool = False) -> None:
        left, right = _at(row, earlier), _at(row, later)
        if left is None or right is None:
            self.emit(role, number, "failed", f"{earlier} 또는 {later} 기록 누락")
        elif left > right or left > self.now or (not future and right > self.now):
            self.emit(role, number, "failed", f"시간 순서 위반: {earlier} → {later}")

    def coverage(self) -> None:
        coverage = self.index("coverage", "source")
        for role in ROLES[self.check.control_key]:
            if role not in coverage:
                raise sheets.SheetsError(f"TVM {role} 전체 수집 범위 증명이 없습니다.")
            _, row = coverage[role]
            start, end, collected = (_at(row, field) for field in ("period_start", "period_end", "collected_at"))
            if (start is None or end is None or collected is None or start > self.start
                    or end < self.end or start > end or collected > self.now or collected < end
                    or collected < self.now - timedelta(hours=self.check.max_age_hours)
                    or _text(row, "status") != "complete" or not _text(row, "source_ref")):
                raise sheets.SheetsError(f"TVM {role} 수집 범위·최신성·완전성을 확인하지 못했습니다.")

    def changes(self) -> int:
        changes = self.index("changes", "change_id")
        self.index("executions", "execution_id")
        self.index("exceptions", "exception_id")
        count = 0
        for n, row in self.rows["executions"]:
            self.required("executions", n, row, HEADERS["executions"])
            at = _at(row, "executed_at")
            if at is None or at > self.now:
                self.emit("executions", n, "failed", "실행 시각이 없거나 미래입니다.")
                continue
            if at < self.start or at >= self.end:
                continue
            count += 1
            linked = changes.get(_text(row, "change_id"))
            if linked is None:
                self.emit("executions", n, "failed", "실행 이력에 대응하는 변경·위험평가 기록이 없습니다.")
                continue
            cn, change = linked
            self.required("changes", cn, change, HEADERS["changes"])
            self.before("changes", cn, change, "assessed_at", "approved_at")
            self.before("changes", cn, change, "approved_at", "executed_at")
            if _text(change, "asset_id") != _text(row, "asset_id") or _at(change, "executed_at") != at:
                self.emit("executions", n, "failed", "변경대장의 자산·실행 시각이 실제 실행 이력과 다릅니다.")
        # An entered change must also have actual execution evidence.
        executed = {_text(row, "change_id") for _, row in self.rows["executions"]}
        for n, row in self.rows["changes"]:
            at = _at(row, "executed_at")
            if at is not None and self.start <= at < self.end and _text(row, "change_id") not in executed:
                self.emit("changes", n, "failed", "변경대장에 대응하는 실행 증적이 없습니다.")
        for n, row in self.rows["exceptions"]:
            count += 1
            self.required("exceptions", n, row, "exception_id asset_id risk_ref approver approved_at expires_at compensating_control review_at status")
            self.before("exceptions", n, row, "approved_at", "expires_at", future=True)
            self.before("exceptions", n, row, "approved_at", "review_at", future=True)
            review, expiry = _at(row, "review_at"), _at(row, "expires_at")
            if review is not None and expiry is not None and review > expiry:
                self.emit("exceptions", n, "failed", "재검토 시각이 예외 만료보다 늦습니다.")
            status = _text(row, "status")
            if status == "active":
                expiry, review = _at(row, "expires_at"), _at(row, "review_at")
                if (expiry is not None and expiry <= self.now) or (review is not None and review <= self.now):
                    self.emit("exceptions", n, "failed", "활성 예외의 만료 또는 재검토 기한이 지났습니다.")
            elif status == "closed":
                self.required("exceptions", n, row, "closure_ref")
            else:
                self.emit("exceptions", n, "failed", "예외가 승인된 활성 또는 종결 상태가 아닙니다.")
        return count

    def intakes(self) -> int:
        intakes = self.index("intakes", "intake_id")
        suppliers = self.index("suppliers", "supplier_id")
        verifications = self.index("verifications", "intake_id")
        hardware = self.index("hardware", "intake_id")
        self.index("deployments", "deployment_id")
        selected = set()
        first_deployments: dict[str, datetime] = {}
        for n, row in self.rows["deployments"]:
            self.required("deployments", n, row, HEADERS["deployments"])
            at = _at(row, "deployed_at")
            if at is None or at > self.now:
                self.emit("deployments", n, "failed", "배포 시각이 없거나 미래입니다.")
                continue
            intake_id = _text(row, "intake_id")
            first_deployments[intake_id] = min(first_deployments.get(intake_id, at), at)
            if at < self.start or at >= self.end:
                continue
            selected.add(intake_id)
            linked = intakes.get(intake_id)
            if linked is None:
                self.emit("deployments", n, "failed", "실제 배포에 대응하는 도입·인수검사 기록이 없습니다.")
                continue
            intake = linked[1]
            used = _at(intake, "first_used_at")
            if _text(row, "artifact_id") != _text(intake, "artifact_id") or used is None or used > at:
                self.emit("deployments", n, "failed", "도입 산출물 또는 최초 사용 시각이 실제 배포와 다릅니다.")
        deployed = set(selected)
        for intake_id, (n, row) in intakes.items():
            used = _at(row, "first_used_at")
            if used is None or used > self.now:
                self.emit("intakes", n, "failed", "최초 사용 시각이 없거나 미래입니다.")
                continue
            if intake_id not in selected and (used < self.start or used >= self.end):
                continue
            selected.add(intake_id)
            self.required("intakes", n, row, HEADERS["intakes"])
            self.before("intakes", n, row, "inspected_at", "first_used_at")
            supplier = suppliers.get(_text(row, "supplier_id"))
            if supplier is None or _text(supplier[1], "status") != "approved" or not _text(supplier[1], "source_ref"):
                self.emit("intakes", n, "failed", "승인 공급자·유통 출처 증명이 없습니다.")
            kind = _text(row, "kind")
            if kind == "SW" and intake_id not in deployed:
                self.emit("intakes", n, "failed", "SW 최초 사용에 대응하는 배포 증적이 없습니다.")
            if kind == "SW" and first_deployments.get(intake_id) != used:
                self.emit("intakes", n, "failed", "SW 최초 사용 시각이 최초 배포 증적과 다릅니다.")
            linked = (verifications if kind == "SW" else hardware).get(intake_id)
            if kind not in {"SW", "HW"} or linked is None:
                self.emit("intakes", n, "failed", "도입 종류 또는 대응하는 진위·무결성 검증 보고서가 없습니다.")
                continue
            vn, verification = linked
            role, date_field = ("verifications", "verified_at") if kind == "SW" else ("hardware", "inspected_at")
            fields = HEADERS[role] if kind == "HW" else "intake_id artifact_id verified_at method trusted_source_ref report_ref result sbom_ref"
            self.required(role, vn, verification, fields)
            verified = _at(verification, date_field)
            inspected = _at(row, "inspected_at")
            if verified is None or inspected is None or verified > inspected or verified > used:
                self.emit(role, vn, "failed", "검증 완료가 인수검사·최초 사용보다 늦거나 시각이 없습니다.")
            if kind == "SW":
                method = _text(verification, "method")
                if (_text(verification, "artifact_id") != _text(row, "artifact_id")
                        or _text(verification, "result") != "passed" or method not in {"sha256", "signature"}):
                    self.emit(role, vn, "failed", "동일 산출물의 서명·해시 검증 통과 기록이 없습니다.")
                if method == "sha256":
                    expected, actual = (_text(verification, field).lower() for field in ("expected_sha256", "actual_sha256"))
                    if not re.fullmatch(r"[0-9a-f]{64}", expected) or expected != actual:
                        self.emit(role, vn, "failed", "신뢰된 기준 SHA-256과 실제 산출물 SHA-256이 일치하지 않습니다.")
            elif (_text(verification, "asset_id") != _text(row, "asset_id")
                    or _text(verification, "serial") != _text(verification, "expected_serial")
                    or _text(verification, "seal_result") != "passed"):
                self.emit(role, vn, "failed", "HW 자산·제조사 식별정보·봉인 검사 결과가 불일치합니다.")
        return len(selected)

    def events(self) -> int:
        self.index("events", "event_id")
        cti, assets = self.index("cti", "cti_id"), self.index("assets", "asset_id")
        # A rule may have one matrix row per business context.
        rules = {}
        for n, row in self.rows["rules"]:
            key = tuple(_text(row, field) for field in ("rule_id", "criticality", "business_impact", "vulnerability_level", "threat_level"))
            if key in rules:
                raise sheets.SheetsError("TVM 우선순위 규칙의 맥락이 중복되었습니다.")
            rules[key] = (n, row)
        tuning = self.index("tuning", "event_id")
        count = 0
        for n, row in self.rows["events"]:
            at = _at(row, "analyzed_at")
            if at is None or at > self.now:
                self.emit("events", n, "failed", "이벤트 분석 시각이 없거나 미래입니다.")
                continue
            if at < self.start or at >= self.end:
                continue
            count += 1
            self.required("events", n, row, HEADERS["events"])
            intelligence = cti.get(_text(row, "cti_id"))
            asset = assets.get(_text(row, "asset_id"))
            if intelligence is None or asset is None:
                self.emit("events", n, "failed", "분석 이벤트에 CTI 또는 조직 자산 맥락이 연결되지 않았습니다.")
                continue
            cn, context = intelligence
            self.required("cti", cn, context, HEADERS["cti"])
            start, expiry = _at(context, "valid_from"), _at(context, "expires_at")
            if start is None or expiry is None or not start <= at < expiry:
                self.emit("events", n, "failed", "분석 당시 CTI가 유효하지 않습니다.")
            an, asset_row = asset
            self.required("assets", an, asset_row, HEADERS["assets"])
            rule = rules.get((_text(row, "rule_id"), _text(asset_row, "criticality"), _text(asset_row, "business_impact"),
                              _text(asset_row, "vulnerability_level"), _text(context, "threat_level")))
            if rule is None:
                self.emit("events", n, "failed", "자산 중요도·업무 영향을 반영한 승인 규칙이 없습니다.")
                continue
            rn, policy = rule
            self.required("rules", rn, policy, HEADERS["rules"])
            approved = _at(policy, "approved_at")
            if approved is None or approved > at:
                self.emit("rules", rn, "failed", "분석 전에 승인된 우선순위 규칙이 아닙니다.")
            if any(_text(row, field) != _text(policy, field) for field in ("priority", "response_level")):
                self.emit("events", n, "failed", "맥락 규칙으로 계산한 우선순위·대응 수준과 실제 분석이 다릅니다.")
            outcome = _text(row, "outcome")
            if outcome not in {"true_positive", "false_positive", "false_negative", "investigating"}:
                self.emit("events", n, "failed", "분석 결과가 정의된 상태가 아닙니다.")
            if outcome in {"false_positive", "false_negative"}:
                review = tuning.get(_text(row, "event_id"))
                if review is None:
                    self.emit("events", n, "failed", "오탐·미탐의 규칙·플레이북 개선 검토 기록이 없습니다.")
                else:
                    tn, item = review
                    self.required("tuning", tn, item, HEADERS["tuning"])
                    reviewed = _at(item, "reviewed_at")
                    if (reviewed is None or not at <= reviewed <= self.now
                            or _text(item, "rule_id") != _text(row, "rule_id")
                            or _text(item, "disposition") not in {"updated", "retained_with_reason"}):
                        self.emit("tuning", tn, "failed", "오탐·미탐 개선 검토 시각·규칙·결정이 유효하지 않습니다.")
        return count

    def run(self) -> list[dict[str, Any]]:
        try:
            self.coverage()
            count = {"TVM-C-06": self.changes, "TVM-E-03": self.intakes, "TVM-E-04": self.events}[self.check.control_key]()
        except sheets.SheetsError as error:
            self.emit("coverage", None, "inconclusive", str(error))
            return self.results
        primary = ROLES[self.check.control_key][0]
        if not count:
            self.emit(primary, None, "inconclusive", "검사 기간에 실제 검증 대상이 0건입니다.")
        elif not self.results:
            self.emit(primary, None, "passed", f"{self.start.isoformat()}~{self.end.isoformat()}: {count}건 검사, 위반 0건. 원본의 적절성은 수동 체크리스트로 확인합니다.")
        return self.results


def collect(control_key: str, instance_id: str, *, settings: Mapping[str, str] | None = None,
            source: sheets.Source | None = None, now: datetime | None = None) -> list[dict[str, Any]]:
    if control_key not in ROLES:
        return []
    at = now or datetime.now(timezone.utc)
    if at.tzinfo is None:
        raise ValueError("TVM now must include a timezone")
    try:
        targets = sheets.load_targets(settings)
        check = next((item for item in checks(targets) if (item.control_key, item.instance_id) == (control_key, instance_id)), None)
        if check is None:
            return []
        active = source or sheets.default_source(targets, settings)
        results = Evaluation(check, active, at.astimezone(timezone.utc)).run()
    except sheets.SheetsError as error:
        results = [sheets.observation(control_key, "tvm_checks", "inconclusive", str(error),
                                      kind="tvm_verification", rule_version=VERSION)]
    return normalize_observations(results)


def collect_saved(connection: Any, control_key: str, instance_id: str, version_ids: tuple[str, ...],
                  now: datetime) -> list[dict[str, Any]]:
    """Judge exactly the original bytes pinned to this Test Run.

    Reading Drive again after evidence sync could observe edits made between
    the copy and the test. Native Sheets are judged from the saved XLSX export
    too, so the human and the automatic half always see the same input.
    """
    from gapzero import storage

    try:
        targets = sheets.load_targets()
        selected = next((item for item in checks(targets) if (item.control_key, item.instance_id) == (control_key, instance_id)), None)
        if selected is None:
            raise sheets.SheetsError("TVM 대상 설정이 없습니다.")
        versions = connection.execute(
            """SELECT asset.asset_key,version.storage_reference,version.sha256,version.original_url,
                      version.metadata->>'storage_version_id' AS storage_version_id,
                      version.metadata->>'media_type' AS media_type
               FROM evidence.evidence_versions AS version
               JOIN evidence.evidence_assets AS asset ON asset.id=version.evidence_asset_id
               WHERE version.id=ANY(%s) AND asset.owner_instance_id=%s
                 AND version.content_status='available'
                 AND version.metadata->>'snapshot_kind'='drive_document'""",
            (list(version_ids), instance_id),
        ).fetchall()
        by_asset = {item["asset_key"]: item for item in versions}
        if len(by_asset) != len(versions):
            raise sheets.SheetsError("같은 TVM 원본 파일의 증적 버전이 중복 연결되었습니다.")
        data = {}
        for file, _ in selected.sources.values():
            if file in data:
                continue
            asset_key = f"GDRIVE-{instance_id}-{sha1(file.encode('utf-8')).hexdigest()[:16]}"
            version = by_asset.get(asset_key)
            if version is None or not version["storage_reference"]:
                raise sheets.SheetsError("TVM 판정 원본 Evidence Version이 없습니다.")
            content = storage.get_bytes(version["storage_reference"], version_id=version["storage_version_id"], maximum_bytes=sheets.MAX_BYTES)
            if version["sha256"] != f"sha256:{sha256(content).hexdigest()}":
                raise sheets.SheetsError("TVM 원본 Evidence Version의 SHA-256이 일치하지 않습니다.")
            data[file] = (content, version["media_type"], version["original_url"] or file)

        class SavedSource(sheets.Source):
            def table(self, file: str, tab: str) -> sheets.Table:
                content, media_type, reference = data[file]
                # The pinned version's media type selects the parser: HaanDocX
                # is DOCX, PDF is never judged, anything else is inconclusive.
                return sheets.document_table(content, media_type or "", file, tab, lambda number: reference)

        return normalize_observations(Evaluation(selected, SavedSource(), now).run())
    except (sheets.SheetsError, OSError, ValueError, BotoCoreError, ClientError):
        return normalize_observations([sheets.observation(
            control_key, "source_document", "inconclusive", "고정된 TVM 원본 증적을 읽거나 검증하지 못했습니다.",
            kind="tvm_verification", rule_version=VERSION,
        )])
