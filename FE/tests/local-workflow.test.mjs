import assert from "node:assert/strict";
import { test } from "node:test";
import { getGreetingForHour } from "../lib/greeting.ts";
import { createIssue, transition, exceptionReview, daysUntil, storeSchema } from "../lib/local-workflow.ts";

const now = new Date("2026-09-26T03:00:00Z");
const control = { instanceId: "030001000001", instanceName: "해외 법인", controlId: "090001000001", controlTitle: "GOV-C-01", owner: "담당자", judgment: "failed", testedAt: now.toISOString() };
const input = { source: "failed", owner: "담당자", dueOn: "2026-10-01", rationale: "통제 미충족", sourceReference: "TEST-1" };
const make = () => createIssue(control, input, [], now);
const request = (issue, expiresOn = "2026-10-03") => transition(issue, { type: "request_exception", kind: "risk_acceptance", rationale: "위험 검토", approver: "승인자", expiresOn }, now);
const approved = () => transition(request(make()), { type: "approve_exception", note: "검토 완료" }, now);

test("현지 시간대에 맞는 인사말을 선택한다", () => {
  assert.equal(getGreetingForHour(4), "Good night");
  assert.equal(getGreetingForHour(5), "Good morning");
  assert.equal(getGreetingForHour(12), "Good afternoon");
  assert.equal(getGreetingForHour(18), "Good evening");
  assert.equal(getGreetingForHour(23), "Good night");
  assert.throws(() => getGreetingForHour(24), RangeError);
});

test("Fail 검증, 중복 활성 과제 및 필수 근거를 검증한다", () => {
  assert.throws(() => createIssue({ ...control, judgment: "passed" }, input, [], now), /Fail/);
  assert.throws(() => createIssue(control, input, [make()], now), /진행 중/);
  assert.throws(() => createIssue(control, { ...input, owner: " " }, [], now), /담당자/);
  assert.throws(() => createIssue(control, { ...input, dueOn: "2026-02-30" }, [], now), /날짜/);
  assert.throws(() => createIssue(control, { ...input, sourceReference: "" }, [], now), /근거/);
  assert.equal(createIssue({ ...control, judgment: "passed" }, { ...input, source: "gap" }, [], now).source, "gap");
});
test("다른 Instance의 동일 공통통제는 별도 과제로 생성된다", () => {
  const other = createIssue({ ...control, instanceId: "030001000002", controlId: "090002000001" }, input, [make()], now);
  assert.equal(other.instanceId, "030001000002");
});
test("한국 날짜 기준 7일/8일/만료일/만료 경계", () => {
  const issue = approved();
  assert.equal(exceptionReview(issue, now), "due");
  assert.equal(exceptionReview(issue, new Date("2026-09-25T00:00:00Z")), null);
  assert.equal(exceptionReview(issue, new Date("2026-10-03T14:59:59Z")), "due");
  assert.equal(exceptionReview(issue, new Date("2026-10-03T15:00:00Z")), "expired");
  assert.equal(daysUntil("2026-09-27", new Date("2026-09-26T15:00:00Z")), 0);
});
test("예외가 있어도 종결 및 재시험을 우회할 수 없다", () => {
  const issue = approved();
  assert.throws(() => transition(issue, { type: "close" }, now), /Pass/);
  assert.throws(() => transition(issue, { type: "request_retest", remediation: "수정", evidence: "EV-1" }, now), /예외/);
  assert.throws(() => transition(issue, { type: "renew_exception", note: "", expiresOn: "2026-11-01" }, now), /근거/);
  assert.throws(() => transition(issue, { type: "renew_exception", note: "검토", expiresOn: "2026-10-02" }, now), /만료일/);
  const renewed = transition(issue, { type: "renew_exception", note: "재검토", expiresOn: "2026-11-01" }, now);
  assert.equal(exceptionReview(renewed, now), null);
  assert.match(renewed.history.at(-1).message, /2026-10-03 → 2026-11-01/);
  assert.equal(issue.exception.expiresOn, "2026-10-03");
});
test("만료된 승인 요청은 승인되지 않고 반려 시 개선을 재개한다", () => {
  const issue = request(make());
  assert.throws(() => transition(issue, { type: "approve_exception", note: "승인" }, new Date("2026-10-04T00:00:00Z")), /날짜/);
  const rejected = transition(issue, { type: "reject_exception", note: "보완 필요" }, now);
  assert.equal(rejected.exception.status, "rejected");
  assert.equal(transition(rejected, { type: "request_retest", remediation: "수정", evidence: "EV-1" }, now).state, "retest_pending");
});
test("예외 종료 → 조치 → Fail 재개 → Pass → 종결 및 변경 차단", () => {
  let issue = transition(approved(), { type: "resume", note: "개선 가능" }, now);
  assert.throws(() => transition(issue, { type: "close" }, now), /Pass/);
  assert.throws(() => transition(issue, { type: "request_retest", remediation: "수정", evidence: " " }, now), /근거/);
  issue = transition(issue, { type: "request_retest", remediation: "수정", evidence: "EV-1" }, now);
  issue = transition(issue, { type: "retest", result: "failed", reference: "TEST-2" }, now);
  assert.equal(issue.state, "open");
  issue = transition(issue, { type: "request_retest", remediation: "재수정", evidence: "EV-2" }, now);
  issue = transition(issue, { type: "retest", result: "passed", reference: "TEST-3" }, now);
  issue = transition(issue, { type: "close" }, now);
  assert.equal(issue.state, "closed");
  assert.throws(() => transition(issue, { type: "close" }, now), /종결/);
  assert.doesNotThrow(() => createIssue(control, input, [issue], now));
});
test("저장 포맷과 날짜 손상을 검출하며 이력을 보존한다", () => {
  const issue = approved();
  const persisted = JSON.parse(JSON.stringify({ version: 1, records: [issue] }));
  assert.deepEqual(storeSchema.parse(persisted).records[0], issue);
  assert.equal(storeSchema.safeParse({ version: 2, records: [] }).success, false);
  persisted.records[0].dueOn = "2026-02-30";
  assert.equal(storeSchema.safeParse(persisted).success, false);
});
