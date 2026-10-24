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
  await page.getByLabel('저장된 검증 결과', { exact: true }).waitFor();
  assert.equal(calls.length, 0);
  const generatedResponse = page.waitForResponse(response => response.url().endsWith('/ai-summary') && response.request().method() === 'POST');
  await page.getByRole('button', { name: 'AI 요약 생성', exact: true }).click();
  const generated = await (await generatedResponse).json();
  await page.getByText(/AI 생성 결과 · 생성/).waitFor();
  assert.equal(calls.length, 1);
  const cards = [['증적', 'evidence'], ['검증', 'verification'], ['개선', 'improvement'], ['이력', 'history']];
  assert.equal(new Set(cards.map(([, key]) => generated.sections[key].summary)).size, 4);
  const assertGeneratedCards = async () => {
    for (const [title, key] of cards) {
      const text = await page.getByRole('button', { name: `${title} 작업 열기`, exact: true }).textContent();
      assert.ok(text.includes(generated.sections[key].summary), `${title} must display the generated summary even when verification is loaded`);
      for (const detail of generated.sections[key].details ?? []) {
        assert.ok(text.includes(detail.text), `${title} must display its named DB description`);
      }
    }
    const improvement = await page.getByRole('button', { name: '개선 작업 열기', exact: true }).textContent();
    assert.ok(improvement.includes(`미완료 과제 ${generated.facts.issues.count}건`));
    const history = await page.getByRole('button', { name: '이력 작업 열기', exact: true }).textContent();
    assert.ok(history.includes(`변경 이력 ${generated.facts.history.count}건`));
  };
  await assertGeneratedCards();
  assert.match(await page.getByRole('button', { name: '증적 작업 열기', exact: true }).textContent(), /재시험 증적/);
  assert.match(await page.getByRole('button', { name: '검증 작업 열기', exact: true }).textContent(), /최신 완료 시험 ‘Test’: 실패/);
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
  const evidenceReference = page.locator('details[open]').filter({ hasText: 'DB 근거:' }).first();
  await evidenceReference.getByText(/연결 버전:/).waitFor();
  const demoEvidence = await evidenceReference.getByText(/증적 화면이 데모 설정/).count() > 0;
  assert.equal(await evidenceReference.getByRole('link', { name: '해당 통제의 관련 작업 열기 →' }).count(), demoEvidence ? 0 : 1);
  await page.getByRole('tab', { name: '이력', exact: true }).click();
  await page.evaluate(() => window.dispatchEvent(new Event('grc-workflow-changed')));
  await page.getByRole('tab', { name: '개요', exact: true }).click();
  await page.getByText(/생성 이후 기록이 변경/).waitFor();
  await page.waitForLoadState('networkidle');
  await assertGeneratedCards();
  assert.equal(calls.length, 1);
  // The dashboard's AI entry is the resident 비서냥 in the top bar; it opens the panel, not a briefing sheet.
  await page.goto(base + '/');
  await page.waitForLoadState('networkidle');
  await page.locator('.topbar').getByRole('button', { name: /^비서냥 열기/ }).click();
  await page.getByRole('complementary', { name: '비서냥' }).waitFor();
  await page.keyboard.press('Escape');
  assert.equal(calls.length, 1);
  assert.deepEqual(errors, []);
  if (process.env.AI_TEST_SCREENSHOT) await page.screenshot({ path: process.env.AI_TEST_SCREENSHOT, fullPage: true });
  console.log('PASS: control cards, DB citations, isolated sessions, stale marking and the dashboard 비서냥 entry without briefing calls.');
} finally { await browser.close(); }
