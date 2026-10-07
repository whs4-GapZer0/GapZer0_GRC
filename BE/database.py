"""Initialize and migrate the GapZer0 PostgreSQL database.

The normal ``migrate`` command authenticates only as ``gapzero_app`` through
the app-only Secrets Manager secret. ``bootstrap`` is intentionally separate:
it needs the RDS master secret one time to create the database and role, then
applies the same migrations as the application user.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import boto3
import psycopg
from botocore.exceptions import ClientError
from psycopg import sql


# Keep SQL migrations at the repository root so schema ownership is explicit
# and non-API contributors can work on the database without editing BE code.
MIGRATIONS_DIRECTORY = Path(__file__).resolve().parents[1] / "database" / "migrations"
REQUIRED_ENVIRONMENT = ("AWS_REGION", "DB_HOST", "DB_NAME", "DB_SECRET_ARN")
# Amazon RDS root CAs for ap-northeast-2 (RSA2048/RSA4096/ECC384 G1), from
# https://truststore.pki.rds.amazonaws.com/ap-northeast-2/ap-northeast-2-bundle.pem
# SHA-256 913fb5b814f17af79d4c1622584a8d0ceddf5b0d76fe353d0c7d1186cdd6b229.
# "require" encrypts but accepts any certificate; verify-full also checks
# that the server is the RDS endpoint named in DB_HOST.
RDS_CA_BUNDLE = Path(__file__).resolve().parent / "certs" / "rds-ap-northeast-2-bundle.pem"
APPLICATION_SCHEMA = "gapzero"


def required_environment(name: str) -> str:
    """Return a required environment value without echoing secret identifiers."""

    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def database_settings() -> dict[str, str]:
    """Load the non-secret connection settings provided by the deployment."""

    return {name: required_environment(name) for name in REQUIRED_ENVIRONMENT}


def load_secret(secret_id: str, region: str) -> dict[str, str]:
    """Retrieve and validate a JSON username/password secret from Secrets Manager."""

    client = boto3.client("secretsmanager", region_name=region)
    try:
        response = client.get_secret_value(SecretId=secret_id)
    except ClientError as error:
        raise RuntimeError("Unable to retrieve database credentials from Secrets Manager") from error

    try:
        secret = json.loads(response["SecretString"])
        username = secret["username"]
        password = secret["password"]
    except (KeyError, TypeError, json.JSONDecodeError) as error:
        raise RuntimeError("Database credentials must contain JSON username and password fields") from error

    if not isinstance(username, str) or not username or not isinstance(password, str) or not password:
        raise RuntimeError("Database credentials must contain non-empty username and password values")
    return {"username": username, "password": password}


def tls_settings() -> dict[str, str]:
    """TLS options for a deployed RDS connection.

    DB_SSLMODE / DB_SSLROOTCERT override the defaults only for an explicit,
    reviewed exception (for example a non-RDS test endpoint).
    """

    mode = os.environ.get("DB_SSLMODE", "").strip() or "verify-full"
    settings = {"sslmode": mode}
    if mode in {"verify-ca", "verify-full"}:
        settings["sslrootcert"] = os.environ.get("DB_SSLROOTCERT", "").strip() or str(RDS_CA_BUNDLE)
    return settings


def connect(settings: dict[str, str], credentials: dict[str, str], database: str) -> psycopg.Connection[Any]:
    """Connect without emitting credentials in logs or exception messages."""

    return psycopg.connect(
        host=settings["DB_HOST"],
        dbname=database,
        user=credentials["username"],
        password=credentials["password"],
        connect_timeout=10,
        **tls_settings(),
    )


def database_exists(cursor: psycopg.Cursor[Any], database_name: str) -> bool:
    cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (database_name,))
    return cursor.fetchone() is not None


def role_exists(cursor: psycopg.Cursor[Any], username: str) -> bool:
    cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (username,))
    return cursor.fetchone() is not None


def role_password_statement(operation: str, username: str, password: str) -> sql.Composed:
    """Compose PostgreSQL role DDL with a safely quoted password literal.

    PostgreSQL does not accept a server-side bind parameter in ``CREATE ROLE``
    or ``ALTER ROLE`` password clauses, so this intentionally uses psycopg's
    client-side SQL literal adapter instead of interpolating a Python string.
    """

    if operation not in {"CREATE", "ALTER"}:
        raise ValueError(f"Unsupported role operation: {operation}")
    return sql.SQL(f"{operation} ROLE {{}} WITH LOGIN PASSWORD {{}}").format(
        sql.Identifier(username),
        sql.Literal(password),
    )


def bootstrap_database(settings: dict[str, str]) -> None:
    """Create or rotate the application login and grant it access to the database.

    RDS master users are not superusers and cannot ``SET ROLE`` to a newly
    created login.  The database therefore remains owned by the master user;
    the application role receives the database privileges it needs to create
    its schema and run migrations.
    """

    admin_secret_arn = required_environment("DB_ADMIN_SECRET_ARN")
    application_credentials = load_secret(settings["DB_SECRET_ARN"], settings["AWS_REGION"])
    administrator_credentials = load_secret(admin_secret_arn, settings["AWS_REGION"])

    with connect(settings, administrator_credentials, "postgres") as connection:
        connection.autocommit = True
        with connection.cursor() as cursor:
            role_identifier = sql.Identifier(application_credentials["username"])
            if role_exists(cursor, application_credentials["username"]):
                cursor.execute(
                    role_password_statement(
                        "ALTER",
                        application_credentials["username"],
                        application_credentials["password"],
                    )
                )
            else:
                cursor.execute(
                    role_password_statement(
                        "CREATE",
                        application_credentials["username"],
                        application_credentials["password"],
                    )
                )

            database_identifier = sql.Identifier(settings["DB_NAME"])
            if not database_exists(cursor, settings["DB_NAME"]):
                cursor.execute(sql.SQL("CREATE DATABASE {}").format(database_identifier))
            cursor.execute(
                sql.SQL("GRANT ALL PRIVILEGES ON DATABASE {} TO {}").format(
                    database_identifier, role_identifier
                )
            )


def apply_migrations(settings: dict[str, str]) -> int:
    """Apply each checked-in SQL migration exactly once as the application user."""

    credentials = load_secret(settings["DB_SECRET_ARN"], settings["AWS_REGION"])
    migrations = sorted(MIGRATIONS_DIRECTORY.glob("*.sql"))
    if not migrations:
        raise RuntimeError(f"No SQL migrations found in {MIGRATIONS_DIRECTORY}")

    applied = 0
    with connect(settings, credentials, settings["DB_NAME"]) as connection:
        with connection.cursor() as cursor:
            # RDS databases revoke CREATE from the public schema by default.
            # The application has CREATE on its database, so keep migration
            # metadata and all unqualified migration objects in its own schema.
            cursor.execute(
                sql.SQL("CREATE SCHEMA IF NOT EXISTS {} AUTHORIZATION CURRENT_USER").format(
                    sql.Identifier(APPLICATION_SCHEMA)
                )
            )
            cursor.execute(
                sql.SQL("SET LOCAL search_path TO {}").format(sql.Identifier(APPLICATION_SCHEMA))
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version text PRIMARY KEY,
                    applied_at timestamptz NOT NULL DEFAULT now()
                )
                """
            )

            for migration in migrations:
                version = migration.name
                cursor.execute("SELECT 1 FROM schema_migrations WHERE version = %s", (version,))
                if cursor.fetchone() is not None:
                    continue

                cursor.execute(migration.read_text(encoding="utf-8"))
                cursor.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))
                applied += 1

    return applied


def inspect_database(settings: dict[str, str]) -> dict[str, Any]:
    """Return non-system tables and their columns without changing the database."""

    credentials = load_secret(settings["DB_SECRET_ARN"], settings["AWS_REGION"])
    with connect(settings, credentials, settings["DB_NAME"]) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT table_schema, table_name
                FROM information_schema.tables
                WHERE table_type = 'BASE TABLE'
                  AND table_schema <> 'information_schema'
                  AND table_schema NOT LIKE 'pg\\_%' ESCAPE '\\'
                ORDER BY table_schema, table_name
                """
            )
            tables = [tuple(row) for row in cursor.fetchall()]

            cursor.execute(
                """
                SELECT table_schema, table_name, column_name, data_type,
                       is_nullable, column_default
                FROM information_schema.columns
                WHERE table_schema <> 'information_schema'
                  AND table_schema NOT LIKE 'pg\\_%' ESCAPE '\\'
                ORDER BY table_schema, table_name, ordinal_position
                """
            )
            columns_by_table: dict[tuple[str, str], list[str]] = {table: [] for table in tables}
            for schema, table, name, data_type, nullable, _default in cursor.fetchall():
                nullability = "nullable" if nullable == "YES" else "required"
                columns_by_table.setdefault((schema, table), []).append(
                    f"{name} {data_type} ({nullability})"
                )

            catalog_counts: dict[str, int] = {}
            expected_catalog_tables = {
                ("catalog", "frameworks"),
                ("catalog", "framework_releases"),
                ("catalog", "common_controls"),
                ("catalog", "common_control_revisions"),
                ("catalog", "requirements"),
                ("catalog", "control_requirement_mappings"),
            }
            if expected_catalog_tables.issubset(set(tables)):
                cursor.execute(
                    """
                    SELECT 'frameworks', (SELECT count(*) FROM catalog.frameworks)
                    UNION ALL
                    SELECT 'framework_releases', (SELECT count(*) FROM catalog.framework_releases)
                    UNION ALL
                    SELECT 'common_controls', (SELECT count(*) FROM catalog.common_controls)
                    UNION ALL
                    SELECT 'common_control_revisions', (SELECT count(*) FROM catalog.common_control_revisions)
                    UNION ALL
                    SELECT 'requirements', (SELECT count(*) FROM catalog.requirements)
                    UNION ALL
                    SELECT 'control_requirement_mappings', (SELECT count(*) FROM catalog.control_requirement_mappings)
                    """
                )
                catalog_counts = {name: count for name, count in cursor.fetchall()}

    return {
        "database": settings["DB_NAME"],
        "catalog_counts": catalog_counts,
        "tables": [
            {
                "schema": schema,
                "name": table,
                "columns": columns_by_table[(schema, table)],
            }
            for schema, table in tables
        ],
    }


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("bootstrap", "migrate", "inspect"))
    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()
    settings = database_settings()

    if arguments.command == "bootstrap":
        bootstrap_database(settings)

    if arguments.command in {"bootstrap", "migrate"}:
        applied = apply_migrations(settings)
        print(f"Applied {applied} database migration(s).")
    else:
        # Keep output under the GitHub Actions log limit while retaining every
        # table, column name, type, and nullability for production inspection.
        print(json.dumps(inspect_database(settings), ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
