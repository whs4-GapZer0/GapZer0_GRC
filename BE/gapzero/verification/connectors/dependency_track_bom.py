"""Keep the Dependency-Track project's BOM equal to the deployed image's SBOM.

The 2026-10-06 evaluation found the Dependency-Track project holding 8 of the
deployed application's 213 packages, so its "no finding" said nothing about
the rest.  The Chibbo scanner now writes a CycloneDX SBOM of the image the ECS
service runs, converted from the same Trivy scan that TVM-C-01 judges
(``exports/trivy/chibbo/sbom-latest.cdx.json``).  Dependency-Track is reachable
only from the GapZer0 runtime, so the snapshot worker uploads that SBOM here,
once per SBOM object version, before it collects.

Nothing here judges a control.  An upload that cannot happen is reported by
the worker; the Dependency-Track rows stay inconclusive until the project
holds a fresh, analysed BOM covering the image (``vulnerability_supplier``).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import http.client
import json
import socket
import ssl
from typing import Any, Callable, Mapping
import uuid
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import HTTPSHandler, Request, build_opener, urlopen

from botocore.exceptions import BotoCoreError, ClientError

from gapzero.verification.connectors import image_vulnerability, vulnerability_supplier as supplier


# Names this sync in the worker output; it is not an observation source.
NAME = "Dependency-Track BOM"
DEFAULT_SBOM_KEY = "exports/trivy/chibbo/sbom-latest.cdx.json"
# What GapZer0 last uploaded, so a BOM Dependency-Track failed to import is
# not uploaded again every 15 minutes (a failed import leaves
# ``lastBomImport`` unchanged).
STATE_KEY = "exports/dependency-track/chibbo/upload-state.json"
SBOM_MAX_BYTES = 20 * 1024 * 1024
RESPONSE_MAX_BYTES = 64 * 1024
TIMEOUT_SECONDS = 10
UPLOAD_TIMEOUT_SECONDS = 60
# Dependency-Track imports a BOM asynchronously; after this long without a
# newer ``lastBomImport`` the upload is reported as not imported.
IMPORT_GRACE = timedelta(hours=1)


class BomSyncError(Exception):
    """A display-safe reason the SBOM was not uploaded."""


def _result(status: str, **detail: Any) -> dict[str, Any]:
    return {"source": NAME, "status": status, **detail}


def _sbom_location(settings: Mapping[str, str]) -> tuple[str, str]:
    uri = (settings.get("DEPENDENCY_TRACK_SBOM_S3_URI", "") or "").strip()
    if uri:
        parsed = urlparse(uri)
        key = parsed.path.lstrip("/")
        if parsed.scheme != "s3" or not parsed.netloc or not key or key.endswith("/") or parsed.query or parsed.fragment:
            raise BomSyncError("DEPENDENCY_TRACK_SBOM_S3_URI는 s3://bucket/key.json 형식이어야 합니다.")
        return parsed.netloc, key
    bucket = (settings.get("EVIDENCE_BUCKET", "") or "").strip()
    if not bucket:
        raise BomSyncError("SBOM 위치 설정이 없습니다. EVIDENCE_BUCKET 또는 DEPENDENCY_TRACK_SBOM_S3_URI를 설정하세요.")
    return bucket, DEFAULT_SBOM_KEY


def _ssl_context(settings: Mapping[str, str]) -> ssl.SSLContext | None:
    bundle = (settings.get("DEPENDENCY_TRACK_CA_BUNDLE", "") or "").strip()
    if not bundle:
        return None
    try:
        return ssl.create_default_context(cadata=bundle)
    except ssl.SSLError as error:
        raise BomSyncError("DEPENDENCY_TRACK_CA_BUNDLE이 올바른 PEM이 아닙니다.") from error


def _problem(error: HTTPError) -> str:
    """A bounded ``title``/``detail`` of a problem+json error body, if any."""

    try:
        body = json.loads(error.read(RESPONSE_MAX_BYTES).decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError, AttributeError, TypeError):
        return ""
    finally:
        error.close()
    if not isinstance(body, dict):
        return ""
    text = " ".join(str(body[field]) for field in ("title", "detail") if isinstance(body.get(field), str))
    return f" ({text[:200]})" if text else ""


def _send(request: Request, *, transport: Callable[..., Any], context: ssl.SSLContext | None, timeout: int) -> Any:
    """Send one request and return its JSON (``{}`` when empty)."""

    original = urlparse(request.full_url)
    try:
        if transport is urlopen:
            handlers: list[Any] = [supplier._NoRedirect()]
            if context is not None:
                handlers.append(HTTPSHandler(context=context))
            response = build_opener(*handlers).open(request, timeout=timeout)
        else:
            response = transport(request, timeout=timeout)
        with response:
            final = urlparse(response.geturl() if hasattr(response, "geturl") else request.full_url)
            if final.scheme != "https" or final.hostname != original.hostname:
                raise BomSyncError("Dependency-Track 응답이 다른 호스트에서 왔습니다.")
            payload = response.read(RESPONSE_MAX_BYTES + 1)
    except HTTPError as error:
        reason = {
            401: "API 키가 거부되었습니다",
            403: "API 키에 필요한 권한(조회 VIEW_PORTFOLIO, 업로드 BOM_UPLOAD) 또는 project 접근 권한이 없습니다",
            404: "project를 찾지 못했습니다",
        }.get(error.code, f"HTTP {error.code}를 반환했습니다")
        raise BomSyncError(f"Dependency-Track {request.get_method()} {original.path}: {reason}{_problem(error)}.") from error
    except supplier.ConnectorError as error:
        raise BomSyncError(str(error)) from error
    except (URLError, socket.timeout, TimeoutError, http.client.HTTPException, ConnectionError) as error:
        raise BomSyncError("Dependency-Track에 연결하지 못했거나 응답이 끊겼습니다.") from error
    if len(payload) > RESPONSE_MAX_BYTES:
        raise BomSyncError("Dependency-Track 응답이 크기 한도를 넘었습니다.")
    try:
        return json.loads(payload.decode("utf-8")) if payload else {}
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise BomSyncError("Dependency-Track 응답이 JSON이 아닙니다.") from error


def _head(client: Any, bucket: str, key: str) -> tuple[str | None, datetime]:
    try:
        head = client.head_object(Bucket=bucket, Key=key)
    except (BotoCoreError, ClientError, OSError, ValueError) as error:
        raise BomSyncError("SBOM 객체를 찾거나 읽지 못했습니다.") from error
    modified = head.get("LastModified")
    if not isinstance(modified, datetime):
        raise BomSyncError("SBOM 객체의 수정 시각을 읽지 못했습니다.")
    if int(head.get("ContentLength") or 0) > SBOM_MAX_BYTES:
        raise BomSyncError("SBOM 크기가 허용 한도를 초과했습니다.")
    version = head.get("VersionId")
    return (version if isinstance(version, str) and version else None), modified.astimezone(timezone.utc)


def _get(client: Any, bucket: str, key: str, version: str | None, limit: int) -> bytes:
    try:
        body = client.get_object(Bucket=bucket, Key=key, **({"VersionId": version} if version else {}))["Body"]
        try:
            raw = body.read(limit + 1)
        finally:
            close = getattr(body, "close", None)
            if callable(close):
                close()
    except (BotoCoreError, ClientError, OSError, ValueError, KeyError, TypeError) as error:
        raise BomSyncError("S3 객체를 읽지 못했습니다.") from error
    if not isinstance(raw, bytes) or len(raw) > limit:
        raise BomSyncError("S3 객체 크기가 허용 한도를 초과했습니다.")
    return raw


def _last_upload(client: Any, bucket: str) -> Mapping[str, Any]:
    """The previous upload record; an absent or unreadable record is none."""

    try:
        state = json.loads(_get(client, bucket, STATE_KEY, None, RESPONSE_MAX_BYTES).decode("utf-8"))
    except (BomSyncError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return state if isinstance(state, dict) else {}


def _record_upload(client: Any, bucket: str, state: Mapping[str, Any]) -> None:
    try:
        client.put_object(
            Bucket=bucket, Key=STATE_KEY, Body=json.dumps(state).encode("utf-8"),
            ContentType="application/json", ServerSideEncryption="AES256",
        )
    except (BotoCoreError, ClientError, OSError, ValueError) as error:
        raise BomSyncError("SBOM은 올렸지만 업로드 기록을 저장하지 못했습니다. 다음 실행에서 다시 올립니다.") from error


def _validated(raw: bytes, artifact: str) -> int:
    try:
        document = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise BomSyncError("SBOM이 JSON 형식이 아닙니다.") from error
    subject = (document.get("metadata") or {}).get("component") if isinstance(document, dict) else None
    components = document.get("components") if isinstance(document, dict) else None
    if not isinstance(document, dict) or document.get("bomFormat") != "CycloneDX" or not isinstance(components, list) or not components:
        raise BomSyncError("SBOM이 구성요소를 담은 CycloneDX 문서가 아닙니다.")
    if not isinstance(subject, dict) or subject.get("name") != artifact:
        # TVM-C-01 compares the project with this report's packages; an SBOM
        # of another image would never cover them.  Right after a scan this
        # can also be the moment between the SBOM and the report being written.
        raise BomSyncError("SBOM이 배포 이미지 Trivy 보고서와 같은 이미지(digest)를 가리키지 않습니다.")
    return len(components)


def _multipart(project: str, raw: bytes) -> tuple[bytes, str]:
    """``project`` and ``bom`` form fields: the SBOM bytes as stored, no base64 limit."""

    boundary = f"gapzero-{uuid.uuid4().hex}"
    head = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"project\"\r\n\r\n{project}\r\n"
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"bom\"; filename=\"sbom.cdx.json\"\r\n"
        "Content-Type: application/vnd.cyclonedx+json\r\n\r\n"
    ).encode("utf-8")
    return head + raw + f"\r\n--{boundary}--\r\n".encode("utf-8"), f"multipart/form-data; boundary={boundary}"


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def sync(
    config: Mapping[str, str] | None = None,
    *,
    s3_client: Any | None = None,
    transport: Callable[..., Any] = urlopen,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Upload the deployed image's SBOM once per object version.

    Returns ``{"source", "status", ...}`` with status ``not_configured``,
    ``current`` (the project's last import is not older than the SBOM),
    ``uploaded``, ``processing`` (uploaded, not imported yet) or
    ``unavailable`` (``error`` says why; that includes an upload
    Dependency-Track has not imported within :data:`IMPORT_GRACE`, which is
    not uploaded again; the next SBOM version is).  The project is read with
    ``DEPENDENCY_TRACK_API_KEY`` (VIEW_PORTFOLIO); the upload uses
    ``DEPENDENCY_TRACK_BOM_UPLOAD_API_KEY`` (BOM_UPLOAD) when set, so the key
    the collectors read with needs no write permission.
    """

    at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    try:
        settings = image_vulnerability._settings(config)
        base = (settings.get("DEPENDENCY_TRACK_URL", "") or "").strip()
        project = (settings.get("DEPENDENCY_TRACK_PROJECT_UUID", "") or "").strip()
        read_key = (settings.get("DEPENDENCY_TRACK_API_KEY", "") or "").strip()
        upload_key = (settings.get("DEPENDENCY_TRACK_BOM_UPLOAD_API_KEY", "") or "").strip() or read_key
        if not base or not project or not read_key:
            return _result("not_configured")
        base = supplier._https_url(base, "Dependency-Track URL").rstrip("/")
        context = _ssl_context(settings)
        bucket, key = _sbom_location(settings)
        client = s3_client or image_vulnerability._s3_client(settings)

        details = _send(
            Request(f"{base}/api/v1/project/{quote(project, safe='')}", headers={"Accept": "application/json", "X-Api-Key": read_key}),
            transport=transport, context=context, timeout=TIMEOUT_SECONDS,
        )
        if not isinstance(details, dict):
            raise BomSyncError("Dependency-Track project 응답 형식이 올바르지 않습니다.")
        imported = supplier._epoch_ms(details.get("lastBomImport"))
        version, modified = _head(client, bucket, key)
        if imported is not None and imported >= modified:
            return _result("current", last_bom_import=_iso(imported))

        state_bucket = (settings.get("EVIDENCE_BUCKET", "") or "").strip() or bucket
        previous = _last_upload(client, state_bucket)
        if version and previous.get("version_id") == version and previous.get("project") == project:
            uploaded = image_vulnerability._time(previous.get("uploaded_at"))
            if uploaded is not None and at - uploaded < IMPORT_GRACE:
                return _result("processing", uploaded_at=previous.get("uploaded_at"))
            raise BomSyncError(
                "Dependency-Track이 올린 SBOM을 가져오지 않았습니다(BOM 처리 실패 가능). "
                "같은 SBOM은 다시 올리지 않고, 다음 스캔의 SBOM부터 다시 올립니다."
            )

        raw = _get(client, bucket, key, version, SBOM_MAX_BYTES)
        report = image_vulnerability.read_report(settings, s3_client=client)
        components = _validated(raw, report.artifact)
        body, content_type = _multipart(project, raw)
        response = _send(
            Request(f"{base}/api/v1/bom", data=body, method="POST",
                    headers={"Accept": "application/json", "Content-Type": content_type, "X-Api-Key": upload_key}),
            transport=transport, context=context, timeout=UPLOAD_TIMEOUT_SECONDS,
        )
        token = response.get("token") if isinstance(response, dict) and isinstance(response.get("token"), str) else None
        reference = f"s3://{bucket}/{key}" + (f"?versionId={quote(version, safe='')}" if version else "")
        if version:
            _record_upload(client, state_bucket, {
                "project": project, "version_id": version, "sbom": reference, "token": token, "uploaded_at": _iso(at),
            })
        return _result("uploaded", sbom=reference, components=components, **({"token": token} if token else {}))
    except (BomSyncError, supplier.ConnectorError, image_vulnerability.CollectorError) as error:
        return _result("unavailable", error=str(error)[:300])
    except Exception as error:  # noqa: BLE001 - never echo an unexpected message: it may carry a header value
        return _result("unavailable", error=f"예상하지 못한 오류로 SBOM을 올리지 못했습니다({type(error).__name__}).")
