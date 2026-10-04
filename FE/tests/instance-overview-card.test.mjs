import assert from "node:assert/strict";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";
import path from "node:path";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";
import { buildOverviewCard, overviewFallsBack, rateLabel, USABLE_EVIDENCE_CONTROL_COVERAGE } from "../lib/instance-overview-model.ts";
import { compliancePercent } from "../lib/instance-display.ts";

const AS_OF = "2026-10-04T18:14:52.411607Z";

/** The PR1 local response: 74 controls, one manual pass with evidence, one automated pass, one failure past its retest due date. */
function overview(overrides = {}) {
  return {
    instance: { id: "035474419432", name: "Integration scope", type: "legal_entity", status: "active", owner_id: "010001000001" },
    as_of: AS_OF,
    linked_instance_controls: { total: 74, healthy: 2, needs_attention: 72, testing: 0 },
    coverage: { as_of: AS_OF, calculation_version: "usable-evidence-v1", metrics: [{
      name: USABLE_EVIDENCE_CONTROL_COVERAGE, numerator: 1, denominator: 70, excluded_count: 4,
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
  assert.deepEqual(card.coverage, { label: "1%", numerator: 1, denominator: 70, excludedCount: 4 });
  assert.deepEqual(values(card.evidence), { due: 0, overdue: 0, approved: 1 });
  assert.deepEqual(values(card.issues), { open: 1, high_critical: 1 });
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

test("분모가 0이면 비율은 '-'이고 0으로 나누지 않는다", () => {
  assert.equal(rateLabel(0, 0), "-");
  const card = buildOverviewCard(overview({ coverage: { as_of: AS_OF, calculation_version: "v", metrics: [{
    name: USABLE_EVIDENCE_CONTROL_COVERAGE, numerator: 0, denominator: 0, excluded_count: 74, exclusions: [],
  }] } }));
  assert.equal(card.coverage.label, "-");
  assert.equal(card.coverage.excludedCount, 74);
  assert.equal(buildOverviewCard(overview({ coverage: { as_of: AS_OF, calculation_version: "v", metrics: [] } })).coverage, null);
});

test("제외된 자동 수집 통제가 없으면 제외 수는 0이다", () => {
  const card = buildOverviewCard(overview({ coverage: { as_of: AS_OF, calculation_version: "v", metrics: [{
    name: USABLE_EVIDENCE_CONTROL_COVERAGE, numerator: 3, denominator: 4, excluded_count: 0, exclusions: [],
  }] } }));
  assert.deepEqual(card.coverage, { label: "75%", numerator: 3, denominator: 4, excludedCount: 0 });
});

test("모든 값이 0이어도 카드가 만들어진다", () => {
  const zero = overview({
    linked_instance_controls: { total: 0, healthy: 0, needs_attention: 0, testing: 0 },
    coverage: { as_of: AS_OF, calculation_version: "v", metrics: [{ name: USABLE_EVIDENCE_CONTROL_COVERAGE, numerator: 0, denominator: 0, excluded_count: 0, exclusions: [] }] },
    compliance: { as_of: AS_OF, calculation_version: "v", numerator: 0, denominator: 0, passed: 0, failed: 0, untested: 0, approved_exceptions: 0 },
    evidence: { due: 0, overdue: 0, approved: 0 },
    tests: { passed: 0, failed: 0, pending: 0, retest_due: 0 },
    issues: { open: 0, high_critical: 0, active_exceptions: 0 },
  });
  const card = buildOverviewCard(zero);
  assert.equal(card.controls, 0);
  assert.equal(card.coverage.label, "-");
  assert.ok([...card.states, ...card.tests, ...card.evidence, ...card.issues].every((item) => item.value === 0));
});

test("퍼센트는 반올림한다", () => {
  assert.equal(rateLabel(1, 3), "33%");
  assert.equal(rateLabel(2, 3), "67%");
  assert.equal(rateLabel(1, 200), "1%");
  assert.equal(rateLabel(1, 201), "0%");
  // The pass rate keeps the existing compliancePercent rounding.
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
after(async () => { await vite.close(); });

test("카드는 두 축을 다른 라벨로 보이고 예외 개수는 보이지 않는다", () => {
  const html = renderToStaticMarkup(React.createElement(InstanceOverviewCard, { overview: overview() }));
  for (const text of ["시험 통과율", "최신 시험 결과 기준", "운영 상태", "시험 결과와 별개", "정상", "주의 필요", "테스트 중", "시험 현황", "미결", "재시험 필요", "증적 보유율", "자동 수집 4개 제외", "증적 현황", "열린 Issue", "높음·치명"]) {
    assert.match(html, new RegExp(text), text);
  }
  assert.match(html, /aria-label="시험 통과율 3%"/);
  assert.match(html, /aria-label="통제 74개"/);
  assert.match(html, /aria-label="주의 필요 72개"/);
  assert.match(html, /aria-label="실패 1개"/);
  assert.doesNotMatch(html, /예외/);
});

test("폴백 한 줄은 기존 문구 그대로다", () => {
  const html = renderToStaticMarkup(React.createElement(InstanceSummaryLine, { summary: {
    as_of: AS_OF, total_common_controls: 35, provisioned_instance_controls: 35, open_issues: 0,
    compliance: { as_of: AS_OF, calculation_version: "v", numerator: 25, denominator: 35, passed: 25, failed: 6, untested: 4, approved_exceptions: 0 },
  } }));
  assert.match(html, /준수율 71% · 통제 35개 · Fail 6개/);
});
