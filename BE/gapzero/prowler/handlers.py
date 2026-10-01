"""Authenticated HTTP entry point for importing an already-uploaded Prowler result."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import hmac
import json
from typing import Any, BinaryIO, Iterator
import uuid

from botocore.exceptions import BotoCoreError, ClientError
from flask import Response, current_app, jsonify, request

from gapzero import db, storage
from gapzero.auth import Caller, current_user
from gapzero.errors import ApiProblem
from gapzero.prowler import service


IMPORT_ROLES = {"tenant_admin", "control_owner", "tester"}
IMPORT_OPERATION = "prowler.import_evidence_version"

# These mappings constrain immutable Prowler imports to the exact Test &
# Review controls that publish a Prowler evidence path. Client-side hints are
# convenience only; this server-side allowlist is the enforcement point.
PROWLER_IMPORT_CHECKS: dict[str, frozenset[str]] = {
    "INF-C-01": frozenset({
        "aws_s3_bucket_public_access_block",
        "aws_s3_bucket_default_encryption",
        "aws_s3_bucket_secure_transport_policy",
    }),
    "INF-E-01": frozenset({
        "aws_elbv2_listeners_uses_https",
        "aws_elbv2_listeners_uses_secure_ssl_cipher",
        "aws_cloudfront_distributions_uses_https",
    }),
    "TVM-C-01": frozenset({
        "aws_ec2_instance_older_than_specific_days",
        "aws_ec2_instance_uses_approved_ami",
        "aws_rds_instance_public_access",
    }),
}


@dataclass(frozen=True)
class StoredEvidenceObject:
    key: str
    version_id: str | None


@dataclass(frozen=True)
class IdempotencyReceipt:
    response: dict[str, Any]
    status: int


@dataclass(frozen=True)
class ControlScope:
    instance_id: str
    control_key: str


@contextmanager
def _open_evidence_object(source: StoredEvidenceObject) -> Iterator[BinaryIO]:
    """Open the exact version recorded by Evidence without creating an upload path."""

    params: dict[str, str] = {"Bucket": storage.bucket(), "Key": source.key}
    if source.version_id:
        params["VersionId"] = source.version_id
    body = storage._client().get_object(**params)["Body"]  # noqa: SLF001 - Evidence storage owns its client configuration.
    try:
        yield body
    finally:
        close = getattr(body, "close", None)
        if callable(close):
            close()


def _body() -> dict[str, Any]:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ApiProblem(400, "INVALID_JSON", "JSON 본문이 필요합니다.")
    expected = {"source_evidence_version_id", "test_definition_revision_id", "mapped_check_ids"}
    if set(body) - expected:
        raise ApiProblem(422, "INVALID_PROWLER_IMPORT_REQUEST", "지원하지 않는 Prowler import 입력값이 있습니다.")

    source_version_id = body.get("source_evidence_version_id")
    if not isinstance(source_version_id, str) or not source_version_id.isdigit() or len(source_version_id) != 12:
        raise ApiProblem(422, "INVALID_EVIDENCE_VERSION_ID", "유효한 source_evidence_version_id가 필요합니다.")
    revision_id = body.get("test_definition_revision_id")
    if isinstance(revision_id, bool) or not isinstance(revision_id, int) or revision_id <= 0:
        raise ApiProblem(422, "INVALID_TEST_DEFINITION_REVISION", "유효한 test_definition_revision_id가 필요합니다.")
    check_ids = body.get("mapped_check_ids")
    if not isinstance(check_ids, list) or not check_ids:
        raise ApiProblem(422, "MAPPED_CHECK_IDS_REQUIRED", "명시적으로 매핑할 Prowler check ID가 하나 이상 필요합니다.")
    if len(check_ids) > 25_000 or any(not isinstance(value, str) or not value.strip() or len(value) > 2_000 for value in check_ids):
        raise ApiProblem(422, "INVALID_MAPPED_CHECK_IDS", "mapped_check_ids 값이 올바르지 않습니다.")
    return {
        "source_evidence_version_id": source_version_id,
        "test_definition_revision_id": revision_id,
        "mapped_check_ids": {value.strip() for value in check_ids},
    }


def _idempotency_key() -> str:
    """Return the contract-required retry key without accepting arbitrary headers."""

    value = (request.headers.get("Idempotency-Key") or "").strip()
    try:
        return str(uuid.UUID(value))
    except (AttributeError, ValueError):
        raise ApiProblem(422, "INVALID_IDEMPOTENCY_KEY", "유효한 Idempotency-Key가 필요합니다.") from None


def _request_fingerprint(instance_control_id: str, body: dict[str, Any]) -> str:
    """Bind a retry key to the public request, never to Prowler file contents."""

    payload = {
        "instance_control_id": instance_control_id,
        "source_evidence_version_id": body["source_evidence_version_id"],
        "test_definition_revision_id": body["test_definition_revision_id"],
        "mapped_check_ids": sorted(body["mapped_check_ids"]),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _idempotent_receipt(
    connection: Any,
    *,
    caller: Caller,
    idempotency_key: str,
    fingerprint: str,
) -> IdempotencyReceipt | None:
    row = connection.execute(
        """
        SELECT fingerprint, response, status
        FROM workflow.idempotency
        WHERE actor_id = %s AND operation = %s AND key = %s
        """,
        (caller.id, IMPORT_OPERATION, idempotency_key),
    ).fetchone()
    if row is None:
        return None
    if not hmac.compare_digest(row["fingerprint"], fingerprint):
        raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "같은 Idempotency-Key를 다른 Prowler import 요청에 사용할 수 없습니다.")
    try:
        response = json.loads(row["response"])
        status = int(row["status"])
    except (TypeError, ValueError, json.JSONDecodeError):
        # A malformed internal receipt must not disclose its stored contents.
        raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "이 Idempotency-Key의 이전 요청을 다시 사용할 수 없습니다.") from None
    if not isinstance(response, dict) or not 200 <= status < 300:
        raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "이 Idempotency-Key의 이전 요청을 다시 사용할 수 없습니다.")
    return IdempotencyReceipt(response=response, status=status)


def _receipt(result: dict[str, Any]) -> dict[str, Any]:
    """Expose only the import receipt, never normalized source findings."""

    return {
        "id": result["id"],
        "status": result["status"],
        "source_evidence_version_id": result["source_evidence_version_id"],
        "instance_id": result["instance_id"],
        "instance_control_id": result["instance_control_id"],
        "summary": result["summary"],
        "materialized_test_runs": result["materialized_test_runs"],
    }


def _record_idempotent_receipt(
    connection: Any,
    *,
    caller: Caller,
    idempotency_key: str,
    fingerprint: str,
    receipt: dict[str, Any],
) -> None:
    connection.execute(
        """
        INSERT INTO workflow.idempotency (actor_id, operation, key, fingerprint, response, status)
        VALUES (%s, %s, %s, %s, %s, 201)
        """,
        (
            caller.id,
            IMPORT_OPERATION,
            idempotency_key,
            fingerprint,
            json.dumps(receipt, sort_keys=True, separators=(",", ":")),
        ),
    )


def _allowed_write_instances() -> set[str] | None:
    """Return only instances on which the caller holds an import-capable role."""

    if current_app.config.get("LOCAL_DEMO"):
        return None
    principal = request.environ.get("gapzero.principal") or {}
    global_roles = set(principal.get("roles", []))
    if global_roles & IMPORT_ROLES:
        return None
    scoped_roles = principal.get("instance_roles", {})
    allowed = {
        instance_id
        for instance_id, roles in scoped_roles.items()
        if isinstance(instance_id, str)
        and isinstance(roles, (list, tuple, set, frozenset))
        and set(roles) & IMPORT_ROLES
    }
    if not allowed:
        raise ApiProblem(403, "PROWLER_IMPORT_FORBIDDEN", "Prowler 결과 import 권한이 없습니다.")
    return allowed


def _require_control_scope(connection: Any, instance_control_id: str, allowed_instances: set[str] | None) -> ControlScope:
    row = connection.execute(
        """
        SELECT instance_control.instance_id, common.control_key
        FROM grc.instance_controls AS instance_control
        JOIN catalog.common_controls AS common ON common.id = instance_control.common_control_id
        WHERE instance_control.id = %s
        """,
        (instance_control_id,),
    ).fetchone()
    if row is None or (allowed_instances is not None and row["instance_id"] not in allowed_instances):
        # Do not disclose an Instance Control outside the caller's grant.
        raise ApiProblem(404, "INSTANCE_CONTROL_NOT_FOUND", "통제 항목을 찾을 수 없습니다.")
    return ControlScope(instance_id=row["instance_id"], control_key=row["control_key"])


def _require_prowler_mapping(scope: ControlScope, mapped_check_ids: set[str]) -> None:
    """Reject an unrelated control or source check before any storage read."""

    allowed_checks = PROWLER_IMPORT_CHECKS.get(scope.control_key)
    if allowed_checks is None:
        raise ApiProblem(422, "PROWLER_IMPORT_CONTROL_UNSUPPORTED", "이 통제는 Prowler 증적 import 대상으로 발행되지 않았습니다.")
    if unknown := mapped_check_ids.difference(allowed_checks):
        raise ApiProblem(
            422,
            "PROWLER_IMPORT_CHECK_NOT_ALLOWED",
            "선택한 Prowler check가 이 통제의 허용 목록에 없습니다.",
            extra={"unallowed_check_count": len(unknown)},
        )


def _require_stored_source(
    connection: Any,
    *,
    instance_control_id: str,
    instance_id: str,
    source_evidence_version_id: str,
) -> StoredEvidenceObject:
    """Require a version actively linked to this exact control and instance."""

    row = connection.execute(
        """
        SELECT version.storage_reference,
               version.metadata->>'storage_version_id' AS storage_version_id
        FROM evidence.evidence_versions AS version
        JOIN evidence.evidence_assets AS asset ON asset.id = version.evidence_asset_id
        JOIN evidence.control_evidence_links AS link
          ON link.evidence_asset_id = asset.id
         AND link.instance_control_id = %s
         AND link.unlinked_at IS NULL
         AND (link.link_mode = 'rolling' OR link.snapshot_version_id = version.id)
        WHERE version.id = %s
          AND asset.owner_instance_id = %s
          AND asset.status = 'active'
          AND version.content_status = 'available'
          AND version.storage_reference IS NOT NULL
        """,
        (instance_control_id, source_evidence_version_id, instance_id),
    ).fetchone()
    if row is None:
        # The caller must not learn whether the version belongs to another
        # instance or is merely not linked to this control.
        raise ApiProblem(404, "EVIDENCE_VERSION_NOT_FOUND", "이 통제 범위의 증적 버전을 찾을 수 없습니다.")
    return StoredEvidenceObject(key=row["storage_reference"], version_id=row["storage_version_id"])


def import_prowler_evidence(instanceControlId: str) -> tuple[Response, int]:  # noqa: N803 - OpenAPI path parameter name
    """Materialize mapped Prowler findings from one immutable Evidence Version."""

    body = _body()
    idempotency_key = _idempotency_key()
    fingerprint = _request_fingerprint(instanceControlId, body)
    allowed_instances = _allowed_write_instances()

    # Resolve a versioned object before opening storage.  The same scope is
    # checked again immediately before the database write below.
    with db.transaction() as connection:
        caller = current_user(connection)
        scope = _require_control_scope(connection, instanceControlId, allowed_instances)
        _require_prowler_mapping(scope, body["mapped_check_ids"])
        previous = _idempotent_receipt(
            connection,
            caller=caller,
            idempotency_key=idempotency_key,
            fingerprint=fingerprint,
        )
        if previous is not None:
            return jsonify(previous.response), previous.status
        source = _require_stored_source(
            connection,
            instance_control_id=instanceControlId,
            instance_id=scope.instance_id,
            source_evidence_version_id=body["source_evidence_version_id"],
        )

    try:
        with _open_evidence_object(source) as stream:
            recorded_problem: ApiProblem | None = None
            result: dict[str, Any] | None = None
            previous: IdempotencyReceipt | None = None
            with db.transaction() as connection:
                caller: Caller = current_user(connection)
                scope = _require_control_scope(connection, instanceControlId, allowed_instances)
                _require_prowler_mapping(scope, body["mapped_check_ids"])
                # Serialize check-and-record by caller and retry key.  This
                # guards two concurrent retries that both miss the first read.
                connection.execute(
                    "SELECT pg_advisory_xact_lock(hashtext(%s))",
                    (f"prowler-import-idempotency:{caller.id}:{idempotency_key}",),
                )
                previous = _idempotent_receipt(
                    connection,
                    caller=caller,
                    idempotency_key=idempotency_key,
                    fingerprint=fingerprint,
                )
                if previous is None:
                    _require_stored_source(
                        connection,
                        instance_control_id=instanceControlId,
                        instance_id=scope.instance_id,
                        source_evidence_version_id=body["source_evidence_version_id"],
                    )
                    try:
                        result = service.import_evidence_version(
                            connection,
                            source=stream,
                            source_evidence_version_id=body["source_evidence_version_id"],
                            instance_id=scope.instance_id,
                            instance_control_id=instanceControlId,
                            test_definition_revision_id=body["test_definition_revision_id"],
                            caller=caller,
                            mapped_check_ids=body["mapped_check_ids"],
                            allowed_instance_ids=allowed_instances,
                        )
                    except ApiProblem as error:
                        # The service deliberately writes a rejected immutable import
                        # record for parser/digest failures.  Catch here so the outer
                        # transaction commits that audit row before returning RFC 9457.
                        recorded_problem = error
                    else:
                        _record_idempotent_receipt(
                            connection,
                            caller=caller,
                            idempotency_key=idempotency_key,
                            fingerprint=fingerprint,
                            receipt=_receipt(result),
                        )
            if recorded_problem is not None:
                raise recorded_problem
            if previous is not None:
                return jsonify(previous.response), previous.status
    except (BotoCoreError, ClientError, OSError):
        raise ApiProblem(503, "EVIDENCE_CONTENT_UNAVAILABLE", "저장된 증적 원본을 읽을 수 없습니다.") from None

    assert result is not None
    return jsonify(_receipt(result)), 201


HANDLERS = {"importProwlerEvidence": import_prowler_evidence}
