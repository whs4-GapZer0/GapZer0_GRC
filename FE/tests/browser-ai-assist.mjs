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
  await page.goto(base + '/');
  await page.waitForLoadState('networkidle');
  const selector = page.getByRole('combobox', { name: /인스턴스/ }).first();
  const assistant = page.getByRole('button', { name: 'AI Assistant', exact: true });
  const sheet = page.getByRole('dialog', { name: 'AI Assistant', exact: true });
  const close = sheet.getByRole('button', { name: 'AI Assistant 닫기', exact: true });
  const generate = sheet.getByRole('button', { name: '운영 브리핑 생성', exact: true });
  await assistant.waitFor();
  assert.equal(await sheet.count(), 0);
  assert.equal(await page.getByRole('button', { name: '운영 브리핑 생성', exact: true }).count(), 0);
  await assistant.click();
  await sheet.getByText('먼저 대시보드에서 조회할 인스턴스를 선택해 주세요.').waitFor();
  assert.equal(await generate.isEnabled(), false);
  assert.equal(calls.length, 1);
  await page.keyboard.press('Escape');
  await sheet.waitFor({ state: 'hidden' });
  assert.equal(await assistant.evaluate(el => el === document.activeElement), true);
  await selector.selectOption(fixture.instance_id);
  await assistant.click();
  await generate.waitFor();
  assert.equal(calls.length, 1);
  await close.focus();
  await page.keyboard.press('Shift+Tab');
  assert.equal(await sheet.evaluate(el => el.contains(document.activeElement)), true);

  // Hold a real fixture response while dismissing/reopening the sheet. Closing
  // must not abort, reissue, or discard an already-started generation.
  const briefingUrl = `${base}/api/v1/instances/${fixture.instance_id}/ai-briefing`;
  let releaseResponse, responseReady;
  const held = new Promise(resolve => { releaseResponse = resolve; });
  const ready = new Promise(resolve => { responseReady = resolve; });
  await page.route(briefingUrl, async route => {
    const response = await route.fetch();
    responseReady();
    await held;
    await route.fulfill({ response });
  }, { times: 1 });
  await generate.click();
  await sheet.getByRole('button', { name: 'AI 생성 중…', exact: true }).waitFor();
  await close.click();
  await sheet.waitFor({ state: 'hidden' });
  assert.equal(await assistant.evaluate(el => el === document.activeElement), true);
  await assistant.click();
  assert.equal(await sheet.getByRole('button', { name: 'AI 생성 중…', exact: true }).isEnabled(), false);
  await close.click();
  await sheet.waitFor({ state: 'hidden' });
  await ready;
  const delivered = page.waitForResponse(briefingUrl);
  releaseResponse();
  await delivered;
  assert.equal(await sheet.count(), 0);
  await assistant.click();
  await sheet.getByText(/AI 생성 결과 · 생성/).waitFor();
  assert.equal(calls.length, 2);
  await sheet.locator('summary').filter({ hasText: 'DB 근거:' }).first().click();
  await sheet.getByRole('link', { name: '해당 통제의 관련 작업 열기 →' }).first().waitFor();
  await close.click();
  await sheet.waitFor({ state: 'hidden' });
  // Changes while hidden still mark the retained result stale.
  await page.evaluate(() => window.dispatchEvent(new Event('grc-workflow-changed')));
  await assistant.click();
  await sheet.getByText(/생성 이후 기록이 변경/).waitFor();
  assert.equal(calls.length, 2);

  await page.setViewportSize({ width: 375, height: 812 });
  const bounds = await sheet.boundingBox();
  assert.ok(bounds.x >= 0 && bounds.y >= 0 && bounds.x + bounds.width <= 375 && bounds.y + bounds.height <= 812);
  assert.equal(await sheet.evaluate(el => el.scrollWidth <= el.clientWidth), true);
  await sheet.locator('summary').filter({ hasText: '운영 기록 집계와 기간 확인' }).click();
  await close.click();
  await sheet.waitFor({ state: 'hidden' });
  await page.setViewportSize({ width: 1280, height: 900 });
  await assistant.click();
  await sheet.getByText(/AI 생성 결과 · 생성/).waitFor();
  // The light overlay also dismisses without issuing another request.
  await page.locator('[data-slot="sheet-overlay"]').click({ position: { x: 5, y: 5 } });
  await sheet.waitFor({ state: 'hidden' });
  assert.equal(calls.length, 2);

  await selector.selectOption(fixture.second_instance_id);
  await assistant.click();
  await generate.waitFor();
  assert.equal(await page.getByText(/AI 생성 결과 · 생성/).count(), 0);
  assert.equal(calls.length, 2);
  await generate.click();
  await sheet.getByText(/자료 부족 · AI 호출 없음/).waitFor();
  await page.reload();
  await assistant.click();
  await generate.waitFor();
  assert.equal(await page.getByText(/자료 부족 · AI 호출 없음/).count(), 0);
  assert.equal(calls.length, 3);

  // Dashboard data failure must not unmount the independently scoped assistant.
  await close.click();
  await sheet.waitFor({ state: 'hidden' });
  await page.route('**/api/v1/instances/*/instance-controls*', route => route.fulfill({ status: 503, json: {} }));
  await selector.selectOption(fixture.instance_id);
  await page.getByRole('button', { name: '다시 불러오기', exact: true }).waitFor();
  await assistant.click();
  await generate.waitFor();
  assert.equal(await generate.isEnabled(), true);
  await page.route(briefingUrl, route => route.fulfill({ status: 503, json: {} }), { times: 1 });
  await generate.click();
  await sheet.getByRole('alert').filter({ hasText: 'AI 기능이 비활성화' }).waitFor();
  await close.click();
  await sheet.waitFor({ state: 'hidden' });
  await assistant.click();
  await sheet.getByRole('alert').filter({ hasText: 'AI 기능이 비활성화' }).waitFor();
  assert.equal(calls.length, 4);
  assert.deepEqual(errors, []);
  if (process.env.AI_TEST_SCREENSHOT) await page.screenshot({ path: process.env.AI_TEST_SCREENSHOT, fullPage: true });
  console.log('PASS: control cards, DB citations, isolated sessions; assistant open/close without calls, pending/result retention, hidden changes, focus/keyboard/overlay, mobile bounds, target reset, reload, empty data and dashboard/API errors.');
} finally { await browser.close(); }
