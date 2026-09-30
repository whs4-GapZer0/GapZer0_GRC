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
const { LiveTestReview } = await vite.ssrLoadModule("/components/live-test-review.tsx");

after(async () => {
  await vite.close();
});

const observedAt = "2026-09-30T04:30:00Z";
const observation = (source, target, reference, judgment, summary) => ({
  source,
  target,
  reference,
  observed_at: observedAt,
  judgment,
  summary,
});

// Test-only API response fixture. It is intentionally kept out of product data.
const verification = {
  instance_control_id: "090001000001",
  definition: {
    description: "실제 제공자 조회 결과를 표시합니다.",
    method: "자동 API 조회",
    sample: "연결된 대상 전체",
    pass_criteria: "통제 기준을 충족해야 합니다.",
  },
  cycle: {
    evidence_total: 0,
    passed_count: 0,
    failed_count: 0,
    inconclusive_count: 0,
    status: "operating",
    latest_tested_at: null,
    next_test_at: null,
  },
  evidence_results: [],
  live_observations: [
    observation("AWS S3 API", "fixture-secure-bucket", "s3://fixture-secure-bucket", "passed", "공개 접근 차단과 기본 암호화가 적용되었습니다."),
    observation("AWS EC2 Security Groups", "fixture-web-sg", "ec2:security-group/sg-fixture", "failed", "인터넷 전체에 관리 포트가 열려 있습니다."),
    observation("AWS IAM Credential Report", "fixture-admin", "iam:GetCredentialReport", "passed", "MFA가 활성화되었습니다."),
    observation("Microsoft Graph", "fixture-admin@example.test", "/applications/fixture-app", "inconclusive", "읽기 권한 또는 토큰이 유효하지 않습니다."),
    observation("GitHub REST API", "fixture-owner/fixture-repository:main", "https://api.github.com/repos/fixture-owner/fixture-repository/branches/main/protection", "passed", "기본 브랜치 보호가 적용되어 있습니다."),
    observation("GitHub Actions", "fixture release workflow", "https://github.com/fixture-owner/fixture-repository/actions/runs/42", "failed", "최근 워크플로가 실패했습니다."),
  ],
};

function renderReview() {
  return renderToStaticMarkup(React.createElement(LiveTestReview, {
    error: null,
    loading: false,
    onRefresh: () => {},
    verification,
  }));
}

test("실시간 Test & Review가 API observation의 출처·대상·수집 시각·판정·원본 참조를 렌더링한다", () => {
  const markup = renderReview();
  const formattedTime = new Intl.DateTimeFormat("ko-KR", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Seoul",
  }).format(new Date(observedAt));

  for (const item of verification.live_observations) {
    assert.ok(markup.includes(item.source), `source is missing: ${item.source}`);
    assert.ok(markup.includes(item.target), `target is missing: ${item.target}`);
    assert.ok(markup.includes(item.reference), `reference is missing: ${item.reference}`);
    assert.ok(markup.includes(item.summary), `summary is missing: ${item.summary}`);
  }
  assert.ok(markup.includes(`수집: ${formattedTime}`), "observed_at is not rendered in Asia/Seoul time");
});

test("통과·실패·평가 불가 판정은 서로 다른 badge variant로 표시된다", () => {
  const markup = renderReview();

  for (const [label, variant] of [["통과", "secondary"], ["실패", "destructive"], ["평가 불가", "outline"]]) {
    assert.match(markup, new RegExp(`<span data-slot="badge" data-variant="${variant}"[^>]*>${label}</span>`));
  }
  assert.match(markup, /검증 사이클/);
  assert.match(markup, /저장된 증적별 시험 결과/);
});

test("Prowler 가져오기 영역은 실시간 조회와 검증 사이클 다음에 표시된다", () => {
  const markup = renderToStaticMarkup(React.createElement(LiveTestReview, {
    afterOverview: React.createElement("div", null, "Prowler import slot"),
    error: null,
    loading: false,
    onRefresh: () => {},
    verification,
  }));

  assert.ok(markup.indexOf("검증 사이클") < markup.indexOf("Prowler import slot"));
  assert.ok(markup.indexOf("Prowler import slot") < markup.indexOf("저장된 증적별 시험 결과"));
});

test("통제 상세 Test & Review 탭은 실제 verification endpoint와 화면을 연결한다", async () => {
  const detailPage = await readFile(path.join(frontendRoot, "components/control-item-detail-page.tsx"), "utf8");

  assert.match(detailPage, /getInstanceControlVerification\(instanceControlId, controller\.signal\)/);
  assert.match(detailPage, /<LiveTestReview afterOverview=\{<ProwlerEvidenceImport instanceControlId=\{instanceControlId\} key=\{instanceControlId\} onImported=\{refreshVerification\} \/>\}/);
});
