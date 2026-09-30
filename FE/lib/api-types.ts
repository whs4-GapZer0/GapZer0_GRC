// Types for GapZer0 GRC API v1 responses.
// Source of truth: docs/gapzero-openapi-v1.yaml (components.schemas).
// Keep field names in snake_case to match the wire format exactly.

/** Twelve-digit numeric ID kept as a string. Pattern `^[0-9]{12}$` (may start with 0, e.g. `010001000001`). */
export type Id = string;
/** Instance ID. Pattern `^03[0-9]{10}$`. */
export type InstanceId = string;
/** Common Control ID. Pattern `^08[0-9]{10}$`. */
export type CommonControlId = string;
/** Instance Control ID. Pattern `^09[0-9]{10}$`. */
export type InstanceControlId = string;
/** RFC 3339 UTC date-time string. */
export type Timestamp = string;

export type ResourceMeta = {
  id: Id;
  created_at: Timestamp;
  created_by: Id;
  updated_at: Timestamp;
  updated_by: Id;
  record_version: number;
};

export type ActorReference = {
  id: Id;
  display_name: string;
};

export type PageMeta = {
  next_cursor: string | null;
  limit: number;
  total_estimate?: number | null;
};

export type InstanceType = "legal_entity" | "business_unit" | "system" | "service" | "data_domain" | "location";
export type InstanceStatus = "active" | "retired";
export type LatestJudgment = "passed" | "failed" | "untested" | "blocked" | "inconclusive";

export type LiveVerificationJudgment = "passed" | "failed" | "inconclusive";

/** A point-in-time, read-only result from a configured security provider. */
export type LiveVerificationObservation = {
  source: string;
  target: string;
  reference: string;
  observed_at: Timestamp;
  judgment: LiveVerificationJudgment;
  summary: string;
};

export type EvidenceVerificationResult = {
  evidence_version_id: EvidenceVersionId;
  evidence_reference: string;
  evidence_title: string;
  submitted_by: ActorReference;
  tested_at: Timestamp | null;
  judgment: LatestJudgment;
  finding_summary: string;
  retest_due_at?: Timestamp | null;
};

/** Response of `GET /instance-controls/{instanceControlId}/verification`. */
export type InstanceControlVerification = {
  instance_control_id: InstanceControlId;
  definition: {
    description: string;
    method: string;
    sample: string;
    pass_criteria: string;
  };
  cycle: {
    evidence_total: number;
    passed_count: number;
    failed_count: number;
    inconclusive_count: number;
    status: "operating" | "improvement_required" | "retest_due";
    latest_tested_at: Timestamp | null;
    next_test_at: Timestamp | null;
  };
  evidence_results: EvidenceVerificationResult[];
  /** Optional for backwards compatibility with an API server before this addition. */
  live_observations?: LiveVerificationObservation[];
};

/** Compliance rate for a scope. The server computes it; clients must not recompute or re-round. */
export type InstanceComplianceMetric = {
  as_of: Timestamp;
  calculation_version: string;
  /** Provisioned Instance Controls whose latest effective test judgment is passed. */
  numerator: number;
  /** All Instance Controls automatically provisioned for the Instance. */
  denominator: number;
  passed: number;
  failed: number;
  untested: number;
  /** Reported separately and never added to numerator. */
  approved_exceptions: number;
};

export type InstanceSummary = {
  as_of: Timestamp;
  total_common_controls: number;
  provisioned_instance_controls: number;
  compliance: InstanceComplianceMetric;
  open_issues: number;
};

export type InstanceInitialProvisioning = {
  status: "completed";
  published_common_control_count: number;
  provisioned_instance_control_count: number;
  completed_at: Timestamp;
};

export type Instance = ResourceMeta & {
  id: InstanceId;
  name: string;
  type: InstanceType;
  parent_id?: Id | null;
  owner_id: Id;
  /** Read-only. */
  owner?: ActorReference;
  status: InstanceStatus;
  /** Read-only. Returned with `include=instance_summary`. */
  instance_summary?: InstanceSummary;
  /** Read-only. */
  initial_provisioning?: InstanceInitialProvisioning;
};

/** Response of `GET /instances`. */
export type InstancePage = {
  data: Instance[];
  page: PageMeta;
};

export type CoverageMetric = {
  name: string;
  numerator: number;
  denominator: number;
  excluded_count: number;
  exclusions: string[];
  note?: string;
};

export type CoverageMetricSet = {
  as_of: Timestamp;
  calculation_version: string;
  metrics: CoverageMetric[];
};

/** Response of `GET /instances/{instanceId}/overview`. */
export type InstanceOverview = {
  instance: Instance;
  as_of: Timestamp;
  linked_instance_controls: {
    total: number;
    healthy: number;
    needs_attention: number;
    testing: number;
  };
  coverage: CoverageMetricSet;
  compliance: InstanceComplianceMetric;
  evidence: {
    due: number;
    overdue: number;
    approved: number;
  };
  tests: {
    passed: number;
    failed: number;
    pending: number;
    retest_due: number;
  };
  issues: {
    open: number;
    high_critical: number;
    active_exceptions: number;
  };
  next_review_window: {
    due_before: Timestamp;
    instance_control_ids: InstanceControlId[];
  };
};

export type CommonControlReference = {
  id: CommonControlId;
  control_key: string;
  title: string;
  domain: string;
};

export type DomainComplianceSummary = {
  domain: string;
  display_order: number;
  compliance: InstanceComplianceMetric;
};

export type InstanceFailureSummary = {
  instance_control_id: InstanceControlId;
  common_control: CommonControlReference;
  latest_judgment: "failed";
  priority: number;
};

/** Response of `GET /instances/{instanceId}/control-summary`. */
export type InstanceControlSummary = {
  instance_id: InstanceId;
  as_of: Timestamp;
  compliance: InstanceComplianceMetric;
  /** Every active domain, including domains with zero Instance Controls. */
  domains: DomainComplianceSummary[];
  /** At most five items. */
  top_failures: InstanceFailureSummary[];
};

export type InstanceControlRegisterRow = {
  instance_control_id: InstanceControlId;
  common_control: CommonControlReference;
  owner: ActorReference;
  latest_judgment: LatestJudgment;
  latest_tested_at: Timestamp | null;
  evidence_count: number;
};

/** Response of `GET /instances/{instanceId}/instance-controls`. */
export type InstanceControlRegister = {
  instance_id: InstanceId;
  as_of: Timestamp;
  compliance: InstanceComplianceMetric;
  data: InstanceControlRegisterRow[];
  page: PageMeta;
};

// ---------------------------------------------------------------------------
// Evidence (docs/gapzero-openapi-v1.yaml, tag Evidence).
// Fields marked PROPOSED were added to the OpenAPI contract on feature/evidence-mock
// and are pending team review; they are not in the published v1 contract yet.
// ---------------------------------------------------------------------------

/** Evidence Asset ID. Pattern `^11[0-9]{10}$`. */
export type EvidenceAssetId = string;
/** Evidence Version ID. Pattern `^12[0-9]{10}$`. */
export type EvidenceVersionId = string;
/** Evidence Request ID. Pattern `^13[0-9]{10}$`. */
export type EvidenceRequestId = string;
/** Evidence Link ID. Pattern `^14[0-9]{10}$`. */
export type EvidenceLinkId = string;

export type Classification = "public" | "internal" | "confidential" | "restricted";
export type Frequency = "ad_hoc" | "monthly" | "quarterly" | "semiannual" | "annual" | "event_driven";

export type EvidenceReviewStatus = "pending_review" | "accepted" | "rejected" | "needs_information";
export type EvidenceValidityStatus = "valid" | "expiring" | "expired" | "no_expiry";
/** OpenAPI v1 only has `manual_upload`. PROPOSED: `link`, `connector`. */
export type EvidenceSourceType = "manual_upload" | "link" | "connector";
/** PROPOSED. */
export type EvidenceConnector = "mock" | "aws_iam" | "github";
/**
 * PROPOSED. Server-side file check state (DB `evidence_versions.content_status`).
 * Only `available` versions can be reviewed or downloaded.
 */
export type EvidenceContentStatus = "pending" | "available" | "quarantined" | "unavailable";
/** PROPOSED. Whether the original bytes are kept in object storage (S3). */
export type EvidenceStorageState = "stored" | "not_stored";

/** OpenAPI `EvidenceAsset`, plus PROPOSED fields. */
export type EvidenceAsset = ResourceMeta & {
  id: EvidenceAssetId;
  asset_key: string;
  title: string;
  media_type: string;
  source_type: EvidenceSourceType;
  owner_id: Id;
  classification: Classification;
  retention_policy_id: Id;
  status: "active" | "archived" | "quarantined";
  latest_version_id: EvidenceVersionId | null;
  usable_version_id: EvidenceVersionId | null;
  active_usage_count: number;
  /** PROPOSED. Instance that manages this asset (DB `owner_instance_id`). */
  owner_instance?: { id: InstanceId; name: string };
  /** PROPOSED. Present when `source_type` is `connector`. */
  connector?: EvidenceConnector | null;
  /** PROPOSED. Default reviewer when the asset is registered without a control. */
  default_reviewer?: ActorReference | null;
};

/** OpenAPI `EvidenceVersionSummary`. */
export type EvidenceVersionSummary = {
  id: EvidenceVersionId;
  version_no: number;
  review_status: EvidenceReviewStatus;
  validity_status: EvidenceValidityStatus;
  expires_at: Timestamp | null;
  submitted_at: Timestamp;
  submitted_by: ActorReference;
};

/** PROPOSED. Version row returned inside `GET /evidence/{evidenceId}`. */
export type EvidenceVersionDetail = EvidenceVersionSummary & {
  evidence_asset_id: EvidenceAssetId;
  source_type: EvidenceSourceType;
  connector: EvidenceConnector | null;
  file_name: string | null;
  size_bytes: number | null;
  /** `sha256:<hex>` computed by the server from the stored object. */
  digest: string | null;
  content_status: EvidenceContentStatus;
  storage_state: EvidenceStorageState;
  original_url: string | null;
  /** Automatic collection only: when the source generated the data (e.g. IAM credential report time). */
  source_generated_at: Timestamp | null;
  collected_at: Timestamp | null;
  coverage: { instance_id: InstanceId; start: Timestamp | null; end: Timestamp | null } | null;
  reviewer: ActorReference | null;
  reviewed_by: ActorReference | null;
  reviewed_at: Timestamp | null;
  /** Required when `review_status` is `rejected`. */
  review_comment: string | null;
};

/** OpenAPI `EvidenceLibraryItem`: one row of the Evidence management list. */
export type EvidenceLibraryItem = EvidenceAsset & {
  latest_version: EvidenceVersionSummary | null;
  usable_version: EvidenceVersionSummary | null;
};

export type EvidenceLibraryItemPage = {
  data: EvidenceLibraryItem[];
  page: PageMeta;
};

export type EvidenceLinkMode = "rolling" | "snapshot";
export type EvidenceLinkPurpose = "primary" | "supporting" | "source" | "remediation_proof";

/** OpenAPI `InstanceControlEvidenceLink`, plus PROPOSED link history. */
export type InstanceControlEvidenceLink = ResourceMeta & {
  id: EvidenceLinkId;
  instance_control_id: InstanceControlId;
  evidence_asset_id: EvidenceAssetId;
  link_mode: EvidenceLinkMode;
  evidence_version_id: EvidenceVersionId | null;
  resolved_usable_version_id: EvidenceVersionId | null;
  purpose: EvidenceLinkPurpose;
  status: "active" | "superseded" | "removed";
  /** PROPOSED. */
  linked_by?: ActorReference;
  /** PROPOSED. */
  linked_at?: Timestamp;
  /** PROPOSED. Set instead of deleting the row. */
  unlinked_at?: Timestamp | null;
};

/** OpenAPI `InstanceControlEvidenceLinkItem`. */
export type InstanceControlEvidenceLinkItem = {
  evidence_link: InstanceControlEvidenceLink;
  evidence_asset: EvidenceAsset;
  latest_version: EvidenceVersionSummary | null;
  usable_version: EvidenceVersionSummary | null;
};

/** PROPOSED. One control that uses an asset, for the detail panel. */
export type EvidenceUsage = {
  evidence_link_id: EvidenceLinkId;
  instance_control_id: InstanceControlId;
  instance: { id: InstanceId; name: string };
  common_control: { control_key: string; title: string };
  link_mode: EvidenceLinkMode;
  linked_at: Timestamp;
};

/** PROPOSED. Response of `GET /evidence/{evidenceId}` with the panel data included. */
export type EvidenceDetail = EvidenceLibraryItem & {
  versions: EvidenceVersionDetail[];
  usages: EvidenceUsage[];
};

/** Request body for importing an already-stored Prowler JSON/OCSF Evidence Version. */
export type ProwlerEvidenceImportRequest = {
  source_evidence_version_id: EvidenceVersionId;
  test_definition_revision_id: number;
  mapped_check_ids: string[];
};

/** Safe, aggregate-only outcome returned by the Prowler Evidence Version import API. */
export type ProwlerImportSummary = {
  source_format: "prowler_json" | "ocsf_json";
  finding_count: number;
  materialized_finding_count: number;
  passed_count: number;
  failed_count: number;
  inconclusive_count: number;
};

export type ProwlerMaterializedTestRun = {
  test_run_id: Id;
  check_id: string;
  judgment: LiveVerificationJudgment;
};

/** Import receipt. It deliberately excludes source findings, account IDs, and resource IDs. */
export type ProwlerImportReceipt = {
  id: string;
  status: "completed";
  source_evidence_version_id: EvidenceVersionId;
  instance_id: InstanceId;
  instance_control_id: InstanceControlId;
  summary: ProwlerImportSummary;
  materialized_test_runs: ProwlerMaterializedTestRun[];
};

/** A stored JSON Evidence Version already linked to the current Instance Control. */
export type ProwlerEvidenceVersionOption = {
  id: EvidenceVersionId;
  evidence_title: string;
  version_no: number;
  submitted_at: Timestamp;
};

/**
 * OpenAPI `EvidenceRequest.status` has draft/open/submitted/in_review/accepted/rejected/cancelled/superseded.
 * PROPOSED: the screens only need these four states, computed from the current submission.
 */
export type EvidenceRequestDisplayState = "not_submitted" | "submitted" | "completed" | "rejected";

/** PROPOSED. */
export type EvidenceRequestSubmission = {
  id: Id;
  submission_no: number;
  evidence_version_id: EvidenceVersionId;
  evidence_asset_id: EvidenceAssetId;
  evidence_title: string;
  version_no: number;
  submitted_by: ActorReference;
  submitted_at: Timestamp;
  review_status: EvidenceReviewStatus;
  review_comment: string | null;
};

/** OpenAPI `EvidenceRequest`, plus PROPOSED fields. */
export type EvidenceRequest = ResourceMeta & {
  id: EvidenceRequestId;
  instance_control_id: InstanceControlId;
  title: string;
  acceptance_criteria: string;
  requested_from_ids: Id[];
  due_at: Timestamp;
  recurrence?: Frequency;
  classification: Classification;
  status: "draft" | "open" | "submitted" | "in_review" | "accepted" | "rejected" | "cancelled" | "superseded";
  due_state?: "on_time" | "overdue";
  current_version_id: EvidenceVersionId | null;
  /** PROPOSED. */
  assignee?: ActorReference;
  /** PROPOSED. */
  target_period_start?: Timestamp | null;
  /** PROPOSED. */
  target_period_end?: Timestamp | null;
  /** PROPOSED. Computed by the server. */
  display_state?: EvidenceRequestDisplayState;
  /** PROPOSED. Oldest first; resubmissions keep earlier rows and their rejection reasons. */
  submissions?: EvidenceRequestSubmission[];
  /** PROPOSED. For the overdue summary on the Evidence page. */
  instance_control?: { id: InstanceControlId; control_key: string; title: string; instance_name: string };
};

export type EvidenceRequestPage = {
  data: EvidenceRequest[];
  page: PageMeta;
};

/** PROPOSED. Response of `GET /evidence/summary`. */
export type EvidenceSummary = {
  as_of: Timestamp;
  pending_review: number;
  expiring_within_7_days: number;
  overdue_requests: number;
  /** Waiting for evidence and not yet past due (due + overdue = all waiting requests). */
  due_requests: number;
  /** Assets with a usable version now (accepted, not expired). */
  approved_evidence: number;
};

/** PROPOSED. `POST /evidence/{evidenceId}/collection-jobs` and `GET /collection-jobs/{jobId}`. */
export type CollectionJob = {
  id: Id;
  evidence_asset_id: EvidenceAssetId;
  connector: EvidenceConnector;
  status: "queued" | "running" | "succeeded" | "failed";
  /** `permission_denied` must never be reported as "not configured". */
  failure_code: "permission_denied" | "source_unavailable" | "not_configured" | "storage_failed" | null;
  failure_detail: string | null;
  created_version_id: EvidenceVersionId | null;
  requested_at: Timestamp;
  finished_at: Timestamp | null;
};

/** PROPOSED. Audit bundle (DB `audit.audit_packages`). */
export type AuditPackageMissingReason =
  | "no_linked_evidence"
  | "no_accepted_version"
  | "accepted_after_as_of"
  | "expired_at_as_of"
  | "original_not_stored";

export type AuditPackageRow = {
  instance_control_id: InstanceControlId;
  control_key: string;
  control_title: string;
  result: "included" | "missing";
  evidence_asset_id: EvidenceAssetId | null;
  evidence_title: string | null;
  evidence_version_id: EvidenceVersionId | null;
  version_no: number | null;
  missing_reason: AuditPackageMissingReason | null;
  /** Kept for `original_not_stored` so auditors can still follow the link. */
  original_url: string | null;
};

export type AuditPackagePreview = {
  id: Id;
  instance: { id: InstanceId; name: string };
  as_of_at: Timestamp;
  time_zone: string;
  status: "draft" | "sealed";
  /** Distinct evidence versions: one file per version even if several controls use it. */
  included_version_count: number;
  missing_control_count: number;
  /** Earliest `as_of_at` the link and applicability history can reproduce. */
  reproducible_since: Timestamp;
  rows: AuditPackageRow[];
};
