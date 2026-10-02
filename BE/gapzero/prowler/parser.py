"""Strict, storage-neutral parsing for Prowler JSON and OCSF JSON exports.

Only the documented identity, status, severity, and collection-time fields are
read.  In particular, an entire Prowler record is never retained as arbitrary
JSON: result files often contain environment details that GapZer0 does not need
to operate its evidence and test-result workflow.
"""

from __future__ import annotations

import json
import os
from hashlib import sha256
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, BinaryIO, Literal, Mapping

from gapzero.errors import ApiProblem


DEFAULT_MAX_IMPORT_BYTES = 10 * 1024 * 1024
MAX_FINDINGS = 25_000
MAX_FIELD_LENGTH = 2_000
ProwlerFormat = Literal["prowler_json", "ocsf_json"]


@dataclass(frozen=True)
class NormalizedFinding:
    """The deliberately small, allowlisted representation persisted by imports."""

    source_finding_id: str
    provider: str
    account_identifier: str | None
    resource_identifier: str | None
    check_id: str
    source_status: str
    judgment: Literal["passed", "failed", "inconclusive"]
    severity: str
    collected_at: datetime
    title: str | None = None


@dataclass(frozen=True)
class ImportBatch:
    source_format: ProwlerFormat
    findings: tuple[NormalizedFinding, ...]
    size_bytes: int
    sha256: str


def max_import_bytes() -> int:
    """Return a bounded import limit without accepting malformed env values."""

    configured = os.environ.get("PROWLER_IMPORT_MAX_BYTES")
    if configured is None:
        return DEFAULT_MAX_IMPORT_BYTES
    try:
        value = int(configured)
    except ValueError:
        return DEFAULT_MAX_IMPORT_BYTES
    return value if value > 0 else DEFAULT_MAX_IMPORT_BYTES


def parse_result_file(source: bytes | bytearray | memoryview | BinaryIO) -> ImportBatch:
    """Parse one JSON or OCSF JSON result file with an explicit byte limit.

    ``source`` can be the incoming multipart stream or already-read bytes.  The
    stream is read only up to the configured limit plus one byte, so malformed or
    unexpectedly large files cannot consume unbounded memory.
    """

    payload = _read_limited(source)
    try:
        document = json.loads(payload.decode("utf-8-sig"))
    except UnicodeDecodeError as error:
        raise ApiProblem(422, "INVALID_JSON", "Prowler 결과 파일은 UTF-8 JSON이어야 합니다.") from error
    except json.JSONDecodeError as error:
        raise ApiProblem(422, "INVALID_JSON", "Prowler 결과 파일의 JSON 구조가 올바르지 않습니다.") from error

    records = _records(document)
    if not records:
        raise ApiProblem(422, "EMPTY_PROWLER_RESULTS", "Prowler 결과 파일에 finding이 없습니다.")
    if len(records) > MAX_FINDINGS:
        raise ApiProblem(413, "TOO_MANY_FINDINGS", "Prowler 결과 finding 수가 허용 한도를 넘었습니다.")

    try:
        source_format = _detect_format(records[0])
    except ApiProblem as error:
        raise ApiProblem(error.status, error.code, "Prowler finding #1을(를) 검증하지 못했습니다.", extra={"finding_index": 0}) from error
    findings: list[NormalizedFinding] = []
    for index, record in enumerate(records):
        try:
            if _detect_format(record) != source_format:
                raise ApiProblem(422, "MIXED_PROWLER_FORMATS", "하나의 import에는 한 가지 결과 형식만 포함할 수 있습니다.")
            findings.append(_native_finding(record) if source_format == "prowler_json" else _ocsf_finding(record))
        except ApiProblem as error:
            # Keep external input out of error text but make the bad record actionable.
            raise ApiProblem(
                error.status,
                error.code,
                f"Prowler finding #{index + 1}을(를) 검증하지 못했습니다.",
                extra={"finding_index": index},
            ) from error
    return ImportBatch(
        source_format=source_format,
        findings=tuple(findings),
        size_bytes=len(payload),
        sha256="sha256:" + sha256(payload).hexdigest(),
    )


def status_to_judgment(status: str) -> Literal["passed", "failed", "inconclusive"]:
    """Map Prowler result states without treating unknown states as a pass."""

    normalized = status.strip().upper()
    if normalized in {"PASS", "PASSED"}:
        return "passed"
    if normalized in {"FAIL", "FAILED"}:
        return "failed"
    # Includes ERROR, MUTED, MANUAL and all future/unrecognized Prowler states.
    return "inconclusive"


def _read_limited(source: bytes | bytearray | memoryview | BinaryIO) -> bytes:
    limit = max_import_bytes()
    if isinstance(source, (bytes, bytearray, memoryview)):
        payload = bytes(source)
    else:
        if not hasattr(source, "read"):
            raise TypeError("source must be bytes or a binary stream")
        chunks: list[bytes] = []
        remaining = limit + 1
        while remaining:
            chunk = source.read(min(1024 * 1024, remaining))
            if not chunk:
                break
            if not isinstance(chunk, bytes):
                raise TypeError("Prowler result stream must return bytes")
            chunks.append(chunk)
            remaining -= len(chunk)
        payload = b"".join(chunks)
    if not payload:
        raise ApiProblem(422, "EMPTY_FILE", "비어 있는 Prowler 결과 파일은 import할 수 없습니다.")
    if len(payload) > limit:
        raise ApiProblem(413, "FILE_TOO_LARGE", "Prowler 결과 파일이 허용 크기를 넘었습니다.")
    return payload


def _records(document: Any) -> list[Mapping[str, Any]]:
    if isinstance(document, list):
        values = document
    elif isinstance(document, dict):
        # Prowler JSON is normally an array.  These envelopes cover exports from
        # queue/API adapters without accepting arbitrary nested structures.
        values = document.get("findings", document.get("events"))
    else:
        values = None
    if not isinstance(values, list) or any(not isinstance(value, dict) for value in values):
        raise ApiProblem(422, "INVALID_PROWLER_DOCUMENT", "Prowler 결과는 finding 객체 배열이어야 합니다.")
    return values


def _detect_format(record: Mapping[str, Any]) -> ProwlerFormat:
    if "finding_info" in record or record.get("class_uid") == 2001:
        return "ocsf_json"
    metadata = record.get("Metadata") if isinstance(record.get("Metadata"), dict) else record.get("metadata")
    if any(key in record for key in ("CheckID", "check_id", "Provider", "provider", "uid")) or (
        isinstance(metadata, dict) and any(key in metadata for key in ("CheckID", "check_id", "Provider", "provider"))
    ):
        return "prowler_json"
    raise ApiProblem(422, "UNSUPPORTED_PROWLER_FORMAT", "지원하지 않는 Prowler 결과 형식입니다.")


def _native_finding(record: Mapping[str, Any]) -> NormalizedFinding:
    metadata = record.get("Metadata") if isinstance(record.get("Metadata"), dict) else record.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}
    check_id = _optional(record, ("CheckID", "check_id")) or _required(metadata, ("CheckID", "check_id"), "check_id")
    source_finding_id = _optional(
        record,
        ("FindingUniqueID", "FindingUniqueId", "FindingId", "FindingID", "finding_id", "findingId", "uid"),
    ) or check_id
    provider = _optional(record, ("Provider", "provider")) or _required(metadata, ("Provider", "provider"), "provider")
    account = _optional(record, ("AccountId", "AccountID", "account_id", "accountId", "account_uid"))
    resource = _optional(record, ("ResourceArn", "resource_arn", "ResourceId", "resource_id", "ResourceName", "resource_name", "resource_uid"))
    _require_subject(account, resource)
    status = _required(record, ("Status", "status"), "status")
    severity = _required(record, ("Severity", "severity"), "severity")
    collected_at = _timestamp(_first(record, ("AssessmentStartTime", "assessment_start_time", "CollectedAt", "collected_at", "Timestamp", "timestamp")), "collected_at")
    title = _optional(record, ("CheckTitle", "check_title", "Title", "title"))
    return NormalizedFinding(
        source_finding_id=source_finding_id,
        provider=provider,
        account_identifier=account,
        resource_identifier=resource,
        check_id=check_id,
        source_status=status,
        judgment=status_to_judgment(status),
        severity=severity,
        collected_at=collected_at,
        title=title,
    )


def _ocsf_finding(record: Mapping[str, Any]) -> NormalizedFinding:
    info = record.get("finding_info")
    cloud = record.get("cloud")
    if not isinstance(info, dict) or not isinstance(cloud, dict):
        raise ApiProblem(422, "INVALID_PROWLER_FINDING", "OCSF finding의 필수 객체가 없습니다.")
    analytic = info.get("analytic")
    if not isinstance(analytic, dict):
        analytic = {}
    metadata = record.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}
    source_finding_id = _optional(info, ("uid",)) or _optional(analytic, ("uid", "name"))
    if source_finding_id is None:
        raise ApiProblem(422, "MISSING_REQUIRED_IDENTIFIER", "필수 식별자가 없습니다.")
    check_id = _optional(analytic, ("uid", "name")) or _optional(metadata, ("event_code", "check_id")) or source_finding_id
    provider = _required(cloud, ("provider", "provider_name"), "provider")
    account = _nested_optional(cloud, "account", ("uid", "name", "id"))
    resource = _ocsf_resource(record)
    _require_subject(account, resource)
    # OCSF ``status`` is often a finding lifecycle (for example ``New``), while
    # Prowler's pass/fail outcome is emitted as ``status_code``.
    status = _required(record, ("status_code", "status"), "status")
    severity = _required(record, ("severity", "severity_id"), "severity")
    # Prowler 5.44 emits both ``created_time_dt`` (a timezone-less display
    # string) and ``created_time`` (the authoritative epoch timestamp).  Do
    # not interpret the display string as UTC: prefer its unambiguous epoch
    # value and retain the existing rejection of arbitrary naive timestamps.
    timestamp = _first(info, ("created_time", "time", "created_time_dt"))
    if timestamp is None:
        timestamp = _first(record, ("time_dt", "time"))
    collected_at = _timestamp(timestamp, "collected_at")
    return NormalizedFinding(
        source_finding_id=source_finding_id,
        provider=provider,
        account_identifier=account,
        resource_identifier=resource,
        check_id=check_id,
        source_status=status,
        judgment=status_to_judgment(status),
        severity=severity,
        collected_at=collected_at,
        title=_optional(info, ("title",)),
    )


def _ocsf_resource(record: Mapping[str, Any]) -> str | None:
    resources = record.get("resources")
    if not isinstance(resources, list):
        return None
    for resource in resources:
        if isinstance(resource, dict):
            value = _optional(resource, ("uid", "name", "id"))
            if value is not None:
                return value
    return None


def _first(record: Mapping[str, Any], names: tuple[str, ...]) -> Any:
    for name in names:
        if name in record:
            return record[name]
    return None


def _optional(record: Mapping[str, Any], names: tuple[str, ...]) -> str | None:
    value = _first(record, names)
    if value is None:
        return None
    return _text(value, "identifier")


def _nested_optional(record: Mapping[str, Any], object_name: str, names: tuple[str, ...]) -> str | None:
    child = record.get(object_name)
    return _optional(child, names) if isinstance(child, dict) else None


def _required(record: Mapping[str, Any], names: tuple[str, ...], field: str) -> str:
    value = _optional(record, names)
    if value is None:
        raise ApiProblem(422, "MISSING_REQUIRED_IDENTIFIER", f"필수 {field} 식별자가 없습니다.")
    return value


def _require_subject(account: str | None, resource: str | None) -> None:
    if account is None and resource is None:
        raise ApiProblem(422, "MISSING_REQUIRED_IDENTIFIER", "account 또는 resource 식별자가 없습니다.")


def _text(value: Any, _field: str) -> str:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ApiProblem(422, "INVALID_PROWLER_FINDING", "Prowler finding 필드 값이 올바르지 않습니다.")
    text = str(value).strip()
    if not text or len(text) > MAX_FIELD_LENGTH or any(ord(character) < 32 for character in text):
        raise ApiProblem(422, "INVALID_PROWLER_FINDING", "Prowler finding 필드 값이 올바르지 않습니다.")
    return text


def _timestamp(value: Any, _field: str) -> datetime:
    if isinstance(value, bool) or value is None:
        raise ApiProblem(422, "MISSING_REQUIRED_IDENTIFIER", "수집 시각이 없습니다.")
    try:
        if isinstance(value, (int, float)):
            # OCSF timestamps are epoch milliseconds.  Supporting seconds as
            # well keeps the parser interoperable with normalized OCSF relays.
            seconds = float(value) / 1000 if abs(value) >= 100_000_000_000 else float(value)
            parsed = datetime.fromtimestamp(seconds, tz=timezone.utc)
        elif isinstance(value, str):
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        else:
            raise ValueError
    except (OSError, OverflowError, ValueError) as error:
        raise ApiProblem(422, "INVALID_COLLECTED_AT", "수집 시각이 RFC 3339 또는 epoch여야 합니다.") from error
    if parsed.tzinfo is None:
        raise ApiProblem(422, "INVALID_COLLECTED_AT", "수집 시각에 시간대를 포함하세요.")
    return parsed.astimezone(timezone.utc)
