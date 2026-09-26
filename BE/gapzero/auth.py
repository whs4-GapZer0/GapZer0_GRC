"""Caller identification until login (WBS Sprint 2 "로그인 기능 + RBAC") exists.

DEMO ONLY: the `X-Dev-User-Id` header is trusted as-is, so anyone can claim any user.
It lets handlers record who submitted evidence; it is not authentication.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import psycopg
from flask import request

from gapzero.errors import ApiProblem

USER_HEADER = "X-Dev-User-Id"


@dataclass(frozen=True)
class Caller:
    id: str
    display_name: str


def current_user(connection: psycopg.Connection[dict[str, Any]]) -> Caller:
    user_id = (request.headers.get(USER_HEADER) or "").strip()
    if not user_id:
        raise ApiProblem(401, "USER_REQUIRED", f"{USER_HEADER} 헤더로 사용자를 지정하세요 (로그인 도입 전 임시 방식).")
    row = connection.execute(
        "SELECT id, display_name FROM iam.users WHERE id = %s AND status = 'active'", (user_id,)
    ).fetchone()
    if row is None:
        raise ApiProblem(401, "UNKNOWN_USER", "등록되지 않았거나 비활성화된 사용자입니다.")
    return Caller(id=row["id"], display_name=row["display_name"])
