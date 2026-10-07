# GapZer0 Flask API bootstrap

Start with the [project documentation index](../docs/README.md) and
[local development guide](../docs/local-development-guide.md).

This service registers the HTTP operations in
`docs/gapzero-openapi-v1.yaml` and serves the same source document to Swagger
UI. The four framework catalog read routes use a PostgreSQL reader.
Instance workflows, evidence, retests, notifications, business audit and AI
have their own registered handlers. Individual unimplemented operations still
return `501 Not Implemented`; a documented route is not proof of deployment.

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

## AI operational assistance

The approved model is `gpt-6-luna` through OpenAI Responses. The default daily
budget is $5 and is configurable. Start with the dedicated local synthetic
database; Hong Seokhyeon owns the OpenAI key and billing; Yuk Eunseo owns AWS deployment. Commands and
secret registration are in the [AI connection guide](../docs/ai-api-connection-guide.md).

AI operational assistance is disabled by default. Its two bodyless, authenticated
POST endpoints, provider adapter, usage migration and activation settings are
documented in [AI assistance implementation](../docs/ai-assist-implementation.md).
They use scoped DB snapshots and never update business records.

## Framework read APIs

- `GET /api/v1/frameworks?limit=50&cursor=...`: framework page with release
  history and nullable `latest_release_id`. Pagination is by framework.
- `GET /api/v1/framework-releases/{releaseId}`: release metadata and its fixed
  catalog, including control statements, ISMS-P/CSF mappings and accessible
  instance-control counts.

- `GET /api/v1/framework-releases/{releaseId}/{controlId}`: Common Control detail.
- `GET /api/v1/framework-releases/{releaseId}/{controlId}/instance-controls`: authorized
  instance controls; cursor pagination, `status` (operational state) and exact `owner_id` filters.

The SAML session guard applies to all four routes. `CATALOG_AUTHENTICATE` must also
resolve the signed-in actor to a verified `CatalogAccess` organization and
allowed instance IDs; SAML sign-in alone does not establish this DB scope.
Without a session the response is 401. Without catalog access configuration it
is `503 CATALOG_NOT_CONFIGURED`. Raw request headers never grant access.

`create_app(config=..., authenticator=...)` retains the SAML configuration API.
`FRAMEWORK_READER` defaults to `PostgresFrameworkReader`, using the existing
application Secrets Manager credentials. Tests may override the reader and
catalog access resolver without disabling the SAML session guard.

The default principal resolver mirrors verified, allowlisted SAML members into
the IAM directory and grants company-wide read access. Legacy DB role grants
do not authorize execution; the current business assignee does. See
[the SAML and assignee policy](../docs/saml-assignee-authorization.md).
`catalog_access` supplies the single `workspace` context to all four readers;
other workspace identifiers are rejected. This requires migration 0005 and runtime
DB connectivity. The explicit SQLite demo only supports framework/release lists;
the two PostgreSQL-only control detail/relationship routes return 503 in that mode.

SQL is parameterized and uses a read-only repeatable-read snapshot and a 10-second
statement timeout. Catalog tables are shared (no organization column); verified
allowed instance IDs restrict operational lists and counts. An empty scope returns
empty lists and zero counts. Draft/review releases are hidden. Release ordering is
source_published_at, published_at, created_at, ID descending (nulls last).

### Schema compatibility and integration tests

The reader now uses `database/migrations/0001` through `0005` directly. Release
membership is on `common_controls`; revisions use bigint IDs. Like the existing
register view, the latest revision ID for each release-owned control is selected.
Mapping arrays come from that revision. No cross-release control fallback occurs.
Framework and release metadata includes the audit columns added by migration 0005;
Common Control metadata retains `id` and `created_at`. No metadata is fabricated by
the reader. Missing source URI/dates remain null; bare SHA-256 digests gain
the API `sha256:` prefix. Missing owners remain null, and IAM owner IDs are text.

Operational state follows `grc.v_instance_control_register`, which reads
`grc.instance_control_states(now())` (migrations 0041 and 0042). That function is the single
source of the seven states, first match wins: `exception_active` (approved, unexpired
exception) > `retest_due` (pending_retest Issue past its alert's `retest_due_at`
without a passing retest) > `issue_open` (open/in_progress remediation Issue) >
`evidence_due` (a non-automated, non-hybrid control without usable evidence and with a rejected or
expired version or an overdue request) > `not_ready` (no completed or running test) >
`under_review` (test in progress, latest blocked/inconclusive/failed, or retest not yet
due) > `operating` (latest passed; controls other than automated/hybrid also need usable evidence).
A passed manual-upload or unconfigured control with no usable evidence is `evidence_due`.
The effective mode is the latest rule snapshot's `instance_collection_mode`, else the
published definition's mode; a control with only collector snapshots (no published
definition) counts as automated, and one with none of these requires evidence.
`grc.instance_control_collection_modes(as_of)` provides the effective mode.
Overview coverage excludes automated controls but includes hybrid controls;
see [the Overview contract](../docs/instance-overview-contract-addendum.md).
`state_group` maps operating to healthy, under_review to testing, the rest to
needs_attention. Usable evidence is `evidence.usable_versions_at(as_of)` (wrapped by
`evidence.v_usable_versions`). Test vectors live in
`tests/fixtures/instance_control_state_vectors.json`. Pending/running/missing judgments
become `untested`. `evidence_link_count` counts active links (unlinked_at IS NULL), not
usable versions.

Invalid queries return 400, missing or mismatched release/control pairs 404,
DB failures 503. Existing controls with no accessible instances return 200 and an
empty page. Cursors are tied to release, control and filters; access is rechecked
on every page. Tests apply the actual migrations and v0.1 seed to temporary DBs.

Run real PostgreSQL tests on a disposable local instance, never RDS:

```powershell
docker run --detach --rm --name gapzero-catalog-api-test --publish 127.0.0.1:15439:5432 --env POSTGRES_PASSWORD=local-catalog-test-only --tmpfs /var/lib/postgresql postgres:18
docker exec gapzero-catalog-api-test pg_isready -U postgres
$env:PYTHONPATH = "$PWD/BE"
$env:FRAMEWORK_TEST_ADMIN_DSN = 'host=127.0.0.1 port=15439 dbname=postgres user=postgres password=local-catalog-test-only connect_timeout=5'
BE/.venv/Scripts/python.exe -m unittest discover -s BE/tests -v
docker stop gapzero-catalog-api-test
```

Wait for `pg_isready` to succeed. The suite creates random test-only databases
and removes them afterward. PostgreSQL integration tests are explicitly skipped
without `FRAMEWORK_TEST_ADMIN_DSN`. They verify repository migrations, not the deployed RDS state.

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
