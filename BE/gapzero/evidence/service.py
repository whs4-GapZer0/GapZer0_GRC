"""Evidence business rules and SQL for the Sprint 1 operations.

Response shapes follow docs/gapzero-openapi-v1.yaml. Where the database schema
(database/migrations/0003) and the contract name things differently, the mapping
is done here and nowhere else:

* ``source_type`` ``external_reference`` (DB) is returned as ``link`` (API).
* ``valid_until`` is a date in the DB; the API's ``expires_at`` is the end of that
  day in the organization time zone (KST), expressed in UTC.
* File name, size and S3 version id live in ``evidence_versions.metadata``.
* ``evidence_requests`` stores one assignee and ``request_policy``; the API's
  ``requested_from_ids`` (one element) and ``acceptance_criteria`` map onto them.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

import psycopg

from gapzero import ids, storage
from gapzero.auth import Caller
from gapzero.authorization import capabilities, control_assignee, request_actor_id, require_assignee, require_control_executor, require_issue_executor
from gapzero.errors import ApiProblem
from gapzero.evidence.file_check import CheckedFile

KST = timezone(timedelta(hours=9))  # Korea has no DST.
EXPIRING_WINDOW_DAYS = 7
CLASSIFICATIONS = {"public", "internal", "confidential", "restricted"}
FREQUENCIES = {"ad_hoc", "daily", "weekly", "monthly", "quarterly", "semiannual", "annual", "event_driven"}
SOURCE_TYPE_TO_API = {"manual_upload": "manual_upload", "connector": "connector", "external_reference": "link"}
# New Instances store the API value 'legal_entity'; 'organization' is kept for legacy rows.
INSTANCE_TYPE_TO_API = {"organization": "legal_entity", "legal_entity": "legal_entity", "service": "service", "system": "system"}

Connection = psycopg.Connection[dict[str, Any]]

logger = logging.getLogger(__name__)


# --- small helpers --------------------------------------------------------------

def iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def today_kst() -> date:
    return datetime.now(KST).date()


def start_of_day_utc(day: date | None) -> str | None:
    return None if day is None else iso(datetime.combine(day, time(0), KST))


def end_of_day_utc(day: date | None) -> str | None:
    return None if day is None else iso(datetime.combine(day, time(23, 59, 59), KST))


def kst_date(value: str, field: str) -> date:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ApiProblem(422, "INVALID_DATETIME", f"{field}는 RFC 3339 날짜·시각이어야 합니다.") from error
    if parsed.tzinfo is None:
        raise ApiProblem(422, "INVALID_DATETIME", f"{field}에 시간대(예: Z, +09:00)를 포함하세요.")
    return parsed.astimezone(KST).date()


def validity_status(valid_until: date | None) -> str:
    if valid_until is None:
        return "no_expiry"
    days_left = (valid_until - today_kst()).days
    if days_left < 0:
        return "expired"
    return "expiring" if days_left <= EXPIRING_WINDOW_DAYS else "valid"


def allowed_url(value: Any) -> str | None:
    """A link registered instead of (or next to) a file. https only, so a stored reference is never a script or a local path."""
    url = str(value or "").strip()
    if not url:
        return None
    if not url.startswith("https://") or len(url) > 2048 or any(character.isspace() for character in url):
        raise ApiProblem(422, "INVALID_URL", "원본 URL은 https://로 시작하는 2048자 이내 주소여야 합니다.")
    return url


def actor(user_id: str | None, display_name: str | None) -> dict[str, str] | None:
    return None if user_id is None else {"id": user_id, "display_name": display_name or user_id}


# --- reads ------------------------------------------------------------------------

VERSION_SQL = """
SELECT version.*,
       submitter.display_name AS submitted_by_name,
       review.decision AS review_decision,
       review.comment AS review_comment,
       review.reviewed_at,
       review.reviewer_id,
       reviewer.display_name AS reviewer_name,
       assigned.id AS assigned_reviewer_id,
       assigned.display_name AS assigned_reviewer_name
FROM evidence.evidence_versions AS version
LEFT JOIN iam.users AS submitter ON submitter.id = version.submitted_by
LEFT JOIN LATERAL (
    SELECT decision, comment, reviewed_at, reviewer_id
    FROM evidence.evidence_version_reviews
    WHERE evidence_version_id = version.id
    ORDER BY reviewed_at DESC, id DESC
    LIMIT 1
) AS review ON true
LEFT JOIN iam.users AS reviewer ON reviewer.id = review.reviewer_id
LEFT JOIN iam.users AS assigned ON assigned.id = version.metadata->>'reviewer_id'
WHERE version.evidence_asset_id = ANY(%s)
ORDER BY version.evidence_asset_id, version.version_no DESC
"""


def _is_usable(version: dict[str, Any]) -> bool:
    today = today_kst()
    return (
        version["content_status"] == "available"
        and version["review_decision"] == "accepted"
        and (version["valid_from"] is None or version["valid_from"] <= today)
        and (version["valid_until"] is None or version["valid_until"] >= today)
    )


def _version_summary(version: dict[str, Any] | None) -> dict[str, Any] | None:
    if version is None:
        return None
    return {
        "reviewer": actor(version.get("assigned_reviewer_id") or version.get("execution_assignee_id"), version.get("assigned_reviewer_name")),
        "permissions": capabilities(request_actor_id(), (version.get("metadata") or {}).get("reviewer_id") or version.get("execution_assignee_id")),
        "id": version["id"],
        "version_no": version["version_no"],
        "review_status": version["review_decision"] or "pending_review",
        "validity_status": validity_status(version["valid_until"]),
        "expires_at": end_of_day_utc(version["valid_until"]),
        "submitted_at": iso(version["submitted_at"]),
        "submitted_by": actor(version["submitted_by"], version["submitted_by_name"]),
        # Where the original lives (a Drive sheet or document for collected evidence), so the list can link straight to it.
        "original_url": version.get("original_url"),
    }


def _version_detail(version: dict[str, Any], asset: dict[str, Any], coverage: dict[str, Any] | None) -> dict[str, Any]:
    metadata = version["metadata"] or {}
    return {
        **_version_summary(version),
        "permissions": capabilities(request_actor_id(), metadata.get("reviewer_id") or asset["owner_id"]),
        "evidence_asset_id": version["evidence_asset_id"],
        "source_type": SOURCE_TYPE_TO_API[asset["source_type"]],
        "connector": metadata.get("connector"),
        "file_name": metadata.get("original_filename"),
        "size_bytes": metadata.get("size_bytes"),
        "digest": version["sha256"],
        "content_status": version["content_status"],
        "storage_state": "stored" if version["storage_reference"] else "not_stored",
        "original_url": version["original_url"],
        "source_generated_at": metadata.get("source_generated_at"),
        "collected_at": metadata.get("collected_at"),
        "coverage": coverage,
        # Assigned at upload (metadata.reviewer_id); falls back to whoever recorded the review.
        "reviewer": actor(version["assigned_reviewer_id"], version["assigned_reviewer_name"])
        or actor(version["reviewer_id"], version["reviewer_name"]),
        "reviewed_by": actor(version["reviewer_id"], version["reviewer_name"]),
        "reviewed_at": iso(version["reviewed_at"]),
        "review_comment": version["review_comment"],
    }


def _load_assets(connection: Connection, where: str = "true", params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    """Assets with latest/usable version summaries and usage counts, newest activity first."""

    assets = connection.execute(
        f"""
        SELECT asset.*, instance.name AS instance_name, instance.instance_type
        FROM evidence.evidence_assets AS asset
        JOIN grc.instances AS instance ON instance.id = asset.owner_instance_id
        WHERE {where}
        """,
        params,
    ).fetchall()
    if not assets:
        return []

    asset_ids = [asset["id"] for asset in assets]
    versions_by_asset: dict[str, list[dict[str, Any]]] = {}
    for version in connection.execute(VERSION_SQL, (asset_ids,)).fetchall():
        versions_by_asset.setdefault(version["evidence_asset_id"], []).append(version)
    usage = {
        row["evidence_asset_id"]: row["count"]
        for row in connection.execute(
            """
            SELECT evidence_asset_id, count(*) AS count
            FROM evidence.control_evidence_links
            WHERE unlinked_at IS NULL AND evidence_asset_id = ANY(%s)
            GROUP BY evidence_asset_id
            """,
            (asset_ids,),
        ).fetchall()
    }

    items = []
    for asset in assets:
        versions = versions_by_asset.get(asset["id"], [])
        for version in versions:
            version["execution_assignee_id"] = asset["owner_id"]
        latest = versions[0] if versions else None
        usable = next((version for version in versions if _is_usable(version)), None)
        item = {
            "id": asset["id"],
            "created_at": iso(asset["created_at"]),
            "created_by": asset["owner_id"],
            "updated_at": iso(asset["updated_at"]),
            "updated_by": asset["owner_id"],
            "record_version": 1,
            "asset_key": asset["asset_key"],
            "title": asset["title"],
            "media_type": asset["media_type"],
            "source_type": SOURCE_TYPE_TO_API[asset["source_type"]],
            "connector": (latest["metadata"] or {}).get("connector") if latest else None,
            "owner_id": asset["owner_id"],
            "owner_instance": {"id": asset["owner_instance_id"], "name": asset["instance_name"], "type": INSTANCE_TYPE_TO_API[asset["instance_type"]]},
            "classification": asset["classification"],
            "retention_policy_id": asset["retention_policy_key"],
            "status": asset["status"],
            "latest_version_id": latest["id"] if latest else None,
            "usable_version_id": usable["id"] if usable else None,
            "active_usage_count": usage.get(asset["id"], 0),
            "latest_version": _version_summary(latest),
            "usable_version": _version_summary(usable),
            "_versions": versions,
            "_asset": asset,
        }
        items.append(item)
    items.sort(key=lambda item: item["latest_version"]["submitted_at"] if item["latest_version"] else item["created_at"], reverse=True)
    return items


def _public(item: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in item.items() if not key.startswith("_")}


def _matches(item: dict[str, Any], review_status: str | None, validity: str | None, source_type: str | None) -> bool:
    latest, usable = item["latest_version"], item["usable_version"]
    if source_type and item["source_type"] != source_type:
        return False
    if review_status:
        if review_status == "no_version":
            if latest is not None:
                return False
        elif latest is None or latest["review_status"] != review_status:
            return False
        elif review_status == "pending_review" and item["source_type"] == "connector":
            return False  # same rule as the summary count: the collector's versions are not waiting for a person
    if validity:
        if validity == "no_usable_version":
            return usable is None
        if validity == "expired":
            # Nothing usable because every accepted version has lapsed (computed, never stored).
            return usable is None and any(
                version["review_decision"] == "accepted" and validity_status(version["valid_until"]) == "expired"
                for version in item["_versions"]
            )
        return usable is not None and usable["validity_status"] == validity
    return True


def _page(rows: list[dict[str, Any]], cursor: str | None, limit: int) -> dict[str, Any]:
    try:
        offset = int(cursor) if cursor else 0
    except ValueError as error:
        raise ApiProblem(400, "INVALID_CURSOR", "cursor 값이 올바르지 않습니다.") from error
    window = rows[offset: offset + limit]
    next_offset = offset + limit
    return {
        "data": window,
        "page": {"next_cursor": str(next_offset) if next_offset < len(rows) else None, "limit": limit, "total_estimate": len(rows)},
    }


def list_evidence(connection: Connection, *, q: str | None, instance_id: str | None, review_status: str | None,
                  validity: str | None, source_type: str | None, cursor: str | None, limit: int) -> dict[str, Any]:
    clauses, params = ["asset.status = 'active'"], []
    if q:
        clauses.append("(asset.title ILIKE %s OR asset.asset_key ILIKE %s)")
        params += [f"%{q}%", f"%{q}%"]
    if instance_id:
        clauses.append(
            """(asset.owner_instance_id = %s OR EXISTS (
                   SELECT 1 FROM evidence.control_evidence_links AS link
                   JOIN grc.instance_controls AS control ON control.id = link.instance_control_id
                   WHERE link.evidence_asset_id = asset.id AND link.unlinked_at IS NULL AND control.instance_id = %s))"""
        )
        params += [instance_id, instance_id]
    items = [
        _public(item)
        for item in _load_assets(connection, " AND ".join(clauses), tuple(params))
        if _matches(item, review_status, validity, source_type)
    ]
    return _page(items, cursor, limit)


def get_evidence(connection: Connection, evidence_id: str, include: set[str]) -> dict[str, Any]:
    items = _load_assets(connection, "asset.id = %s", (evidence_id,))
    if not items:
        raise ApiProblem(404, "NOT_FOUND", "증적을 찾을 수 없습니다.")
    item = items[0]
    detail = _public(item)
    if "versions" in include:
        coverages = {
            row["evidence_version_id"]: {"instance_id": row["instance_id"], "start": start_of_day_utc(row["coverage_start"]), "end": end_of_day_utc(row["coverage_end"])}
            for row in connection.execute(
                "SELECT * FROM evidence.evidence_version_coverages WHERE evidence_version_id = ANY(%s)",
                ([version["id"] for version in item["_versions"]],),
            ).fetchall()
        }
        detail["versions"] = [_version_detail(version, item["_asset"], coverages.get(version["id"])) for version in item["_versions"]]
    if "usages" in include:
        detail["usages"] = [_usage(row) for row in _active_links(connection, "link.evidence_asset_id = %s", (evidence_id,))]
    return detail


def _active_links(connection: Connection, where: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
    return connection.execute(
        f"""
        SELECT link.*, linker.display_name AS linked_by_name,
               control.instance_id, instance.name AS instance_name, instance.instance_type,
               common.id AS common_control_id, common.control_key, common.title AS control_title,
               revision.domain
        FROM evidence.control_evidence_links AS link
        JOIN grc.instance_controls AS control ON control.id = link.instance_control_id
        JOIN grc.instances AS instance ON instance.id = control.instance_id
        JOIN catalog.common_controls AS common ON common.id = control.common_control_id
        LEFT JOIN LATERAL (
            SELECT domain FROM catalog.common_control_revisions
            WHERE common_control_id = common.id ORDER BY id DESC LIMIT 1
        ) AS revision ON true
        LEFT JOIN iam.users AS linker ON linker.id = link.linked_by
        WHERE link.unlinked_at IS NULL AND {where}
        ORDER BY link.linked_at
        """,
        params,
    ).fetchall()


def _usage(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "evidence_link_id": row["id"],
        "instance_control_id": row["instance_control_id"],
        "instance": {"id": row["instance_id"], "name": row["instance_name"], "type": INSTANCE_TYPE_TO_API[row["instance_type"]]},
        "common_control": {"id": row["common_control_id"], "control_key": row["control_key"], "title": row["control_title"], "domain": row["domain"] or ""},
        "link_mode": row["link_mode"],
        "linked_at": iso(row["linked_at"]),
    }


def _link_out(link: dict[str, Any], usable: dict[str, Any] | None) -> dict[str, Any]:
    return {
        "id": link["id"],
        "created_at": iso(link["linked_at"]),
        "created_by": link["linked_by"],
        "updated_at": iso(link["unlinked_at"] or link["linked_at"]),
        "updated_by": link["unlinked_by"] or link["linked_by"],
        "record_version": 1,
        "instance_control_id": link["instance_control_id"],
        "evidence_asset_id": link["evidence_asset_id"],
        "link_mode": link["link_mode"],
        "evidence_version_id": link["snapshot_version_id"],
        "resolved_usable_version_id": usable["id"] if usable else None,
        "purpose": link["purpose"] or "primary",
        "status": "removed" if link["unlinked_at"] else "active",
        "linked_by": actor(link["linked_by"], link.get("linked_by_name")),
        "linked_at": iso(link["linked_at"]),
        "unlinked_at": iso(link["unlinked_at"]),
    }


def list_control_links(connection: Connection, instance_control_id: str, *, review_status: str | None,
                       validity: str | None, cursor: str | None, limit: int) -> dict[str, Any]:
    _require_instance_control(connection, instance_control_id)
    links = _active_links(connection, "link.instance_control_id = %s", (instance_control_id,))
    assets = {item["id"]: item for item in _load_assets(connection, "asset.id = ANY(%s)", ([link["evidence_asset_id"] for link in links],))} if links else {}
    rows = []
    for link in links:
        item = assets[link["evidence_asset_id"]]
        if not _matches(item, review_status, validity, None):
            continue
        public = _public(item)
        latest, usable = public.pop("latest_version"), public.pop("usable_version")
        rows.append({
            "evidence_link": _link_out(link, usable),
            "evidence_asset": public,
            "latest_version": latest,
            "usable_version": usable,
        })
    return _page(rows, cursor, limit)


# --- writes -----------------------------------------------------------------------

def _require_instance_control(connection: Connection, instance_control_id: str) -> dict[str, Any]:
    row = connection.execute(
        """
        SELECT control.id, control.instance_id, common.control_key, common.title, instance.name AS instance_name
        FROM grc.instance_controls AS control
        JOIN catalog.common_controls AS common ON common.id = control.common_control_id
        JOIN grc.instances AS instance ON instance.id = control.instance_id
        WHERE control.id = %s
        """,
        (instance_control_id,),
    ).fetchone()
    if row is None:
        raise ApiProblem(404, "INSTANCE_CONTROL_NOT_FOUND", "통제 항목을 찾을 수 없습니다.")
    return row


def _audit(connection: Connection, instance_id: str, caller: Caller, event_type: str, subject_type: str,
           subject_id: str, after: dict[str, Any]) -> None:
    from gapzero.business_audit import record_event
    record_event(connection, instance_id, caller.id, event_type, subject_type, subject_id, after)


def prepare_version(connection: Connection, caller: Caller, evidence_id: str, form: dict[str, Any], *, lock: bool = False,
                    authorized: bool = False) -> dict[str, Any]:
    """Check who may add a version to this evidence and parse the dates, before any bytes are stored."""
    asset = connection.execute(
        "SELECT id, owner_id, owner_instance_id, source_type FROM evidence.evidence_assets WHERE id = %s" + (" FOR UPDATE" if lock else ""),
        (evidence_id,),
    ).fetchone()
    if asset is None:
        raise ApiProblem(404, "NOT_FOUND", "증적을 찾을 수 없습니다.")
    if asset["source_type"] == "connector":
        raise ApiProblem(409, "AUTOMATIC_EVIDENCE", "자동 수집 증적은 수집기가 새 버전을 만듭니다. 원본을 고친 뒤 다음 수집을 기다리세요.")
    linked = [row["instance_control_id"] for row in connection.execute(
        "SELECT instance_control_id FROM evidence.control_evidence_links WHERE evidence_asset_id = %s AND unlinked_at IS NULL", (evidence_id,)).fetchall()]
    # The person who registered the evidence, or the assignee of a control that uses it.
    if not authorized and caller.id != asset["owner_id"] and not any(control_assignee(connection, control_id) == caller.id for control_id in linked):
        require_assignee(caller.id, asset["owner_id"])
    valid_until = kst_date(form["expires_at"], "expires_at") if form.get("expires_at") else None
    start = kst_date(form["coverage_start"], "coverage_start") if form.get("coverage_start") else None
    end = kst_date(form["coverage_end"], "coverage_end") if form.get("coverage_end") else None
    if start and end and end < start:
        raise ApiProblem(422, "INVALID_COVERAGE", "대상 기간의 종료일이 시작일보다 빠릅니다.")
    return {"asset": asset, "valid_until": valid_until, "coverage": (start, end), "original_url": allowed_url(form.get("original_url"))}


def record_version(connection: Connection, caller: Caller, evidence_id: str, form: dict[str, Any], checked: CheckedFile | None, key: str | None,
                   storage_version_id: str | None, idempotency_key: str | None, *, authorized: bool = False) -> str:
    """Append the next version. It starts unreviewed, so the usable version does not change until someone accepts it.

    ``checked`` is None for a link-only version: the original stays at ``original_url`` and nothing is stored.
    """
    plan = prepare_version(connection, caller, evidence_id, form, lock=True, authorized=authorized)
    if checked is None and not plan["original_url"]:
        raise ApiProblem(422, "FILE_REQUIRED", "업로드할 파일(file)이 없습니다.")
    previous = connection.execute(
        "SELECT version_no, metadata FROM evidence.evidence_versions WHERE evidence_asset_id = %s ORDER BY version_no DESC LIMIT 1", (evidence_id,)).fetchone()
    version_id = ids.next_id(connection, ids.EVIDENCE_VERSION)
    version_no = (previous["version_no"] if previous else 0) + 1
    metadata = {"original_filename": checked.original_filename, "size_bytes": checked.size_bytes,
                "storage_version_id": storage_version_id, "media_type": checked.media_type} if checked else {}
    if idempotency_key:
        metadata["idempotency_key"] = idempotency_key
    reviewer_id = (previous["metadata"] or {}).get("reviewer_id") if previous else None
    if reviewer_id:
        metadata["reviewer_id"] = reviewer_id  # the same person who checked the earlier version
    connection.execute(
        """
        INSERT INTO evidence.evidence_versions
            (id, evidence_asset_id, version_no, storage_reference, original_url, sha256, content_status, submitted_by, valid_until, metadata)
        VALUES (%s, %s, %s, %s, %s, %s, 'available', %s, %s, %s)
        """,
        (version_id, evidence_id, version_no, key, plan["original_url"], checked.digest if checked else None, caller.id, plan["valid_until"],
         json.dumps(metadata, ensure_ascii=False)),
    )
    start, end = plan["coverage"]
    if start or end:
        connection.execute(
            "INSERT INTO evidence.evidence_version_coverages (evidence_version_id, instance_id, coverage_start, coverage_end) VALUES (%s, %s, %s, %s)",
            (version_id, plan["asset"]["owner_instance_id"], start, end),
        )
    _audit(connection, plan["asset"]["owner_instance_id"], caller, "evidence.version.created", "evidence_version", version_id,
           {"evidence_asset_id": evidence_id, "version_no": version_no, "sha256": checked.digest if checked else None,
            "original_url": plan["original_url"]})
    return version_id


def find_idempotent_version(connection: Connection, caller: Caller, evidence_id: str, idempotency_key: str) -> str | None:
    row = connection.execute(
        "SELECT id FROM evidence.evidence_versions WHERE evidence_asset_id = %s AND submitted_by = %s AND metadata->>'idempotency_key' = %s",
        (evidence_id, caller.id, idempotency_key),
    ).fetchone()
    return row["id"] if row else None


def version_detail(connection: Connection, evidence_id: str, version_id: str) -> dict[str, Any]:
    return next(version for version in get_evidence(connection, evidence_id, {"versions"})["versions"] if version["id"] == version_id)


def request_submission(connection: Connection, caller: Caller, request_id: str, *, lock: bool = False) -> dict[str, Any]:
    """Who may submit to this request now, and whether it is a first submission or a resubmission."""
    if lock:
        connection.execute("SELECT id FROM evidence.evidence_requests WHERE id = %s FOR UPDATE", (request_id,))
    request = connection.execute(
        """
        SELECT request.*, current.evidence_version_id AS current_version_id, current.submission_no,
               (SELECT decision FROM evidence.evidence_version_reviews
                WHERE evidence_version_id = current.evidence_version_id
                ORDER BY reviewed_at DESC, id DESC LIMIT 1) AS current_decision
        FROM evidence.evidence_requests AS request
        LEFT JOIN evidence.v_request_current_submission AS current ON current.evidence_request_id = request.id
        WHERE request.id = %s
        """,
        (request_id,),
    ).fetchone()
    if request is None:
        raise ApiProblem(404, "EVIDENCE_REQUEST_NOT_FOUND", "증적 요청을 찾을 수 없습니다.")
    require_assignee(caller.id, request["assignee_id"])
    if request["state"] == "cancelled" or request["current_decision"] == "accepted" or (request["current_version_id"] and request["current_decision"] is None):
        raise ApiProblem(409, "REQUEST_NOT_OPEN", "확인 대기 중이거나 완료·취소된 요청에는 제출할 수 없습니다.")
    asset_id = None
    if request["current_version_id"]:
        asset_id = connection.execute("SELECT evidence_asset_id FROM evidence.evidence_versions WHERE id = %s",
                                      (request["current_version_id"],)).fetchone()["evidence_asset_id"]
    return {"request": request, "asset_id": asset_id}


def record_resubmission(connection: Connection, caller: Caller, request_id: str, form: dict[str, Any], checked: CheckedFile | None, key: str | None,
                        storage_version_id: str | None, idempotency_key: str | None) -> None:
    """After a rejection: the next version of the same evidence, recorded as the next submission. Earlier ones stay."""
    target = request_submission(connection, caller, request_id, lock=True)
    if target["asset_id"] is None:
        raise ApiProblem(409, "REQUEST_NOT_OPEN", "이 요청의 이전 제출을 찾을 수 없습니다. 다시 시도하세요.")
    version_id = record_version(connection, caller, target["asset_id"], form, checked, key, storage_version_id, idempotency_key, authorized=True)
    connection.execute(
        "INSERT INTO evidence.evidence_request_submissions (request_id, evidence_version_id, submission_no, submitted_by) VALUES (%s, %s, %s, %s)",
        (request_id, version_id, (target["request"]["submission_no"] or 0) + 1, caller.id),
    )
    connection.execute("UPDATE evidence.evidence_requests SET state = 'submitted', updated_at = now() WHERE id = %s", (request_id,))


def submit_existing(connection: Connection, caller: Caller, request_id: str, asset_id: str) -> None:
    """Answer a request with evidence that is already checked. No file is uploaded again."""
    request = request_submission(connection, caller, request_id, lock=True)["request"]
    items = _load_assets(connection, "asset.id = %s AND asset.status = 'active'", (asset_id,))
    if not items:
        raise ApiProblem(404, "NOT_FOUND", "증적을 찾을 수 없습니다.")
    usable = items[0]["usable_version"]
    if usable is None:
        raise ApiProblem(409, "NO_USABLE_VERSION", "확인 완료된 유효 버전이 없는 증적은 제출 자료로 선택할 수 없습니다.")
    control_id = request["instance_control_id"]
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"evidence-link:{control_id}",))
    if not connection.execute(
            "SELECT 1 FROM evidence.control_evidence_links WHERE instance_control_id = %s AND evidence_asset_id = %s AND unlinked_at IS NULL",
            (control_id, asset_id)).fetchone():
        connection.execute(
            "INSERT INTO evidence.control_evidence_links (id, instance_control_id, evidence_asset_id, link_mode, purpose, linked_by) VALUES (%s, %s, %s, 'rolling', 'primary', %s)",
            (ids.next_id(connection, ids.EVIDENCE_LINK), control_id, asset_id, caller.id))
    connection.execute(
        "INSERT INTO evidence.evidence_request_submissions (request_id, evidence_version_id, submission_no, submitted_by) VALUES (%s, %s, %s, %s)",
        (request_id, usable["id"], (request["submission_no"] or 0) + 1, caller.id))
    connection.execute("UPDATE evidence.evidence_requests SET state = 'submitted', updated_at = now() WHERE id = %s", (request_id,))
    _audit(connection, _control_instance(connection, control_id), caller, "evidence_request.submitted_existing", "evidence_request", request_id,
           {"evidence_asset_id": asset_id, "evidence_version_id": usable["id"]})


def cancel_request(connection: Connection, caller: Caller, request_id: str) -> dict[str, Any]:
    """Withdraw a request made by mistake. The row and its submissions stay; it only leaves the open lists."""
    target = connection.execute(
        """
        SELECT request.id, request.state, request.requested_by, request.instance_control_id, current.evidence_version_id AS current_version_id,
               (SELECT decision FROM evidence.evidence_version_reviews
                WHERE evidence_version_id = current.evidence_version_id ORDER BY reviewed_at DESC, id DESC LIMIT 1) AS current_decision
        FROM evidence.evidence_requests AS request
        LEFT JOIN evidence.v_request_current_submission AS current ON current.evidence_request_id = request.id
        WHERE request.id = %s
        """,
        (request_id,),
    ).fetchone()
    if target is None:
        raise ApiProblem(404, "EVIDENCE_REQUEST_NOT_FOUND", "증적 요청을 찾을 수 없습니다.")
    if caller.id != target["requested_by"]:
        require_control_executor(connection, caller.id, target["instance_control_id"])  # the requester, or the control's assignee
    if target["state"] == "cancelled":
        raise ApiProblem(409, "REQUEST_ALREADY_CANCELLED", "이미 취소된 요청입니다.")
    if target["current_decision"] == "accepted" or (target["current_version_id"] and target["current_decision"] is None):
        raise ApiProblem(409, "REQUEST_NOT_OPEN", "확인 대기 중이거나 완료된 요청은 취소할 수 없습니다.")
    connection.execute("UPDATE evidence.evidence_requests SET state = 'cancelled', updated_at = now() WHERE id = %s", (request_id,))
    _audit(connection, _control_instance(connection, target["instance_control_id"]), caller, "evidence_request.cancelled", "evidence_request", request_id, {})
    return {"id": request_id, "status": "cancelled"}


def archive_evidence(connection: Connection, caller: Caller, evidence_id: str) -> dict[str, Any]:
    """Take evidence registered by mistake out of the library. Versions, reviews and files are kept for past audits."""
    asset = connection.execute("SELECT id, owner_id, owner_instance_id, source_type, status FROM evidence.evidence_assets WHERE id = %s FOR UPDATE",
                               (evidence_id,)).fetchone()
    if asset is None:
        raise ApiProblem(404, "NOT_FOUND", "증적을 찾을 수 없습니다.")
    if asset["source_type"] == "connector":
        raise ApiProblem(409, "AUTOMATIC_EVIDENCE", "자동 수집 증적은 보관 처리할 수 없습니다.")
    require_assignee(caller.id, asset["owner_id"])
    if asset["status"] != "active":
        raise ApiProblem(409, "EVIDENCE_NOT_ACTIVE", "이미 보관 처리된 증적입니다.")
    in_use = connection.execute(
        "SELECT count(*) AS count FROM evidence.control_evidence_links WHERE evidence_asset_id = %s AND unlinked_at IS NULL", (evidence_id,)).fetchone()["count"]
    if in_use:
        raise ApiProblem(409, "EVIDENCE_IN_USE", f"통제 {in_use}곳에 연결된 증적입니다. 연결을 먼저 해제하세요.")
    connection.execute("UPDATE evidence.evidence_assets SET status = 'archived', updated_at = now() WHERE id = %s", (evidence_id,))
    _audit(connection, asset["owner_instance_id"], caller, "evidence.archived", "evidence_asset", evidence_id, {})
    return {"id": evidence_id, "status": "archived"}


def set_reviewer(connection: Connection, caller: Caller, version_id: str, body: dict[str, Any]) -> dict[str, Any]:
    """Hand an unreviewed version to another reviewer, e.g. when the assigned one is away."""
    version = connection.execute("SELECT * FROM evidence.evidence_versions WHERE id = %s FOR UPDATE", (version_id,)).fetchone()
    if version is None:
        raise ApiProblem(404, "EVIDENCE_VERSION_NOT_FOUND", "증적 버전을 찾을 수 없습니다.")
    asset = connection.execute("SELECT owner_id, owner_instance_id, source_type FROM evidence.evidence_assets WHERE id = %s", (version["evidence_asset_id"],)).fetchone()
    if asset["source_type"] == "connector":
        raise ApiProblem(409, "AUTOMATIC_EVIDENCE", "자동 수집 증적에는 확인자를 지정하지 않습니다.")
    current = (version["metadata"] or {}).get("reviewer_id") or asset["owner_id"]
    if caller.id != version["submitted_by"]:
        require_assignee(caller.id, current)  # the submitter, or the reviewer handing it over
    if connection.execute("SELECT 1 FROM evidence.evidence_version_reviews WHERE evidence_version_id = %s", (version_id,)).fetchone():
        raise ApiProblem(409, "EVIDENCE_ALREADY_REVIEWED", "이미 검토 결과가 기록된 버전입니다.")
    reviewer = connection.execute("SELECT id FROM iam.users WHERE id = %s AND status = 'active' AND id <> '010000000000'",
                                  (body.get("reviewer_id"),)).fetchone()
    if reviewer is None:
        raise ApiProblem(422, "UNKNOWN_REVIEWER", "확인자를 찾을 수 없습니다.")
    connection.execute("UPDATE evidence.evidence_versions SET metadata = metadata || %s::jsonb WHERE id = %s",
                       (json.dumps({"reviewer_id": reviewer["id"]}), version_id))
    _audit(connection, asset["owner_instance_id"], caller, "evidence.reviewer_changed", "evidence_version", version_id,
           {"previous_reviewer_id": current, "reviewer_id": reviewer["id"]})
    return version_detail(connection, version["evidence_asset_id"], version_id)


def request_out(connection: Connection, request_id: str) -> dict[str, Any]:
    control_id = connection.execute("SELECT instance_control_id FROM evidence.evidence_requests WHERE id = %s", (request_id,)).fetchone()["instance_control_id"]
    return next(row for row in _load_requests(connection, control_id) if row["id"] == request_id)


def download_link(connection: Connection, caller: Caller, version_id: str) -> dict[str, Any]:
    """Issue a short-lived link to one stored version and record who asked for it."""
    row = connection.execute(
        """
        SELECT version.storage_reference, version.content_status, version.version_no, version.metadata,
               asset.id AS asset_id, asset.title, asset.owner_instance_id
        FROM evidence.evidence_versions AS version
        JOIN evidence.evidence_assets AS asset ON asset.id = version.evidence_asset_id
        WHERE version.id = %s
        """,
        (version_id,),
    ).fetchone()
    if row is None:
        raise ApiProblem(404, "EVIDENCE_VERSION_NOT_FOUND", "증적 버전을 찾을 수 없습니다.")
    if not row["storage_reference"]:
        raise ApiProblem(409, "ORIGINAL_NOT_STORED", "원본이 보관되지 않은 링크 증적입니다. 원본 URL로 확인하세요.")
    if row["content_status"] != "available":
        raise ApiProblem(409, "CONTENT_NOT_AVAILABLE", "파일 검사가 끝나지 않아 다운로드할 수 없습니다.")
    file_name = (row["metadata"] or {}).get("original_filename") or f"{row['title']}-v{row['version_no']}"
    url = storage.presigned_get(row["storage_reference"], file_name)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=storage.PRESIGNED_URL_SECONDS)
    _audit(connection, row["owner_instance_id"], caller, "evidence.version.downloaded", "evidence_version", version_id,
           {"evidence_asset_id": row["asset_id"], "file_name": file_name})
    return {"url": url, "expires_at": iso(expires_at), "file_name": file_name}


def find_idempotent_upload(connection: Connection, caller: Caller, idempotency_key: str) -> str | None:
    row = connection.execute(
        """
        SELECT evidence_asset_id FROM evidence.evidence_versions
        WHERE submitted_by = %s AND metadata->>'idempotency_key' = %s
        """,
        (caller.id, idempotency_key),
    ).fetchone()
    return row["evidence_asset_id"] if row else None


def _require_retest_issue_executor(connection: Connection, actor_id: str, issue_id: str) -> None:
    """Only the Issue's assignee adds retest evidence, and never to a closed Issue."""

    require_issue_executor(connection, actor_id, issue_id)
    row = connection.execute("SELECT status FROM workflow.issues WHERE id=%s", (issue_id,)).fetchone()
    if row and row["status"] == "closed":
        raise ApiProblem(409, "ISSUE_CLOSED", "종결된 개선과제에는 재시험 증적을 올릴 수 없습니다.")


def authorize_upload(connection: Connection, form: dict[str, Any], caller: Caller) -> None:
    """Authorize a retry as well as a new upload, independently of task state."""
    control_id = form.get("instance_control_id")
    if not control_id:
        # Registered in the library first and linked later: someone must still be named to check it.
        if not form.get("reviewer_id") or not form.get("owner_instance_id") or form.get("evidence_request_id") or form.get("retest_issue_id"):
            raise ApiProblem(422, "REVIEWER_REQUIRED", "통제와 연결하지 않고 등록할 때는 확인자와 관리 조직 범위를 지정하세요.")
        return
    if form.get("evidence_request_id"):
        row = connection.execute("SELECT assignee_id,instance_control_id FROM evidence.evidence_requests WHERE id=%s FOR SHARE",
                                 (form["evidence_request_id"],)).fetchone()
        if not row or row["instance_control_id"] != control_id:
            raise ApiProblem(404, "EVIDENCE_REQUEST_NOT_FOUND", "이 통제 항목의 증적 요청을 찾을 수 없습니다.")
        require_assignee(caller.id, row["assignee_id"])
    elif form.get("retest_issue_id"):
        row = connection.execute("SELECT instance_control_id FROM workflow.issues WHERE id=%s", (form["retest_issue_id"],)).fetchone()
        if not row or row["instance_control_id"] != control_id:
            raise ApiProblem(422, "INVALID_RETEST_EVIDENCE_TARGET", "재시험 과제와 통제 항목이 일치해야 합니다.")
        _require_retest_issue_executor(connection, caller.id, form["retest_issue_id"])
    else:
        require_control_executor(connection, caller.id, control_id)
    for extra in set(form.get("additional_instance_control_ids", [])) - {control_id}:
        require_control_executor(connection, caller.id, extra)


def prepare_upload(connection: Connection, form: dict[str, Any], caller: Caller) -> dict[str, Any]:
    """Validate everything that does not need the file, before any bytes are stored."""

    classification = form.get("classification") or ""
    if classification not in CLASSIFICATIONS:
        raise ApiProblem(422, "INVALID_CLASSIFICATION", f"classification은 {', '.join(sorted(CLASSIFICATIONS))} 중 하나여야 합니다.")
    instance_control_id = form.get("instance_control_id")
    if not instance_control_id and (not form.get("reviewer_id") or not form.get("owner_instance_id")
                                    or form.get("evidence_request_id") or form.get("retest_issue_id")):
        raise ApiProblem(422, "REVIEWER_REQUIRED", "통제와 연결하지 않고 등록할 때는 확인자와 관리 조직 범위를 지정하세요.")

    control = _require_instance_control(connection, instance_control_id) if instance_control_id else None
    extra_controls = list(dict.fromkeys(value for value in form.get("additional_instance_control_ids", [])
                                        if value and value != instance_control_id)) if control else []
    for extra in extra_controls:
        _require_instance_control(connection, extra)

    # Tests (testing.test_runs) must belong to one of the controls this evidence is linked to.
    test_runs = list(dict.fromkeys(value for value in form.get("verification_result_ids", []) if value))
    if test_runs:
        found = {row["id"]: row["instance_control_id"] for row in connection.execute(
            "SELECT id, instance_control_id FROM testing.test_runs WHERE id = ANY(%s)", (test_runs,)).fetchall()}
        missing = [run for run in test_runs if run not in found]
        if missing:
            raise ApiProblem(404, "TEST_RUN_NOT_FOUND", f"테스트를 찾을 수 없습니다: {', '.join(missing)}")
        if any(found[run] not in {instance_control_id, *extra_controls} for run in test_runs):
            raise ApiProblem(422, "TEST_RUN_NOT_IN_LINKED_CONTROLS", "선택한 테스트의 통제 항목도 연결 대상에 포함하세요.")

    reviewer = None
    if form.get("reviewer_id"):
        reviewer = connection.execute("SELECT id, display_name FROM iam.users WHERE id = %s AND status = 'active'", (form["reviewer_id"],)).fetchone()
        if reviewer is None:
            raise ApiProblem(422, "UNKNOWN_REVIEWER", "확인자를 찾을 수 없습니다.")

    owner_instance_id = form.get("owner_instance_id") or control["instance_id"]  # required above when there is no control
    if connection.execute("SELECT 1 FROM grc.instances WHERE id = %s", (owner_instance_id,)).fetchone() is None:
        raise ApiProblem(404, "INSTANCE_NOT_FOUND", "관리 조직 범위를 찾을 수 없습니다.")

    request = None
    if form.get("evidence_request_id"):
        connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("evidence-request-submit:" + form["evidence_request_id"],))
        request = connection.execute(
            """
            SELECT request.*, current.evidence_version_id AS current_version_id, current.submission_no,
                   (SELECT decision FROM evidence.evidence_version_reviews
                    WHERE evidence_version_id = current.evidence_version_id
                    ORDER BY reviewed_at DESC, id DESC LIMIT 1) AS current_decision
            FROM evidence.evidence_requests AS request
            LEFT JOIN evidence.v_request_current_submission AS current ON current.evidence_request_id = request.id
            WHERE request.id = %s
            """,
            (form["evidence_request_id"],),
        ).fetchone()
        if request is None or request["instance_control_id"] != instance_control_id:
            raise ApiProblem(404, "EVIDENCE_REQUEST_NOT_FOUND", "이 통제 항목의 증적 요청을 찾을 수 없습니다.")
        require_assignee(caller.id, request["assignee_id"])
        if request["state"] == "cancelled" or request["current_decision"] == "accepted" or (request["current_version_id"] and request["current_decision"] is None):
            raise ApiProblem(409, "REQUEST_NOT_OPEN", "확인 대기 중이거나 완료·취소된 요청에는 제출할 수 없습니다.")

    retest_issue_id = form.get("retest_issue_id")
    if retest_issue_id:
        issue = connection.execute("SELECT instance_control_id FROM workflow.issues WHERE id=%s", (retest_issue_id,)).fetchone()
        if not issue or issue["instance_control_id"] != instance_control_id or request:
            raise ApiProblem(422, "INVALID_RETEST_EVIDENCE_TARGET", "재시험 과제와 증적 통제 항목이 일치해야 합니다.")
        _require_retest_issue_executor(connection, caller.id, retest_issue_id)
    elif request is None and control:
        require_control_executor(connection, caller.id, instance_control_id)
    for extra in extra_controls:
        require_control_executor(connection, caller.id, extra)
    if reviewer is None:
        reviewer_id = request["requested_by"] if request else caller.id
        reviewer = connection.execute("SELECT id, display_name FROM iam.users WHERE id=%s", (reviewer_id,)).fetchone()

    valid_until = kst_date(form["expires_at"], "expires_at") if form.get("expires_at") else None
    coverage = (
        kst_date(form["coverage_start"], "coverage_start") if form.get("coverage_start") else None,
        kst_date(form["coverage_end"], "coverage_end") if form.get("coverage_end") else None,
    )
    if coverage[0] and coverage[1] and coverage[1] < coverage[0]:
        raise ApiProblem(422, "INVALID_PERIOD", "대상 기간의 끝이 시작보다 빠릅니다.")
    return {"classification": classification, "control": control, "extra_controls": extra_controls, "request": request,
            "retest_issue_id": retest_issue_id, "original_url": allowed_url(form.get("original_url")),
            "valid_until": valid_until, "coverage": coverage, "test_runs": test_runs, "reviewer": reviewer,
            "owner_instance_id": owner_instance_id}


def find_duplicate_file(connection: Connection, digest: str) -> dict[str, Any] | None:
    """Same bytes already stored as evidence: link that asset instead of submitting a second copy."""

    return connection.execute(
        """
        SELECT asset.id, asset.asset_key, asset.title, version.version_no
        FROM evidence.evidence_versions AS version
        JOIN evidence.evidence_assets AS asset ON asset.id = version.evidence_asset_id
        WHERE version.sha256 = %s AND asset.status = 'active'
        ORDER BY version.submitted_at DESC
        LIMIT 1
        """,
        (digest,),
    ).fetchone()


def object_key() -> str:
    return f"evidence/{ids.TENANT}/{datetime.now(timezone.utc):%Y/%m}/{uuid.uuid4()}"


def record_upload(connection: Connection, caller: Caller, plan: dict[str, Any], checked: CheckedFile | None, key: str | None,
                  storage_version_id: str | None, title: str | None, idempotency_key: str | None) -> str:
    """Insert asset, version, links, request submission and audit event in the caller's transaction.

    ``checked`` is None for a link-only registration: the original stays at ``plan["original_url"]``.
    """

    control = plan["control"]
    # Upload streams outside a DB transaction. Recheck and lock the assignment
    # immediately before recording, so reassignment during storage cannot write.
    if plan.get("retest_issue_id"):
        _require_retest_issue_executor(connection, caller.id, plan["retest_issue_id"])
    elif plan["request"]:
        current = connection.execute("SELECT assignee_id FROM evidence.evidence_requests WHERE id=%s FOR UPDATE",
                                     (plan["request"]["id"],)).fetchone()
        require_assignee(caller.id, current["assignee_id"] if current else None)
    elif control:
        require_control_executor(connection, caller.id, control["id"])
    for extra in plan["extra_controls"]:
        require_control_executor(connection, caller.id, extra)
    linked_controls = [control["id"], *plan["extra_controls"]] if control else []
    asset_id = ids.next_id(connection, ids.EVIDENCE_ASSET)
    version_id = ids.next_id(connection, ids.EVIDENCE_VERSION)
    connection.execute(
        """
        INSERT INTO evidence.evidence_assets (id, asset_key, owner_instance_id, owner_id, title, media_type, source_type, classification)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (asset_id, f"EVD-{int(asset_id[-6:]):03d}", plan["owner_instance_id"], caller.id,
         (title or "").strip() or (checked.original_filename.rsplit(".", 1)[0] if checked else plan["original_url"][:300]),
         checked.media_type if checked else None, "manual_upload" if checked else "external_reference", plan["classification"]),
    )
    metadata = {"original_filename": checked.original_filename, "size_bytes": checked.size_bytes,
                "storage_version_id": storage_version_id, "media_type": checked.media_type} if checked else {}
    if idempotency_key:
        metadata["idempotency_key"] = idempotency_key
    if plan["reviewer"]:
        metadata["reviewer_id"] = plan["reviewer"]["id"]
    connection.execute(
        """
        INSERT INTO evidence.evidence_versions
            (id, evidence_asset_id, version_no, storage_reference, original_url, sha256, content_status, submitted_by, valid_until, metadata)
        VALUES (%s, %s, 1, %s, %s, %s, 'available', %s, %s, %s)
        """,
        (version_id, asset_id, key, plan["original_url"], checked.digest if checked else None, caller.id, plan["valid_until"],
         json.dumps(metadata, ensure_ascii=False)),
    )
    start, end = plan["coverage"]
    if start or end:
        connection.execute(
            "INSERT INTO evidence.evidence_version_coverages (evidence_version_id, instance_id, coverage_start, coverage_end) VALUES (%s, %s, %s, %s)",
            (version_id, control["instance_id"] if control else plan["owner_instance_id"], start, end),
        )
    for instance_control_id in linked_controls:
        connection.execute(
            """
            INSERT INTO evidence.control_evidence_links (id, instance_control_id, evidence_asset_id, link_mode, purpose, linked_by)
            VALUES (%s, %s, %s, 'rolling', 'primary', %s)
            """,
            (ids.next_id(connection, ids.EVIDENCE_LINK), instance_control_id, asset_id, caller.id),
        )
    for test_run_id in plan["test_runs"]:
        connection.execute(
            "INSERT INTO testing.test_run_evidence (test_run_id, evidence_version_id, purpose) VALUES (%s, %s, 'submitted_evidence')",
            (test_run_id, version_id),
        )
    request = plan["request"]
    if request is not None:
        connection.execute(
            """
            INSERT INTO evidence.evidence_request_submissions (request_id, evidence_version_id, submission_no, submitted_by)
            VALUES (%s, %s, %s, %s)
            """,
            (request["id"], version_id, (request["submission_no"] or 0) + 1, caller.id),
        )
        connection.execute("UPDATE evidence.evidence_requests SET state = 'submitted', updated_at = now() WHERE id = %s", (request["id"],))
    _audit(connection, control["instance_id"] if control else plan["owner_instance_id"], caller, "evidence.uploaded", "evidence_version", version_id,
           {"evidence_asset_id": asset_id, "sha256": checked.digest if checked else None, "storage_reference": key, "original_url": plan["original_url"],
            "instance_control_ids": linked_controls, "test_run_ids": plan["test_runs"]})
    return asset_id


# --- links ------------------------------------------------------------------------

def link_evidence(connection: Connection, caller: Caller, instance_control_id: str, body: dict[str, Any]) -> dict[str, Any]:
    """Reuse an existing asset for another control without uploading the file again."""

    control = _require_instance_control(connection, instance_control_id)
    require_control_executor(connection, caller.id, instance_control_id)
    asset_id = body.get("evidence_asset_id")
    if not asset_id:
        raise ApiProblem(422, "EVIDENCE_REQUIRED", "연결할 증적(evidence_asset_id)을 지정하세요.")
    link_mode = body.get("link_mode") or "rolling"
    purpose = body.get("purpose") or "primary"
    if link_mode not in ("rolling", "snapshot"):
        raise ApiProblem(422, "INVALID_LINK_MODE", "link_mode는 rolling 또는 snapshot이어야 합니다.")
    if purpose not in ("primary", "supporting", "source", "remediation_proof"):
        raise ApiProblem(422, "INVALID_PURPOSE", "purpose 값이 올바르지 않습니다.")
    asset = connection.execute("SELECT id, status FROM evidence.evidence_assets WHERE id = %s", (asset_id,)).fetchone()
    if asset is None or asset["status"] != "active":
        raise ApiProblem(404, "NOT_FOUND", "증적을 찾을 수 없습니다.")
    snapshot = body.get("evidence_version_id")
    if link_mode == "snapshot":
        if not snapshot or connection.execute(
                "SELECT 1 FROM evidence.evidence_versions WHERE id = %s AND evidence_asset_id = %s", (snapshot, asset_id)).fetchone() is None:
            raise ApiProblem(422, "SNAPSHOT_VERSION_REQUIRED", "특정 버전 고정(snapshot)은 이 증적의 버전을 지정해야 합니다.")
    elif snapshot:
        raise ApiProblem(422, "VERSION_NOT_ALLOWED", "최신 사용 가능 버전 연결(rolling)에는 버전을 지정하지 않습니다.")
    # Serialize per control so two clicks cannot both pass the duplicate check.
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"evidence-link:{instance_control_id}",))
    if connection.execute(
            "SELECT 1 FROM evidence.control_evidence_links WHERE instance_control_id = %s AND evidence_asset_id = %s AND unlinked_at IS NULL",
            (instance_control_id, asset_id)).fetchone():
        raise ApiProblem(409, "LINK_ALREADY_ACTIVE", "이미 이 통제 항목에 연결된 증적입니다.")
    link = connection.execute(
        """
        INSERT INTO evidence.control_evidence_links (id, instance_control_id, evidence_asset_id, link_mode, snapshot_version_id, purpose, linked_by)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING *
        """,
        (ids.next_id(connection, ids.EVIDENCE_LINK), instance_control_id, asset_id, link_mode,
         snapshot if link_mode == "snapshot" else None, purpose, caller.id),
    ).fetchone()
    _audit(connection, control["instance_id"], caller, "evidence.linked", "evidence_link", link["id"],
           {"evidence_asset_id": asset_id, "instance_control_id": instance_control_id, "link_mode": link_mode})
    usable = _load_assets(connection, "asset.id = %s", (asset_id,))[0]["usable_version"]
    return _link_out({**link, "linked_by_name": caller.display_name}, usable)


def unlink_evidence(connection: Connection, caller: Caller, link_id: str) -> dict[str, Any]:
    """Record the unlink instead of deleting, so earlier audits can still see the link."""

    link = connection.execute(
        """
        SELECT link.*, control.instance_id FROM evidence.control_evidence_links AS link
        JOIN grc.instance_controls AS control ON control.id = link.instance_control_id
        WHERE link.id = %s FOR UPDATE OF link
        """,
        (link_id,),
    ).fetchone()
    if link is None:
        raise ApiProblem(404, "NOT_FOUND", "연결을 찾을 수 없습니다.")
    require_control_executor(connection, caller.id, link["instance_control_id"])
    if link["unlinked_at"] is not None:
        raise ApiProblem(409, "ALREADY_UNLINKED", "이미 해제된 연결입니다.")
    ended = connection.execute(
        "UPDATE evidence.control_evidence_links SET unlinked_at = now(), unlinked_by = %s WHERE id = %s RETURNING *",
        (caller.id, link_id),
    ).fetchone()
    _audit(connection, link["instance_id"], caller, "evidence.unlinked", "evidence_link", link_id,
           {"evidence_asset_id": link["evidence_asset_id"], "instance_control_id": link["instance_control_id"]})
    usable = _load_assets(connection, "asset.id = %s", (link["evidence_asset_id"],))[0]["usable_version"]
    return _link_out(ended, usable)


def get_library_item(connection: Connection, evidence_id: str) -> dict[str, Any]:
    items = _load_assets(connection, "asset.id = %s", (evidence_id,))
    if not items:
        raise ApiProblem(404, "NOT_FOUND", "증적을 찾을 수 없습니다.")
    return _public(items[0])


def create_request(connection: Connection, caller: Caller, body: dict[str, Any]) -> dict[str, Any]:
    missing = [field for field in ("instance_control_id", "title", "acceptance_criteria", "requested_from_ids", "due_at", "classification") if not body.get(field)]
    if missing:
        raise ApiProblem(422, "MISSING_FIELDS", f"필수 항목이 없습니다: {', '.join(missing)}")
    title = str(body["title"]).strip()
    if not title or len(title) > 300:
        raise ApiProblem(422, "INVALID_TITLE", "title은 1~300자여야 합니다.")
    if body["classification"] not in CLASSIFICATIONS:
        raise ApiProblem(422, "INVALID_CLASSIFICATION", f"classification은 {', '.join(sorted(CLASSIFICATIONS))} 중 하나여야 합니다.")
    if body.get("recurrence") and body["recurrence"] not in FREQUENCIES:
        raise ApiProblem(422, "INVALID_RECURRENCE", "recurrence 값이 올바르지 않습니다.")
    assignees = body["requested_from_ids"]
    if not isinstance(assignees, list) or len(assignees) != 1:
        raise ApiProblem(422, "SINGLE_ASSIGNEE_ONLY", "현재는 담당자 1명만 지정할 수 있습니다 (requested_from_ids에 1개).")
    assignee = connection.execute("SELECT id, display_name FROM iam.users WHERE id = %s AND status = 'active'", (assignees[0],)).fetchone()
    if assignee is None:
        raise ApiProblem(422, "UNKNOWN_ASSIGNEE", "담당자를 찾을 수 없습니다.")
    try:
        due_at = datetime.fromisoformat(str(body["due_at"]).replace("Z", "+00:00"))
    except ValueError as error:
        raise ApiProblem(422, "INVALID_DATETIME", "due_at은 RFC 3339 날짜·시각이어야 합니다.") from error
    if due_at.tzinfo is None:
        raise ApiProblem(422, "INVALID_DATETIME", "due_at에 시간대(예: Z, +09:00)를 포함하세요.")
    period_start = kst_date(body["target_period_start"], "target_period_start") if body.get("target_period_start") else None
    period_end = kst_date(body["target_period_end"], "target_period_end") if body.get("target_period_end") else None
    if period_start and period_end and period_end < period_start:
        raise ApiProblem(422, "INVALID_PERIOD", "대상 기간의 끝이 시작보다 빠릅니다.")

    control = _require_instance_control(connection, body["instance_control_id"])
    require_control_executor(connection, caller.id, control["id"])
    request_id = ids.next_id(connection, ids.EVIDENCE_REQUEST)
    row = connection.execute(
        """
        INSERT INTO evidence.evidence_requests
            (id, instance_control_id, assignee_id, requested_by, title, request_policy, due_at, target_period_start, target_period_end, state)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'open')
        RETURNING *
        """,
        (request_id, control["id"], assignee["id"], caller.id, title, str(body["acceptance_criteria"]).strip(), due_at, period_start, period_end),
    ).fetchone()
    _audit(connection, control["instance_id"], caller, "evidence_request.created", "evidence_request", request_id,
           {"title": title, "assignee_id": assignee["id"], "due_at": iso(due_at)})

    request = {**row, "assignee_name": assignee["display_name"], "control_key": control["control_key"],
               "control_title": control["title"], "instance_name": control["instance_name"]}
    return _request_out(request, [], classification=body["classification"], recurrence=body.get("recurrence"))


def review_version(connection: Connection, caller: Caller, version_id: str, body: dict[str, Any], idempotency_key: str) -> dict[str, Any]:
    """Only the designated reviewer decides, including their own submission."""
    decision = body.get("decision")
    if set(body) - {"decision", "comment"}:
        raise ApiProblem(422, "INVALID_REVIEW", "알 수 없는 검토 요청 필드입니다.")
    comment = body.get("comment") or ""
    if decision not in {"accepted", "rejected", "needs_information"} or not isinstance(comment, str):
        raise ApiProblem(422, "INVALID_REVIEW", "검토 결정과 의견을 확인하세요.")
    if decision != "accepted" and not comment.strip():
        raise ApiProblem(422, "REVIEW_COMMENT_REQUIRED", "반려·보완 요청에는 사유가 필요합니다.")
    version = connection.execute("SELECT * FROM evidence.evidence_versions WHERE id=%s FOR UPDATE", (version_id,)).fetchone()
    if version is None:
        raise ApiProblem(404, "EVIDENCE_VERSION_NOT_FOUND", "증적 버전을 찾을 수 없습니다.")
    metadata = version["metadata"] or {}
    if isinstance(metadata, str):
        metadata = json.loads(metadata)
    # Pre-migration versions without an explicit reviewer use the asset owner.
    asset = connection.execute("SELECT owner_id, owner_instance_id FROM evidence.evidence_assets WHERE id=%s FOR SHARE",
                               (version["evidence_asset_id"],)).fetchone()
    require_assignee(caller.id, metadata.get("reviewer_id") or asset["owner_id"])
    import hashlib
    fingerprint = hashlib.sha256(json.dumps({"version_id": version_id, **body}, sort_keys=True).encode()).hexdigest()
    saved = connection.execute("SELECT fingerprint,response FROM workflow.idempotency WHERE actor_id=%s AND operation='reviewEvidenceVersion' AND key=%s",
                               (caller.id, idempotency_key)).fetchone()
    if saved:
        if saved["fingerprint"] != fingerprint:
            raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "같은 키에 다른 검토 요청을 보낼 수 없습니다.")
        return json.loads(saved["response"])
    if version["content_status"] != "available":
        raise ApiProblem(409, "EVIDENCE_NOT_AVAILABLE", "파일 검사가 완료된 증적만 검토할 수 있습니다.")
    if connection.execute("SELECT 1 FROM evidence.evidence_version_reviews WHERE evidence_version_id=%s", (version_id,)).fetchone():
        raise ApiProblem(409, "EVIDENCE_ALREADY_REVIEWED", "이미 검토 결과가 기록된 버전입니다.")
    connection.execute("INSERT INTO evidence.evidence_version_reviews (evidence_version_id, reviewer_id, decision, comment) VALUES (%s,%s,%s,%s)",
                       (version_id, caller.id, decision, comment.strip()))
    _audit(connection, asset["owner_instance_id"], caller, "evidence.reviewed", "evidence_version", version_id,
           {"decision": decision, "comment": comment.strip()})
    result = next(item for item in get_evidence(connection, version["evidence_asset_id"], {"versions"})["versions"] if item["id"] == version_id)
    connection.execute("INSERT INTO workflow.idempotency (actor_id,operation,key,fingerprint,response,status) VALUES (%s,'reviewEvidenceVersion',%s,%s,%s,201)",
                       (caller.id, idempotency_key, fingerprint, json.dumps(result)))
    return result


# --- evidence requests (read) ----------------------------------------------------

REQUEST_STATUS = {"not_submitted": "open", "submitted": "in_review", "completed": "accepted", "rejected": "rejected"}


def _request_out(request: dict[str, Any], submissions: list[dict[str, Any]], *, classification: str = "internal",
                 recurrence: str | None = None) -> dict[str, Any]:
    """Shape one request. ``display_state`` follows the review of the latest submission."""

    current = submissions[-1] if submissions else None
    if current is None:
        display_state = "not_submitted"
    else:
        display_state = {"accepted": "completed", "rejected": "rejected"}.get(current["review_status"], "submitted")
    overdue = (display_state in ("not_submitted", "rejected") and request["due_at"] is not None
               and request["due_at"] < datetime.now(timezone.utc))
    return {
        "id": request["id"],
        "permissions": capabilities(request_actor_id(), request["assignee_id"]),
        "created_at": iso(request["created_at"]),
        "created_by": request["requested_by"],
        "updated_at": iso(request["updated_at"]),
        "updated_by": request["requested_by"],
        "record_version": 1,
        "instance_control_id": request["instance_control_id"],
        "title": request["title"],
        "acceptance_criteria": request["request_policy"] or "",
        "requested_from_ids": [request["assignee_id"]] if request["assignee_id"] else [],
        "due_at": iso(request["due_at"]),
        "recurrence": recurrence,
        # The DB has no classification column yet; requests are internal unless the creator said otherwise.
        "classification": classification,
        "status": REQUEST_STATUS[display_state],
        "due_state": "overdue" if overdue else "on_time",
        "current_version_id": current["evidence_version_id"] if current else None,
        "assignee": actor(request["assignee_id"], request["assignee_name"]),
        "target_period_start": start_of_day_utc(request["target_period_start"]),
        "target_period_end": end_of_day_utc(request["target_period_end"]),
        "display_state": display_state,
        "submissions": submissions,
        "instance_control": {"id": request["instance_control_id"], "control_key": request["control_key"],
                             "title": request["control_title"], "instance_name": request["instance_name"]},
    }


def _load_requests(connection: Connection, instance_control_id: str | None) -> list[dict[str, Any]]:
    requests = connection.execute(
        """
        SELECT request.*, assignee.display_name AS assignee_name, common.control_key, common.title AS control_title,
               instance.name AS instance_name
        FROM evidence.evidence_requests AS request
        JOIN grc.instance_controls AS control ON control.id = request.instance_control_id
        JOIN catalog.common_controls AS common ON common.id = control.common_control_id
        JOIN grc.instances AS instance ON instance.id = control.instance_id
        LEFT JOIN iam.users AS assignee ON assignee.id = request.assignee_id
        WHERE request.state NOT IN ('draft', 'cancelled') AND (%(control)s::text IS NULL OR request.instance_control_id = %(control)s)
        ORDER BY request.due_at NULLS LAST, request.id
        """,
        {"control": instance_control_id},
    ).fetchall()
    submissions: dict[str, list[dict[str, Any]]] = {}
    for row in connection.execute(
        """
        SELECT submission.*, version.evidence_asset_id, version.version_no, asset.title AS evidence_title,
               submitter.display_name AS submitted_by_name, review.decision, review.comment
        FROM evidence.evidence_request_submissions AS submission
        JOIN evidence.evidence_versions AS version ON version.id = submission.evidence_version_id
        JOIN evidence.evidence_assets AS asset ON asset.id = version.evidence_asset_id
        LEFT JOIN iam.users AS submitter ON submitter.id = submission.submitted_by
        LEFT JOIN LATERAL (
            SELECT decision, comment FROM evidence.evidence_version_reviews
            WHERE evidence_version_id = version.id ORDER BY reviewed_at DESC, id DESC LIMIT 1
        ) AS review ON true
        WHERE submission.request_id = ANY(%s)
        ORDER BY submission.request_id, submission.submission_no
        """,
        ([request["id"] for request in requests],),
    ).fetchall():
        submissions.setdefault(row["request_id"], []).append({
            "id": str(row["id"]),
            "submission_no": row["submission_no"],
            "evidence_version_id": row["evidence_version_id"],
            "evidence_asset_id": row["evidence_asset_id"],
            "evidence_title": row["evidence_title"],
            "version_no": row["version_no"],
            "submitted_by": actor(row["submitted_by"], row["submitted_by_name"]),
            "submitted_at": iso(row["submitted_at"]),
            "review_status": row["decision"] or "pending_review",
            "review_comment": row["comment"],
        })
    return [_request_out(request, submissions.get(request["id"], [])) for request in requests]


def list_requests(connection: Connection, *, instance_control_id: str | None, due_state: str | None,
                  due_before: datetime | None, cursor: str | None, limit: int) -> dict[str, Any]:
    if instance_control_id:
        _require_instance_control(connection, instance_control_id)
    rows = [
        row for row in _load_requests(connection, instance_control_id)
        if (not due_state or row["due_state"] == due_state)
        and (not due_before or (row["due_at"] and datetime.fromisoformat(row["due_at"].replace("Z", "+00:00")) < due_before))
    ]
    return _page(rows, cursor, limit)


def summary(connection: Connection, *, instance_id: str | None) -> dict[str, Any]:
    items = list_evidence(connection, q=None, instance_id=instance_id, review_status=None, validity=None,
                          source_type=None, cursor=None, limit=10**9)["data"]
    requests = [row for row in _load_requests(connection, None)
                if not instance_id or _control_instance(connection, row["instance_control_id"]) == instance_id]
    # Still waiting for a (re)submission: not submitted yet, or the last submission was rejected.
    waiting = [row for row in requests if row["display_state"] in ("not_submitted", "rejected")]
    return {
        "as_of": iso(datetime.now(timezone.utc)),
        # Versions a person has to check. The collector's own versions are judged by their test run, not reviewed here.
        "pending_review": sum(1 for item in items if item["source_type"] != "connector" and item["latest_version"]
                              and item["latest_version"]["review_status"] == "pending_review"),
        "expiring_within_7_days": sum(1 for item in items if item["usable_version"] and item["usable_version"]["validity_status"] == "expiring"),
        "overdue_requests": sum(1 for row in waiting if row["due_state"] == "overdue"),
        # due + overdue = every request still waiting for evidence; the two never overlap.
        "due_requests": sum(1 for row in waiting if row["due_state"] == "on_time"),
        # Evidence a control can rely on now: an accepted version that has not expired (usable_version).
        "approved_evidence": sum(1 for item in items if item["usable_version"]),
    }


def _control_instance(connection: Connection, instance_control_id: str) -> str:
    return connection.execute("SELECT instance_id FROM grc.instance_controls WHERE id = %s", (instance_control_id,)).fetchone()["instance_id"]


def delete_object_quietly(key: str) -> None:
    """Roll back an object after the DB transaction failed; never mask the original error."""

    try:
        storage.delete(key)
    except Exception:  # noqa: BLE001 - cleanup must not replace the DB error being raised
        logger.exception("Could not delete orphaned evidence object %s; remove it manually", key)


# --- connector sources (사내 관리) ------------------------------------------------

# Drive files are stored as their own Evidence Assets; listing them again as a
# connector source would show the same document twice.
DOCUMENT_SOURCES = frozenset({"Google Drive", "Google Drive personnel", "TVM evidence exports"})


def list_connector_sources(connection: Connection) -> dict[str, Any]:
    """Connector sources used by each control's latest Test & Review snapshot.

    Most connectors (AWS IAM Credential Report, Trivy, Prowler …) keep their
    result only inside the per-control snapshot, so they have no Evidence Asset
    of their own.  This read groups the controls by the source they were
    verified with, using the append-only index from migration 0039.  A snapshot
    that was not indexed yet is simply absent until the worker reaches it.
    """

    rows = connection.execute(
        """
        WITH latest AS (
            SELECT DISTINCT ON (snapshot.instance_control_id)
                   snapshot.test_run_id, snapshot.instance_control_id, snapshot.collected_at, snapshot.evidence_version_id
            FROM testing.live_verification_snapshots AS snapshot
            ORDER BY snapshot.instance_control_id, snapshot.collected_at DESC, snapshot.test_run_id DESC
        )
        SELECT source.source, source.judgment, source.observation_count, source.unconnected_count,
               latest.instance_control_id, latest.collected_at, latest.evidence_version_id,
               control.instance_id, instance.name AS instance_name, instance.instance_type,
               common.control_key, common.title AS control_title
        FROM latest
        JOIN testing.live_verification_snapshot_sources AS source ON source.test_run_id = latest.test_run_id
        JOIN grc.instance_controls AS control ON control.id = latest.instance_control_id
        JOIN grc.instances AS instance ON instance.id = control.instance_id
        JOIN catalog.common_controls AS common ON common.id = control.common_control_id
        WHERE NOT (source.source = ANY(%s))
        ORDER BY source.source, common.control_key, instance.name, latest.instance_control_id
        """,
        (sorted(DOCUMENT_SOURCES),),
    ).fetchall()
    sources: dict[str, dict[str, Any]] = {}
    for row in rows:
        item = sources.setdefault(row["source"], {"source": row["source"], "latest_collected_at": None, "usages": []})
        collected_at = iso(row["collected_at"])
        if item["latest_collected_at"] is None or (collected_at or "") > item["latest_collected_at"]:
            item["latest_collected_at"] = collected_at
        item["usages"].append({
            "instance_control_id": row["instance_control_id"],
            "instance": {"id": row["instance_id"], "name": row["instance_name"], "type": INSTANCE_TYPE_TO_API.get(row["instance_type"], row["instance_type"])},
            "common_control": {"control_key": row["control_key"], "title": row["control_title"]},
            "collected_at": collected_at,
            "judgment": row["judgment"],
            "observation_count": row["observation_count"],
            "connection_state": "unconnected" if row["unconnected_count"] >= row["observation_count"] else "connected",
            "snapshot_evidence_version_id": row["evidence_version_id"],
        })
    data = sorted(sources.values(), key=lambda item: (item["latest_collected_at"] or "", item["source"]), reverse=True)
    return {"as_of": iso(datetime.now(timezone.utc)), "data": data}
