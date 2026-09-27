import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import assert from "node:assert/strict";

const playwright = await import(pathToFileURL(createRequire(import.meta.url).resolve(process.env.PLAYWRIGHT_MODULE || "playwright")).href);
const { chromium } = playwright.default ?? playwright;
const base = process.env.GRC_TEST_BASE_URL || "http://localhost:5174";
const day = offset => new Date(Date.now() + offset * 86400000).toISOString().slice(0, 10);
const browser = await chromium.launch({ channel: "chrome", headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
const page = await context.newPage();
const errors = [];
const posts = [];
page.on("pageerror", error => errors.push(error.message));
page.on("request", request => {
  if (request.method() === "POST" && /\/api\/v1\/(issues|exceptions)$/.test(new URL(request.url()).pathname)) posts.push(request.postDataJSON());
});
try {
  await page.goto(base + "/instances");
  assert.equal(await page.locator("header").getByRole("button", { name: /알림/ }).count(), 0);
  await page.getByRole("link", { name: "고객 서비스 A", exact: true }).waitFor();
  assert.equal(await page.getByRole("columnheader", { name: "담당자", exact: true }).count(), 0);
  await page.getByLabel("유형 필터", { exact: true }).selectOption("system");
  assert.equal(await page.getByRole("link", { name: "고객 서비스 A", exact: true }).count(), 0);
  await page.getByLabel("유형 필터", { exact: true }).selectOption("");
  await page.getByRole("button", { name: "고객 서비스 A 요약", exact: true }).click();
  await page.getByRole("heading", { name: "최신 Fail 상위 5개", exact: true }).waitFor();

  await page.getByText("새 Instance 생성", { exact: true }).click();
  const instanceName = "WBS 브라우저 검증 " + Date.now();
  await page.getByLabel("Instance 이름", { exact: true }).fill(instanceName);
  await page.getByLabel("담당자 ID", { exact: true }).fill("100000000001");
  await page.getByRole("button", { name: "Instance 생성", exact: true }).click();
  await page.getByRole("status").filter({ hasText: "생성 완료" }).waitFor();
  await page.getByRole("link", { name: instanceName, exact: true }).click();
  await page.getByRole("heading", { name: /Common Control/ }).waitFor();
  assert.equal(await page.locator("tbody tr").count(), 121);
  await page.locator('tbody a[href^="/control-items/"]').first().click();
  await page.getByRole("tab", { name: "개선·예외", exact: true }).click();
  await page.getByText("등록된 검증 경고가 없습니다.", { exact: true }).waitFor();

  // Find a fresh warning via the real API, then operate through its detail UI.
  const register = await context.request.get(base + "/api/v1/instances/030001000001/instance-controls?limit=100&latest_judgment=failed");
  assert.equal(register.status(), 200);
  let controlId;
  for (const row of (await register.json()).data) {
    const alerts = await context.request.get(base + "/api/v1/instance-controls/" + row.instance_control_id + "/verification-alerts");
    if ((await alerts.json()).data.some(alert => alert.resolution_state === "open")) { controlId = row.instance_control_id; break; }
  }
  assert.ok(controlId, "Use a fresh test database when all demo warnings are consumed.");
  await page.goto(base + "/control-items/" + controlId);
  await page.getByRole("tab", { name: "개선·예외", exact: true }).click();
  await page.getByRole("button", { name: "개선과제 등록", exact: true }).click();
  await page.getByLabel("개선 기한", { exact: true }).fill(day(30));
  await page.getByRole("button", { name: "저장", exact: true }).click();
  await page.getByRole("status").filter({ hasText: "DB에 저장했습니다." }).waitFor();
  assert.equal(posts.at(-1).instance_control_id, controlId);
  assert.match(posts.at(-1).alert_id, /^[0-9]{12}$/);
  await page.getByRole("tab", { name: "이력", exact: true }).click();
  await page.getByText(/검증 경고에서 개선과제 생성:/).waitFor();

  await page.reload();
  await page.getByRole("tab", { name: "개선·예외", exact: true }).click();
  await page.getByRole("button", { name: "등록된 과제 보기", exact: true }).click();
  await page.getByRole("button", { name: "예외로 전환", exact: true }).click();
  await page.getByLabel("예외 만료일", { exact: true }).fill(day(5));
  await page.getByLabel("재검토일", { exact: true }).fill(day(2));
  await page.getByLabel("위험수용 사유", { exact: true }).fill("WBS 검증용 임시 예외 요청");
  await page.getByLabel("보상통제 내용", { exact: true }).fill("일일 수동 검토");
  await page.getByRole("button", { name: "저장", exact: true }).click();
  await page.getByRole("heading", { name: /예외 만료·재검토 대상/ }).waitFor();
  assert.ok(posts.at(-1).existing_issue_id);
  await page.getByRole("button", { name: "등록된 과제 보기", exact: true }).click();
  await page.getByRole("button", { name: "개선과제로 전환", exact: true }).click();
  await page.getByRole("button", { name: "저장", exact: true }).click();
  await page.getByRole("status").filter({ hasText: "DB에 저장했습니다." }).waitFor();
  await page.getByRole("tab", { name: "이력", exact: true }).click();
  await page.getByText("예외 종료 및 개선 재개", { exact: true }).waitFor();
  await page.screenshot({ path: "../output/wbs-history-desktop.png", fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: "../output/wbs-history-mobile.png", fullPage: true });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);

  // Scope isolation: the new instance has no issues, even with the same common controls.
  await page.goto(base + "/instances");
  assert.equal(await page.locator("header").getByRole("button", { name: /알림/ }).count(), 0);
  await page.getByRole("link", { name: instanceName, exact: true }).click();
  await page.locator('tbody a[href^="/control-items/"]').first().click();
  await page.getByRole("tab", { name: "개선·예외", exact: true }).click();
  await page.getByText("등록된 항목이 없습니다.", { exact: true }).waitFor();
  assert.deepEqual(errors, []);
  console.log("PASS: DB Instance creation (121 controls), filters, scoped alerts, automatic IDs, issue -> exception -> issue, persisted history and scope isolation.");
} catch (error) {
  await page.screenshot({ path: "../output/wbs-browser-failure.png", fullPage: true });
  console.error("Browser errors:", errors);
  throw error;
} finally {
  await browser.close();
}
