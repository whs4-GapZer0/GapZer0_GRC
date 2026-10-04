import assert from "node:assert/strict";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";
import path from "node:path";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";
import {
  CLOSURE_NOTE_MAX, closureBlockerMessages, closureErrorNotice, closureRequest, closureViewFor, retestAlreadyPassed,
} from "../lib/issue-closure-model.ts";

const frontendRoot = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const vite = await createServer({ appType: "custom", logLevel: "error", resolve: { alias: { "@": frontendRoot } }, root: frontendRoot });
const panels = await vite.ssrLoadModule("/components/control-workflow-panels.tsx");
// api() forwards the incoming cookie through next/headers on the server; outside a
// request that throws, so this server swaps in an empty request header set.
const apiServer = await createServer({
  appType: "custom", logLevel: "error", root: frontendRoot, configFile: false,
  resolve: { alias: [
    { find: /^next\/headers$/, replacement: path.join(frontendRoot, "tests", "next-headers-stub.mjs") },
    { find: "@", replacement: frontendRoot },
  ] },
});
const grcApi = await apiServer.ssrLoadModule("/lib/grc-api.ts");
after(async () => { await vite.close(); await apiServer.close(); });

/** The closeIssue contract example: pending_retest with a passing retest. */
function issue(overrides = {}) {
  return {
    id: "405540762040", instance_control_id: "090001000001", alert_id: "300000000001",
    title: "fixture", description: "fixture", owner_id: "010001000001",
    owner: { id: "010001000001", display_name: "담당자" }, due_at: null,
    status: "pending_retest", workstream: "remediation", created_at: "2026-10-04T00:00:00Z",
    record_version: 3, closed_at: null,
    instance_control: { id: "090001000001", name: "fixture", instance_name: "fixture", common_control: { id: "080000000001", control_key: "GOV-C-01", title: "fixture", domain: "Governance" } },
    closure_eligibility: { can_close: true, passing_retest_id: "210001000001", blockers: [] },
    permissions: { can_read: true, can_execute: true, assignee_id: "010001000001" },
    ...overrides,
  };
}

const closedIssue = () => issue({
  status: "closed", record_version: 4, closed_at: "2026-10-04T19:04:46.294091Z",
  closure_eligibility: { can_close: false, passing_retest_id: "210001000001", blockers: ["issue_not_in_pending_retest"] },
});

const notAssignee = { can_read: true, can_execute: false, assignee_id: "010000000002" };

function closeMarkup(record) {
  return renderToStaticMarkup(React.createElement(panels.IssueCloseAction, {
    issue: record, onTransitioned: async () => undefined, onRefresh: async () => undefined,
  }));
}

// -- what is shown --------------------------------------------------------

test("종결 버튼은 담당자이고 종결 가능할 때만 보인다", () => {
  assert.deepEqual(closureViewFor(issue()), { kind: "close" });
  const html = closeMarkup(issue());
  assert.match(html, /aria-label="개선과제 종결"/);
  assert.match(html, />종결<\/button>/);
  // The irreversible warning is a second, inline step, not the first view.
  assert.doesNotMatch(html, /되돌릴 수 없고/);

  for (const record of [issue({ permissions: notAssignee }), issue({ permissions: undefined })]) {
    assert.deepEqual(closureViewFor(record), { kind: "none" });
    assert.equal(closeMarkup(record), "");
  }
});

test("종결할 수 없으면 버튼 대신 막힌 이유를 한국어로 보인다", () => {
  assert.deepEqual(closureBlockerMessages(["no_passing_retest", "exception_workstream_active", "issue_not_in_pending_retest"]),
    ["통과한 재시험이 아직 없어요", "진행 중인 예외가 있어요", "재시험 대기 상태가 아니에요"]);
  assert.deepEqual(closureBlockerMessages(["future_reason"]), ["future_reason"]);

  for (const permissions of [issue().permissions, notAssignee]) {
    const record = issue({ permissions, closure_eligibility: { can_close: false, passing_retest_id: null, blockers: ["no_passing_retest"] } });
    assert.deepEqual(closureViewFor(record), { kind: "blocked", reasons: ["통과한 재시험이 아직 없어요"] });
    const html = closeMarkup(record);
    assert.match(html, /아직 종결할 수 없어요/);
    assert.match(html, /통과한 재시험이 아직 없어요/);
    assert.doesNotMatch(html, /<button/);
  }
  const excepted = issue({ closure_eligibility: { can_close: false, passing_retest_id: "210001000001", blockers: ["exception_workstream_active"] } });
  assert.match(closeMarkup(excepted), /진행 중인 예외가 있어요/);
});

test("재시험 대기 전에는 종결 영역이 없다", () => {
  for (const status of ["open", "in_progress"]) {
    const record = issue({ status, closure_eligibility: { can_close: false, passing_retest_id: null, blockers: ["no_passing_retest", "issue_not_in_pending_retest"] } });
    assert.deepEqual(closureViewFor(record), { kind: "none" });
    assert.equal(closeMarkup(record), "");
  }
});

test("인라인 확인 단계는 되돌릴 수 없음을 알리고 2000자 메모를 받는다", () => {
  const html = renderToStaticMarkup(React.createElement(panels.IssueCloseConfirm, {
    issueId: "405540762040", note: "확인", onNoteChange: () => undefined, onCancel: () => undefined, busy: false,
  }));
  assert.match(html, /종결하면 되돌릴 수 없고, 다시 열 수 없습니다/);
  assert.match(html, /<textarea[^>]*maxLength="2000"/);
  assert.match(html, /종결 메모 \(선택\)/);
  assert.match(html, /종결 확정/);
  assert.match(html, />취소</);
  assert.match(html, /2 \/ 2000자/);
  assert.equal(CLOSURE_NOTE_MAX, 2000);
  const busy = renderToStaticMarkup(React.createElement(panels.IssueCloseConfirm, {
    issueId: "405540762040", note: "", onNoteChange: () => undefined, onCancel: () => undefined, busy: true,
  }));
  assert.match(busy, /<fieldset disabled=""/);
  assert.match(busy, /처리 중…/);
});

test("종결된 개선과제는 종결 시각만 보이고 실행 버튼이 없다", () => {
  const record = closedIssue();
  assert.deepEqual(closureViewFor(record), { kind: "closed", closedAt: "2026-10-04T19:04:46.294091Z" });
  const html = closeMarkup(record);
  assert.match(html, /종결된 개선과제/);
  assert.match(html, /<time dateTime="2026-10-04T19:04:46.294091Z">/);
  assert.match(html, /다시 열 수 없습니다/);
  assert.doesNotMatch(html, /<button/);
  // The transition actions (조치 시작·재시험 요청) stay hidden for a closed Issue.
  assert.equal(panels.issueTransitionFor(record), null);
});

test("통과한 재시험이 있으면 재시험 기록 대신 종결 안내를 보인다", () => {
  assert.equal(retestAlreadyPassed(issue()), true);
  assert.equal(retestAlreadyPassed(issue({ closure_eligibility: { can_close: false, passing_retest_id: null, blockers: ["no_passing_retest"] } })), false);
  const assignee = { permissions: { can_read: true, can_execute: true, assignee_id: "010001000001" } };
  assert.equal(panels.retestNotice(issue(), assignee), "통과한 재시험이 있어요. 종결할 수 있습니다.");
  assert.equal(panels.retestNotice(issue({ closure_eligibility: { can_close: false, passing_retest_id: "210001000001", blockers: ["exception_workstream_active"] } }), assignee),
    "통과한 재시험이 있어요. 종결 조건은 위 종결 안내에서 확인하세요.");
  assert.equal(panels.retestNotice(issue(), { permissions: notAssignee }), "통과한 재시험이 있어요. 종결은 개선과제 담당자만 할 수 있습니다.");
  assert.equal(panels.retestNotice(closedIssue(), assignee), "종결된 개선과제에는 재시험을 기록할 수 없습니다.");
});

// -- the request and its failures ----------------------------------------

test("종결 요청은 ETag 형식의 If-Match와 선택 메모를 보낸다", () => {
  assert.deepEqual(closureRequest(issue(), "  재시험 통과 확인  "), {
    path: "/issues/405540762040/closure", body: { note: "재시험 통과 확인" }, headers: { "If-Match": '"3"' },
  });
  assert.deepEqual(closureRequest(issue(), "   ").body, {});
});

test("오류 코드별로 안내하고 409·412는 새로고침한다", () => {
  const notClosable = closureErrorNotice({ status: 409, code: "ISSUE_NOT_CLOSABLE", message: "x", details: { blockers: ["no_passing_retest", "exception_workstream_active"] } });
  assert.deepEqual(notClosable, { message: "지금은 종결할 수 없어요: 통과한 재시험이 아직 없어요, 진행 중인 예외가 있어요 최신 상태로 새로고침했습니다.", refresh: true });
  assert.equal(closureErrorNotice({ status: 409, code: "ISSUE_NOT_CLOSABLE", message: "x" }).message, "지금은 종결할 수 없어요. 최신 상태로 새로고침했습니다.");
  assert.deepEqual(closureErrorNotice({ status: 412, code: "ISSUE_VERSION_MISMATCH", message: "x" }),
    { message: "다른 곳에서 변경되었어요. 새로고침했습니다. 내용을 확인한 뒤 다시 종결하세요.", refresh: true });
  assert.deepEqual(closureErrorNotice({ status: 403, code: "ASSIGNEE_REQUIRED", message: "x" }),
    { message: "개선과제 담당자만 종결할 수 있어요. 담당자를 확인하세요.", refresh: false });
  assert.deepEqual(closureErrorNotice({ status: 409, code: "IDEMPOTENCY_KEY_REUSED", message: "서버 문구" }), { message: "서버 문구", refresh: false });
  assert.deepEqual(closureErrorNotice(new Error("API에 연결할 수 없습니다.")), { message: "API에 연결할 수 없습니다.", refresh: false });
  assert.deepEqual(closureErrorNotice(null), { message: "개선과제를 종결하지 못했습니다.", refresh: false });
});

/** Run `body` with a recording fetch. */
async function withFetch(respond, body) {
  const saved = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, init) => { calls.push({ url, init }); return respond(); };
  try { await body(); } finally { globalThis.fetch = saved; }
  return calls;
}

test("post는 추가 헤더를 보내고, 기존 3인자 호출은 그대로다", async () => {
  const ok = () => new Response(JSON.stringify(closedIssue()), { status: 200, headers: { "Content-Type": "application/json" } });
  const request = closureRequest(issue(), "확인");
  const closing = await withFetch(ok, () => grcApi.post(request.path, request.body, "key-1", request.headers));
  assert.match(closing[0].url, /\/api\/v1\/issues\/405540762040\/closure$/);
  assert.equal(closing[0].init.method, "POST");
  assert.equal(closing[0].init.headers.get("If-Match"), '"3"');
  assert.equal(closing[0].init.headers.get("Idempotency-Key"), "key-1");
  assert.equal(closing[0].init.headers.get("Content-Type"), "application/json");
  assert.equal(closing[0].init.body, JSON.stringify({ note: "확인" }));

  const plain = await withFetch(ok, () => grcApi.post("/issues/405540762040/status-transitions", { to_status: "in_progress" }, "key-2"));
  assert.deepEqual([...plain[0].init.headers.keys()].sort(), ["content-type", "idempotency-key"]);

  // Extra headers cannot replace the idempotency key or the JSON content type.
  const guarded = await withFetch(ok, () => grcApi.post("/x", {}, "key-3", { "Idempotency-Key": "other", "Content-Type": "text/plain" }));
  assert.equal(guarded[0].init.headers.get("Idempotency-Key"), "key-3");
  assert.equal(guarded[0].init.headers.get("Content-Type"), "application/json");
});

test("409 응답의 details.blockers가 오류 객체로 전달된다", async () => {
  const conflict = () => new Response(JSON.stringify({
    status: 409, code: "ISSUE_NOT_CLOSABLE", detail: "종결할 수 없습니다.", details: { blockers: ["issue_not_in_pending_retest"] },
  }), { status: 409, headers: { "Content-Type": "application/problem+json" } });
  let caught;
  await withFetch(conflict, async () => {
    try { await grcApi.post("/issues/405540762040/closure", {}, "key-4", { "If-Match": '"4"' }); } catch (error) { caught = error; }
  });
  assert.equal(caught.status, 409);
  assert.equal(caught.code, "ISSUE_NOT_CLOSABLE");
  assert.equal(caught.message, "종결할 수 없습니다.");
  assert.deepEqual(caught.details, { blockers: ["issue_not_in_pending_retest"] });
  assert.match(closureErrorNotice(caught).message, /재시험 대기 상태가 아니에요/);
});
