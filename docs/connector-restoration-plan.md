# Connector restoration plan

This is the execution checklist for restoring the archived GapZer0 evidence
estate into the current AWS account. It is intentionally honest about a
connector being configured, reachable, and producing current evidence: those
are separate completion states.

## Completed

- [x] Restore the verified archive into the current GRC database and preserve
  the pre-restore dump.
- [x] Restore evidence records and object references that have an archive
  source.
- [x] Re-run the 13 connector checks and record their actual result instead of
  treating missing credentials as a pass.
- [x] Validate the already signed-in AWS, Entra, Google Drive, and GitHub
  integration paths.
- [x] Restore the application deployment and the due-control snapshot worker.

## Cost-gated collector foundation

- [ ] Turn on the shared private collector network only after the chargeable
  NAT gateway and Elastic IP are approved. It creates one private subnet and
  one NAT gateway; it does not expose a collector publicly.
- [ ] Turn on Wazuh at its documented minimum (`t3a.xlarge`, 80 GiB gp3) and
  verify SSM, the private API, indexer, and the dedicated connector secret.
- [ ] Apply the approved SCF-C-02 agent/package/FIM baseline and enroll only
  authorized endpoint CIDRs.
- [ ] Turn on Greenbone at its documented minimum (`t3.medium`, 60 GiB gp3),
  verify SSM and the report-export timer, then create a scan only after the
  target scope is explicitly approved.
- [ ] Set the resulting completed-report manifest URI in the GRC connection
  settings and verify that report collection is current.

## Remaining integrations

- [ ] NetBox: deploy only after choosing whether its database and NAT cost are
  justified; configure a read-only API token and verify inventory bindings.
- [ ] Dependency-Track and OSM: deploy or point to an existing instance,
  create least-privilege API access, select the approved project, and verify
  the dependency inventory.
- [ ] ThingsBoard: provide the approved endpoint, read-only API access, and
  NetBox asset bindings before verifying telemetry collection.
- [ ] Azure Backup: obtain the tenant, application, secret, vault, protected
  scope, and recovery objective from the Azure owner; do not fabricate them.
- [ ] OpenSSF Scorecard: use an approved repository visibility or token-based
  access arrangement; do not make a repository public merely to satisfy the
  check.
- [ ] AWS Backup: agree the protected-resource scope and recovery objective
  before enabling a backup plan, because backup retention has storage cost.

## Continuous verification

- [x] Main-branch deployment refreshes the application and snapshot schedule.
- [x] Cost scheduler starts/stops only EC2 tagged
  `GapZer0CostSchedule=true` during 09:00–13:00 and 21:00–24:00 KST.
- [ ] After each collector becomes reachable, run its connection test and a
  current-evidence collection; retain a failed or warning result until the
  actual source data is available.
