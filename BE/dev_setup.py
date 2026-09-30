"""Prepare the LOCAL development stack (docker-compose.dev.yml). Never run against AWS.

    docker compose -f docker-compose.dev.yml up -d
    python BE/dev_setup.py

1. Applies database/migrations/*.sql once each, tracked in gapzero.schema_migrations
   exactly like ``database.py migrate`` does in AWS.
2. Loads database/seeds/evidence_demo.sql (same rows as the FE mock).
3. Uploads placeholder bytes for seeded versions to the local S3 and records their
   real SHA-256 and size, so downloads and hash checks work end to end.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

BE_DIRECTORY = Path(__file__).resolve().parent
SEED_FILES = (
    BE_DIRECTORY.parent / "database" / "seeds" / "evidence_demo.sql",
    BE_DIRECTORY.parent / "database" / "seeds" / "retest_template_plan.sql",
)


def load_env_file() -> None:
    env_file = BE_DIRECTORY / ".env"
    source = env_file if env_file.exists() else BE_DIRECTORY / ".env.example"
    for line in source.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def main() -> int:
    load_env_file()
    url = os.environ.get("DATABASE_URL", "")
    if "localhost" not in url and "127.0.0.1" not in url:
        print("dev_setup.py only runs against a local DATABASE_URL (localhost).", file=sys.stderr)
        return 1

    import psycopg

    import database
    from gapzero import storage

    migrations = sorted(database.MIGRATIONS_DIRECTORY.glob("*.sql"))
    with psycopg.connect(url) as connection:
        connection.execute("CREATE SCHEMA IF NOT EXISTS gapzero")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS gapzero.schema_migrations (version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        for migration in migrations:
            if connection.execute("SELECT 1 FROM gapzero.schema_migrations WHERE version = %s", (migration.name,)).fetchone():
                continue
            connection.execute("SET search_path TO gapzero, public")
            connection.execute(migration.read_text(encoding="utf-8"))
            connection.execute("INSERT INTO gapzero.schema_migrations (version) VALUES (%s)", (migration.name,))
            print(f"applied {migration.name}")

        for seed_file in SEED_FILES:
            connection.execute(seed_file.read_text(encoding="utf-8"))
            print(f"loaded {seed_file.name}")

        rows = connection.execute(
            "SELECT id, storage_reference, metadata FROM evidence.evidence_versions WHERE storage_reference LIKE 'evidence/0001/seed/%%'"
        ).fetchall()
        for version_id, key, metadata in rows:
            file_name = (metadata or {}).get("original_filename", f"{version_id}.txt")
            body = f"GapZer0 demo evidence placeholder\nversion: {version_id}\nfile: {file_name}\n".encode()
            digest = hashlib.sha256(body).hexdigest()
            with tempfile.NamedTemporaryFile(delete=False) as handle:
                handle.write(body)
            try:
                storage.put_file(key, Path(handle.name), digest, "text/plain")
            finally:
                Path(handle.name).unlink(missing_ok=True)
            connection.execute(
                "UPDATE evidence.evidence_versions SET sha256 = %s, metadata = metadata || %s WHERE id = %s",
                (f"sha256:{digest}", json.dumps({"size_bytes": len(body), "placeholder": True}), version_id),
            )
        print(f"stored {len(rows)} placeholder objects in s3://{storage.bucket()}")

        counts = connection.execute(
            """
            SELECT (SELECT count(*) FROM evidence.evidence_assets), (SELECT count(*) FROM evidence.evidence_versions),
                   (SELECT count(*) FROM evidence.control_evidence_links), (SELECT count(*) FROM evidence.evidence_requests),
                   (SELECT count(*) FROM catalog.common_controls)
            """
        ).fetchone()
        print("assets={}, versions={}, links={}, requests={}, common_controls={}".format(*counts))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(BE_DIRECTORY))
    raise SystemExit(main())
