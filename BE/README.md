# GapZer0 Flask API bootstrap

This service registers the HTTP operations in
`docs/gapzero-openapi-v1.yaml` and serves the same source document to Swagger
UI. Domain persistence and workflow behavior are intentionally not included in
this bootstrap, so every documented business operation returns a structured
`501 Not Implemented` response until its implementation is delivered.

When deployed, use:

- `/api/docs/` for Swagger UI;
- `/api/openapi.yaml` for the OpenAPI source; and
- `/api/v1/...` for the documented API operations.

The API and frontend proxy are private by default. Configure the IAM Identity
Center SAML variables described in
[the IAM Identity Center login guide](../docs/iam-identity-center-login-setup.md)
before deploying.

Run the focused route-contract test locally with:

```bash
PYTHONPATH=BE python3 -m unittest discover -s BE/tests -v
```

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
