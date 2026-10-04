"""Audit evidence bundle: fix the selection at a point in time, then export exactly that selection as a ZIP.

The selection is stored in ``audit.audit_package_*`` when the draft is created, so a later export
contains the versions the auditor previewed even if evidence changed in between.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import tempfile
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from gapzero import ids, storage
from gapzero.auth import Caller
from gapzero.errors import ApiProblem
from gapzero.evidence import file_check
from gapzero.evidence.service import KST, Connection, _audit, end_of_day_utc, iso

TIME_ZONE = "Asia/Seoul"


def _as_of(value: Any) -> datetime:
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError as error:
        raise ApiProblem(422, "INVALID_DATETIME", "as_of_at은 RFC 3339 날짜·시각이어야 합니다.") from error
    if parsed.tzinfo is None:
        raise ApiProblem(422, "INVALID_DATETIME", "as_of_at에 시간대(예: Z, +09:00)를 포함하세요.")
    if parsed > datetime.now(timezone.utc):
        raise ApiProblem(422, "AS_OF_IN_FUTURE", "기준 일시는 현재 이전이어야 합니다.")
    return parsed


def _select(versions: list[dict[str, Any]], connector: bool, as_of: datetime) -> tuple[dict[str, Any] | None, str | None]:
    """Highest version that was checked, valid and available at ``as_of``; otherwise why nothing qualifies."""
    day = as_of.astimezone(KST).date()
    in_time = [version for version in versions if version["content_status"] == "available" and (
        # ponytail: the collector's versions are judged by their test run and never reviewed here, so they count as checked.
        connector or (version["decision"] == "accepted" and version["reviewed_at"] <= as_of))]
    for version in in_time:
        if (version["valid_from"] is None or version["valid_from"] <= day) and (version["valid_until"] is None or version["valid_until"] >= day):
            return version, None
    if in_time:
        return None, "expired_at_as_of"
    if any(version["decision"] == "accepted" for version in versions):
        return None, "accepted_after_as_of"
    return None, "no_accepted_version"


def create(connection: Connection, caller: Caller, body: dict[str, Any]) -> dict[str, Any]:
    if not body.get("instance_id") or not body.get("as_of_at"):
        raise ApiProblem(422, "MISSING_FIELDS", "필수 항목이 없습니다: instance_id, as_of_at")
    as_of = _as_of(body["as_of_at"])
    instance = connection.execute("SELECT id FROM grc.instances WHERE id = %s", (body["instance_id"],)).fetchone()
    if instance is None:
        raise ApiProblem(404, "INSTANCE_NOT_FOUND", "조직 범위를 찾을 수 없습니다.")
    controls = connection.execute(
        """
        SELECT control.id, common.control_key, common.title
        FROM grc.instance_controls AS control
        JOIN catalog.common_controls AS common ON common.id = control.common_control_id
        LEFT JOIN LATERAL (
            SELECT decision FROM grc.applicability_decisions
            WHERE instance_control_id = control.id AND decided_at <= %(as_of)s ORDER BY decided_at DESC, id DESC LIMIT 1
        ) AS applicability ON true
        WHERE control.instance_id = %(instance)s AND control.created_at <= %(as_of)s
          AND applicability.decision IS DISTINCT FROM 'not_applicable'
        ORDER BY common.control_key
        """,
        {"instance": instance["id"], "as_of": as_of},
    ).fetchall()
    if not controls:
        raise ApiProblem(422, "AS_OF_BEFORE_HISTORY", "기준 일시에 적용된 통제가 없어 그 시점의 상태를 재현할 수 없습니다.")
    links = connection.execute(
        """
        SELECT link.instance_control_id, link.evidence_asset_id, link.link_mode, link.snapshot_version_id,
               asset.title, asset.asset_key, asset.source_type
        FROM evidence.control_evidence_links AS link
        JOIN evidence.evidence_assets AS asset ON asset.id = link.evidence_asset_id
        WHERE link.instance_control_id = ANY(%s) AND link.linked_at <= %s AND (link.unlinked_at IS NULL OR link.unlinked_at > %s)
        ORDER BY link.linked_at
        """,
        ([control["id"] for control in controls], as_of, as_of),
    ).fetchall()
    versions: dict[str, list[dict[str, Any]]] = {}
    for version in connection.execute(
        """
        SELECT version.id, version.evidence_asset_id, version.version_no, version.storage_reference, version.sha256,
               version.content_status, version.valid_from, version.valid_until, version.original_url, version.metadata,
               review.decision, review.reviewed_at, reviewer.display_name AS reviewer_name
        FROM evidence.evidence_versions AS version
        LEFT JOIN LATERAL (
            SELECT decision, reviewed_at, reviewer_id FROM evidence.evidence_version_reviews
            WHERE evidence_version_id = version.id ORDER BY reviewed_at DESC, id DESC LIMIT 1
        ) AS review ON true
        LEFT JOIN iam.users AS reviewer ON reviewer.id = review.reviewer_id
        WHERE version.evidence_asset_id = ANY(%s) AND version.submitted_at <= %s
        ORDER BY version.evidence_asset_id, version.version_no DESC
        """,
        ([link["evidence_asset_id"] for link in links], as_of),
    ).fetchall():
        versions.setdefault(version["evidence_asset_id"], []).append(version)

    rows_by_control: dict[str, list[dict[str, Any]]] = {control["id"]: [] for control in controls}
    included: dict[str, dict[str, Any]] = {}
    for link in links:
        candidates = versions.get(link["evidence_asset_id"], [])
        if link["link_mode"] == "snapshot":
            candidates = [version for version in candidates if version["id"] == link["snapshot_version_id"]]
        chosen, reason = _select(candidates, link["source_type"] == "connector", as_of)
        row = {"evidence_asset_id": link["evidence_asset_id"], "evidence_title": link["title"], "evidence_version_id": None,
               "version_no": None, "result": "missing", "missing_reason": reason, "original_url": None}
        if chosen:
            row.update(evidence_version_id=chosen["id"], version_no=chosen["version_no"])
            if chosen["storage_reference"]:
                row.update(result="included", missing_reason=None)
                metadata = chosen["metadata"] or {}
                included[chosen["id"]] = {
                    "evidence_asset_id": link["evidence_asset_id"], "asset_key": link["asset_key"], "title": link["title"],
                    "version_no": chosen["version_no"], "sha256": chosen["sha256"], "storage_reference": chosen["storage_reference"],
                    "storage_version_id": metadata.get("storage_version_id"), "file_name": metadata.get("original_filename"),
                    "reviewer": chosen["reviewer_name"], "reviewed_at": iso(chosen["reviewed_at"]),
                    "expires_at": end_of_day_utc(chosen["valid_until"]),
                }
            else:
                row.update(missing_reason="original_not_stored", original_url=chosen["original_url"])
        rows_by_control[link["instance_control_id"]].append(row)

    # What the control's latest finished test said at that time, so the auditor sees evidence and judgement together.
    tests = {row["instance_control_id"]: row for row in connection.execute(
        """
        SELECT DISTINCT ON (instance_control_id) id, instance_control_id, status, finding_summary, completed_at
        FROM testing.test_runs
        WHERE instance_control_id = ANY(%s) AND completed_at <= %s AND status IN ('passed', 'failed', 'blocked', 'inconclusive')
        ORDER BY instance_control_id, completed_at DESC, id DESC
        """,
        ([control["id"] for control in controls], as_of),
    ).fetchall()}

    package_id = ids.next_id(connection, ids.AUDIT_PACKAGE)
    connection.execute("INSERT INTO audit.audit_packages (id, instance_id, as_of_at) VALUES (%s, %s, %s)", (package_id, instance["id"], as_of))
    for control in controls:
        rows = rows_by_control[control["id"]] or [{
            "evidence_asset_id": None, "evidence_title": None, "evidence_version_id": None, "version_no": None,
            "result": "missing", "missing_reason": "no_linked_evidence", "original_url": None}]
        test = tests.get(control["id"])
        snapshot = {"control_key": control["control_key"], "control_title": control["title"], "rows": rows,
                    "test": {"test_run_id": test["id"], "status": test["status"], "completed_at": iso(test["completed_at"]),
                             "finding_summary": test["finding_summary"]} if test else None}
        if test:
            connection.execute("INSERT INTO audit.audit_package_test_runs (audit_package_id, test_run_id, snapshot) VALUES (%s, %s, %s)",
                               (package_id, test["id"], json.dumps(snapshot["test"], ensure_ascii=False)))
        connection.execute("INSERT INTO audit.audit_package_control_items (audit_package_id, instance_control_id, snapshot) VALUES (%s, %s, %s)",
                           (package_id, control["id"], json.dumps(snapshot, ensure_ascii=False)))
    for version_id, snapshot in included.items():
        connection.execute("INSERT INTO audit.audit_package_evidence_versions (audit_package_id, evidence_version_id, snapshot) VALUES (%s, %s, %s)",
                           (package_id, version_id, json.dumps(snapshot, ensure_ascii=False)))
    _audit(connection, instance["id"], caller, "audit_package.created", "audit_package", package_id,
           {"as_of_at": iso(as_of), "controls": len(controls), "included_versions": len(included)})
    return get(connection, package_id)


def get(connection: Connection, package_id: str) -> dict[str, Any]:
    package = connection.execute(
        """
        SELECT package.*, instance.name AS instance_name,
               (SELECT min(created_at) FROM grc.instance_controls WHERE instance_id = package.instance_id) AS reproducible_since
        FROM audit.audit_packages AS package JOIN grc.instances AS instance ON instance.id = package.instance_id
        WHERE package.id = %s
        """,
        (package_id,),
    ).fetchone()
    if package is None:
        raise ApiProblem(404, "NOT_FOUND", "감사 증적 묶음을 찾을 수 없습니다.")
    rows = [
        {"instance_control_id": item["instance_control_id"], "control_key": item["snapshot"]["control_key"],
         "control_title": item["snapshot"]["control_title"], **row,
         "test_status": (item["snapshot"].get("test") or {}).get("status"), "tested_at": (item["snapshot"].get("test") or {}).get("completed_at"),
         "test_run_id": (item["snapshot"].get("test") or {}).get("test_run_id"), "test_summary": (item["snapshot"].get("test") or {}).get("finding_summary")}
        for item in connection.execute(
            "SELECT instance_control_id, snapshot FROM audit.audit_package_control_items WHERE audit_package_id = %s", (package_id,)).fetchall()
        for row in item["snapshot"]["rows"]
    ]
    rows.sort(key=lambda row: (row["result"] != "missing", row["control_key"]))  # missing rows first
    covered = {row["instance_control_id"] for row in rows if row["result"] == "included"}
    return {
        "id": package["id"],
        "instance": {"id": package["instance_id"], "name": package["instance_name"]},
        "as_of_at": iso(package["as_of_at"]),
        "time_zone": TIME_ZONE,
        "status": "sealed" if package["status"] == "sealed" else "draft",
        "included_version_count": len({row["evidence_version_id"] for row in rows if row["result"] == "included"}),
        "missing_control_count": len({row["instance_control_id"] for row in rows} - covered),
        "reproducible_since": iso(package["reproducible_since"]),
        "rows": rows,
    }


def list_packages(connection: Connection, instance_id: str | None) -> dict[str, Any]:
    """Earlier bundles, newest first, so a selection that was already fixed can be opened again."""
    rows = connection.execute(
        """
        SELECT package.id, package.instance_id, instance.name AS instance_name, package.as_of_at, package.status, package.created_at
        FROM audit.audit_packages AS package JOIN grc.instances AS instance ON instance.id = package.instance_id
        WHERE %(instance)s::text IS NULL OR package.instance_id = %(instance)s
        ORDER BY package.created_at DESC, package.id DESC LIMIT 20
        """,
        {"instance": instance_id},
    ).fetchall()
    data = [{"id": row["id"], "instance": {"id": row["instance_id"], "name": row["instance_name"]}, "as_of_at": iso(row["as_of_at"]),
             "status": "sealed" if row["status"] == "sealed" else "draft", "created_at": iso(row["created_at"])} for row in rows]
    return {"data": data, "page": {"next_cursor": None, "limit": len(data)}}


def _csv(header: list[str], lines: list[list[Any]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(lines)
    return buffer.getvalue().encode("utf-8-sig")  # BOM so Excel opens Korean text correctly


def export(connection: Connection, caller: Caller, package_id: str) -> dict[str, Any]:
    """Build files/, manifest.csv, missing.csv and bundle.json from the fixed selection and hand out a short-lived link."""
    package = get(connection, package_id)
    stored = {row["evidence_version_id"]: row["snapshot"] for row in connection.execute(
        "SELECT evidence_version_id, snapshot FROM audit.audit_package_evidence_versions WHERE audit_package_id = %s", (package_id,)).fetchall()}
    paths: dict[str, str] = {}
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "package.zip"
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as bundle:
            for version_id, snapshot in sorted(stored.items()):
                try:
                    data = storage.get_bytes(snapshot["storage_reference"], version_id=snapshot["storage_version_id"],
                                             maximum_bytes=file_check.max_upload_bytes())
                except Exception as error:  # noqa: BLE001 - any storage failure means the bundle would be incomplete
                    raise ApiProblem(409, "ORIGINAL_UNAVAILABLE",
                                     f"{snapshot['asset_key']} v{snapshot['version_no']}의 보관 파일을 읽지 못했습니다. 묶음을 만들지 않았습니다.") from error
                if hashlib.sha256(data).hexdigest() != snapshot["sha256"].removeprefix("sha256:"):
                    raise ApiProblem(409, "INTEGRITY_MISMATCH",
                                     f"{snapshot['asset_key']} v{snapshot['version_no']}의 보관 파일이 등록된 SHA-256과 다릅니다. 묶음을 만들지 않았습니다.")
                name = re.sub(r'[\\/:*?"<>|]', "_", snapshot["file_name"] or snapshot["title"])
                paths[version_id] = f"files/{snapshot['asset_key']}_v{snapshot['version_no']}_{name}"
                bundle.writestr(paths[version_id], data)
            included = [row for row in package["rows"] if row["result"] == "included"]
            bundle.writestr("manifest.csv", _csv(
                ["조직 범위", "통제", "통제명", "증적 ID", "증적명", "버전 ID", "버전", "파일 경로", "SHA-256", "확인자", "확인일", "유효기한"],
                [[package["instance"]["name"], row["control_key"], row["control_title"], row["evidence_asset_id"], row["evidence_title"],
                  row["evidence_version_id"], row["version_no"], paths[row["evidence_version_id"]],
                  stored[row["evidence_version_id"]]["sha256"], stored[row["evidence_version_id"]]["reviewer"] or "자동 수집",
                  stored[row["evidence_version_id"]]["reviewed_at"], stored[row["evidence_version_id"]]["expires_at"]] for row in included]))
            bundle.writestr("missing.csv", _csv(
                ["조직 범위", "통제", "통제명", "증적 ID", "증적명", "누락 사유", "원본 링크"],
                [[package["instance"]["name"], row["control_key"], row["control_title"], row["evidence_asset_id"], row["evidence_title"],
                  row["missing_reason"], row["original_url"]] for row in package["rows"] if row["result"] == "missing"]))
            seen: set[str] = set()
            bundle.writestr("tests.csv", _csv(
                ["조직 범위", "통제", "통제명", "시험 결과", "시험 완료일", "시험 ID", "요약"],
                [[package["instance"]["name"], row["control_key"], row["control_title"], row["test_status"] or "시험 없음", row["tested_at"],
                  row["test_run_id"], row["test_summary"]]
                 for row in sorted(package["rows"], key=lambda row: row["control_key"])
                 if not (row["instance_control_id"] in seen or seen.add(row["instance_control_id"]))]))
            bundle.writestr("bundle.json", json.dumps({**package, "files": paths}, ensure_ascii=False, indent=2))
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        # ponytail: export objects are not cleaned up here; add a lifecycle rule on the exports/ prefix when the bucket grows.
        key = f"exports/{ids.TENANT}/{package_id}/{digest[:12]}.zip"
        storage.put_file(key, target, digest, "application/zip")
    connection.execute(
        "UPDATE audit.audit_packages SET status = 'sealed', manifest_hash = %s, sealed_by = %s, sealed_at = now() WHERE id = %s AND status = 'open'",
        ("sha256:" + digest, caller.id, package_id))
    _audit(connection, package["instance"]["id"], caller, "audit_package.exported", "audit_package", package_id, {"sha256": digest, "files": len(paths)})
    file_name = f"audit-package-{package_id}.zip"
    return {"url": storage.presigned_get(key, file_name),
            "expires_at": iso(datetime.now(timezone.utc) + timedelta(seconds=storage.PRESIGNED_URL_SECONDS)), "file_name": file_name}
