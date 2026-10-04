// Live implementations of the evidence data functions: real HTTP calls to the Flask API.
// lib/api-evidence-service.ts dispatches here when NEXT_PUBLIC_EVIDENCE_API=live.
//
// Browser: same-origin `/api/v1/...` (nginx in AWS, the Vite proxy locally) with the login cookie.
// Server rendering: the API's internal address (GRC_API_ORIGIN), forwarding the page request's cookie,
// the same way lib/grc-api.ts does for the other screens.

import { ApiProblem } from "@/lib/api-problem";
import { allInstances, listAllInstanceControls } from "@/lib/api-instance-service";
import type {
  AuditPackagePreview,
  AuditPackageSummary,
  EvidenceAssetId,
  EvidenceConnectorSourceList,
  EvidenceDetail,
  EvidenceVersionDetail,
  EvidenceVersionId,
  EvidenceLibraryItem,
  EvidenceLibraryItemPage,
  EvidenceRequest,
  EvidenceRequestId,
  EvidenceRequestPage,
  EvidenceSummary,
  InstanceControlEvidenceLinkItem,
  InstanceControlId,
} from "@/lib/api-types";

/** Operations the server does not implement yet (Sprint 2). Fail clearly instead of guessing a body. */
export function notYetAvailable(feature: string): never {
  throw new ApiProblem(501, "NOT_IMPLEMENTED", `${feature} 기능은 아직 서버에 구현되지 않았습니다.`);
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const onServer = typeof window === "undefined";
  const origin = onServer ? (process.env.GRC_API_ORIGIN ?? (process.env.NODE_ENV === "production" ? "http://gapzero-api:8000" : "http://127.0.0.1:5000")) : "";
  const headers = new Headers(init.headers);
  if (onServer) {
    const { headers: requestHeaders } = await import("next/headers");
    const cookie = (await requestHeaders()).get("cookie");
    if (cookie) headers.set("cookie", cookie);
  }
  let response: Response;
  try {
    response = await fetch(`${origin}/api/v1${path}`, { ...init, headers, cache: "no-store", credentials: "same-origin", signal: init.signal ?? AbortSignal.timeout(60_000) });
  } catch {
    throw new ApiProblem(0, "API_UNREACHABLE", "API에 연결할 수 없습니다. 백엔드가 실행 중인지 확인하세요.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 501) throw new ApiProblem(501, "NOT_IMPLEMENTED", "아직 서버에 구현되지 않은 기능입니다.");
    if (response.status === 401) throw new ApiProblem(401, "AUTHENTICATION_REQUIRED", "로그인이 필요합니다. 페이지를 새로고침해 다시 로그인하세요.");
    throw new ApiProblem(response.status, body?.code ?? `HTTP_${response.status}`, body?.detail ?? `요청을 처리하지 못했습니다 (${response.status}).`);
  }
  return body as T;
}

function query(params: object): string {
  const entries = Object.entries(params).filter(([, value]) => value !== undefined && value !== null && value !== "");
  return entries.length ? `?${new URLSearchParams(entries.map(([key, value]) => [key, String(value)]))}` : "";
}

/** Follow `next_cursor` so callers that expect every row (e.g. a control's links) get them all. */
async function allRows<T>(path: string, params: object = {}): Promise<T[]> {
  const rows: T[] = [];
  let cursor: string | null = null;
  do {
    const page: { data: T[]; page: { next_cursor: string | null } } = await call(path + query({ ...params, limit: 100, cursor: cursor ?? undefined }));
    rows.push(...page.data);
    cursor = page.page.next_cursor;
  } while (cursor);
  return rows;
}

/** A file, a link (`original_url`, https only), or both. The server stores the file and keeps the link as a reference. */
function sourceForm(input: { file?: unknown; original_url?: string }): FormData {
  const form = new FormData();
  if (input.file instanceof Blob) form.set("file", input.file, input.file instanceof File ? input.file.name : "evidence");
  else if (!input.original_url) throw new ApiProblem(422, "FILE_REQUIRED", "업로드할 파일을 선택하거나 원본 URL을 입력하세요.");
  if (input.original_url) form.set("original_url", input.original_url);
  return form;
}

const jsonPost = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID() },
  body: JSON.stringify(body),
});

/** The screen has no "next page" control, so every row is loaded; otherwise the list stops at the server's default 50. */
export async function listEvidence(params: object): Promise<EvidenceLibraryItemPage> {
  const data = await allRows<EvidenceLibraryItem>("/evidence", params);
  return { data, page: { next_cursor: null, limit: data.length, total_estimate: data.length } };
}

export function listEvidenceConnectorSources(): Promise<EvidenceConnectorSourceList> {
  return call("/evidence/connector-sources");
}

export function getEvidenceSummary(): Promise<EvidenceSummary> {
  return call("/evidence/summary");
}

export async function getEvidence(evidenceId: EvidenceAssetId): Promise<EvidenceDetail | undefined> {
  try {
    return await call(`/evidence/${encodeURIComponent(evidenceId)}?include=versions,usages`);
  } catch (error) {
    if (error instanceof ApiProblem && error.status === 404) return undefined;
    throw error;
  }
}

export function listInstanceControlEvidenceLinks(instanceControlId: InstanceControlId): Promise<InstanceControlEvidenceLinkItem[]> {
  return allRows(`/instance-controls/${encodeURIComponent(instanceControlId)}/evidence-links`);
}

export async function listEvidenceRequests(params: { instance_control_id?: InstanceControlId; due_state?: "on_time" | "overdue" }): Promise<EvidenceRequestPage> {
  const data = await allRows<EvidenceRequest>("/evidence-requests", params);
  return { data, page: { next_cursor: null, limit: data.length } };
}

export type LiveUploadInput = {
  title: string;
  owner_instance_id?: string;
  reviewer?: { id: string } | null;
  additional_instance_control_ids?: string[];
  classification?: string;
  file?: unknown;
  original_url?: string;
  instance_control_id?: InstanceControlId;
  evidence_request_id?: EvidenceRequestId;
  expires_at?: string | null;
  coverage_start?: string | null;
  coverage_end?: string | null;
};

/** `POST /evidence-upload` (multipart). The server re-checks the file and stores it in S3 before recording it. */
export function uploadEvidence(input: LiveUploadInput): Promise<EvidenceLibraryItem> {
  const form = sourceForm(input);
  form.set("title", input.title.trim());
  if (input.instance_control_id) form.set("instance_control_id", input.instance_control_id);  // none: library-only, reviewer required
  form.set("classification", input.classification ?? "internal");
  for (const key of ["evidence_request_id", "owner_instance_id", "expires_at", "coverage_start", "coverage_end"] as const) {
    if (input[key]) form.set(key, input[key]!);
  }
  if (input.reviewer?.id) form.set("reviewer_id", input.reviewer.id);
  for (const controlId of input.additional_instance_control_ids ?? []) {
    if (controlId !== input.instance_control_id) form.append("additional_instance_control_ids", controlId);
  }
  // No Content-Type header: the browser adds the multipart boundary itself.
  return call("/evidence-upload", { method: "POST", headers: { "Idempotency-Key": crypto.randomUUID() }, body: form, signal: AbortSignal.timeout(120_000) });
}

/** `POST /instance-controls/{instanceControlId}/evidence-links`: reuse an asset without uploading it again. */
export async function linkEvidence(instanceControlId: InstanceControlId, evidenceId: EvidenceAssetId): Promise<void> {
  await call(`/instance-controls/${encodeURIComponent(instanceControlId)}/evidence-links`, jsonPost({ evidence_asset_id: evidenceId }));
}

/** `POST /evidence-links/{linkId}/unlink`: the link row is kept with its end time for past audits. */
/** `POST /evidence/{evidenceId}/versions` — the next version; it waits for review before it becomes usable. */
export async function createEvidenceVersion(
  evidenceId: EvidenceAssetId,
  input: { file?: unknown; original_url?: string; expires_at?: string | null; coverage_start?: string | null; coverage_end?: string | null },
): Promise<EvidenceVersionDetail> {
  const form = sourceForm(input);
  for (const key of ["expires_at", "coverage_start", "coverage_end"] as const) {
    if (input[key]) form.set(key, input[key]!);
  }
  return call(`/evidence/${evidenceId}/versions`, { method: "POST", headers: { "Idempotency-Key": crypto.randomUUID() }, body: form, signal: AbortSignal.timeout(120_000) });
}

/** `GET /evidence-versions/{versionId}/download` — presigned URL valid for five minutes. */
/** `POST /audit-packages` — fixes the selection at `as_of_at`; the later ZIP contains exactly these versions. */
export function createAuditPackage(instanceId: string, asOfAt: string): Promise<AuditPackagePreview> {
  return call("/audit-packages", jsonPost({ instance_id: instanceId, as_of_at: asOfAt }));
}

/** `GET /audit-packages` — earlier bundles, newest first. */
export async function listAuditPackages(instanceId?: string): Promise<AuditPackageSummary[]> {
  return (await call<{ data: AuditPackageSummary[] }>(`/audit-packages${query({ instance_id: instanceId })}`)).data;
}

/** `GET /audit-packages/{packageId}` — the selection that was fixed when the bundle was made. */
export function getAuditPackage(packageId: string): Promise<AuditPackagePreview> {
  return call(`/audit-packages/${encodeURIComponent(packageId)}`);
}

/** `POST /evidence/{evidenceId}/archive` — out of the library; history is kept. */
export async function archiveEvidence(evidenceId: string): Promise<void> {
  await call(`/evidence/${encodeURIComponent(evidenceId)}/archive`, jsonPost({}));
}

/** `POST /evidence-requests/{requestId}/cancel` — only while it waits for a submission. */
export async function cancelEvidenceRequest(requestId: string): Promise<void> {
  await call(`/evidence-requests/${encodeURIComponent(requestId)}/cancel`, jsonPost({}));
}

/** `POST /evidence-versions/{versionId}/reviewer` — hand an unreviewed version to someone else. */
export function setEvidenceVersionReviewer(versionId: string, reviewerId: string): Promise<EvidenceVersionDetail> {
  return call(`/evidence-versions/${encodeURIComponent(versionId)}/reviewer`, jsonPost({ reviewer_id: reviewerId }));
}

/** `POST /audit-packages/{packageId}/exports` — short-lived link to the ZIP. */
export function exportAuditPackage(packageId: string): Promise<{ url: string; expires_at: string; file_name: string }> {
  return call(`/audit-packages/${encodeURIComponent(packageId)}/exports`, { method: "POST", headers: { "Idempotency-Key": crypto.randomUUID() }, signal: AbortSignal.timeout(120_000) });
}

export async function getEvidenceDownload(versionId: EvidenceVersionId): Promise<{ url: string; expires_at: string; file_name: string }> {
  return call(`/evidence-versions/${versionId}/download`);
}

export async function unlinkEvidence(linkId: string): Promise<void> {
  await call(`/evidence-links/${encodeURIComponent(linkId)}/unlink`, { method: "POST" });
}

/** Controls for the pickers, from the Instance APIs (refreshed for current assignments). */
export function listLinkableControls() {
  return (async () => {
    const scopes = await allInstances();
    const registers = await Promise.all(scopes.map((scope) => listAllInstanceControls(scope.id).then((register) => ({ scope, rows: register.data }))));
    return registers.flatMap(({ scope, rows }) => rows.map((row) => ({
      id: row.instance_control_id,
      instance_id: scope.id,
      instance_name: scope.name,
      control_key: row.common_control.control_key,
      title: row.common_control.title,
      owner_name: row.owner?.display_name ?? "",
      can_execute: row.permissions?.can_execute === true,
    })));
  })();
}

export function reviewEvidenceVersion(versionId: EvidenceVersionId, input: { decision: "accepted" | "rejected" | "needs_information"; comment?: string }): Promise<EvidenceVersionDetail> {
  return call(`/evidence-versions/${encodeURIComponent(versionId)}/reviews`, jsonPost(input));
}

export function createEvidenceRequest(input: {
  instance_control_id: InstanceControlId; title: string; acceptance_criteria: string; assignee: { id: string };
  due_at: string; target_period_start?: string | null; target_period_end?: string | null;
}): Promise<EvidenceRequest> {
  return call("/evidence-requests", jsonPost({
    instance_control_id: input.instance_control_id,
    title: input.title.trim(),
    acceptance_criteria: input.acceptance_criteria.trim(),
    requested_from_ids: [input.assignee.id],
    due_at: input.due_at,
    classification: "internal",
    target_period_start: input.target_period_start ?? undefined,
    target_period_end: input.target_period_end ?? undefined,
  }));
}

/**
 * First submission of a new file: `POST /evidence-upload` with `evidence_request_id` records the
 * submission in the same transaction. Resubmission and "submit an existing asset" need Sprint 2 APIs.
 */
export async function submitEvidenceRequest(
  requestId: EvidenceRequestId,
  input: { mode: "new"; title?: string; file?: unknown; original_url?: string; expires_at?: string | null } | { mode: "existing"; evidence_asset_id: string },
): Promise<EvidenceRequest> {
  if (input.mode === "existing") {
    return call(`/evidence-requests/${requestId}/submissions`, jsonPost({ evidence_asset_id: input.evidence_asset_id }));
  }
  // First submission and resubmission after a rejection use the same call; the server keeps earlier submissions.
  const form = sourceForm(input);
  if (input.title?.trim()) form.set("title", input.title.trim());
  if (input.expires_at) form.set("expires_at", input.expires_at);
  return call(`/evidence-requests/${requestId}/submissions`, { method: "POST", headers: { "Idempotency-Key": crypto.randomUUID() }, body: form, signal: AbortSignal.timeout(120_000) });
}
