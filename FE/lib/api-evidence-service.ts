// Data access for the Evidence screens.
// Each function mirrors one HTTP operation (see the comment above it). Two modes:
// - mock (default): in-memory rows from lib/evidence-mock-data.ts. Business rules the server
//   enforces (self-review, rejection reason, duplicate links, storage checks) are reproduced
//   here so the UI handles the same errors.
// - live (`NEXT_PUBLIC_EVIDENCE_API=live` at build/dev time): real calls in lib/api-evidence-live.ts.
//   Operations the server does not have yet fail with a clear 501 notice instead of fake data.

import type {
  ActorReference,
  Classification,
  AuditPackageMissingReason,
  AuditPackagePreview,
  AuditPackageSummary,
  AuditPackageRow,
  CollectionJob,
  EvidenceAssetId,
  EvidenceConnectorSourceList,
  EvidenceDetail,
  EvidenceLibraryItem,
  EvidenceLibraryItemPage,
  EvidenceLinkId,
  EvidenceRequest,
  EvidenceRequestDisplayState,
  EvidenceRequestId,
  EvidenceRequestPage,
  EvidenceReviewStatus,
  EvidenceSourceType,
  EvidenceSummary,
  EvidenceUsage,
  EvidenceValidityStatus,
  EvidenceVersionDetail,
  EvidenceVersionId,
  EvidenceVersionSummary,
  Id,
  InstanceControlEvidenceLinkItem,
  InstanceControlId,
  InstanceId,
  Timestamp,
} from "@/lib/api-types";
import {
  CURRENT_USER,
  MOCK_NOW,
  ORGANIZATION_TIME_ZONE,
  applicableControls,
  evidenceActors,
  findMockControl,
  instanceControlIdFor,
  mockConnectorSources,
  seedAssets,
  seedCollectionJobs,
  seedLinks,
  seedRequests,
  seedSubmissions,
  seedVersions,
  type AssetRow,
  type CollectionJobRow,
  type LinkRow,
  type RequestRow,
  type SubmissionRow,
  type VersionRow,
} from "@/lib/evidence-mock-data";
import { commonControls, findInstance, instances as mockInstances } from "@/lib/grc-mock-data";
import * as live from "@/lib/api-evidence-live";
import { ApiProblem } from "@/lib/api-problem";

export { ApiProblem };
export const API_BASE_URL = "/api/v1";
export const EVIDENCE_API_MODE: "mock" | "live" = process.env.NEXT_PUBLIC_EVIDENCE_API === "live" ? "live" : "mock";
const LIVE = EVIDENCE_API_MODE === "live";

const EXPIRING_WINDOW_DAYS = 7;
const DAY_MS = 86_400_000;

const clone = <T,>(value: T): T => structuredClone(value);

// In-memory tables. Mutations persist for the lifetime of the browser tab.
const db = {
  assets: clone(seedAssets),
  versions: clone(seedVersions),
  links: clone(seedLinks),
  requests: clone(seedRequests),
  submissions: clone(seedSubmissions),
  jobs: clone(seedCollectionJobs),
};

let sequence = 100;
function nextId(prefix: string): Id {
  sequence += 1;
  return `${prefix}0001${String(sequence).padStart(6, "0")}`;
}

// Demo clock: starts at MOCK_NOW and moves one minute per write so new rows sort after seeds.
let clock = Date.parse(MOCK_NOW);
function now(): Timestamp {
  return new Date(clock).toISOString();
}
function nowIso(): Timestamp {
  clock += 60_000;
  return now();
}

const meta = (id: Id, createdAt: Timestamp, createdBy: ActorReference) => ({
  id,
  created_at: createdAt,
  created_by: createdBy.id,
  updated_at: createdAt,
  updated_by: createdBy.id,
  record_version: 1,
});

// --- derived state (DB views evidence.v_usable_versions / v_asset_current_status) ---

function validityAt(version: VersionRow, at: Timestamp): EvidenceValidityStatus {
  if (!version.expires_at) return "no_expiry";
  const remaining = Date.parse(version.expires_at) - Date.parse(at);
  if (remaining <= 0) return "expired";
  return remaining <= EXPIRING_WINDOW_DAYS * DAY_MS ? "expiring" : "valid";
}

function isUsableAt(version: VersionRow, at: Timestamp): boolean {
  return version.content_status === "available"
    && version.review_status === "accepted"
    && version.reviewed_at !== null
    && Date.parse(version.reviewed_at) <= Date.parse(at)
    && validityAt(version, at) !== "expired";
}

function versionsOf(assetId: EvidenceAssetId): VersionRow[] {
  return db.versions.filter((version) => version.evidence_asset_id === assetId).sort((a, b) => b.version_no - a.version_no);
}

function latestVersion(assetId: EvidenceAssetId) {
  return versionsOf(assetId)[0] ?? null;
}

function usableVersion(assetId: EvidenceAssetId, at: Timestamp = now()) {
  return versionsOf(assetId).find((version) => isUsableAt(version, at)) ?? null;
}

function activeLinks(filter: (link: LinkRow) => boolean, at: Timestamp = now()) {
  return db.links.filter((link) => filter(link)
    && Date.parse(link.linked_at) <= Date.parse(at)
    && (link.unlinked_at === null || Date.parse(link.unlinked_at) > Date.parse(at)));
}

function toSummary(version: VersionRow | null): EvidenceVersionSummary | null {
  if (!version) return null;
  return {
    id: version.id,
    version_no: version.version_no,
    review_status: version.review_status,
    validity_status: validityAt(version, now()),
    expires_at: version.expires_at,
    submitted_at: version.submitted_at,
    submitted_by: version.submitted_by,
  };
}

function toVersionDetail(version: VersionRow): EvidenceVersionDetail {
  const asset = db.assets.find((row) => row.id === version.evidence_asset_id)!;
  return {
    ...toSummary(version)!,
    evidence_asset_id: version.evidence_asset_id,
    source_type: version.source_type,
    connector: version.connector,
    file_name: version.file_name,
    size_bytes: version.size_bytes,
    digest: version.sha256,
    content_status: version.content_status,
    storage_state: version.storage_reference ? "stored" : "not_stored",
    original_url: version.original_url,
    source_generated_at: version.source_generated_at,
    collected_at: version.collected_at,
    coverage: version.coverage_start || version.coverage_end ? { instance_id: asset.owner_instance_id, start: version.coverage_start, end: version.coverage_end } : null,
    reviewer: version.reviewer,
    reviewed_by: version.reviewed_by,
    reviewed_at: version.reviewed_at,
    review_comment: version.review_comment,
  };
}

function toLibraryItem(asset: AssetRow): EvidenceLibraryItem {
  const latest = latestVersion(asset.id);
  const usable = usableVersion(asset.id);
  const instance = findInstance(asset.owner_instance_id);
  return {
    ...meta(asset.id, asset.created_at, asset.created_by),
    asset_key: asset.asset_key ?? `EVD-${asset.id.slice(-3)}`,
    title: asset.title,
    media_type: asset.media_type,
    source_type: asset.source_type,
    owner_id: asset.created_by.id,
    classification: asset.classification,
    retention_policy_id: "240001000001",
    status: "active",
    latest_version_id: latest?.id ?? null,
    usable_version_id: usable?.id ?? null,
    active_usage_count: activeLinks((link) => link.evidence_asset_id === asset.id).length,
    owner_instance: { id: instance.id, name: instance.name },
    connector: asset.connector,
    default_reviewer: asset.default_reviewer,
    latest_version: toSummary(latest),
    usable_version: toSummary(usable),
  };
}

function toUsage(link: LinkRow): EvidenceUsage {
  const control = findMockControl(link.instance_control_id);
  return {
    evidence_link_id: link.id,
    instance_control_id: link.instance_control_id,
    instance: { id: control?.instance_id ?? "", name: control?.instance_name ?? "알 수 없는 범위" },
    common_control: { control_key: control?.control_key ?? "", title: control?.title ?? "" },
    link_mode: link.link_mode,
    linked_at: link.linked_at,
  };
}

function requestDisplayState(request: RequestRow): EvidenceRequestDisplayState {
  const current = currentSubmission(request.id);
  if (!current) return "not_submitted";
  const version = db.versions.find((row) => row.id === current.evidence_version_id);
  if (version?.review_status === "accepted") return "completed";
  if (version?.review_status === "rejected") return "rejected";
  return "submitted";
}

function currentSubmission(requestId: EvidenceRequestId): SubmissionRow | undefined {
  return db.submissions.filter((row) => row.request_id === requestId).sort((a, b) => b.submission_no - a.submission_no)[0];
}

function isOverdue(request: RequestRow): boolean {
  const state = requestDisplayState(request);
  return (state === "not_submitted" || state === "rejected") && Date.parse(request.due_at) < clock;
}

const legacyStatus: Record<EvidenceRequestDisplayState, EvidenceRequest["status"]> = {
  not_submitted: "open",
  submitted: "in_review",
  completed: "accepted",
  rejected: "rejected",
};

function toRequest(request: RequestRow): EvidenceRequest {
  const control = findMockControl(request.instance_control_id);
  const current = currentSubmission(request.id);
  const displayState = requestDisplayState(request);
  return {
    ...meta(request.id, request.created_at, request.requested_by),
    instance_control_id: request.instance_control_id,
    title: request.title,
    acceptance_criteria: request.description,
    requested_from_ids: [request.assignee.id],
    due_at: request.due_at,
    classification: "internal",
    status: legacyStatus[displayState],
    due_state: isOverdue(request) ? "overdue" : "on_time",
    current_version_id: current?.evidence_version_id ?? null,
    assignee: request.assignee,
    target_period_start: request.target_period_start,
    target_period_end: request.target_period_end,
    display_state: displayState,
    submissions: db.submissions
      .filter((row) => row.request_id === request.id)
      .sort((a, b) => a.submission_no - b.submission_no)
      .map((row) => {
        const version = db.versions.find((item) => item.id === row.evidence_version_id)!;
        return {
          id: row.id,
          submission_no: row.submission_no,
          evidence_version_id: row.evidence_version_id,
          evidence_asset_id: version.evidence_asset_id,
          evidence_title: db.assets.find((asset) => asset.id === version.evidence_asset_id)?.title ?? "",
          version_no: version.version_no,
          submitted_by: row.submitted_by,
          submitted_at: row.submitted_at,
          review_status: version.review_status,
          review_comment: version.review_comment,
        };
      }),
    instance_control: control ? { id: control.id, control_key: control.control_key, title: control.title, instance_name: control.instance_name } : undefined,
  };
}

// --- read operations ----------------------------------------------------------

export type ListEvidenceParams = {
  cursor?: string;
  limit?: number;
  q?: string;
  instance_id?: InstanceId;
  review_status?: EvidenceReviewStatus | "no_version";
  validity_status?: EvidenceValidityStatus | "no_usable_version";
  /** PROPOSED filter. */
  source_type?: EvidenceSourceType;
};

function matchesValidity(item: EvidenceLibraryItem, filter: EvidenceValidityStatus | "no_usable_version"): boolean {
  if (filter === "no_usable_version") return item.usable_version === null;
  // "expired": nothing usable because the accepted versions lapsed (computed, never stored).
  if (filter === "expired") return item.usable_version === null && versionsOf(item.id).some((version) => version.review_status === "accepted" && validityAt(version, now()) === "expired");
  return item.usable_version?.validity_status === filter;
}

/** `GET /evidence` — only assets in Instances the caller may read. */
export async function listEvidence(params: ListEvidenceParams = {}): Promise<EvidenceLibraryItemPage> {
  if (LIVE) return live.listEvidence(params);
  const query = params.q?.trim().toLocaleLowerCase();
  const data = db.assets
    .map(toLibraryItem)
    .filter((item) =>
      (!params.instance_id || item.owner_instance?.id === params.instance_id
        || activeLinks((link) => link.evidence_asset_id === item.id).some((link) => findMockControl(link.instance_control_id)?.instance_id === params.instance_id))
      && (!params.source_type || item.source_type === params.source_type)
      && (!query || item.title.toLocaleLowerCase().includes(query) || item.asset_key.toLocaleLowerCase().includes(query))
      && (!params.review_status || (params.review_status === "no_version" ? item.latest_version === null : item.latest_version?.review_status === params.review_status))
      && (!params.validity_status || matchesValidity(item, params.validity_status)),
    )
    .sort((a, b) => Date.parse(b.latest_version?.submitted_at ?? b.created_at) - Date.parse(a.latest_version?.submitted_at ?? a.created_at));
  return { data: clone(data), page: { next_cursor: null, limit: params.limit ?? 50, total_estimate: data.length } };
}

/** `GET /evidence/connector-sources` — connectors behind each control's latest Test & Review snapshot. */
export async function listEvidenceConnectorSources(): Promise<EvidenceConnectorSourceList> {
  if (LIVE) return live.listEvidenceConnectorSources();
  return { as_of: now(), data: clone(mockConnectorSources) };
}

/** PROPOSED `GET /evidence/summary` — counts for the three top cards. */
export async function getEvidenceSummary(): Promise<EvidenceSummary> {
  if (LIVE) return live.getEvidenceSummary();
  const items = db.assets.map(toLibraryItem);
  return {
    as_of: now(),
    pending_review: items.filter((item) => item.latest_version?.review_status === "pending_review").length,
    expiring_within_7_days: items.filter((item) => item.usable_version?.validity_status === "expiring").length,
    overdue_requests: db.requests.filter(isOverdue).length,
    due_requests: db.requests.filter((request) => ["not_submitted", "rejected"].includes(requestDisplayState(request)) && !isOverdue(request)).length,
    approved_evidence: items.filter((item) => item.usable_version).length,
  };
}

/** `GET /evidence/{evidenceId}` — PROPOSED to include `versions` and `usages` for the side panel. */
export async function getEvidence(evidenceId: EvidenceAssetId): Promise<EvidenceDetail | undefined> {
  if (LIVE) return live.getEvidence(evidenceId);
  const asset = db.assets.find((row) => row.id === evidenceId);
  if (!asset) return undefined;
  return clone({
    ...toLibraryItem(asset),
    versions: versionsOf(asset.id).map(toVersionDetail),
    usages: activeLinks((link) => link.evidence_asset_id === asset.id).map(toUsage),
  });
}

/** `GET /instance-controls/{instanceControlId}/evidence-links` */
export async function listInstanceControlEvidenceLinks(instanceControlId: InstanceControlId): Promise<InstanceControlEvidenceLinkItem[]> {
  if (LIVE) return live.listInstanceControlEvidenceLinks(instanceControlId);
  const links = activeLinks((link) => link.instance_control_id === instanceControlId);
  return clone(links.map((link) => {
    const asset = db.assets.find((row) => row.id === link.evidence_asset_id)!;
    const item = toLibraryItem(asset);
    const usable = usableVersion(asset.id);
    const { latest_version, usable_version, ...evidenceAsset } = item;
    return {
      evidence_link: {
        ...meta(link.id, link.linked_at, link.linked_by),
        instance_control_id: link.instance_control_id,
        evidence_asset_id: link.evidence_asset_id,
        link_mode: link.link_mode,
        evidence_version_id: link.snapshot_version_id,
        resolved_usable_version_id: usable?.id ?? null,
        purpose: "primary",
        status: "active",
        linked_by: link.linked_by,
        linked_at: link.linked_at,
        unlinked_at: link.unlinked_at,
      },
      evidence_asset: evidenceAsset,
      latest_version,
      usable_version,
    } satisfies InstanceControlEvidenceLinkItem;
  }));
}

export type ListEvidenceRequestsParams = {
  instance_control_id?: InstanceControlId;
  due_state?: "on_time" | "overdue";
};

/** `GET /evidence-requests` */
export async function listEvidenceRequests(params: ListEvidenceRequestsParams = {}): Promise<EvidenceRequestPage> {
  if (LIVE) return live.listEvidenceRequests(params);
  const data = db.requests
    .filter((request) => (!params.instance_control_id || request.instance_control_id === params.instance_control_id)
      && (!params.due_state || (params.due_state === "overdue") === isOverdue(request)))
    .sort((a, b) => Date.parse(a.due_at) - Date.parse(b.due_at))
    .map(toRequest);
  return { data: clone(data), page: { next_cursor: null, limit: 50, total_estimate: data.length } };
}

/** `GET /evidence/{evidenceId}/collection-jobs` — newest first; the panel asks for `limit: 1`. */
export async function listCollectionJobs(evidenceId: EvidenceAssetId, params: { limit?: number } = {}): Promise<{ data: CollectionJob[]; page: { next_cursor: string | null; limit: number } }> {
  if (LIVE) return { data: [], page: { next_cursor: null, limit: params.limit ?? 50 } }; // automatic collection is Sprint 2
  const data = db.jobs.filter((row) => row.evidence_asset_id === evidenceId).sort((a, b) => Date.parse(b.requested_at) - Date.parse(a.requested_at)).slice(0, params.limit ?? 50);
  return { data: clone(data), page: { next_cursor: null, limit: params.limit ?? 50 } };
}

// --- write operations ---------------------------------------------------------

export type NewFile = { name: string; size: number; type: string };

const ALLOWED_EXTENSIONS = ["pdf", "xlsx", "xls", "csv", "docx", "json", "png", "jpg", "zip", "txt"];
const MAX_UPLOAD_BYTES = 50 * 1024 * 1024;

/** Mirrors the server-side checks run on EC2 before the object is written to S3. */
function checkFile(file: NewFile) {
  const extension = file.name.split(".").pop()?.toLowerCase() ?? "";
  if (!ALLOWED_EXTENSIONS.includes(extension)) throw new ApiProblem(422, "UNSUPPORTED_FILE_TYPE", `허용하지 않는 파일 형식입니다 (.${extension}).`);
  if (file.size > MAX_UPLOAD_BYTES) throw new ApiProblem(413, "FILE_TOO_LARGE", "파일은 50MB 이하만 업로드할 수 있습니다.");
  if (file.size === 0) throw new ApiProblem(422, "EMPTY_FILE", "빈 파일은 업로드할 수 없습니다.");
}

type VersionInput = {
  file?: NewFile;
  original_url?: string;
  expires_at?: Timestamp | null;
  coverage_start?: Timestamp | null;
  coverage_end?: Timestamp | null;
  reviewer?: ActorReference | null;
};

function insertVersion(asset: AssetRow, input: VersionInput): VersionRow {
  if (!input.file && !input.original_url) throw new ApiProblem(422, "FILE_OR_URL_REQUIRED", "파일을 첨부하거나 원본 URL을 입력하세요.");
  if (input.file) checkFile(input.file);
  const id = nextId("12");
  const versionNo = (latestVersion(asset.id)?.version_no ?? 0) + 1;
  const submittedAt = nowIso();
  const row: VersionRow = {
    id,
    evidence_asset_id: asset.id,
    version_no: versionNo,
    source_type: input.original_url ? "link" : "manual_upload",
    connector: null,
    storage_reference: input.file ? `evidence/0001/${asset.id}/${id}/${crypto.randomUUID()}` : null,
    original_url: input.original_url ?? null,
    file_name: input.file?.name ?? null,
    size_bytes: input.file?.size ?? null,
    sha256: input.file ? `sha256:${Array.from({ length: 64 }, (_, index) => "0123456789abcdef"[(index * 7 + versionNo) % 16]).join("")}` : null,
    content_status: "available",
    submitted_by: CURRENT_USER,
    submitted_at: submittedAt,
    source_generated_at: null,
    collected_at: null,
    collection_job_id: null,
    coverage_start: input.coverage_start ?? null,
    coverage_end: input.coverage_end ?? null,
    expires_at: input.expires_at ?? null,
    reviewer: input.reviewer ?? asset.default_reviewer,
    review_status: "pending_review",
    reviewed_by: null,
    reviewed_at: null,
    review_comment: null,
  };
  db.versions.push(row);
  return row;
}

function insertLink(instanceControlId: InstanceControlId, assetId: EvidenceAssetId): LinkRow {
  if (activeLinks((link) => link.instance_control_id === instanceControlId && link.evidence_asset_id === assetId).length > 0) {
    throw new ApiProblem(409, "LINK_ALREADY_ACTIVE", "이미 이 통제 항목에 연결된 증적입니다.");
  }
  const row: LinkRow = { id: nextId("14"), instance_control_id: instanceControlId, evidence_asset_id: assetId, link_mode: "rolling", snapshot_version_id: null, linked_by: CURRENT_USER, linked_at: nowIso(), unlinked_by: null, unlinked_at: null };
  db.links.push(row);
  return row;
}

export type UploadEvidenceInput = VersionInput & {
  title: string;
  /** Optional on the Evidence page (PROPOSED); the control tab always sends it. */
  instance_control_id?: InstanceControlId;
  owner_instance_id: InstanceId;
  /** Required when `instance_control_id` is absent (PROPOSED). */
  reviewer?: ActorReference | null;
  evidence_request_id?: EvidenceRequestId;
  /** Link the same evidence to more controls in one upload (no second copy of the file). */
  additional_instance_control_ids?: InstanceControlId[];
  classification?: Classification;
};

/** Real SHA-256 of the chosen file, so the mock can refuse a second copy like the server does. */
async function fileDigest(file: unknown): Promise<string | undefined> {
  if (typeof Blob === "undefined" || !(file instanceof Blob) || !globalThis.crypto?.subtle) return undefined;
  const hash = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
  return `sha256:${Array.from(new Uint8Array(hash), (byte) => byte.toString(16).padStart(2, "0")).join("")}`;
}

function rejectDuplicate(digest: string | undefined) {
  const existing = digest ? db.versions.find((row) => row.sha256 === digest) : undefined;
  if (!existing) return;
  const asset = db.assets.find((row) => row.id === existing.evidence_asset_id);
  throw new ApiProblem(409, "DUPLICATE_EVIDENCE_FILE", `이미 등록된 증적 ${asset?.id ? `EVD-${asset.id.slice(-3)}` : ""} '${asset?.title ?? ""}' v${existing.version_no}과 같은 파일입니다. 다시 올리지 말고 '기존 증적 연결'로 연결하세요.`);
}

/** `POST /evidence-upload` (multipart). Creates asset + v1, then link and submission in one transaction. */
export async function uploadEvidence(input: UploadEvidenceInput): Promise<EvidenceLibraryItem> {
  if (LIVE) return live.uploadEvidence(input);
  if (!input.title.trim()) throw new ApiProblem(422, "TITLE_REQUIRED", "증적명을 입력하세요.");
  if (!input.instance_control_id && !input.reviewer) throw new ApiProblem(422, "REVIEWER_REQUIRED", "통제와 연결하지 않고 등록할 때는 확인자를 지정해야 합니다.");

  if (input.file) checkFile(input.file);
  const digest = await fileDigest(input.file);
  rejectDuplicate(digest);
  const asset: AssetRow = {
    id: nextId("11"),
    title: input.title.trim(),
    owner_instance_id: input.owner_instance_id,
    source_type: input.original_url ? "link" : "manual_upload",
    connector: null,
    media_type: input.file?.type || "application/octet-stream",
    classification: input.classification ?? "internal",
    default_reviewer: input.reviewer ?? evidenceActors.yuk,
    created_by: CURRENT_USER,
    created_at: nowIso(),
  };
  db.assets.push(asset);
  const version = insertVersion(asset, input);
  if (digest) version.sha256 = digest;
  for (const controlId of new Set([input.instance_control_id, ...(input.additional_instance_control_ids ?? [])])) {
    if (controlId) insertLink(controlId, asset.id);
  }
  if (input.evidence_request_id) insertSubmission(input.evidence_request_id, version.id);
  return clone(toLibraryItem(asset));
}

/** One Instance Control that evidence can be linked to (pickers in the upload, link and request forms). */
export type LinkableControl = {
  can_execute?: boolean;
  id: InstanceControlId;
  instance_id: InstanceId;
  instance_name: string;
  control_key: string;
  title: string;
  owner_name: string;
};

/**
 * Client helper for the pickers: every Instance Control the caller can link evidence to.
 * Live: `GET /instances` + `GET /instances/{instanceId}/instance-controls`.
 */
export async function listLinkableControls(): Promise<LinkableControl[]> {
  if (LIVE) return live.listLinkableControls();
  return mockInstances.flatMap((instance) => commonControls.map((control) => ({
    id: instanceControlIdFor(instance.id, control.id),
    instance_id: instance.id,
    instance_name: instance.name,
    control_key: control.id,
    title: control.title,
    owner_name: instance.owner,
  })));
}

/** PROPOSED `POST /evidence/{evidenceId}/versions` — never overwrites; always a new version. */
export async function createEvidenceVersion(evidenceId: EvidenceAssetId, input: VersionInput): Promise<EvidenceVersionDetail> {
  if (LIVE) return live.createEvidenceVersion(evidenceId, input);
  const asset = db.assets.find((row) => row.id === evidenceId);
  if (!asset) throw new ApiProblem(404, "NOT_FOUND", "증적을 찾을 수 없습니다.");
  return clone(toVersionDetail(insertVersion(asset, input)));
}

export type ReviewInput = { decision: "accepted" | "rejected"; comment?: string };

/** PROPOSED `POST /evidence-versions/{versionId}/reviews` — append-only; first decision wins. */
export async function reviewEvidenceVersion(versionId: EvidenceVersionId, input: ReviewInput): Promise<EvidenceVersionDetail> {
  if (LIVE) return live.reviewEvidenceVersion(versionId, input);
  const version = db.versions.find((row) => row.id === versionId);
  if (!version) throw new ApiProblem(404, "NOT_FOUND", "증적 버전을 찾을 수 없습니다.");
  if (version.reviewer?.id !== CURRENT_USER.id) throw new ApiProblem(403, "ASSIGNEE_REQUIRED", "지정된 확인자만 검토할 수 있습니다.");
  if (version.review_status !== "pending_review") throw new ApiProblem(409, "ALREADY_REVIEWED", "이미 확인 결과가 기록된 버전입니다.");
  if (version.content_status !== "available") throw new ApiProblem(409, "CONTENT_NOT_AVAILABLE", "파일 검사가 끝나지 않은 버전은 확인할 수 없습니다.");
  const comment = input.comment?.trim() ?? "";
  if (input.decision === "rejected" && !comment) throw new ApiProblem(422, "REJECTION_REASON_REQUIRED", "반려 사유를 입력하세요.");
  version.review_status = input.decision;
  version.reviewed_by = CURRENT_USER;
  version.reviewed_at = nowIso();
  version.review_comment = comment || null;
  return clone(toVersionDetail(version));
}

/** PROPOSED `GET /evidence-versions/{versionId}/download` — short-lived presigned S3 URL. */
export async function getEvidenceDownload(versionId: EvidenceVersionId): Promise<{ url: string; expires_at: Timestamp; file_name: string }> {
  if (LIVE) return live.getEvidenceDownload(versionId);
  const version = db.versions.find((row) => row.id === versionId);
  if (!version) throw new ApiProblem(404, "NOT_FOUND", "증적 버전을 찾을 수 없습니다.");
  if (!version.storage_reference) throw new ApiProblem(409, "ORIGINAL_NOT_STORED", "원본이 보관되지 않은 링크 증적입니다. 원본 URL로 확인하세요.");
  if (version.content_status !== "available") throw new ApiProblem(409, "CONTENT_NOT_AVAILABLE", "파일 검사가 끝나지 않아 다운로드할 수 없습니다.");
  return { url: `https://gapzero-evidence.s3.ap-northeast-2.amazonaws.com/${version.storage_reference}?X-Amz-Expires=300`, expires_at: new Date(Date.parse(MOCK_NOW) + 300_000).toISOString(), file_name: version.file_name ?? "evidence" };
}

/** PROPOSED `POST /evidence/{evidenceId}/collection-jobs` — async job; the version is created only after storage succeeds. */
export async function startCollectionJob(evidenceId: EvidenceAssetId): Promise<CollectionJob> {
  if (LIVE) live.notYetAvailable("자동 수집");
  const asset = db.assets.find((row) => row.id === evidenceId);
  if (!asset || asset.source_type !== "connector" || !asset.connector) throw new ApiProblem(409, "NOT_A_CONNECTOR_ASSET", "자동 수집이 설정된 증적이 아닙니다.");
  const running = db.jobs.find((row) => row.evidence_asset_id === evidenceId && (row.status === "queued" || row.status === "running"));
  if (running) return clone(running);
  const job: CollectionJobRow = { id: nextId("22"), evidence_asset_id: evidenceId, connector: asset.connector, status: "running", failure_code: null, failure_detail: null, created_version_id: null, requested_at: nowIso(), finished_at: null };
  db.jobs.push(job);
  return clone(job);
}

/** PROPOSED `GET /collection-jobs/{jobId}` — the mock finishes the job on the first poll. */
export async function getCollectionJob(jobId: Id): Promise<CollectionJob | undefined> {
  if (LIVE) live.notYetAvailable("자동 수집");
  const job = db.jobs.find((row) => row.id === jobId);
  if (!job) return undefined;
  if (job.status === "running") {
    job.finished_at = nowIso();
    if (job.connector === "mock") {
      job.status = "failed";
      job.failure_code = "permission_denied";
      job.failure_detail = "수집 역할에 조회 권한이 없어 결과를 가져오지 못했습니다. 설정이 없는 것으로 판단하지 않았습니다.";
    } else {
      const asset = db.assets.find((row) => row.id === job.evidence_asset_id)!;
      const version = insertVersion(asset, { file: { name: job.connector === "aws_iam" ? "credential-report.csv" : "branch-rules.json", size: 12_000, type: asset.media_type }, expires_at: new Date(Date.parse(MOCK_NOW) + 90 * DAY_MS).toISOString() });
      const actor = job.connector === "aws_iam" ? evidenceActors.awsConnector : evidenceActors.githubConnector;
      Object.assign(version, { source_type: "connector", connector: job.connector, submitted_by: actor, collected_at: job.finished_at, source_generated_at: job.requested_at, collection_job_id: job.id });
      job.status = "succeeded";
      job.created_version_id = version.id;
    }
  }
  return clone(job);
}

/** `POST /instance-controls/{instanceControlId}/evidence-links` (operationId linkEvidence) — reuse without re-uploading. */
export async function linkEvidence(instanceControlId: InstanceControlId, evidenceId: EvidenceAssetId): Promise<void> {
  if (LIVE) return live.linkEvidence(instanceControlId, evidenceId);
  if (!db.assets.some((row) => row.id === evidenceId)) throw new ApiProblem(404, "NOT_FOUND", "증적을 찾을 수 없습니다.");
  insertLink(instanceControlId, evidenceId);
}

/** PROPOSED `POST /evidence-links/{linkId}/unlink` — records `unlinked_at`; the row is kept for past audits. */
export async function unlinkEvidence(linkId: EvidenceLinkId): Promise<void> {
  if (LIVE) return live.unlinkEvidence(linkId);
  const link = db.links.find((row) => row.id === linkId && row.unlinked_at === null);
  if (!link) throw new ApiProblem(404, "NOT_FOUND", "활성 연결을 찾을 수 없습니다.");
  link.unlinked_at = nowIso();
  link.unlinked_by = CURRENT_USER;
}

export type CreateEvidenceRequestInput = {
  instance_control_id: InstanceControlId;
  title: string;
  acceptance_criteria: string;
  assignee: ActorReference;
  due_at: Timestamp;
  target_period_start?: Timestamp | null;
  target_period_end?: Timestamp | null;
};

/** `POST /evidence-requests` */
export async function createEvidenceRequest(input: CreateEvidenceRequestInput): Promise<EvidenceRequest> {
  if (LIVE) return live.createEvidenceRequest(input);
  if (!input.title.trim()) throw new ApiProblem(422, "TITLE_REQUIRED", "요청 항목을 입력하세요.");
  const row: RequestRow = {
    id: nextId("13"),
    instance_control_id: input.instance_control_id,
    title: input.title.trim(),
    description: input.acceptance_criteria.trim(),
    assignee: input.assignee,
    due_at: input.due_at,
    target_period_start: input.target_period_start ?? null,
    target_period_end: input.target_period_end ?? null,
    requested_by: CURRENT_USER,
    created_at: nowIso(),
  };
  db.requests.push(row);
  return clone(toRequest(row));
}

function insertSubmission(requestId: EvidenceRequestId, versionId: EvidenceVersionId) {
  const request = db.requests.find((row) => row.id === requestId);
  if (!request) throw new ApiProblem(404, "NOT_FOUND", "증적 요청을 찾을 수 없습니다.");
  const state = requestDisplayState(request);
  if (state === "submitted" || state === "completed") throw new ApiProblem(409, "REQUEST_NOT_OPEN", "확인 대기 중이거나 완료된 요청에는 제출할 수 없습니다.");
  const submissionNo = (currentSubmission(requestId)?.submission_no ?? 0) + 1;
  db.submissions.push({ id: nextId("23"), request_id: requestId, submission_no: submissionNo, evidence_version_id: versionId, submitted_by: CURRENT_USER, submitted_at: nowIso() });
}

export type SubmitEvidenceRequestInput =
  | ({ mode: "new"; title?: string } & VersionInput)
  | { mode: "existing"; evidence_asset_id: EvidenceAssetId };

/**
 * PROPOSED `POST /evidence-requests/{requestId}/submissions`.
 * `new`: creates asset (or next version of the asset used by the previous submission), links it and records the submission.
 * `existing`: submits the usable version of an accessible asset and links it; no file is uploaded again.
 */
export async function submitEvidenceRequest(requestId: EvidenceRequestId, input: SubmitEvidenceRequestInput): Promise<EvidenceRequest> {
  if (LIVE) return live.submitEvidenceRequest(requestId, input);
  const request = db.requests.find((row) => row.id === requestId);
  if (!request) throw new ApiProblem(404, "NOT_FOUND", "증적 요청을 찾을 수 없습니다.");
  const state = requestDisplayState(request);
  if (state === "submitted" || state === "completed") throw new ApiProblem(409, "REQUEST_NOT_OPEN", "확인 대기 중이거나 완료된 요청에는 제출할 수 없습니다.");

  if (input.mode === "existing") {
    const usable = usableVersion(input.evidence_asset_id);
    if (!usable) throw new ApiProblem(409, "NO_USABLE_VERSION", "확인 완료된 유효 버전이 없는 증적은 제출 자료로 선택할 수 없습니다.");
    if (activeLinks((link) => link.instance_control_id === request.instance_control_id && link.evidence_asset_id === input.evidence_asset_id).length === 0) {
      insertLink(request.instance_control_id, input.evidence_asset_id);
    }
    insertSubmission(requestId, usable.id);
    return clone(toRequest(request));
  }

  const previous = currentSubmission(requestId);
  const previousAsset = previous ? db.versions.find((row) => row.id === previous.evidence_version_id)?.evidence_asset_id : undefined;
  const asset = previousAsset ? db.assets.find((row) => row.id === previousAsset)! : undefined;
  if (asset) {
    const version = insertVersion(asset, { ...input, coverage_start: request.target_period_start, coverage_end: request.target_period_end });
    insertSubmission(requestId, version.id);
  } else {
    const control = findMockControl(request.instance_control_id);
    await uploadEvidence({ ...input, title: input.title?.trim() || request.title, instance_control_id: request.instance_control_id, owner_instance_id: control?.instance_id ?? "030001000001", evidence_request_id: requestId, coverage_start: request.target_period_start, coverage_end: request.target_period_end });
  }
  return clone(toRequest(request));
}

// --- audit bundle -------------------------------------------------------------

/** Link history in the mock starts here; earlier dates cannot be reproduced. */
const REPRODUCIBLE_SINCE = "2025-03-31T00:00:00Z";

function missingReasonFor(versions: VersionRow[], asOf: Timestamp): AuditPackageMissingReason {
  const accepted = versions.filter((version) => version.review_status === "accepted" && Date.parse(version.submitted_at) <= Date.parse(asOf));
  if (accepted.some((version) => version.reviewed_at && Date.parse(version.reviewed_at) > Date.parse(asOf))) return "accepted_after_as_of";
  if (accepted.some((version) => validityAt(version, asOf) === "expired")) return "expired_at_as_of";
  return "no_accepted_version";
}

/**
 * PROPOSED `POST /audit-packages` (draft = preview). The selection is fixed on the draft so the
 * later ZIP (`POST /audit-packages/{id}/exports`) contains exactly these versions.
 */
export async function createAuditPackage(instanceId: InstanceId, asOfAt: Timestamp): Promise<AuditPackagePreview> {
  if (LIVE) return live.createAuditPackage(instanceId, asOfAt);
  if (Date.parse(asOfAt) < Date.parse(REPRODUCIBLE_SINCE)) throw new ApiProblem(422, "AS_OF_BEFORE_HISTORY", "연결 이력이 없는 기간이라 과거 상태를 재현할 수 없습니다.");
  if (Date.parse(asOfAt) > clock) throw new ApiProblem(422, "AS_OF_IN_FUTURE", "기준 일시는 현재 이전이어야 합니다.");
  const instance = findInstance(instanceId);
  const rows: AuditPackageRow[] = [];

  for (const control of applicableControls(instanceId)) {
    const links = activeLinks((link) => link.instance_control_id === control.id, asOfAt);
    const base = { instance_control_id: control.id, control_key: control.control_key, control_title: control.title };
    if (links.length === 0) {
      rows.push({ ...base, result: "missing", evidence_asset_id: null, evidence_title: null, evidence_version_id: null, version_no: null, missing_reason: "no_linked_evidence", original_url: null });
      continue;
    }
    for (const link of links) {
      const asset = db.assets.find((row) => row.id === link.evidence_asset_id)!;
      const candidates = link.link_mode === "snapshot"
        ? db.versions.filter((version) => version.id === link.snapshot_version_id)
        : versionsOf(asset.id).filter((version) => Date.parse(version.submitted_at) <= Date.parse(asOfAt));
      const chosen = candidates.find((version) => isUsableAt(version, asOfAt));
      const assetBase = { ...base, evidence_asset_id: asset.id, evidence_title: asset.title };
      if (!chosen) {
        rows.push({ ...assetBase, result: "missing", evidence_version_id: null, version_no: null, missing_reason: missingReasonFor(candidates, asOfAt), original_url: null });
      } else if (!chosen.storage_reference) {
        rows.push({ ...assetBase, result: "missing", evidence_version_id: chosen.id, version_no: chosen.version_no, missing_reason: "original_not_stored", original_url: chosen.original_url });
      } else {
        rows.push({ ...assetBase, result: "included", evidence_version_id: chosen.id, version_no: chosen.version_no, missing_reason: null, original_url: null });
      }
    }
  }

  rows.sort((a, b) => (a.result === b.result ? a.control_key.localeCompare(b.control_key) : a.result === "missing" ? -1 : 1));
  const includedVersions = new Set(rows.filter((row) => row.result === "included").map((row) => row.evidence_version_id));
  const controlsWithIncluded = new Set(rows.filter((row) => row.result === "included").map((row) => row.instance_control_id));
  const missingControls = new Set(rows.filter((row) => row.result === "missing" && !controlsWithIncluded.has(row.instance_control_id)).map((row) => row.instance_control_id));
  return clone({
    id: nextId("25"),
    instance: { id: instance.id, name: instance.name },
    as_of_at: asOfAt,
    time_zone: ORGANIZATION_TIME_ZONE,
    status: "draft",
    included_version_count: includedVersions.size,
    missing_control_count: missingControls.size,
    reproducible_since: REPRODUCIBLE_SINCE,
    rows,
  });
}

/** `GET /audit-packages` — the mock keeps no bundles. */
export async function listAuditPackages(instanceId?: InstanceId): Promise<AuditPackageSummary[]> {
  return LIVE ? live.listAuditPackages(instanceId) : [];
}

/** `GET /audit-packages/{packageId}` */
export async function getAuditPackage(packageId: Id): Promise<AuditPackagePreview> {
  if (LIVE) return live.getAuditPackage(packageId);
  throw new ApiProblem(404, "NOT_FOUND", "감사 증적 묶음을 찾을 수 없습니다.");
}

/** `POST /evidence/{evidenceId}/archive` — unused evidence leaves the library; versions and history stay. */
export async function archiveEvidence(evidenceId: EvidenceAssetId): Promise<void> {
  if (LIVE) return live.archiveEvidence(evidenceId);
  if (activeLinks((link) => link.evidence_asset_id === evidenceId).length > 0) throw new ApiProblem(409, "EVIDENCE_IN_USE", "통제에 연결된 증적입니다. 연결을 먼저 해제하세요.");
  const index = db.assets.findIndex((row) => row.id === evidenceId);
  if (index < 0) throw new ApiProblem(404, "NOT_FOUND", "증적을 찾을 수 없습니다.");
  db.assets.splice(index, 1);
}

/** `POST /evidence-requests/{requestId}/cancel` — only while the request waits for a submission. */
export async function cancelEvidenceRequest(requestId: EvidenceRequestId): Promise<void> {
  if (LIVE) return live.cancelEvidenceRequest(requestId);
  const index = db.requests.findIndex((row) => row.id === requestId);
  if (index < 0) throw new ApiProblem(404, "NOT_FOUND", "증적 요청을 찾을 수 없습니다.");
  const state = requestDisplayState(db.requests[index]);
  if (state === "submitted" || state === "completed") throw new ApiProblem(409, "REQUEST_NOT_OPEN", "확인 대기 중이거나 완료된 요청은 취소할 수 없습니다.");
  db.requests.splice(index, 1);
}

/** `POST /evidence-versions/{versionId}/reviewer` — until the version is reviewed. */
export async function setEvidenceVersionReviewer(versionId: EvidenceVersionId, reviewer: ActorReference): Promise<void> {
  if (LIVE) { await live.setEvidenceVersionReviewer(versionId, reviewer.id); return; }
  const version = db.versions.find((row) => row.id === versionId);
  if (!version) throw new ApiProblem(404, "NOT_FOUND", "증적 버전을 찾을 수 없습니다.");
  if (version.review_status !== "pending_review") throw new ApiProblem(409, "ALREADY_REVIEWED", "이미 확인 결과가 기록된 버전입니다.");
  version.reviewer = reviewer;
}

/** PROPOSED `POST /audit-packages/{packageId}/exports` — builds the ZIP on demand and returns a presigned URL. */
export async function exportAuditPackage(packageId: Id): Promise<{ url: string; expires_at: Timestamp; file_name: string }> {
  if (LIVE) return live.exportAuditPackage(packageId);
  return { url: `https://gapzero-evidence.s3.ap-northeast-2.amazonaws.com/exports/${packageId}.zip?X-Amz-Expires=300`, expires_at: new Date(Date.parse(MOCK_NOW) + 300_000).toISOString(), file_name: `audit-package-${packageId}.zip` };
}

/**
 * Client helper, not an API operation: the link dialog combines `GET /evidence` with
 * `GET /instance-controls/{id}/evidence-links` and hides assets that are already linked.
 */
export async function searchLinkableEvidence(instanceControlId: InstanceControlId, q = ""): Promise<EvidenceLibraryItem[]> {
  const [{ data }, links] = await Promise.all([listEvidence({ q }), instanceControlId ? listInstanceControlEvidenceLinks(instanceControlId) : Promise.resolve([])]);
  const linked = new Set(links.map((item) => item.evidence_asset.id));
  return data.filter((item) => !linked.has(item.id));
}
