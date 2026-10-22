"""Local 비서냥 demo on a dedicated, marked synthetic PostgreSQL database.

    docker compose -f docker-compose.ai-local.yml up -d --wait
    python BE/buddy_local.py            # migrate, seed the deck scenes, serve on 127.0.0.1:5081
    python BE/buddy_local.py --reset    # drop and reseed the demo database (relative dates restart)
    python BE/buddy_local.py --check    # print the signed-in person's feed and exit
    python BE/buddy_local.py --stub-ai  # run the agent with the local demo planner instead of a model

Then run the frontend with GRC_API_ORIGIN=http://127.0.0.1:5081. The server
acts as the seeded person (육은서) on loopback only. It never loads BE/.env,
AWS or connector credentials. NVD lookups go to the public NVD API; without
internet the bundled NVD fixtures are used and labelled as such. 연동 설정 stores
its values in a demo-only table and answers tests from connections_demo.py (fixed
"데모" answers; the seeded person is a connection admin). AI narration
is used only when GAPZERO_AI_* variables are set in this process. With
--stub-ai the agent, queue order and plain-words steps are answered by the
fixed rules in buddy_stub_ai.py (every plan says "데모 플래너"), so the whole
agent path can be tried without a key; it is not a model.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.errors import DuplicateDatabase

ROOT = Path(__file__).resolve().parents[1]
DATABASE = "gapzero_buddy_demo"
MARKER = "gapzero-buddy-demo/v1"
DEFAULT_DSN = "postgresql://ai_local:synthetic-only@127.0.0.1:15441/postgres"
FIXTURES = Path(__file__).resolve().parent / "tests" / "fixtures" / "nvd"


def admin_dsn(value: str) -> str:
    info = conninfo_to_dict(value)
    loopback = {"127.0.0.1", "localhost", "::1"}
    if info.get("host") not in loopback or info.get("dbname") != "postgres" or info.get("hostaddr") not in loopback | {None, ""}:
        raise ValueError("Use a loopback PostgreSQL admin DSN with dbname=postgres.")
    return make_conninfo(value, connect_timeout=5)


def prepare(dsn: str, reset: bool):
    created = False
    with psycopg.connect(admin_dsn(dsn), autocommit=True) as admin:
        exists = admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DATABASE,)).fetchone()
        if exists and reset:
            with psycopg.connect(make_conninfo(dsn, dbname=DATABASE, connect_timeout=5)) as db:
                marked = db.execute("SELECT to_regclass('gapzero.buddy_demo_fixture')").fetchone()[0]
                marker = db.execute("SELECT marker FROM gapzero.buddy_demo_fixture").fetchone()[0] if marked else None
            if marker != MARKER:
                raise ValueError("Existing database is not the marked 비서냥 demo database; refusing to drop it.")
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(DATABASE)))
            exists = None
        if not exists:
            try:
                admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(DATABASE)))
                created = True
            except DuplicateDatabase:
                pass
    target = make_conninfo(dsn, dbname=DATABASE, connect_timeout=5)
    factory = lambda: psycopg.connect(target)  # noqa: E731
    with factory() as db:
        if created:
            db.execute("CREATE SCHEMA IF NOT EXISTS gapzero")
            db.execute("CREATE TABLE gapzero.buddy_demo_fixture (singleton boolean PRIMARY KEY CHECK (singleton), marker text NOT NULL, instance_id text)")
            db.execute("INSERT INTO gapzero.buddy_demo_fixture (singleton, marker) VALUES (true, %s)", (MARKER,))
            db.execute("CREATE TABLE gapzero.buddy_demo_objects (reference text PRIMARY KEY CHECK (reference LIKE 'synthetic/%%'), body bytea NOT NULL)")
        else:
            marked = db.execute("SELECT to_regclass('gapzero.buddy_demo_fixture')").fetchone()[0]
            if not marked or db.execute("SELECT marker FROM gapzero.buddy_demo_fixture").fetchone()[0] != MARKER:
                raise ValueError("Existing database is not the marked 비서냥 demo database.")
        db.execute("CREATE TABLE IF NOT EXISTS gapzero.schema_migrations (version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())")
        for migration in sorted((ROOT / "database/migrations").glob("*.sql")):
            if not db.execute("SELECT 1 FROM gapzero.schema_migrations WHERE version = %s", (migration.name,)).fetchone():
                db.execute(migration.read_text(encoding="utf-8"))
                db.execute("INSERT INTO gapzero.schema_migrations (version) VALUES (%s)", (migration.name,))
    os.environ["DATABASE_URL"] = target
    seed_connections(factory)
    from buddy_demo import seed_scenario
    with factory() as db:
        instance_id = db.execute("SELECT instance_id FROM gapzero.buddy_demo_fixture").fetchone()[0]
    if not instance_id:
        scene = seed_scenario(factory)
        instance_id = scene["instance_id"]
        with factory() as db:
            db.execute("UPDATE gapzero.buddy_demo_fixture SET instance_id = %s", (instance_id,))
    return factory, instance_id


def seed_connections(factory) -> None:
    """연동 설정 demo: the two connector secrets live in a demo-only table, seeded once (a few cards half done)."""
    from connections_demo import SEED
    from gapzero.connections.store import LocalSecretStore

    with factory() as db:
        LocalSecretStore.create_table(db)
        for name, body in SEED.items():
            db.execute(f"INSERT INTO {LocalSecretStore.TABLE} (name, body) VALUES (%s, %s::jsonb) ON CONFLICT (name) DO NOTHING",
                       (name, json.dumps(body, ensure_ascii=False)))


def connection_config(factory) -> dict:
    import connections_demo
    from buddy_demo import ACTOR_EMAIL
    from gapzero.connections.store import LocalSecretStore

    return {
        "CONNECTION_SECRET_STORE": LocalSecretStore(factory), "CONNECTION_ADMINS": ACTOR_EMAIL,
        # The deployment's own settings, as the demo pretends them; this process's environment is never read.
        "CONNECTION_ENVIRON": {**connections_demo.ENVIRON, "DEPENDENCY_TRACK_URL": "https://dtrack.buddy-demo.test"},
        "CONNECTION_PROBE_TRANSPORT": connections_demo.transport, "CONNECTION_PROBE_RESOLVE": connections_demo.resolve,
        "CONNECTION_AWS_FACTORY": connections_demo.aws_factory, "CONNECTION_GOOGLE_TOKEN": connections_demo.google_token,
    }


def install_demo_storage(factory) -> None:
    """There is no evidence bucket on a laptop: serve the demo's synthetic snapshot objects from the demo DB.

    Only references under ``synthetic/`` are answered here; anything else still goes to real storage.
    """
    from gapzero import storage

    real = storage.get_bytes

    def get_bytes(key: str, *, version_id: str | None = None, maximum_bytes: int = 1_000_000) -> bytes:
        if not key.startswith("synthetic/"):
            return real(key, version_id=version_id, maximum_bytes=maximum_bytes)
        with factory() as db:
            row = db.execute("SELECT body FROM gapzero.buddy_demo_objects WHERE reference = %s", (key,)).fetchone()
        if row is None:
            raise FileNotFoundError(key)
        return bytes(row[0])[: maximum_bytes + 1]

    storage.get_bytes = get_bytes


STUB_AI = {
    "AI_ENABLED": True, "AI_DATA_POLICY_APPROVED": True, "AI_PROVIDER": "openai", "AI_MODEL": "local-demo-planner",
    "AI_API_KEY": "local-demo-planner-not-a-key", "AI_USER_DAILY_LIMIT": 400, "AI_GLOBAL_DAILY_LIMIT": 800,
    "AI_DAILY_TOKEN_LIMIT": 10_000_000, "AI_DAILY_BUDGET_USD": "1", "AI_INPUT_USD_PER_MILLION": "0.1",
    "AI_OUTPUT_USD_PER_MILLION": "0.5", "AI_CACHE_WRITE_USD_PER_MILLION": "0.125",
}


def build_app(factory, offline: bool, stub_ai: bool = False):
    from app import create_app
    from buddy_demo import ACTOR_EMAIL, ACTOR_NAME
    from domain_store import Store
    from framework_repository import PostgresFrameworkReader

    config = {
        "LOCAL_POSTGRES_DEMO": True, "LOCAL_POSTGRES_DEMO_EMAIL": ACTOR_EMAIL, "LOCAL_POSTGRES_DEMO_NAME": ACTOR_NAME,
        "AUTH_ALLOWED_EMAIL_DOMAINS": "buddy-demo.test",
        "DOMAIN_STORE": Store(connection_factory=factory), "FRAMEWORK_READER": PostgresFrameworkReader(factory),
        "BUDDY_WEB_RESEARCH": "false" if offline else "true", "BUDDY_NVD_FIXTURE_DIR": str(FIXTURES),
        "BUDDY_REFERENCE_FIXTURE_DIR": str(FIXTURES.parent / "references"),
        **connection_config(factory),
    }
    if stub_ai:
        from buddy_stub_ai import DemoAgentModel
        config.update(STUB_AI, AI_PROVIDER_ADAPTER=DemoAgentModel())
    return create_app(config=config)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=5081)
    parser.add_argument("--reset", action="store_true", help="drop and reseed the marked demo database")
    parser.add_argument("--check", action="store_true", help="print the feed for the demo person and exit")
    parser.add_argument("--offline", action="store_true", help="never call NVD; use bundled fixtures only")
    parser.add_argument("--stub-ai", action="store_true", help="answer agent calls with the local demo planner (not a model)")
    args = parser.parse_args()
    try:
        factory, instance_id = prepare(os.environ.get("GAPZERO_BUDDY_LOCAL_ADMIN_DSN", DEFAULT_DSN), args.reset)
        install_demo_storage(factory)
        app = build_app(factory, args.offline, args.stub_ai)
    except (ValueError, psycopg.Error) as error:
        print(f"비서냥 local demo failed ({type(error).__name__}): {error if isinstance(error, ValueError) else 'check the local PostgreSQL'}",
              file=sys.stderr)
        return 1
    if args.check:
        client = app.test_client()
        feed = client.get("/api/v1/buddy/feed", environ_base={"REMOTE_ADDR": "127.0.0.1"})
        body = feed.get_json() or {}
        print(json.dumps({"http_status": feed.status_code, "instance_id": instance_id, "headline": body.get("headline"),
                          "mood": body.get("mood"), "counts": body.get("counts"),
                          "top": [(item["control"]["key"], item["kind"], item["reasons"]) for item in body.get("items", [])[:5]]},
                         ensure_ascii=False, indent=2))
        return 0 if feed.status_code == 200 else 1
    print(f"비서냥 local demo: instance {instance_id}, acting as the seeded person on http://127.0.0.1:{args.port} (loopback only)")
    if args.stub_ai:
        print("AI: local demo planner (buddy_stub_ai.py) answers agent steps. It is fixed rules, not a model.")
    app.run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
