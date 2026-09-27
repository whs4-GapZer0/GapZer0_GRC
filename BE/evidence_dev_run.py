"""Loopback-only development server with the evidence API on the local compose stack.

    docker compose -f docker-compose.dev.yml up -d
    python BE/dev_setup.py
    python BE/evidence_dev_run.py            # API on http://127.0.0.1:5000
    cd FE && NEXT_PUBLIC_EVIDENCE_API=live npm run dev

Same as ``local_run.py`` (team's SQLite demo for instances/frameworks, fixed local identity)
plus the evidence handlers, which use the local PostgreSQL and S3Mock from ``BE/.env``.
The seeded ``LOCAL_EVIDENCE_USER_ID`` acts as the signed-in user. Never points at AWS.
"""
import argparse
import os
import sys
from pathlib import Path

os.environ.pop("GRC_DB_BACKEND", None)
from dev_setup import load_env_file

load_env_file()
if not any(host in os.environ.get("DATABASE_URL", "") for host in ("localhost", "127.0.0.1")):
    sys.exit("evidence_dev_run.py only runs against a local DATABASE_URL (localhost). Run BE/dev_setup.py first.")

from app import create_app
from domain_store import Store
from local_catalog import LocalCatalog
from seed_demo import seed_demo

DEFAULT_USER = "010001000004"  # 재윤 이 in database/seeds/evidence_demo.sql


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=str(Path(__file__).parent / "instance/local-grc.sqlite3"))
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--user", default=DEFAULT_USER, help="seeded iam.users id to act as")
    args = parser.parse_args()
    store = Store(args.db)
    store.initialize_local()
    seed_demo(store)
    app = create_app(config={"DOMAIN_STORE": store, "LOCAL_DEMO": True, "FRAMEWORK_READER": LocalCatalog(store),
                             "LOCAL_EVIDENCE_USER_ID": args.user})
    print(f"LOCAL DEMO + evidence: acting as {args.user}; PostgreSQL {os.environ['DATABASE_URL'].rsplit('@', 1)[-1]}; loopback only.")
    app.run(host="127.0.0.1", port=args.port, debug=False)
