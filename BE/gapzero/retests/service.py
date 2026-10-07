"""Retest write model backed by the canonical workflow and testing schemas."""

from __future__ import annotations

import base64
import hashlib
import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Mapping, Sequence

import psycopg

from gapzero import ids, issue_closure
from gapzero.auth import Caller
from gapzero.authorization import can_read, capabilities, issue_assignee, require_issue_executor
from gapzero.errors import ApiProblem
from gapzero.verification.connector_contract import normalize_observations

Connection = psycopg.Connection[dict[str, Any]]


def _timestamp(value: object, field: str) -> datetime:
    if not isinstance(value, str):
        raise ApiProblem(422, "INVALID_RETEST", f"{field}는 시간대를 포함한 RFC 3339 시각이어야 합니다.")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ApiProblem(422, "INVALID_RETEST", f"{field}는 시간대를 포함한 RFC 3339 시각이어야 합니다.") from error
    if result.tzinfo is None:
        raise ApiProblem(422, "INVALID_RETEST", f"{field}에 시간대(예: Z, +09:00)를 포함하세요.")
    return result.astimezone(timezone.utc)


def _text(body: dict[str, object], field: str) -> str:
    value = body.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ApiProblem(422, "INVALID_RETEST", f"{field}은(는) 필수입니다.")
    return value.strip()


def _evidence_ids(body: dict[str, object]) -> list[str]:
    value = body.get("evidence_version_ids")
    if value is None:
        raise ApiProblem(422, "RETEST_EVIDENCE_REQUIRED", "수동 재시험에는 확인 완료된 증적 버전을 하나 이상 선택하세요.")
    if not isinstance(value, list) or any(not isinstance(item, str) or not item for item in value):
        raise ApiProblem(422, "INVALID_RETEST", "evidence_version_ids는 증적 버전 ID 배열이어야 합니다.")
    identifiers = list(dict.fromkeys(value))
    if not identifiers:
        raise ApiProblem(422, "RETEST_EVIDENCE_REQUIRED", "수동 재시험에는 확인 완료된 증적 버전을 하나 이상 선택하세요.")
    return identifiers


def _can_read_history(principal: dict[str, object], instance_id: str) -> bool:
    """Every authenticated company member can inspect every assessment."""
    return can_read(principal)


def _encode_cursor(row: dict[str, Any]) -> str:
    payload = json.dumps(
        {
            "executed_at": row["executed_at"].astimezone(timezone.utc).isoformat(timespec="microseconds"),
            "id": row["id"],
        },
        separators=(",", ":"),
    ).encode()
    return base64.urlsafe_b64encode(payload).decode().rstrip("=")


def _decode_cursor(cursor: str | None) -> tuple[datetime, str] | None:
    if cursor is None:
        return None
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode()).decode())
        executed_at = _timestamp(payload.get("executed_at"), "cursor.executed_at")
        identifier = payload.get("id")
        if not isinstance(identifier, str) or not identifier:
            raise ValueError("missing id")
    except (UnicodeDecodeError, ValueError, json.JSONDecodeError, ApiProblem) as error:
        raise ApiProblem(400, "INVALID_CURSOR", "cursor 값이 올바르지 않습니다.") from error
    return executed_at, identifier


def _response(row: dict[str, Any], evidence_version_ids: list[str]) -> dict[str, object]:
    created_at = row["created_at"].astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    executed_at = row["executed_at"].astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    return {
        "id": row["id"],
        "created_at": created_at,
        "created_by": row["created_by"],
        "updated_at": created_at,
        "updated_by": row["created_by"],
        "record_version": 1,
        "issue_id": row["issue_id"],
        "test_definition_id": row["test_definition_id"],
        "outcome": row["outcome"],
        "executed_at": executed_at,
        "executed_by": row["executed_by"],
        "conclusion": row["conclusion"],
        "evidence_version_ids": evidence_version_ids,
    }


SYSTEM_ACTOR_ID = "010000000000"
COMPONENT_LABEL = {"manual": "수동 증적 검토", "automated": "자동 검증"}
# Deadline given to a retest when the assignee hands an Issue over without one.
DEFAULT_RETEST_WINDOW = timedelta(days=7)
# The public status pending_retest is stored as the workflow state `resolved`.
ISSUE_TRANSITIONS = {("open", "in_progress"), ("in_progress", "resolved")}
PUBLIC_TO_STORED_STATUS = {"in_progress": "in_progress", "pending_retest": "resolved"}


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _clear_retest_due(connection: Connection, issue_id: str) -> None:
    """A decided retest ends the wait, whether it reopened or passed the Issue."""

    connection.execute(
        """
        UPDATE workflow.verification_alerts SET retest_due_at=NULL
        WHERE id=(SELECT alert_id FROM workflow.issues WHERE id=%s) AND retest_due_at IS NOT NULL
        """,
        (issue_id,),
    )


def _open_component_passed(connection: Connection, issue_id: str, component: str) -> bool:
    return connection.execute(
        """
        SELECT 1 FROM workflow.retest_components
        WHERE issue_id=%s AND component=%s AND outcome='passed' AND retest_id IS NULL
        """,
        (issue_id, component),
    ).fetchone() is not None


def _component_response(row: dict[str, Any], evidence_version_ids: list[str]) -> dict[str, object]:
    """Render one decided half of a hybrid retest that still waits for the other half."""

    return {
        "id": row["test_run_id"],
        "issue_id": row["issue_id"],
        "test_definition_id": row["test_definition_id"],
        "component": row["component"],
        "outcome": row["outcome"],
        "executed_at": _iso(row["executed_at"]),
        "executed_by": row["executed_by"],
        "conclusion": row["conclusion"],
        "evidence_version_ids": evidence_version_ids,
        "awaiting": "automated" if row["component"] == "manual" else "manual",
    }


def _record_component(
    connection: Connection,
    issue_id: str,
    instance_control_id: str,
    test_run_id: str,
    test_definition_id: str,
    component: str,
    outcome: str,
    executed_at: datetime,
    actor_id: str,
    conclusion: str,
) -> dict[str, Any]:
    row = connection.execute(
        """
        INSERT INTO workflow.retest_components
        (test_run_id, issue_id, test_definition_id, component, outcome, executed_at, executed_by, conclusion)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        RETURNING test_run_id, issue_id, test_definition_id, component, outcome, executed_at, executed_by, conclusion
        """,
        (test_run_id, issue_id, test_definition_id, component, outcome, executed_at, actor_id, conclusion),
    ).fetchone()
    connection.execute(
        """
        INSERT INTO workflow.control_events(id,instance_control_id,type,subject_type,subject_id,summary,occurred_at,actor_id)
        VALUES (%s,%s,'retest_component_recorded','test_run',%s,%s,%s,%s)
        """,
        (f"retest-component-{test_run_id}", instance_control_id, test_run_id,
         f"재시험 {COMPONENT_LABEL[component]} {outcome}: {conclusion}", executed_at, actor_id),
    )
    return row


def _decide_hybrid(
    connection: Connection,
    issue_id: str,
    instance_control_id: str,
    test_definition_id: str,
    revision_id: int,
    actor_id: str,
) -> dict[str, object] | None:
    """Create the terminal Retest once a hybrid pair is decided, otherwise return None.

    AND semantics: passed only when the manual and automated halves both passed;
    any failed or inconclusive half decides the retest immediately.
    """

    components = connection.execute(
        """
        SELECT test_run_id, component, outcome, executed_at, conclusion
        FROM workflow.retest_components
        WHERE issue_id=%s AND retest_id IS NULL
        ORDER BY executed_at, test_run_id
        """,
        (issue_id,),
    ).fetchall()
    outcomes = {item["outcome"] for item in components}
    if outcomes - {"passed"}:
        outcome = "failed" if "failed" in outcomes else "inconclusive"
    elif {item["component"] for item in components} == {"manual", "automated"}:
        outcome = "passed"
    else:
        return None

    executed_at = max(item["executed_at"] for item in components)
    conclusion = " / ".join(f"{COMPONENT_LABEL[item['component']]} {item['outcome']}: {item['conclusion']}" for item in components)
    test_run_id = ids.next_id(connection, ids.TEST_RUN)
    connection.execute(
        """
        INSERT INTO testing.test_runs
        (id, instance_control_id, test_definition_revision_id, executed_by, status, finding_summary, started_at, completed_at)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (test_run_id, instance_control_id, revision_id, actor_id, outcome, conclusion, executed_at, executed_at),
    )
    # The terminal run cites the manual half's evidence so the Retest carries it.
    evidence_version_ids = [
        row["evidence_version_id"]
        for row in connection.execute(
            """
            INSERT INTO testing.test_run_evidence(test_run_id,evidence_version_id,purpose)
            SELECT DISTINCT %s, evidence_version_id, 'retest'
            FROM testing.test_run_evidence
            WHERE test_run_id = ANY(%s)
            RETURNING evidence_version_id
            """,
            (test_run_id, [item["test_run_id"] for item in components]),
        ).fetchall()
    ]
    retest_id = ids.next_id(connection, ids.RETEST)
    row = connection.execute(
        """
        INSERT INTO workflow.retests
        (id, issue_id, test_run_id, test_definition_id, outcome, executed_at, executed_by, conclusion, created_by)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        RETURNING id, issue_id, test_definition_id, outcome, executed_at, executed_by, conclusion, created_at, created_by
        """,
        (retest_id, issue_id, test_run_id, test_definition_id, outcome, executed_at, actor_id, conclusion, actor_id),
    ).fetchone()
    connection.execute(
        "UPDATE workflow.retest_components SET retest_id=%s WHERE issue_id=%s AND retest_id IS NULL",
        (retest_id, issue_id),
    )
    # A decided pair makes the other half's queued collection moot.
    for pending in connection.execute(
        """
        UPDATE workflow.automated_retest_requests SET status='cancelled'
        WHERE issue_id=%s AND status='pending_automation'
        RETURNING test_run_id
        """,
        (issue_id,),
    ).fetchall():
        connection.execute(
            "UPDATE testing.test_runs SET status='blocked', finding_summary='재시험이 확정되어 자동 검증을 취소했습니다.' WHERE id=%s",
            (pending["test_run_id"],),
        )
    _clear_retest_due(connection, issue_id)
    if outcome != "passed":
        connection.execute(
            "UPDATE workflow.issues SET status='in_progress',updated_at=now(),updated_by=%s,record_version=record_version+1 WHERE id=%s",
            (actor_id, issue_id),
        )
    connection.execute(
        """
        INSERT INTO workflow.control_events(id,instance_control_id,type,subject_type,subject_id,summary,occurred_at,actor_id)
        VALUES (%s,%s,'retest_completed','retest',%s,%s,%s,%s)
        """,
        (f"retest-{retest_id}", instance_control_id, retest_id, f"재시험 {outcome}: {conclusion}", executed_at, actor_id),
    )
    return _response(row, sorted(evidence_version_ids))


def _issue_retest_context(connection: Connection, issue_id: str) -> dict[str, Any]:
    """Return the control identity needed to make a safe retest selection."""

    issue = connection.execute(
        """
        SELECT issue.id, issue.title, issue.status, issue.instance_control_id,
               control.instance_id, control.common_control_id,
               common.control_key, common.title AS control_title,
               instance.name AS instance_name
        FROM workflow.issues AS issue
        JOIN grc.instance_controls AS control ON control.id = issue.instance_control_id
        JOIN catalog.common_controls AS common ON common.id = control.common_control_id
        JOIN grc.instances AS instance ON instance.id = control.instance_id
        WHERE issue.id = %s
        """,
        (issue_id,),
    ).fetchone()
    if issue is None:
        raise ApiProblem(404, "ISSUE_NOT_FOUND", "개선과제를 찾을 수 없습니다.")
    return issue


def _eligible_evidence_versions(connection: Connection, instance_control_id: str) -> list[dict[str, Any]]:
    """Resolve one usable immutable version for each active control-evidence link.

    A rolling link resolves to the newest usable version. A snapshot link may
    use only its fixed version. This mirrors the evidence domain's definition
    of usable: stored content, accepted review, and a current validity window.
    """

    return connection.execute(
        """
        WITH latest_review AS (
            SELECT DISTINCT ON (evidence_version_id)
                   evidence_version_id, decision
            FROM evidence.evidence_version_reviews
            ORDER BY evidence_version_id, reviewed_at DESC, id DESC
        )
        SELECT version.id, version.evidence_asset_id, asset.title,
               version.version_no, version.submitted_at,
               CASE
                   WHEN version.valid_until IS NULL THEN 'no_expiry'
                   WHEN version.valid_until <= (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Seoul')::date + 7 THEN 'expiring'
                   ELSE 'valid'
               END AS validity_status
        FROM evidence.control_evidence_links AS link
        JOIN evidence.evidence_assets AS asset ON asset.id = link.evidence_asset_id
        JOIN LATERAL (
            SELECT candidate.*
            FROM evidence.evidence_versions AS candidate
            JOIN latest_review AS review ON review.evidence_version_id = candidate.id
            WHERE candidate.evidence_asset_id = asset.id
              AND (link.link_mode = 'rolling' OR candidate.id = link.snapshot_version_id)
              AND candidate.content_status = 'available'
              AND review.decision = 'accepted'
              AND (candidate.valid_from IS NULL OR candidate.valid_from <= (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Seoul')::date)
              AND (candidate.valid_until IS NULL OR candidate.valid_until >= (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Seoul')::date)
            ORDER BY candidate.version_no DESC
            LIMIT 1
        ) AS version ON true
        WHERE link.instance_control_id = %s
          AND link.unlinked_at IS NULL
          AND asset.status = 'active'
        ORDER BY asset.title, version.version_no DESC
        """,
        (instance_control_id,),
    ).fetchall()


def _has_live_verification(connection: Connection, instance_control_id: str, control_key: str) -> bool:
    """Whether a retest re-runs this control's existing live verification.

    Database-only, because the retest panel polls this context: a
    control-keyed collector, or a stored collector snapshot for this instance
    control (Drive rules only ever produce one through a collector).  The
    retest request itself re-checks the configured collectors before running.
    """

    from gapzero.verification import live

    if control_key in live.COLLECTORS:
        return True
    return connection.execute(
        "SELECT 1 FROM testing.live_verification_snapshots WHERE instance_control_id=%s LIMIT 1",
        (instance_control_id,),
    ).fetchone() is not None


def retest_context(connection: Connection, principal: dict[str, object], issue_id: str) -> dict[str, object]:
    """Return server-resolved retest inputs; callers never type opaque IDs."""

    issue = _issue_retest_context(connection, issue_id)
    if not _can_read_history(principal, issue["instance_id"]):
        raise ApiProblem(403, "RETEST_HISTORY_FORBIDDEN", "이 Instance의 재시험 이력을 조회할 권한이 없습니다.")

    templates = connection.execute(
        """
        SELECT definition.id, definition.title, revision.revision_no,
               revision.method, revision.pass_criteria, revision.collection_mode
        FROM testing.test_definitions AS definition
        JOIN LATERAL (
            SELECT revision_no, method, pass_criteria, collection_mode
            FROM testing.test_definition_revisions
            WHERE test_definition_id = definition.id
            ORDER BY revision_no DESC, id DESC
            LIMIT 1
        ) AS revision ON true
        WHERE definition.common_control_id = %s
          AND definition.status = 'active'
          AND definition.title <> '자동 Test & Review 스냅샷'
        ORDER BY definition.title, definition.id
        """,
        (issue["common_control_id"],),
    ).fetchall()
    if len(templates) > 1:
        raise ApiProblem(
            409,
            "TEST_TEMPLATE_CONFIGURATION_INVALID",
            "이 통제에는 활성 시험 템플릿이 하나만 설정되어야 합니다.",
        )
    template = templates[0] if templates else None
    if template:
        from gapzero.verification.snapshots import effective_collection_mode

        template = {**template, "collection_mode": effective_collection_mode(connection, issue["instance_control_id"], template["collection_mode"])}
    evidence_versions = _eligible_evidence_versions(connection, issue["instance_control_id"])
    return {
        "issue_id": issue["id"],
        "live_verification": _has_live_verification(connection, issue["instance_control_id"], issue["control_key"]),
        "permissions": capabilities(principal.get("actor_id"), issue_assignee(connection, issue_id)),
        "control": {
            "id": issue["instance_control_id"],
            "control_key": issue["control_key"],
            "title": issue["control_title"],
            "instance": {"id": issue["instance_id"], "name": issue["instance_name"]},
        },
        "test_template": (
            {
                "id": template["id"],
                "title": template["title"],
                "revision_no": template["revision_no"],
                "method": template["method"],
                "pass_criteria": template["pass_criteria"],
                "collection_mode": template["collection_mode"],
            }
            if template
            else None
        ),
        "evidence_versions": [
            {
                "id": item["id"],
                "evidence_asset_id": item["evidence_asset_id"],
                "title": item["title"],
                "version_no": item["version_no"],
                "submitted_at": item["submitted_at"].astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z"),
                "validity_status": item["validity_status"],
            }
            for item in evidence_versions
        ],
        # Which half of an open hybrid retest already passed; null for other modes.
        "hybrid_progress": (
            {
                "manual_passed": _open_component_passed(connection, issue_id, "manual"),
                "automated_passed": _open_component_passed(connection, issue_id, "automated"),
            }
            if template and template["collection_mode"] == "hybrid_collection"
            else None
        ),
    }


def _automated_request_response(row: dict[str, Any]) -> dict[str, object]:
    """Render a queued automated retest without calling it a test result."""

    requested_at = row["requested_at"].astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    return {
        "id": row["test_run_id"],
        "issue_id": row["issue_id"],
        "test_definition_id": row["test_definition_id"],
        "test_definition_title": row["test_definition_title"],
        "status": row["status"],
        "requested_at": requested_at,
        "requested_by": row["requested_by"],
    }


def list_automated_for_issue(
    connection: Connection,
    principal: dict[str, object],
    issue_id: str,
) -> dict[str, object]:
    """List non-terminal automatic evaluation requests for an Issue."""

    issue = _issue_retest_context(connection, issue_id)
    if not _can_read_history(principal, issue["instance_id"]):
        raise ApiProblem(403, "RETEST_HISTORY_FORBIDDEN", "이 Instance의 재시험 이력을 조회할 권한이 없습니다.")

    rows = connection.execute(
        """
        SELECT request.test_run_id, request.issue_id, request.test_definition_id,
               definition.title AS test_definition_title, request.status,
               request.requested_at, request.requested_by
        FROM workflow.automated_retest_requests AS request
        JOIN testing.test_definitions AS definition ON definition.id = request.test_definition_id
        WHERE request.issue_id = %s
          AND request.status IN ('pending_automation', 'dispatched', 'failed')
        ORDER BY request.requested_at DESC, request.test_run_id DESC
        """,
        (issue_id,),
    ).fetchall()
    return {
        "data": [_automated_request_response(row) for row in rows],
        "page": {"next_cursor": None, "limit": 100},
    }


def list_for_issue(
    connection: Connection,
    principal: dict[str, object],
    issue_id: str,
    cursor: str | None,
    limit: int,
) -> dict[str, object]:
    """Return one Issue's immutable retest history, newest execution first."""

    issue = connection.execute(
        """
        SELECT issue.id, control.instance_id
        FROM workflow.issues AS issue
        JOIN grc.instance_controls AS control ON control.id = issue.instance_control_id
        WHERE issue.id = %s
        """,
        (issue_id,),
    ).fetchone()
    if issue is None:
        raise ApiProblem(404, "ISSUE_NOT_FOUND", "개선과제를 찾을 수 없습니다.")
    if not _can_read_history(principal, issue["instance_id"]):
        raise ApiProblem(403, "RETEST_HISTORY_FORBIDDEN", "이 Instance의 재시험 이력을 조회할 권한이 없습니다.")

    position = _decode_cursor(cursor)
    clauses = ["retest.issue_id = %s"]
    params: list[object] = [issue_id]
    if position:
        clauses.append("(retest.executed_at, retest.id) < (%s, %s)")
        params.extend(position)
    params.append(limit + 1)
    rows = connection.execute(
        f"""
        SELECT retest.id, retest.issue_id, retest.test_definition_id, retest.outcome,
               retest.executed_at, retest.executed_by, retest.conclusion,
               retest.created_at, retest.created_by,
               COALESCE(
                   array_agg(link.evidence_version_id ORDER BY link.evidence_version_id)
                   FILTER (WHERE link.evidence_version_id IS NOT NULL),
                   ARRAY[]::text[]
               ) AS evidence_version_ids
        FROM workflow.retests AS retest
        LEFT JOIN testing.test_run_evidence AS link ON link.test_run_id = retest.test_run_id
        WHERE {' AND '.join(clauses)}
        GROUP BY retest.id
        ORDER BY retest.executed_at DESC, retest.id DESC
        LIMIT %s
        """,
        tuple(params),
    ).fetchall()
    window = rows[:limit]
    return {
        "data": [_response(row, list(row["evidence_version_ids"])) for row in window],
        "page": {
            "next_cursor": _encode_cursor(window[-1]) if len(rows) > limit else None,
            "limit": limit,
        },
    }


def record(
    connection: Connection,
    caller: Caller,
    principal: dict[str, object],
    issue_id: str,
    body: dict[str, object],
    idempotency_key: str,
) -> tuple[dict[str, object], bool]:
    """Persist a retest and its terminal test run in one transaction.

    The raw workflow state stores `resolved`; workflow_api maps it to the public
    `pending_retest` status.  A passing retest preserves that state for the
    existing explicit issue-closing workflow, while a failed/inconclusive retest
    reopens remediation as `in_progress`.
    """

    allowed = {"test_definition_id", "outcome", "executed_at", "conclusion", "evidence_version_ids"}
    unexpected = sorted(set(body) - allowed)
    if unexpected:
        raise ApiProblem(422, "INVALID_RETEST", f"알 수 없는 요청 필드입니다: {', '.join(unexpected)}")
    test_definition_id = _text(body, "test_definition_id")
    outcome = _text(body, "outcome")
    if outcome not in {"passed", "failed", "inconclusive"}:
        raise ApiProblem(422, "INVALID_RETEST", "outcome은 passed, failed, inconclusive 중 하나여야 합니다.")
    executed_at = _timestamp(body.get("executed_at"), "executed_at")
    if executed_at > datetime.now(timezone.utc):
        raise ApiProblem(422, "INVALID_RETEST", "미래 시각의 재시험 결과는 기록할 수 없습니다.")
    conclusion = _text(body, "conclusion")
    evidence_version_ids = _evidence_ids(body)

    fingerprint = hashlib.sha256(
        json.dumps({"issue_id": issue_id, **body}, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    require_issue_executor(connection, caller.id, issue_id)
    saved = connection.execute(
        "SELECT fingerprint, response FROM workflow.idempotency WHERE actor_id=%s AND operation='createRetest' AND key=%s FOR UPDATE",
        (caller.id, idempotency_key),
    ).fetchone()
    if saved:
        if saved["fingerprint"] != fingerprint:
            raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "같은 Idempotency-Key에 다른 재시험 요청을 보낼 수 없습니다.")
        return json.loads(saved["response"]), True

    issue = connection.execute(
        """
        SELECT issue.id, issue.instance_control_id, issue.status,
               control.instance_id, control.common_control_id
        FROM workflow.issues AS issue
        JOIN grc.instance_controls AS control ON control.id = issue.instance_control_id
        WHERE issue.id = %s
        FOR UPDATE OF issue
        """,
        (issue_id,),
    ).fetchone()
    if issue is None:
        raise ApiProblem(404, "ISSUE_NOT_FOUND", "개선과제를 찾을 수 없습니다.")
    if issue["status"] != "resolved":
        raise ApiProblem(409, "ISSUE_NOT_PENDING_RETEST", "재시험은 pending_retest 상태의 개선과제에만 기록할 수 있습니다.")

    if connection.execute(
        "SELECT 1 FROM workflow.exceptions WHERE issue_id=%s AND status IN ('pending_approval', 'active')",
        (issue_id,),
    ).fetchone():
        raise ApiProblem(409, "EXCEPTION_WORKSTREAM_ACTIVE", "활성 예외가 있는 개선과제에는 재시험을 기록할 수 없습니다.")

    definition = connection.execute(
        """
        SELECT id FROM testing.test_definitions
        WHERE id=%s AND common_control_id=%s AND status='active'
        """,
        (test_definition_id, issue["common_control_id"]),
    ).fetchone()
    if definition is None:
        raise ApiProblem(422, "INVALID_TEST_DEFINITION", "이 통제에 활성화된 시험 정의가 아닙니다.")
    revision = connection.execute(
        """
        SELECT id, collection_mode FROM testing.test_definition_revisions
        WHERE test_definition_id=%s
        ORDER BY revision_no DESC, id DESC
        LIMIT 1
        """,
        (test_definition_id,),
    ).fetchone()
    if revision is None:
        raise ApiProblem(409, "TEST_DEFINITION_UNPUBLISHED", "시험 정의의 발행된 revision이 없습니다.")
    from gapzero.verification.snapshots import effective_collection_mode

    revision = {**revision, "collection_mode": effective_collection_mode(connection, issue["instance_control_id"], revision["collection_mode"])}
    if revision["collection_mode"] == "automated_collection":
        raise ApiProblem(
            422,
            "AUTOMATED_RETEST_REQUEST_REQUIRED",
            "자동 수집 템플릿은 결과를 직접 기록할 수 없습니다. 자동 검증 요청을 사용하세요.",
        )

    if evidence_version_ids:
        eligible = {item["id"] for item in _eligible_evidence_versions(connection, issue["instance_control_id"])}
        ineligible = [value for value in evidence_version_ids if value not in eligible]
        if ineligible:
            raise ApiProblem(
                422,
                "EVIDENCE_VERSION_NOT_RETEST_ELIGIBLE",
                "이 통제에 연결된 확인 완료·유효 증적 버전만 재시험 근거로 사용할 수 있습니다.",
            )

    prior_passing = connection.execute(
        "SELECT 1 FROM workflow.retests WHERE issue_id=%s AND outcome='passed'",
        (issue_id,),
    ).fetchone()
    if prior_passing:
        raise ApiProblem(409, "PASSING_RETEST_ALREADY_RECORDED", "이 개선과제에는 이미 통과한 재시험이 기록되어 있습니다.")
    hybrid = revision["collection_mode"] == "hybrid_collection"
    if hybrid and _open_component_passed(connection, issue_id, "manual"):
        raise ApiProblem(409, "MANUAL_COMPONENT_ALREADY_PASSED", "수동 증적 검토는 이미 통과했습니다. 자동 검증 결과를 기다리세요.")

    test_run_id = ids.next_id(connection, ids.TEST_RUN)
    connection.execute(
        """
        INSERT INTO testing.test_runs
        (id, instance_control_id, test_definition_revision_id, executed_by, status, finding_summary, started_at, completed_at)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (test_run_id, issue["instance_control_id"], revision["id"], caller.id, outcome, conclusion, executed_at, executed_at),
    )
    if hybrid:
        for evidence_version_id in evidence_version_ids:
            connection.execute(
                "INSERT INTO testing.test_run_evidence(test_run_id,evidence_version_id,purpose) VALUES (%s,%s,'retest')",
                (test_run_id, evidence_version_id),
            )
        component = _record_component(
            connection, issue_id, issue["instance_control_id"], test_run_id, test_definition_id,
            "manual", outcome, executed_at, caller.id, conclusion,
        )
        decided = _decide_hybrid(
            connection, issue_id, issue["instance_control_id"], test_definition_id, revision["id"], caller.id,
        )
        result = decided or _component_response(component, evidence_version_ids)
        connection.execute(
            "INSERT INTO workflow.idempotency(actor_id,operation,key,fingerprint,response,status) VALUES (%s,'createRetest',%s,%s,%s,%s)",
            (caller.id, idempotency_key, fingerprint, json.dumps(result), 201 if decided else 202),
        )
        return result, False

    retest_id = ids.next_id(connection, ids.RETEST)
    row = connection.execute(
        """
        INSERT INTO workflow.retests
        (id, issue_id, test_run_id, test_definition_id, outcome, executed_at, executed_by, conclusion, created_by)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        RETURNING id, issue_id, test_definition_id, outcome, executed_at, executed_by, conclusion, created_at, created_by
        """,
        (retest_id, issue_id, test_run_id, test_definition_id, outcome, executed_at, caller.id, conclusion, caller.id),
    ).fetchone()
    for evidence_version_id in evidence_version_ids:
        connection.execute(
            "INSERT INTO testing.test_run_evidence(test_run_id,evidence_version_id,purpose) VALUES (%s,%s,'retest')",
            (test_run_id, evidence_version_id),
        )

    _clear_retest_due(connection, issue_id)
    if outcome != "passed":
        connection.execute(
            "UPDATE workflow.issues SET status='in_progress',updated_at=now(),updated_by=%s,record_version=record_version+1 WHERE id=%s",
            (caller.id, issue_id),
        )
    connection.execute(
        """
        INSERT INTO workflow.control_events(id,instance_control_id,type,subject_type,subject_id,summary,occurred_at,actor_id)
        VALUES (%s,%s,'retest_completed','retest',%s,%s,%s,%s)
        """,
        (f"retest-{retest_id}", issue["instance_control_id"], retest_id, f"재시험 {outcome}: {conclusion}", executed_at, caller.id),
    )

    result = _response(row, evidence_version_ids)
    connection.execute(
        "INSERT INTO workflow.idempotency(actor_id,operation,key,fingerprint,response,status) VALUES (%s,'createRetest',%s,%s,%s,201)",
        (caller.id, idempotency_key, fingerprint, json.dumps(result)),
    )
    return result, False


def request_automated(
    connection: Connection,
    caller: Caller,
    principal: dict[str, object],
    issue_id: str,
    body: dict[str, object],
    idempotency_key: str,
) -> tuple[dict[str, object], bool]:
    """Queue an automatic test without fabricating a terminal judgment.

    The database has no evaluator in this slice. It creates a planned TestRun
    for the collector/evaluator to complete later, while workflow.retests
    remains terminal-only.
    """

    allowed = {"test_definition_id"}
    unexpected = sorted(set(body) - allowed)
    if unexpected:
        raise ApiProblem(422, "INVALID_AUTOMATED_RETEST", f"알 수 없는 요청 필드입니다: {', '.join(unexpected)}")
    test_definition_id = _text(body, "test_definition_id")
    require_issue_executor(connection, caller.id, issue_id)

    fingerprint = hashlib.sha256(
        json.dumps({"issue_id": issue_id, **body}, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    saved = connection.execute(
        "SELECT fingerprint, response FROM workflow.idempotency WHERE actor_id=%s AND operation='requestAutomatedRetest' AND key=%s FOR UPDATE",
        (caller.id, idempotency_key),
    ).fetchone()
    if saved:
        if saved["fingerprint"] != fingerprint:
            raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "같은 Idempotency-Key에 다른 자동 검증 요청을 보낼 수 없습니다.")
        return json.loads(saved["response"]), True

    issue = connection.execute(
        """
        SELECT issue.id, issue.instance_control_id, issue.status,
               control.instance_id, control.common_control_id
        FROM workflow.issues AS issue
        JOIN grc.instance_controls AS control ON control.id = issue.instance_control_id
        WHERE issue.id = %s
        FOR UPDATE OF issue
        """,
        (issue_id,),
    ).fetchone()
    if issue is None:
        raise ApiProblem(404, "ISSUE_NOT_FOUND", "개선과제를 찾을 수 없습니다.")
    if issue["status"] != "resolved":
        raise ApiProblem(409, "ISSUE_NOT_PENDING_RETEST", "자동 검증은 pending_retest 상태의 개선과제에만 요청할 수 있습니다.")
    if connection.execute(
        "SELECT 1 FROM workflow.exceptions WHERE issue_id=%s AND status IN ('pending_approval', 'active')",
        (issue_id,),
    ).fetchone():
        raise ApiProblem(409, "EXCEPTION_WORKSTREAM_ACTIVE", "활성 예외가 있는 개선과제에는 자동 검증을 요청할 수 없습니다.")

    definition = connection.execute(
        """
        SELECT definition.id, revision.id AS revision_id, revision.collection_mode
        FROM testing.test_definitions AS definition
        JOIN LATERAL (
            SELECT id, collection_mode
            FROM testing.test_definition_revisions
            WHERE test_definition_id = definition.id
            ORDER BY revision_no DESC, id DESC
            LIMIT 1
        ) AS revision ON true
        WHERE definition.id=%s AND definition.common_control_id=%s AND definition.status='active'
        """,
        (test_definition_id, issue["common_control_id"]),
    ).fetchone()
    if definition is None:
        raise ApiProblem(422, "INVALID_TEST_DEFINITION", "이 통제에 활성화된 시험 정의가 아닙니다.")
    from gapzero.verification.snapshots import effective_collection_mode

    definition = {**definition, "collection_mode": effective_collection_mode(connection, issue["instance_control_id"], definition["collection_mode"])}
    if definition["collection_mode"] not in {"automated_collection", "hybrid_collection"}:
        raise ApiProblem(
            422,
            "MANUAL_RETEST_RESULT_REQUIRED",
            "수동 업로드 템플릿은 증적을 선택해 재시험 결과를 기록하세요.",
        )

    # A hybrid retest is terminal-passed only after both halves passed, so the
    # same check closes both modes; a hybrid still needing its manual half may
    # not re-run an automated half that already passed.
    if connection.execute(
        "SELECT 1 FROM workflow.retests WHERE issue_id=%s AND outcome='passed'",
        (issue_id,),
    ).fetchone():
        raise ApiProblem(409, "PASSING_RETEST_ALREADY_RECORDED", "이 개선과제에는 이미 통과한 재시험이 기록되어 있습니다.")
    if definition["collection_mode"] == "hybrid_collection" and _open_component_passed(connection, issue_id, "automated"):
        raise ApiProblem(409, "AUTOMATED_COMPONENT_ALREADY_PASSED", "자동 검증은 이미 통과했습니다. 수동 증적 검토 결과를 기록하세요.")
    if connection.execute(
        "SELECT 1 FROM workflow.automated_retest_requests WHERE issue_id=%s AND status='pending_automation'",
        (issue_id,),
    ).fetchone():
        raise ApiProblem(409, "AUTOMATED_RETEST_ALREADY_PENDING", "이 개선과제에는 자동 검증 대기 요청이 이미 있습니다.")

    requested_at = datetime.now(timezone.utc)
    test_run_id = ids.next_id(connection, ids.TEST_RUN)
    connection.execute(
        """
        INSERT INTO testing.test_runs
        (id, instance_control_id, test_definition_revision_id, status, finding_summary)
        VALUES (%s,%s,%s,'planned','자동 검증 대기')
        """,
        (test_run_id, issue["instance_control_id"], definition["revision_id"]),
    )
    row = connection.execute(
        """
        INSERT INTO workflow.automated_retest_requests
        (test_run_id, issue_id, test_definition_id, status, requested_at, requested_by)
        VALUES (%s,%s,%s,'pending_automation',%s,%s)
        RETURNING test_run_id, issue_id, test_definition_id, status, requested_at, requested_by
        """,
        (test_run_id, issue_id, test_definition_id, requested_at, caller.id),
    ).fetchone()
    row["test_definition_title"] = connection.execute(
        "SELECT title FROM testing.test_definitions WHERE id=%s",
        (test_definition_id,),
    ).fetchone()["title"]
    connection.execute(
        """
        INSERT INTO workflow.control_events(id,instance_control_id,type,subject_type,subject_id,summary,occurred_at,actor_id)
        VALUES (%s,%s,'automated_retest_requested','automated_retest_request',%s,'자동 검증 대기',%s,%s)
        """,
        (f"automated-retest-{test_run_id}", issue["instance_control_id"], test_run_id, requested_at, caller.id),
    )

    result = _automated_request_response(row)
    connection.execute(
        "INSERT INTO workflow.idempotency(actor_id,operation,key,fingerprint,response,status) VALUES (%s,'requestAutomatedRetest',%s,%s,%s,201)",
        (caller.id, idempotency_key, fingerprint, json.dumps(result)),
    )
    return result, False


def _observation_summary(observations: list[dict[str, str]]) -> str:
    counts = {judgment: sum(item.get("judgment") == judgment for item in observations) for judgment in ("passed", "failed", "inconclusive")}
    summary = f"자동 수집 {len(observations)}건: 통과 {counts['passed']} · 실패 {counts['failed']} · 평가 불가 {counts['inconclusive']}"
    problems = [f"{item.get('target', '-')}: {item.get('summary', '')}" for item in observations if item.get("judgment") != "passed"][:3]
    return summary + (" — " + "; ".join(problems) if problems else "")


def complete_automated(
    connection: Connection,
    test_run_id: str,
    observations: list[dict[str, str]],
    completed_at: datetime | None = None,
) -> dict[str, object] | None:
    """Record a collector's result for one queued automated retest request.

    automated_collection: the result is the terminal Retest.
    hybrid_collection: the result is the automated half; the Retest is created
    only when _decide_hybrid finds the pair decided.
    Returns None when the request is no longer pending.
    """

    from gapzero.verification.snapshots import effective_collection_mode, judgment_for

    at = (completed_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    request_row = connection.execute(
        """
        SELECT request.test_run_id, request.issue_id, request.test_definition_id, request.status,
               issue.status AS issue_status, issue.instance_control_id,
               run.test_definition_revision_id AS revision_id, revision.collection_mode
        FROM workflow.automated_retest_requests AS request
        JOIN workflow.issues AS issue ON issue.id = request.issue_id
        JOIN testing.test_runs AS run ON run.id = request.test_run_id
        JOIN testing.test_definition_revisions AS revision ON revision.id = run.test_definition_revision_id
        WHERE request.test_run_id = %s
        FOR UPDATE OF request, issue
        """,
        (test_run_id,),
    ).fetchone()
    if request_row is None or request_row["status"] != "pending_automation":
        return None
    request_row = {**request_row, "collection_mode": effective_collection_mode(connection, request_row["instance_control_id"], request_row["collection_mode"])}
    issue_id = request_row["issue_id"]
    if request_row["issue_status"] != "resolved":
        connection.execute("UPDATE workflow.automated_retest_requests SET status='cancelled' WHERE test_run_id=%s", (test_run_id,))
        connection.execute(
            "UPDATE testing.test_runs SET status='blocked', finding_summary='개선과제가 재시험 대기 상태가 아니어서 자동 검증을 취소했습니다.' WHERE id=%s",
            (test_run_id,),
        )
        return None

    outcome = judgment_for(observations) if observations else "inconclusive"
    summary = _observation_summary(observations)
    connection.execute(
        """
        UPDATE testing.test_runs
        SET status=%s, executed_by=%s, finding_summary=%s, started_at=%s, completed_at=%s
        WHERE id=%s
        """,
        (outcome, SYSTEM_ACTOR_ID, summary, at, at, test_run_id),
    )
    connection.execute("UPDATE workflow.automated_retest_requests SET status='completed' WHERE test_run_id=%s", (test_run_id,))

    if request_row["collection_mode"] == "hybrid_collection":
        component = _record_component(
            connection, issue_id, request_row["instance_control_id"], test_run_id, request_row["test_definition_id"],
            "automated", outcome, at, SYSTEM_ACTOR_ID, summary,
        )
        decided = _decide_hybrid(
            connection, issue_id, request_row["instance_control_id"], request_row["test_definition_id"],
            request_row["revision_id"], SYSTEM_ACTOR_ID,
        )
        return decided or _component_response(component, [])

    retest_id = ids.next_id(connection, ids.RETEST)
    row = connection.execute(
        """
        INSERT INTO workflow.retests
        (id, issue_id, test_run_id, test_definition_id, outcome, executed_at, executed_by, conclusion, created_by)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        RETURNING id, issue_id, test_definition_id, outcome, executed_at, executed_by, conclusion, created_at, created_by
        """,
        (retest_id, issue_id, test_run_id, request_row["test_definition_id"], outcome, at, SYSTEM_ACTOR_ID, summary, SYSTEM_ACTOR_ID),
    ).fetchone()
    _clear_retest_due(connection, issue_id)
    if outcome != "passed":
        connection.execute(
            "UPDATE workflow.issues SET status='in_progress',updated_at=now(),updated_by=%s,record_version=record_version+1 WHERE id=%s",
            (SYSTEM_ACTOR_ID, issue_id),
        )
    connection.execute(
        """
        INSERT INTO workflow.control_events(id,instance_control_id,type,subject_type,subject_id,summary,occurred_at,actor_id)
        VALUES (%s,%s,'retest_completed','retest',%s,%s,%s,%s)
        """,
        (f"retest-{retest_id}", request_row["instance_control_id"], retest_id, f"재시험 {outcome}: {summary}", at, SYSTEM_ACTOR_ID),
    )
    return _response(row, [])


def run_pending_automated_retests(
    connection: Connection,
    *,
    collect: Callable[[str], list[dict[str, str]]] | None = None,
    instance_collect: Callable[[str, str], list[dict[str, str]]] | None = None,
    completed_at: datetime | None = None,
) -> list[dict[str, object]]:
    """Evaluate every queued automated retest whose control has a live collector.

    A control without a collector stays pending: an absent connector is not a
    failed or passed retest.  Instance-scoped collectors (Google Sheets ledger
    rules) count only for the instance their rule names.
    """

    from gapzero.verification import live

    collect = collect or live.collect
    instance_collect = instance_collect or live.collect_for_instance
    pending = connection.execute(
        """
        SELECT request.test_run_id, common.control_key, control.instance_id
        FROM workflow.automated_retest_requests AS request
        JOIN workflow.issues AS issue ON issue.id = request.issue_id
        JOIN grc.instance_controls AS control ON control.id = issue.instance_control_id
        JOIN grc.instances AS instance ON instance.id = control.instance_id
        JOIN catalog.common_controls AS common ON common.id = control.common_control_id
        WHERE request.status = 'pending_automation'
          AND instance.lifecycle_status = 'active'
        ORDER BY request.requested_at, request.test_run_id
        """
    ).fetchall()
    targets = live.instance_collector_targets() if pending else set()
    results = []
    for item in pending:
        control_key, instance_id = item["control_key"], item.get("instance_id")
        scoped = bool(instance_id) and live.has_instance_collector(control_key, instance_id, targets)
        if control_key not in live.COLLECTORS and not scoped:
            continue
        # Normalized and held to the declared-source contract exactly as a
        # scheduled snapshot of the same collection would be.
        control_rows = normalize_observations(collect(control_key))
        observations = normalize_observations([*control_rows, *(instance_collect(control_key, instance_id) if scoped else [])])
        observations += live.source_contract_gaps(control_key, observations, control_observations=control_rows, observed_at=completed_at)
        result = complete_automated(connection, item["test_run_id"], observations, completed_at)
        if result is not None:
            results.append(result)
    return results


@dataclass(frozen=True)
class LiveRetestSources:
    """What the handler prepared before the retest transaction runs the verification.

    Drive source files are copied into evidence in their own committed
    transaction first (object storage is outside PostgreSQL), exactly as an
    explicit verification save does.  ``stored`` collects the snapshot object
    written during the retest transaction, so the handler can delete it when
    that transaction rolls back.
    """

    source_evidence_versions: Mapping[tuple[str, str], Sequence[str]] = field(default_factory=dict)
    source_evidence_errors: Mapping[tuple[str, str], str] = field(default_factory=dict)
    stored: list[str] = field(default_factory=list)


# The snapshot worker runs every due control in ONE transaction and keeps each
# control's snapshot lock and the ID-allocation locks until it commits, then
# locks Issues to complete queued retests.  A retest that waited for one of
# those locks while holding another could deadlock it, and the deadlock may
# abort the worker's whole run.  So a retest takes every lock it will need
# without waiting, retrying briefly, and otherwise asks the user to try again.
LIVE_RETEST_LOCK_ATTEMPTS = 20
LIVE_RETEST_LOCK_RETRY_SECONDS = 0.25


def _acquire_live_retest_locks(
    connection: Connection,
    instance_control_id: str,
    common_control_id: str,
) -> None:
    attempts, retry_seconds = LIVE_RETEST_LOCK_ATTEMPTS, LIVE_RETEST_LOCK_RETRY_SECONDS
    keys = [
        f"live-verification-snapshot:{instance_control_id}",
        f"live-verification-definition:{common_control_id}",
        f"manual-verification:{instance_control_id}",
        *(ids.lock_key(kind) for kind in (
            ids.EVIDENCE_ASSET, ids.EVIDENCE_VERSION, ids.EVIDENCE_LINK,
            ids.TEST_DEFINITION, ids.TEST_RUN, ids.RETEST,
        )),
    ]
    for attempt in range(attempts):
        # A rolled-back savepoint releases the locks it took, so a partial
        # set is never held while waiting for the next attempt.
        savepoint = connection.transaction()
        try:
            with savepoint:
                for key in keys:
                    if not connection.execute("SELECT pg_try_advisory_xact_lock(hashtext(%s)) AS locked", (key,)).fetchone()["locked"]:
                        raise _LocksBusy
            return
        except _LocksBusy:
            if attempt + 1 < attempts:
                time.sleep(retry_seconds)
    raise ApiProblem(
        409,
        "LIVE_VERIFICATION_BUSY",
        "정기 검증 작업이 진행 중이라 지금은 기존 검증을 다시 실행할 수 없습니다. 잠시 후 다시 시도하세요.",
    )


class _LocksBusy(Exception):
    pass


def _cancel_pending_automation(connection: Connection, issue_id: str, reason: str) -> None:
    """The re-run verification supersedes any queued worker request for the Issue."""

    for pending in connection.execute(
        """
        UPDATE workflow.automated_retest_requests SET status='cancelled'
        WHERE issue_id=%s AND status='pending_automation'
        RETURNING test_run_id
        """,
        (issue_id,),
    ).fetchall():
        connection.execute(
            "UPDATE testing.test_runs SET status='blocked', finding_summary=%s WHERE id=%s",
            (reason, pending["test_run_id"]),
        )


def _run_evidence(connection: Connection, test_run_id: str) -> list[str]:
    return [
        row["evidence_version_id"]
        for row in connection.execute(
            "SELECT evidence_version_id FROM testing.test_run_evidence WHERE test_run_id=%s ORDER BY evidence_version_id",
            (test_run_id,),
        ).fetchall()
    ]


def _live_retest(
    connection: Connection,
    caller: Caller,
    issue_id: str,
    instance_control_id: str,
    sources: LiveRetestSources,
) -> dict[str, object]:
    """Re-run the control's existing verification and record its judgment as the retest.

    The verification is the same live collection and immutable snapshot as an
    explicit save on the control's Test & Review tab.  Its Test Run is the
    retest's run, so the snapshot is the retest's evidence.  For a hybrid
    control the result is the automated half; the manual evidence review is
    still recorded with POST /issues/{issueId}/retests.
    """

    from gapzero.verification import service as verification
    from gapzero.verification.snapshots import ScheduledControl, effective_collection_mode, materialize_for_retest

    selected = verification.control(connection, instance_control_id, None)
    _acquire_live_retest_locks(connection, instance_control_id, selected["common_control_id"])
    snapshot, observations = materialize_for_retest(
        connection,
        ScheduledControl(
            id=selected["id"],
            instance_id=selected["instance_id"],
            common_control_id=selected["common_control_id"],
            control_key=selected["control_key"],
            title=selected["title"],
            frequency=selected["frequency"],
            created_at=selected["created_at"],
        ),
        # Collected now, after the Issue moved to pending_retest and the locks
        # were taken, so the timeline reads request → retest.
        collected_at=datetime.now(timezone.utc),
        requested_by=caller.id,
        source_evidence_versions=sources.source_evidence_versions,
        source_evidence_errors=sources.source_evidence_errors,
    )
    sources.stored.append(snapshot["storage_reference"])
    run = connection.execute(
        """
        SELECT run.id, run.test_definition_revision_id AS revision_id, run.completed_at,
               revision.test_definition_id, revision.collection_mode
        FROM testing.test_runs AS run
        JOIN testing.test_definition_revisions AS revision ON revision.id = run.test_definition_revision_id
        WHERE run.id = %s
        """,
        (snapshot["test_run_id"],),
    ).fetchone()
    outcome = snapshot["judgment"]
    conclusion = "기존 검증 재실행 · " + _observation_summary(observations)
    executed_at = run["completed_at"]
    mode = effective_collection_mode(connection, instance_control_id, run["collection_mode"])
    _cancel_pending_automation(connection, issue_id, "기존 검증을 다시 실행해 자동 검증 요청을 취소했습니다.")

    if mode == "hybrid_collection":
        component = _record_component(
            connection, issue_id, instance_control_id, run["id"], run["test_definition_id"],
            "automated", outcome, executed_at, caller.id, conclusion,
        )
        decided = _decide_hybrid(
            connection, issue_id, instance_control_id, run["test_definition_id"], run["revision_id"], caller.id,
        )
        return decided if decided is not None else _component_response(component, _run_evidence(connection, run["id"]))

    retest_id = ids.next_id(connection, ids.RETEST)
    row = connection.execute(
        """
        INSERT INTO workflow.retests
        (id, issue_id, test_run_id, test_definition_id, outcome, executed_at, executed_by, conclusion, created_by)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        RETURNING id, issue_id, test_definition_id, outcome, executed_at, executed_by, conclusion, created_at, created_by
        """,
        (retest_id, issue_id, run["id"], run["test_definition_id"], outcome, executed_at, caller.id, conclusion, caller.id),
    ).fetchone()
    _clear_retest_due(connection, issue_id)
    if outcome != "passed":
        connection.execute(
            "UPDATE workflow.issues SET status='in_progress',updated_at=now(),updated_by=%s,record_version=record_version+1 WHERE id=%s",
            (caller.id, issue_id),
        )
    connection.execute(
        """
        INSERT INTO workflow.control_events(id,instance_control_id,type,subject_type,subject_id,summary,occurred_at,actor_id)
        VALUES (%s,%s,'retest_completed','retest',%s,%s,%s,%s)
        """,
        (f"retest-{retest_id}", instance_control_id, retest_id, f"재시험 {outcome}: {conclusion}", executed_at, caller.id),
    )
    return _response(row, _run_evidence(connection, run["id"]))


def live_retest_preconditions(
    connection: Connection,
    issue_id: str,
    expected_status: str,
    if_match: str | None = None,
) -> str | None:
    """The Issue's instance control when a live retest may start, otherwise None.

    A read-only check run before Drive source files are copied, so a request
    the write transaction will reject anyway does not store them.  Failing it
    never decides the outcome: the write transaction re-checks everything and
    reports the precise error.
    """

    issue = connection.execute(
        """
        SELECT issue.instance_control_id, issue.status, issue.workstream, issue.alert_id, issue.record_version,
               EXISTS (SELECT 1 FROM workflow.exceptions AS exception
                       WHERE exception.issue_id = issue.id AND exception.status IN ('pending_approval', 'active')) AS exception_open,
               EXISTS (SELECT 1 FROM workflow.retests AS retest
                       WHERE retest.issue_id = issue.id AND retest.outcome = 'passed') AS passed
        FROM workflow.issues AS issue WHERE issue.id = %s
        """,
        (issue_id,),
    ).fetchone()
    if issue is None or issue["status"] != expected_status or issue["exception_open"] or issue["passed"]:
        return None
    if issue["workstream"] == "exception_review":
        return None
    if expected_status == "in_progress":
        if issue["alert_id"] is None:
            return None
        try:
            expected_version = _if_match_version(if_match)
        except ApiProblem:
            return None
        if expected_version is not None and expected_version != issue["record_version"]:
            return None
    return issue["instance_control_id"]


def run_live_retest(
    connection: Connection,
    caller: Caller,
    principal: dict[str, object],
    issue_id: str,
    idempotency_key: str,
    sources: LiveRetestSources | None,
) -> tuple[dict[str, object], bool]:
    """Re-run the existing verification for an Issue already waiting for its retest.

    POST /issues/{issueId}/status-transitions to pending_retest already does
    this in the same request; this covers an Issue that reached
    pending_retest before that (or whose hybrid automated half is still open).
    ``sources`` is None when the control has no live collector.
    """

    fingerprint = hashlib.sha256(
        json.dumps({"issue_id": issue_id}, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    require_issue_executor(connection, caller.id, issue_id)
    saved = connection.execute(
        "SELECT fingerprint, response FROM workflow.idempotency WHERE actor_id=%s AND operation='runLiveRetest' AND key=%s FOR UPDATE",
        (caller.id, idempotency_key),
    ).fetchone()
    if saved:
        if saved["fingerprint"] != fingerprint:
            raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "같은 Idempotency-Key에 다른 재시험 요청을 보낼 수 없습니다.")
        return json.loads(saved["response"]), True

    issue = connection.execute(
        "SELECT id, instance_control_id, status FROM workflow.issues WHERE id=%s FOR UPDATE",
        (issue_id,),
    ).fetchone()
    if issue is None:
        raise ApiProblem(404, "ISSUE_NOT_FOUND", "개선과제를 찾을 수 없습니다.")
    if issue["status"] != "resolved":
        raise ApiProblem(409, "ISSUE_NOT_PENDING_RETEST", "재시험은 pending_retest 상태의 개선과제에만 실행할 수 있습니다.")
    if connection.execute(
        "SELECT 1 FROM workflow.exceptions WHERE issue_id=%s AND status IN ('pending_approval', 'active')",
        (issue_id,),
    ).fetchone():
        raise ApiProblem(409, "EXCEPTION_WORKSTREAM_ACTIVE", "활성 예외가 있는 개선과제에는 재시험을 실행할 수 없습니다.")
    if connection.execute(
        "SELECT 1 FROM workflow.retests WHERE issue_id=%s AND outcome='passed'",
        (issue_id,),
    ).fetchone():
        raise ApiProblem(409, "PASSING_RETEST_ALREADY_RECORDED", "이 개선과제에는 이미 통과한 재시험이 기록되어 있습니다.")
    if _open_component_passed(connection, issue_id, "automated"):
        raise ApiProblem(409, "AUTOMATED_COMPONENT_ALREADY_PASSED", "자동 검증은 이미 통과했습니다. 수동 증적 검토 결과를 기록하세요.")
    if sources is None:
        raise ApiProblem(409, "LIVE_PROVIDER_NOT_CONFIGURED", "이 통제에는 다시 실행할 실시간 검증 연동이 없습니다. 재시험 결과를 직접 기록하세요.")

    result = _live_retest(connection, caller, issue_id, issue["instance_control_id"], sources)
    status = 202 if "component" in result else 201
    connection.execute(
        "INSERT INTO workflow.idempotency(actor_id,operation,key,fingerprint,response,status) VALUES (%s,'runLiveRetest',%s,%s,%s,%s)",
        (caller.id, idempotency_key, fingerprint, json.dumps(result), status),
    )
    return result, False


def _transition_timestamp(value: object) -> datetime:
    if not isinstance(value, str):
        raise ApiProblem(422, "INVALID_ISSUE_TRANSITION_REQUEST", "retest_due_at는 시간대를 포함한 RFC 3339 시각이어야 합니다.")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ApiProblem(422, "INVALID_ISSUE_TRANSITION_REQUEST", "retest_due_at는 시간대를 포함한 RFC 3339 시각이어야 합니다.") from error
    if result.tzinfo is None:
        raise ApiProblem(422, "INVALID_ISSUE_TRANSITION_REQUEST", "retest_due_at에 시간대(예: Z, +09:00)를 포함하세요.")
    return result.astimezone(timezone.utc)


def _if_match_version(if_match: str | None) -> int | None:
    """Return the record_version an If-Match header names; None when the header is absent."""

    if if_match is None:
        return None
    value = if_match.strip()
    if value.startswith("W/"):
        value = value[2:]
    value = value.strip('"')
    if not value.isdigit():
        raise ApiProblem(400, "INVALID_IF_MATCH", "If-Match에는 개선과제의 record_version(ETag)을 보내세요.")
    return int(value)


def _issue_resource(connection: Connection, principal: dict[str, object], issue_id: str) -> dict[str, object]:
    """Render the Issue exactly as GET /issues/{issueId} does."""

    from domain_service import issue_json
    from domain_store import Session

    connection.execute("SET LOCAL search_path TO workflow_api, public")
    session = Session(connection, True)
    return issue_json(session, session.one("SELECT * FROM grc_issues WHERE id=?", (issue_id,)), principal)


def transition_request(body: dict[str, object]) -> tuple[str, str | None, datetime | None]:
    """Validate a status-transition body: ``(to_status, note, retest_due_at)``."""

    allowed = {"to_status", "retest_due_at", "note"}
    unexpected = sorted(set(body) - allowed)
    if unexpected:
        raise ApiProblem(422, "INVALID_ISSUE_TRANSITION_REQUEST", f"알 수 없는 요청 필드입니다: {', '.join(unexpected)}")
    to_status = body.get("to_status")
    if to_status not in PUBLIC_TO_STORED_STATUS:
        raise ApiProblem(422, "INVALID_ISSUE_TRANSITION_REQUEST", "to_status는 in_progress 또는 pending_retest여야 합니다.")
    note = body.get("note")
    if note is not None and (not isinstance(note, str) or len(note) > 2000):
        raise ApiProblem(422, "INVALID_ISSUE_TRANSITION_REQUEST", "note는 2000자 이하 문자열이어야 합니다.")
    requested_due = body.get("retest_due_at")
    if requested_due is not None and to_status != "pending_retest":
        raise ApiProblem(422, "INVALID_ISSUE_TRANSITION_REQUEST", "retest_due_at는 pending_retest로 전환할 때만 지정할 수 있습니다.")
    due_at = _transition_timestamp(requested_due) if requested_due is not None else None
    return to_status, note, due_at


def transition_status(
    connection: Connection,
    caller: Caller,
    principal: dict[str, object],
    issue_id: str,
    body: dict[str, object],
    idempotency_key: str,
    if_match: str | None = None,
    live: LiveRetestSources | None = None,
) -> tuple[dict[str, object], bool]:
    """Move an Issue forward: open → in_progress, then in_progress → pending_retest.

    Handing an Issue over for retest records when that retest is due on the
    verification alert the Issue was raised from.  When ``live`` is given (the
    control has a live collector), the same request re-runs the control's
    existing verification and records its judgment as the retest: a pass keeps
    pending_retest for closing, a failed or inconclusive run reopens the Issue
    as in_progress.  The response then carries that ``retest``; it is null for
    a control whose retest is recorded by hand.  Closing is close_issue
    (POST /issues/{issueId}/closure); a decided retest clears the due date (see
    _clear_retest_due).
    """

    to_status, note, due_at = transition_request(body)

    fingerprint = hashlib.sha256(
        json.dumps({"issue_id": issue_id, **body}, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    require_issue_executor(connection, caller.id, issue_id)
    saved = connection.execute(
        "SELECT fingerprint, response FROM workflow.idempotency WHERE actor_id=%s AND operation='transitionIssueStatus' AND key=%s FOR UPDATE",
        (caller.id, idempotency_key),
    ).fetchone()
    if saved:
        if saved["fingerprint"] != fingerprint:
            raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "같은 Idempotency-Key에 다른 상태 전환 요청을 보낼 수 없습니다.")
        return json.loads(saved["response"]), True

    issue = connection.execute(
        """
        SELECT id, instance_control_id, status, workstream, alert_id, record_version
        FROM workflow.issues WHERE id=%s FOR UPDATE
        """,
        (issue_id,),
    ).fetchone()
    if issue is None:
        raise ApiProblem(404, "ISSUE_NOT_FOUND", "개선과제를 찾을 수 없습니다.")
    expected_version = _if_match_version(if_match)
    if expected_version is not None and expected_version != issue["record_version"]:
        raise ApiProblem(412, "ISSUE_VERSION_MISMATCH", "다른 사용자가 개선과제를 먼저 변경했습니다. 새로고침 후 다시 시도하세요.")
    if issue["workstream"] == "exception_review" or connection.execute(
        "SELECT 1 FROM workflow.exceptions WHERE issue_id=%s AND status IN ('pending_approval', 'active')",
        (issue_id,),
    ).fetchone():
        raise ApiProblem(409, "EXCEPTION_WORKSTREAM_ACTIVE", "예외 검토 중인 개선과제는 상태를 전환할 수 없습니다.")
    target = PUBLIC_TO_STORED_STATUS[to_status]
    if (issue["status"], target) not in ISSUE_TRANSITIONS:
        raise ApiProblem(409, "INVALID_ISSUE_TRANSITION", "개선과제는 open → in_progress → pending_retest 순서로만 전환할 수 있습니다.")

    now = datetime.now(timezone.utc)
    summary = "개선 조치 시작" if target == "in_progress" else "재시험 요청"
    if target == "resolved":
        if issue["alert_id"] is None:
            raise ApiProblem(422, "ISSUE_HAS_NO_ALERT", "검증 경고와 연결되지 않은 개선과제에는 재시험 기한을 기록할 수 없습니다.")
        if due_at is not None and due_at < now:
            raise ApiProblem(422, "INVALID_ISSUE_TRANSITION_REQUEST", "retest_due_at는 전환 시각 이후여야 합니다.")
        due_at = due_at or now + DEFAULT_RETEST_WINDOW
        connection.execute(
            "UPDATE workflow.verification_alerts SET retest_due_at=%s WHERE id=%s",
            (due_at, issue["alert_id"]),
        )
        summary += f" (기한 {_iso(due_at)})"

    record_version = connection.execute(
        """
        UPDATE workflow.issues
        SET status=%s, updated_at=%s, updated_by=%s, record_version=record_version+1
        WHERE id=%s
        RETURNING record_version
        """,
        (target, now, caller.id, issue_id),
    ).fetchone()["record_version"]
    connection.execute(
        """
        INSERT INTO workflow.control_events(id,instance_control_id,type,subject_type,subject_id,summary,occurred_at,actor_id)
        VALUES (%s,%s,'issue_status_changed','issue',%s,%s,%s,%s)
        """,
        (f"issue-status-{issue_id}-{record_version}", issue["instance_control_id"], issue_id,
         summary + (f": {note.strip()}" if note and note.strip() else ""), now, caller.id),
    )

    retest = None
    if target == "resolved" and live is not None:
        retest = _live_retest(connection, caller, issue_id, issue["instance_control_id"], live)
    result = _issue_resource(connection, principal, issue_id)
    if target == "resolved":
        result["retest"] = retest
    connection.execute(
        "INSERT INTO workflow.idempotency(actor_id,operation,key,fingerprint,response,status) VALUES (%s,'transitionIssueStatus',%s,%s,%s,200)",
        (caller.id, idempotency_key, fingerprint, json.dumps(result)),
    )
    return result, False


def close_issue(
    connection: Connection,
    caller: Caller,
    principal: dict[str, object],
    issue_id: str,
    body: dict[str, object],
    idempotency_key: str,
    if_match: str | None = None,
) -> tuple[dict[str, object], bool]:
    """Close a pending_retest Issue that has a passing retest; closed Issues never reopen.

    The closure rule is shared with closure_eligibility (gapzero.issue_closure),
    so an Issue closes exactly when its eligibility says it can.  The alert's
    retest_due_at was already cleared by the decided retest, and its
    resolution_state was set when the Issue was raised, so the alert is untouched.
    """

    unexpected = sorted(set(body) - {"note"})
    if unexpected:
        raise ApiProblem(422, "INVALID_ISSUE_CLOSURE_REQUEST", f"알 수 없는 요청 필드입니다: {', '.join(unexpected)}")
    note = body.get("note")
    if note is not None and (not isinstance(note, str) or len(note) > 2000):
        raise ApiProblem(422, "INVALID_ISSUE_CLOSURE_REQUEST", "note는 2000자 이하 문자열이어야 합니다.")

    fingerprint = hashlib.sha256(
        json.dumps({"issue_id": issue_id, **body}, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    require_issue_executor(connection, caller.id, issue_id)
    saved = connection.execute(
        "SELECT fingerprint, response FROM workflow.idempotency WHERE actor_id=%s AND operation='closeIssue' AND key=%s FOR UPDATE",
        (caller.id, idempotency_key),
    ).fetchone()
    if saved:
        if saved["fingerprint"] != fingerprint:
            raise ApiProblem(409, "IDEMPOTENCY_KEY_REUSED", "같은 Idempotency-Key에 다른 종결 요청을 보낼 수 없습니다.")
        return json.loads(saved["response"]), True

    issue = connection.execute(
        "SELECT id, instance_control_id, record_version FROM workflow.issues WHERE id=%s FOR UPDATE",
        (issue_id,),
    ).fetchone()
    if issue is None:
        raise ApiProblem(404, "ISSUE_NOT_FOUND", "개선과제를 찾을 수 없습니다.")
    expected_version = _if_match_version(if_match)
    if expected_version is not None and expected_version != issue["record_version"]:
        raise ApiProblem(412, "ISSUE_VERSION_MISMATCH", "다른 사용자가 개선과제를 먼저 변경했습니다. 새로고침 후 다시 시도하세요.")

    now = datetime.now(timezone.utc)
    eligibility = issue_closure.eligibility(connection, [issue_id], now)[issue_id]
    if not eligibility["can_close"]:
        raise ApiProblem(
            409,
            "ISSUE_NOT_CLOSABLE",
            "재시험 대기 상태이고 통과한 재시험이 있으며 진행 중인 예외가 없는 개선과제만 종결할 수 있습니다.",
            extra={"details": {"blockers": eligibility["blockers"]}},
        )

    record_version = connection.execute(
        """
        UPDATE workflow.issues
        SET status='closed', closed_at=%s, updated_at=%s, updated_by=%s, record_version=record_version+1
        WHERE id=%s
        RETURNING record_version
        """,
        (now, now, caller.id, issue_id),
    ).fetchone()["record_version"]
    connection.execute(
        """
        INSERT INTO workflow.control_events(id,instance_control_id,type,subject_type,subject_id,summary,occurred_at,actor_id)
        VALUES (%s,%s,'issue_status_changed','issue',%s,%s,%s,%s)
        """,
        (f"issue-status-{issue_id}-{record_version}", issue["instance_control_id"], issue_id,
         "개선과제 종결 (재시험 대기 → 종결)" + (f": {note.strip()}" if note and note.strip() else ""), now, caller.id),
    )

    result = _issue_resource(connection, principal, issue_id)
    connection.execute(
        "INSERT INTO workflow.idempotency(actor_id,operation,key,fingerprint,response,status) VALUES (%s,'closeIssue',%s,%s,%s,200)",
        (caller.id, idempotency_key, fingerprint, json.dumps(result)),
    )
    return result, False
