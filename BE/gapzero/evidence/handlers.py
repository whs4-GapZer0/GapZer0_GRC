"""HTTP layer for the Sprint 1 evidence operations: parse the request, call the service, shape the response.

Registered by operationId in ``app.py``; every other documented operation stays a 501 scaffold.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from flask import Response, jsonify, request

from gapzero import db, storage
from gapzero.auth import current_user
from gapzero.errors import ApiProblem
from gapzero.evidence import audit_package, file_check, service

REVIEW_FILTERS = {"pending_review", "accepted", "rejected", "needs_information", "no_version"}
VALIDITY_FILTERS = {"valid", "expiring", "expired", "no_expiry", "no_usable_version"}
SOURCE_FILTERS = {"manual_upload", "link", "connector"}


def _enum_arg(name: str, allowed: set[str]) -> str | None:
    value = request.args.get(name)
    if value is not None and value not in allowed:
        raise ApiProblem(400, "INVALID_FILTER", f"{name}는 {', '.join(sorted(allowed))} 중 하나여야 합니다.")
    return value


def _limit() -> int:
    try:
        limit = int(request.args.get("limit", "50"))
    except ValueError as error:
        raise ApiProblem(400, "INVALID_LIMIT", "limit은 숫자여야 합니다.") from error
    if not 1 <= limit <= 100:
        raise ApiProblem(400, "INVALID_LIMIT", "limit은 1~100 사이여야 합니다.")
    return limit


def list_evidence() -> Response:
    q = (request.args.get("q") or "").strip() or None
    with db.transaction() as connection:
        page = service.list_evidence(
            connection,
            q=q,
            instance_id=request.args.get("instance_id"),
            review_status=_enum_arg("review_status", REVIEW_FILTERS),
            validity=_enum_arg("validity_status", VALIDITY_FILTERS),
            source_type=_enum_arg("source_type", SOURCE_FILTERS),
            cursor=request.args.get("cursor"),
            limit=_limit(),
        )
    return jsonify(page)


def get_evidence(evidenceId: str) -> Response:  # noqa: N803 - OpenAPI path parameter name
    include = {part.strip() for part in (request.args.get("include") or "").split(",") if part.strip()}
    if include - {"versions", "usages"}:
        raise ApiProblem(400, "INVALID_INCLUDE", "include는 versions, usages만 사용할 수 있습니다.")
    with db.transaction() as connection:
        return jsonify(service.get_evidence(connection, evidenceId, include))


def list_instance_control_evidence_links(instanceControlId: str) -> Response:  # noqa: N803
    with db.transaction() as connection:
        page = service.list_control_links(
            connection,
            instanceControlId,
            review_status=_enum_arg("review_status", REVIEW_FILTERS),
            validity=_enum_arg("validity_status", VALIDITY_FILTERS),
            cursor=request.args.get("cursor"),
            limit=_limit(),
        )
    return jsonify(page)


def upload_evidence() -> tuple[Response, int, dict[str, str]]:
    form: dict[str, Any] = {key: request.form.get(key) for key in request.form}
    form["additional_instance_control_ids"] = request.form.getlist("additional_instance_control_ids")
    form["verification_result_ids"] = request.form.getlist("verification_result_ids")
    return _upload(form)


def _upload(form: dict[str, Any]) -> tuple[Response, int, dict[str, str]]:
    upload = request.files.get("file")
    if upload is None and not form.get("original_url"):
        raise ApiProblem(422, "FILE_REQUIRED", "업로드할 파일(file)이 없습니다.")
    idempotency_key = (request.headers.get("Idempotency-Key") or "").strip() or None

    # 1) Validate the caller and every reference before any bytes are stored.
    with db.transaction() as connection:
        caller = current_user(connection)
        service.authorize_upload(connection, form, caller)
        if idempotency_key:
            existing = service.find_idempotent_upload(connection, caller, idempotency_key)
            if existing:
                return jsonify(service.get_library_item(connection, existing)), 200, {"Location": f"/api/v1/evidence/{existing}"}
        plan = service.prepare_upload(connection, form, caller)
        if upload is None:
            # Link only: the original stays at its URL, so there is nothing to check or store.
            asset_id = service.record_upload(connection, caller, plan, None, None, None, form.get("title"), idempotency_key)
            return jsonify(service.get_library_item(connection, asset_id)), 201, {"Location": f"/api/v1/evidence/{asset_id}"}

    # 2) Stream to a temp file and check it, 3) store in S3, 4) record in one DB transaction.
    checked = file_check.receive(upload.stream, upload.filename or "")
    key = service.object_key()
    try:
        # The same file is already evidence: link it to more controls instead of storing a second copy.
        with db.transaction() as connection:
            duplicate = service.find_duplicate_file(connection, checked.digest)
        if duplicate:
            raise ApiProblem(
                409, "DUPLICATE_EVIDENCE_FILE",
                f"이미 등록된 증적 {duplicate['asset_key']} '{duplicate['title']}' v{duplicate['version_no']}과 같은 파일입니다. "
                "다시 올리지 말고 '기존 증적 연결'로 이 통제에 연결하세요.",
                extra={"existing_evidence_id": duplicate["id"], "existing_asset_key": duplicate["asset_key"]},
            )
        storage_version_id = storage.put_file(key, checked.path, checked.sha256_hex, checked.media_type)
        try:
            with db.transaction() as connection:
                plan = service.prepare_upload(connection, form, caller)
                asset_id = service.record_upload(connection, caller, plan, checked, key, storage_version_id, form.get("title"), idempotency_key)
                item = service.get_library_item(connection, asset_id)
        except BaseException:
            service.delete_object_quietly(key)
            raise
    finally:
        checked.discard()
    return jsonify(item), 201, {"Location": f"/api/v1/evidence/{asset_id}"}


def create_evidence_request() -> tuple[Response, int, dict[str, str]]:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiProblem(400, "INVALID_JSON", "JSON 본문이 필요합니다.")
    with db.transaction() as connection:
        caller = current_user(connection)
        created = service.create_request(connection, caller, body)
    return jsonify(created), 201, {"Location": f"/api/v1/evidence-requests/{created['id']}"}


def list_evidence_requests() -> Response:
    due_before = None
    if request.args.get("due_before"):
        try:
            due_before = datetime.fromisoformat(request.args["due_before"].replace("Z", "+00:00"))
        except ValueError as error:
            raise ApiProblem(400, "INVALID_DATETIME", "due_before는 RFC 3339 날짜·시각이어야 합니다.") from error
        if due_before.tzinfo is None:
            raise ApiProblem(400, "INVALID_DATETIME", "due_before에 시간대(예: Z, +09:00)를 포함하세요.")
    with db.transaction() as connection:
        page = service.list_requests(
            connection,
            instance_control_id=request.args.get("instance_control_id"),
            due_state=_enum_arg("due_state", {"on_time", "overdue"}),
            due_before=due_before,
            cursor=request.args.get("cursor"),
            limit=_limit(),
        )
    return jsonify(page)


def list_evidence_connector_sources() -> Response:
    with db.transaction() as connection:
        return jsonify(service.list_connector_sources(connection))


def get_evidence_summary() -> Response:
    with db.transaction() as connection:
        return jsonify(service.summary(connection, instance_id=request.args.get("instance_id")))


def link_evidence(instanceControlId: str) -> tuple[Response, int, dict[str, str]]:  # noqa: N803
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiProblem(400, "INVALID_JSON", "JSON 본문이 필요합니다.")
    with db.transaction() as connection:
        caller = current_user(connection)
        link = service.link_evidence(connection, caller, instanceControlId, body)
    return jsonify(link), 201, {"Location": f"/api/v1/instance-controls/{instanceControlId}/evidence-links"}


def unlink_evidence(linkId: str) -> Response:  # noqa: N803
    with db.transaction() as connection:
        caller = current_user(connection)
        return jsonify(service.unlink_evidence(connection, caller, linkId))


def review_evidence_version(versionId: str) -> tuple[Response, int]:  # noqa: N803
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiProblem(400, "INVALID_JSON", "JSON 본문이 필요합니다.")
    try:
        key = str(UUID(request.headers.get("Idempotency-Key", "")))
    except ValueError:
        raise ApiProblem(422, "IDEMPOTENCY_KEY_REQUIRED", "UUID 형식 Idempotency-Key가 필요합니다.") from None
    with db.transaction() as connection:
        result = service.review_version(connection, current_user(connection), versionId, body, key)
    return jsonify(result), 201


def create_evidence_version(evidenceId: str) -> tuple[Response, int]:  # noqa: N803
    form: dict[str, Any] = {key: request.form.get(key) for key in request.form}
    upload = request.files.get("file")
    if upload is None and not form.get("original_url"):
        raise ApiProblem(422, "FILE_REQUIRED", "업로드할 파일(file)이 없습니다.")
    idempotency_key = (request.headers.get("Idempotency-Key") or "").strip() or None

    with db.transaction() as connection:
        caller = current_user(connection)
        service.prepare_version(connection, caller, evidenceId, form)
        if idempotency_key:
            existing = service.find_idempotent_version(connection, caller, evidenceId, idempotency_key)
            if existing:
                return jsonify(service.version_detail(connection, evidenceId, existing)), 200
        if upload is None:
            version_id = service.record_version(connection, caller, evidenceId, form, None, None, None, idempotency_key)
            return jsonify(service.version_detail(connection, evidenceId, version_id)), 201

    checked = file_check.receive(upload.stream, upload.filename or "")
    key = service.object_key()
    try:
        with db.transaction() as connection:
            duplicate = service.find_duplicate_file(connection, checked.digest)
        if duplicate:
            raise ApiProblem(
                409, "DUPLICATE_EVIDENCE_FILE",
                f"이미 등록된 증적 {duplicate['asset_key']} '{duplicate['title']}' v{duplicate['version_no']}과 같은 파일입니다. 내용이 바뀐 파일을 올리세요.",
                extra={"existing_evidence_id": duplicate["id"], "existing_asset_key": duplicate["asset_key"]},
            )
        storage_version_id = storage.put_file(key, checked.path, checked.sha256_hex, checked.media_type)
        try:
            with db.transaction() as connection:
                version_id = service.record_version(connection, caller, evidenceId, form, checked, key, storage_version_id, idempotency_key)
                created = service.version_detail(connection, evidenceId, version_id)
        except BaseException:
            service.delete_object_quietly(key)
            raise
    finally:
        checked.discard()
    return jsonify(created), 201


def submit_evidence_request(requestId: str) -> tuple[Response, int]:  # noqa: N803
    if request.is_json:
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not body.get("evidence_asset_id"):
            raise ApiProblem(422, "EVIDENCE_REQUIRED", "제출할 증적(evidence_asset_id)을 지정하세요.")
        with db.transaction() as connection:
            service.submit_existing(connection, current_user(connection), requestId, body["evidence_asset_id"])
            return jsonify(service.request_out(connection, requestId)), 201
    with db.transaction() as connection:
        caller = current_user(connection)
        target = service.request_submission(connection, caller, requestId)
    row = target["request"]

    if target["asset_id"] is None:
        # First submission: the same path as an upload made for this request.
        form: dict[str, Any] = {
            "instance_control_id": row["instance_control_id"], "classification": "internal", "evidence_request_id": requestId,
            "title": request.form.get("title") or row["title"], "expires_at": request.form.get("expires_at"),
            "original_url": request.form.get("original_url"),
            "coverage_start": service.start_of_day_utc(row["target_period_start"]), "coverage_end": service.end_of_day_utc(row["target_period_end"]),
            "additional_instance_control_ids": [], "verification_result_ids": [],
        }
        _upload(form)
    else:
        upload = request.files.get("file")
        form = {"expires_at": request.form.get("expires_at"), "original_url": request.form.get("original_url"),
                "coverage_start": service.start_of_day_utc(row["target_period_start"]), "coverage_end": service.end_of_day_utc(row["target_period_end"])}
        idempotency_key = (request.headers.get("Idempotency-Key") or "").strip() or None
        if upload is None:
            if not form["original_url"]:
                raise ApiProblem(422, "FILE_REQUIRED", "업로드할 파일(file)이 없습니다.")
            with db.transaction() as connection:
                service.record_resubmission(connection, caller, requestId, form, None, None, None, idempotency_key)
                return jsonify(service.request_out(connection, requestId)), 201
        checked = file_check.receive(upload.stream, upload.filename or "")
        key = service.object_key()
        try:
            with db.transaction() as connection:
                duplicate = service.find_duplicate_file(connection, checked.digest)
            if duplicate:
                raise ApiProblem(
                    409, "DUPLICATE_EVIDENCE_FILE",
                    f"이미 등록된 증적 {duplicate['asset_key']} '{duplicate['title']}' v{duplicate['version_no']}과 같은 파일입니다. 반려 사유를 반영한 파일을 올리세요.",
                    extra={"existing_evidence_id": duplicate["id"], "existing_asset_key": duplicate["asset_key"]},
                )
            storage_version_id = storage.put_file(key, checked.path, checked.sha256_hex, checked.media_type)
            try:
                with db.transaction() as connection:
                    service.record_resubmission(connection, caller, requestId, form, checked, key, storage_version_id, idempotency_key)
            except BaseException:
                service.delete_object_quietly(key)
                raise
        finally:
            checked.discard()

    with db.transaction() as connection:
        return jsonify(service.request_out(connection, requestId)), 201


def get_evidence_download(versionId: str) -> Response:  # noqa: N803
    with db.transaction() as connection:
        return jsonify(service.download_link(connection, current_user(connection), versionId))


def cancel_evidence_request(requestId: str) -> Response:  # noqa: N803
    with db.transaction() as connection:
        return jsonify(service.cancel_request(connection, current_user(connection), requestId))


def archive_evidence(evidenceId: str) -> Response:  # noqa: N803
    with db.transaction() as connection:
        return jsonify(service.archive_evidence(connection, current_user(connection), evidenceId))


def set_evidence_version_reviewer(versionId: str) -> Response:  # noqa: N803
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiProblem(400, "INVALID_JSON", "JSON 본문이 필요합니다.")
    with db.transaction() as connection:
        return jsonify(service.set_reviewer(connection, current_user(connection), versionId, body))


def list_audit_packages() -> Response:
    with db.transaction() as connection:
        return jsonify(audit_package.list_packages(connection, request.args.get("instance_id")))


def create_audit_package() -> tuple[Response, int, dict[str, str]]:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiProblem(400, "INVALID_JSON", "JSON 본문이 필요합니다.")
    with db.transaction() as connection:
        created = audit_package.create(connection, current_user(connection), body)
    return jsonify(created), 201, {"Location": f"/api/v1/audit-packages/{created['id']}"}


def get_audit_package(packageId: str) -> Response:  # noqa: N803
    with db.transaction() as connection:
        return jsonify(audit_package.get(connection, packageId))


def export_audit_package(packageId: str) -> tuple[Response, int]:  # noqa: N803
    with db.transaction() as connection:
        return jsonify(audit_package.export(connection, current_user(connection), packageId)), 202


HANDLERS = {
    "cancelEvidenceRequest": cancel_evidence_request,
    "archiveEvidence": archive_evidence,
    "setEvidenceVersionReviewer": set_evidence_version_reviewer,
    "listAuditPackages": list_audit_packages,
    "createAuditPackage": create_audit_package,
    "getAuditPackage": get_audit_package,
    "exportAuditPackage": export_audit_package,
    "reviewEvidenceVersion": review_evidence_version,
    "getEvidenceDownload": get_evidence_download,
    "createEvidenceVersion": create_evidence_version,
    "submitEvidenceRequest": submit_evidence_request,
    "listEvidence": list_evidence,
    "getEvidence": get_evidence,
    "listInstanceControlEvidenceLinks": list_instance_control_evidence_links,
    "uploadEvidence": upload_evidence,
    "createEvidenceRequest": create_evidence_request,
    "listEvidenceRequests": list_evidence_requests,
    "getEvidenceSummary": get_evidence_summary,
    "listEvidenceConnectorSources": list_evidence_connector_sources,
    "linkEvidence": link_evidence,
    "unlinkEvidence": unlink_evidence,
}
