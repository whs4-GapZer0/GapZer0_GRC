"""Read-only adapters for continuity and simulated physical-security checks.

These adapters deliberately do not participate in ``live.py``.  The caller
chooses when to register them, while this module keeps provider I/O bounded and
returns only normalized observations.  Missing configuration, incomplete
pages, and inaccessible sources are always *inconclusive*.
"""

from __future__ import annotations

import json
import re
import ssl
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

try:  # Tests can inject a read-only client without installing cloud SDKs.
    import boto3
    from botocore.config import Config
    from botocore.exceptions import BotoCoreError, ClientError
except ImportError:  # pragma: no cover - production installs requirements.txt
    boto3 = None  # type: ignore[assignment]
    Config = None  # type: ignore[assignment,misc]
    BotoCoreError = ClientError = Exception  # type: ignore[assignment,misc]

from gapzero.verification.connector_contract import normalize_observations
from gapzero.verification.connectors.runtime_settings import RuntimeSettingsError, values as runtime_settings


MAX_PAGES = 20
MAX_ITEMS = 2_000
MAX_BYTES = 1_000_000
HTTP_TIMEOUT_SECONDS = 10
AWS_CONFIG = Config(retries={"total_max_attempts": 2, "mode": "standard"}, connect_timeout=5, read_timeout=10) if Config else None


class ConnectorError(Exception):
    """A display-safe error that must turn into an inconclusive observation."""


class ConfigurationError(ConnectorError):
    """A server-side connector setting is absent or invalid."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        return None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _observation(source: str, target: str, reference: str, judgment: str, summary: str, *, simulated: bool | None = None, connection_state: str = "connected") -> dict[str, Any]:
    value: dict[str, Any] = {
        "source": source, "target": target, "reference": reference,
        "observed_at": _now().isoformat(timespec="seconds").replace("+00:00", "Z"),
        "judgment": judgment, "summary": summary, "connection_state": connection_state,
    }
    if simulated is not None:
        value["simulated"] = simulated
    return value


def _inconclusive(source: str, target: str, reference: str, message: str, *, simulated: bool | None = None, connection_state: str = "unavailable") -> list[dict[str, Any]]:
    return normalize_observations([_observation(source, target, reference, "inconclusive", message or "외부 API 수집을 완료하지 못했습니다.", simulated=simulated, connection_state=connection_state)])


def _https_url(value: str, label: str) -> str:
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        raise ConfigurationError(f"{label} URL은 자격증명이 없는 HTTPS URL이어야 합니다.")
    return value.rstrip("/")


def _safe_next(base_url: str, next_url: str) -> str:
    candidate = urljoin(base_url + "/", next_url)
    base, parsed = urlsplit(base_url), urlsplit(candidate)
    if parsed.scheme != "https" or (parsed.scheme, parsed.netloc) != (base.scheme, base.netloc):
        raise ConnectorError("다음 페이지 URL이 HTTPS 동일 호스트가 아닙니다.")
    return candidate


def _json_get(url: str, headers: dict[str, str], *, context: ssl.SSLContext | None = None) -> dict[str, Any]:
    """Perform one TLS-verified, non-redirecting bounded GET request.

    ``context`` only widens the trust store (for a private CA); certificate
    and host-name verification always stay on.
    """

    _https_url(url, "외부 API")
    request = Request(url, headers={**headers, "Accept": "application/json"}, method="GET")
    try:
        opener = build_opener(_NoRedirect(), HTTPSHandler(context=context or ssl.create_default_context()))
        with opener.open(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
            if response.geturl() != url:
                raise ConnectorError("외부 API가 리디렉션을 반환했습니다.")
            payload = response.read(MAX_BYTES + 1)
            if len(payload) > MAX_BYTES:
                raise ConnectorError("외부 API 응답이 허용 크기를 초과했습니다.")
            value = json.loads(payload.decode("utf-8"))
    except HTTPError as error:
        if error.code in {401, 403}:
            raise ConnectorError("외부 API 읽기 권한 또는 토큰이 유효하지 않습니다.") from error
        raise ConnectorError(f"외부 API가 HTTP {error.code} 오류를 반환했습니다.") from error
    except (URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ConnectorError("외부 API에 연결하거나 응답을 읽지 못했습니다.") from error
    if not isinstance(value, dict):
        raise ConnectorError("외부 API 응답 JSON 형식이 올바르지 않습니다.")
    return value


def _form_post(url: str, form: dict[str, str]) -> dict[str, Any]:
    """Perform one TLS-verified, non-redirecting bounded OAuth form POST."""

    _https_url(url, "토큰 엔드포인트")
    request = Request(
        url,
        data=urlencode(form).encode("utf-8"),
        headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        opener = build_opener(_NoRedirect(), HTTPSHandler(context=ssl.create_default_context()))
        with opener.open(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
            if response.geturl() != url:
                raise ConnectorError("토큰 엔드포인트가 리디렉션을 반환했습니다.")
            payload = response.read(MAX_BYTES + 1)
            if len(payload) > MAX_BYTES:
                raise ConnectorError("토큰 응답이 허용 크기를 초과했습니다.")
            value = json.loads(payload.decode("utf-8"))
    except HTTPError as error:
        if error.code in {400, 401, 403}:
            raise ConnectorError("Azure Backup 서비스 주체 인증에 실패했습니다.") from error
        raise ConnectorError(f"토큰 엔드포인트가 HTTP {error.code} 오류를 반환했습니다.") from error
    except (URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ConnectorError("토큰 엔드포인트에 연결하거나 응답을 읽지 못했습니다.") from error
    if not isinstance(value, dict):
        raise ConnectorError("토큰 응답 JSON 형식이 올바르지 않습니다.")
    return value


def _settings() -> Mapping[str, str]:
    try:
        return runtime_settings()
    except RuntimeSettingsError as error:
        raise ConfigurationError(str(error)) from error


def _env_json(settings: Mapping[str, str], name: str) -> Any:
    raw = settings.get(name, "").strip()
    if not raw:
        raise ConfigurationError(f"{name} 설정이 없습니다.")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as error:
        raise ConfigurationError(f"{name} JSON 형식이 올바르지 않습니다.") from error


def _aws_client(settings: Mapping[str, str], factory: Callable[..., Any] | None = None) -> Any:
    region = settings.get("AWS_REGION", "").strip()
    if not region:
        raise ConfigurationError("AWS_REGION이 구성되지 않았습니다.")
    if factory is None:
        if boto3 is None:
            raise ConfigurationError("AWS Backup SDK가 설치되지 않았습니다.")
        factory = boto3.client
    return factory("backup", region_name=region, config=AWS_CONFIG)


def _aws_pages(client: Any, operation: str, result_key: str, **kwargs: Any) -> tuple[list[dict[str, Any]], bool]:
    """Use only AWS Backup list operations; return completeness separately."""

    method = getattr(client, operation)
    token: str | None = None
    items: list[dict[str, Any]] = []
    for _ in range(MAX_PAGES):
        page = method(**({**kwargs, "NextToken": token} if token else kwargs))
        values = page.get(result_key) if isinstance(page, dict) else None
        if not isinstance(values, list) or any(not isinstance(item, dict) for item in values):
            raise ConnectorError(f"AWS Backup {operation} 응답 형식이 올바르지 않습니다.")
        items.extend(values)
        if len(items) > MAX_ITEMS:
            return items[:MAX_ITEMS], False
        token = page.get("NextToken")
        if not token:
            return items, True
        if not isinstance(token, str):
            raise ConnectorError("AWS Backup 페이지 토큰 형식이 올바르지 않습니다.")
    return items, False


def _dt(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
        except ValueError:
            return None
    return None


def collect_con_c_01(
    *,
    aws_client_factory: Callable[..., Any] | None = None,
    azure_get: Callable[[str, dict[str, str]], dict[str, Any]] = _json_get,
    azure_post: Callable[[str, dict[str, str]], dict[str, Any]] = _form_post,
    now: Callable[[], datetime] = _now,
) -> list[dict[str, Any]]:
    """CON-C-01: inspect AWS/Azure backup evidence without creating any job."""

    try:
        settings = _settings()
    except ConfigurationError as error:
        return normalize_observations(
            _inconclusive("AWS Backup", "AWS account", "backup:ListProtectedResources", str(error), connection_state="unconnected")
            + _inconclusive("Azure Backup", "Azure vault", "Microsoft.RecoveryServices/vaults/backupProtectedItems", str(error), connection_state="unconnected")
        )
    return normalize_observations(
        _aws_backup_observations(settings, aws_client_factory=aws_client_factory, now=now)
        + _azure_backup_observations(settings, azure_get=azure_get, azure_post=azure_post, now=now)
    )


def collect_con_c_07(*, aws_client_factory: Callable[..., Any] | None = None) -> list[dict[str, Any]]:
    """CON-C-07: confirm that AWS Backup exposes at least one protected resource.

    This is deliberately narrower than CON-C-01. It establishes the daily
    presence of an AWS Backup recovery asset, but does not infer an RPO,
    recovery-point freshness, integrity, or restore-test result.
    """

    reference = "backup:ListProtectedResources"
    try:
        settings = _settings()
        client = _aws_client(settings, aws_client_factory)
        protected, complete = _aws_pages(client, "list_protected_resources", "Results")
        if not complete:
            return _inconclusive(
                "AWS Backup", "AWS account", reference,
                "AWS Backup 보호 리소스 결과가 완전하지 않아 존재 여부를 판정할 수 없습니다.",
            )
        if not protected:
            return normalize_observations([
                _observation(
                    "AWS Backup", "AWS account", reference, "failed",
                    "AWS Backup 보호 리소스를 찾지 못했습니다.",
                )
            ])
        return normalize_observations([
            _observation(
                "AWS Backup", "AWS account", reference, "passed",
                f"AWS Backup 보호 리소스 {len(protected)}건을 확인했습니다.",
            )
        ])
    except ConfigurationError as error:
        return _inconclusive("AWS Backup", "AWS account", reference, str(error), connection_state="unconnected")
    except (ConnectorError, ClientError, BotoCoreError, AttributeError, TypeError, ValueError) as error:
        return _inconclusive("AWS Backup", "AWS account", reference, str(error), connection_state="unavailable")


def _rpo_hours(settings: Mapping[str, str]) -> float:
    try:
        rpo = float(settings.get("CONTINUITY_RPO_HOURS", ""))
    except ValueError as error:
        raise ConfigurationError("양수 CONTINUITY_RPO_HOURS를 구성해야 합니다.") from error
    if rpo <= 0:
        raise ConfigurationError("양수 CONTINUITY_RPO_HOURS를 구성해야 합니다.")
    return rpo


def _aws_backup_observations(settings: Mapping[str, str], *, aws_client_factory: Callable[..., Any] | None, now: Callable[[], datetime]) -> list[dict[str, Any]]:
    try:
        expected = _env_json(settings, "CONTINUITY_EXPECTED_ASSETS")
        rpo_hours = _rpo_hours(settings)
        if not isinstance(expected, list) or not expected or any(not isinstance(item, str) or not item for item in expected):
            raise ConfigurationError("CONTINUITY_EXPECTED_ASSETS에 하나 이상의 AWS 자산 ARN을 구성해야 합니다.")
        client = _aws_client(settings, aws_client_factory)
        protected, complete_protected = _aws_pages(client, "list_protected_resources", "Results")
        protected_arns = {str(item.get("ResourceArn")) for item in protected if item.get("ResourceArn")}
        failed_jobs, complete_jobs = _aws_pages(client, "list_backup_jobs", "BackupJobs")
        restore_jobs, complete_restores = _aws_pages(client, "list_restore_jobs", "RestoreJobs")
        incomplete = not all((complete_protected, complete_jobs, complete_restores))
        # Backup jobs report ``State``/``ResourceArn``; restore jobs report
        # ``Status``/``SourceResourceArn``.  A PARTIAL backup did not protect
        # the whole resource and is a failure too.
        failed_by_resource = {
            str(job.get("ResourceArn")) for job in failed_jobs
            if str(job.get("State", "")).upper() in {"FAILED", "ABORTED", "EXPIRED", "PARTIAL"}
        } | {
            str(job.get("SourceResourceArn")) for job in restore_jobs
            if str(job.get("Status", "")).upper() in {"FAILED", "ABORTED"}
        }
        results: list[dict[str, Any]] = []
        for arn in expected:
            reference = f"aws-backup:{arn}"
            if arn not in protected_arns:
                results.append(_observation("AWS Backup", arn, reference, "failed", "예상 자산이 AWS Backup 보호 리소스에 없습니다."))
                continue
            points, complete_points = _aws_pages(client, "list_recovery_points_by_resource", "RecoveryPoints", ResourceArn=arn)
            # Only a finished recovery point can restore the resource; PARTIAL,
            # CREATING, EXPIRED or DELETING points do not satisfy the RPO.
            latest = max(
                (created for point in points if str(point.get("Status", "")).upper() in {"COMPLETED", "AVAILABLE"} and (created := _dt(point.get("CreationDate")))),
                default=None,
            )
            if arn in failed_by_resource:
                results.append(_observation("AWS Backup", arn, reference, "failed", "이 자산에 실패한 Backup 또는 Restore job이 있습니다."))
            elif not complete_points or incomplete:
                results.append(_observation("AWS Backup", arn, reference, "inconclusive", "AWS Backup 결과 페이지가 완전하지 않아 RPO 준수를 판정할 수 없습니다."))
            elif latest is None:
                results.append(_observation("AWS Backup", arn, reference, "failed", "완료된 recovery point를 찾지 못했습니다."))
            elif now().astimezone(timezone.utc) - latest > timedelta(hours=rpo_hours):
                results.append(_observation("AWS Backup", arn, reference, "failed", f"최신 recovery point가 구성된 RPO {rpo_hours:g}시간을 초과했습니다."))
            else:
                results.append(_observation("AWS Backup", arn, reference, "passed", f"최신 recovery point가 구성된 RPO {rpo_hours:g}시간 이내입니다."))
        return results
    except ConfigurationError as error:
        return _inconclusive("AWS Backup", "AWS account", "backup:ListProtectedResources", str(error), connection_state="unconnected")
    except (ConnectorError, ClientError, BotoCoreError, AttributeError, TypeError, ValueError) as error:
        return _inconclusive("AWS Backup", "AWS account", "backup:ListProtectedResources", str(error), connection_state="unavailable")


_AZURE_TENANT = re.compile(r"[0-9A-Za-z][0-9A-Za-z.-]{0,253}")


def _azure_backup_token(settings: Mapping[str, str], management_url: str, *, azure_post: Callable[[str, dict[str, str]], dict[str, Any]]) -> str:
    """Return a fresh ARM token for the vault-scoped Backup Reader principal.

    Production stores a client-credential service principal in the connector
    secret so every collection obtains a new short-lived token.  A static
    ``AZURE_BACKUP_ACCESS_TOKEN`` remains a local-development override only and
    is never preferred over a configured service principal.
    """

    names = ("AZURE_BACKUP_TENANT_ID", "AZURE_BACKUP_CLIENT_ID", "AZURE_BACKUP_CLIENT_SECRET")
    tenant, client_id, client_secret = (settings.get(name, "").strip() for name in names)
    if tenant or client_id or client_secret:
        if not (tenant and client_id and client_secret):
            raise ConfigurationError("AZURE_BACKUP_TENANT_ID, AZURE_BACKUP_CLIENT_ID, AZURE_BACKUP_CLIENT_SECRET를 모두 구성해야 합니다.")
        if not _AZURE_TENANT.fullmatch(tenant):
            raise ConfigurationError("AZURE_BACKUP_TENANT_ID 형식이 올바르지 않습니다.")
        authority = _https_url(settings.get("AZURE_AUTHORITY_URL", "https://login.microsoftonline.com"), "Azure 인증")
        payload = azure_post(
            f"{authority}/{quote(tenant, safe='')}/oauth2/v2.0/token",
            {"client_id": client_id, "client_secret": client_secret, "scope": f"{management_url}/.default", "grant_type": "client_credentials"},
        )
        token = payload.get("access_token")
        if not isinstance(token, str) or not token:
            raise ConnectorError("Azure 토큰 응답 형식이 올바르지 않습니다.")
        return token
    token = settings.get("AZURE_BACKUP_ACCESS_TOKEN", "").strip()
    if not token:
        raise ConfigurationError("Azure Backup Reader 서비스 주체(AZURE_BACKUP_TENANT_ID·CLIENT_ID·CLIENT_SECRET)가 구성되지 않았습니다.")
    return token


def _azure_backup_observations(
    settings: Mapping[str, str],
    *,
    azure_get: Callable[[str, dict[str, str]], dict[str, Any]],
    azure_post: Callable[[str, dict[str, str]], dict[str, Any]] = _form_post,
    now: Callable[[], datetime],
) -> list[dict[str, Any]]:
    """Read Azure Backup through ARM GET endpoints under Backup Reader permissions."""

    reference = "Microsoft.RecoveryServices/vaults/backupProtectedItems"
    try:
        base = _https_url(settings.get("AZURE_MANAGEMENT_URL", "https://management.azure.com"), "Azure 관리")
        vault_id = settings.get("AZURE_BACKUP_VAULT_RESOURCE_ID", "").strip()
        expected = _env_json(settings, "CONTINUITY_EXPECTED_AZURE_ASSETS")
        rpo_hours = _rpo_hours(settings)
        if not vault_id.startswith("/subscriptions/"):
            raise ConfigurationError("AZURE_BACKUP_VAULT_RESOURCE_ID가 구성되지 않았습니다.")
        if not isinstance(expected, list) or not expected or any(not isinstance(item, str) or not item for item in expected):
            raise ConfigurationError("CONTINUITY_EXPECTED_AZURE_ASSETS에 하나 이상의 Azure protected asset을 구성해야 합니다.")
        token = _azure_backup_token(settings, base, azure_post=azure_post)
        headers = {"Authorization": f"Bearer {token}"}
        protected_url = f"{base}{vault_id}/backupProtectedItems?{urlencode({'api-version': '2024-04-01'})}"
        jobs_url = f"{base}{vault_id}/backupJobs?{urlencode({'api-version': '2024-04-01'})}"
        protected_values, protected_complete = _page_values(azure_get, protected_url, headers)
        job_values, jobs_complete = _page_values(azure_get, jobs_url, headers)
        if not protected_complete or not jobs_complete:
            raise ConnectorError("Azure Backup 결과가 페이지 또는 항목 제한을 초과했습니다.")
        protected_by_name: dict[str, dict[str, Any]] = {}
        for item in protected_values:
            properties = item.get("properties") or {}
            for candidate in (item.get("id"), item.get("name"), properties.get("friendlyName"), properties.get("sourceResourceId")):
                if isinstance(candidate, str) and candidate:
                    protected_by_name[candidate] = item
        failed_names = {
            str(value) for job in job_values for value in (
                job.get("name"), (job.get("properties") or {}).get("entityFriendlyName"), (job.get("properties") or {}).get("backupManagementType"),
            ) if str((job.get("properties") or {}).get("status", "")).lower() in {"failed", "cancelled"} and isinstance(value, str)
        }
        results: list[dict[str, Any]] = []
        for asset in expected:
            item = protected_by_name.get(asset)
            asset_reference = f"azure-backup:{asset}"
            if item is None:
                results.append(_observation("Azure Backup", asset, asset_reference, "failed", "예상 Azure protected asset을 찾지 못했습니다."))
                continue
            properties = item.get("properties") or {}
            # ARM names the restorable point ``lastRecoveryPoint``.  The time of
            # the last backup attempt counts only when that attempt completed.
            last_status = str(properties.get("lastBackupStatus") or "").strip()
            completed = last_status.lower() in {"completed", "completedwithwarnings", "healthy"}
            latest = (
                _dt(properties.get("lastRecoveryPoint"))
                or _dt(properties.get("lastRecoveryPointTime"))
                or (_dt(properties.get("lastBackupTime")) if completed else None)
            )
            protection_state = str(properties.get("protectionState") or "").strip()
            if asset in failed_names or str(item.get("name")) in failed_names or str(properties.get("friendlyName")) in failed_names:
                results.append(_observation("Azure Backup", asset, asset_reference, "failed", "이 Azure protected asset에 실패 또는 취소된 backup job이 있습니다."))
            elif last_status and not completed and last_status.lower() != "inprogress":
                results.append(_observation("Azure Backup", asset, asset_reference, "failed", f"마지막 backup 상태가 {last_status[:40]}입니다."))
            elif protection_state and protection_state != "Protected":
                results.append(_observation("Azure Backup", asset, asset_reference, "failed", f"보호 상태가 {protection_state[:40]}로 정상 보호 중이 아닙니다."))
            elif latest is None:
                results.append(_observation("Azure Backup", asset, asset_reference, "failed", "최근 backup 또는 recovery point 시각이 없어 RPO를 충족하는지 확인할 수 없습니다."))
            elif now().astimezone(timezone.utc) - latest > timedelta(hours=rpo_hours):
                results.append(_observation("Azure Backup", asset, asset_reference, "failed", f"최신 backup/recovery point가 구성된 RPO {rpo_hours:g}시간을 초과했습니다."))
            else:
                results.append(_observation("Azure Backup", asset, asset_reference, "passed", f"최신 backup/recovery point가 구성된 RPO {rpo_hours:g}시간 이내입니다."))
        return results
    except ConfigurationError as error:
        return _inconclusive("Azure Backup", "Azure vault", reference, str(error), connection_state="unconnected")
    except (ConnectorError, OSError, TimeoutError, TypeError, ValueError, KeyError) as error:
        return _inconclusive("Azure Backup", "Azure vault", reference, str(error), connection_state="unavailable")


def _page_values(get: Callable[[str, dict[str, str]], dict[str, Any]], url: str, headers: dict[str, str]) -> tuple[list[dict[str, Any]], bool]:
    base = _https_url(url, "외부 API")
    values: list[dict[str, Any]] = []
    for _ in range(MAX_PAGES):
        page = get(url, headers)
        rows = page.get("results", page.get("data", page.get("value")))
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ConnectorError("외부 API 목록 응답 형식이 올바르지 않습니다.")
        values.extend(rows)
        if len(values) > MAX_ITEMS:
            return values[:MAX_ITEMS], False
        next_url = page.get("next") or page.get("nextLink")
        if not next_url:
            return values, True
        if not isinstance(next_url, str):
            raise ConnectorError("외부 API 다음 페이지 형식이 올바르지 않습니다.")
        url = _safe_next(base, next_url)
    return values, False


def _ca_context(settings: Mapping[str, str], name: str, label: str) -> ssl.SSLContext:
    """Verified TLS context, optionally trusting a private CA.

    ``name`` may hold a PEM string (as stored in the connector secret) or a
    mounted CA-file path.  An absent value uses only the system trust store.
    """

    bundle = settings.get(name, "").strip()
    try:
        if not bundle:
            return ssl.create_default_context()
        if "-----BEGIN CERTIFICATE-----" in bundle:
            return ssl.create_default_context(cadata=bundle)
        return ssl.create_default_context(cafile=bundle)
    except (OSError, ssl.SSLError, ValueError) as error:
        raise ConnectorError(f"{label} CA 번들을 검증할 수 없습니다.") from error


def _netbox_headers(token: str) -> dict[str, str]:
    """NetBox v2 tokens (``nbt_``) use Bearer; legacy v1 tokens use Token."""

    scheme = "Bearer" if token.startswith("nbt_") else "Token"
    return {"Authorization": f"{scheme} {token}"}


def _thingsboard_headers(settings: Mapping[str, str]) -> dict[str, str]:
    """Prefer a non-expiring-per-session ThingsBoard 4.3+ API key over a JWT."""

    api_key = settings.get("THINGSBOARD_API_KEY", "").strip()
    if api_key:
        return {"X-Authorization": f"ApiKey {api_key}"}
    token = settings.get("THINGSBOARD_API_TOKEN", "").strip()
    if token:
        return {"X-Authorization": f"Bearer {token}"}
    return {}


def _thingsboard_active_alarms(
    get: Callable[[str, dict[str, str]], dict[str, Any]], base_url: str, device_id: str, headers: dict[str, str],
) -> tuple[list[dict[str, Any]], bool]:
    """Read every page of a device's ACTIVE alarms; ``page`` is mandatory."""

    alarms: list[dict[str, Any]] = []
    for page_no in range(MAX_PAGES):
        query = urlencode({"searchStatus": "ACTIVE", "pageSize": 100, "page": page_no})
        page = get(f"{base_url}/api/alarm/DEVICE/{quote(device_id, safe='')}?{query}", headers)
        rows = page.get("data")
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ConnectorError("ThingsBoard alarm 목록 응답 형식이 올바르지 않습니다.")
        alarms.extend(rows)
        if len(alarms) > MAX_ITEMS:
            return alarms[:MAX_ITEMS], False
        has_next = page.get("hasNext")
        if not isinstance(has_next, bool):
            raise ConnectorError("ThingsBoard alarm 페이지 정보(hasNext)가 없습니다.")
        if not has_next:
            return alarms, True
    return alarms, False


def _alarm_is_active(alarm: Mapping[str, Any]) -> bool:
    """ThingsBoard reports CLEARED_ACK/CLEARED_UNACK; prefer its boolean flag."""

    cleared = alarm.get("cleared")
    if isinstance(cleared, bool):
        return not cleared
    status = str(alarm.get("status", "")).upper()
    return not (status.startswith("CLEARED") or status == "RESOLVED")


UNSAFE_DOOR_STATES = frozenset({"open", "unlocked", "alarm", "forced"})
SAFE_DOOR_STATES = frozenset({"closed", "locked"})


def collect_phy_c_01(*, http_get: Callable[[str, dict[str, str]], dict[str, Any]] | None = None, now: Callable[[], datetime] = _now) -> list[dict[str, Any]]:
    """PHY-C-01: bind a NetBox physical door to simulated ThingsBoard telemetry."""

    try:
        settings = _settings()
        bindings = _env_json(settings, "PHYSICAL_DOOR_BINDINGS_JSON")
        netbox = _https_url(settings.get("NETBOX_API_URL", ""), "NetBox")
        netbox_token = settings.get("NETBOX_API_TOKEN", "").strip()
        thingsboard = _https_url(settings.get("THINGSBOARD_API_URL", ""), "ThingsBoard")
        thingsboard_headers = _thingsboard_headers(settings)
        max_age = float(settings.get("PHYSICAL_DOOR_TELEMETRY_MAX_AGE_MINUTES", "15"))
        if not isinstance(bindings, list) or not bindings or not netbox_token or not thingsboard_headers or max_age <= 0:
            raise ConfigurationError("물리 출입문 binding, HTTPS API URL, 토큰, telemetry 최대 시간을 구성해야 합니다.")
        if http_get is None:
            netbox_context = _ca_context(settings, "NETBOX_CA_BUNDLE", "NetBox")
            thingsboard_context = _ca_context(settings, "THINGSBOARD_CA_BUNDLE", "ThingsBoard")
            netbox_get = lambda url, headers: _json_get(url, headers, context=netbox_context)  # noqa: E731
            thingsboard_get = lambda url, headers: _json_get(url, headers, context=thingsboard_context)  # noqa: E731
        else:
            netbox_get = thingsboard_get = http_get
        results: list[dict[str, Any]] = []
        for binding in bindings:
            if not isinstance(binding, dict):
                raise ConnectorError("물리 출입문 binding 형식이 올바르지 않습니다.")
            door_id = str(binding.get("door_id") or "")
            device_id = str(binding.get("netbox_device_id") or "")
            tb_id = str(binding.get("thingsboard_device_id") or "")
            if not all((door_id, device_id, tb_id)):
                raise ConnectorError("물리 출입문 binding에 door_id, netbox_device_id, thingsboard_device_id가 필요합니다.")
            netbox_row = netbox_get(f"{netbox}/api/dcim/devices/{quote(device_id, safe='')}/", _netbox_headers(netbox_token))
            fields = netbox_row.get("custom_fields")
            if not isinstance(fields, dict) or str(fields.get("physical_door_id") or "") != door_id or str(fields.get("thingsboard_device_id") or "") != tb_id:
                results.append(_observation("NetBox physical door binding", door_id, f"netbox:device/{device_id}", "inconclusive", "NetBox 물리 위치·도어·ThingsBoard 시뮬레이터 binding이 일치하지 않습니다."))
                results.append(_observation("ThingsBoard simulated door", door_id, f"thingsboard:device/{tb_id}", "inconclusive", "NetBox binding이 확인되지 않아 시뮬레이터 telemetry를 신뢰할 수 없습니다.", simulated=True))
                continue
            results.append(_observation("NetBox physical door binding", door_id, f"netbox:device/{device_id}", "passed", "NetBox의 물리 위치·도어·ThingsBoard 시뮬레이터 binding이 확인되었습니다."))
            telemetry = thingsboard_get(f"{thingsboard}/api/plugins/telemetry/DEVICE/{quote(tb_id, safe='')}/values/timeseries?keys=doorState,lastSeen", thingsboard_headers)
            alarms, complete = _thingsboard_active_alarms(thingsboard_get, thingsboard, tb_id, thingsboard_headers)
            state_rows = telemetry.get("doorState") if isinstance(telemetry.get("doorState"), list) else []
            latest = state_rows[0] if state_rows and isinstance(state_rows[0], dict) else None
            timestamp = _dt((latest or {}).get("ts"))
            if timestamp is None and isinstance((latest or {}).get("ts"), (int, float)):
                timestamp = datetime.fromtimestamp(float(latest["ts"]) / 1000, tz=timezone.utc)
            state = str((latest or {}).get("value") or "").lower()
            active_alarm = any(_alarm_is_active(row) for row in alarms)
            ref = f"thingsboard:device/{tb_id}"
            if not complete or timestamp is None or now().astimezone(timezone.utc) - timestamp > timedelta(minutes=max_age):
                results.append(_observation("ThingsBoard simulated door", door_id, ref, "inconclusive", "시뮬레이터 telemetry 또는 alarm 페이지가 완전하지 않거나 오래되었습니다.", simulated=True))
            elif active_alarm or state in UNSAFE_DOOR_STATES:
                results.append(_observation("ThingsBoard simulated door", door_id, ref, "failed", "시뮬레이터가 활성 alarm 또는 안전하지 않은 도어 상태를 보고했습니다.", simulated=True))
            elif state in SAFE_DOOR_STATES:
                results.append(_observation("ThingsBoard simulated door", door_id, ref, "passed", "NetBox binding이 확인된 시뮬레이터 도어가 안전 상태이며 활성 alarm이 없습니다.", simulated=True))
            else:
                results.append(_observation("ThingsBoard simulated door", door_id, ref, "inconclusive", "시뮬레이터 도어 상태를 해석하지 못했습니다.", simulated=True))
        return normalize_observations(results)
    except ConfigurationError as error:
        return _inconclusive("NetBox physical door binding", "physical door", "netbox:dcim/devices", str(error), connection_state="unconnected")
    except (ConnectorError, OSError, TimeoutError, TypeError, ValueError, KeyError) as error:
        return _inconclusive("NetBox physical door binding", "physical door", "netbox:dcim/devices", str(error), connection_state="unavailable")
