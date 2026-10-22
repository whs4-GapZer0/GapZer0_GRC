// Browser QA for 비서냥 against `python BE/buddy_local.py` and a FE server on loopback.
//   GRC_TEST_BASE_URL=http://localhost:5173 BUDDY_SCREENSHOTS=/tmp/shots node tests/browser-buddy.mjs
// Approving a draft writes to the synthetic demo DB; rerun BE/buddy_local.py --reset afterwards.
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { mkdirSync } from 'node:fs';
import assert from 'node:assert/strict';
const loaded = await import(pathToFileURL(createRequire(import.meta.url).resolve(process.env.PLAYWRIGHT_MODULE || 'playwright')).href);
const { chromium } = loaded.default ?? loaded;
const base = process.env.GRC_TEST_BASE_URL || 'http://localhost:5173';
const shots = process.env.BUDDY_SCREENSHOTS;
if (shots) mkdirSync(shots, { recursive: true });
const shot = async (page, name, options = {}) => { if (shots) await page.screenshot({ path: `${shots}/${name}.png`, ...options }); };
const browser = await chromium.launch({ headless: true });
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'ko-KR', timezoneId: 'Asia/Seoul' });
  const page = await context.newPage();
  const errors = []; const feedStatuses = []; const external = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  page.on('response', response => { if (response.url().includes('/api/v1/buddy/feed')) feedStatuses.push(response.status()); });
  page.on('request', request => { const url = new URL(request.url()); if (!['localhost', '127.0.0.1'].includes(url.hostname) && !url.hostname.endsWith('jsdelivr.net')) external.push(url.hostname); });

  await page.goto(base + '/');
  const launcher = page.getByRole('button', { name: /^비서냥 열기/ });
  await launcher.waitFor();
  const bubble = page.getByRole('status').filter({ hasText: '제가 챙길게요' });
  await bubble.waitFor();
  await shot(page, '01-dashboard-greeting');
  await shot(page, '01b-launcher-closeup', { clip: { x: 1440 - 420, y: 900 - 320, width: 420, height: 320 } });

  await bubble.getByRole('button', { name: '지금 볼게요' }).click();
  const panel = page.getByRole('complementary', { name: '비서냥' });
  await panel.waitFor();
  await panel.getByText(/오늘 할 일 3건/).waitFor();
  // Chat lines are asserted inside the conversation; the screen-reader announcement repeats only the newest one.
  const chatLog = panel.getByRole('region', { name: '비서냥과 대화' });
  const announcer = panel.locator('[aria-live="polite"]');
  assert.equal(await announcer.count(), 1, 'one live region in the panel');
  await page.waitForTimeout(450); // slide-in finished
  const items = panel.locator('li.buddy-item');
  assert.equal(await items.count(), 3);
  const first = await items.first().textContent();
  assert.match(first, /TVM-C-01/, 'the KEV failure is ranked first after enrichment');
  assert.match(first, /실제 악용 확인\(KEV\)/);
  await shot(page, '02-panel-top3');

  // Research: only the CVE leaves; steps carry sources.
  await items.first().getByRole('button', { name: '방법 찾기' }).click();
  await chatLog.getByText('CVE-2017-10271는 이렇게 고치면 돼요', { exact: false }).waitFor();
  assert.match(await announcer.textContent(), /CVE-2017-10271는 이렇게 고치면 돼요/);
  await panel.getByText('벤더 보안 권고').first().waitFor();
  await page.waitForTimeout(700); // smooth scroll to the answer
  await shot(page, '03-research');

  // A question with internal identifiers is answered without sending them out.
  await panel.getByRole('textbox', { name: '비서냥에게 묻기' }).fill('10.0.3.15 chibbo-prod-db WebLogic 패치 방법');
  await panel.getByRole('button', { name: '보내기' }).click();
  await chatLog.getByText(/서버 IP나 이름으로는 밖에서 찾지 않아요/).waitFor();
  await page.waitForTimeout(700);
  await shot(page, '04-guard-blocked');

  await panel.getByRole('button', { name: '왜 이게 먼저야?' }).click();
  await panel.getByText('규칙이 고른 이유를 그대로 보여 드려요.').waitFor();

  // Approval gate: nothing changes until the person approves.
  await items.first().getByRole('button', { name: '초안 만들기' }).click();
  const dialog = page.getByRole('dialog', { name: '개선과제 초안' });
  await dialog.waitFor();
  await dialog.getByText('아직 아무것도 바뀌지 않았어요').waitFor();
  await page.waitForTimeout(400); // dialog fade-in finished
  assert.match(await dialog.getByRole('textbox', { name: '제목' }).inputValue(), /^\[TVM-C-01\]/);
  await shot(page, '05-draft');
  await dialog.getByRole('button', { name: '승인하고 등록' }).click();
  await chatLog.getByText('개선과제를 등록했어요', { exact: false }).waitFor();
  await page.waitForTimeout(1500);
  assert.doesNotMatch(await items.first().textContent(), /후속 판정이 필요한 실패/);

  await panel.getByRole('button', { name: '전체' }).click();
  await panel.getByText('IEM-C-07').first().waitFor({ timeout: 10000 }).catch(async () => {
    await panel.getByRole('button', { name: /나머지 .*건 더 보기/ }).click();
    await panel.getByText('IEM-C-07').first().waitFor();
  });
  await panel.getByRole('button', { name: '내 담당' }).click();

  await panel.getByRole('button', { name: '비서냥 쓰다듬기' }).click();
  await panel.locator('.buddy-heart').first().waitFor();
  await shot(page, '06-petted', { clip: { x: 1440 - 450, y: 70, width: 450, height: 260 } });

  await page.keyboard.press('Escape');
  await panel.waitFor({ state: 'hidden' });
  assert.equal(await launcher.evaluate(element => element === document.activeElement), true);

  await page.goto(base + '/improvements');
  await launcher.waitFor();
  await launcher.click();
  await panel.getByRole('button', { name: '비서냥 잠깐 숨기기' }).click();
  const recall = page.getByRole('button', { name: '비서냥 다시 부르기' });
  await recall.waitFor();
  assert.equal(await recall.evaluate(element => element === document.activeElement), true, 'focus moves to the recall button');
  await recall.click();
  await launcher.waitFor();
  await page.waitForFunction(() => document.activeElement?.getAttribute('aria-label')?.startsWith('비서냥 열기'));

  await page.setViewportSize({ width: 375, height: 812 });
  await launcher.click();
  await panel.waitFor();
  await page.waitForTimeout(450); // let the slide-in finish before measuring
  const box = await panel.boundingBox();
  assert.ok(box.x >= 0 && box.x + box.width <= 375 && box.y >= 0 && box.y + box.height <= 812, JSON.stringify(box));
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= 375), true);
  await shot(page, '07-mobile-panel');

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.reload();
  await launcher.waitFor();
  await page.waitForTimeout(500);
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await page.waitForTimeout(1500);
  assert.ok(feedStatuses.includes(304), `unchanged polls must be 304: ${feedStatuses}`);
  assert.deepEqual([...new Set(external)], [], 'the browser itself never calls outside services');
  // Known and unrelated: vinext beta's Link prefetch error (also on the existing dashboard links) and the
  // sidebar's /api/auth/session, which nginx serves in deployment but a bare FE server does not.
  const known = /favicon|RSC prefetch setup error|사용자 정보를 불러오지 못했습니다|status of 404/;
  assert.deepEqual(errors.filter(text => !known.test(text)), []);
  console.log(`PASS: greeting, top three with KEV enrichment, guarded research, blocked internal search, why-first, approval gate, scope, pet, hide/show, keyboard, mobile, 304 polling. feed statuses: ${feedStatuses.join(',')}`);
} finally { await browser.close(); }
