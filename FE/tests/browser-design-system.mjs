// UI QA against loopback-only, read-only fixtures. Never contacts the production API.
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { mkdir, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const require = createRequire(import.meta.url);
const playwright = await import(pathToFileURL(require.resolve(process.env.PLAYWRIGHT_MODULE || "playwright")).href);
const { chromium } = playwright.default ?? playwright;
const base = process.env.GRC_TEST_BASE_URL || "http://localhost:5187";
assert.ok(["127.0.0.1", "localhost"].includes(new URL(base).hostname), "UI QA only runs on loopback.");
const output = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../output/design-system-qa");
await mkdir(output, { recursive: true });
const at = "2026-10-04T12:00:00Z";
const owner = { id: "010001000001", display_name: "QA 담당자" };
const permissions = { can_read: true, can_execute: true, assignee_id: owner.id };
const compliance = { denominator: 2, numerator: 1, passed: 1, failed: 1, untested: 0, approved_exceptions: 0 };
const instances = [
  { id: "030001000001", name: "고객 서비스 A", type: "service" },
  { id: "030001000003", name: "긴 이름의 본사 보안 운영 플랫폼 · 여러 부서 공동 사용 환경", type: "system" },
].map(item => ({ ...item, owner_id: owner.id, status: "active", instance_summary: { provisioned_instance_controls: 2, compliance }, permissions }));
const rows = [
  { instance_control_id: "090001000003", common_control: { id: "080001000003", control_key: "GOV-C-03", title: "보안 책임 및 역할의 수립과 운영 결과 검토", domain: "Governance" }, owner, latest_judgment: "passed", latest_tested_at: at, evidence_count: 2 },
  { instance_control_id: "090001000004", common_control: { id: "080001000004", control_key: "GOV-C-04", title: "보안 정책 검토", domain: "Governance" }, owner, latest_judgment: "failed", latest_tested_at: at, evidence_count: 1 },
];
const pageOf = data => ({ data, page: { limit: 100, next_cursor: null } });
const release = { id: "050001000001", framework_id: "040001000001", version: "0.1", status: "published", source_published_at: null, effective_at: null, common_control_count: rows.length, common_controls: rows.map(row => ({ ...row.common_control, control_class: "common", statement: "운영 상태를 주기적으로 검토한다.", responsible_role: owner.display_name, mapped_isms_p_items: [], mapped_csf_items: [], instance_control_count: 1 })) };
const issue = { id: "500001000001", instance_control_id: rows[0].instance_control_id, alert_id: "300001000001", title: "보안 운영 검토 개선과제", description: "QA용 과제 상세", owner, due_at: at, status: "open", workstream: "remediation", instance_control: { id: rows[0].instance_control_id, name: rows[0].common_control.title, instance_name: instances[0].name, common_control: rows[0].common_control }, closure_eligibility: { can_close: false, passing_retest_id: null, blockers: [] }, permissions };
const verification = {
  instance_control_id: rows[0].instance_control_id, permissions,
  definition: { description: "수동 검증", method: "manual", sample: "제출 자료 1건", pass_criteria: "질문 확인", collection_mode: "manual_upload", manual_checklist: [{ question_id: "QA-Q-01", perspective: "운영", question: "보안 운영 결과를 검토했습니까?" }], required_sources: [] },
  cycle: { evidence_total: 1, passed_count: 1, failed_count: 0, inconclusive_count: 0, status: "operating", latest_tested_at: at, next_test_at: at },
  evidence_results: [], manual_evidence_versions: [{ id: "120001000001", evidence_asset_id: "110001000001", title: "긴 제목의 보안 운영 결과 검토 회의록 및 후속 조치 자료", version_no: 1, submitted_at: at, evidence_reference: "review-meeting-2026.pdf" }], live_observations: [], live_observation_state: "not_applicable",
};
const server = createServer((request, response) => {
  response.setHeader("Content-Type", "application/json; charset=utf-8");
  response.setHeader("Cache-Control", "no-store");
  if (request.method !== "GET") { response.writeHead(405); response.end(JSON.stringify({ detail: "Read-only QA fixture" })); return; }
  const url = new URL(request.url, "http://127.0.0.1");
  const route = url.pathname.replace(/^\/api\/v1/, "");
  let data;
  if (url.pathname === "/api/auth/session") data = { subject: "qa-fixture", display_name: owner.display_name, email: "qa@example.test" };
  else if (route === "/frameworks") data = pageOf([{ id: release.framework_id, framework_key: "gapzero", title: "GapZer0 Framework", latest_release_id: release.id, releases: [release] }]);
  else if (route === "/framework-releases/" + release.id) data = release;
  else if (route === "/instances") data = pageOf(instances);
  else if (/^\/instances\/[^/]+$/.test(route)) data = instances.find(item => route.endsWith(item.id));
  else if (route.endsWith("/instance-controls")) data = { instance_id: instances[0].id, as_of: at, compliance, ...pageOf(rows) };
  else if (route.endsWith("/control-summary")) data = { instance_id: instances[0].id, as_of: at, compliance, domains: [{ domain: "Governance", compliance }], top_failures: [] };
  else if (/^\/instance-controls\/[^/]+$/.test(route)) { const row = rows.find(item => route.endsWith(item.instance_control_id)) ?? rows[0]; data = { id: row.instance_control_id, instance_id: instances[0].id, common_control_id: row.common_control.id, owner_id: owner.id, frequency: "monthly", instance: instances[0], common_control: row.common_control }; }
  else if (route.endsWith("/verification")) data = verification;
  else if (route.endsWith("/assignment")) data = { resource_id: rows[0].instance_control_id, permissions };
  else if (route === "/users") data = pageOf([owner]);
  else if (route.endsWith("/verification-alerts")) data = pageOf([{ id: issue.alert_id, instance_control_id: issue.instance_control_id, title: issue.title, finding_summary: issue.description, source_reference: "QA test", detected_at: at, resolution_state: "open", resolution_id: null }]);
  else if (route === "/issues") data = pageOf([issue]);
  else if (route === "/issues/" + issue.id) data = issue;
  else if (route === "/exceptions") data = pageOf([{ id: "510001000001", issue_id: issue.id, instance_control_id: issue.instance_control_id, instance_control: issue.instance_control, exception_type: "risk_acceptance", status: "open", expiry_state: "expiring", expiry_at: at, review_at: at }]);
  else if (route === "/notifications/unread-count") data = { unread_count: 0 };
  else if (route === "/notifications") data = pageOf([]);
  else data = pageOf([]);
  response.end(JSON.stringify(data ?? pageOf([])));
});
await new Promise(resolve => server.listen(Number(process.env.GRC_QA_API_PORT || 5027), "127.0.0.1", resolve));
const browser = await chromium.launch({ channel: "chrome", headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
const page = await context.newPage();
const errors = [];
const checks = [];
page.on("pageerror", error => errors.push(error.message));
async function checkpoint(name) {
  if (page.viewportSize().width >= 768) {
    await page.getByText("qa@example.test", { exact: true }).waitFor({ state: "attached" });
  }
  const layout = await page.evaluate(() => ({ width: innerWidth, scrollWidth: document.documentElement.scrollWidth }));
  assert.ok(layout.scrollWidth <= layout.width + 1, `${name}: document overflows (${layout.scrollWidth}/${layout.width})`);
  await page.screenshot({ path: path.join(output, `${name}.png`), fullPage: true });
  checks.push({ name, ...layout });
}
async function verifySelect(label) {
  const select = page.getByLabel(label, { exact: true });
  assert.equal(await select.getAttribute("data-slot"), "native-select");
  const size = await select.evaluate(element => ({ fontSize: getComputedStyle(element).fontSize, height: element.getBoundingClientRect().height, width: element.getBoundingClientRect().width }));
  assert.equal(size.fontSize, "14px");
  assert.ok(size.height >= 36 && size.height <= 37);
  assert.ok(size.width > 100);
  // Reach this control with an actual Tab event and check keyboard-only focus styling.
  await select.focus();
  await page.keyboard.press("Shift+Tab");
  await page.keyboard.press("Tab");
  assert.equal(await select.evaluate(element => element === document.activeElement && element.matches(":focus-visible")), true);
  assert.notEqual(await select.evaluate(element => getComputedStyle(element).boxShadow), "none");
}
try {
  await page.goto(base + "/improvements");
  await page.getByRole("heading", { name: "개선과제·예외 관리", exact: true }).waitFor();
  await page.getByLabel("Instance 선택", { exact: true }).locator("option").nth(1).waitFor({ state: "attached" });
  await verifySelect("Instance 선택");
  await checkpoint("improvements-desktop");
  await page.getByLabel("Instance 선택", { exact: true }).selectOption(instances[0].id);
  await page.getByLabel("통제 선택", { exact: true }).locator("option").nth(1).waitFor({ state: "attached" });
  await verifySelect("통제 선택");
  await page.getByLabel("통제 선택", { exact: true }).selectOption(rows[0].instance_control_id);
  await page.getByRole("button", { name: "예외 처리", exact: true }).click();
  await verifySelect("예외 유형");
  await page.getByRole("button", { name: "취소", exact: true }).click();
  await checkpoint("improvements-scoped-desktop");
  await page.getByRole("button", { name: "예외 목록", exact: true }).click();
  const pendingBadge = page.getByText("승인 대기", { exact: true });
  await pendingBadge.waitFor();
  assert.ok(await pendingBadge.locator("svg.lucide-clock-3").count());
  assert.equal(await pendingBadge.locator("svg.lucide-circle-check").count(), 0);
  await checkpoint("exceptions-desktop");
  await page.setViewportSize({ width: 320, height: 800 });
  await checkpoint("exceptions-mobile-320");
  await page.getByRole("button", { name: "개선과제 목록", exact: true }).click();
  await checkpoint("improvements-mobile-320");
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(base + "/instances");
  await page.getByRole("link", { name: instances[0].name, exact: true }).waitFor();
  await page.getByRole("button", { name: instances[0].name + " 요약", exact: true }).click();
  await page.getByRole("heading", { name: "도메인별 준수율", exact: true }).waitFor();
  await page.getByLabel("유형 필터", { exact: true }).selectOption("system");
  assert.equal(await page.getByRole("link", { name: instances[0].name, exact: true }).count(), 0);
  await page.getByLabel("유형 필터", { exact: true }).selectOption("");
  await checkpoint("instances-desktop");
  await page.setViewportSize({ width: 320, height: 800 });
  await checkpoint("instances-mobile-320");
  await page.goto(base + "/instances/" + instances[0].id);
  await page.getByRole("heading", { name: /Common Control/ }).waitFor();
  await page.getByText(`담당자: ${owner.display_name}`, { exact: true }).waitFor();
  await page.getByLabel("최신 시험 결과 필터", { exact: true }).selectOption("passed");
  await page.locator(`a[href="/control-items/${rows[1].instance_control_id}"]`).waitFor({ state: "hidden" });
  assert.equal(await page.locator('[data-slot="table-body"] [data-slot="table-row"]').count(), 1);
  await checkpoint("control-register-mobile-320");
  await page.goto(base + "/control-items/" + rows[0].instance_control_id);
  await page.getByRole("button", { name: "증적 작업 열기", exact: true }).waitFor();
  await page.getByRole("tab", { name: "검증·재시험", exact: true }).click();
  await page.getByLabel("시험할 저장 증적", { exact: true }).waitFor();
  await verifySelect("시험할 저장 증적");
  await page.getByLabel("시험할 저장 증적", { exact: true }).selectOption("120001000001");
  await checkpoint("manual-verification-mobile-320");
  await page.setViewportSize({ width: 1440, height: 1000 });
  await checkpoint("manual-verification-desktop");
  await page.goto(base + "/");
  await page.getByLabel("조회 인스턴스", { exact: true }).locator("option").nth(1).waitFor({ state: "attached" });
  await verifySelect("조회 인스턴스");
  await page.getByLabel("조회 인스턴스", { exact: true }).selectOption(instances[0].id);
  await page.getByLabel("작업 기한 필터", { exact: true }).waitFor();
  await checkpoint("dashboard-desktop");
  await page.setViewportSize({ width: 320, height: 800 });
  await checkpoint("dashboard-mobile-320");
  for (const [route, name, title] of [
    ["/controls", "framework-catalog", "Common Control 목록"],
    ["/evidence", "evidence", "증적 관리"],
    ["/internal-management", "internal-management", "증적 기반 사내 관리"],
    ["/evidence/audit-package", "audit-package", "감사 증적 묶음"],
  ]) {
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto(base + route);
    await page.getByRole("heading", { name: title, exact: true }).waitFor();
    await checkpoint(name + "-desktop");
    await page.setViewportSize({ width: 320, height: 800 });
    await checkpoint(name + "-mobile-320");
  }
  assert.deepEqual(errors, []);
  await writeFile(path.join(output, "browser-results.json"), JSON.stringify({ fixture: "loopback read-only", checks, errors }, null, 2));
  console.log(`PASS: ${checks.length} desktop/mobile checkpoints; common selectors, keyboard focus, scope/filter behavior, and no document overflow.`);
} catch (error) {
  await page.screenshot({ path: path.join(output, "failure.png"), fullPage: true });
  console.error({ checks, errors });
  throw error;
} finally {
  await browser.close();
  await new Promise(resolve => server.close(resolve));
}
