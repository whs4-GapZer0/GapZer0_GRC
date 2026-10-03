"""Single-company policy: SAML members read globally; persisted assignees execute.

Legacy iam role assignments are deliberately never consulted. A request body,
creator identity or former assignment cannot grant execution authority.
"""
from __future__ import annotations

from gapzero.errors import ApiProblem
from flask import current_app, has_request_context, request


def request_actor_id() -> str | None:
    if not has_request_context():
        return None
    value = (request.environ.get("gapzero.principal") or {}).get("actor_id")
    if not value and current_app.config.get("LOCAL_DEMO"):
        value = current_app.config.get("LOCAL_EVIDENCE_USER_ID", "100000000001")
    return value


def can_read(principal: dict[str, object]) -> bool:
    return isinstance(principal.get("actor_id"), str) and bool(principal["actor_id"])


def can_execute(actor_id: str | None, assignee_id: str | None) -> bool:
    return bool(actor_id and assignee_id and actor_id == assignee_id)


def capabilities(actor_id: str | None, assignee_id: str | None) -> dict[str, object]:
    return {"can_read": bool(actor_id), "can_execute": can_execute(actor_id, assignee_id),
            "assignee_id": assignee_id}


def require_assignee(actor_id: str, assignee_id: str | None) -> None:
    if not can_execute(actor_id, assignee_id):
        raise ApiProblem(403, "ASSIGNEE_REQUIRED", "지정된 담당자만 이 업무를 실행할 수 있습니다. 조회는 모든 사용자에게 허용됩니다.")


def control_assignee(connection, control_id: str, *, lock: bool = False) -> str | None:
    row = connection.execute(
        """SELECT COALESCE(control.owner_id, instance.owner_id) AS assignee_id
           FROM grc.instance_controls AS control
           JOIN grc.instances AS instance ON instance.id=control.instance_id
           WHERE control.id=%s""" + (" FOR SHARE OF control, instance" if lock else ""),
        (control_id,),
    ).fetchone()
    if row is None:
        raise ApiProblem(404, "INSTANCE_CONTROL_NOT_FOUND", "통제 항목을 찾을 수 없습니다.")
    return row["assignee_id"]


def require_control_executor(connection, actor_id: str, control_id: str) -> None:
    require_assignee(actor_id, control_assignee(connection, control_id, lock=True))


def issue_assignee(connection, issue_id: str, *, lock: bool = False) -> str | None:
    row = connection.execute(
        """SELECT COALESCE(issue.owner_id, control.owner_id, instance.owner_id) AS assignee_id
           FROM workflow.issues AS issue
           JOIN grc.instance_controls AS control ON control.id=issue.instance_control_id
           JOIN grc.instances AS instance ON instance.id=control.instance_id
           WHERE issue.id=%s""" + (" FOR UPDATE OF issue FOR SHARE OF control, instance" if lock else ""),
        (issue_id,),
    ).fetchone()
    if row is None:
        raise ApiProblem(404, "ISSUE_NOT_FOUND", "개선과제를 찾을 수 없습니다.")
    return row["assignee_id"]


def require_issue_executor(connection, actor_id: str, issue_id: str) -> None:
    require_assignee(actor_id, issue_assignee(connection, issue_id, lock=True))
