import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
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
const { DomainVerificationDashboard, getControlVerificationProfile } = await vite.ssrLoadModule("/components/control-verification-dashboard.tsx");
const { ExistingDomainTestReview } = await vite.ssrLoadModule("/components/existing-domain-test-review.tsx");
const { describeSourceReference } = await vite.ssrLoadModule("/lib/source-reference-display.ts");

function reviewMarkup(id, title, domain, props = {}) {
  return renderToStaticMarkup(React.createElement(ExistingDomainTestReview, { control: { id, title, domain }, ...props }));
}

function verificationWith(observations, evidenceResults = []) {
  return {
    instance_control_id: "090001000001",
    definition: { description: "fixture", method: "fixture", sample: "fixture", pass_criteria: "fixture" },
    cycle: { evidence_total: evidenceResults.length, passed_count: 0, failed_count: 0, inconclusive_count: 0, status: "operating", latest_tested_at: null, next_test_at: null },
    evidence_results: evidenceResults,
    live_observations: observations,
  };
}

function observation(source, target, reference, judgment, summary) {
  return { source, target, reference, observed_at: "2026-09-30T01:00:00Z", judgment, summary };
}

after(async () => {
  await vite.close();
});

for (const controlId of ["AST-C-06", "AST-E-01"]) {
  test(`${controlId}은 수동 증적과 자동 대조를 함께 요구한다`, () => {
    assert.equal(getControlVerificationProfile(controlId).mode, "hybrid");
  });
}

test("노션 항목별 주기는 주간·월간·이벤트 주기를 일반 일일 주기로 바꾸지 않는다", () => {
  assert.equal(getControlVerificationProfile("INF-C-01").schedule, "커밋·배포 시마다(CI 연동) + 주 1회 전체 스캔");
  assert.equal(getControlVerificationProfile("SUP-C-06").schedule, "월 1회");
  assert.equal(getControlVerificationProfile("SUP-C-02", "event_driven").schedule, "이벤트 발생 시");
  assert.equal(getControlVerificationProfile("ISA-C-01", "quarterly").schedule, "분기 1회");
});

test("HRS-C-01/02는 외부 HR·LMS가 아닌 Google Sheets 관리대장을 원천으로 표시한다", () => {
  for (const controlId of ["HRS-C-01", "HRS-C-02"]) {
    const profile = getControlVerificationProfile(controlId);
    assert.match(profile.sources, /Google Sheets 관리대장 · Drive 문서/);
    assert.doesNotMatch(profile.sources, /Moodle|HRIS|LMS/);
  }
});

test("IAM-E-01은 Entra 관측과 승인된 신원 기록만 표시하고 퇴역 HRIS를 노출하지 않는다", () => {
  const profile = getControlVerificationProfile("IAM-E-01");
  assert.match(profile.sources, /Microsoft Entra ID · 승인된 신원 확인 대장/);
  assert.doesNotMatch(profile.sources, /HRIS/);

  const item = observation(
    "Microsoft Graph Users",
    "user@example.test",
    "/users?$select=id,userPrincipalName,employeeId,accountEnabled",
    "passed",
    "활성 계정에 고유 UPN이 있고 승인된 신원 기록으로 연결을 추적할 수 있습니다.",
  );
  const verification = verificationWith([item]);
  verification.definition = { ...verification.definition, collection_mode: "automated_collection" };
  const markup = reviewMarkup("IAM-E-01", "신원·자격증명 연결", "Identity and access", { verification });

  assert.match(markup, /신원·자격증명 연결 검증 매트릭스/);
  assert.ok(markup.includes(item.source), "Microsoft Graph 관측이 표시되어야 합니다.");
  assert.doesNotMatch(markup, /HRIS|EMP-0142|EMP-0211/);
});

test("AST-C-06 화면은 수동 수명주기 증적과 자동 Trivy 대조를 함께 표시한다", () => {
  const markup = renderToStaticMarkup(React.createElement(DomainVerificationDashboard, {
    control: { id: "AST-C-06", title: "소프트웨어 수명주기 관리", domain: "Asset management" },
    onRecordTest: () => {},
  }));

  assert.match(markup, /수동 증적 \+ 자동 대조/);
  assert.match(markup, /취약점스캐너\(Trivy\)/);
  assert.match(markup, /소프트웨어_수명주기_패치기록\.xlsx/);
  assert.match(markup, /제출 증적 검토/);
});

test("재시험 입력은 hybrid_collection에 수동 결과와 기존 검증 재실행을 모두 제공한다", async () => {
  const panel = await readFile(path.join(frontendRoot, "components/control-workflow-panels.tsx"), "utf8");

  assert.match(panel, /collection_mode === "hybrid_collection"/);
  assert.match(panel, /allowsManualResult/);
  assert.match(panel, /allowsLiveRetest/);
  assert.match(panel, /runLiveRetest/);
  // The worker-queued request is no longer offered; a retest re-runs the existing verification now.
  assert.doesNotMatch(panel, /requestAutomation|post<AutomatedRetestRequest>/);
});

test("hybrid 통제의 증적별 시험 결과는 저장된 불변 시험 결과만 표시한다", () => {
  const stored = [{
    evidence_version_id: "120000000009",
    evidence_reference: "live-verification-AST-C-06.json",
    evidence_title: "AST-C-06 자동 Test & Review 스냅샷",
    submitted_by: { id: "010000000000", display_name: "System" },
    tested_at: "2026-09-30T01:00:00Z",
    judgment: "failed",
    finding_summary: "자동 Test & Review 스냅샷: 1건 (failed)",
    retest_due_at: null,
  }];
  const eol = reviewMarkup("AST-C-06", "소프트웨어 수명주기 관리", "Asset management", { verification: verificationWith([], stored) });
  assert.doesNotMatch(eol, /SCAN-TVM/);
  assert.match(eol, /120000000009/);
  assert.doesNotMatch(eol, /MAN-AST-C-06/);

  const network = reviewMarkup("AST-E-01", "승인된 네트워크 통신·데이터 흐름 표현 유지", "Asset management");
  assert.doesNotMatch(network, /SCAN-TVM/);
  assert.doesNotMatch(network, /MAN-AST-E-01/);
});

const liveBoards = [
  ["AST-C-06", "Asset management", observation("Trivy", "api:1.4", "s3://reports/trivy.json#api:1.4", "failed", "debian 9.13은(는) 지원이 종료된(EOSL) 운영체제입니다.")],
  ["AST-E-01", "Asset management", observation("AWS EC2 Network ACL", "acl-default", "ec2:network-acl/acl-default", "failed", "인터넷 전체에서 관리 포트 22, 3389 인바운드를 허용합니다.")],
  ["HRS-C-01", "Human resource security", observation("Google Sheets", "퇴직자 계정·권한 회수", "https://drive.example/05_인원·권한_관리대장.xlsx#range=A4", "failed", "[규칙 31] 4행: 계정 회수일이 비어 있습니다.")],
  ["HRS-C-02", "Human resource security", observation("Google Sheets", "필수 보안교육 이수", "https://drive.example/05_인원·권한_관리대장.xlsx#range=A7", "passed", "[규칙 32] 7행 검사, 위반 0건")],
];

for (const [controlId, domain, item] of liveBoards) {
  test(`${controlId} 보드는 하드코딩 예시 대신 live_observations를 렌더링한다`, () => {
    const markup = reviewMarkup(controlId, controlId, domain, { verification: verificationWith([item]) });

    assert.doesNotMatch(markup, /EMP-0142|EMP-0189|EMP-0211|openssl|rds-customer-prod|ec2-batch-worker/);
    assert.ok(markup.includes(item.target), "target은 매트릭스 행 이름");
    assert.ok(markup.includes(item.summary), "summary는 판정 근거");
    assert.ok(markup.includes(describeSourceReference(item.reference, { source: item.source }).label), "출처는 원본 참조의 읽기 쉬운 이름");
    assert.ok(markup.includes(item.source), "source는 수집 원천");
    assert.match(markup, item.judgment === "failed" ? /개선 필요/ : /통과/);
  });

  test(`${controlId} 보드는 관측 결과가 없으면 빈 상태 문구를 표시한다`, () => {
    // Same wording as LiveTestReview: a published source contract vs none at all.
    const empty = reviewMarkup(controlId, controlId, domain, { verification: verificationWith([]) });
    assert.match(empty, /이 통제에는 발행된 실시간 제공자 원천이 없습니다/);

    const sourced = verificationWith([]);
    sourced.definition = { ...sourced.definition, method: "원천 대조", sample: "대상 전체", pass_criteria: "실패 없음", required_sources: [{ source: "Fixture Provider", reference: "fixture:read" }] };
    const awaiting = reviewMarkup(controlId, controlId, domain, { verification: sourced });
    assert.match(awaiting, /검증 원천은 정의되어 있지만, 구성된 제공자가 아직 수집 결과를 반환하지 않았습니다/);
    assert.match(awaiting, /aria-label="검증 원천"/);
    assert.ok(awaiting.includes("Fixture Provider") && awaiting.includes("Fixture Provider · 조회 기록"), "required_sources 배지");
    for (const value of ["시험 방법", "표본", "통과 기준", "원천 대조", "대상 전체", "실패 없음"]) assert.ok(!awaiting.includes(value), `제거한 시험 정의 카드: ${value}`);

    const loading = reviewMarkup(controlId, controlId, domain, { verificationLoading: true });
    assert.match(loading, /실제 보안 제공자 결과를 조회하고 있습니다/);
  });
}
