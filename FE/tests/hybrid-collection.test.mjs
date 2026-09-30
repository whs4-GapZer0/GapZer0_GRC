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

function reviewMarkup(id, title, domain) {
  return renderToStaticMarkup(React.createElement(ExistingDomainTestReview, { control: { id, title, domain } }));
}

after(async () => {
  await vite.close();
});

for (const controlId of ["AST-C-06", "AST-E-01"]) {
  test(`${controlId}은 수동 증적과 자동 대조를 함께 요구한다`, () => {
    assert.equal(getControlVerificationProfile(controlId).mode, "hybrid");
  });
}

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

test("재시험 입력은 hybrid_collection에 수동 결과와 자동 요청을 모두 제공한다", async () => {
  const panel = await readFile(path.join(frontendRoot, "components/control-workflow-panels.tsx"), "utf8");

  assert.match(panel, /collection_mode === "hybrid_collection"/);
  assert.match(panel, /allowsManualResult/);
  assert.match(panel, /allowsAutomatedRequest/);
  assert.match(panel, /자동 검증 요청/);
});

test("hybrid 통제의 증적별 시험 결과는 자기 도메인 자동 대조와 수동 증적만 표시한다", () => {
  const eol = reviewMarkup("AST-C-06", "소프트웨어 수명주기 관리", "Asset management");
  assert.doesNotMatch(eol, /SCAN-TVM/);
  assert.match(eol, /SCAN-AST-0601/);
  assert.match(eol, /MAN-AST-C-06/);

  const network = reviewMarkup("AST-E-01", "승인된 네트워크 통신·데이터 흐름 표현 유지", "Asset management");
  assert.doesNotMatch(network, /SCAN-TVM/);
  assert.match(network, /SYNC-AST-E0101/);
  assert.match(network, /MAN-AST-E-01/);
});
