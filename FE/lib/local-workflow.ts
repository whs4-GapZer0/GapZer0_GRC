import { z } from "zod";

const nonempty = z.string().trim().min(1, "필수 항목을 입력하세요.");
const date = z.string().regex(/^\d{4}-\d{2}-\d{2}$/).refine(value => {
  const parsed = new Date(value + "T00:00:00Z");
  return !Number.isNaN(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === value;
}, "올바른 날짜를 입력하세요.");
const eventSchema = z.object({ at: z.string().datetime(), message: nonempty });
const exceptionSchema = z.object({
  kind: z.enum(["risk_acceptance", "compensating_control"]),
  rationale: nonempty, approver: nonempty, expiresOn: date,
  status: z.enum(["requested", "approved", "rejected"]),
});
export const issueSchema = z.object({
  id: nonempty, instanceId: nonempty, controlId: nonempty, controlTitle: nonempty,
  instanceName: nonempty, source: z.enum(["failed", "gap"]), sourceReference: nonempty,
  owner: nonempty, dueOn: date, rationale: nonempty,
  state: z.enum(["open", "retest_pending", "verified", "closed"]),
  remediation: z.string(), evidence: z.string(),
  exception: exceptionSchema.nullable(),
  history: z.array(eventSchema).min(1),
});
export const storeSchema = z.object({ version: z.literal(1), records: z.array(issueSchema) });
export type Issue = z.infer<typeof issueSchema>;
export type ExceptionRequest = z.infer<typeof exceptionSchema>;
export type ControlOption = {
  instanceId: string; instanceName: string; controlId: string; controlTitle: string;
  owner: string; judgment: string; testedAt: string | null;
};
export type Command =
  | { type: "request_exception"; kind: ExceptionRequest["kind"]; rationale: string; approver: string; expiresOn: string }
  | { type: "approve_exception"; note: string }
  | { type: "reject_exception"; note: string }
  | { type: "renew_exception"; note: string; expiresOn: string }
  | { type: "resume"; note: string }
  | { type: "request_retest"; remediation: string; evidence: string }
  | { type: "retest"; result: "passed" | "failed"; reference: string }
  | { type: "close" };

export function todayInSeoul(now: Date): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit" }).format(now);
}
export function daysUntil(day: string, now: Date): number {
  return Math.round((Date.parse(day + "T00:00:00Z") - Date.parse(todayInSeoul(now) + "T00:00:00Z")) / 86400000);
}
export function exceptionReview(issue: Issue, now: Date): "expired" | "due" | null {
  if (issue.state === "closed" || issue.exception?.status !== "approved") return null;
  const days = daysUntil(issue.exception.expiresOn, now);
  return days < 0 ? "expired" : days <= 7 ? "due" : null;
}
export function statusLabel(issue: Issue, now: Date): string {
  const review = exceptionReview(issue, now);
  if (review) return review === "expired" ? "예외 만료 · 재검토 필수" : "예외 만료 임박 · 재검토 필수";
  if (issue.exception?.status === "requested") return "예외 승인 대기";
  if (issue.exception?.status === "approved") return "예외 승인";
  return { open: "개선 진행", retest_pending: "재시험 대기", verified: "재시험 통과", closed: "종결" }[issue.state];
}
function requireValue(value: string, label: string): string {
  const trimmed = value.trim();
  if (!trimmed) throw new Error(label + "을(를) 입력하세요.");
  return trimmed;
}
function futureDate(value: string, now: Date): string {
  const valid = date.safeParse(value);
  if (!valid.success || daysUntil(value, now) < 0) throw new Error("오늘 이후의 올바른 날짜를 입력하세요.");
  return value;
}
export function createIssue(control: ControlOption, input: {
  source: "failed" | "gap"; owner: string; dueOn: string; rationale: string; sourceReference: string;
}, records: Issue[], now: Date): Issue {
  if (input.source === "failed" && control.judgment !== "failed") throw new Error("Fail 항목만 실패 시험에서 생성할 수 있습니다.");
  if (records.some(record => record.controlId === control.controlId && record.state !== "closed")) throw new Error("이미 진행 중인 개선과제가 있습니다.");
  return issueSchema.parse({
    id: "LOCAL-" + crypto.randomUUID(), instanceId: control.instanceId, instanceName: control.instanceName,
    controlId: control.controlId, controlTitle: control.controlTitle, source: input.source,
    sourceReference: requireValue(input.sourceReference, "Gap/실패 시험 근거"),
    owner: requireValue(input.owner, "담당자"), dueOn: futureDate(input.dueOn, now),
    rationale: requireValue(input.rationale, "개선 사유"), state: "open",
    remediation: "", evidence: "", exception: null,
    history: [{ at: now.toISOString(), message: "개선과제 생성 (" + input.source + ")" }],
  });
}
export function transition(issue: Issue, command: Command, now: Date): Issue {
  const next: Issue = structuredClone(issue);
  if (next.state === "closed") throw new Error("종결된 과제는 변경할 수 없습니다.");
  const activeException = next.exception && next.exception.status !== "rejected";
  let message = "";
  switch (command.type) {
    case "request_exception":
      if (next.state !== "open" || activeException) throw new Error("개선 진행 상태에서만 예외를 요청할 수 있습니다.");
      next.exception = { kind: command.kind, status: "requested",
        rationale: requireValue(command.rationale, "예외 사유/보상통제"),
        approver: requireValue(command.approver, "승인자"), expiresOn: futureDate(command.expiresOn, now) };
      message = "예외 요청 (" + (next.exception.kind === "risk_acceptance" ? "위험수용" : "보상통제") + "), 승인자: " + next.exception.approver + ", 만료일: " + next.exception.expiresOn + " / 근거: " + next.exception.rationale;
      break;
    case "approve_exception":
      if (next.exception?.status !== "requested") throw new Error("승인 대기 중인 예외가 아닙니다.");
      futureDate(next.exception.expiresOn, now);
      next.exception.status = "approved";
      message = "예외 승인 (" + next.exception.approver + "): " + requireValue(command.note, "승인 근거");
      break;
    case "reject_exception":
      if (next.exception?.status !== "requested") throw new Error("승인 대기 중인 예외가 아닙니다.");
      next.exception.status = "rejected";
      message = "예외 반려: " + requireValue(command.note, "반려 근거");
      break;
    case "renew_exception":
      if (next.exception?.status !== "approved" || !exceptionReview(next, now)) throw new Error("재검토 대상 예외가 아닙니다.");
      futureDate(command.expiresOn, now);
      if (daysUntil(command.expiresOn, now) <= 7 || command.expiresOn <= next.exception.expiresOn) throw new Error("기존 만료일 이후이면서 7일보다 뒤인 만료일을 지정하세요.");
      message = "예외 재검토/재승인 (" + next.exception.approver + "), " + next.exception.expiresOn + " → " + command.expiresOn + ": " + requireValue(command.note, "재검토 근거");
      next.exception.expiresOn = command.expiresOn;
      break;
    case "resume":
      if (!activeException) throw new Error("재개할 예외가 없습니다.");
      message = "예외 종료 및 개선 재개: " + requireValue(command.note, "재개 근거");
      next.exception = null;
      next.state = "open";
      break;
    case "request_retest":
      if (next.state !== "open" || activeException) throw new Error("예외를 종료한 개선 진행 상태에서 재시험을 요청하세요.");
      next.remediation = requireValue(command.remediation, "조치 내용");
      next.evidence = requireValue(command.evidence, "조치 근거");
      next.state = "retest_pending";
      message = "재시험 요청: " + next.remediation + " / 근거: " + next.evidence;
      break;
    case "retest":
      if (next.state !== "retest_pending" || activeException) throw new Error("재시험 대기 상태가 아닙니다.");
      next.state = command.result === "passed" ? "verified" : "open";
      message = "로컬 재시험 결과 " + command.result + ": " + requireValue(command.reference, "시험 결과 근거");
      break;
    case "close":
      if (next.state !== "verified" || activeException || !next.evidence.trim() || !next.remediation.trim()) throw new Error("조치 근거와 재시험 Pass가 있어야 종결할 수 있습니다.");
      next.state = "closed";
      message = "조치 근거 및 재시험 Pass 확인 후 종결";
      break;
  }
  next.history.push({ at: now.toISOString(), message });
  return issueSchema.parse(next);
}
