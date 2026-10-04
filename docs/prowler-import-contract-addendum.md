# Prowler result-file import contract addendum

> 2026-10-04: 통제 상세 화면의 Prowler 가져오기 창은 모든 통제에서 제거됐다. 정기 판정은
> scanner가 private S3 `exports/prowler/chibbo/`에 쓴 OCSF를 수집기가 직접 읽는다
> ([실제 보안 수집기 보강](live-security-connectors-test-review-addendum.md) 참고).
> 아래 API 계약은 예외적인 수동 보정용으로만 유지한다.

## Boundary and purpose

Prowler is an offline result producer, not a GapZer0 live connector. This import
path accepts a result only after its original bytes have been stored as an
immutable `evidence.evidence_versions` record. It reads that version through the
existing private object store; it does not run a scan or query current provider
configuration. The import parser never receives provider credentials or tokens.

The service boundary is `gapzero.prowler.service.import_evidence_version`. Its
caller supplies the stored `source_evidence_version_id`, target `instance_id`,
target `instance_control_id`, and an active `test_definition_revision_id` for
that control. The selected control is explicit: a Prowler check name is never
silently treated as a GapZer0 control mapping. The caller also supplies
`mapped_check_ids`, the explicit source checks that may be materialized for the
selected control. SCF-C-01 is the first intended control selection, but no
provider account, resource, bucket, or Prowler check is embedded in product code.

The existing evidence upload API is not changed by this addendum. After upload,
an authenticated caller invokes
`POST /api/v1/instance-controls/{instanceControlId}/prowler-imports` with the
existing `source_evidence_version_id`, active `test_definition_revision_id`, and
non-empty `mapped_check_ids`; all three JSON fields are required. The request
also requires a UUID `Idempotency-Key` header:

```http
POST /api/v1/instance-controls/{instanceControlId}/prowler-imports
Idempotency-Key: <uuid>
Content-Type: application/json

{
  "source_evidence_version_id": "<12-digit Evidence Version ID>",
  "test_definition_revision_id": 1,
  "mapped_check_ids": ["<explicit Prowler check ID>"]
}
```

The API accepts no raw result file and reads the versioned object itself. It
requires the current control assignee, inheriting the Instance assignee when
unset, under the [SAML and business-assignee policy](saml-assignee-authorization.md).
Legacy administrator/tester role grants do not bypass this check.
The stored asset must be actively linked to the exact target control
(a snapshot link authorizes only its snapshot version). Identical retries return
the original safe receipt and a reused key with a different request returns a
conflict. Its response contains the import ID, summary counts, and materialized
test-run IDs/check IDs/judgments only. It never returns raw Prowler records or
account/resource identifiers.

## Accepted documents

The input is UTF-8 JSON and is limited to `PROWLER_IMPORT_MAX_BYTES` (10 MiB by
default) and 25,000 findings. The root must be a non-empty array, or a documented
`findings`/`events` array envelope. Mixed native and OCSF records are rejected.

Native Prowler JSON reads only these aliases:

- finding identity: `FindingUniqueID`, `FindingId`, `finding_id`, or `uid`;
  if none is emitted, its original `CheckID` is retained as the source identity;
- `Provider`/`provider` (or the same field in `Metadata`/`metadata`);
- `AccountId`/`account_id` and `ResourceArn`/`ResourceId`/`resource_id`;
- `CheckID`/`check_id` (or the same field in metadata);
- `Status`/`status`, `Severity`/`severity`, and the collection timestamp
  `AssessmentStartTime`, `Timestamp`, `CollectedAt`, or snake-case equivalents;
- optional `CheckTitle`/`title`.

OCSF JSON reads only `finding_info.uid`, `finding_info.analytic.uid`/`name`,
`metadata.event_code`, `cloud.provider`, `cloud.account.uid`, the first
`resources[].uid`/`name`, `status_code` (before lifecycle `status`), `severity`,
`finding_info.created_time_dt`/`created_time`, `time_dt`/`time`, and optional
`finding_info.title`. No raw Prowler object, provider-specific `unmapped` data,
or secret-like extension field is read or stored.

Each finding must have a provider, a source/check identifier, a status, severity,
timezone-aware collection time, and at least an account or resource identifier.
Invalid JSON, unsupported shape, bad timestamps, invalid field values, and
missing identifiers produce a stable `ApiProblem` code with only the finding
index; source values are not echoed.

## Status and evidence semantics

| Prowler source status | GapZer0 test judgment |
| --- | --- |
| `PASS`, `PASSED` | `passed` |
| `FAIL`, `FAILED` | `failed` |
| `ERROR`, all other known states, unknown future states | `inconclusive` |

The source status is retained separately from the normalized judgment. Every
accepted finding is retained, but only a finding whose `check_id` is in the
caller-supplied `mapped_check_ids` set creates a completed `testing.test_runs`
record and a `testing.test_run_evidence` link to the exact uploaded evidence
version. Unmapped findings are explicitly marked `unmapped`; they never assert
that SCF-C-01 (or another GapZer0 control) passed or failed. A materialized row
is therefore an immutable test result, not a current provider/API observation.
`prowler.imports` records the completed or rejected import independently;
`prowler.import_findings` keeps the allowlisted source fields, ordinal, and linked
test-run ID. Both tables reject updates/deletes so corrected files are imported
as a new evidence version and a new import.

Before parsing can be recorded, the service calculates the SHA-256 of the bytes
and compares it to the verified source evidence version's SHA-256. A mismatch,
or an evidence version with no recorded digest, is rejected. This prevents an
import caller from attributing arbitrary result bytes to a different immutable
evidence file.

## Isolation

An import requires all of the following before its parser results are inserted:

- the caller is authorized for the chosen instance;
- the chosen instance control exists in that instance;
- the selected active test-definition revision belongs to that control's common
  control; and
- the evidence version's owning asset belongs to the same instance and has an
  active Evidence link to the selected instance control.

Migration `0008_prowler_imports.sql` reinforces the control/evidence same-instance
requirements with composite foreign keys, and a trigger reinforces the
test-definition/control relationship. Finding reads always filter by internal
tenant namespace and authorized instance and return 404 for inaccessible imports,
so another instance cannot distinguish an absent import from an inaccessible one.

The existing core schema has no separately modeled tenant table. The addendum
stores the existing internal tenant namespace on each Prowler row and requires it
on reads; the authenticated application layer remains the authority that assigns
that namespace and allowed instances.
