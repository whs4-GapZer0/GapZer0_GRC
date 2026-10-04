// Start FE on localhost:5186. API responses are isolated browser fixtures; no production writes.
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import { createRequire } from "node:module";
const playwrightModule = await import(pathToFileURL(createRequire(import.meta.url).resolve(process.env.PLAYWRIGHT_MODULE || "playwright")).href);
const { chromium } = playwrightModule.default ?? playwrightModule;
const browser = await chromium.launch({ channel: "chrome", headless: true });
const base = process.env.GRC_TEST_BASE_URL || "http://localhost:5186";
try {
 const page = await browser.newPage();
 let data = Array.from({ length: 105 }, (_, n) => ({ id: String(105-n), kind: "verification_failed", title: `검증 실패 ${105-n}`, instance_name: "테스트 인스턴스", control_name: "IAM-C-02 · 접근 통제", href: `/notification-test-target?item=${105-n}`, created_at: "2026-10-04T01:00:00Z", read_at: null }));
 let failRead = false;
 const writes = [];
 await page.route("**/api/**", async route => {
   const req = route.request(); const url = new URL(req.url()); const path = url.pathname;
   if (path === "/api/v1/notifications" && req.method() === "GET") {
     const filtered = data.filter(n => (url.searchParams.get("filter") !== "unread" || !n.read_at) && (!url.searchParams.get("before") || Number(n.id) < Number(url.searchParams.get("before"))));
     return route.fulfill({ json: { data: filtered.slice(0,20), unread_count: data.filter(n => !n.read_at).length, through_id: "105", next_cursor: filtered.length > 20 ? filtered[19].id : null } });
   }
   if (path.startsWith("/api/v1/notifications/") && req.method() === "POST") {
     writes.push(path);
     if (failRead) return route.fulfill({ status: 503, json: { detail: "Test failure" } });
     data = data.map(n => path.endsWith("read-all") || path.includes(`/${n.id}/`) ? { ...n, read_at: "2026-10-04T02:00:00Z" } : n);
     return route.fulfill({ json: { read: true } });
   }
   if (path.includes("auth/session")) return route.fulfill({ json: { authenticated: true, display_name: "알림 테스트", email: "test@example.test", subject: "test@example.test" } });
   return route.fulfill({ json: { data: [], page: { next_cursor: null, limit: 100 } } });
 });
 await page.route("**/notification-test-target?*", route => route.fulfill({ contentType: "text/html", body: "<p>업무 상세</p>" }));
 await page.goto(base);
 const bell = page.getByRole("button", { name: /알림, 읽지 않은 알림 105개/ });
 await bell.waitFor();
 assert.equal(await bell.getByText("99+", { exact: true }).count(),1);
 await bell.click();
 await page.getByRole("link", { name: /검증 실패 105/ }).waitFor();
 assert.equal(await page.getByRole("link", { name: /검증 실패/ }).count(),20);
 await page.getByRole("button", { name: "더 보기", exact: true }).click();
 await page.getByRole("link", { name: /검증 실패 66 / }).waitFor();
 assert.equal(await page.getByRole("link", { name: /검증 실패/ }).count(),40);
 await page.getByRole("button", { name: "읽지 않음", exact: true }).click();
 await page.getByRole("button", { name: "모두 읽음", exact: true }).click();
 await page.getByText("읽지 않은 알림이 없습니다.", { exact: true }).waitFor();
 assert.equal(data.filter(n => !n.read_at).length,0);
 await page.getByRole("button", { name: "전체", exact: true }).click();
 const first = page.getByRole("link", { name: /검증 실패 105/ });
 await first.waitFor();
 failRead = true;
 await first.click();
 await page.getByText("읽음 상태를 저장하지 못했습니다. 다시 시도해 주세요.").waitFor();
 assert.equal(new URL(page.url()).pathname,"/");
 failRead = false;
 await first.click();
 await page.waitForURL("**/notification-test-target?item=105");
 assert(writes.every(p => p.startsWith("/api/v1/notifications/")));
 await page.setViewportSize({ width: 390, height: 844 });
 await page.goto(base);
 await page.getByRole("button", { name: /알림, 읽지 않은 알림 0개/ }).click();
 await page.getByRole("link", { name: /검증 실패 105/ }).waitFor();
 const box = await page.getByLabel("알림 목록", { exact: true }).boundingBox();
 assert(box && box.x >= 0 && box.x + box.width <= 391);
 await page.getByLabel("알림 목록", { exact: true }).evaluate(el => Promise.all(el.getAnimations().map(a => a.finished)));
 await page.screenshot({ animations: "disabled", path: process.env.NOTIFICATION_SCREENSHOT || "../notification-mobile.png" });
 await page.keyboard.press("Escape");
 await page.getByLabel("알림 목록", { exact: true }).waitFor({ state: "hidden" });
 console.log("PASS: badge, pagination, filters, read-all, failed read, navigation, mobile layout, Escape");
} finally { await browser.close(); }
