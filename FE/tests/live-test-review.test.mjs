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
const { StatusBadge } = await vite.ssrLoadModule("/components/status-badge.tsx");
const { IamComparisonRules, buildIamC01Policy } = await vite.ssrLoadModule("/components/iam-comparison-rules.tsx");
const { NetBoxNetworkBaselineSummary } = await vite.ssrLoadModule("/components/netbox-network-baseline-summary.tsx");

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
    required_sources: [
      { source: "Identity proofing register", reference: "evidence:identity-proofing-register" },
      { source: "Microsoft Graph Users", reference: "/users?$select=id,userPrincipalName,employeeId,accountEnabled" },
    ],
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
    onMaterializeFailure: () => {},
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

test("브랜치별 CI/CD 관측은 branch·commit·run provenance를 함께 렌더링한다", () => {
  const branch = "codex/app-e01-evidence-bundle";
  const commit = "652e552ccd7619fa5ab2b3b4bf8bde84f911960d";
  const markup = renderToStaticMarkup(React.createElement(LiveTestReview, {
    error: null,
    loading: false,
    onRefresh: () => {},
    verification: {
      ...verification,
      live_observations: [{
        ...observation("GitHub Actions Trivy", `fixture-owner/fixture-repository:${branch}`, "https://github.com/fixture-owner/fixture-repository/actions/runs/43", "failed", "대상 커밋의 Trivy 보고서에 Critical finding 6건이 있습니다."),
        branch,
        commit_sha: commit,
        workflow_run_id: "43",
      }],
    },
  }));

  assert.match(markup, new RegExp(`브랜치: ${branch}`));
  assert.match(markup, new RegExp(commit.slice(0, 12)));
  assert.match(markup, /run 43/);
});

test("통과·실패·평가 불가는 통제 목록과 같은 색상 상태 및 아이콘으로 구분된다", () => {
  const markup = renderReview();

  for (const [label, judgment, icon] of [["통과", "passed", "circle-check"], ["실패", "failed", "circle-x"], ["평가 불가", "inconclusive", "circle-question-mark"]]) {
    const badge = renderToStaticMarkup(React.createElement(StatusBadge, { status: label }));
    assert.match(badge, /control-judgment-badge/);
    assert.match(badge, new RegExp(`data-judgment="${judgment}"`));
    assert.match(badge, new RegExp(`lucide-${icon}`));
    assert.match(badge, /aria-hidden="true"/);
    assert.ok(badge.endsWith(`${label}</span>`));
    assert.ok(markup.includes(badge), `${label} 배지는 관측 결과에도 동일하게 적용되어야 합니다.`);
  }
  assert.match(markup, /검증 사이클/);
  assert.match(markup, /저장된 증적별 시험 결과/);
});

test("자동 통제는 관측 결과와 분리해 발행된 검증 원천을 표시한다", () => {
  const markup = renderReview();

  assert.match(markup, /검증 원천/);
  assert.match(markup, /수집 결과와 별도로, 이 통제에서 확인해야 하는 원천입니다/);
  for (const source of verification.definition.required_sources) {
    assert.ok(markup.includes(source.source), `required source is missing: ${source.source}`);
    assert.ok(markup.includes(source.reference.replace("&", "&amp;")), `required reference is missing: ${source.reference}`);
  }
});

test("SNS-C-01의 NetBox 기준선 요약은 저장된 VPC별 승인값과 설정 방식을 표시한다", () => {
  const baseline = observation(
    "NetBox network baseline",
    "vpc-0123",
    "netbox:config-context/42",
    "passed",
    "현재 승인 설정: 인터넷 게이트웨이 허용 · 공개 TCP 80, 443 · 공개 UDP 없음 · VPC Flow Log(ACTIVE·ALL) 필수.",
  );
  baseline.kind = "network_baseline";
  const markup = renderToStaticMarkup(React.createElement(NetBoxNetworkBaselineSummary, {
    observations: [baseline],
  }));

  assert.match(markup, /NetBox 기준선 설정/);
  assert.match(markup, /gapzero\.netbox-network-baseline\/v1/);
  assert.match(markup, /allow_internet_gateway/);
  assert.match(markup, /vpc-0123/);
  assert.match(markup, /공개 TCP 80, 443/);
  assert.match(markup, /netbox:config-context\/42/);
});

test("NetBox 기준선 요약은 저장된 값이 없을 때 임의의 VPC 설정을 표시하지 않는다", () => {
  const markup = renderToStaticMarkup(React.createElement(NetBoxNetworkBaselineSummary, { observations: [] }));

  assert.match(markup, /VPC별 승인값이 기록된 NetBox 기준선 스냅샷이 아직 없습니다/);
  assert.doesNotMatch(markup, /vpc-0123/);
});

test("IAM-C-01 대조 규칙은 서버 정책 JSON을 만들고 브라우저 초안이 판정에 반영된다고 말하지 않는다", () => {
  const markup = renderToStaticMarkup(React.createElement(IamComparisonRules));

  assert.match(markup, /대조 규칙/);
  assert.match(markup, /판정은 서버에 등록된 정책으로만 합니다/);
  assert.match(markup, /IAM_C_01_POLICY_JSON/);
  assert.match(markup, /승인된 별칭 매핑/);
  assert.match(markup, /서비스 계정 대장/);
  assert.match(markup, /승인된 예외/);
  assert.match(markup, /&quot;schema&quot;: &quot;gapzero.iam-c-01\/v1&quot;/);
  assert.match(markup, /초안은 현재 브라우저에만 저장되며 판정에는 영향을 주지 않습니다/);
  assert.doesNotMatch(markup, /권장 규칙 한 번에 적용/);
});

test("IAM-C-01 정책 작성기는 행 형식을 검증하고 백엔드 스키마로 변환한다", () => {
  const { policy, problems } = buildIamC01Policy({
    joinStrategy: "entra-upn-login",
    aliases: "alice@corp.example = alice.k = -\n# comment\nbob@corp.example = - = bob-gh",
    serviceAccountPatterns: "svc-*, github-actions-*",
    serviceAccounts: "aws:svc-deploy = alice@corp.example = 2026-10-01",
    serviceOwnerRule: "owner-and-review",
    maximumReviewAgeDays: "90",
    exceptions: "github:contractor = 외부 감사 = 2026-12-31",
  });
  assert.deepEqual(problems, []);
  assert.deepEqual(policy, {
    schema: "gapzero.iam-c-01/v1",
    join_strategy: "entra-upn-login",
    aliases: [{ entra: "alice@corp.example", aws: "alice.k" }, { entra: "bob@corp.example", github: "bob-gh" }],
    service_account_patterns: ["svc-*", "github-actions-*"],
    service_accounts: [{ provider: "aws", name: "svc-deploy", owner: "alice@corp.example", reviewed_at: "2026-10-01" }],
    service_owner_rule: "owner-and-review",
    max_review_age_days: 90,
    exceptions: [{ provider: "github", name: "contractor", reason: "외부 감사", expires_at: "2026-12-31" }],
  });
  const broken = buildIamC01Policy({
    joinStrategy: "entra-upn-login", aliases: "alice@corp.example", serviceAccountPatterns: "", serviceAccounts: "svc-deploy = x",
    serviceOwnerRule: "owner-only", maximumReviewAgeDays: "0", exceptions: "github:x = 사유 = 언젠가",
  });
  assert.equal(broken.problems.length, 4);
});

test("발행된 원천만 있고 관측이 없으면 원천 공백으로 오인하지 않게 안내한다", () => {
  const markup = renderToStaticMarkup(React.createElement(LiveTestReview, {
    error: null,
    loading: false,
    onRefresh: () => {},
    verification: { ...verification, live_observations: [] },
  }));

  assert.match(markup, /검증 원천은 정의되어 있지만, 구성된 제공자가 아직 수집 결과를 반환하지 않았습니다/);
  assert.doesNotMatch(markup, /연결된 실시간 제공자가 없거나/);
});

test("수동 업로드 통제는 제공자 조회 대신 발행된 체크리스트만 왼쪽 칸에 표시한다", () => {
  const manualChecklist = [
    { question_id: "GOV-C-01-AQ-I-01", perspective: "Design", question: "전략 결과 검토 절차가 정의되어 있는가?" },
    { question_id: "GOV-C-01-AQ-I-02", perspective: "Implementation", question: "검토 결과의 조치 책임자와 기한이 지정되어 있는가?" },
    { question_id: "GOV-C-01-AQ-O-01", perspective: "Operating Effectiveness", question: "최근 검토에서 미흡사항의 후속조치가 확인되는가?" },
    { question_id: "GOV-C-01-AQ-O-02", perspective: "Operating Effectiveness", question: "검토 결과가 경영진에게 보고되었는가?" },
  ];
  const markup = renderToStaticMarkup(React.createElement(LiveTestReview, {
    afterOverview: React.createElement("div", null, "Prowler import slot"),
    error: null,
    loading: false,
    onRefresh: () => {},
    verification: {
      ...verification,
      definition: {
        ...verification.definition,
        collection_mode: "manual_upload",
        manual_checklist: manualChecklist,
      },
      manual_evidence_versions: [{ id: "120001000001", title: "권한 검토 기록", version_no: 1, submitted_at: observedAt, evidence_reference: "iam-c-03-review.pdf" }],
      live_observations: [],
    },
  }));

  assert.match(markup, /수동 증적 시험/);
  assert.match(markup, /시험할 저장 증적/);
  assert.match(markup, /권한 검토 기록 · v1 · iam-c-03-review.pdf/);
  assert.match(markup, /0\/4개 확인 결과 저장/);
  assert.doesNotMatch(markup, /실시간 제공자 조회/);
  assert.doesNotMatch(markup, /Prowler import slot/);
  for (const item of manualChecklist) {
    assert.ok(markup.includes(item.question_id), `question id is missing: ${item.question_id}`);
    assert.ok(markup.includes(item.perspective), `perspective is missing: ${item.perspective}`);
    assert.ok(markup.includes(item.question), `question is missing: ${item.question}`);
  }
});

test("수동 체크리스트 결과는 저장된 증적별 시험 결과에서 확인 수를 함께 표시한다", () => {
  const markup = renderToStaticMarkup(React.createElement(LiveTestReview, {
    error: null,
    loading: false,
    onRefresh: () => {},
    verification: {
      ...verification,
      evidence_results: [{
        evidence_version_id: "120001000001",
        evidence_reference: "iam-c-03-review.pdf",
        evidence_title: "권한 검토 기록",
        submitted_by: { id: "010001000001", display_name: "육은서" },
        tested_at: observedAt,
        judgment: "failed",
        finding_summary: "수동 증적 체크리스트: 2/4개 확인",
        manual_checklist_checked_count: 2,
        manual_checklist_total: 4,
      }],
    },
  }));

  assert.match(markup, /체크리스트 2\/4개 확인/);
  assert.match(markup, /실패/);
});

test("실패 관측은 불변 시험 기록과 개선·예외 경고로 저장하는 명시적 동작을 제공한다", () => {
  const markup = renderReview();

  assert.match(markup, /실패 결과 저장·경고 반영/);
  assert.match(markup, /현재 실패 관측을 불변 시험 결과로 남기고, 개선·예외의 검증 경고로 연결/);
});

test("Prowler 가져오기 영역은 실시간 조회와 검증 사이클 다음에 표시된다", () => {
  const markup = renderToStaticMarkup(React.createElement(LiveTestReview, {
    afterOverview: React.createElement("div", null, "Prowler import slot"),
    error: null,
    loading: false,
    onMaterializeFailure: () => {},
    onRefresh: () => {},
    verification,
  }));

  assert.ok(markup.indexOf("검증 사이클") < markup.indexOf("Prowler import slot"));
  assert.ok(markup.indexOf("Prowler import slot") < markup.indexOf("저장된 증적별 시험 결과"));
});

test("저장된 실패 시험은 개선·예외의 검증 경고 처리 화면으로 이동할 수 있다", () => {
  const markup = renderToStaticMarkup(React.createElement(LiveTestReview, {
    error: null,
    loading: false,
    onOpenIssues: () => {},
    onRefresh: () => {},
    verification: { ...verification, cycle: { ...verification.cycle, evidence_total: 1, failed_count: 1, status: "improvement_required" } },
  }));

  assert.match(markup, /개선·예외에서 검증 경고 처리/);
});

test("통제 상세 Test & Review 탭은 실제 verification endpoint와 화면을 연결한다", async () => {
  const detailPage = await readFile(path.join(frontendRoot, "components/control-item-detail-page.tsx"), "utf8");

  assert.match(detailPage, /getInstanceControlVerification\(instanceControlId, controller\.signal\)/);
  assert.match(detailPage, /materializeLiveVerificationSnapshot\(instanceControlId, retry\.key\)/);
  assert.match(detailPage, /recordManualVerificationResult\(instanceControlId/);
  assert.match(detailPage, /onSaveManualResult=\{saveManualVerificationResult\}/);
  assert.match(detailPage, /if \(receipt\.judgment === "failed"\) setActiveTab\("issue"\)/);
  assert.match(detailPage, /const PROWLER_IMPORT_CHECK_IDS: Record<string, readonly string\[\]>/);
  assert.match(detailPage, /const prowlerAllowedCheckIds = PROWLER_IMPORT_CHECK_IDS\[control\.id\]/);
  assert.match(detailPage, /<ProwlerEvidenceImport allowedCheckIds=\{prowlerAllowedCheckIds\} instanceControlId=\{instanceControlId\} key=\{instanceControlId\} onImported=\{refreshVerification\} \/>/);
  assert.match(detailPage, /"INF-C-01": \["s3_bucket_level_public_access_block"/);
  assert.match(detailPage, /"INF-E-01": \["aws_elbv2_listeners_uses_https"/);
  assert.doesNotMatch(detailPage, /"TVM-C-01": \[/);
  assert.match(detailPage, /const testTabConfiguration = control\.id === "IAM-C-01"/);
  assert.match(detailPage, /<LiveTestReview afterOverview=\{testTabConfiguration\}.*onMaterializeFailure=\{canExecute \? materializeVerificationFailure : undefined\}.*onOpenIssues=\{\(\) => setActiveTab\("issue"\)\}/);
});
