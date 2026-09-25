// Types for GapZer0 GRC API v1 responses.
// Source of truth: docs/gapzero-openapi-v1.yaml (components.schemas).
// Keep field names in snake_case to match the wire format exactly.

/** Twelve-digit numeric ID kept as a string. Pattern `^[1-9][0-9]{11}$`. */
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
