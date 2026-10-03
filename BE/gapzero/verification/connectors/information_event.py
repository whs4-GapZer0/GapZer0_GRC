"""Bounded, read-only collectors for Information protection and Event management.

The module deliberately has no dependency on ``live``: callers register these
collectors where appropriate.  Network access is injectable for deterministic
tests; the built-in transport rejects redirects and reads a small response.
"""

from __future__ import annotations

import base64
import json
import ssl
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from gapzero.verification.connector_contract import normalize_observations
from gapzero.verification.connectors.runtime_settings import RuntimeSettingsError, values as runtime_settings

MAX_BYTES = 1_000_000
MAX_ITEMS = 500
MAX_PAGES = 5
TIMEOUT_SECONDS = 10
AWS_CONFIG = Config(
    retries={"total_max_attempts": 2, "mode": "standard"},
    connect_timeout=5,
    read_timeout=15,
    user_agent_appid="gapzero-grc-connectors",
)


@dataclass(frozen=True)
class HttpRequest:
    method: str
    url: str
    headers: Mapping[str, str]
    body: bytes | None = None


@dataclass(frozen=True)
class HttpResponse:
    status: int
    body: bytes
    url: str


Transport = Callable[[HttpRequest], HttpResponse]


class CollectorError(Exception):
    pass


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):  # type: ignore[override]
        raise CollectorError("리디렉션 응답은 허용되지 않습니다.")


def _default_transport(request: HttpRequest) -> HttpResponse:
    _https(request.url)
    try:
        # build_opener() accepts handlers only; TLS verification is configured on
        # the HTTPS handler (a ``context=`` keyword raises TypeError).
        opener = build_opener(_NoRedirect(), HTTPSHandler(context=ssl.create_default_context()))
        response = opener.open(Request(request.url, data=request.body, headers=dict(request.headers), method=request.method), timeout=TIMEOUT_SECONDS)
        with response:
            body = response.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise CollectorError("응답 크기 제한을 초과했습니다.")
            return HttpResponse(response.status, body, response.url)
    except HTTPError as error:
        raise CollectorError(f"공급자 HTTP {error.code}") from error
    except (URLError, TimeoutError, OSError) as error:
        raise CollectorError("외부 API에 연결하거나 응답을 읽지 못했습니다.") from error


def _https(url: str, *, expected_host: str | None = None) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise CollectorError("API endpoint는 HTTPS여야 합니다.")
    if expected_host and parsed.hostname != expected_host:
        raise CollectorError("다른 호스트로의 endpoint 이동은 허용되지 않습니다.")


def _response(request: HttpRequest, transport: Transport) -> Any:
    _https(request.url)
    try:
        response = transport(request)
    except (TimeoutError, OSError) as error:
        raise CollectorError("외부 API에 연결하거나 응답을 읽지 못했습니다.") from error
    if response.status in (401, 403, 429):
        raise CollectorError(f"공급자 HTTP {response.status}")
    if not 200 <= response.status < 300:
        raise CollectorError(f"공급자 HTTP {response.status}")
    _https(response.url, expected_host=urlparse(request.url).hostname)
    if len(response.body) > MAX_BYTES:
        raise CollectorError("응답 크기 제한을 초과했습니다.")
    try:
        return json.loads(response.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise CollectorError("공급자 응답 JSON 형식이 올바르지 않습니다.") from error


def _config(config: Mapping[str, str], *keys: str) -> tuple[str, ...]:
    resolved = tuple((config.get(key, "") or "").strip() for key in keys)
    if any(not value for value in resolved):
        raise CollectorError("필수 connector 설정이 없습니다.")
    return resolved


def _settings(config: Mapping[str, str] | None) -> Mapping[str, str]:
    try:
        resolved = runtime_settings(config)
    except RuntimeSettingsError as error:
        raise CollectorError(str(error)) from error
    # Microsoft Graph's stable public endpoint is an implementation default;
    # credentials are still required and remain server-side.
    return {**resolved, "GRAPH_API_URL": resolved.get("GRAPH_API_URL", "https://graph.microsoft.com/v1.0")}


def _now(now: datetime | None) -> datetime:
    return (now or datetime.now(UTC)).astimezone(UTC)


def _obs(source: str, target: str, reference: str, judgment: str, summary: str, *, state: str = "connected", **meta: str) -> dict[str, str]:
    return {"source": source, "target": target, "reference": reference, "observed_at": _now(None).isoformat().replace("+00:00", "Z"), "judgment": judgment, "summary": summary, "connection_state": state, **meta}


def _inconclusive(source: str, reference: str, error: Exception) -> list[dict[str, Any]]:
    message = str(error)
    state = "unconnected" if "설정" in message else "unavailable"
    return normalize_observations([_obs(source, source, reference, "inconclusive", message, state=state)])


def _trivy_s3_location(uri: str) -> tuple[str, str]:
    parsed = urlparse(uri)
    key = parsed.path.lstrip("/")
    if parsed.scheme != "s3" or not parsed.netloc or not key or parsed.params or parsed.query or parsed.fragment:
        raise CollectorError("Trivy S3 보고서 위치는 s3://bucket/key 형식이어야 합니다.")
    return parsed.netloc, key


def _trivy_s3_client(settings: Mapping[str, str]) -> Any:
    return boto3.client(
        "s3",
        region_name=settings.get("AWS_REGION") or None,
        endpoint_url=settings.get("S3_ENDPOINT_URL") or None,
        config=AWS_CONFIG,
    )


def _trivy_s3_report(uri: str, client: Any) -> tuple[Any, str]:
    bucket, key = _trivy_s3_location(uri)
    try:
        response = client.get_object(Bucket=bucket, Key=key)
        if not isinstance(response, Mapping):
            raise CollectorError("Trivy S3 보고서 응답 형식이 올바르지 않습니다.")
        stream = response.get("Body")
        if stream is None or not callable(getattr(stream, "read", None)):
            raise CollectorError("Trivy S3 보고서 응답 형식이 올바르지 않습니다.")
        body = stream.read(MAX_BYTES + 1)
        close = getattr(stream, "close", None)
        if callable(close):
            close()
    except CollectorError:
        raise
    except (BotoCoreError, ClientError, OSError) as error:
        raise CollectorError("Trivy S3 보고서를 읽지 못했습니다.") from error
    if not isinstance(body, bytes) or len(body) > MAX_BYTES:
        raise CollectorError("Trivy S3 보고서 크기 제한을 초과했거나 형식이 올바르지 않습니다.")
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise CollectorError("Trivy S3 보고서 JSON 형식이 올바르지 않습니다.") from error
    version = response.get("VersionId")
    reference = f"{uri}?versionId={quote(version, safe='')}" if isinstance(version, str) and version else uri
    return payload, reference


def _trivy_report_source(settings: Mapping[str, str], transport: Transport, s3_client: Any | None) -> tuple[Any, str]:
    url = (settings.get("TRIVY_SECRET_REPORT_URL", "") or "").strip()
    s3_uri = (settings.get("TRIVY_SECRET_REPORT_S3_URI", "") or "").strip()
    if url and s3_uri:
        raise CollectorError("Trivy 보고서 위치는 TRIVY_SECRET_REPORT_URL 또는 TRIVY_SECRET_REPORT_S3_URI 중 하나만 설정해야 합니다.")
    if not url and not s3_uri:
        raise CollectorError("Trivy 보고서 위치 설정이 없습니다. TRIVY_SECRET_REPORT_URL 또는 TRIVY_SECRET_REPORT_S3_URI 중 하나를 설정하세요.")
    if url:
        return _response(HttpRequest("GET", url, {}), transport), url
    return _trivy_s3_report(s3_uri, s3_client or _trivy_s3_client(settings))


def collect_trivy_secret_report(
    config: Mapping[str, str] | None = None,
    *,
    transport: Transport = _default_transport,
    s3_client: Any | None = None,
) -> list[dict[str, Any]]:
    """INF-C-01: parse only Trivy's JSON ``Results[].Secrets[]`` schema.

    Secret values and matched text are never copied into observations.
    """
    try:
        payload, reference = _trivy_report_source(_settings(config), transport, s3_client)
        results = payload.get("Results") if isinstance(payload, dict) else None
        if not isinstance(results, list) or len(results) > MAX_ITEMS:
            raise CollectorError("Trivy secret 보고서 형식 또는 항목 제한이 올바르지 않습니다.")
        observations: list[dict[str, str]] = []
        for result in results:
            if not isinstance(result, dict):
                raise CollectorError("Trivy secret 보고서 항목 형식이 올바르지 않습니다.")
            target = result.get("Target")
            secrets = result.get("Secrets", [])
            if not isinstance(target, str) or not isinstance(secrets, list) or len(secrets) > MAX_ITEMS:
                raise CollectorError("Trivy secret 보고서 항목 형식이 올바르지 않습니다.")
            for finding in secrets:
                if not isinstance(finding, dict) or not isinstance(finding.get("RuleID"), str):
                    raise CollectorError("Trivy secret finding 형식이 올바르지 않습니다.")
                rule = finding["RuleID"]
                if len(observations) >= MAX_ITEMS:
                    raise CollectorError("Trivy secret finding 항목 제한을 초과했습니다.")
                observations.append(_obs("Trivy secret scan", target, f"{reference}#{quote(target, safe='')}/{quote(rule, safe='')}", "failed", "검증된 Trivy secret finding이 발견되었습니다. 민감 값은 저장하지 않았습니다.", finding_id=rule, severity=str(finding.get("Severity") or "unknown"), kind="secret"))
        return normalize_observations(observations or [_obs("Trivy secret scan", "Trivy report", reference, "passed", "Trivy secret finding이 없습니다.", kind="secret")])
    except CollectorError as error:
        return _inconclusive("Trivy secret scan", "TRIVY_SECRET_REPORT_URL|TRIVY_SECRET_REPORT_S3_URI", error)


def _graph_token(config: Mapping[str, str] | None, transport: Transport) -> tuple[str, str]:
    tenant, client_id, secret, base = _config(_settings(config), "ENTRA_TENANT_ID", "ENTRA_CLIENT_ID", "ENTRA_CLIENT_SECRET", "GRAPH_API_URL")
    _https(base)
    token_url = f"https://login.microsoftonline.com/{quote(tenant, safe='')}/oauth2/v2.0/token"
    body = urlencode({"client_id": client_id, "client_secret": secret, "scope": f"{base.rstrip('/')}/.default", "grant_type": "client_credentials"}).encode()
    payload = _response(HttpRequest("POST", token_url, {"Content-Type": "application/x-www-form-urlencoded"}, body), transport)
    token = payload.get("access_token") if isinstance(payload, dict) else None
    if not isinstance(token, str) or not token:
        raise CollectorError("Microsoft Graph 토큰 응답 형식이 올바르지 않습니다.")
    return token, base.rstrip("/")


def _graph_items(url: str, token: str, transport: Transport) -> list[dict[str, Any]]:
    host = urlparse(url).hostname
    items: list[dict[str, Any]] = []
    for _ in range(MAX_PAGES):
        payload = _response(HttpRequest("GET", url, {"Authorization": f"Bearer {token}"}), transport)
        values = payload.get("value") if isinstance(payload, dict) else None
        if not isinstance(values, list) or len(values) + len(items) > MAX_ITEMS or any(not isinstance(item, dict) for item in values):
            raise CollectorError("Microsoft Graph 목록 형식 또는 항목 제한이 올바르지 않습니다.")
        items.extend(values)
        next_url = payload.get("@odata.nextLink")
        if not next_url:
            return items
        if not isinstance(next_url, str):
            raise CollectorError("Microsoft Graph 다음 페이지 주소가 올바르지 않습니다.")
        _https(next_url, expected_host=host)
        url = next_url
    raise CollectorError("Microsoft Graph 페이지 제한을 초과했습니다.")


def _wazuh_token(config: Mapping[str, str] | None, transport: Transport) -> tuple[str, Mapping[str, str]]:
    base, username, password = _config(_settings(config), "WAZUH_API_URL", "WAZUH_API_USERNAME", "WAZUH_API_PASSWORD")
    _https(base)
    basic = base64.b64encode(f"{username}:{password}".encode()).decode()
    payload = _response(HttpRequest("POST", base.rstrip("/") + "/security/user/authenticate", {"Authorization": f"Basic {basic}"}, b""), transport)
    token = payload.get("data", {}).get("token") if isinstance(payload, dict) and isinstance(payload.get("data"), dict) else None
    if not isinstance(token, str) or not token:
        raise CollectorError("Wazuh 토큰 응답 형식이 올바르지 않습니다.")
    return base.rstrip("/"), {"Authorization": f"Bearer {token}"}


def _wazuh_alerts(config: Mapping[str, str] | None, transport: Transport, since: datetime) -> tuple[str, list[dict[str, Any]]]:
    base, headers = _wazuh_token(config, transport)
    url = f"{base}/security/events?limit={MAX_ITEMS}&sort=-timestamp&from={quote(since.isoformat().replace('+00:00', 'Z'))}"
    payload = _response(HttpRequest("GET", url, headers), transport)
    items = payload.get("data", {}).get("affected_items") if isinstance(payload, dict) and isinstance(payload.get("data"), dict) else None
    if not isinstance(items, list) or len(items) > MAX_ITEMS or any(not isinstance(item, dict) for item in items):
        raise CollectorError("Wazuh alert 목록 형식 또는 항목 제한이 올바르지 않습니다.")
    return url, items


def collect_graph_directory_activity(config: Mapping[str, str] | None = None, *, transport: Transport = _default_transport, now: datetime | None = None, window: timedelta = timedelta(hours=24)) -> list[dict[str, Any]]:
    """IEM-C-05: bounded Graph sign-in/directory activity collection."""
    try:
        if window <= timedelta() or window > timedelta(days=7):
            raise CollectorError("수집 시간창은 0~7일이어야 합니다.")
        token, base = _graph_token(config, transport)
        since = _now(now) - window
        filter_value = quote(f"createdDateTime ge {since.isoformat().replace('+00:00', 'Z')}")
        items = _graph_items(f"{base}/auditLogs/signIns?$filter={filter_value}&$top={MAX_ITEMS}", token, transport)
        return normalize_observations([_obs("Microsoft Graph sign-ins", "Entra tenant", f"{base}/auditLogs/signIns", "inconclusive", f"{len(items)}건의 제한된 시간창 sign-in 기록을 읽었습니다. 승인 기준 없이는 통과로 판정하지 않습니다.", kind="sign_in")] )
    except CollectorError as error:
        return _inconclusive("Microsoft Graph sign-ins", "GRAPH_API_URL", error)


def collect_wazuh_endpoint_alerts(config: Mapping[str, str] | None = None, *, transport: Transport = _default_transport, now: datetime | None = None, window: timedelta = timedelta(hours=24)) -> list[dict[str, Any]]:
    """IEM-C-06: bounded endpoint alerts; alerts are failed findings."""
    try:
        if window <= timedelta() or window > timedelta(days=7):
            raise CollectorError("수집 시간창은 0~7일이어야 합니다.")
        url, alerts = _wazuh_alerts(config, transport, _now(now) - window)
        results = []
        for alert in alerts:
            alert_id = str(alert.get("id") or alert.get("timestamp") or "unknown")
            target = str(alert.get("agent", {}).get("name") if isinstance(alert.get("agent"), dict) else "endpoint")
            results.append(_obs("Wazuh endpoint alerts", target, f"{url}#{quote(alert_id, safe='')}", "failed", "시간창 내 Wazuh endpoint alert가 발견되었습니다.", finding_id=alert_id, kind="endpoint_alert"))
        return normalize_observations(results or [_obs("Wazuh endpoint alerts", "Wazuh manager", url, "passed", "제한된 시간창에 Wazuh endpoint alert가 없습니다.", kind="endpoint_alert")])
    except CollectorError as error:
        return _inconclusive("Wazuh endpoint alerts", "WAZUH_API_URL", error)


def collect_graph_wazuh_correlation(config: Mapping[str, str] | None = None, *, transport: Transport = _default_transport, now: datetime | None = None, window: timedelta = timedelta(hours=24)) -> list[dict[str, Any]]:
    """IEM-C-01: correlate Graph sign-ins with Wazuh alerts by explicit user/id.

    A missing match is only a pass when both complete bounded sources were read;
    otherwise the function returns inconclusive.
    """
    try:
        if window <= timedelta() or window > timedelta(days=7):
            raise CollectorError("수집 시간창은 0~7일이어야 합니다.")
        token, graph = _graph_token(config, transport)
        since = _now(now) - window
        signins = _graph_items(f"{graph}/auditLogs/signIns?$top={MAX_ITEMS}", token, transport)
        wazuh_url, alerts = _wazuh_alerts(config, transport, since)
        alert_text = json.dumps(alerts, ensure_ascii=False).lower()
        correlated = []
        for signin in signins:
            actor = signin.get("userPrincipalName") or signin.get("userId")
            if isinstance(actor, str) and actor.lower() in alert_text:
                correlated.append(_obs("Microsoft Graph + Wazuh", actor, f"{graph}/auditLogs/signIns|{wazuh_url}", "failed", "동일 식별자가 Graph sign-in과 Wazuh alert에서 상관되었습니다.", kind="correlation"))
        return normalize_observations(correlated or [_obs("Microsoft Graph + Wazuh", "event time window", f"{graph}/auditLogs/signIns|{wazuh_url}", "passed", "완전하게 읽은 제한된 시간창에서 상관된 Graph/Wazuh event가 없습니다.", kind="correlation")])
    except CollectorError as error:
        return _inconclusive("Microsoft Graph + Wazuh", "GRAPH_API_URL|WAZUH_API_URL", error)


def collect_event_source_freshness(config: Mapping[str, str] | None = None, *, transport: Transport = _default_transport, now: datetime | None = None, window: timedelta = timedelta(hours=24)) -> list[dict[str, Any]]:
    """IEM-C-07: verifies both configured sources can be read in one time window."""
    try:
        _config(_settings(config), "ENTRA_TENANT_ID", "ENTRA_CLIENT_ID", "ENTRA_CLIENT_SECRET", "GRAPH_API_URL", "WAZUH_API_URL", "WAZUH_API_USERNAME", "WAZUH_API_PASSWORD")
    except CollectorError as error:
        return _inconclusive("Graph + Wazuh freshness", "GRAPH_API_URL|WAZUH_API_URL", error)
    graph_result = collect_graph_directory_activity(config, transport=transport, now=now, window=window)
    wazuh_result = collect_wazuh_endpoint_alerts(config, transport=transport, now=now, window=window)
    complete = all(item.get("connection_state") == "connected" for item in graph_result + wazuh_result)
    return normalize_observations([_obs("Graph + Wazuh freshness", "event sources", "GRAPH_API_URL|WAZUH_API_URL", "passed" if complete else "inconclusive", "두 event source를 같은 제한된 시간창에서 읽었습니다." if complete else "event source 전체를 읽지 못해 freshness를 판정할 수 없습니다.", state="connected" if complete else "unavailable", kind="freshness")])
