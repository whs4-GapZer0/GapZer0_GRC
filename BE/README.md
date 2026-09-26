# GapZer0 Flask API bootstrap

This service registers the HTTP operations in
`docs/gapzero-openapi-v1.yaml` and serves the same source document to Swagger
UI. The two framework read routes have HTTP handlers, a PostgreSQL reader and
HTTP/SQL integration tests. The reader is registered by default and uses the
existing application DB secret. Verified authentication/organization context
must still be supplied by the hosting application; without it the routes return
`503 CATALOG_NOT_CONFIGURED`.
Other documented business operations still return `501 Not Implemented`.

When deployed, use:

- `/api/docs/` for Swagger UI;
- `/api/openapi.yaml` for the OpenAPI source; and
- `/api/v1/...` for the documented API operations.

Install development dependencies and run the tests from the repository root:

```bash
python3 -m pip install -r BE/requirements-dev.txt
PYTHONPATH=BE python3 -m unittest discover -s BE/tests -v
```

PowerShell, using a project virtual environment:

```powershell
python -m venv BE/.venv
BE/.venv/Scripts/python.exe -I -m pip install -r BE/requirements-dev.txt
$env:PYTHONPATH = "$PWD/BE"
BE/.venv/Scripts/python.exe -m unittest discover -s BE/tests -v
```

## Framework read API

- `GET /api/v1/frameworks?limit=50&cursor=...` returns a framework page. Each
  framework includes `releases` and a nullable `latest_release_id` so clients
  can select a release before loading its catalog. Pagination is by framework,
  not by individual release; clients follow `page.next_cursor`.
- `GET /api/v1/framework-releases/{releaseId}` returns release metadata and
  `common_controls`, including `statement` for the FE list.
- Invalid IDs or pagination return 400, inaccessible/missing releases 404,
  authentication/authorization failures 401/403, and unavailable or
  unconfigured integration 503. Error bodies use `application/problem+json`.

`create_app(config=...)` accepts two server-side dependencies:

- `FRAMEWORK_READER`: defaults to `PostgresFrameworkReader`, using
  `database_settings()`, `load_secret()` and `connect()`. No connection or AWS
  call occurs at application startup. A custom connection factory can be passed
  to `PostgresFrameworkReader` for local PostgreSQL tests.
- `CATALOG_AUTHENTICATE`: a callable that validates authentication and access,
  then returns `CatalogAccess(organization_id, allowed_instance_ids)`. The
  instance IDs must come from server-side permissions. Raw bearer tokens and
  `X-Organization-Id` headers alone are not authorization.

`framework_repository.py` implements parameterized PostgreSQL queries in a
read-only, repeatable-read transaction, with a 10-second statement timeout.
Each request closes its connection on success or failure. Dates use ISO 8601.
There is no FE/mock-data fallback or authentication bypass in the runtime.

The database document (`docs/gapzero-grc-rds-table-view-design.md`) reports
44 tables and migrations 0001–0003, but the checked-in migrations only create
the `gapzero` schema. To implement and test independently of production access,
`sql/framework_reader_contract.sql` defines the explicit reference DB contract.
It is **not** in `migrations/` and is never applied by deployment or `migrate`.
Before production integration, compare existing DDL against this contract for:

- `catalog.frameworks`, `catalog.framework_releases`;
- `catalog.common_controls`, `catalog.common_control_revisions`;
- `catalog.requirements`, `catalog.control_requirement_mappings`;
- `grc.instance_controls` and its instance/organization permission relations.

The reader uses each release's fixed revisions, excludes draft/review
releases from these read surfaces, and chooses the latest published release by
`source_published_at DESC, id DESC`. It counts only instance controls the verified
caller can read; no permitted instances means zero, not unrestricted access.
Controls sort by `control_key, id`. Mapping arrays deduplicate requirement keys.
Missing v0.1 seed data and source metadata must be resolved explicitly;
do not invent publish dates, source URLs, numeric IDs or operational counts.

Reference-schema assumptions: every relation has an `organization_id`;
`common_control_revisions.framework_release_id` fixes the release membership;
instance controls reference `common_control_revision_id`; mapping rows also
reference that revision. Requirement source keys are `ISMS-P` and `NIST-CSF`.
These physical column names and source values are assumptions, not verified RDS
facts. If the deployed catalog is shared globally or uses a release-membership
join table, adapt the reader explicitly rather than removing tenant checks.

### Run actual PostgreSQL integration tests

Use a disposable local PostgreSQL 18 server. The credentials below are only for
this localhost test container, not AWS. No production credentials are required.

```powershell
docker run --detach --rm --name gapzero-catalog-api-test --publish 127.0.0.1:55439:5432 --env POSTGRES_PASSWORD=local-catalog-test-only --tmpfs /var/lib/postgresql postgres:18
$env:PYTHONPATH = "$PWD/BE"
$env:FRAMEWORK_TEST_ADMIN_DSN = 'host=127.0.0.1 port=55439 dbname=postgres user=postgres password=local-catalog-test-only connect_timeout=5'
BE/.venv/Scripts/python.exe -m unittest discover -s BE/tests -v
docker stop gapzero-catalog-api-test
```

Wait for PostgreSQL readiness before running tests (`docker exec
gapzero-catalog-api-test pg_isready -U postgres`). The integration suite creates
random `gapzero_catalog_test_*` databases and drops only those databases during
cleanup. The test account needs CREATEDB; never point the test DSN at production.
Without `FRAMEWORK_TEST_ADMIN_DSN`, SQL integration tests are explicitly skipped.

The tests exercise both HTTP endpoints against PostgreSQL, release/revision
isolation, deterministic release ordering, mapping de-duplication, authorized
counts, cross-organization denial, SQL parameters, read-only transactions,
empty results, pagination and schema-error handling. Test metadata is synthetic
and does not claim to seed or publish the real v0.1 workbook.

Production schema reconciliation, verified OIDC/access context, actual catalog
data and live RDS connectivity remain deployment prerequisites. No production
schema/data changes are performed by these GET endpoints.

## Database setup

The deployed API receives `EVIDENCE_BUCKET`, `DB_HOST`, `DB_NAME`,
`DB_SECRET_ARN`, and `AWS_REGION`. The first four locate protected runtime
resources; the database password stays in Secrets Manager and is never injected
as an environment variable.

`database.py bootstrap` is a one-time administrator operation: it creates the
`gapzero` database and the `gapzero_app` login using a separate administrator
secret, grants that login database access, then records each SQL migration in
`schema_migrations`. The regular `database.py migrate` command reads only
`DB_SECRET_ARN` as `gapzero_app`.
