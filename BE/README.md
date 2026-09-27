> 2026-09-27 Sprint 1 전용 버전: 실행 방법과 현재 구현 범위는 [Sprint 1 안내](../docs/sprint1-guide.md)를 먼저 확인하세요.

# GapZer0 Flask API bootstrap

This service registers the HTTP operations in
`docs/gapzero-openapi-v1.yaml` and serves the same source document to Swagger
UI. The framework list and release catalog routes use a PostgreSQL reader.
Other documented business operations return `501 Not Implemented` until their
implementations are delivered.

When deployed, use:

- `/api/docs/` for Swagger UI;
- `/api/openapi.yaml` for the OpenAPI source; and
- `/api/v1/...` for the documented API operations.

The API and frontend proxy are private by default. Configure the IAM Identity
Center SAML variables described in
[the IAM Identity Center login guide](../docs/iam-identity-center-login-setup.md)
before deploying.

Install development dependencies and run the BE tests from the repository root:

```bash
python3 -m pip install -r BE/requirements-dev.txt
PYTHONPATH=BE python3 -m unittest discover -s BE/tests -v
```

## Framework read APIs

- `GET /api/v1/frameworks?limit=50&cursor=...`: framework page with release
  history and nullable `latest_release_id`. Pagination is by framework.
- `GET /api/v1/framework-releases/{releaseId}`: release metadata and its fixed
  catalog, including control statements, ISMS-P/CSF mappings and accessible
  instance-control counts.

The SAML session guard applies to both routes. `CATALOG_AUTHENTICATE` must also
resolve the signed-in actor to a verified `CatalogAccess` organization and
allowed instance IDs; SAML sign-in alone does not establish this DB scope.
Without a session the response is 401. Without catalog access configuration it
is `503 CATALOG_NOT_CONFIGURED`. Raw request headers never grant access.

`create_app(config=..., authenticator=...)` retains the SAML configuration API.
`FRAMEWORK_READER` defaults to `PostgresFrameworkReader`, using the existing
application Secrets Manager credentials. Tests may override the reader and
catalog access resolver without disabling the SAML session guard.

SQL is parameterized and runs in a read-only, repeatable-read transaction with
a 10-second statement timeout. Connections close after each request. Draft and
review releases are hidden; newest published release selection uses publication
date then ID descending. Mapping arrays are deduplicated. Empty authorized
instance lists produce zero counts. Invalid input returns 400, unavailable
releases 404 and database failures 503, without exposing connection details.

### Schema compatibility and integration tests

The original reader was implemented against the explicit development contract
in `BE/sql/framework_reader_contract.sql`. This is NOT an automatic migration.
The newly merged production DDL now lives in `database/migrations/`; reconcile
the reader's organization, release/revision, ID and mapping assumptions with
those migrations before production use. This conflict-resolution change keeps
the existing reader behavior; it does not claim production-schema compatibility.

Run real PostgreSQL tests on a disposable local instance, never RDS:

```powershell
docker run --detach --rm --name gapzero-catalog-api-test --publish 127.0.0.1:55439:5432 --env POSTGRES_PASSWORD=local-catalog-test-only --tmpfs /var/lib/postgresql postgres:18
docker exec gapzero-catalog-api-test pg_isready -U postgres
$env:PYTHONPATH = "$PWD/BE"
$env:FRAMEWORK_TEST_ADMIN_DSN = 'host=127.0.0.1 port=55439 dbname=postgres user=postgres password=local-catalog-test-only connect_timeout=5'
BE/.venv/Scripts/python.exe -m unittest discover -s BE/tests -v
docker stop gapzero-catalog-api-test
```

Wait for `pg_isready` to succeed. The suite creates random test-only databases
and removes them afterward. PostgreSQL integration tests are explicitly skipped
without `FRAMEWORK_TEST_ADMIN_DSN`. They verify the reference schema, not RDS.

## Database setup

The deployed API receives `EVIDENCE_BUCKET`, `DB_HOST`, `DB_NAME`,
`DB_SECRET_ARN`, and `AWS_REGION`. The first four locate protected runtime
resources; the database password stays in Secrets Manager and is never injected
as an environment variable.

`database.py bootstrap` is a one-time administrator operation: it creates the
`gapzero` database and the `gapzero_app` login using a separate administrator
secret, grants that login database access, then records each SQL migration in
`schema_migrations`. SQL files live in `database/migrations/`; the regular
`database.py migrate` command reads only `DB_SECRET_ARN` as `gapzero_app`.
