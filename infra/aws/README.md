# AWS MVP bootstrap

`bootstrap.yml` creates the Seoul-region MVP infrastructure used by the GitHub
workflow:

- `gapzero-web`: Amazon Linux 2023 `t3.small`, HTTP only, no SSH ingress.
- `gapzero-rds`: private, single-AZ PostgreSQL `db.t3.micro`, 20 GiB gp3.
  Its RDS-managed administrator secret is used only for a one-time database
  bootstrap; normal API runtime access is an app-only secret. Deletion
  protection is on and automated backups are kept for 1 day in this free-tier
  account. The deployment workflow sets
  `EnableExtendedRdsBackups=true` so CON-C-01 has AWS Backup evidence: a daily
  07:00 KST, 35-day plan in `gapzero-backup-vault` (small incremental snapshot
  storage charges). The AWS Backup connection uses RPO 26 hours: one day plus
  the plan's 60-minute start window and a margin. Its access policy denies manual deletion and a governance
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

### Continuous operation and Greenbone batch window

The earlier presentation-day operating-hours rule is retired. `gapzero-web`,
RDS, and Wazuh run continuously; deployment never returns the web EC2 instance
to a stopped state. The live-verification snapshot worker runs every 15 minutes
all day, but the application records only controls that are actually due.

Only Greenbone uses a cost-saving EventBridge Scheduler window. The
`gapzero-cost-scheduler` stack is managed by `cost-scheduler.yml` after each
successful main-branch deployment:

| Schedule | Expression (Asia/Seoul) | Action |
| --- | --- | --- |
| `gapzero-greenbone-start-batch-window` | `cron(15 23 ? * * *)` | `ec2:StartInstances` |
| `gapzero-greenbone-stop-batch-window` | `cron(0 0 ? * * *)` | `ec2:StopInstances` |

The Greenbone instance alone carries `GapZer0GreenboneBatchSchedule=true`, and
the scheduler role requires the same resource tag. It therefore cannot start
or stop the web or Wazuh instances even if an incorrect instance ID reaches
the target payload. The 23:45 KST Greenbone timer exports one already-completed
report; it never creates a scan task or starts a scan.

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

## Connector lab (NetBox, Dependency-Track, ThingsBoard)

`connector-lab.yml` (stack `gapzero-connector-lab`, deployed by the main-branch
workflow into the shared private collector subnet) runs NetBox 4.7,
Dependency-Track 5.1.1 and ThingsBoard CE 4.3 with simulated doors on one
`t3a.large` host with one PostgreSQL. It replaces the three earlier practice
hosts and the NetBox RDS instance. There is no public IP; the GapZer0 runtime
security group alone reaches HTTPS on 8443 (NetBox, GET `/api/*`), 8444
(Dependency-Track `/api/*`) and 8445 (ThingsBoard telemetry and alarm reads).
One private CA issues the IP-SAN certificate and its key is destroyed.

The host provisions read-only identities (a write-disabled NetBox v2 token, a
Dependency-Track reader team key and a BOM-upload key, a ThingsBoard customer
user's API key), the `virtual_chibbo` Dependency-Track project, the NetBox
network baseline Config Context (only the web VPC may route to an internet
gateway and expose 80/443; every VPC needs an ALL flow log), the `gapzero`
tenant and the simulated door devices, then merges the values into
`gapzero/connector-lab`. It never sees `gapzero/security-connectors`. GapZer0
reads `NETBOX_*`, `DEPENDENCY_TRACK_*`, `THINGSBOARD_*` and `PHYSICAL_DOOR_*`
from that secret (`LAB_CONNECTOR_SECRET_ID`), and the settings screen saves
those keys there. Administrator passwords for SSM port-forwarded UIs are in
`gapzero/connector-lab-admin`. Every ThingsBoard observation is a simulation;
change a door with `gapzero-door-scenario <door> <locked|closed|open|forced|offline>`
over SSM. The instance signals CloudFormation with the failing bootstrap step,
which the workflow prints on failure.

## Continuity verification schedule

`continuity-verification-schedule.yml` is deliberately a separate, small
CloudFormation stack. It invokes only the existing `gapzero-snapshot-worker`
systemd service through SSM once per day at 09:15 KST (00:15 UTC), 15 minutes
after the daily administrative review point, using its own parameterless SSM
document; the EventBridge role trusts only this stack's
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
