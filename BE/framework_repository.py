"""Read-only queries against database/migrations. Shared catalog, scoped operations."""

from contextlib import contextmanager
from datetime import date, datetime
import os
from typing import Callable

import psycopg
from psycopg.rows import dict_row
from botocore.exceptions import BotoCoreError

from database import connect, database_settings, load_secret
from framework_api import CatalogAccess, CatalogUnavailable


VISIBLE_STATES = ["published", "superseded", "archived"]


def application_connection():
    """Use the existing runtime role and application secret, never the admin secret."""
    local_url = os.environ.get("DATABASE_URL")
    if local_url:
        return psycopg.connect(local_url)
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

    def list_frameworks(self, access, *, after, limit):
        if access.organization_id != "workspace":
            return []
        with self._snapshot() as cursor:
            cursor.execute("""SELECT id, framework_key, title, authority, created_at, source_license_note, created_by, updated_at, updated_by, record_version
                FROM catalog.frameworks WHERE (%s::text IS NULL OR id>%s) ORDER BY id LIMIT %s""", (after, after, limit))
            rows = cursor.fetchall()
            for row in rows:
                if row['source_license_note'] is None:
                    del row['source_license_note']
                cursor.execute("""SELECT id, version, status, source_published_at, effective_at
                    FROM catalog.framework_releases WHERE framework_id=%s AND status=ANY(%s)
                    ORDER BY source_published_at DESC NULLS LAST, published_at DESC NULLS LAST, created_at DESC, id DESC""", (row['id'], VISIBLE_STATES))
                row['releases'] = cursor.fetchall()
                row['latest_release_id'] = next((r['id'] for r in row['releases'] if r['status']=='published'), None)
            return json_values(rows)

    def _release(self, cursor, release_id):
        cursor.execute("""SELECT id, framework_id, version, source_uri, source_published_at, effective_at,
            content_digest, status, change_summary, supersedes_id, created_at, created_by, updated_at, updated_by, record_version FROM catalog.framework_releases
            WHERE id=%s AND status=ANY(%s)""", (release_id, VISIBLE_STATES))
        row = cursor.fetchone()
        if row:
            if row['change_summary'] is None:
                del row['change_summary']
            if len(row['content_digest']) == 64:
                row['content_digest'] = 'sha256:' + row['content_digest']
        return row

    def _controls(self, cursor, access, release_id, control_id=None):
        cursor.execute("""SELECT c.id, c.framework_release_id, c.control_key, c.legacy_display_key,
            c.control_class, c.title, c.status, c.supersedes_id, c.created_at,
            v.version, v.domain, v.objective, v.statement, v.scope_statement, v.responsible_role,
            v.implementation_guidance, v.assessment_question, v.mapped_isms_p_items, v.mapped_csf_items,
            v.stakeholders, v.evidence_requirements, v.isms_p_limitation, v.csf_coverage,
            (SELECT count(*) FROM grc.instance_controls i WHERE i.common_control_id=c.id
                AND i.instance_id=ANY(%(instances)s::text[])) AS instance_control_count
            FROM catalog.common_controls c JOIN LATERAL
                (SELECT * FROM catalog.common_control_revisions WHERE common_control_id=c.id ORDER BY id DESC LIMIT 1) v ON true
            WHERE c.framework_release_id=%(release)s AND (%(control)s::text IS NULL OR c.id=%(control)s)
            ORDER BY c.control_key,c.id""", {'instances':list(access.allowed_instance_ids), 'release':release_id, 'control':control_id})
        return [{k:v for k,v in r.items() if v is not None or k=='supersedes_id'} for r in cursor.fetchall()]

    def get_release(self, access, release_id):
        if access.organization_id != "workspace":
            return None
        with self._snapshot() as cursor:
            row = self._release(cursor, release_id)
            if row is None:
                return None
            keys = {'id','control_key','legacy_display_key','control_class','title','statement','domain',
                'responsible_role','mapped_isms_p_items','mapped_csf_items','instance_control_count'}
            row['common_controls'] = [{k:v for k,v in c.items() if k in keys} for c in self._controls(cursor,access,release_id)]
            row['common_control_count'] = len(row['common_controls'])
            return json_values(row)

    def get_control(self, access, release_id, control_id):
        if access.organization_id != "workspace":
            return None
        with self._snapshot() as cursor:
            if self._release(cursor, release_id) is None:
                return None
            rows = self._controls(cursor, access, release_id, control_id)
            return json_values(rows[0]) if rows else None

    def list_instance_controls(self, access, release_id, control_id, *, after, limit, status, owner_id):
        if access.organization_id != "workspace":
            return None
        with self._snapshot() as cursor:
            if self._release(cursor, release_id) is None or not self._controls(cursor,access,release_id,control_id):
                return None
            cursor.execute("""SELECT i.id AS instance_control_id,
                json_build_object('id',n.id,'name',n.name,'type',n.instance_type) AS instance,
                CASE WHEN u.id IS NULL THEN NULL ELSE json_build_object('id',u.id,'display_name',u.display_name) END AS owner,
                r.operational_state, CASE WHEN r.latest_judgment IN ('passed','failed','blocked','inconclusive')
                    THEN r.latest_judgment ELSE 'untested' END AS latest_judgment,
                (SELECT count(*) FROM evidence.control_evidence_links e WHERE e.instance_control_id=i.id
                    AND e.unlinked_at IS NULL) AS evidence_link_count
                FROM grc.instance_controls i JOIN grc.instances n ON n.id=i.instance_id
                JOIN grc.v_instance_control_register r ON r.instance_control_id=i.id
                LEFT JOIN iam.users u ON u.id=i.owner_id
                WHERE i.common_control_id=%(control)s AND i.instance_id=ANY(%(instances)s::text[])
                    AND (%(after)s::text IS NULL OR i.id>%(after)s)
                    AND (%(status)s::text IS NULL OR r.operational_state=%(status)s)
                    AND (%(owner)s::text IS NULL OR i.owner_id=%(owner)s)
                ORDER BY i.id LIMIT %(limit)s""", {'control':control_id,'instances':list(access.allowed_instance_ids),
                    'after':after,'limit':limit,'status':status,'owner':owner_id})
            return json_values(cursor.fetchall())
