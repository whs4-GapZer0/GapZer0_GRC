"""PostgreSQL catalog reader.

Queries target database/migrations, the canonical single-workspace schema.
Per-instance counts use verified grants. No assumed organization columns.
"""

from contextlib import contextmanager
from datetime import date, datetime
from typing import Callable

import psycopg
from psycopg.rows import dict_row
from botocore.exceptions import BotoCoreError

from database import connect, database_settings, load_secret
from framework_api import CatalogAccess, CatalogUnavailable


VISIBLE_STATES = ["published", "superseded", "archived"]


def application_connection():
    """Use the existing runtime role and application secret, never the admin secret."""
    settings = database_settings()
    credentials = load_secret(settings["DB_SECRET_ARN"], settings["AWS_REGION"])
    return connect(settings, credentials, settings["DB_NAME"])


def json_values(value):
    """Flask's default date formatting is HTTP-date, not OpenAPI ISO 8601."""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: json_values(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_values(item) for item in value]
    return value


class PostgresFrameworkReader:
    def __init__(self, connection_factory: Callable = application_connection):
        self.connection_factory = connection_factory

    @contextmanager
    def _snapshot(self):
        try:
            # A connection is owned by this request and always closed, including
            # not-found, failed queries and exceptions during serialization.
            with self.connection_factory() as connection:
                with connection.cursor(row_factory=dict_row) as cursor:
                    cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                    cursor.execute("SET LOCAL statement_timeout = '10s'")
                    yield cursor
        except (psycopg.Error, BotoCoreError, RuntimeError, OSError):
            raise CatalogUnavailable("Catalog read failed") from None

    def list_frameworks(self, access: CatalogAccess, *, after: str | None, limit: int):
        if access.organization_id != "workspace":
            return []
        with self._snapshot() as cursor:
            cursor.execute("""SELECT id, framework_key, title, authority, source_license_note,
                created_at,created_by,updated_at,updated_by,record_version FROM catalog.frameworks
                WHERE (%(after)s::text IS NULL OR id>%(after)s) ORDER BY id LIMIT %(limit)s""",
                {"after": after, "limit": limit})
            frameworks = cursor.fetchall()
            if not frameworks:
                return []
            cursor.execute("""SELECT framework_id,id,version,status,source_published_at,effective_at
                FROM catalog.framework_releases WHERE framework_id=ANY(%(ids)s::text[])
                AND status=ANY(%(states)s::text[]) ORDER BY source_published_at DESC NULLS LAST,id DESC""",
                {"ids": [r["id"] for r in frameworks], "states": VISIBLE_STATES})
            by_id = {r["id"]: r for r in frameworks}
            for item in frameworks:
                item.update(releases=[], latest_release_id=None)
                if item["source_license_note"] is None:
                    del item["source_license_note"]
            for release in cursor.fetchall():
                item = by_id[release.pop("framework_id")]
                item["releases"].append(release)
                if release["status"] == "published" and item["latest_release_id"] is None:
                    item["latest_release_id"] = release["id"]
            return json_values(frameworks)

    def get_release(self, access: CatalogAccess, release_id: str):
        if access.organization_id != "workspace":
            return None
        with self._snapshot() as cursor:
            cursor.execute("""SELECT id,framework_id,version,source_uri,source_published_at,effective_at,
                content_digest,status,change_summary,supersedes_id,created_at,created_by,updated_at,updated_by,record_version
                FROM catalog.framework_releases WHERE id=%s AND status=ANY(%s::text[])""", (release_id,VISIBLE_STATES))
            release = cursor.fetchone()
            if release is None:
                return None
            if release["change_summary"] is None:
                del release["change_summary"]
            if len(release["content_digest"]) == 64:
                release["content_digest"] = "sha256:" + release["content_digest"]
            # Controls belong to a fixed release in the canonical DDL. Resolve only
            # that release's controls, never the latest release of the framework.
            cursor.execute("""SELECT c.id,c.control_key,c.control_class,c.title,v.statement,v.domain,v.responsible_role,
                v.mapped_isms_p_items,v.mapped_csf_items,
                (SELECT count(*) FROM grc.instance_controls i WHERE i.common_control_id=c.id
                  AND i.instance_id=ANY(%s::text[])) AS instance_control_count
                FROM catalog.common_controls c
                JOIN LATERAL (SELECT * FROM catalog.common_control_revisions WHERE common_control_id=c.id
                    ORDER BY id DESC LIMIT 1) v ON true
                WHERE c.framework_release_id=%s ORDER BY c.control_key,c.id""",
                (list(access.allowed_instance_ids),release_id))
            release["common_controls"] = cursor.fetchall()
            release["common_control_count"] = len(release["common_controls"])
            return json_values(release)
