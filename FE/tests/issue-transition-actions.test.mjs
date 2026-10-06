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
const { IssueTransitionActions, issueTransitionFor, retestInputsFor, retestResultNotice } = await vite.ssrLoadModule("/components/control-workflow-panels.tsx");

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

test("진행 중 개선과제의 재시험 요청은 기존 검증을 다시 실행하며 기한 입력이 없다", () => {
  assert.equal(issueTransitionFor(issue({ status: "in_progress" })), "pending_retest");
  const html = markup(issue({ status: "in_progress" }));
  assert.match(html, /재시험 요청/);
  assert.match(html, /기존 검증을 바로 한 번 더 실행/);
  assert.doesNotMatch(html, /재시험 기한/);
  assert.doesNotMatch(html, /type="date"/);
  assert.doesNotMatch(html, /조치 시작/);
});

test("재시험 요청 결과 안내는 다시 실행한 검증의 판정을 그대로 알린다", () => {
  const retest = (outcome) => ({ id: "210000000001", issue_id: "400000000001", test_definition_id: "100000000001", outcome, executed_at: "2026-10-06T00:00:00Z", executed_by: "010000000001", conclusion: "fixture", evidence_version_ids: [] });
  assert.match(retestResultNotice(retest("passed")), /통과했습니다\. 이제 개선과제를 종결할 수 있습니다/);
  assert.match(retestResultNotice(retest("failed")), /실패입니다\. 개선과제가 조치 진행 상태로 돌아갔습니다/);
  assert.match(retestResultNotice(retest("inconclusive")), /판정 불가입니다/);
  assert.match(retestResultNotice({ ...retest("passed"), component: "automated", awaiting: "manual" }), /수동 증적 검토도 통과해야/);
  assert.match(retestResultNotice(null), /결과를 직접 기록하세요/);
});

test("수집기가 있는 통제는 재시험 대기에서 수동 결과 대신 검증 재실행만 제공한다", () => {
  const template = (collection_mode) => ({ id: "100000000001", title: "t", revision_no: 1, method: "m", pass_criteria: "p", collection_mode });
  assert.deepEqual(retestInputsFor({ live_verification: true, test_template: null, hybrid_progress: null }), { allowsLiveRetest: true, allowsManualResult: false });
  assert.deepEqual(retestInputsFor({ live_verification: true, test_template: template("manual_upload"), hybrid_progress: null }), { allowsLiveRetest: true, allowsManualResult: false });
  // Hybrid: the automated half re-runs the verification, the manual half stays a recorded review.
  assert.deepEqual(retestInputsFor({ live_verification: true, test_template: template("hybrid_collection"), hybrid_progress: { manual_passed: false, automated_passed: true } }), { allowsLiveRetest: false, allowsManualResult: true });
  assert.deepEqual(retestInputsFor({ live_verification: true, test_template: template("hybrid_collection"), hybrid_progress: { manual_passed: true, automated_passed: false } }), { allowsLiveRetest: true, allowsManualResult: false });
  // No collector: the hand-recorded form stays; an automated template has nothing to run.
  assert.deepEqual(retestInputsFor({ live_verification: false, test_template: template("manual_upload"), hybrid_progress: null }), { allowsLiveRetest: false, allowsManualResult: true });
  assert.deepEqual(retestInputsFor({ live_verification: false, test_template: template("automated_collection"), hybrid_progress: null }), { allowsLiveRetest: false, allowsManualResult: false });
  // The server found no collector after all: fall back to recording by hand.
  assert.deepEqual(retestInputsFor({ live_verification: true, test_template: template("manual_upload"), hybrid_progress: null }, true), { allowsLiveRetest: false, allowsManualResult: true });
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
