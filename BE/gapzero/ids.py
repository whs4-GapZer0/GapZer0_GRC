"""Twelve-digit API IDs `RR TTTT SSSSSS` (docs/gapzero-production-api-spec-v1.md §4.4).

The schema has no sequences, so the next serial is `max + 1` under a transaction-scoped
advisory lock per (table, prefix). Call inside the transaction that inserts the row.
"""

from __future__ import annotations

from typing import Any

import psycopg
from psycopg import sql

TENANT = "0001"

# RR codes from the API spec.
EVIDENCE_ASSET = "11"
EVIDENCE_VERSION = "12"
EVIDENCE_REQUEST = "13"
EVIDENCE_LINK = "14"
TEST_DEFINITION = "15"
TEST_RUN = "16"
RETEST = "21"
AUDIT_PACKAGE = "25"

_TABLES = {
    EVIDENCE_ASSET: ("evidence", "evidence_assets"),
    EVIDENCE_VERSION: ("evidence", "evidence_versions"),
    EVIDENCE_REQUEST: ("evidence", "evidence_requests"),
    EVIDENCE_LINK: ("evidence", "control_evidence_links"),
    TEST_DEFINITION: ("testing", "test_definitions"),
    TEST_RUN: ("testing", "test_runs"),
    RETEST: ("workflow", "retests"),
    AUDIT_PACKAGE: ("audit", "audit_packages"),
}


def lock_key(kind: str) -> str:
    """The advisory-lock key next_id holds for ``kind`` until the transaction ends."""

    schema, table = _TABLES[kind]
    return f"id:{schema}.{table}:{kind + TENANT}"


def next_id(connection: psycopg.Connection[dict[str, Any]], kind: str) -> str:
    schema, table = _TABLES[kind]
    prefix = kind + TENANT
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (lock_key(kind),))
    row = connection.execute(
        sql.SQL("SELECT max(substr(id, 7)::int) AS last FROM {}.{} WHERE id LIKE %s").format(
            sql.Identifier(schema), sql.Identifier(table)
        ),
        (prefix + "%",),
    ).fetchone()
    serial = (row["last"] or 0) + 1
    if serial > 999_999:
        raise RuntimeError(f"ID space exhausted for prefix {prefix}")
    return f"{prefix}{serial:06d}"
