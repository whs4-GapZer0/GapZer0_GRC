"""PostgreSQL catalog reader.

Column/relationship assumptions are defined in sql/framework_reader_contract.sql.
That reference DDL is NOT an automatic production migration. Adapt these queries
to the existing RDS schema when its DDL becomes available.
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
        with self._snapshot() as cursor:
            cursor.execute("""
                SELECT id, framework_key, title, authority, source_license_note,
                       created_at, created_by, updated_at, updated_by, record_version
                FROM catalog.frameworks
                WHERE organization_id = %(organization)s
                  AND (%(after)s::text IS NULL OR id > %(after)s)
                ORDER BY id
                LIMIT %(limit)s
            """, {"organization": access.organization_id, "after": after, "limit": limit})
            frameworks = cursor.fetchall()
            if not frameworks:
                return []
            cursor.execute("""
                SELECT framework_id, id, version, status, source_published_at, effective_at
                FROM catalog.framework_releases
                WHERE organization_id = %(organization)s
                  AND framework_id = ANY(%(frameworks)s::text[])
                  AND status = ANY(%(states)s::text[])
                ORDER BY source_published_at DESC, id DESC
            """, {"organization": access.organization_id,
                  "frameworks": [row["id"] for row in frameworks], "states": VISIBLE_STATES})
            by_id = {row["id"]: row for row in frameworks}
            for framework in frameworks:
                framework["releases"] = []
                framework["latest_release_id"] = None
                if framework["source_license_note"] is None:
                    del framework["source_license_note"]
            for release in cursor.fetchall():
                framework = by_id[release.pop("framework_id")]
                framework["releases"].append(release)
                if release["status"] == "published" and framework["latest_release_id"] is None:
                    framework["latest_release_id"] = release["id"]
            return json_values(frameworks)

    def get_release(self, access: CatalogAccess, release_id: str):
        parameters = {"organization": access.organization_id, "release": release_id,
                      "instances": list(access.allowed_instance_ids), "states": VISIBLE_STATES}
        with self._snapshot() as cursor:
            cursor.execute("""
                SELECT r.id, r.framework_id, r.version, r.source_uri,
                       r.source_published_at, r.effective_at, r.content_digest,
                       r.status, r.change_summary, r.supersedes_id,
                       r.created_at, r.created_by, r.updated_at, r.updated_by, r.record_version
                FROM catalog.framework_releases r
                JOIN catalog.frameworks f
                  ON f.id = r.framework_id AND f.organization_id = r.organization_id
                WHERE r.id = %(release)s AND r.organization_id = %(organization)s
                  AND r.status = ANY(%(states)s::text[])
            """, parameters)
            release = cursor.fetchone()
            if release is None:
                return None
            if release["change_summary"] is None:
                del release["change_summary"]
            cursor.execute("""
                SELECT c.id, c.control_key, v.control_class, v.title, v.statement,
                       v.domain, v.responsible_role,
                       COALESCE(m.isms_p, ARRAY[]::text[]) AS mapped_isms_p_items,
                       COALESCE(m.csf, ARRAY[]::text[]) AS mapped_csf_items,
                       (SELECT count(*) FROM grc.instance_controls i
                        WHERE i.common_control_revision_id = v.id
                          AND i.organization_id = %(organization)s
                          AND i.instance_id = ANY(%(instances)s::text[])) AS instance_control_count
                FROM catalog.common_control_revisions v
                JOIN catalog.common_controls c
                  ON c.id = v.common_control_id AND c.organization_id = v.organization_id
                LEFT JOIN LATERAL (
                    SELECT array_agg(DISTINCT q.requirement_key ORDER BY q.requirement_key)
                               FILTER (WHERE q.framework_key = 'ISMS-P') AS isms_p,
                           array_agg(DISTINCT q.requirement_key ORDER BY q.requirement_key)
                               FILTER (WHERE q.framework_key = 'NIST-CSF') AS csf
                    FROM catalog.control_requirement_mappings m
                    JOIN catalog.requirements q
                      ON q.id = m.requirement_id AND q.organization_id = m.organization_id
                    WHERE m.common_control_revision_id = v.id
                      AND m.organization_id = %(organization)s
                ) m ON true
                WHERE v.framework_release_id = %(release)s
                  AND v.organization_id = %(organization)s
                ORDER BY c.control_key, c.id
            """, parameters)
            release["common_controls"] = cursor.fetchall()
            release["common_control_count"] = len(release["common_controls"])
            return json_values(release)
