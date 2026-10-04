import type { IssueRecord } from "./grc-api";

/** Longest note `POST /issues/{issueId}/closure` accepts. */
export const CLOSURE_NOTE_MAX = 2000;

const BLOCKER_LABELS: Record<string, string> = {
  no_passing_retest: "통과한 재시험이 아직 없어요",
  exception_workstream_active: "진행 중인 예외가 있어요",
  issue_not_in_pending_retest: "재시험 대기 상태가 아니에요",
};

type ClosureIssue = Pick<IssueRecord, "id" | "status" | "record_version" | "closed_at" | "permissions" | "closure_eligibility">;

/** Korean reasons for closure blockers; unknown codes are shown as they are. */
export function closureBlockerMessages(blockers: readonly string[]): string[] {
  return blockers.map(code => BLOCKER_LABELS[code] ?? code);
}

/**
 * What the Issue detail offers for closing.
 * - `close`: the assignee may close now.
 * - `blocked`: pending_retest but not closable; show why.
 * - `closed`: show when it closed; nothing can be done any more.
 * - `none`: nothing to show (not pending_retest yet, or not the assignee).
 */
export type ClosureView =
  | { kind: "close" }
  | { kind: "blocked"; reasons: string[] }
  | { kind: "closed"; closedAt: string | null }
  | { kind: "none" };

export function closureViewFor(issue: ClosureIssue): ClosureView {
  if (issue.status === "closed") return { kind: "closed", closedAt: issue.closed_at };
  if (issue.status !== "pending_retest") return { kind: "none" };
  if (issue.closure_eligibility.can_close) return issue.permissions?.can_execute ? { kind: "close" } : { kind: "none" };
  return { kind: "blocked", reasons: closureBlockerMessages(issue.closure_eligibility.blockers) };
}

/** A passing retest already decided this Issue; recording or requesting another one is refused (409). */
export function retestAlreadyPassed(issue: Pick<IssueRecord, "closure_eligibility">): boolean {
  return Boolean(issue.closure_eligibility.passing_retest_id);
}

export type ClosureRequest = { path: string; body: { note?: string }; headers: Record<string, string> };

/** The request for closing `issue`; If-Match carries the record_version in the server's ETag form. */
export function closureRequest(issue: Pick<IssueRecord, "id" | "record_version">, note: string): ClosureRequest {
  const trimmed = note.trim();
  return {
    path: "/issues/" + encodeURIComponent(issue.id) + "/closure",
    body: trimmed ? { note: trimmed } : {},
    headers: { "If-Match": `"${issue.record_version}"` },
  };
}

/** How the close action reports a failed request, and whether the Issue must be reloaded. */
export function closureErrorNotice(error: unknown): { message: string; refresh: boolean } {
  const problem = typeof error === "object" && error !== null ? error as { status?: unknown; code?: unknown; details?: unknown; message?: unknown } : {};
  if (problem.status === 409 && problem.code === "ISSUE_NOT_CLOSABLE") {
    const blockers = (problem.details as { blockers?: unknown } | undefined)?.blockers;
    const reasons = Array.isArray(blockers) ? closureBlockerMessages(blockers.filter((item): item is string => typeof item === "string")) : [];
    return { message: "지금은 종결할 수 없어요" + (reasons.length ? ": " + reasons.join(", ") : ".") + " 최신 상태로 새로고침했습니다.", refresh: true };
  }
  if (problem.status === 412) return { message: "다른 곳에서 변경되었어요. 새로고침했습니다. 내용을 확인한 뒤 다시 종결하세요.", refresh: true };
  if (problem.status === 403) return { message: "개선과제 담당자만 종결할 수 있어요. 담당자를 확인하세요.", refresh: false };
  return { message: typeof problem.message === "string" && problem.message ? problem.message : "개선과제를 종결하지 못했습니다.", refresh: false };
}
