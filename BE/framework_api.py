"""HTTP contract for the read-only framework catalog.

The reader is injected by the application composition root, not selected by a
request. No FE fixture or in-memory catalog is used as a runtime fallback.
"""

from __future__ import annotations

import base64
import binascii
import re
from dataclasses import dataclass
from typing import Any, Callable, Protocol

from flask import current_app, jsonify, request


FRAMEWORK_ID = re.compile(r"04[0-9]{10}\Z")
RELEASE_ID = re.compile(r"05[0-9]{10}\Z")


@dataclass(frozen=True)
class CatalogAccess:
    """Verified server-side context, supplied by authentication middleware.

    allowed_instance_ids limits operational counts to the caller's authorized
    instances. An empty tuple means no authorized instances, never all of them.
    """

    organization_id: str
    allowed_instance_ids: tuple[str, ...]


class FrameworkReader(Protocol):
    def list_frameworks(
        self, access: CatalogAccess, *, after: str | None, limit: int
    ) -> list[dict[str, Any]]:
        """Return up to limit frameworks ordered by id, each with releases.

        IDs must be greater than after. Releases are ordered newest first by
        source_published_at and id. Only published, superseded and archived
        releases are visible. latest_release_id selects a published release.
        """
        ...

    def get_release(
        self, access: CatalogAccess, release_id: str
    ) -> dict[str, Any] | None:
        """Return one authorized release and its fixed catalog, or None.

        Read metadata, release revisions and counts in one consistent snapshot.
        Do not resolve a historical release through the current revision.
        """
        ...


class CatalogUnavailable(Exception):
    """Repository could not complete the read; details must stay server-side."""


class CatalogAccessError(Exception):
    def __init__(self, status: int = 401):
        if status not in (401, 403):
            raise ValueError("Access error must be 401 or 403")
        self.status = status


def problem(status: int, code: str, title: str):
    response = jsonify(
        type="about:blank", title=title, status=status, code=code,
        instance=request.path,
    )
    response.status_code = status
    response.content_type = "application/problem+json"
    response.headers["Cache-Control"] = "no-store"
    return response


def dependencies() -> tuple[CatalogAccess, FrameworkReader] | Any:
    # Tokens and organization headers are never trusted without verification.
    authenticate: Callable[[], CatalogAccess] | None = current_app.config.get(
        "CATALOG_AUTHENTICATE"
    )
    reader: FrameworkReader | None = current_app.config.get("FRAMEWORK_READER")
    if authenticate is None or reader is None:
        return problem(503, "CATALOG_NOT_CONFIGURED", "Catalog integration is not configured")
    try:
        access = authenticate()
    except CatalogAccessError as error:
        return problem(error.status, "CATALOG_ACCESS_DENIED", "Catalog access denied")
    if not isinstance(access, CatalogAccess) or not access.organization_id:
        return problem(503, "CATALOG_NOT_CONFIGURED", "Catalog integration is not configured")
    return access, reader


def encode_cursor(framework_id: str) -> str:
    return base64.urlsafe_b64encode(f"frameworks:v1:{framework_id}".encode()).decode().rstrip("=")


def decode_cursor(cursor: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", cursor):
        raise ValueError("Invalid cursor")
    try:
        decoded = base64.b64decode(
            cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True
        ).decode("ascii")
    except (ValueError, UnicodeError, binascii.Error) as error:
        raise ValueError("Invalid cursor") from error
    prefix = "frameworks:v1:"
    if not decoded.startswith(prefix) or not FRAMEWORK_ID.fullmatch(decoded[len(prefix):]):
        raise ValueError("Invalid cursor")
    framework_id = decoded[len(prefix):]
    if encode_cursor(framework_id) != cursor:
        raise ValueError("Invalid cursor")
    return framework_id


def list_frameworks():
    try:
        if any(len(request.args.getlist(key)) > 1 for key in ("limit", "cursor")):
            raise ValueError("Duplicate parameter")
        raw_limit = request.args.get("limit", "50")
        if not re.fullmatch(r"[0-9]{1,3}", raw_limit):
            raise ValueError("Invalid limit")
        limit = int(raw_limit)
        if not 1 <= limit <= 100:
            raise ValueError("Invalid limit")
        after = decode_cursor(request.args["cursor"]) if "cursor" in request.args else None
    except ValueError:
        return problem(400, "INVALID_PAGINATION", "Invalid limit or cursor")

    configured = dependencies()
    if not isinstance(configured, tuple):
        return configured
    access, reader = configured
    try:
        rows = reader.list_frameworks(access, after=after, limit=limit + 1)
    except CatalogUnavailable:
        return problem(503, "CATALOG_UNAVAILABLE", "Catalog is temporarily unavailable")
    data = rows[:limit]
    next_cursor = encode_cursor(data[-1]["id"]) if len(rows) > limit else None
    response = jsonify(data=data, page={"limit": limit, "next_cursor": next_cursor})
    response.headers["Cache-Control"] = "private, no-store"
    return response


def get_framework_release(releaseId: str):
    if not RELEASE_ID.fullmatch(releaseId):
        return problem(400, "INVALID_RELEASE_ID", "releaseId must be a 12-digit ID starting with 05")
    configured = dependencies()
    if not isinstance(configured, tuple):
        return configured
    access, reader = configured
    try:
        release = reader.get_release(access, releaseId)
    except CatalogUnavailable:
        return problem(503, "CATALOG_UNAVAILABLE", "Catalog is temporarily unavailable")
    if release is None:
        return problem(404, "RELEASE_NOT_FOUND", "Framework release not found")
    response = jsonify(release)
    # Operational counts vary independently of the immutable catalog version.
    # Do not use record_version alone as an ETag for this composite response.
    response.headers["Cache-Control"] = "private, no-store"
    return response


HANDLERS = {
    "listFrameworks": list_frameworks,
    "getFrameworkRelease": get_framework_release,
}
