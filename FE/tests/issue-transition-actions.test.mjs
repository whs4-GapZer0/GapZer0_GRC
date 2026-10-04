import assert from "node:assert/strict";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";
import path from "node:path";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const frontendRoot = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const vite = await createServer({
  appType: "custom",
  logLevel: "error",
  resolve: { alias: { "@": frontendRoot } },
  root: frontendRoot,
});
const { IssueTransitionActions, issueTransitionFor } = await vite.ssrLoadModule("/components/control-workflow-panels.tsx");

after(async () => {
  await vite.close();
});

function issue(overrides = {}) {
  return {
    id: "400000000001", instance_control_id: "090001000001", alert_id: "300000000001",
    title: "fixture", description: "fixture", owner_id: "010000000001",
    owner: { id: "010000000001", display_name: "담당자" }, due_at: null,
    status: "open", workstream: "remediation", created_at: "2026-10-04T00:00:00Z",
    instance_control: { id: "090001000001", name: "fixture", instance_name: "fixture", common_control: { id: "080000000001", control_key: "GOV-C-01", title: "fixture", domain: "Governance" } },
    closure_eligibility: { can_close: false, passing_retest_id: null, blockers: [] },
    permissions: { can_read: true, can_execute: true, assignee_id: "010000000001" },
    ...overrides,
  };
}

function markup(record) {
  return renderToStaticMarkup(React.createElement(IssueTransitionActions, { issue: record, onTransitioned: async () => undefined }));
}

test("담당자는 open 개선과제에서 조치 시작만 할 수 있다", () => {
  assert.equal(issueTransitionFor(issue()), "in_progress");
  const html = markup(issue());
  assert.match(html, /조치 시작/);
  assert.doesNotMatch(html, /재시험 요청/);
  assert.doesNotMatch(html, /재시험 기한/);
});

test("진행 중 개선과제에서는 선택 기한과 함께 재시험을 요청한다", () => {
  assert.equal(issueTransitionFor(issue({ status: "in_progress" })), "pending_retest");
  const html = markup(issue({ status: "in_progress" }));
  assert.match(html, /재시험 요청/);
  assert.match(html, /재시험 기한 \(선택\)/);
  assert.match(html, /type="date"/);
  assert.match(html, /7일 뒤/);
  assert.doesNotMatch(html, /조치 시작/);
});

test("재시험 대기·종결 상태에는 새 전환 버튼이 없다", () => {
  for (const status of ["pending_retest", "closed"]) {
    assert.equal(issueTransitionFor(issue({ status })), null);
    assert.equal(markup(issue({ status })), "");
  }
});

test("담당자가 아니거나 예외 검토 중이면 전환 버튼을 숨긴다", () => {
  const cases = [
    issue({ permissions: { can_read: true, can_execute: false, assignee_id: "010000000002" } }),
    issue({ permissions: undefined }),
    issue({ workstream: "exception_review" }),
    issue({ status: "in_progress", workstream: "exception_review" }),
  ];
  for (const record of cases) {
    assert.equal(issueTransitionFor(record), null);
    assert.equal(markup(record), "");
  }
});
