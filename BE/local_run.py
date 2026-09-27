"""Explicit loopback-only development server. Never seeds RDS."""
import argparse
import os
from pathlib import Path

os.environ.pop("GRC_DB_BACKEND", None)  # Explicit local mode must never connect to RDS.
from app import create_app
from domain_store import Store
from seed_demo import seed_demo
from local_catalog import LocalCatalog


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=str(Path(__file__).parent / "instance/local-grc.sqlite3"))
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    store = Store(args.db)
    store.initialize_local()
    seed_demo(store)
    app = create_app(config={"DOMAIN_STORE": store, "LOCAL_DEMO": True, "FRAMEWORK_READER": LocalCatalog(store)})
    print("LOCAL DEMO: fixed developer identity; synthetic published catalog; loopback only.")
    app.run(host="127.0.0.1", port=args.port, debug=False)
