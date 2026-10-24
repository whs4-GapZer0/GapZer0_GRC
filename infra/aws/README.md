# AWS MVP bootstrap

`bootstrap.yml` creates the Seoul-region MVP infrastructure used by the GitHub
workflow:

- `gapzero-web`: Amazon Linux 2023 `t3.small`, HTTP only, no SSH ingress.
- `gapzero-rds`: private, single-AZ PostgreSQL `db.t3.micro`, 20 GiB gp3.
  Its RDS-managed administrator secret is used only for a one-time database
  bootstrap; normal API runtime access is an app-only secret. Deletion
  protection is on and automated backups are kept for 1 day in this free-tier
  account. Set
  `EnableExtendedRdsBackups=true` only when a 35-day daily AWS Backup plan is
  required: it creates `gapzero-backup-vault` and incurs additional backup
  storage charges. Its access policy denies manual deletion and a governance
  vault lock keeps every point for at least 7 days; an administrator can still
  remove both, so restrict `backup:DeleteBackupVaultLockConfiguration` and
  `backup:PutBackupVaultAccessPolicy`.
  Application and migration connections verify the server certificate
  (`sslmode=verify-full`) against the bundled ap-northeast-2 RDS root CAs in
  `BE/certs/`.
- `gapzero-evidence-<account>-<region>`: private, versioned SSE-S3 storage.
  Public access is blocked and a bucket policy denies non-TLS access. Objects
  belong under `evidence/` or `exports/`; both current and non-current
  `exports/` versions expire after one day. The bucket policy binds each
  prefix to its single writer (runtime role, report publisher, Chibbo TVM
  exporter, Chibbo Prowler scanner, Greenbone lab) and denies
  `s3:DeleteObjectVersion` under `evidence/`. Server access logs go to
  `gapzero-access-logs-<account>-<region>/evidence-bucket/`.
- `gapzero/application-db`: a generated `gapzero_app` login secret. The EC2
  runtime role can read this secret but cannot read the RDS master secret.
- `gapzero/runtime-deployment-configuration`: TLS, SAML metadata, and
  authorization allowlist values. GitHub Actions writes a new encrypted
  version from its protected secrets; EC2 reads it directly. SSM Run Command
  payloads carry only this secret's ARN, never configuration values.
- `gapzero/ai-assist`: optional independently operator-managed AI API key and
  spending configuration. This stack never creates the secret, so a disabled
  AI feature has no Secrets Manager charge. After local synthetic validation
  and internal data approval, an operator may create the secret; the EC2 role
  then reads it while GitHub deployment never writes it. Otherwise the runtime
  supplies a generated disabled configuration. Only the API receives a
  validated temporary env file.
  Hong Seokhyeon manages the OpenAI key and billing; the AWS operator manages
  server configuration and deployment. See the
  [AI connection guide](../../docs/ai-api-connection-guide.md) for local synthetic
  verification, internal data approval and the stack-update/app-deploy order.
- `gapzero-deploy-ec2`: a fixed SSM Command document. The GitHub OIDC role can
  run only this document on `gapzero-web`, passing a SHA-shaped image revision
  and a controlled database action through SSM environment-variable parameters;
  it cannot invoke arbitrary remote shell commands.

Release gate: apply the `bootstrap.yml` update and verify the deployment secret,
the fixed SSM document, and the GitHub role policy before merging a workflow
that references them. A main-branch deployment then writes the current protected
configuration to Secrets Manager before invoking the document.

- `gapzero-grc`: immutable-tag ECR repository. The deployment workflow stores
  the frontend, Flask API, and Nginx images here with distinct immutable tags.
- `/opt/gapzero/auth/session-secret`: a 64-character Flask session-signing
  secret generated on the EC2 host at first application deployment. It is not
  stored in GitHub, the image, or an AWS secret store.
- narrowly scoped roles for the EC2 runtime, GitHub OIDC deployment
  (`gapzero-github-deploy`, main-branch subject) and Trivy report publishing
  (`gapzero-github-report-publisher`, `gapzer0-report-publisher` environment
  subject). The report workflows cannot assume the deployment role, and the
  deployment role cannot write report objects. Every workflow action is pinned
  to a commit SHA.

## Main-branch deployment sequence

Every push to `main` now runs the following jobs in order:

1. Updates `gapzero-bootstrap`. The workflow checks whether the independently
   managed `gapzero/security-connectors` secret exists. If it does not, it
   passes `ManageSecurityConnectorSecretPolicy=false`; it never creates or
   initializes that credential secret. If the secret exists but has an
   out-of-band resource policy, the job stops rather than replacing it.
2. Creates `gapzero-private-connectors-network` only when
   `GAPZERO_PRIVATE_CONNECTORS_ENABLED=true` is a GitHub repository variable.
   It reuses the default VPC's existing public subnet for a single NAT Gateway,
   creates one private subnet (default `172.31.64.0/20`), rejects overlapping
   CIDRs, and never assigns public IP addresses to collector instances.
3. Updates `gapzero-wazuh` only when `GAPZERO_WAZUH_ENABLED=true`. When the
   shared private network is enabled, the workflow uses its private subnet and
   defaults agent ingress to the VPC CIDR; set
   `GAPZERO_WAZUH_AGENT_INGRESS_CIDR` explicitly only for an approved broader
   agent network. `GAPZERO_WAZUH_SUBNET_ID` is retained only for an externally
   managed private/NAT subnet.
4. Updates `gapzero-greenbone-practice` only when
   `GAPZERO_GREENBONE_ENABLED=true`. It uses the same private subnet, requests
   the minimum `t3.medium`, and creates an initially empty dedicated export
   secret. It does not create a scan target or scan without separately approved
   scope.
5. Builds and deploys the application only after the preceding required jobs
   succeed. With the three opt-in flags unset or `false`, these jobs are
   deliberate no-ops and create no collector instance, NAT Gateway, subnet, or
   Greenbone secret.

The Wazuh worker always requests the smallest supported node,
`t3a.xlarge` with standard CPU credits. It does not choose a default-VPC public
subnet automatically. A private subnet itself has no hourly charge, but the
required NAT Gateway does; do not enable Wazuh until its network and operating
schedule have been intentionally provisioned.

### Connector secret guard and notification

The bootstrap stack never owns the value of `gapzero/security-connectors`. When
the secret exists, `ManageSecurityConnectorSecretPolicy=true` attaches a
resource policy that denies direct changes unless the caller is the GitHub
deployment path, CloudFormation, or the exact IAM user ARN supplied through
`ConnectorSecretOperatorPrincipalArn`. It is an exception to a deny, not an
allow grant: that IAM user still needs its own least-privilege Secrets Manager
identity policy.

Secret-change notification is opt-in. Set the GitHub repository variable
`GAPZERO_CONNECTOR_SECRET_CHANGE_TOPIC_ARN` to an existing same-account SNS
topic ARN; the workflow passes it to `ConnectorSecretChangeTopicArn` and
creates one EventBridge rule for `AWSCURRENT` label updates. It creates neither
an SNS topic nor a subscription when the variable is empty. The topic remains
operator-owned, so its policy must allow the EventBridge service principal to
publish, scoped at least to this account:

```json
{
  "Effect": "Allow",
  "Principal": { "Service": "events.amazonaws.com" },
  "Action": "sns:Publish",
  "Resource": "TOPIC_ARN",
  "Condition": { "StringEquals": { "aws:SourceAccount": "302795276649" } }
}
```

Set `GAPZERO_CONNECTOR_SECRET_OPERATOR_PRINCIPAL_ARN` only to the exact IAM
user who must edit the connector secret manually. Leave both connector
repository variables empty when alerts and manual secret writes are not needed;
that keeps the alerting resources absent.

## Account security baseline

`account-security-baseline.yml` is a separate stack for account-level audit
controls that IEM-C-07 and SCF-C-01 judge:

- `gapzero-management-trail`: multi-Region, read and write management events,
  log file validation, delivered to `gapzero-cloudtrail-<account>-<region>`.
  That bucket is created with Object Lock (GOVERNANCE, `LogRetentionDays`,
  default 365), versioning and a policy that lets only this trail write.
- `EnableGuardDuty=true` creates a GuardDuty detector. Check
  `aws guardduty list-detectors` first; an existing detector must be enabled
  with `update-detector` instead.
- `EnableConfigRules=true` adds managed rules for the multi-Region trail,
  account-level S3 Block Public Access, closed default security groups and
  VPC Flow Logs. They use the Chibbo-owned configuration recorder, so agree
  its scope with the owner first.

Account-level S3 Block Public Access has no CloudFormation resource; turn it
on with `aws s3control put-public-access-block` (see the remediation runbook).

`snapshot-scheduler.yml` moves the periodic live-verification trigger out of
the EC2 host. It creates one EventBridge Scheduler schedule that calls a fixed
SSM Command document every 15 minutes during the operating windows (from :15
through :45). The application remains the source of truth for which controls
are due, so a wake-up does not make every control collect. The schedule can reach only EC2 instances
tagged `GapZer0SnapshotScheduler=true`; the bootstrap template applies that
tag to `gapzero-web`. The main-branch deployment updates it with
`ScheduleState=ENABLED` after the app deploy and disables no host timer because
the worker has no periodic systemd timer. The Scheduler payload contains no
credentials or output-destination settings: Systems Manager retains command
execution metadata, and the worker records verification snapshots as
application evidence. Failed Scheduler deliveries go to its dedicated
encrypted SQS dead-letter queue.

Create the stack in `ap-northeast-2` with the default repository and `main`
branch parameters. The workflow starts the EC2 instance and RDS instance when
needed. RDS stays running after deployment; stop it only through a planned,
explicit operational action.

### Operating hours

To control infrastructure cost, the GRC team runs explicitly tagged GapZer0
web and collector EC2 instances only from 09:00 to 13:00 and from 21:00 to
24:00 KST (decided 2026-10-06). Two
EventBridge Scheduler schedules in the `gapzero-cost-saving` group enforce
this. They are managed by `cost-scheduler.yml` and are updated after each
successful main-branch app deployment:

| Schedule | Expression (Asia/Seoul) | Action |
| --- | --- | --- |
| `gapzero-web-start-operating-hours` | `cron(0 9,21 ? * * *)` | `ec2:StartInstances` |
| `gapzero-web-stop-operating-hours` | `cron(0 0,13 ? * * *)` | `ec2:StopInstances` |

The workflow resolves only instances tagged `GapZer0CostSchedule=true`. The
scheduler role has the same resource-tag condition, so it cannot act on an
untagged EC2 instance even if its ID is injected into a target payload.
`chibbo-dev-prowler-scanner` remains untagged because its scans run from 03:15
to 04:04 KST.

A deployment outside these hours starts `gapzero-web` as before, deploys, then
stops it again (`OPERATING_HOURS_KST` in `deploy-ec2.yml`). The workflow stops
the instance only when that same run started it, and does so even if the
deployment fails; an instance someone left running on purpose is not touched.
The deployment role may stop only `gapzero-web` (`StopOnlyGapZer0WebInstance`),
so apply this bootstrap update before merging the workflow change. Without the
permission the workflow leaves a warning and the instance runs until the next
scheduled stop.

Jobs that need `gapzero-web` are timed inside the windows: the daily
continuity verification runs at 09:15 KST, and the monthly AST-E-01 fallback
trigger (`gapzero-live-verification/gapzero-ast-e-01-monthly-snapshot-worker`,
not in a template) runs on the 1st at 21:05 KST. The 15-minute snapshot
worker finds no running target outside the windows, so no snapshots are taken
then.

The EC2 public address changes after every stop/start. Do not attach an Elastic
IP. The runtime uses IMDSv2 with a hop limit of two so the API container (one
bridge hop away) can obtain the EC2 role's scoped credentials. The
session-signing secret persists on the encrypted root volume for the host's
lifetime and is never stored in the repository or GitHub Actions.

The deployment starts three containers on three Docker bridges:

| Bridge | Members | Egress | Instance metadata |
| --- | --- | --- | --- |
| `gapzero-backend` (`gz-backend`) | API, migrations, snapshot worker | yes | yes |
| `gapzero-web` (`gz-web`, internal) | API, frontend, proxy | none | no |
| `gapzero-ingress` (`gz-ingress`) | proxy (published 80/443) | yes | no |

- `gapzero-grc`: the Node.js frontend, on `gapzero-web` only (no AWS, no internet);
- `gapzero-api`: the Flask API, reachable only through the proxy; and
- `gapzero-proxy`: the public TLS endpoint. It forwards `/api/*` to Flask and
  all other requests to the frontend.

`gapzero-imds-guard.service` adds a `GAPZERO-IMDS` chain to the mangle
table's `PREROUTING` (a table Docker never edits): packets to 169.254.169.254
are accepted only from `gz-backend` and dropped from every other bridge,
including the default `bridge`. The unit runs before `docker.service` at boot
and Docker requires it, so no container starts before the rule exists (and
Docker does not start if the rule cannot be added). Rules are only added,
never flushed. Each deployment then fails unless throwaway containers on
`gapzero-ingress` and `bridge` and the frontend container cannot reach instance
metadata and the API can obtain the role.

### Connector settings writes (연동 설정)

The EC2 role reads `gapzero/security-connectors` and `gapzero/wazuh-connector`
and is explicitly denied every Secrets Manager write. A connection admin's save
borrows `gapzero-connector-settings-writer` for 15 minutes (session name
`gapzero-connection-save-*`, the admin's email as STS source identity, shown in
CloudTrail) and adds one secret version with it; that role can do nothing
else. Each connector secret also has a resource policy that refuses value
changes from anyone except that writer, the Wazuh node (Wazuh secret only),
IAM Identity Center roles and the account root (`ConnectorSecretOperatorPrincipalArn`,
in both stacks, adds a break-glass principal). Operators can still change or
remove the policies themselves. Set `ManageSecurityConnectorSecretPolicy=false`
only while `gapzero/security-connectors` does not exist yet.

IAM cannot tell the API process from other code running in the API or worker
containers, and the source identity is whatever the caller asserts. If that code
is compromised it can borrow the writer role under a made-up name. Set
`ConnectorSecretChangeTopicArn` to an SNS topic (its policy must allow
`events.amazonaws.com` to publish) to receive every connector secret value or
policy change and compare it with the screen's history; earlier versions stay
in Secrets Manager for rollback.

## Private Wazuh connector

`wazuh.yml` is a separate Seoul-region stack for SCF-C-02 and IEM-C-06/C-07.
It deploys a private Wazuh 4.14 Manager/Indexer node without Dashboard or a
public listener, and creates `gapzero/wazuh-connector` for only `WAZUH_*`
runtime values. Update this bootstrap stack first so the API/worker role can
read that dedicated secret, then deploy `wazuh.yml` into the shared or an
externally managed NAT-enabled private subnet. Full operational sequencing and
the required human-approved SCF-C-02 package/FIM baseline are in
`docs/wazuh-scf-iem-integration.md`.

## Continuity verification schedule

`continuity-verification-schedule.yml` is deliberately a separate, small
CloudFormation stack. It invokes only the existing `gapzero-snapshot-worker`
systemd service through SSM once per day at 09:15 KST (00:15 UTC), 15 minutes
after the operating-hours start of `gapzero-web`, using its
own parameterless SSM document; the EventBridge role trusts only this stack's
rule (`aws:SourceArn`, `aws:SourceAccount`) and cannot run arbitrary shell
commands. Keeping it
separate prevents the live-verification schedule from inheriting unrelated
bootstrap-stack drift. Deploy it only after the application release containing
the CON-C-07 collector and its database migration is live. Its sole parameter
is the existing `gapzero-web` instance ID; it creates no network, database,
secret, or application resources.

A snapshot whose collector reported `connection_state: unconnected` (for
example CON-C-01 before `CONTINUITY_EXPECTED_ASSETS` existed) does not wait for
the next regular cycle. After the due snapshots, each worker run re-collects
such controls and writes a new `setup_retry` snapshot only when the outcome
changed; that snapshot starts the next regular cycle. A run re-collects at most
20 controls and stops starting new ones after 120 seconds; the starting point
rotates every 15 minutes so no control is starved. Provider failures
(`unavailable`) still wait for the regular cycle.

## Database initialization

The application image includes `BE/database.py` and the checked-in SQL files
under `database/migrations/`.
The default main-branch push deployment runs `migrate`. Manual dispatch selects
its database action explicitly (default `none`). To initialize a new
database, update the stack with `AllowDatabaseBootstrapAdminSecretAccess=true`,
then run the workflow manually with `database_action=bootstrap` exactly once.
That operation creates the `gapzero` database and `gapzero_app` user, then
applies migrations. Immediately update the stack back to
`AllowDatabaseBootstrapAdminSecretAccess=false`; normal runtime and future
explicit `database_action=migrate` runs require only the app-only secret.
