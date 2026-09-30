"""Loopback-only PostgreSQL workflow demo for browser verification.

Run ``python BE/dev_setup.py`` and load ``database/seeds/retest_demo.sql``
against a disposable local database before starting this server. Unlike
``local_run.py``, this uses the canonical PostgreSQL workflow tables so the
retest list and form exercise their real API contract.
"""

from __future__ import annotations

import argparse
import os
import sys

from dev_setup import load_env_file

load_env_file()
if not any(host in os.environ.get("DATABASE_URL", "") for host in ("localhost", "127.0.0.1")):
    sys.exit("workflow_dev_run.py only runs against a local DATABASE_URL. Run BE/dev_setup.py first.")

from app import create_app
from domain_store import Store
from framework_repository import application_connection

DEFAULT_EMAIL = "yuk@demo.gapzero"
DEFAULT_NAME = "육은서"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--email", default=DEFAULT_EMAIL, help="seeded local user email")
    parser.add_argument("--name", default=DEFAULT_NAME, help="local browser display name")
    args = parser.parse_args()
    app = create_app(
        config={
            "DOMAIN_STORE": Store(connection_factory=application_connection),
            "LOCAL_POSTGRES_DEMO": True,
            "LOCAL_POSTGRES_DEMO_EMAIL": args.email,
            "LOCAL_POSTGRES_DEMO_NAME": args.name,
        }
    )
    print(f"LOCAL POSTGRES WORKFLOW DEMO: acting as {args.name}; loopback only.")
    app.run(host="127.0.0.1", port=args.port, debug=False)
