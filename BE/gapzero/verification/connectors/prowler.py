"""Read the newest bounded Prowler OCSF export from private object storage.

The Chibbo scanner writes Prowler OCSF artifacts straight into the private
evidence bucket.  Each control reads only its own allowlisted checks from the
newest fresh artifact, so no manual "Prowler import" step is needed before a
scheduled Test & Review snapshot can judge INF-C-01, INF-E-01 or TVM-C-01.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Mapping
from urllib.parse import quote, urlparse

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from gapzero.errors import ApiProblem
from gapzero.prowler.parser import NormalizedFinding, parse_result_file
from gapzero.verification.connector_contract import normalize_observations
from gapzero.verification.connectors.runtime_settings import RuntimeSettingsError, values as runtime_settings


DEFAULT_PREFIX = "exports/prowler/chibbo/"
DEFAULT_MAX_AGE = timedelta(hours=48)
MAX_LIST_PAGES = 5
MAX_OBJECTS = 1_000
TVM_C_01_CHECK_IDS = frozenset({
    "ec2_instance_older_than_specific_days",
    "ec2_instance_with_outdated_ami",
    "rds_instance_no_public_access",
})
# Prowler 5.44 check IDs.  INF-C-01 matches the scanner's scheduled
# chibbo-s3-inf-c-01 run; INF-E-01 matches the ELBv2/CloudFront TLS checks.
INF_C_01_CHECK_IDS = frozenset({
    "s3_bucket_level_public_access_block",
    "s3_bucket_default_encryption",
    "s3_bucket_secure_transport_policy",
})
INF_E_01_CHECK_IDS = frozenset({
    "elbv2_ssl_listeners",
    "elbv2_insecure_ssl_ciphers",
    "cloudfront_distributions_https_enabled",
})
AWS_CONFIG = Config(
    retries={"total_max_attempts": 2, "mode": "standard"},
    connect_timeout=5,
    read_timeout=15,
    user_agent_appid="gapzero-grc-connectors",
)


class CollectorError(Exception):
    """A display-safe Prowler source error."""


def _now(now: datetime | None) -> datetime:
    return (now or datetime.now(UTC)).astimezone(UTC)


def _settings(config: Mapping[str, str] | None) -> Mapping[str, str]:
    try:
        return runtime_settings(config)
    except RuntimeSettingsError as error:
        raise CollectorError(str(error)) from error


def _max_age(settings: Mapping[str, str]) -> timedelta:
    value = (settings.get("PROWLER_REPORT_MAX_AGE_HOURS", "") or "").strip()
    if not value:
        return DEFAULT_MAX_AGE
    try:
        hours = int(value)
    except ValueError as error:
        raise CollectorError("PROWLER_REPORT_MAX_AGE_HOURS는 1~168 범위의 정수여야 합니다.") from error
    if not 1 <= hours <= 168:
        raise CollectorError("PROWLER_REPORT_MAX_AGE_HOURS는 1~168 범위의 정수여야 합니다.")
    return timedelta(hours=hours)


def _location(settings: Mapping[str, str]) -> tuple[str, str]:
    uri = (settings.get("PROWLER_REPORT_S3_URI", "") or "").strip()
    if uri:
        parsed = urlparse(uri)
        prefix = parsed.path.lstrip("/")
        if parsed.scheme != "s3" or not parsed.netloc or not prefix or not prefix.endswith("/") or parsed.params or parsed.query or parsed.fragment:
            raise CollectorError("PROWLER_REPORT_S3_URI는 s3://bucket/prefix/ 형식이어야 합니다.")
        return parsed.netloc, prefix
    bucket = (settings.get("EVIDENCE_BUCKET", "") or "").strip()
    prefix = (settings.get("PROWLER_REPORT_S3_PREFIX", DEFAULT_PREFIX) or "").strip().lstrip("/")
    if not bucket:
        raise CollectorError("Prowler 보고서 버킷 설정이 없습니다. EVIDENCE_BUCKET 또는 PROWLER_REPORT_S3_URI를 설정하세요.")
    if not prefix or not prefix.endswith("/") or "?" in prefix or "#" in prefix:
        raise CollectorError("PROWLER_REPORT_S3_PREFIX는 비어 있지 않은 prefix/ 형식이어야 합니다.")
    return bucket, prefix


def _s3_client(settings: Mapping[str, str]) -> Any:
    return boto3.client(
        "s3",
        region_name=settings.get("AWS_REGION") or None,
        endpoint_url=settings.get("S3_ENDPOINT_URL") or None,
        config=AWS_CONFIG,
    )


def _candidate_objects(client: Any, bucket: str, prefix: str) -> list[Mapping[str, Any]]:
    continuation: str | None = None
    candidates: list[Mapping[str, Any]] = []
    try:
        for _page in range(MAX_LIST_PAGES):
            request: dict[str, Any] = {"Bucket": bucket, "Prefix": prefix, "MaxKeys": MAX_OBJECTS}
            if continuation:
                request["ContinuationToken"] = continuation
            response = client.list_objects_v2(**request)
            contents = response.get("Contents", [])
            if not isinstance(contents, list):
                raise CollectorError("Prowler S3 목록 응답 형식이 올바르지 않습니다.")
            for item in contents:
                key = item.get("Key") if isinstance(item, dict) else None
                modified = item.get("LastModified") if isinstance(item, dict) else None
                if (
                    isinstance(key, str)
                    and key.startswith(prefix)
                    and key.lower().endswith(".json")
                    and isinstance(modified, datetime)
                    and modified.tzinfo is not None
                ):
                    candidates.append(item)
                    if len(candidates) > MAX_OBJECTS:
                        raise CollectorError("Prowler 보고서 목록이 허용 한도를 초과했습니다.")
            if not response.get("IsTruncated"):
                break
            continuation = response.get("NextContinuationToken")
            if not isinstance(continuation, str) or not continuation:
                raise CollectorError("Prowler S3 목록 continuation token이 올바르지 않습니다.")
        else:
            raise CollectorError("Prowler 보고서 목록 페이지 제한을 초과했습니다.")
    except CollectorError:
        raise
    except (BotoCoreError, ClientError, OSError) as error:
        raise CollectorError("Prowler S3 보고서 목록을 읽지 못했습니다.") from error
    if not candidates:
        raise CollectorError("Prowler OCSF JSON 보고서가 아직 없습니다.")
    return sorted(candidates, key=lambda item: item["LastModified"], reverse=True)


def _read_latest(client: Any, bucket: str, item: Mapping[str, Any]) -> tuple[tuple[NormalizedFinding, ...], str, datetime]:
    key = item["Key"]
    modified = item["LastModified"].astimezone(UTC)
    try:
        response = client.get_object(Bucket=bucket, Key=key)
        body = response.get("Body")
        if body is None or not callable(getattr(body, "read", None)):
            raise CollectorError("Prowler S3 보고서 응답 형식이 올바르지 않습니다.")
        try:
            batch = parse_result_file(body)
        finally:
            close = getattr(body, "close", None)
            if callable(close):
                close()
    except CollectorError:
        raise
    except ApiProblem as error:
        raise CollectorError("Prowler OCSF JSON 보고서 형식이 올바르지 않습니다.") from error
    except (BotoCoreError, ClientError, OSError, TypeError) as error:
        raise CollectorError("Prowler S3 보고서를 읽지 못했습니다.") from error
    if batch.source_format != "ocsf_json":
        raise CollectorError("Prowler S3 보고서는 OCSF JSON 형식이어야 합니다.")
    version = response.get("VersionId")
    uri = f"s3://{bucket}/{key}"
    if isinstance(version, str) and version:
        uri += f"?versionId={quote(version, safe='')}"
    return batch.findings, uri, modified


@dataclass(frozen=True)
class ControlChecks:
    """The Prowler checks one Test & Review control may read."""

    control_key: str
    check_ids: frozenset[str]
    kind: str


CONTROL_CHECKS: dict[str, ControlChecks] = {
    "INF-C-01": ControlChecks("INF-C-01", INF_C_01_CHECK_IDS, "storage_protection"),
    "INF-E-01": ControlChecks("INF-E-01", INF_E_01_CHECK_IDS, "transport_encryption"),
    "TVM-C-01": ControlChecks("TVM-C-01", TVM_C_01_CHECK_IDS, "vulnerability"),
}


def _observation(finding: NormalizedFinding, reference: str, scope: ControlChecks) -> dict[str, str]:
    target = finding.resource_identifier or finding.account_identifier or finding.check_id
    observed_at = finding.collected_at.isoformat().replace("+00:00", "Z")
    summary = {
        "passed": f"Prowler 허용 {scope.control_key} check가 통과했습니다.",
        "failed": f"Prowler 허용 {scope.control_key} check에서 실패 finding이 발견되었습니다.",
        "inconclusive": f"Prowler 허용 {scope.control_key} check의 결과 상태를 판정할 수 없습니다.",
    }[finding.judgment]
    # Several checks share one resource (for example three S3 checks per
    # bucket); name the check so the rows are distinguishable on screen.
    summary = f"{finding.check_id}: {summary}"
    return {
        "source": "Prowler OSS",
        "target": target,
        "reference": f"{reference}#{quote(finding.source_finding_id, safe='')}",
        "observed_at": observed_at,
        "judgment": finding.judgment,
        "summary": summary,
        "connection_state": "connected",
        "kind": scope.kind,
        "finding_id": finding.source_finding_id,
        "severity": finding.severity,
    }


def _inconclusive(reference: str, message: str) -> list[dict[str, Any]]:
    state = "unconnected" if "설정" in message else "unavailable"
    return normalize_observations([{
        "source": "Prowler OSS",
        "target": "Prowler OCSF report",
        "reference": reference,
        "observed_at": _now(None).isoformat().replace("+00:00", "Z"),
        "judgment": "inconclusive",
        "summary": message,
        "connection_state": state,
    }])


def collect_control(
    control_key: str,
    config: Mapping[str, str] | None = None,
    *,
    s3_client: Any | None = None,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Collect one control's allowlisted checks from the newest fresh export.

    Several scanner runs share one prefix (for example the S3 and TVM runs), so
    the newest object may not contain this control's checks.  Walk back through
    fresh artifacts only; a stale or check-less source stays inconclusive.
    """

    scope = CONTROL_CHECKS[control_key]
    try:
        settings = _settings(config)
        bucket, prefix = _location(settings)
        client = s3_client or _s3_client(settings)
        candidates = _candidate_objects(client, bucket, prefix)
        maximum_age = _max_age(settings)
        for item in candidates:
            modified = item["LastModified"].astimezone(UTC)
            if _now(now) - modified > maximum_age:
                break
            findings, reference, _modified = _read_latest(client, bucket, item)
            mapped = [finding for finding in findings if finding.check_id in scope.check_ids]
            if mapped:
                return normalize_observations(_observation(finding, reference, scope) for finding in mapped)

        newest = candidates[0]["LastModified"].astimezone(UTC)
        if _now(now) - newest > maximum_age:
            raise CollectorError("Prowler OCSF JSON 보고서가 최신성 기준을 초과했습니다.")
        raise CollectorError(f"Prowler OCSF JSON 보고서에 {scope.control_key} 허용 check 결과가 없습니다.")
    except CollectorError as error:
        return _inconclusive("PROWLER_REPORT_S3_URI|EVIDENCE_BUCKET/exports/prowler/chibbo/", str(error))


def collect_inf_c_01(
    config: Mapping[str, str] | None = None,
    *,
    s3_client: Any | None = None,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """INF-C-01: S3 public-access block, default encryption and TLS-only policy."""

    return collect_control("INF-C-01", config, s3_client=s3_client, now=now)


def collect_inf_e_01(
    config: Mapping[str, str] | None = None,
    *,
    s3_client: Any | None = None,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """INF-E-01: ELBv2 HTTPS-only listeners, ciphers and CloudFront HTTPS."""

    return collect_control("INF-E-01", config, s3_client=s3_client, now=now)


def collect_tvm_c_01(
    config: Mapping[str, str] | None = None,
    *,
    s3_client: Any | None = None,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Collect the newest configured Prowler export for TVM-C-01 only."""

    return collect_control("TVM-C-01", config, s3_client=s3_client, now=now)
