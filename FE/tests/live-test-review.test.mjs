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
const { IamComparisonRules, IdentityJoinBoard } = await vite.ssrLoadModule("/components/iam-comparison-rules.tsx");
const identityRules = await vite.ssrLoadModule("/lib/identity-join.ts");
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

test("검증 사이클은 검증 주기를 현재 상황 위에 보이고, 주기가 없으면 그 줄을 숨긴다", () => {
  const cycleCard = (props) => {
    const markup = renderToStaticMarkup(React.createElement(LiveTestReview, { error: null, loading: false, onRefresh: () => {}, verification, ...props }));
    return markup.slice(markup.indexOf('aria-label="검증 사이클"'));
  };
  const scheduled = cycleCard({ verificationSchedule: "일일 대조" });
  assert.match(scheduled, /<span class="text-muted-foreground">검증 주기<\/span><strong class="text-right">일일 대조<\/strong>/);
  const order = ["검증 주기", "현재 상황", "최근 시험", "다음 시험 예정"].map((label) => scheduled.indexOf(`>${label}</span>`));
  assert.ok(order.every((index, position) => index >= 0 && (position === 0 || index > order[position - 1])), `row order: ${order}`);

  for (const props of [{}, { verificationSchedule: "" }]) {
    const hidden = cycleCard(props);
    assert.doesNotMatch(hidden, /검증 주기/);
    for (const label of ["현재 상황", "최근 시험", "다음 시험 예정"]) assert.ok(hidden.includes(`>${label}</span>`), `${label} row is missing`);
    // The existing rows are unchanged by the new optional prop.
    assert.equal(hidden, scheduled.replace('<div class="flex justify-between gap-3"><span class="text-muted-foreground">검증 주기</span><strong class="text-right">일일 대조</strong></div>', ""));
  }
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

test("승인·재시험 대기는 완료 아이콘과 구분한다", () => {
  for (const status of ["승인 대기", "재시험 대기"]) {
    const badge = renderToStaticMarkup(React.createElement(StatusBadge, { status }));
    assert.match(badge, /text-judgment-pending-foreground/);
    assert.match(badge, /lucide-clock-3/);
    assert.doesNotMatch(badge, /lucide-circle-check/);
    assert.ok(badge.endsWith(`${status}</span>`));
  }
  const approved = renderToStaticMarkup(React.createElement(StatusBadge, { status: "승인된 예외" }));
  assert.match(approved, /lucide-circle-check/);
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

const identityWorkspace = (overrides = {}) => ({
  instance_control_id: "090001000001",
  control_key: "IAM-C-01",
  policy: { schema: "gapzero.iam-c-01/v1", join_strategy: "entra-upn-login", aliases: [{ entra: "id-eunseo", aws: "6kitty", github: "6kitty" }], service_account_patterns: ["svc-*"], service_accounts: [], service_owner_rule: "owner-and-review", max_review_age_days: 90, exceptions: [] },
  version: 2,
  policy_source: "database",
  policy_problem: null,
  updated_by: "010001000001",
  updated_at: "2026-10-04T02:51:00Z",
  storage_ready: true,
  github_target: "whs4-GapZer0",
  today: "2026-10-04",
  entra_users: [{ id: "id-eunseo", label: "육 은서", upn: "eunseo@tenant.example", enabled: true }],
  accounts: [
    { provider: "aws", name: "6kitty", group: "6kitty", kind: "person", has_access: true, judgment: "passed", summary: "사람 계정: Entra 육 은서에 별칭으로 연결.", entra_user_id: "id-eunseo", basis: "alias", suggestion: null },
    { provider: "aws", name: "hkksi", group: "hkksi", kind: "person", has_access: true, judgment: "failed", summary: "사람 계정이 Entra 사용자와 연결되지 않았습니다.", entra_user_id: null, basis: null, suggestion: null },
    { provider: "github", name: "Hkksi", group: "hkksi", kind: "person", has_access: true, judgment: "failed", summary: "사람 계정이 Entra 사용자와 연결되지 않았습니다.", entra_user_id: null, basis: null, suggestion: null },
    { provider: "aws", name: "svc-deploy", group: "svcdeploy", kind: "service", has_access: true, judgment: "failed", summary: "서비스 계정 대장에 소유자·검토일이 등록되지 않았습니다.", entra_user_id: null, basis: null, suggestion: { action: "service", reason: "이름이 서비스 계정 패턴과 일치합니다.", entra_user_id: null } },
  ],
  source_errors: {},
  permissions: { can_execute: true },
  ...overrides,
});

const boardProps = (workspace, overrides = {}) => ({
  workspace, decisions: {}, rules: identityRules.rulesFrom(workspace.policy), selected: [], saving: false, message: null,
  onDecide() {}, onSelect() {}, onRules() {}, onApplySuggestions() {}, onExceptSelected() {}, onReset() {}, onSave() {}, onReload() {},
  ...overrides,
});

test("IAM-C-01 계정 대조는 실제 계정을 사람 단위로 묶고 한 번에 고를 결정만 보여 준다", () => {
  const markup = renderToStaticMarkup(React.createElement(IdentityJoinBoard, boardProps(identityWorkspace())));

  assert.match(markup, /확인이 필요한 사람 2명/);
  assert.match(markup, /확인 필요<\/dt><dd[^>]*>3개<\/dd>/);
  assert.match(markup, /서비스 계정 대장에 소유자·검토일이 등록되지 않았습니다./);
  assert.doesNotMatch(markup, /공통 사유/);
  assert.match(markup, /hkksi/);
  assert.match(markup, /Hkksi/);
  assert.match(markup, /aria-label="hkksi 결정"/);
  assert.match(markup, /서비스 계정/);
  assert.match(markup, /예외 90일/);
  assert.match(markup, /추천 1건 적용/);
  assert.match(markup, /저장된 규칙 v2을 쓰고 있습니다/);
  assert.match(markup, /저장하고 다시 수집/);
  assert.doesNotMatch(markup, /IAM_C_01_POLICY_JSON/);
  assert.doesNotMatch(markup, /<textarea/);
});

test("IAM-C-01 계정 대조는 담당자가 아니면 읽기 전용이고 원천 오류를 이유와 함께 보인다", () => {
  const markup = renderToStaticMarkup(React.createElement(IdentityJoinBoard, boardProps(identityWorkspace({
    permissions: { can_execute: false },
    source_errors: { entra: "외부 API 읽기 권한 또는 토큰이 유효하지 않습니다." },
  }))));

  assert.match(markup, /통제 담당자만 결정을 저장할 수 있습니다/);
  assert.match(markup, /일부 원천을 읽지 못했습니다/);
  assert.match(markup, /Entra ID<\/span> 외부 API 읽기 권한/);
  assert.doesNotMatch(markup, /저장하고 다시 수집/);
  assert.doesNotMatch(markup, /aria-label="hkksi 결정"/);
});

test("IAM-C-01 계정 대조 화면은 서버에서 계정을 읽는 동안 상태를 안내한다", () => {
  const markup = renderToStaticMarkup(React.createElement(IamComparisonRules, { instanceControlId: "090001000001" }));
  assert.match(markup, /Entra ID, AWS IAM, GitHub 계정을 읽는 중입니다/);
});

test("IAM-C-01 결정은 다음 정책 버전으로만 바뀌고 이전 결정을 대체한다", () => {
  const workspace = identityWorkspace();
  const { attention } = identityRules.groupAccounts(workspace.accounts);
  const hkksi = attention.find((item) => item.key === "hkksi");
  const svc = attention.find((item) => item.key === "svcdeploy");
  assert.deepEqual(hkksi.pending.map((account) => account.provider), ["aws", "github"]);
  assert.equal(identityRules.suggestedDecision(hkksi, workspace), null);
  assert.deepEqual(identityRules.suggestedDecision(svc, workspace), { kind: "service", owner: "id-eunseo" });

  const rules = { ...identityRules.rulesFrom(workspace.policy), max_review_age_days: 180 };
  const first = identityRules.applyDecisions(workspace.policy, rules, [
    { accounts: hkksi.pending, decision: { kind: "exception", reason: "정리 계획 수립 중" } },
    { accounts: svc.pending, decision: { kind: "service", owner: "id-eunseo" } },
  ], workspace.today);
  assert.deepEqual(first.exceptions, [
    { provider: "aws", name: "hkksi", reason: "정리 계획 수립 중", expires_at: "2027-01-02" },
    { provider: "github", name: "Hkksi", reason: "정리 계획 수립 중", expires_at: "2027-01-02" },
  ]);
  assert.deepEqual(first.service_accounts, [{ provider: "aws", name: "svc-deploy", owner: "id-eunseo", reviewed_at: "2026-10-04" }]);
  assert.equal(first.max_review_age_days, 180);
  assert.deepEqual(first.aliases, workspace.policy.aliases);

  const second = identityRules.applyDecisions(first, rules, [{ accounts: hkksi.pending, decision: { kind: "link", entraUserId: "id-eunseo" } }], workspace.today);
  assert.deepEqual(second.exceptions, []);
  assert.deepEqual(second.aliases, [
    { entra: "id-eunseo", aws: "6kitty", github: "6kitty" },
    { entra: "id-eunseo", aws: "hkksi" },
    { entra: "id-eunseo", github: "Hkksi" },
  ]);
  const relinked = identityRules.applyDecisions(second, rules, [{ accounts: [workspace.accounts[0]], decision: { kind: "exception", reason: "퇴사 처리 중" } }], workspace.today);
  assert.deepEqual(relinked.aliases[0], { entra: "id-eunseo", github: "6kitty" });
  assert.equal(identityRules.isComplete({ kind: "link", entraUserId: "" }), false);
  assert.equal(identityRules.addDays("2026-12-31", 1), "2027-01-01");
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
    afterOverview: React.createElement("div", null, "Control configuration slot"),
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
  assert.doesNotMatch(markup, /Control configuration slot/);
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

test("통제별 설정 영역은 실시간 조회와 검증 사이클 다음에 표시된다", () => {
  const markup = renderToStaticMarkup(React.createElement(LiveTestReview, {
    afterOverview: React.createElement("div", null, "Control configuration slot"),
    error: null,
    loading: false,
    onMaterializeFailure: () => {},
    onRefresh: () => {},
    verification,
  }));

  assert.ok(markup.indexOf("검증 사이클") < markup.indexOf("Control configuration slot"));
  assert.ok(markup.indexOf("Control configuration slot") < markup.indexOf("저장된 증적별 시험 결과"));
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
  // Prowler evidence arrives through the scheduled S3 collector for every
  // control; the detail page must not offer a manual import form anywhere.
  assert.doesNotMatch(detailPage, /ProwlerEvidenceImport|PROWLER_IMPORT_CHECK_IDS|prowler-evidence-import/);
  assert.doesNotMatch(detailPage, /afterOverview=\{prowlerImport\}/);
  await assert.rejects(readFile(path.join(frontendRoot, "components/prowler-evidence-import.tsx"), "utf8"), { code: "ENOENT" });
  assert.match(detailPage, /const testTabConfiguration = control\.id === "IAM-C-01"/);
  assert.match(detailPage, /<LiveTestReview afterOverview=\{testTabConfiguration\}.*onMaterializeFailure=\{canExecute \? materializeVerificationFailure : undefined\}.*onOpenIssues=\{\(\) => setActiveTab\("issue"\)\}/);
  // The live card shows the same "검증 주기" wording as ControlVerificationCycle.
  assert.match(detailPage, /<LiveTestReview [^\n]*verificationSchedule=\{verificationProfile\.schedule\}/);
});
