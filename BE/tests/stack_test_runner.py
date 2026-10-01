"""Run all BE tests against the disposable Compose PostgreSQL + S3Mock stack."""
import os
from pathlib import Path
import time
import unittest
from urllib.parse import urlsplit
from uuid import uuid4

import boto3
import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
import dev_setup


if __name__ == "__main__":
    # This preparation writes seed rows/objects; refuse non-loopback targets.
    for key in ("DATABASE_URL", "S3_ENDPOINT_URL"):
        if urlsplit(os.environ[key]).hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise SystemExit("Disposable stack preparation requires loopback endpoints")
    client = boto3.client("s3", endpoint_url=os.environ["S3_ENDPOINT_URL"], region_name=os.environ["AWS_REGION"])
    deadline = time.monotonic() + 120
    while True:
        try:
            client.head_bucket(Bucket=os.environ["EVIDENCE_BUCKET"])
            break
        except Exception:
            if time.monotonic() >= deadline:
                raise SystemExit("Disposable S3Mock was not ready in time")
            time.sleep(2)
    admin_dsn = os.environ["FRAMEWORK_TEST_ADMIN_DSN"]
    if conninfo_to_dict(admin_dsn).get("host") not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("Disposable stack requires a loopback admin DSN")
    database_name = "gapzero_stack_test_" + uuid4().hex
    with psycopg.connect(admin_dsn, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database_name)))
    # Repeated runs never inherit evidence rows/uploads from a previous run.
    os.environ["DATABASE_URL"] = make_conninfo(admin_dsn, dbname=database_name)
    try:
        if dev_setup.main():
            raise SystemExit("Disposable stack preparation failed")
        suite = unittest.defaultTestLoader.discover(str(Path(__file__).parent))
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        raise SystemExit(0 if result.wasSuccessful() and not result.skipped else 1)
    finally:
        with psycopg.connect(admin_dsn, autocommit=True) as connection:
            connection.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(database_name)))
