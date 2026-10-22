"""Connections for 비서냥 reads.

The feed is polled by every open screen, so credentials must not be fetched from
Secrets Manager per request. ``gapzero.db`` resolves them once per process; the
framework factory stays as the fallback for environments that only configure it.
Rows keep psycopg's default tuple shape, the same as the framework factory, so
callers that unpack rows (the shared AI usage store) behave identically.
"""
from __future__ import annotations

import psycopg

import framework_repository
from gapzero import db


def connect() -> psycopg.Connection:
    if db.is_configured():
        return psycopg.connect(connect_timeout=5, **db._connection_kwargs())
    return framework_repository.application_connection()
