// Run against ai_assist_fixture_server.py and a FE server on loopback.
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
const loaded = await import(pathToFileURL(createRequire(import.meta.url).resolve(process.env.PLAYWRIGHT_MODULE || 'playwright')).href);
const { chromium } = loaded.default ?? loaded;
const fixture = JSON.parse(readFileSync(process.env.AI_TEST_MANIFEST, 'utf8'));
const base = process.env.GRC_TEST_BASE_URL || 'http://localhost:5181';
const channel = process.env.PLAYWRIGHT_CHANNEL || 'chrome';
const browser = await chromium.launch({ ...(channel === 'chromium' ? {} : { channel }), headless: true });
try {
  const page = await browser.newPage();
  const errors = []; const calls = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', request => { if (/\/ai-(summary|briefing)$/.test(new URL(request.url()).pathname)) calls.push(request.url()); });
  await page.goto(`${base}/control-items/${fixture.control_id}`);
  await page.waitForLoadState('networkidle');
  await page.getByRole('button', { name: 'AI 요약 생성', exact: true }).waitFor();
  assert.equal(calls.length, 0);
  await page.getByRole('button', { name: 'AI 요약 생성', exact: true }).click();
  await page.getByText(/AI 생성 결과 · 생성/).waitFor();
  assert.equal(calls.length, 1);
  // A separate browser session must not inherit another session's AI result.
  const otherContext = await browser.newContext();
  try {
    const other = await otherContext.newPage();
    let otherCalls = 0;
    other.on('request', request => { if (/\/ai-(summary|briefing)$/.test(new URL(request.url()).pathname)) otherCalls++; });
    await other.goto(`${base}/control-items/${fixture.control_id}`);
    await other.waitForLoadState('networkidle');
    await other.getByRole('button', { name: 'AI 요약 생성', exact: true }).waitFor();
    assert.equal(await other.getByText(/AI 생성 결과 · 생성/).count(), 0);
    assert.equal(otherCalls, 0);
  } finally { await otherContext.close(); }
  assert.equal(await page.getByText('AI 요약', { exact: true }).count(), 4);
  await page.locator('summary').filter({ hasText: 'DB 근거:' }).first().click();
  await page.getByText(/증적 화면이 데모 설정/).waitFor();
  await page.getByRole('tab', { name: '이력', exact: true }).click();
  await page.evaluate(() => window.dispatchEvent(new Event('grc-workflow-changed')));
  await page.getByRole('tab', { name: '개요', exact: true }).click();
  await page.getByText(/생성 이후 기록이 변경/).waitFor();
  assert.equal(calls.length, 1);
  await page.goto(base + '/');
  await page.waitForLoadState('networkidle');
  const selector = page.getByRole('combobox', { name: /인스턴스/ }).first();
  await selector.selectOption(fixture.instance_id);
  await page.getByRole('button', { name: '운영 브리핑 생성', exact: true }).waitFor();
  assert.equal(calls.length, 1);
  await page.getByRole('button', { name: '운영 브리핑 생성', exact: true }).click();
  await page.getByText(/AI 생성 결과 · 생성/).waitFor();
  assert.equal(calls.length, 2);
  await selector.selectOption(fixture.second_instance_id);
  await page.getByRole('button', { name: '운영 브리핑 생성', exact: true }).waitFor();
  assert.equal(await page.getByText(/AI 생성 결과 · 생성/).count(), 0);
  assert.equal(calls.length, 2);
  await page.getByRole('button', { name: '운영 브리핑 생성', exact: true }).click();
  await page.getByText(/자료 부족 · AI 호출 없음/).waitFor();
  await page.reload();
  await page.getByRole('button', { name: '운영 브리핑 생성', exact: true }).waitFor();
  assert.equal(await page.getByText(/자료 부족 · AI 호출 없음/).count(), 0);
  assert.equal(calls.length, 3);
  assert.deepEqual(errors, []);
  if (process.env.AI_TEST_SCREENSHOT) await page.screenshot({ path: process.env.AI_TEST_SCREENSHOT, fullPage: true });
  console.log('PASS: manual generation, four cards, DB citations, isolated browser sessions, stale indicator, dashboard target switch, empty data, reload and no automatic requests.');
} finally { await browser.close(); }
