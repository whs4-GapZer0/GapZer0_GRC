"""Bounded, read-only collectors for Information protection and Event management.

The module deliberately has no dependency on ``live``: callers register these
collectors where appropriate.  Network access is injectable for deterministic
tests; the built-in transport rejects redirects and reads a small response.
"""

from __future__ import annotations

import base64
import http.client
import json
import re
import ssl
import unicodedata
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
from gapzero.verification.connectors import google_identity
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
GOOGLE_DRIVE_FILES_URL = "https://www.googleapis.com/drive/v3/files"
GOOGLE_DRIVE_PAGE_SIZE = 1_000
GOOGLE_DRIVE_FOLDER_MIME_TYPE = "application/vnd.google-apps.folder"
GOOGLE_DRIVE_METADATA_SCOPE = "https://www.googleapis.com/auth/drive.metadata.readonly"
INF_E_02_REQUIRED_DOCUMENTS = (
    "개인정보_처리현황표",
    "정보보호및개인정보보호_정책서",
)


@dataclass(frozen=True)
class HttpRequest:
    method: str
    url: str
    headers: Mapping[str, str]
    body: bytes | None = None
    context: ssl.SSLContext | None = None


@dataclass(frozen=True)
class HttpResponse:
    status: int
    body: bytes
    url: str


Transport = Callable[[HttpRequest], HttpResponse]


class CollectorError(Exception):
    pass


class ProviderHTTPError(CollectorError):
    """Provider HTTP failure that keeps only the status and machine error code."""

    def __init__(self, status: int, provider_code: str | None = None):
        self.status = status
        self.provider_code = provider_code
        super().__init__(f"공급자 HTTP {status}")


# IEM-C-06 judges only high-risk alerts. Wazuh's own severity bands treat
# rule levels 12-14 as high and 15+ as critical; operators may tighten or
# relax the threshold with IEM_C06_MIN_RULE_LEVEL (1-16).
IEM_C06_DEFAULT_MIN_RULE_LEVEL = 12
IEM_C06_MAX_RULE_GROUPS = 50
# IEM-C-07 judges each event source by its newest record, not by whether its
# API answered.  The organization may tighten the default with
# IEM_C07_MAX_EVENT_AGE_HOURS (1-168).
IEM_C07_DEFAULT_MAX_EVENT_AGE_HOURS = 24
# INF-C-01 judges the *latest* secret report.  The publisher runs on every
# main push and weekly, so the default allows one missed day beyond a week.
TRIVY_SECRET_REPORT_DEFAULT_MAX_AGE_HOURS = 192

# Microsoft Graph returns this code for APIs that require Entra ID P1/P2.
GRAPH_NON_PREMIUM_TENANT_ERROR = "Authentication_RequestFromNonPremiumTenantOrB2CTenant"


def _provider_error_code(body: bytes) -> str | None:
    if len(body) > 64 * 1024:
        return None
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    detail = payload.get("error") if isinstance(payload, dict) else None
    code = detail.get("code") if isinstance(detail, dict) else None
    return code if isinstance(code, str) and 0 < len(code) <= 128 and code.replace("_", "").isalnum() else None


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):  # type: ignore[override]
        raise CollectorError("리디렉션 응답은 허용되지 않습니다.")


def _default_transport(request: HttpRequest) -> HttpResponse:
    _https(request.url)
    try:
        # build_opener() accepts handlers only; TLS verification is configured on
        # the HTTPS handler (a ``context=`` keyword raises TypeError).
        opener = build_opener(
            _NoRedirect(),
            HTTPSHandler(context=request.context or ssl.create_default_context()),
        )
        response = opener.open(Request(request.url, data=request.body, headers=dict(request.headers), method=request.method), timeout=TIMEOUT_SECONDS)
        with response:
            body = response.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise CollectorError("응답 크기 제한을 초과했습니다.")
            return HttpResponse(response.status, body, response.url)
    except HTTPError as error:
        try:
            body = error.read(64 * 1024 + 1)
        except (OSError, ValueError):
            body = b""
        raise ProviderHTTPError(error.code, _provider_error_code(body if isinstance(body, bytes) else b"")) from error
    except (URLError, TimeoutError, OSError, http.client.HTTPException) as error:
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
    if not 200 <= response.status < 300:
        raise ProviderHTTPError(response.status, _provider_error_code(response.body))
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


def _trivy_secret_report_max_age(settings: Mapping[str, str]) -> timedelta:
    if not (settings.get("TRIVY_SECRET_REPORT_MAX_AGE_HOURS", "") or "").strip():
        return timedelta(hours=TRIVY_SECRET_REPORT_DEFAULT_MAX_AGE_HOURS)
    return timedelta(hours=_bounded_integer(settings, "TRIVY_SECRET_REPORT_MAX_AGE_HOURS", minimum=1, maximum=24 * 31))


def collect_trivy_secret_report(
    config: Mapping[str, str] | None = None,
    *,
    transport: Transport = _default_transport,
    s3_client: Any | None = None,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """INF-C-01: parse only Trivy's JSON ``Results[].Secrets[]`` schema.

    Secret values and matched text are never copied into observations.
    """
    try:
        settings = _settings(config)
        max_age = _trivy_secret_report_max_age(settings)
        payload, reference = _trivy_report_source(settings, transport, s3_client)
        results = payload.get("Results") if isinstance(payload, dict) else None
        if not isinstance(results, list) or len(results) > MAX_ITEMS:
            raise CollectorError("Trivy secret 보고서 형식 또는 항목 제한이 올바르지 않습니다.")
        # Trivy lists only targets that have secret findings, so an empty
        # Results array is the clean outcome.  It is still a pass only for a
        # report recent enough to describe the current source.
        generated = _graph_time(payload.get("GeneratedAt") or payload.get("CreatedAt"))
        if generated is None:
            raise CollectorError("Trivy secret 보고서에 생성 시각(GeneratedAt·CreatedAt)이 없어 최신 보고서인지 판정할 수 없습니다.")
        if _now(now) - generated > max_age:
            raise CollectorError(f"Trivy secret 보고서가 최신성 기준 {int(max_age.total_seconds() // 3600)}시간보다 오래되어 현재 소스를 판정할 수 없습니다.")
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


def _inf_e_02_document_name(value: str) -> str:
    """Normalize a Drive name without accepting an arbitrary partial match.

    The controlled evidence folder uses an optional numeric display prefix and
    common uploaded file extensions (for example,
    ``04_개인정보_처리현황표.xlsx``).  Those presentation details must not turn a
    valid document into a false failure, but additional name text must remain a
    mismatch.
    """

    stem = re.sub(r"\.[A-Za-z0-9]{1,16}$", "", unicodedata.normalize("NFKC", value).strip())
    stem = re.sub(r"^\d{1,3}[\s_-]+", "", stem)
    return re.sub(r"[\s_-]+", "", stem).casefold()


def _google_drive_evidence_query(settings: Mapping[str, str]) -> str:
    """Return a bounded Drive-only query, optionally narrowed to one folder."""

    folder_id = (settings.get("GOOGLE_DRIVE_EVIDENCE_FOLDER_ID", "") or "").strip()
    if not folder_id:
        return "trashed = false"
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,200}", folder_id):
        raise CollectorError("GOOGLE_DRIVE_EVIDENCE_FOLDER_ID 형식이 올바르지 않습니다.")
    return f"'{folder_id}' in parents and trashed = false"


def _google_drive_access_token(settings: Mapping[str, str]) -> str:
    """Use an explicit development override or the deployed AWS-to-Google WIF."""

    token = (settings.get("GOOGLE_DRIVE_ACCESS_TOKEN", "") or "").strip()
    if token:
        return token
    if not (settings.get(google_identity.GOOGLE_APPLICATION_CREDENTIALS, "") or "").strip():
        raise CollectorError("Google Drive 인증 설정이 없습니다.")
    try:
        token, _ = google_identity.access_token((GOOGLE_DRIVE_METADATA_SCOPE,), environment=settings)
    except google_identity.GoogleIdentityError as error:
        raise CollectorError(str(error)) from None
    return token


def _google_drive_document_names(
    settings: Mapping[str, str],
    token: str,
    transport: Transport,
) -> set[str]:
    """List a finite metadata-only Drive scope and return file names only."""

    query = _google_drive_evidence_query(settings)
    page_token: str | None = None
    names: set[str] = set()
    incomplete_search = False
    for _ in range(MAX_PAGES):
        params = {
            "q": query,
            "spaces": "drive",
            "fields": "nextPageToken,incompleteSearch,files(id,name,mimeType,trashed)",
            "pageSize": str(GOOGLE_DRIVE_PAGE_SIZE),
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
        }
        if page_token is not None:
            params["pageToken"] = page_token
        payload = _response(
            HttpRequest(
                "GET",
                f"{GOOGLE_DRIVE_FILES_URL}?{urlencode(params)}",
                {"Accept": "application/json", "Authorization": f"Bearer {token}"},
            ),
            transport,
        )
        files = payload.get("files") if isinstance(payload, dict) else None
        if not isinstance(files, list) or len(files) > GOOGLE_DRIVE_PAGE_SIZE:
            raise CollectorError("Google Drive 파일 목록 응답 형식 또는 항목 제한이 올바르지 않습니다.")
        for item in files:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("name"), str)
                or not isinstance(item.get("mimeType"), str)
                or not isinstance(item.get("trashed"), bool)
            ):
                raise CollectorError("Google Drive 파일 목록의 메타데이터 형식이 올바르지 않습니다.")
            if not item["trashed"] and item["mimeType"] != GOOGLE_DRIVE_FOLDER_MIME_TYPE:
                names.add(item["name"])
        if not isinstance(payload.get("incompleteSearch", False), bool):
            raise CollectorError("Google Drive 파일 목록의 검색 상태 형식이 올바르지 않습니다.")
        incomplete_search = incomplete_search or payload.get("incompleteSearch", False)
        next_token = payload.get("nextPageToken")
        if next_token is None:
            if incomplete_search:
                raise CollectorError("Google Drive 파일 검색이 완료되지 않아 문서 존재 여부를 판정할 수 없습니다.")
            return names
        if not isinstance(next_token, str) or not next_token:
            raise CollectorError("Google Drive 파일 목록의 다음 페이지 형식이 올바르지 않습니다.")
        page_token = next_token
    raise CollectorError("Google Drive 파일 목록 페이지 제한을 초과했습니다.")


def collect_inf_e_02(
    config: Mapping[str, str] | None = None,
    *,
    transport: Transport = _default_transport,
) -> list[dict[str, Any]]:
    """INF-E-02: pass only when both required privacy documents exist in Drive.

    The connector reads Drive file metadata only.  Invalid configuration,
    authorization failures, malformed responses, and incomplete searches stay
    inconclusive; a completed search that lacks either required document fails.
    """

    try:
        settings = _settings(config)
        token = _google_drive_access_token(settings)
        actual_names = {_inf_e_02_document_name(name) for name in _google_drive_document_names(settings, token, transport)}
        missing = [
            name for name in INF_E_02_REQUIRED_DOCUMENTS
            if _inf_e_02_document_name(name) not in actual_names
        ]
        judgment = "failed" if missing else "passed"
        summary = (
            f"Google Drive에서 필수 문서가 없습니다: {', '.join(missing)}."
            if missing
            else "Google Drive에서 개인정보 처리현황표와 정보보호 및 개인정보보호 정책서를 모두 확인했습니다."
        )
        return normalize_observations([_obs(
            "Google Drive",
            "INF-E-02 필수 문서",
            GOOGLE_DRIVE_FILES_URL,
            judgment,
            summary,
            kind="privacy_document_inventory",
        )])
    except CollectorError as error:
        return _inconclusive("Google Drive", GOOGLE_DRIVE_FILES_URL, error)


def _graph_token(config: Mapping[str, str] | None, transport: Transport) -> tuple[str, str]:
    tenant, client_id, secret, base = _config(_settings(config), "ENTRA_TENANT_ID", "ENTRA_CLIENT_ID", "ENTRA_CLIENT_SECRET", "GRAPH_API_URL")
    _https(base)
    token_url = f"https://login.microsoftonline.com/{quote(tenant, safe='')}/oauth2/v2.0/token"
    # Entra identifies Graph by its origin. A versioned API path such as
    # ``/v1.0`` is not part of the resource and is rejected (AADSTS500011).
    parsed = urlparse(base)
    scope = f"{parsed.scheme}://{parsed.netloc}/.default"
    body = urlencode({"client_id": client_id, "client_secret": secret, "scope": scope, "grant_type": "client_credentials"}).encode()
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


def _wazuh_context(settings: Mapping[str, str], name: str) -> ssl.SSLContext:
    bundle = (settings.get(name, "") or "").strip()
    try:
        return ssl.create_default_context(cadata=bundle if "-----BEGIN CERTIFICATE-----" in bundle else None, cafile=None if "-----BEGIN CERTIFICATE-----" in bundle else bundle or None)
    except OSError as error:
        raise CollectorError("Wazuh CA bundle을 읽지 못했습니다.") from error


def _wazuh_window_query(since: datetime, correlatable_only: bool) -> dict[str, Any]:
    window = {"range": {"timestamp": {"gte": since.isoformat().replace("+00:00", "Z")}}}
    if not correlatable_only:
        return window
    # Only alerts that name a source IP or a user can be correlated with a
    # sign-in, so the completeness requirement applies to those alerts only.
    return {"bool": {
        "filter": [window],
        "should": [{"exists": {"field": field}} for field in ("data.srcip", "data.srcuser", "data.dstuser")],
        "minimum_should_match": 1,
    }}


def _wazuh_alerts(config: Mapping[str, str] | None, transport: Transport, since: datetime, *, allow_truncated: bool = False, min_level: int | None = None, correlatable_only: bool = False) -> tuple[str, list[dict[str, Any]], int, int | None]:
    """Read a bounded alert window from the Wazuh *indexer*.

    Returns ``(url, newest alerts, exact total, alerts below min_level)``.
    Correlation needs the complete window and therefore rejects a truncated
    page. A finding-only consumer may pass ``allow_truncated=True``: once one
    alert exists the window is already a failure, and the exact total is still
    reported. ``min_level`` keeps only alerts at or above that rule level; the
    number of lower-level alerts in the same window is returned for context.

    The Wazuh server API manages agents, Syscollector, and FIM. Triggered
    alerts are stored in the ``wazuh-alerts-*`` index and must be queried from
    the indexer API; ``/security/events`` is not an alert-query endpoint.
    """

    settings = _settings(config)
    base, username, password = _config(settings, "WAZUH_INDEXER_URL", "WAZUH_INDEXER_USERNAME", "WAZUH_INDEXER_PASSWORD")
    _https(base)
    basic = base64.b64encode(f"{username}:{password}".encode()).decode()
    url = base.rstrip("/") + "/wazuh-alerts-*/_search"
    query: dict[str, Any] = {
        "size": MAX_ITEMS,
        "track_total_hits": True,
        "sort": [{"timestamp": {"order": "desc"}}],
        "query": _wazuh_window_query(since, correlatable_only),
        "_source": ["id", "timestamp", "agent.id", "agent.name", "rule.id", "rule.level", "rule.description", "data.srcip", "data.srcuser", "data.dstuser"],
    }
    if min_level is not None:
        # post_filter narrows the returned hits and their total; the
        # aggregation still runs on the whole time window.
        query["post_filter"] = {"range": {"rule.level": {"gte": min_level}}}
        # Endpoint liveness: the manager's own alerts (agent 000) do not show
        # that any endpoint is reporting.
        query["aggs"] = {"below_min_level": {"filter": {"bool": {
            "filter": [{"range": {"rule.level": {"lt": min_level}}}],
            "must_not": [{"term": {"agent.id": "000"}}],
        }}}}
    body = json.dumps(query, separators=(",", ":")).encode()
    payload = _response(
        HttpRequest("POST", url, {"Authorization": f"Basic {basic}", "Content-Type": "application/json"}, body, _wazuh_context(settings, "WAZUH_INDEXER_CA_BUNDLE")),
        transport,
    )
    hits = payload.get("hits") if isinstance(payload, dict) else None
    raw_items = hits.get("hits") if isinstance(hits, dict) else None
    total = hits.get("total") if isinstance(hits, dict) else None
    total_value = total.get("value") if isinstance(total, dict) else None
    total_relation = total.get("relation") if isinstance(total, dict) else None
    if (
        not isinstance(raw_items, list)
        or any(not isinstance(item, dict) or not isinstance(item.get("_source"), dict) for item in raw_items)
        or isinstance(total_value, bool)
        or not isinstance(total_value, int)
        or total_value < 0
        or total_relation != "eq"
    ):
        raise CollectorError("Wazuh indexer alert 목록 형식 또는 항목 제한이 올바르지 않습니다.")
    complete = len(raw_items) == total_value and total_value <= MAX_ITEMS
    truncated = total_value > MAX_ITEMS and len(raw_items) == MAX_ITEMS
    if not complete and not (allow_truncated and truncated):
        raise CollectorError("Wazuh indexer alert 목록 형식 또는 항목 제한이 올바르지 않습니다.")
    below: int | None = None
    if min_level is not None:
        aggregations = payload.get("aggregations") if isinstance(payload, dict) else None
        bucket = aggregations.get("below_min_level") if isinstance(aggregations, dict) else None
        count = bucket.get("doc_count") if isinstance(bucket, dict) else None
        below = count if isinstance(count, int) and not isinstance(count, bool) and count >= 0 else None
    return url, [item["_source"] for item in raw_items], total_value, below


def collect_graph_directory_activity(config: Mapping[str, str] | None = None, *, transport: Transport = _default_transport, now: datetime | None = None, window: timedelta = timedelta(hours=24)) -> list[dict[str, Any]]:
    """IEM-C-05: bounded Graph sign-in/directory activity collection."""
    try:
        if window <= timedelta() or window > timedelta(days=7):
            raise CollectorError("수집 시간창은 0~7일이어야 합니다.")
        token, base = _graph_token(config, transport)
        since = _now(now) - window
        since_value = since.isoformat().replace('+00:00', 'Z')
        filter_value = quote(f"createdDateTime ge {since_value}")
        try:
            items = _graph_items(f"{base}/auditLogs/signIns?$filter={filter_value}&$top={MAX_ITEMS}", token, transport)
        except ProviderHTTPError as error:
            if error.status != 403 or error.provider_code != GRAPH_NON_PREMIUM_TENANT_ERROR:
                raise
            # Entra ID Free tenants cannot read sign-in logs through Graph,
            # but directory audit logs remain available for the same window.
            audit_filter = quote(f"activityDateTime ge {since_value}")
            audits = _graph_items(f"{base}/auditLogs/directoryAudits?$filter={audit_filter}&$top={MAX_ITEMS}", token, transport)
            return normalize_observations([_obs("Microsoft Graph directory audits", "Entra tenant", f"{base}/auditLogs/directoryAudits", "inconclusive", f"Entra ID Free 테넌트라 sign-in 로그 API 대신 제한된 시간창의 디렉터리 감사 기록 {len(audits)}건을 읽었습니다. 승인 기준 없이는 통과로 판정하지 않습니다.", kind="directory_audit")])
        return normalize_observations([_obs("Microsoft Graph sign-ins", "Entra tenant", f"{base}/auditLogs/signIns", "inconclusive", f"{len(items)}건의 제한된 시간창 sign-in 기록을 읽었습니다. 승인 기준 없이는 통과로 판정하지 않습니다.", kind="sign_in")] )
    except CollectorError as error:
        return _inconclusive("Microsoft Graph sign-ins", "GRAPH_API_URL", error)


def _bounded_integer(settings: Mapping[str, str], name: str, *, minimum: int, maximum: int) -> int:
    try:
        value = int(settings.get(name, ""))
    except ValueError as error:
        raise CollectorError(f"{name}에 {minimum}~{maximum} 범위의 정수를 설정해야 합니다.") from error
    if not minimum <= value <= maximum:
        raise CollectorError(f"{name}에 {minimum}~{maximum} 범위의 정수를 설정해야 합니다.")
    return value


def _iem_c_06_min_level(settings: Mapping[str, str]) -> int:
    if not (settings.get("IEM_C06_MIN_RULE_LEVEL", "") or "").strip():
        return IEM_C06_DEFAULT_MIN_RULE_LEVEL
    return _bounded_integer(settings, "IEM_C06_MIN_RULE_LEVEL", minimum=1, maximum=16)


def _alert_rule(alert: Mapping[str, Any]) -> tuple[str, int | None, str]:
    rule = alert.get("rule")
    if not isinstance(rule, Mapping):
        return "unknown", None, ""
    level = rule.get("level")
    level = level if isinstance(level, int) and not isinstance(level, bool) else None
    description = rule.get("description")
    return str(rule.get("id") or "unknown"), level, description.strip()[:100] if isinstance(description, str) else ""


def collect_wazuh_endpoint_alerts(config: Mapping[str, str] | None = None, *, transport: Transport = _default_transport, now: datetime | None = None, window: timedelta = timedelta(hours=24)) -> list[dict[str, Any]]:
    """IEM-C-06: high-risk Wazuh-indexer endpoint alerts, grouped by agent and rule.

    The published criterion is "no high-risk endpoint alert, or each one is
    linked to a recorded response/exception". Lower-level alerts (SCA results,
    package/port changes, session notices) stay in Wazuh and are only counted.
    One observation per agent × rule keeps a busy window readable instead of
    storing hundreds of identical rows.
    """
    try:
        if window <= timedelta() or window > timedelta(days=7):
            raise CollectorError("수집 시간창은 0~7일이어야 합니다.")
        # Resolve connector settings once; the resolved mapping is then passed
        # as explicit config so secrets are not read twice per collection.
        settings = _settings(config)
        min_level = _iem_c_06_min_level(settings)
        url, alerts, total, below = _wazuh_alerts(settings, transport, _now(now) - window, allow_truncated=True, min_level=min_level)
        groups: dict[tuple[str, str], dict[str, Any]] = {}
        for alert in alerts:
            agent = alert.get("agent")
            target = str((agent.get("name") or agent.get("id")) if isinstance(agent, Mapping) and (agent.get("name") or agent.get("id")) else "endpoint")
            rule_id, level, description = _alert_rule(alert)
            group = groups.setdefault((target, rule_id), {"count": 0, "level": None, "description": ""})
            group["count"] += 1
            if level is not None and (group["level"] is None or level > group["level"]):
                group["level"] = level
            group["description"] = group["description"] or description
        results = []
        if total > len(alerts):
            results.append(_obs("Wazuh indexer alerts", "Wazuh indexer", url, "failed", f"시간창 내 고위험(L{min_level} 이상) endpoint alert 총 {total}건 중 최근 {len(alerts)}건을 규칙별로 기록했습니다.", kind="endpoint_alert"))
        ordered = sorted(groups.items(), key=lambda item: (-item[1]["count"], item[0]))
        if len(ordered) > IEM_C06_MAX_RULE_GROUPS:
            results.append(_obs("Wazuh indexer alerts", "Wazuh indexer", url, "failed", f"고위험 alert 규칙 그룹 {len(ordered)}개 중 건수 상위 {IEM_C06_MAX_RULE_GROUPS}개만 기록했습니다.", kind="endpoint_alert"))
        for (target, rule_id), group in ordered[:IEM_C06_MAX_RULE_GROUPS]:
            level = f"L{group['level']}" if group["level"] is not None else "레벨 미상"
            detail = f": {group['description']}" if group["description"] else ""
            results.append(_obs(
                "Wazuh indexer alerts", target, f"{url}#rule.id={quote(rule_id, safe='')}", "failed",
                f"시간창 내 고위험 endpoint alert {group['count']}건 (rule {rule_id}, {level}){detail}",
                finding_id=f"{target}:{rule_id}", kind="endpoint_alert",
            ))
        if not results and not below:
            # No alert of any level in 24 hours means the indexer received
            # nothing, not that endpoints were quiet.
            results.append(_obs("Wazuh indexer alerts", "Wazuh indexer", url, "inconclusive", "제한된 시간창에 어떤 레벨의 alert도 없어 endpoint 이벤트가 수집되고 있는지 확인하지 못했습니다. 고위험 alert 부재를 통과로 보지 않습니다.", kind="endpoint_alert"))
        elif not results:
            results.append(_obs("Wazuh indexer alerts", "Wazuh indexer", url, "passed", f"제한된 시간창에 고위험(L{min_level} 이상) endpoint alert가 없습니다. 기준 미만 alert {below}건은 판정에서 제외했습니다.", kind="endpoint_alert"))
        return normalize_observations(results)
    except CollectorError as error:
        return _inconclusive("Wazuh indexer alerts", "WAZUH_INDEXER_URL", error)


def wazuh_alert_window(
    config: Mapping[str, str] | None = None,
    *,
    transport: Transport = _default_transport,
    since: datetime,
    min_level: int,
) -> tuple[str, list[dict[str, Any]]]:
    """Return the complete window of correlatable Wazuh alerts at or above ``min_level``.

    Only alerts with a source IP or user are returned.  IEM-C-01 correlates these alerts with AWS sign-in events.  Correlation
    needs every alert in the window, so a window above the page limit raises
    ``CollectorError`` instead of returning a partial list.
    """

    url, alerts, _total, _below = _wazuh_alerts(config, transport, since, min_level=min_level, correlatable_only=True)
    return url, alerts


def _iem_c_07_max_age(settings: Mapping[str, str]) -> timedelta:
    if not (settings.get("IEM_C07_MAX_EVENT_AGE_HOURS", "") or "").strip():
        return timedelta(hours=IEM_C07_DEFAULT_MAX_EVENT_AGE_HOURS)
    return timedelta(hours=_bounded_integer(settings, "IEM_C07_MAX_EVENT_AGE_HOURS", minimum=1, maximum=168))


def _graph_time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.astimezone(UTC) if parsed.tzinfo else None
    except (ValueError, OverflowError):
        return None


def _graph_freshness(settings: Mapping[str, str], transport: Transport, since: datetime, now: datetime, max_age: timedelta) -> dict[str, Any]:
    """Return one Graph freshness observation from a single bounded page.

    Entra ID Free tenants cannot read sign-in logs; their directory audit log
    is the event source instead.  A quiet tenant can legitimately have no
    records in the window, so an empty window is inconclusive, never passed.
    """

    token, base = _graph_token(settings, transport)
    since_value = since.isoformat().replace("+00:00", "Z")
    source, endpoint, field = "Microsoft Graph sign-ins", "/auditLogs/signIns", "createdDateTime"
    try:
        payload = _response(HttpRequest("GET", f"{base}{endpoint}?$filter={quote(f'{field} ge {since_value}')}&$top=1", {"Authorization": f"Bearer {token}"}), transport)
    except ProviderHTTPError as error:
        if error.status != 403 or error.provider_code != GRAPH_NON_PREMIUM_TENANT_ERROR:
            raise
        source, endpoint, field = "Microsoft Graph directory audits", "/auditLogs/directoryAudits", "activityDateTime"
        payload = _response(HttpRequest("GET", f"{base}{endpoint}?$filter={quote(f'{field} ge {since_value}')}&$top=1", {"Authorization": f"Bearer {token}"}), transport)
    values = payload.get("value") if isinstance(payload, dict) else None
    if not isinstance(values, list) or any(not isinstance(item, dict) for item in values):
        raise CollectorError("Microsoft Graph 목록 형식이 올바르지 않습니다.")
    reference = f"{base}{endpoint}"
    hours = int(max_age.total_seconds() // 3600)
    if not values:
        return _obs(source, "Entra tenant", reference, "inconclusive", f"최근 {hours}시간 안의 기록이 없어 이 event source가 기록을 만들고 있는지 확인하지 못했습니다.", kind="freshness")
    observed = _graph_time(values[0].get(field))
    # The query already bounds the window; the timestamp is re-checked so a
    # provider that ignores the filter cannot turn an old record into a pass.
    if observed is None or observed > now + timedelta(minutes=5) or now - observed > max_age:
        return _obs(source, "Entra tenant", reference, "inconclusive", f"반환된 기록의 {field} 시각이 최신성 기준 {hours}시간 안에 있는지 확인하지 못했습니다.", kind="freshness")
    return _obs(source, "Entra tenant", reference, "passed", f"최신성 기준 {hours}시간 안의 기록({observed.isoformat(timespec='minutes').replace('+00:00', 'Z')})이 있습니다.", kind="freshness")


def _wazuh_freshness(settings: Mapping[str, str], transport: Transport, since: datetime, now: datetime, max_age: timedelta) -> dict[str, Any]:
    """Return the Wazuh indexer's newest alert time across all rule levels.

    Connected agents emit low-level alerts (SCA, syscheck, session notices)
    continuously, so an empty or stale alert index means ingestion stopped:
    log availability is not achieved, which is a failure, not an absence of
    incidents.  The query is deliberately not limited to the window, so a
    stale index reports when its last alert arrived.
    """

    base, username, password = _config(settings, "WAZUH_INDEXER_URL", "WAZUH_INDEXER_USERNAME", "WAZUH_INDEXER_PASSWORD")
    _https(base)
    basic = base64.b64encode(f"{username}:{password}".encode()).decode()
    url = base.rstrip("/") + "/wazuh-alerts-*/_search"
    query = {
        "size": 1,
        "track_total_hits": False,
        "sort": [{"timestamp": {"order": "desc"}}],
        # The manager monitors itself (agent 000); only endpoint alerts show
        # that the logs IEM-C-07 depends on are arriving.
        "query": {"bool": {"must_not": [{"term": {"agent.id": "000"}}]}},
        "aggs": {"in_window": {"filter": {"range": {"timestamp": {"gte": since.isoformat().replace("+00:00", "Z")}}}}},
        "_source": ["timestamp"],
    }
    payload = _response(
        HttpRequest("POST", url, {"Authorization": f"Basic {basic}", "Content-Type": "application/json"}, json.dumps(query, separators=(",", ":")).encode(), _wazuh_context(settings, "WAZUH_INDEXER_CA_BUNDLE")),
        transport,
    )
    hits = payload.get("hits") if isinstance(payload, dict) else None
    items = hits.get("hits") if isinstance(hits, dict) else None
    aggregations = payload.get("aggregations") if isinstance(payload, dict) else None
    bucket = aggregations.get("in_window") if isinstance(aggregations, dict) else None
    count = bucket.get("doc_count") if isinstance(bucket, dict) else None
    count = count if isinstance(count, int) and not isinstance(count, bool) and count >= 0 else None
    if not isinstance(items, list):
        raise CollectorError("Wazuh indexer alert 응답 형식이 올바르지 않습니다.")
    hours = int(max_age.total_seconds() // 3600)
    if not items:
        return _obs("Wazuh indexer alerts", "Wazuh indexer", url, "failed", "Wazuh indexer에 endpoint alert가 하나도 없습니다(manager 자체 alert 제외). 수집이 동작하지 않으므로 통과로 볼 수 없습니다.", kind="freshness")
    source = items[0].get("_source") if isinstance(items[0], dict) else None
    observed = _graph_time(source.get("timestamp")) if isinstance(source, dict) else None
    if observed is None or observed > now + timedelta(minutes=5):
        return _obs("Wazuh indexer alerts", "Wazuh indexer", url, "inconclusive", "최신 alert의 timestamp를 해석하지 못해 최신성을 판정하지 못했습니다.", kind="freshness")
    latest = observed.isoformat(timespec="minutes").replace("+00:00", "Z")
    if now - observed > max_age:
        return _obs("Wazuh indexer alerts", "Wazuh indexer", url, "failed", f"마지막 alert가 {latest}에 들어온 뒤 최신성 기준 {hours}시간 동안 새 alert가 없습니다. 수집 중단을 의심해야 합니다.", kind="freshness")
    counted = f"alert {count}건이 들어왔고 " if count is not None else ""
    return _obs("Wazuh indexer alerts", "Wazuh indexer", url, "passed", f"최신성 기준 {hours}시간 안에 {counted}최신 alert는 {latest}입니다.", kind="freshness")


def collect_event_source_freshness(config: Mapping[str, str] | None = None, *, transport: Transport = _default_transport, now: datetime | None = None) -> list[dict[str, Any]]:
    """IEM-C-07: each event source must hold a record newer than the threshold.

    A source passes on the timestamp of its newest record.  An API that merely
    answers, or answers with nothing, is not evidence that logs are being
    generated and made available.
    """

    try:
        settings = _settings(config)
        _config(settings, "ENTRA_TENANT_ID", "ENTRA_CLIENT_ID", "ENTRA_CLIENT_SECRET", "GRAPH_API_URL", "WAZUH_INDEXER_URL", "WAZUH_INDEXER_USERNAME", "WAZUH_INDEXER_PASSWORD")
        max_age = _iem_c_07_max_age(settings)
    except CollectorError as error:
        return _inconclusive("Graph + Wazuh freshness", "GRAPH_API_URL|WAZUH_INDEXER_URL", error)
    current = _now(now)
    since = current - max_age
    results: list[dict[str, Any]] = []
    for name, reference, read in (
        ("Microsoft Graph sign-ins", "GRAPH_API_URL", _graph_freshness),
        ("Wazuh indexer alerts", "WAZUH_INDEXER_URL", _wazuh_freshness),
    ):
        try:
            results.append(read(settings, transport, since, current, max_age))
        except CollectorError as error:
            results.extend(_inconclusive(name, reference, error))
        except Exception:  # Never let one provider fault raise or pass.
            results.extend(_inconclusive(name, reference, CollectorError("외부 API 응답을 처리하지 못했습니다.")))
    return normalize_observations(results)
