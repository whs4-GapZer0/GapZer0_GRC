import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";
import path from "node:path";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";
import { buildOverviewCard, overviewFallsBack } from "../lib/instance-overview-model.ts";
import { compliancePercent } from "../lib/instance-display.ts";

const AS_OF = "2026-10-04T18:14:52.411607Z";

/** The PR1 local response: 74 controls, one manual pass with evidence, one automated pass, one failure past its retest due date. */
function overview(overrides = {}) {
  return {
    instance: { id: "035474419432", name: "Integration scope", type: "legal_entity", status: "active", owner_id: "010001000001" },
    as_of: AS_OF,
    linked_instance_controls: { total: 74, healthy: 2, needs_attention: 72, testing: 0 },
    // The API still returns coverage, evidence and issue counts; the card no longer shows them.
    coverage: { as_of: AS_OF, calculation_version: "usable-evidence-v1", metrics: [{
      name: "usable_evidence_control_coverage", numerator: 1, denominator: 70, excluded_count: 4,
      exclusions: ["GOV-C-04 (096525840722): automated_collection"], note: "fixture",
    }] },
    compliance: { as_of: AS_OF, calculation_version: "latest-effective-v1", numerator: 2, denominator: 74, passed: 2, failed: 1, untested: 71, approved_exceptions: 0 },
    evidence: { due: 0, overdue: 0, approved: 1 },
    tests: { passed: 2, failed: 1, pending: 71, retest_due: 1 },
    issues: { open: 1, high_critical: 1, active_exceptions: 0 },
    ...overrides,
  };
}

const values = (items) => Object.fromEntries(items.map((item) => [item.key, item.value]));

test("응답 값이 카드 표시값으로 그대로 옮겨진다", () => {
  const card = buildOverviewCard(overview());
  assert.deepEqual(card.passRate, { numerator: 2, denominator: 74 });
  assert.equal(card.controls, 74);
  assert.deepEqual(values(card.states), { healthy: 2, needs_attention: 72, testing: 0 });
  assert.deepEqual(card.states.map((item) => item.label), ["정상", "주의 필요", "테스트 중"]);
  assert.deepEqual(values(card.tests), { passed: 2, failed: 1, pending: 71 });
  assert.equal(card.retestDue, 1);
  // Coverage, evidence and issue counts are not part of the card model any more.
  assert.deepEqual(Object.keys(card).sort(), ["controls", "passRate", "retestDue", "states", "tests"]);
});

test("운영 상태 세 칸의 합은 통제 수와 같다", () => {
  for (const linked of [
    { total: 74, healthy: 2, needs_attention: 72, testing: 0 },
    { total: 10, healthy: 3, needs_attention: 4, testing: 3 },
  ]) {
    const card = buildOverviewCard(overview({ linked_instance_controls: linked }));
    assert.equal(card.states.reduce((sum, item) => sum + item.value, 0), card.controls);
  }
});

test("모든 값이 0이어도 카드가 만들어진다", () => {
  const zero = overview({
    linked_instance_controls: { total: 0, healthy: 0, needs_attention: 0, testing: 0 },
    compliance: { as_of: AS_OF, calculation_version: "v", numerator: 0, denominator: 0, passed: 0, failed: 0, untested: 0, approved_exceptions: 0 },
    tests: { passed: 0, failed: 0, pending: 0, retest_due: 0 },
  });
  const card = buildOverviewCard(zero);
  assert.equal(card.controls, 0);
  assert.ok([...card.states, ...card.tests].every((item) => item.value === 0));
});

test("시험 통과율은 기존 compliancePercent 반올림을 따른다", () => {
  assert.equal(compliancePercent({ numerator: 2, denominator: 3 }), 67);
  assert.equal(compliancePercent({ numerator: 2, denominator: 74 }), 3);
});

test("501과 503만 기존 요약 한 줄로 폴백한다", () => {
  assert.equal(overviewFallsBack({ status: 501, code: "OVERVIEW_POSTGRES_REQUIRED" }), true);
  assert.equal(overviewFallsBack({ status: 503 }), true);
  for (const error of [{ status: 404 }, { status: 500 }, new Error("API에 연결할 수 없습니다."), null, undefined, "501"]) {
    assert.equal(overviewFallsBack(error), false);
  }
});

const frontendRoot = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const vite = await createServer({ appType: "custom", logLevel: "error", resolve: { alias: { "@": frontendRoot } }, root: frontendRoot });
const { InstanceOverviewCard, InstanceSummaryLine } = await vite.ssrLoadModule("/components/instance-overview-card.tsx");
const { AssignmentView } = await vite.ssrLoadModule("/components/assignment-editor.tsx");
after(async () => { await vite.close(); });

const renderOverview = () => renderToStaticMarkup(React.createElement(InstanceOverviewCard, { overview: overview(), assignmentPath: "/instances/035474419432" }));

test("카드는 두 축을 다른 라벨로 보이고 예외 개수는 보이지 않는다", () => {
  const html = renderOverview();
  for (const text of ["시험 통과율", "최신 시험 결과 기준", "운영 상태", "시험 결과와 별개", "정상", "주의 필요", "테스트 중", "시험 현황", "미결", "재시험 필요"]) {
    assert.match(html, new RegExp(text), text);
  }
  assert.match(html, /aria-label="시험 통과율 3%"/);
  assert.match(html, /aria-label="통제 74개"/);
  assert.match(html, /aria-label="주의 필요 72개"/);
  assert.match(html, /aria-label="실패 1개"/);
  assert.doesNotMatch(html, /예외/);
});

test("증적 보유율·증적 현황·Issue 카드는 그리지 않는다", () => {
  const html = renderOverview();
  for (const label of ["증적 보유율", "증적 현황", "Issue", "Issue 현황"]) {
    assert.doesNotMatch(html, new RegExp(`aria-label="${label}"`), label);
  }
  for (const text of ["자동 수집 4개 제외", "제출 대기 요청", "기한 초과 요청", "사용 가능 증적", "열린 Issue", "높음·치명"]) {
    assert.ok(!html.includes(text), text);
  }
  // The footnote stays exactly as it was.
  assert.ok(html.includes("시험 통과율은 최신 시험 결과 기준이며 법적 준수 판정이 아닙니다. 운영 상태는 증적·Issue·재시험 기한을 함께 반영한 현재 상태입니다."));
});

test("담당자 칸은 2행의 운영 상태·시험 현황 다음에 한 번만 있다", () => {
  const html = renderOverview();
  const tiles = html.slice(html.indexOf('aria-label="운영 상태"'));
  const order = ['aria-label="운영 상태"', 'aria-label="시험 현황"', 'aria-label="업무 담당자"'].map((label) => tiles.indexOf(label));
  assert.ok(order[0] === 0 && order[1] > order[0] && order[2] > order[1], `tile order: ${order}`);
  assert.equal(html.split('aria-label="업무 담당자"').length - 1, 1);
  // The second row has exactly these three tiles: the assignee tile closes the grid before the footnote.
  const row = html.slice(html.indexOf('<div class="grid gap-4 md:grid-cols-2 xl:grid-cols-3">'), html.indexOf("시험 통과율은 최신 시험 결과 기준이며"));
  assert.equal((row.match(/<section /g) ?? []).length, 3);
});

const actors = [{ id: "010001000001", display_name: "김대리" }, { id: "010001000002", display_name: "이과장" }];
const view = (permissions) => renderToStaticMarkup(React.createElement(AssignmentView, {
  permissions, actors, selected: "", onSelect: () => {}, onAssign: () => {}, busy: false, error: "", layout: "stacked",
}));

test("현재 담당자에게만 새 담당자 선택과 담당자 변경 버튼이 보인다", () => {
  const assignee = view({ can_read: true, can_execute: true, assignee_id: "010001000001" });
  assert.match(assignee, /담당자: 김대리/);
  assert.match(assignee, /모든 사용자가 조회할 수 있습니다\. 실행과 담당자 변경은 현재 담당자만 가능합니다\./);
  assert.match(assignee, /새 담당자 선택/);
  assert.match(assignee, />담당자 변경<\/button>/);
  // Stacked for the narrow tile: the selector fills the tile width.
  assert.match(assignee, /flex min-w-0 flex-col gap-2/);

  const other = view({ can_read: true, can_execute: false, assignee_id: "010001000001" });
  assert.match(other, /담당자: 김대리/);
  assert.match(other, /현재 담당자만 가능합니다/);
  assert.doesNotMatch(other, /새 담당자 선택/);
  assert.doesNotMatch(other, /담당자 변경<\/button>/);
});

test("오버뷰가 있으면 페이지는 담당자 카드를 따로 붙이지 않는다", async () => {
  const page = await readFile(path.join(frontendRoot, "app/instances/[instanceId]/page.tsx"), "utf8");
  assert.match(page, /<InstanceOverviewCard overview=\{overview\} assignmentPath=\{"\/instances\/" \+ instanceId\} \/>/);
  // The standalone card remains only in the summary-line fallback branch.
  assert.equal(page.split("<AssignmentEditor ").length - 1, 1);
  assert.match(page, /overview \? <InstanceOverviewCard[^\n]*: <>\s*\{instance\.instance_summary[^\n]*\n\s*<AssignmentEditor path=/);
});

test("폴백 한 줄은 기존 문구 그대로다", () => {
  const html = renderToStaticMarkup(React.createElement(InstanceSummaryLine, { summary: {
    as_of: AS_OF, total_common_controls: 35, provisioned_instance_controls: 35, open_issues: 0,
    compliance: { as_of: AS_OF, calculation_version: "v", numerator: 25, denominator: 35, passed: 25, failed: 6, untested: 4, approved_exceptions: 0 },
  } }));
  assert.match(html, /준수율 71% · 통제 35개 · Fail 6개/);
});
