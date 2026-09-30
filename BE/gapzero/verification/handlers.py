"""HTTP handlers for live Test & Review data."""

from __future__ import annotations

from flask import Response, current_app, jsonify, request

from gapzero import db
from gapzero.verification import service


def _allowed_instances() -> set[str] | None:
    if current_app.config.get("LOCAL_DEMO"):
        return None
    principal = request.environ.get("gapzero.principal") or {}
    if "tenant_admin" in set(principal.get("roles", [])):
        return None
    explicit = set(principal.get("instance_ids", []))
    explicit.update(principal.get("instance_roles", {}).keys())
    return explicit or set()


def get_instance_control_verification(instanceControlId: str) -> Response:  # noqa: N803
    with db.transaction() as connection:
        value = service.response(connection, instanceControlId, _allowed_instances())
    return jsonify(value)


HANDLERS = {"getInstanceControlVerification": get_instance_control_verification}
