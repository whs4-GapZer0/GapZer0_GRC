import type {
  IdentityJoinPolicy,
  IdentityJoinPolicyVersionReceipt,
  IdentityJoinWorkspace,
  InstanceControlId,
  InstanceControlVerification,
  LiveVerificationSnapshotReceipt,
  ManualVerificationResultReceipt,
  ManualVerificationResultRequest,
} from "@/lib/api-types";
import { ApiProblem } from "@/lib/api-problem";

export type Page<T> = { data: T[]; page: { next_cursor: string | null; limit: number; total_estimate?: number } };
export type ControlIdentity = {
  id: string; instance_id: string; common_control_id: string; owner_id: string;
  frequency: string;
  instance: { id: string; name: string; type: string };
  common_control: { id: string; control_key: string; title: string; domain: string };
};
export type VerificationAlert = {
  id: string; instance_control_id: string; title: string; finding_summary: string;
  source_reference: string; detected_at: string; resolution_state: "open" | "resolved"; resolution_id: string | null;
};
export type IssueRecord = {
  permissions?: { can_read: boolean; can_execute: boolean; assignee_id: string | null };
  id: string; instance_control_id: string; alert_id: string | null; title: string; description: string;
  owner_id: string; owner: { id: string; display_name: string }; due_at: string | null;
  status: string; workstream: string; created_at: string;
  /** Sent back as If-Match (`"<record_version>"`, the ETag form) on conditional writes. */
  record_version: number;
  closed_at: string | null;
  instance_control: {
    id: string; name: string; instance_name: string;
    common_control: { id: string; control_key: string; title: string; domain: string };
  };
  /** Same rule as POST /issues/{issueId}/closure; it does not consider who is asking. */
  closure_eligibility: { can_close: boolean; passing_retest_id: string | null; blockers: string[] };
};
export type RetestRecord = {
  id: string; issue_id: string; test_definition_id: string;
  outcome: "passed" | "failed" | "inconclusive";
  executed_at: string; executed_by: string; conclusion: string;
  evidence_version_ids: string[];
  created_at: string; created_by: string; updated_at: string; updated_by: string; record_version: number;
};
export type RetestContext = {
  permissions: { can_read: boolean; can_execute: boolean; assignee_id: string | null };
  issue_id: string;
  control: { id: string; control_key: string; title: string; instance: { id: string; name: string } };
  test_template: { id: string; title: string; revision_no: number; method: string; pass_criteria: string; collection_mode: "manual_upload" | "automated_collection" | "hybrid_collection" } | null;
  evidence_versions: Array<{
    id: string; evidence_asset_id: string; title: string; version_no: number;
    submitted_at: string; validity_status: "no_expiry" | "valid" | "expiring";
  }>;
  /** hybrid_collection only: which half of the open retest already passed. */
  hybrid_progress?: { manual_passed: boolean; automated_passed: boolean } | null;
  /** The retest re-runs this control's existing live verification instead of a hand-recorded result. */
  live_verification?: boolean;
};
/** 202 response of createRetest for hybrid_collection: one passed half, awaiting the other. */
export type RetestComponent = {
  id: string; issue_id: string; test_definition_id: string;
  component: "manual" | "automated"; outcome: "passed" | "failed" | "inconclusive";
  executed_at: string; executed_by: string; conclusion: string;
  evidence_version_ids: string[]; awaiting: "manual" | "automated";
};
/**
 * POST /issues/{issueId}/status-transitions. On a move to pending_retest, `retest` is what
 * re-running the control's existing verification produced; null when the control has no
 * live collector and its retest is recorded by hand.
 */
export type IssueTransitionResult = IssueRecord & { retest?: RetestRecord | RetestComponent | null };
export type AutomatedRetestRequest = {
  id: string; issue_id: string; test_definition_id: string; test_definition_title: string;
  status: "pending_automation" | "dispatched" | "failed" | "completed" | "cancelled";
  requested_at: string; requested_by: string;
};
export type ExceptionRecord = {
  id: string; issue_id: string | null; instance_control_id: string; exception_type: string;
  risk_rationale: string; compensating_controls: string; status: string;
  expiry_at: string | null; review_at: string | null; expiry_state: string;
  instance_control: { id: string; name: string; instance_name: string };
};
export type TimelineEvent = {
  source?: "workflow" | "business"; subject_name?: string | null; href?: string | null;
  transition?: { from: string; to: string } | null;
  id: string; type: string; subject_type: string; subject_id: string; occurred_at: string;
  summary: string; actor: { id: string; display_name: string } | null;
};

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const origin = typeof window === "undefined" ? (process.env.GRC_API_ORIGIN ?? (process.env.NODE_ENV === "production" ? "http://gapzero-api:8000" : "http://127.0.0.1:5000")) : "";
  const headers = new Headers(init.headers);
  if (typeof window === "undefined") {
    const { headers: requestHeaders } = await import("next/headers");
    const incoming = await requestHeaders();
    if (incoming.get("cookie")) headers.set("cookie", incoming.get("cookie")!);
  }
  let response: Response;
  try {
    response = await fetch(origin + "/api/v1" + path, {
      ...init,
      headers,
      // Live verification, evidence, and control requests keep the default
      // no-store behavior.  The Instance directory opts into its own short,
      // browser-private cache explicitly below.
      cache: init.cache ?? "no-store",
      signal: init.signal ?? AbortSignal.timeout(15000),
    });
  } catch {
    throw new Error("API에 연결할 수 없습니다. 백엔드가 실행 중인지 확인하세요.");
  }
  const body = await response.json().catch(() => null);
  // ApiProblem extends Error with the same message, so callers that only read
  // `.message` are unchanged; callers that need the HTTP status can read it.
  if (!response.ok) throw new ApiProblem(response.status, body?.code ?? "", body?.detail ?? "API 요청 실패 (" + response.status + ")", body?.details);
  return body as T;
}
export async function allPages<T>(path: string, signal?: AbortSignal, init: RequestInit = {}): Promise<T[]> {
  const data: T[] = [];
  let cursor: string | null = null;
  const seen = new Set<string>();
  do {
    const suffix: string = cursor ? "&cursor=" + encodeURIComponent(cursor) : "";
    const result: Page<T> = await api<Page<T>>(
      path + (path.includes("?") ? "&" : "?") + "limit=100" + suffix,
      { ...init, signal: init.signal ?? signal },
    );
    data.push(...result.data);
    cursor = result.page.next_cursor;
    if (cursor && seen.has(cursor)) throw new Error("API가 중복 페이지 커서를 반환했습니다.");
    if (cursor) seen.add(cursor);
  } while (cursor);
  return data;
}
/** JSON POST with an Idempotency-Key; `headers` adds request-specific ones such as If-Match. */
export function post<T>(path: string, body: unknown, key: string, headers: Record<string, string> = {}) {
  return api<T>(path, { method: "POST", headers: { ...headers, "Content-Type": "application/json", "Idempotency-Key": key }, body: JSON.stringify(body) });
}

// A retest re-runs the control's live verification, which contacts its
// providers; allow up to the server's own request timeout (120s).
const LIVE_RETEST_TIMEOUT_MS = 110_000;

/** Moving to pending_retest also re-runs the control's existing verification when it has a live collector. */
export function transitionIssueStatus(
  issueId: string,
  body: { to_status: "in_progress" | "pending_retest"; note?: string },
  idempotencyKey: string,
) {
  return api<IssueTransitionResult>(`/issues/${encodeURIComponent(issueId)}/status-transitions`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Idempotency-Key": idempotencyKey },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(LIVE_RETEST_TIMEOUT_MS),
  });
}

/** Re-run the existing verification for an Issue that is already pending_retest. */
export function runLiveRetest(issueId: string, idempotencyKey: string) {
  return api<RetestRecord | RetestComponent>(`/issues/${encodeURIComponent(issueId)}/verification-retests`, {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    signal: AbortSignal.timeout(LIVE_RETEST_TIMEOUT_MS),
  });
}

export function getInstanceControlVerification(instanceControlId: InstanceControlId, signal?: AbortSignal) {
  return api<InstanceControlVerification>(`/instance-controls/${encodeURIComponent(instanceControlId)}/verification`, { signal });
}

export function materializeLiveVerificationSnapshot(instanceControlId: InstanceControlId, idempotencyKey: string) {
  return api<LiveVerificationSnapshotReceipt>(
    `/instance-controls/${encodeURIComponent(instanceControlId)}/verification-snapshots`,
    { method: "POST", headers: { "Idempotency-Key": idempotencyKey } },
  );
}

/** Live, read-only IAM-C-01 account comparison; providers are read on each call. */
export function getIdentityJoinWorkspace(instanceControlId: InstanceControlId, signal?: AbortSignal) {
  return api<IdentityJoinWorkspace>(`/instance-controls/${encodeURIComponent(instanceControlId)}/identity-join`, {
    signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(60_000)]) : AbortSignal.timeout(60_000),
  });
}

export function saveIdentityJoinPolicy(
  instanceControlId: InstanceControlId,
  body: { base_version: number; policy: IdentityJoinPolicy },
  idempotencyKey: string,
) {
  return post<IdentityJoinPolicyVersionReceipt>(
    `/instance-controls/${encodeURIComponent(instanceControlId)}/identity-join-policy-versions`,
    body,
    idempotencyKey,
  );
}

export function recordManualVerificationResult(
  instanceControlId: InstanceControlId,
  body: ManualVerificationResultRequest,
  idempotencyKey: string,
) {
  return post<ManualVerificationResultReceipt>(
    `/instance-controls/${encodeURIComponent(instanceControlId)}/manual-verification-results`,
    body,
    idempotencyKey,
  );
}

/** Multipart uploads retain the same authenticated API boundary as JSON writes. */
export function postForm<T>(path: string, body: FormData, key: string) {
  return api<T>(path, { method: "POST", headers: { "Idempotency-Key": key }, body, signal: AbortSignal.timeout(120_000) });
}

