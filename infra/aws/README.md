# AWS MVP bootstrap

`bootstrap.yml` creates the Seoul-region MVP infrastructure used by the GitHub
workflow:

- `gapzero-web`: Amazon Linux 2023 `t3.micro`, HTTP only, no SSH ingress.
- `gapzero-rds`: private, single-AZ PostgreSQL `db.t3.micro`, 20 GiB gp3.
  Its RDS-managed administrator secret is used only for a one-time database
  bootstrap; normal API runtime access is an app-only secret. Deletion
  protection is on, automated backups are kept for 7 days, and the
  `gapzero-rds-daily` AWS Backup plan keeps a daily recovery point for 35 days
  in `gapzero-backup-vault` (07:00 KST, outside the RDS automated backup
  window). The vault's access policy denies manual deletion and a governance
  vault lock keeps every point for at least 7 days; an administrator can
  still remove both, so restrict `backup:DeleteBackupVaultLockConfiguration`
  and `backup:PutBackupVaultAccessPolicy`.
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
- `gapzero/ai-assist`: independently operator-managed AI API key and spending
  configuration, initially disabled. The EC2 role reads it; GitHub deployment
  never writes it. Only the API receives a validated temporary env file.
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
SSM Command document every 15 minutes. The application remains the source of
truth for which controls are due. The schedule can reach only EC2 instances
tagged `GapZer0SnapshotScheduler=true`; the bootstrap template applies that
tag to `gapzero-web`. Deploy the scheduler stack with `ScheduleState=DISABLED`,
validate its SSM document once, then update it with `ScheduleState=ENABLED` and
disable the legacy systemd timer. The Scheduler payload contains no credentials
or output-destination settings: Systems Manager retains command execution
metadata, and the worker records verification snapshots as application
evidence. Failed Scheduler deliveries go to its dedicated encrypted SQS
dead-letter queue.

Create the stack in `ap-northeast-2` with the default repository and `main`
branch parameters. The workflow starts the EC2 instance and RDS instance when
needed. RDS stays running after deployment; stop it only through a planned,
explicit operational action.

### Operating hours

Since 2026-10-17 (after the final presentation) the servers are off and are
started only by hand when needed. Nothing starts them on a schedule. From
2026-10-06 to 2026-10-16 they ran on a schedule from 09:00 to 13:00 and from
21:00 to 24:00 KST; those two schedules are kept but disabled.

All schedules are in the `gapzero-cost-saving` EventBridge Scheduler group.
They were created with the AWS CLI and are not in a CloudFormation template
(security review I-3). They act through the `gapzero-ec2-night-scheduler` role,
which may only start and stop the seven EC2 instances below, stop the three
RDS instances below, and change the Chibbo application service's task count.

| Schedule | Expression (Asia/Seoul) | Action | State |
| --- | --- | --- | --- |
| `gapzero-ec2-start-0900-2100-kst` | `cron(0 9,21 * * ? *)` | start 6 EC2 | disabled |
| `gapzero-ec2-stop-1300-0000-kst` | `cron(0 0,13 * * ? *)` | stop 6 EC2 | disabled |
| `gapzero-rds-keep-stopped-{grc,netbox,chibbo}-0400-kst` | `cron(0 4 * * ? *)` | `rds:StopDBInstance` | enabled |

The EC2 instances are `gapzero-web`, `gapzero-dtrack-practice`,
`gapzero-greenbone-practice`, `gapzero-netbox-netbox`, `gapzero-wazuh`,
`gapzero-thingsboard-practice` and `chibbo-dev-prowler-scanner`. The RDS
instances are `gapzero-rds`, `gapzero-netbox-netbox-rds` and the Chibbo
PostgreSQL instance.

RDS starts a stopped instance by itself after seven days, so the daily 04:00
KST schedules stop each one again; on a day the instance is already stopped
the call fails harmlessly and is not retried. An RDS instance started by hand
is therefore stopped at the next 04:00 KST. To keep one running longer,
disable its schedule first.

To bring everything up by hand, start the RDS instances first, then the EC2
instances, then set the Chibbo application service's desired count to 1.

A deployment that finds `gapzero-web` stopped starts it, deploys, then stops it
again (`OPERATING_HOURS_KST` is empty in `deploy-ec2.yml`). The workflow stops
the instance only when that same run started it, and does so even if the
deployment fails; an instance someone started on purpose is not touched. The
deployment role may stop only `gapzero-web` (`StopOnlyGapZer0WebInstance`).
Without that permission the workflow leaves a warning and the instance keeps
running. The deployment also starts `gapzero-rds` if needed and leaves it
running; the next 04:00 KST schedule stops it.

The daily continuity verification (09:15 KST), the monthly AST-E-01 fallback
trigger (`gapzero-live-verification/gapzero-ast-e-01-monthly-snapshot-worker`,
not in a template, 21:05 KST on the 1st) and the 15-minute snapshot worker
take snapshots only while `gapzero-web` is running.

The NetBox RDS master password is managed by RDS in Secrets Manager and rotates
every 7 days, but the NetBox host copies it into `/opt/netbox/runtime.env` only
at first boot. After a rotation NetBox fails with "password authentication
failed" until `DB_PASSWORD` in that file is refreshed from the secret and the
`netbox` and `netbox-worker` containers are recreated (2026-10-17 incident).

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

## Private Wazuh connector

`wazuh.yml` is a separate Seoul-region stack for SCF-C-02 and IEM-C-06/C-07.
It deploys a private Wazuh 4.14 Manager/Indexer node without Dashboard or a
public listener, and creates `gapzero/wazuh-connector` for only `WAZUH_*`
runtime values. Update this bootstrap stack first so the API/worker role can
read that dedicated secret, then deploy `wazuh.yml` into a NAT-enabled private
subnet. Full operational sequencing and the required human-approved SCF-C-02
package/FIM baseline are in `docs/wazuh-scf-iem-integration.md`.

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
