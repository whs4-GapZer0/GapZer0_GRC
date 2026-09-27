"""The signed-in caller for evidence handlers.

``app.py`` verifies the IAM Identity Center (SAML) session and, for every operation in
``HANDLERS``, resolves it to an active ``iam.users`` row via ``integration_auth.resolve_principal``.
Handlers only read that resolved principal; they never trust a client-supplied user id.

Local development (``BE/evidence_dev_run.py``) runs the team's loopback-only ``LOCAL_DEMO`` mode,
which skips SAML; there the seeded ``LOCAL_EVIDENCE_USER_ID`` stands in for the signed-in user.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import psycopg
from flask import current_app, request

from gapzero.errors import ApiProblem

PRINCIPAL_KEY = "gapzero.principal"


@dataclass(frozen=True)
class Caller:
    id: str
    display_name: str


def current_user(connection: psycopg.Connection[dict[str, Any]]) -> Caller:
    principal = request.environ.get(PRINCIPAL_KEY) or {}
    user_id = principal.get("actor_id")
    if not user_id and current_app.config.get("LOCAL_DEMO"):
        user_id = current_app.config.get("LOCAL_EVIDENCE_USER_ID")
    if not user_id:
        raise ApiProblem(401, "AUTHENTICATION_REQUIRED", "로그인이 필요합니다.")
    row = connection.execute(
        "SELECT id, display_name FROM iam.users WHERE id = %s AND status = 'active'", (user_id,)
    ).fetchone()
    if row is None:
        raise ApiProblem(403, "INACTIVE_USER", "등록되지 않았거나 비활성화된 사용자입니다.")
    return Caller(id=row["id"], display_name=row["display_name"])
