"""Transactional repository. SQLite is only an explicit local development option."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3


class Store:
    def __init__(self, path=None, connection_factory=None):
        self.path = str(path) if path is not None else None
        self.connection_factory = connection_factory

    @contextmanager
    def transaction(self, write=False):
        if self.connection_factory:
            from psycopg.rows import dict_row
            connection = self.connection_factory()
            connection.row_factory = dict_row
            connection.execute("SET LOCAL search_path TO workflow_api, public")
            if write:
                connection.execute("SELECT pg_advisory_xact_lock(730031)")
        else:
            connection = sqlite3.connect(self.path, timeout=20)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            yield Session(connection, bool(self.connection_factory))
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize_local(self):
        if self.connection_factory:
            raise RuntimeError("Use database.py migrate for PostgreSQL")
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.executescript((Path(__file__).parent / "migrations/002_instance_workflow.sql").read_text(encoding="utf-8"))


class Session:
    def __init__(self, connection, postgres):
        self.connection, self.postgres = connection, postgres

    def execute(self, sql, values=()):
        if self.postgres and "grc_exceptions" in sql:
            sql = sql.replace("'open'", "'pending_approval'").replace("'closed'", "'cancelled'")
        return self.connection.execute(sql.replace("?", "%s") if self.postgres else sql, values)

    def all(self, sql, values=()):
        return [normalize(dict(row)) for row in self.execute(sql, values).fetchall()]

    def one(self, sql, values=()):
        row = self.execute(sql, values).fetchone()
        return normalize(dict(row)) if row else None

    def insert(self, table, data):
        # Table and column names are internal constants, never user input.
        if self.postgres and table == "grc_exceptions":
            data = {**data, "status": {"open": "pending_approval", "closed": "cancelled"}.get(data["status"], data["status"])}
        if self.postgres and table == "grc_issues":
            alert = self.one("SELECT source_type,source_id FROM grc_verification_alerts WHERE id=?", (data["alert_id"],))
            if alert and alert["source_type"] == "test_run":
                data = {**data, "source_test_run_id": alert["source_id"]}
        names = list(data)
        self.execute(f"INSERT INTO {table} ({','.join(names)}) VALUES ({','.join('?' for _ in names)})",
                     tuple(data[name] for name in names))


def normalize(row):
    from datetime import datetime, timezone
    if "exception_type" in row:
        row["status"] = {"pending_approval": "open", "draft": "open", "cancelled": "closed", "rejected": "closed"}.get(row["status"], row["status"])
    if "workstream" in row:
        row["description"] = row.get("description") or ""
    if "exception_type" in row:
        row["compensating_controls"] = row.get("compensating_controls") or ""
    if "workstream" in row and row.get("status") == "resolved":
        row["status"] = "pending_retest"
    if "provisioned_count" in row:
        row["type"] = {"organization": "legal_entity"}.get(row["type"], row["type"])
        row["status"] = "active" if row["status"] == "active" else "retired"
    return {key: (value.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
                  if isinstance(value, datetime) else value) for key, value in row.items()}
