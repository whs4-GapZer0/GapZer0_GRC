"""PostgreSQL connections for request handlers.

Deployed containers receive DB_HOST/DB_NAME/DB_SECRET_ARN (see deploy-ec2.yml); the
credentials are read once from Secrets Manager through ``database.load_secret`` so the
API and the migration CLI share one implementation. Local development sets
DATABASE_URL instead (docker-compose.dev.yml).
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from typing import Any

import psycopg
from psycopg.rows import dict_row

import database


@lru_cache(maxsize=1)
def _connection_kwargs() -> dict[str, Any]:
    url = os.environ.get("DATABASE_URL")
    if url:
        return {"conninfo": url, "sslmode": os.environ.get("DB_SSLMODE", "prefer")}

    settings = database.database_settings()
    credentials = database.load_secret(settings["DB_SECRET_ARN"], settings["AWS_REGION"])
    return {
        "host": settings["DB_HOST"],
        "dbname": settings["DB_NAME"],
        "user": credentials["username"],
        "password": credentials["password"],
        "sslmode": os.environ.get("DB_SSLMODE", "require"),
    }


def is_configured() -> bool:
    return bool(os.environ.get("DATABASE_URL") or os.environ.get("DB_HOST"))


@contextmanager
def transaction() -> Iterator[psycopg.Connection[dict[str, Any]]]:
    """One connection and one transaction: commit on success, roll back on any exception."""

    with psycopg.connect(connect_timeout=10, row_factory=dict_row, **_connection_kwargs()) as connection:
        yield connection
