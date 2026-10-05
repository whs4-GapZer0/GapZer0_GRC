import assert from "node:assert/strict";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";
import path from "node:path";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const frontendRoot = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const vite = await createServer({ appType: "custom", logLevel: "error", resolve: { alias: { "@": frontendRoot } }, root: frontendRoot });
const { DomainVerificationDashboard, LIVE_BOARD_CONTROL_IDS } = await vite.ssrLoadModule("/components/control-verification-dashboard.tsx");
const { ExistingDomainTestReview } = await vite.ssrLoadModule("/components/existing-domain-test-review.tsx");

after(async () => vite.close());

const control = { id: "PHY-C-01", title: "물리적 접근 통제", domain: "Physical security" };
const observation = {
  source: "ThingsBoard", target: "door-lab-02", reference: "tb:alarm/42", observed_at: "2026-10-01T01:30:00Z",
  judgment: "failed", summary: "반복 인증 실패 경보가 미확인 상태입니다.", finding_id: "TB-42", severity: "high", kind: "alarm", simulated: true,
};

function verification(overrides = {}) {
  return {
    instance_control_id: "090001000001", definition: { description: "fixture", method: "fixture", sample: "fixture", pass_criteria: "fixture" },
    cycle: { evidence_total: 3, passed_count: 1, failed_count: 1, inconclusive_count: 1, status: "improvement_required", latest_tested_at: "2026-10-01T01:00:00Z", next_test_at: "2026-10-15T01:00:00Z" },
    evidence_results: [], live_observations: [observation], ...overrides,
  };
}

test("은서 대상 통제와 기존 실시간 보드만 라이브 관측을 사용한다", () => {
  for (const id of ["CON-C-01", "INF-C-01", "INF-E-01", "IEM-C-01", "IEM-C-04", "IEM-C-05", "IEM-C-06", "IEM-C-07", "PHY-C-01", "TVM-C-01", "SUP-C-02", "SUP-C-06", "SUP-E-04", "AST-C-06", "HRS-C-01"]) assert.ok(LIVE_BOARD_CONTROL_IDS.has(id), id);
  assert.ok(!LIVE_BOARD_CONTROL_IDS.has("SUP-C-01"));
});

test("물리 보드가 실제 원천·참조·시각·상태와 시뮬레이션 표기를 렌더링한다", () => {
  const markup = renderToStaticMarkup(React.createElement(ExistingDomainTestReview, { control, verification: verification() }));
  for (const value of [observation.source, observation.target, "ThingsBoard 알림 · 42", observation.summary, "Finding TB-42", "high", "시뮬레이션", "개선 필요", "2026. 10. 1."]) assert.match(markup, new RegExp(value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  assert.doesNotMatch(markup, /door-hq-01|rds-customer-prod|SCAN-TVM|2 \/ 3|2026-09-27/);
});

test("IEM-C-04는 고정 예시 대신 저장된 Flow Log 관측과 실패 판정을 렌더링한다", () => {
  const flowLog = {
    source: "CloudWatch Logs Insights", target: "AWS Flow Logs", reference: "logs:StartQuery", observed_at: "2026-10-01T01:30:00Z",
    judgment: "failed", summary: "거부 흐름 2건이 승인 임계값 1건을 초과했습니다.", kind: "flow_log",
  };
  const markup = renderToStaticMarkup(React.createElement(ExistingDomainTestReview, {
    control: { id: "IEM-C-04", title: "네트워크 이상 탐지", domain: "Information security event management" },
    verification: verification({ live_observations: [flowLog] }),
  }));

  for (const value of ["네트워크 이상 탐지 검증 매트릭스", flowLog.source, "CloudWatch 로그 분석", flowLog.summary, "개선 필요"]) assert.match(markup, new RegExp(value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  assert.doesNotMatch(markup, /vpc-prod|vnet-customer|48분 수집 공백/);
});

test("연결 미설정과 제공자 사용 불가 상태를 구분한다", () => {
  const props = { control, onRecordTest: () => {} };
  const unconnected = renderToStaticMarkup(React.createElement(DomainVerificationDashboard, { ...props, live: { observations: [], loading: false, error: null, connectionState: "unconnected" } }));
  const unavailable = renderToStaticMarkup(React.createElement(DomainVerificationDashboard, { ...props, live: { observations: [], loading: false, error: null, connectionState: "unavailable" } }));
  assert.match(unconnected, /아직 연결된 실시간 제공자가 없습니다/);
  assert.match(unavailable, /현재 사용할 수 없습니다/);
});

test("자동 스냅샷이 아직 없을 때 화면 열기로 제공자를 재호출하지 않는 상태를 안내한다", () => {
  const markup = renderToStaticMarkup(React.createElement(DomainVerificationDashboard, {
    control,
    onRecordTest: () => {},
    live: { observations: [], loading: false, error: null, snapshotState: "pending" },
  }));
  assert.match(markup, /첫 자동 수집 결과를 기다리고 있습니다/);
  assert.match(markup, /외부 보안 제공자를 다시 호출하지 않으며/);
});

test("사이클은 API 저장값을 사용하고 미구성 상태를 명시한다", () => {
  const actual = renderToStaticMarkup(React.createElement(ExistingDomainTestReview, { control, verification: verification() }));
  assert.match(actual, /1 \/ 3/);
  assert.match(actual, /실패 증적 1건 조치 필요/);
  assert.doesNotMatch(actual, /2 \/ 3|실패 증적 1건 조치 필요.*2026-09-27/);
  const unconfigured = renderToStaticMarkup(React.createElement(ExistingDomainTestReview, { control, verification: verification({ cycle: undefined }) }));
  assert.match(unconfigured, /검증 사이클이 아직 구성되지 않았습니다/);
});

test("hybrid 수동 결과 저장 콜백과 삽입 영역을 수용한다", () => {
  const markup = renderToStaticMarkup(React.createElement(ExistingDomainTestReview, { control: { id: "AST-C-06", title: "수명주기", domain: "Asset management" }, onSaveManualResult: () => {}, afterOverview: React.createElement("p", null, "Control configuration slot") }));
  assert.match(markup, /Control configuration slot/);
  assert.match(markup, /수동 증적 \+ 자동 대조/);
  assert.doesNotMatch(markup, /시험 결과 기록/);
});

test("hybrid 통제는 실제 checklist와 Evidence Version을 선택해 수동 결과를 기록한다", () => {
  const hybrid = verification({
    definition: {
      description: "fixture", method: "manual + connector", sample: "fixture", pass_criteria: "fixture",
      collection_mode: "hybrid_collection",
      manual_checklist: [{ question_id: "SUP-E-04-O-01", perspective: "Operating Effectiveness", question: "공급망 성과 검토 기록이 있는가?" }],
    },
    manual_evidence_versions: [{ id: "120001000001", title: "공급망 검토", version_no: 1, submitted_at: "2026-10-01T01:00:00Z", evidence_reference: "supplier-review.pdf" }],
  });
  const markup = renderToStaticMarkup(React.createElement(ExistingDomainTestReview, {
    control: { id: "SUP-E-04", title: "공급망 성과", domain: "Supplier relationships security" },
    verification: hybrid,
    onSaveManualResult: async () => {},
  }));
  for (const value of ["수동 증적 시험", "SUP-E-04-O-01", "공급망 성과 검토 기록이 있는가?", "공급망 검토", "Evidence Version을 선택하세요", "불변 시험 결과"]) assert.match(markup, new RegExp(value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  assert.doesNotMatch(markup, /MAN-SUP-E-04/);
});
