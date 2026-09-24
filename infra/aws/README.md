# AWS MVP bootstrap

`bootstrap.yml` creates the Seoul-region MVP infrastructure used by the GitHub
workflow:

- `gapzero-web`: Amazon Linux 2023 `t3.micro`, HTTP only, no SSH ingress.
- `gapzero-rds`: private, single-AZ PostgreSQL `db.t3.micro`, 20 GiB gp3,
  with no application database or schema. Its generated administrator secret is
  managed by RDS in Secrets Manager.
- `gapzero-grc`: immutable-tag ECR repository. The deployment workflow stores
  the frontend, Flask API, and Nginx images here with distinct immutable tags.
- three narrowly scoped roles for the EC2 runtime, GitHub OIDC deployment, and
  EventBridge Scheduler stopping the two resources.

Create the stack in `ap-northeast-2` with the default repository and `main`
branch parameters. The workflow creates or refreshes two one-time schedules
after it starts each resource; a later deployment moves their stop time forward
by one hour.

The EC2 public address changes after every stop/start. Do not attach a domain,
Elastic IP, database schema, or application secrets in this bootstrap step.

The deployment starts three containers on an internal Docker network:

- `gapzero-grc`: the Node.js frontend;
- `gapzero-api`: the Flask API, reachable only through the proxy; and
- `gapzero-proxy`: the public TLS endpoint. It forwards `/api/*` to Flask and
  all other requests to the frontend.
