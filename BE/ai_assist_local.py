"""Persistent synthetic-only AI sandbox; live calls require --live explicitly.

Does not load BE/.env or any operational DB/connector configuration. The fixed,
marked local database preserves reservations across server restarts.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from time import perf_counter
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.errors import DuplicateDatabase

from gapzero.ai_assist.config import Settings
from gapzero.ai_assist.provider import OpenAIResponsesProvider
from gapzero.ai_assist.usage import day_bounds, reservation
from gapzero.errors import ApiProblem
from ai_assist_runtime_env import NAMES, PREFIX

ROOT = Path(__file__).resolve().parents[1]
DATABASE = "gapzero_ai_synthetic"
MARKER = "gapzero-ai-synthetic/v1"
ACTOR = "010001000001"
REVIEWER = "010000000002"
DEFAULT_DSN = "postgresql://ai_local:synthetic-only@127.0.0.1:15441/postgres"


def local_dsn(value):
    info = conninfo_to_dict(value)
    loopback = {"127.0.0.1", "localhost", "::1"}
    if (info.get("host") not in loopback or info.get("dbname") != "postgres"
            or info.get("hostaddr") not in loopback | {None, ""} or info.get("service")):
        raise ValueError("Use the dedicated local PostgreSQL admin DSN with dbname=postgres.")
    return make_conninfo(value, connect_timeout=5)


class FixedMetadataProvider:
    def generate(self, _settings, sections):
        return {name: {"summary": "저장된 기록에서 현재 상태와 조치 필요 여부를 확인하세요." if data["records"] else "",
                       "reference_ids": [data["records"][0]["reference_id"]] if data["records"] else []}
                for name, data in sections.items()}


def initialize(admin_dsn):
    """Create only the fixed synthetic DB; refuse any unmarked existing DB."""
    created = False
    with psycopg.connect(local_dsn(admin_dsn), autocommit=True) as admin:
        try:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(DATABASE)))
            created = True
        except DuplicateDatabase:
            pass
    dsn = make_conninfo(admin_dsn, dbname=DATABASE, connect_timeout=5)
    factory = lambda: psycopg.connect(dsn)
    with factory() as db:
        if not created:
            if not db.execute("SELECT to_regclass('gapzero.ai_local_fixture')").fetchone()[0]:
                raise ValueError("Existing database is not marked as the AI synthetic sandbox.")
            marker = db.execute("SELECT marker FROM gapzero.ai_local_fixture WHERE singleton=true").fetchone()
            if not marker or marker[0] != MARKER:
                raise ValueError("Synthetic sandbox marker does not match.")
        else:
            db.execute("CREATE SCHEMA gapzero")
            db.execute("""CREATE TABLE gapzero.ai_local_fixture (
                singleton boolean PRIMARY KEY CHECK (singleton), marker text NOT NULL,
                instance_id text, control_id text)""")
            db.execute("INSERT INTO gapzero.ai_local_fixture(singleton,marker) VALUES (true,%s)", (MARKER,))
        db.execute("""CREATE TABLE IF NOT EXISTS gapzero.schema_migrations (
            version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())""")
        for migration in sorted((ROOT / "database/migrations").glob("*.sql")):
            if not db.execute("SELECT 1 FROM gapzero.schema_migrations WHERE version=%s", (migration.name,)).fetchone():
                db.execute(migration.read_text(encoding="utf-8"))
                db.execute("INSERT INTO gapzero.schema_migrations(version) VALUES (%s)", (migration.name,))
        if created:
            db.execute("""INSERT INTO iam.users(id,email,display_name) VALUES
                (%s,'admin@ai-synthetic.test','Synthetic member'),
                (%s,'reviewer@ai-synthetic.test','Synthetic reviewer')""", (ACTOR, REVIEWER))
    os.environ["DATABASE_URL"] = dsn
    return factory


def seed(factory):
    from domain_service import execute
    from domain_store import Store
    store = Store(connection_factory=factory)
    with store.transaction(write=True) as session:
        existing = session.one("SELECT instance_id,control_id FROM gapzero.ai_local_fixture WHERE singleton=true")
        if existing["instance_id"]:
            return existing["instance_id"], existing["control_id"]
        instance = execute(session, "createInstance", {}, {"name": "AI 가상 데이터 검증", "type": "legal_entity"},
                           {"actor_id": ACTOR, "roles": [], "instance_ids": [], "instance_roles": {}, "read_all": True}, {})
        control = session.one("""SELECT c.id,c.common_control_id FROM grc.instance_controls c
            WHERE c.instance_id=? AND NOT EXISTS (SELECT 1 FROM testing.test_definitions d
                WHERE d.common_control_id=c.common_control_id AND d.status='active') ORDER BY c.id LIMIT 1""", (instance["id"],))
        if not control:
            raise ValueError("No fixture-compatible control found in this catalog.")
        connection = session.connection
        connection.execute("""INSERT INTO testing.test_definitions(id,common_control_id,title)
            VALUES ('100000000001',%s,'Synthetic manual test')""", (control["common_control_id"],))
        revision = connection.execute("""INSERT INTO testing.test_definition_revisions
            (test_definition_id,revision_no,description,method,pass_criteria)
            VALUES ('100000000001',1,'Synthetic metadata only','manual','pass') RETURNING id""").fetchone()["id"]
        connection.execute("""INSERT INTO testing.test_runs
            (id,instance_control_id,test_definition_revision_id,executed_by,status,completed_at)
            VALUES ('200000000001',%s,%s,%s,'failed',now())""", (control["id"], revision, ACTOR))
        connection.execute("""INSERT INTO evidence.evidence_assets
            (id,asset_key,owner_instance_id,owner_id,title,source_type,classification)
            VALUES ('110000000000','AI-SYNTHETIC',%s,%s,'Synthetic placeholder','manual_upload','internal')""", (instance["id"], ACTOR))
        connection.execute("""INSERT INTO evidence.evidence_versions
            (id,evidence_asset_id,version_no,storage_reference,content_status,submitted_by,valid_until)
            VALUES ('120000000000','110000000000',1,'synthetic/no-file','available',%s,current_date+3)""", (ACTOR,))
        connection.execute("""INSERT INTO evidence.evidence_version_reviews(evidence_version_id,reviewer_id,decision)
            VALUES ('120000000000',%s,'accepted')""", (REVIEWER,))
        connection.execute("""INSERT INTO evidence.control_evidence_links
            (id,instance_control_id,evidence_asset_id,link_mode,purpose,linked_by)
            VALUES ('140000000000',%s,'110000000000','rolling','supporting',%s)""", (control["id"], ACTOR))
        # The canonical test-run trigger supplies the verification alert/history.
        connection.execute("UPDATE gapzero.ai_local_fixture SET instance_id=%s,control_id=%s WHERE singleton=true", (instance["id"], control["id"]))
        return instance["id"], control["id"]


def build_app(factory, instance_id, live):
    from app import create_app
    from domain_store import Store
    from flask import request
    from framework_repository import PostgresFrameworkReader
    from gapzero.ai_assist.repository import PostgresAIReader
    from gapzero.ai_assist.usage import PostgresUsageStore

    config = {"AI_" + name: os.environ[PREFIX + name] for name in NAMES if PREFIX + name in os.environ}
    config.update(AI_ENABLED=True, AI_DATA_POLICY_APPROVED=True,
                  LOCAL_POSTGRES_DEMO=True, LOCAL_POSTGRES_DEMO_EMAIL="admin@ai-synthetic.test",
                  LOCAL_POSTGRES_DEMO_NAME="가상 데이터 검증", AUTH_ALLOWED_EMAIL_DOMAINS="ai-synthetic.test",
                  DOMAIN_STORE=Store(connection_factory=factory), FRAMEWORK_READER=PostgresFrameworkReader(factory),
                  AI_READER=PostgresAIReader(factory), AI_USAGE_STORE=PostgresUsageStore(factory),
                  PRINCIPAL_RESOLVER=lambda _: {"actor_id": ACTOR, "roles": [], "instance_ids": [instance_id], "instance_roles": {}})
    if live:
        config["AI_PROVIDER_ADAPTER"] = OpenAIResponsesProvider(diagnostics=True)
    else:
        config.update(AI_API_KEY="synthetic-fixture-no-network", AI_PROVIDER_ADAPTER=FixedMetadataProvider())
    settings = Settings.load(config, environ={})
    app = create_app(config=config)
    reads = {"health_check", "check_session", "listInstances", "getInstance", "listFrameworks", "getFrameworkRelease",
             "getFrameworkReleaseCommonControl", "listCommonInstanceControls", "listInstanceControlRegister",
             "getInstanceControlSummary", "getInstanceControl", "getInstanceControlTimeline", "getInstanceControlVerification",
             "listInstanceControlVerificationAlerts", "listInstanceControlEvidenceLinks", "listIssues", "listExceptions",
             "listEvidence", "getEvidence", "getEvidenceSummary", "listEvidenceRequests", "listAssignableUsers", "listNotifications"}
    @app.before_request
    def synthetic_only():
        if request.endpoint not in reads | {"generateControlAISummary", "generateInstanceAIBriefing"}:
            raise ApiProblem(403, "AI_LOCAL_READ_ONLY", "가상 데이터 검증 환경에서는 조회와 AI 생성만 사용할 수 있습니다.")
    return app, settings


def report(factory, settings, live, instance_id, control_id):
    start, end = day_bounds(datetime.now(timezone.utc))
    with factory() as db:
        calls, used = db.execute("""SELECT count(*),COALESCE(sum(reserved_micro_usd),0) FROM ai_assist.requests
            WHERE started_at>=%s AND started_at<%s""", (start, end)).fetchone()
    tokens, cost = reservation(settings)
    print(json.dumps({"checked_at": datetime.now(timezone.utc).isoformat(),
                      "mode": "live-synthetic" if live else "fixture", "model": settings.model,
                      "daily_budget_usd": str(settings.daily_micro_usd / 1_000_000),
                      "reserved_today_usd": str(used / 1_000_000), "requests_today": calls,
                      "max_reserved_per_request_usd": str(cost / 1_000_000), "max_reserved_tokens": tokens,
                      "instance_id": instance_id, "control_id": control_id, "timezone": "Asia/Seoul"}, ensure_ascii=False))


def smoke_result(app, path, response, elapsed_ms):
    payload = response.get_json() or {}
    result = {"path": path, "http_status": response.status_code,
              "result": payload.get("status", "unknown") if response.status_code == 200 else payload.get("code", "unknown"),
              "elapsed_ms": elapsed_ms}
    if response.status_code != 200 and payload.get("code") == "AI_PROVIDER_UNAVAILABLE":
        provider = app.config.get("AI_PROVIDER_ADAPTER")
        if isinstance(provider, OpenAIResponsesProvider) and provider.last_diagnostic:
            result["provider_diagnostic"] = provider.last_diagnostic
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="call OpenAI using synthetic metadata only")
    parser.add_argument("--smoke", action="store_true", help="call both existing API routes once, then exit")
    parser.add_argument("--check", action="store_true", help="check settings, schema and reservations without generating")
    parser.add_argument("--port", type=int, default=5081)
    args = parser.parse_args()
    try:
        if args.live and not os.environ.get("GAPZERO_AI_API_KEY", "").strip():
            raise ValueError("Set GAPZERO_AI_API_KEY in this process before using --live.")
        factory = initialize(os.environ.get("GAPZERO_AI_LOCAL_ADMIN_DSN", DEFAULT_DSN))
        instance_id, control_id = seed(factory)
        app, settings = build_app(factory, instance_id, args.live)
        report(factory, settings, args.live, instance_id, control_id)
        if args.check:
            return 0
        if args.smoke:
            client = app.test_client()
            for path in (f"/instance-controls/{control_id}/ai-summary", f"/instances/{instance_id}/ai-briefing"):
                started = perf_counter()
                response = client.post("/api/v1" + path, headers={"Origin": "http://127.0.0.1:5081", "Idempotency-Key": str(uuid4())})
                payload = response.get_json() or {}
                print(json.dumps(smoke_result(app, path, response, round((perf_counter() - started) * 1000))))
                if response.status_code != 200 or payload.get("status") != "complete":
                    return 1
            report(factory, settings, args.live, instance_id, control_id)
            return 0
        app.run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False)
        return 0
    except (ValueError, ApiProblem, psycopg.Error) as error:
        # DB error text/tracebacks may expose connection credentials.
        print(f"AI local check failed ({type(error).__name__}). Check the local DB, key and settings; no automatic retry.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
