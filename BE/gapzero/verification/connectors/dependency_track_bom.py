"""Keep the Dependency-Track project's BOM equal to the deployed image's SBOM.

The 2026-10-06 evaluation found the Dependency-Track project holding 8 of the
deployed application's 213 packages, so its "no finding" said nothing about
the rest.  The Chibbo scanner now writes a CycloneDX SBOM of the image the ECS
service runs, converted from the same Trivy scan that TVM-C-01 judges
(``exports/trivy/chibbo/sbom-latest.cdx.json``).  Dependency-Track is reachable
only from the GapZer0 runtime, so the snapshot worker uploads that SBOM here,
once per new object, before it collects.

Nothing here judges a control.  An upload that cannot happen is reported by
the worker; the Dependency-Track rows stay inconclusive until the project
holds a fresh, analysed BOM covering the image (``vulnerability_supplier``).
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import json
import socket
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import HTTPSHandler, Request, build_opener, urlopen

from botocore.exceptions import BotoCoreError, ClientError

from gapzero.verification.connectors import image_vulnerability, vulnerability_supplier as supplier


# Names this sync in the worker output; it is not an observation source.
NAME = "Dependency-Track BOM"
DEFAULT_SBOM_KEY = "exports/trivy/chibbo/sbom-latest.cdx.json"
SBOM_MAX_BYTES = 20 * 1024 * 1024
UPLOAD_TIMEOUT_SECONDS = 60
# The newest CycloneDX version this Dependency-Track release is known to
# accept.  Trivy 0.75 writes 1.7 without any 1.7-only field, so a rejected
# 1.7 document is retried once as 1.6.
FALLBACK_SPEC_VERSION = "1.6"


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


def _head_sbom(client: Any, bucket: str, key: str) -> tuple[str | None, datetime]:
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


def _get_sbom(client: Any, bucket: str, key: str, version: str | None) -> tuple[bytes, str]:
    try:
        body = client.get_object(Bucket=bucket, Key=key, **({"VersionId": version} if version else {}))["Body"]
        try:
            raw = body.read(SBOM_MAX_BYTES + 1)
        finally:
            close = getattr(body, "close", None)
            if callable(close):
                close()
    except (BotoCoreError, ClientError, OSError, ValueError, KeyError, TypeError) as error:
        raise BomSyncError("SBOM 객체를 읽지 못했습니다.") from error
    if not isinstance(raw, bytes) or len(raw) > SBOM_MAX_BYTES:
        raise BomSyncError("SBOM 크기가 허용 한도를 초과했습니다.")
    return raw, f"s3://{bucket}/{key}" + (f"?versionId={quote(version, safe='')}" if version else "")


def _validated(raw: bytes, artifact: str) -> tuple[dict[str, Any], int]:
    try:
        document = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise BomSyncError("SBOM이 JSON 형식이 아닙니다.") from error
    subject = (document.get("metadata") or {}).get("component") if isinstance(document, dict) else None
    components = document.get("components") if isinstance(document, dict) else None
    if document.get("bomFormat") != "CycloneDX" or not isinstance(components, list) or not components:
        raise BomSyncError("SBOM이 구성요소를 담은 CycloneDX 문서가 아닙니다.")
    if not isinstance(subject, dict) or subject.get("name") != artifact:
        # TVM-C-01 compares the project with this report's packages; an SBOM
        # of another image would never cover them.
        raise BomSyncError("SBOM이 배포 이미지 Trivy 보고서와 같은 이미지(digest)를 가리키지 않습니다.")
    return document, len(components)


class _HttpStatus(Exception):
    def __init__(self, code: int):
        super().__init__(code)
        self.code = code


def _put_bom(base: str, key: str, project: str, document: Mapping[str, Any], *, transport: Callable[..., Any]) -> Any:
    body = json.dumps({
        "project": project,
        "bom": base64.b64encode(json.dumps(document, separators=(",", ":")).encode("utf-8")).decode("ascii"),
    }).encode("utf-8")
    request = Request(
        f"{base}/api/v1/bom", data=body, method="PUT",
        headers={"Accept": "application/json", "Content-Type": "application/json", "X-Api-Key": key},
    )
    original = urlparse(request.full_url)
    try:
        if transport is urlopen:
            handlers: list[Any] = [supplier._NoRedirect()]
            if (context := supplier._dependency_track_ssl_context()) is not None:
                handlers.append(HTTPSHandler(context=context))
            response = build_opener(*handlers).open(request, timeout=UPLOAD_TIMEOUT_SECONDS)
        else:
            response = transport(request, timeout=UPLOAD_TIMEOUT_SECONDS)
        with response:
            final = urlparse(response.geturl() if hasattr(response, "geturl") else request.full_url)
            if final.scheme != "https" or final.hostname != original.hostname:
                raise BomSyncError("Dependency-Track 응답이 다른 호스트에서 왔습니다.")
            payload = response.read(supplier.MAX_BYTES + 1)
    except HTTPError as error:
        raise _HttpStatus(error.code) from error
    except (URLError, socket.timeout, TimeoutError) as error:
        raise BomSyncError("Dependency-Track에 연결하지 못했습니다.") from error
    except supplier.ConnectorError as error:
        raise BomSyncError(str(error)) from error
    try:
        return json.loads(payload.decode("utf-8")) if payload else {}
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}


def _upload(base: str, key: str, project: str, document: dict[str, Any], *, transport: Callable[..., Any]) -> tuple[Any, str]:
    spec = str(document.get("specVersion") or "")
    try:
        return _put_bom(base, key, project, document, transport=transport), spec
    except _HttpStatus as status:
        if status.code in {401, 403}:
            raise BomSyncError(
                "Dependency-Track API 키에 BOM_UPLOAD 권한이 없습니다. "
                "DEPENDENCY_TRACK_BOM_UPLOAD_API_KEY에 BOM_UPLOAD 권한 키를 설정하세요."
            ) from status
        newer = tuple(int(part) for part in spec.split(".") if part.isdigit()) > (1, 6)
        if status.code != 400 or not newer:
            raise BomSyncError(f"Dependency-Track이 BOM 업로드에 HTTP {status.code}를 반환했습니다.") from status
    downgraded = {**document, "specVersion": FALLBACK_SPEC_VERSION}
    if "$schema" in downgraded:
        downgraded["$schema"] = f"http://cyclonedx.org/schema/bom-{FALLBACK_SPEC_VERSION}.schema.json"
    try:
        return _put_bom(base, key, project, downgraded, transport=transport), FALLBACK_SPEC_VERSION
    except _HttpStatus as status:
        raise BomSyncError(f"Dependency-Track이 BOM 업로드에 HTTP {status.code}를 반환했습니다(CycloneDX {spec}, {FALLBACK_SPEC_VERSION} 모두).") from status


def sync(
    config: Mapping[str, str] | None = None,
    *,
    s3_client: Any | None = None,
    transport: Callable[..., Any] = urlopen,
) -> dict[str, Any]:
    """Upload the deployed image's SBOM when the project's BOM predates it.

    Returns ``{"source", "status", ...}`` with status ``not_configured``
    (no Dependency-Track project), ``current`` (the project's last import is
    not older than the SBOM object), ``uploaded`` or ``unavailable``
    (``error`` says why).  Dependency-Track analyses the upload
    asynchronously; TVM-C-01 waits for that analysis.
    """

    try:
        base = supplier._optional_configured("DEPENDENCY_TRACK_URL")
        project = supplier._optional_configured("DEPENDENCY_TRACK_PROJECT_UUID")
        if not base or not project:
            return _result("not_configured")
        key = supplier._optional_configured("DEPENDENCY_TRACK_BOM_UPLOAD_API_KEY") or supplier._optional_configured("DEPENDENCY_TRACK_API_KEY")
        if not key:
            return _result("not_configured")
        base = supplier._https_url(base, "Dependency-Track URL").rstrip("/")
        settings = image_vulnerability._settings(config)
        bucket, object_key = _sbom_location(settings)
        client = s3_client or image_vulnerability._s3_client(settings)
        details = supplier._dependency_track_get_json(
            f"{base}/api/v1/project/{quote(project, safe='')}", {"X-Api-Key": key}, transport=transport,
        )
        if not isinstance(details, dict):
            raise BomSyncError("Dependency-Track project 응답 형식이 올바르지 않습니다.")
        imported = supplier._epoch_ms(details.get("lastBomImport"))
        version, modified = _head_sbom(client, bucket, object_key)
        if imported is not None and imported >= modified:
            # Checked every run with one HEAD; the object is read only when new.
            return _result("current", last_bom_import=imported.isoformat().replace("+00:00", "Z"))
        raw, reference = _get_sbom(client, bucket, object_key, version)
        report = image_vulnerability.read_report(settings, s3_client=client)
        document, components = _validated(raw, report.artifact)
        response, spec = _upload(base, key, project, document, transport=transport)
        token = response.get("token") if isinstance(response, dict) else None
        return _result(
            "uploaded", sbom=reference, components=components, spec_version=spec,
            **({"token": token} if isinstance(token, str) and token else {}),
        )
    except (BomSyncError, supplier.ConnectorError, image_vulnerability.CollectorError) as error:
        return _result("unavailable", error=str(error)[:300])
