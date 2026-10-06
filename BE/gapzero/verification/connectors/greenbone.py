"""Read a completed Greenbone GMP report published as a private S3 artifact.

The Greenbone Community Edition instance is deliberately private.  Its
``gvm-tools`` CLI exports one *completed* GMP XML report into the evidence
bucket and writes the small manifest last.  The application therefore needs
only read access to an immutable report object; it never receives Greenbone
credentials or opens a GMP/HTTPS listener.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
import re
from typing import Any, Mapping
from urllib.parse import quote, urlparse
from xml.etree import ElementTree

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from gapzero.verification.connector_contract import normalize_observations
from gapzero.verification.connectors.runtime_settings import RuntimeSettingsError, values as runtime_settings


DEFAULT_MANIFEST_KEY = "exports/greenbone/latest.json"
MANIFEST_SCHEMA_VERSION = 1
MANIFEST_MAX_BYTES = 64 * 1024
REPORT_MAX_BYTES = 5 * 1024 * 1024
MAX_RESULTS = 10_000
GMP_XML_REPORT_FORMAT = "a994b278-1f62-11e1-96ac-406186ea4fc5"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
# A completed report proves the state of the hosts only when it was taken.
# GREENBONE_REPORT_MAX_AGE_DAYS (1-365) bounds how old it may be.
DEFAULT_REPORT_MAX_AGE_DAYS = 30
AWS_CONFIG = Config(
    retries={"total_max_attempts": 2, "mode": "standard"},
    connect_timeout=5,
    read_timeout=15,
    user_agent_appid="gapzero-grc-connectors",
)


class CollectorError(Exception):
    """A display-safe error from the Greenbone artifact collector."""


def _now(now: datetime | None = None) -> datetime:
    return (now or datetime.now(UTC)).astimezone(UTC)


def _settings(config: Mapping[str, str] | None) -> Mapping[str, str]:
    try:
        return runtime_settings(config)
    except RuntimeSettingsError as error:
        raise CollectorError(str(error)) from error


def _manifest_location(settings: Mapping[str, str]) -> tuple[str, str]:
    uri = (settings.get("GREENBONE_REPORT_MANIFEST_S3_URI", "") or "").strip()
    if uri:
        parsed = urlparse(uri)
        key = parsed.path.lstrip("/")
        if (
            parsed.scheme != "s3"
            or not parsed.netloc
            or not key
            or key.endswith("/")
            or parsed.params
            or parsed.query
            or parsed.fragment
        ):
            raise CollectorError("GREENBONE_REPORT_MANIFEST_S3_URI는 s3://bucket/key.json 형식이어야 합니다.")
        return parsed.netloc, key

    bucket = (settings.get("EVIDENCE_BUCKET", "") or "").strip()
    if not bucket:
        raise CollectorError("Greenbone 보고서 버킷 설정이 없습니다. EVIDENCE_BUCKET 또는 GREENBONE_REPORT_MANIFEST_S3_URI를 설정하세요.")
    return bucket, DEFAULT_MANIFEST_KEY


def _s3_client(settings: Mapping[str, str]) -> Any:
    return boto3.client(
        "s3",
        region_name=settings.get("AWS_REGION") or None,
        endpoint_url=settings.get("S3_ENDPOINT_URL") or None,
        config=AWS_CONFIG,
    )


def _read_body(response: Mapping[str, Any], limit: int, label: str) -> bytes:
    body = response.get("Body")
    if body is None or not callable(getattr(body, "read", None)):
        raise CollectorError(f"Greenbone {label} S3 응답 형식이 올바르지 않습니다.")
    try:
        value = body.read(limit + 1)
    finally:
        close = getattr(body, "close", None)
        if callable(close):
            close()
    if not isinstance(value, bytes) or len(value) > limit:
        raise CollectorError(f"Greenbone {label} 크기가 허용 한도를 초과했습니다.")
    return value


def _required_string(payload: Mapping[str, Any], name: str, *, maximum: int = 1_024) -> str:
    value = payload.get(name)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        raise CollectorError(f"Greenbone manifest {name} 필드가 올바르지 않습니다.")
    return value.strip()


def _manifest(payload: bytes) -> Mapping[str, str]:
    try:
        value = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise CollectorError("Greenbone manifest JSON 형식이 올바르지 않습니다.") from error
    if (
        not isinstance(value, dict)
        or value.get("schema_version") != MANIFEST_SCHEMA_VERSION
        or value.get("source") != "greenbone-gmp"
    ):
        raise CollectorError("Greenbone manifest schema가 올바르지 않습니다.")

    manifest = {
        "report_id": _required_string(value, "report_id", maximum=128),
        "completed_at": _required_string(value, "completed_at", maximum=64),
        "object_key": _required_string(value, "object_key"),
        "sha256": _required_string(value, "sha256", maximum=64).lower(),
        "report_format_id": _required_string(value, "report_format_id", maximum=128),
    }
    status = value.get("gmp_response_status")
    byte_count = value.get("bytes")
    if not manifest["object_key"].startswith("exports/greenbone/reports/") or not manifest["object_key"].endswith(".xml"):
        raise CollectorError("Greenbone manifest report object 경로가 허용 범위를 벗어났습니다.")
    if not SHA256_RE.fullmatch(manifest["sha256"]):
        raise CollectorError("Greenbone manifest SHA-256 형식이 올바르지 않습니다.")
    if manifest["report_format_id"] != GMP_XML_REPORT_FORMAT:
        raise CollectorError("Greenbone manifest가 지원하지 않는 GMP report format을 가리킵니다.")
    if status != "200":
        raise CollectorError("Greenbone manifest GMP response 상태가 올바르지 않습니다.")
    if isinstance(byte_count, bool) or not isinstance(byte_count, int) or not 1 <= byte_count <= REPORT_MAX_BYTES:
        raise CollectorError("Greenbone manifest report bytes 필드가 올바르지 않습니다.")
    try:
        completed_at = datetime.fromisoformat(manifest["completed_at"].replace("Z", "+00:00"))
    except ValueError as error:
        raise CollectorError("Greenbone manifest completed_at 형식이 올바르지 않습니다.") from error
    if completed_at.tzinfo is None:
        raise CollectorError("Greenbone manifest completed_at에 시간대가 없습니다.")
    manifest["completed_at"] = completed_at.astimezone(UTC).isoformat().replace("+00:00", "Z")
    manifest["bytes"] = str(byte_count)
    return manifest


def _local_name(value: str) -> str:
    return value.rsplit("}", 1)[-1]


def _child_text(element: ElementTree.Element, name: str) -> str | None:
    """Text of a direct child only; nested NVT severities and detection
    sub-results must not be mistaken for the result's own values."""

    for child in element:
        if _local_name(child.tag) == name and child.text and child.text.strip():
            return child.text.strip()
    return None


def _completed_report_result_count(payload: bytes) -> tuple[int, int]:
    if b"<!DOCTYPE" in payload.upper() or b"<!ENTITY" in payload.upper():
        raise CollectorError("Greenbone GMP XML에서 DTD 또는 entity를 허용하지 않습니다.")
    try:
        root = ElementTree.fromstring(payload)
    except ElementTree.ParseError as error:
        raise CollectorError("Greenbone GMP XML report 형식이 올바르지 않습니다.") from error
    if _local_name(root.tag) != "get_reports_response" or root.attrib.get("status") not in {"200", "201", "202"}:
        raise CollectorError("Greenbone GMP report response가 성공 상태가 아닙니다.")

    # A GMP report fetched without details="1" carries only a summary and no
    # <results> container.  Counting zero findings there would be a false pass.
    containers = [element for element in root.iter() if _local_name(element.tag) == "results"]
    if not containers:
        raise CollectorError("Greenbone GMP report에 결과 상세(results)가 없습니다. details=1로 다시 내보내야 합니다.")

    # The exporter refuses unfinished scans; a hand-written manifest must not
    # bypass that.  Older exports may omit the element.
    statuses = {(element.text or "").strip() for element in root.iter() if _local_name(element.tag) == "scan_run_status"}
    if statuses and statuses != {"Done"}:
        raise CollectorError("Greenbone report의 scan_run_status가 Done이 아닙니다.")

    result_count = 0
    high_or_critical = 0
    for container in containers:
        for element in container:
            if _local_name(element.tag) != "result":
                continue
            result_count += 1
            if result_count > MAX_RESULTS:
                raise CollectorError("Greenbone GMP report 결과가 허용 한도를 초과했습니다.")
            threat = (_child_text(element, "threat") or "").casefold()
            severity_text = _child_text(element, "severity")
            if threat in {"high", "critical"}:
                high_or_critical += 1
                continue
            try:
                severity = float(severity_text) if severity_text is not None else None
            except ValueError:
                severity = None
            if severity is not None and severity >= 7.0:
                high_or_critical += 1
    return result_count, high_or_critical


def _max_age_days(settings: Mapping[str, str]) -> int:
    raw = (settings.get("GREENBONE_REPORT_MAX_AGE_DAYS", "") or "").strip()
    if not raw:
        return DEFAULT_REPORT_MAX_AGE_DAYS
    try:
        value = int(raw)
    except ValueError as error:
        raise CollectorError("GREENBONE_REPORT_MAX_AGE_DAYS에 1~365 범위의 정수를 설정해야 합니다.") from error
    if not 1 <= value <= 365:
        raise CollectorError("GREENBONE_REPORT_MAX_AGE_DAYS에 1~365 범위의 정수를 설정해야 합니다.")
    return value


def _inconclusive(message: str, *, now: datetime | None = None) -> list[dict[str, Any]]:
    state = "unconnected" if "설정" in message else "unavailable"
    return normalize_observations([{
        "source": "Greenbone",
        "target": "completed GMP report",
        "reference": "GREENBONE_REPORT_MANIFEST_S3_URI|EVIDENCE_BUCKET/exports/greenbone/latest.json",
        "observed_at": _now(now).isoformat().replace("+00:00", "Z"),
        "judgment": "inconclusive",
        "summary": message,
        "connection_state": state,
    }])


def collect_completed_report(
    config: Mapping[str, str] | None = None,
    *,
    s3_client: Any | None = None,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Evaluate one CLI-exported, completed GMP XML report from private S3."""

    try:
        settings = _settings(config)
        bucket, manifest_key = _manifest_location(settings)
        client = s3_client or _s3_client(settings)
        try:
            manifest_response = client.get_object(Bucket=bucket, Key=manifest_key)
            manifest = _manifest(_read_body(manifest_response, MANIFEST_MAX_BYTES, "manifest"))
            report_response = client.get_object(
                Bucket=bucket,
                Key=manifest["object_key"],
            )
        except CollectorError:
            raise
        except (BotoCoreError, ClientError, OSError, TypeError) as error:
            raise CollectorError("Greenbone completed report artifact를 읽지 못했습니다.") from error

        report = _read_body(report_response, REPORT_MAX_BYTES, "report")
        if len(report) != int(manifest["bytes"]):
            raise CollectorError("Greenbone report bytes가 manifest와 일치하지 않습니다.")
        if sha256(report).hexdigest() != manifest["sha256"]:
            raise CollectorError("Greenbone report SHA-256이 manifest와 일치하지 않습니다.")
        result_count, high_or_critical = _completed_report_result_count(report)
        max_age = timedelta(days=_max_age_days(settings))
        completed = datetime.fromisoformat(manifest["completed_at"].replace("Z", "+00:00"))
        if _now(now) - completed > max_age:
            raise CollectorError(f"Greenbone report가 최신성 기준 {max_age.days}일보다 오래되어 현재 취약점 상태를 판정할 수 없습니다.")
        if result_count == 0:
            # The export keeps Log-level results, so a scanned host always
            # yields at least one.  Zero means nothing was actually scanned.
            raise CollectorError("Greenbone report에 결과가 하나도 없어 실제로 검사된 호스트를 확인하지 못했습니다.")
        reference = f"s3://{bucket}/{manifest['object_key']}#sha256={quote(manifest['sha256'], safe='')}"
        judgment = "failed" if high_or_critical else "passed"
        return normalize_observations([{
            "source": "Greenbone",
            "target": f"report {manifest['report_id']}",
            "reference": reference,
            "observed_at": manifest["completed_at"],
            "judgment": judgment,
            "summary": f"완료된 Greenbone GMP report 결과 {result_count}건 중 High·Critical {high_or_critical}건을 확인했습니다.",
            "connection_state": "connected",
            "kind": "completed-report",
            "severity": "high" if high_or_critical else "none",
        }])
    except CollectorError as error:
        return _inconclusive(str(error), now=now)
