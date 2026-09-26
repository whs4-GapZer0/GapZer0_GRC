# AWS MVP bootstrap

`bootstrap.yml` creates the Seoul-region MVP infrastructure used by the GitHub
workflow:

- `gapzero-web`: Amazon Linux 2023 `t3.micro`, HTTP only, no SSH ingress.
- `gapzero-rds`: private, single-AZ PostgreSQL `db.t3.micro`, 20 GiB gp3.
  Its RDS-managed administrator secret is used only for a one-time database
  bootstrap; normal API runtime access is an app-only secret.
- `gapzero-evidence-<account>-<region>`: private, versioned SSE-S3 storage.
  Public access is blocked and a bucket policy denies non-TLS access. Objects
  belong under `evidence/` or `exports/`; both current and non-current
  `exports/` versions expire after one day.
- `gapzero/application-db`: a generated `gapzero_app` login secret. The EC2
  runtime role can read this secret but cannot read the RDS master secret.
- `gapzero-grc`: immutable-tag ECR repository. The deployment workflow stores
  the frontend, Flask API, and Nginx images here with distinct immutable tags.
- `/opt/gapzero/auth/session-secret`: a 64-character Flask session-signing
  secret generated on the EC2 host at first application deployment. It is not
  stored in GitHub, the image, or an AWS secret store.
- three narrowly scoped roles for the EC2 runtime, GitHub OIDC deployment, and
  EventBridge Scheduler stopping the two resources.

Create the stack in `ap-northeast-2` with the default repository and `main`
branch parameters. The workflow creates or refreshes two one-time schedules
after it starts each resource; a later deployment moves their stop time forward
by one hour.

The EC2 public address changes after every stop/start. Do not attach an Elastic
IP. The runtime uses IMDSv2 with a hop limit of two so Docker containers can
obtain only the EC2 role's scoped credentials. The session-signing secret
persists on the encrypted root volume for the host's lifetime and is never
stored in the repository or GitHub Actions.

The deployment starts three containers on an internal Docker network:

- `gapzero-grc`: the Node.js frontend;
- `gapzero-api`: the Flask API, reachable only through the proxy; and
- `gapzero-proxy`: the public TLS endpoint. It forwards `/api/*` to Flask and
  all other requests to the frontend.

## Database initialization

The application image includes `BE/database.py` and the checked-in SQL files
under `database/migrations/`.
The default push deployment does not run a database action. To initialize a new
database, update the stack with `AllowDatabaseBootstrapAdminSecretAccess=true`,
then run the workflow manually with `database_action=bootstrap` exactly once.
That operation creates the `gapzero` database and `gapzero_app` user, then
applies migrations. Immediately update the stack back to
`AllowDatabaseBootstrapAdminSecretAccess=false`; normal runtime and future
explicit `database_action=migrate` runs require only the app-only secret.
