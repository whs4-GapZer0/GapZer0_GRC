// Korean labels and date formatting for the Evidence screens. API values stay in
// English (docs/gapzero-production-api-spec-v1.md §0); only the screen translates them.

import type {
  AuditPackageMissingReason,
  Classification,
  CollectionJob,
  EvidenceConnector,
  EvidenceContentStatus,
  EvidenceRequestDisplayState,
  EvidenceReviewStatus,
  EvidenceSourceType,
  EvidenceValidityStatus,
  EvidenceVersionSummary,
  Timestamp,
} from "@/lib/api-types";
import { MOCK_NOW, ORGANIZATION_TIME_ZONE } from "@/lib/evidence-mock-data";

export type StatusTone = "ok" | "wait" | "danger" | "neutral";

export const classificationLabel: Record<Classification, string> = {
  public: "공개",
  internal: "내부용",
  confidential: "기밀",
  restricted: "극비",
};

export const reviewStatusLabel: Record<EvidenceReviewStatus, string> = {
  pending_review: "확인 대기",
  accepted: "확인 완료",
  rejected: "반려",
  needs_information: "보완 요청",
};

export const reviewStatusTone: Record<EvidenceReviewStatus, StatusTone> = {
  pending_review: "wait",
  accepted: "ok",
  rejected: "danger",
  needs_information: "wait",
};

export const requestStateLabel: Record<EvidenceRequestDisplayState, string> = {
  not_submitted: "미제출",
  submitted: "제출됨",
  completed: "완료",
  rejected: "반려",
};

export const requestStateTone: Record<EvidenceRequestDisplayState, StatusTone> = {
  not_submitted: "neutral",
  submitted: "wait",
  completed: "ok",
  rejected: "danger",
};

export const connectorLabel: Record<EvidenceConnector, string> = {
  aws_iam: "AWS",
  github: "GitHub",
  mock: "Mock",
};

export function sourceLabel(sourceType: EvidenceSourceType, connector?: EvidenceConnector | null): string {
  if (sourceType === "connector") return `자동 수집 · ${connector ? connectorLabel[connector] : "연동"}`;
  return sourceType === "link" ? "링크 등록" : "파일 업로드";
}

/** The collector records its versions under the system account; show that as what it is. */
const SYSTEM_ACTOR_ID = "010000000000";
export function submitterName(actor: { id: string; display_name: string } | null | undefined): string {
  if (!actor) return "—";
  return actor.id === SYSTEM_ACTOR_ID ? "자동 수집" : actor.display_name;
}

/** Only real web links are clickable; a local-folder reference such as `파일명 · 탭!A4` stays text. */
export function webLink(value: string | null | undefined): string | null {
  return value && /^https:\/\//.test(value) ? value : null;
}

export const contentStatusLabel: Record<EvidenceContentStatus, string> = {
  pending: "파일 검사 중",
  available: "검사 통과",
  quarantined: "격리됨",
  unavailable: "사용 불가",
};

export const missingReasonLabel: Record<AuditPackageMissingReason, string> = {
  no_linked_evidence: "기준 시점에 연결된 증적 없음",
  no_accepted_version: "확인된 버전 없음",
  accepted_after_as_of: "기준 시점 이후에 확인됨",
  expired_at_as_of: "기준 시점에 유효기간 만료",
  original_not_stored: "원본 미보관 (URL만 등록)",
};

export const collectionStatusLabel: Record<CollectionJob["status"], string> = {
  queued: "대기",
  running: "수집 중",
  succeeded: "완료",
  failed: "실패",
};

export const collectionFailureLabel: Record<NonNullable<CollectionJob["failure_code"]>, string> = {
  permission_denied: "권한 부족",
  source_unavailable: "원천 시스템 응답 없음",
  not_configured: "설정 미적용",
  storage_failed: "원본 저장 실패",
};

const DAY_MS = 86_400_000;

const dateFormatter = new Intl.DateTimeFormat("ko-KR", { timeZone: ORGANIZATION_TIME_ZONE, year: "numeric", month: "2-digit", day: "2-digit" });
const dateTimeFormatter = new Intl.DateTimeFormat("ko-KR", { timeZone: ORGANIZATION_TIME_ZONE, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false });

/** `2026-09-26` in the organization's time zone. */
export function formatDate(value: Timestamp | null | undefined): string {
  if (!value) return "—";
  const parts = Object.fromEntries(dateFormatter.formatToParts(new Date(value)).map((part) => [part.type, part.value]));
  return `${parts.year}-${parts.month}-${parts.day}`;
}

export function formatDateTime(value: Timestamp | null | undefined): string {
  if (!value) return "—";
  const parts = Object.fromEntries(dateTimeFormatter.formatToParts(new Date(value)).map((part) => [part.type, part.value]));
  return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute}`;
}

/** Calendar days between the mock "today" and the date, both in the organization time zone. Negative when past. */
export function daysUntil(value: Timestamp): number {
  return Math.round((Date.parse(formatDate(value)) - Date.parse(formatDate(MOCK_NOW))) / DAY_MS);
}

export function dueLabel(value: Timestamp): string {
  const days = daysUntil(value);
  if (days < 0) return `${Math.abs(days)}일 초과`;
  if (days === 0) return "오늘 마감";
  return `${days}일 남음`;
}

export function validityLabel(status: EvidenceValidityStatus | undefined, expiresAt: Timestamp | null | undefined): string {
  if (!status || status === "no_expiry" || !expiresAt) return "미지정";
  if (status === "expired") return "만료됨";
  return `${daysUntil(expiresAt)}일 남음`;
}

export function validityTone(status: EvidenceValidityStatus | undefined): StatusTone {
  if (status === "expired") return "danger";
  if (status === "expiring") return "wait";
  return "neutral";
}

/**
 * List status of the latest version. A usable version whose validity lapsed shows as "만료"
 * (computed, never stored), matching the plan's status table.
 */
export function latestStatusLabel(latest: EvidenceVersionSummary | null, usable: EvidenceVersionSummary | null): { label: string; tone: StatusTone } {
  if (!latest) return { label: "버전 없음", tone: "neutral" };
  if (latest.review_status === "accepted" && latest.validity_status === "expired" && !usable) return { label: "만료", tone: "danger" };
  return { label: reviewStatusLabel[latest.review_status], tone: reviewStatusTone[latest.review_status] };
}

/** `yyyy-mm-dd` from a date input → end of that day in the organization time zone (KST = UTC+9). */
export function endOfLocalDay(date: string): Timestamp {
  return new Date(`${date}T23:59:59+09:00`).toISOString();
}

export function startOfLocalDay(date: string): Timestamp {
  return new Date(`${date}T00:00:00+09:00`).toISOString();
}

export function formatBytes(bytes: number | null): string {
  if (bytes === null) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export function shortDigest(digest: string | null): string {
  return digest ? `${digest.slice(0, 15)}…${digest.slice(-6)}` : "—";
}
