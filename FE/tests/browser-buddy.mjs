// Browser QA for 비서냥 against `python BE/buddy_local.py --reset` and a FE server on loopback.
//   GRC_TEST_BASE_URL=http://localhost:5173 BUDDY_SCREENSHOTS=/tmp/shots node tests/browser-buddy.mjs
// Approving drafts and saving a fix location write to the synthetic demo DB; rerun BE/buddy_local.py --reset afterwards.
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
  const errors = []; const feedStatuses = []; const external = []; const sentToBuddy = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  page.on('response', response => { if (response.url().includes('/api/v1/buddy/feed')) feedStatuses.push(response.status()); });
  page.on('request', request => {
    const url = new URL(request.url());
    if (!['localhost', '127.0.0.1'].includes(url.hostname) && !url.hostname.endsWith('jsdelivr.net')) external.push(url.hostname);
    if (url.pathname.startsWith('/api/v1/buddy/') && request.method() === 'POST') sentToBuddy.push([url.pathname, request.postData()]);
  });

  await page.goto(base + '/');
  const launcher = page.getByRole('button', { name: /^비서냥 열기/ });
  await launcher.waitFor();
  const bubble = page.locator('.buddy-dock .buddy-bubble');
  await bubble.getByText('제가 챙길게요').waitFor();
  await shot(page, '01-dashboard-greeting');
  await shot(page, '01b-launcher-closeup', { clip: { x: 1440 - 420, y: 900 - 320, width: 420, height: 320 } });

  // The top item is not on the dashboard, so the bubble offers the panel rather than "어디예요?".
  assert.equal(await bubble.getByRole('button', { name: '어디예요?' }).count(), 0);
  await bubble.getByRole('button', { name: '지금 볼게요' }).click();
  const panel = page.getByRole('complementary', { name: '비서냥' });
  await panel.waitFor();
  await panel.getByText(/오늘 할 일 3건/).waitFor();
  const chatLog = panel.getByRole('region', { name: '비서냥과 대화' });
  await page.waitForTimeout(450); // slide-in finished
  const items = panel.locator('li.buddy-item');
  assert.equal(await items.count(), 3);
  // Background enrichment looks the CVE up once; the next check re-ranks the KEV failure to the top.
  for (let attempt = 0; attempt < 15 && !/TVM-C-01/.test(await items.first().textContent()); attempt += 1) {
    await panel.getByRole('button', { name: '지금 다시 확인' }).click();
    await page.waitForTimeout(1000);
  }
  const first = await items.first().textContent();
  assert.match(first, /TVM-C-01/, 'the KEV failure is ranked first after enrichment');
  assert.match(first, /실제 악용 확인\(KEV\)/);
  await shot(page, '02-panel-top3');

  // 길잡이: why, steps in our infrastructure, where, how it is re-checked.
  await items.first().getByRole('button', { name: '길잡이' }).click();
  const guide = panel.locator('article.buddy-guide');
  await guide.getByRole('heading', { level: 3, name: /TVM-C-01/ }).waitFor();
  for (const title of ['왜 이런 판정인가요', '이렇게 고쳐요', '고칠 곳', '통과 조건']) await guide.getByRole('heading', { level: 4, name: title }).waitFor();
  await guide.getByText(/^확인:/).waitFor();
  assert.equal(await guide.getByRole('heading', { level: 3 }).evaluate(element => element === document.activeElement), true, 'focus lands on the guide title');
  await shot(page, '03-guide-tvm');

  // Public lookups send only the identifier, and the card says what was sent.
  await guide.getByRole('button', { name: '공개 정보 찾아보기' }).first().click();
  await guide.getByText(/밖으로 보낸 것|밖으로 보낸 것은 없어요/).first().waitFor();
  await page.waitForTimeout(300);
  await shot(page, '04-guide-lookup');

  // 쉬운 말로 보기: AI is off in the demo, so the rules text stays and the cat says so.
  await guide.getByRole('switch', { name: '쉬운 말로 보기' }).click();
  await guide.getByText('AI 문장 다듬기가 꺼져 있어 원래 문장을 보여 드려요.').waitFor();

  // Drafts from the guide: the issue description carries the guide's steps.
  await guide.getByRole('button', { name: '개선과제로 넘기기' }).click();
  const issueDialog = page.getByRole('dialog', { name: '개선과제 초안' });
  await issueDialog.waitFor();
  await issueDialog.getByText('아직 아무것도 바뀌지 않았어요').waitFor();
  await page.waitForTimeout(400);
  assert.match(await issueDialog.getByRole('textbox', { name: '내용' }).inputValue(), /조치 계획\(초안\)\n1\. /);
  await shot(page, '05-draft-issue');
  await issueDialog.getByRole('button', { name: '승인하고 등록' }).click();
  await chatLog.getByText('개선과제를 등록했어요', { exact: false }).waitFor().catch(async () => {
    await panel.getByRole('button', { name: '오늘 할 일' }).click();
    await chatLog.getByText('개선과제를 등록했어요', { exact: false }).waitFor();
  });
  if (await guide.count()) await panel.getByRole('button', { name: '오늘 할 일' }).click();

  // Exception draft: the reason is the person's to write.
  const more = panel.getByRole('button', { name: /나머지 .*건 더 보기/ });
  if (await more.count()) await more.click();
  const ledger = panel.locator('li.buddy-item').filter({ hasText: 'CON-C-02' }).filter({ hasText: '실패' }).first();
  await ledger.getByRole('button', { name: '길잡이' }).click();
  await guide.getByRole('heading', { level: 3, name: /CON-C-02/ }).waitFor();
  await guide.getByText('관리대장 규칙').first().waitFor();
  await shot(page, '06-guide-ledger');
  await guide.getByRole('button', { name: '예외로 검토하기' }).click();
  const exceptionDialog = page.getByRole('dialog', { name: '예외 검토 초안' });
  await exceptionDialog.waitFor();
  await page.waitForTimeout(400);
  assert.equal(await exceptionDialog.getByRole('textbox', { name: '보완 통제' }).count(), 0, 'compensating controls only when chosen');
  await exceptionDialog.getByRole('button', { name: '승인하고 등록' }).click();
  await exceptionDialog.getByRole('alert').getByText('예외 사유를 적어 주세요.').waitFor();
  await exceptionDialog.getByRole('combobox', { name: '예외 종류' }).selectOption('compensating_control');
  await exceptionDialog.getByRole('textbox', { name: '보완 통제' }).waitFor();
  await exceptionDialog.getByRole('combobox', { name: '예외 종류' }).selectOption('risk_acceptance');
  await exceptionDialog.getByRole('textbox', { name: '예외 사유' }).fill('다음 반기 복구 훈련 전까지 일일 백업 성공 알림을 매일 확인해 위험을 낮춥니다.');
  await shot(page, '07-draft-exception');
  await exceptionDialog.getByRole('button', { name: '승인하고 등록' }).click();
  await exceptionDialog.waitFor({ state: 'hidden' });
  await panel.getByRole('button', { name: '오늘 할 일' }).click();
  await chatLog.getByText('예외 검토를 등록했어요', { exact: false }).waitFor();

  // A control question answers with the guide's first steps.
  await panel.getByRole('textbox', { name: '비서냥에게 묻기' }).fill('SNS-C-01 어떻게 고쳐?');
  await panel.getByRole('button', { name: '보내기' }).click();
  const answer = chatLog.locator('div.grid').filter({ has: page.getByRole('button', { name: '길잡이 열기' }) }).last();
  await answer.waitFor();
  await answer.getByText(/^확인:/).waitFor();
  await page.waitForTimeout(700);
  await shot(page, '08-ask-control');

  // Internal identifiers in a question never leave.
  await panel.getByRole('textbox', { name: '비서냥에게 묻기' }).fill('10.0.3.15 chibbo-prod-db WebLogic 패치 방법');
  await panel.getByRole('button', { name: '보내기' }).click();
  await chatLog.getByText(/서버 IP나 이름으로는 밖에서 찾지 않아요/).waitFor();

  // Fix-location map: the assignee edits, a version is kept.
  await answer.getByRole('button', { name: '길잡이 열기' }).click();
  await guide.getByRole('heading', { level: 3, name: /SNS-C-01/ }).waitFor();
  const location = guide.locator('li.buddy-location').first();
  const locationTitle = (await location.locator('p').first().textContent()).trim();
  await location.getByRole('button', { name: /고치기$/ }).click();
  const locationDialog = page.getByRole('dialog', { name: '고칠 곳 고치기' });
  await locationDialog.waitFor();
  await locationDialog.getByRole('textbox', { name: '바꿀 내용' }).fill('공개 서브넷 NACL은 443과 반환 포트만 허용하고, 나머지 공개 인바운드는 지워요.');
  await page.waitForTimeout(300);
  await shot(page, '09-fix-location-edit');
  await locationDialog.getByRole('button', { name: '저장' }).click();
  await guide.getByText('고칠 곳을 고쳤어요. 이전 내용은 버전으로 남아요.').waitFor();
  await guide.locator('li.buddy-location').filter({ hasText: locationTitle }).getByText(/우리 버전 1/).waitFor();

  // Calm settings and the opt-in fish.
  await panel.getByRole('button', { name: '오늘 할 일' }).click();
  await panel.getByRole('switch', { name: /물고기 모으기/ }).click();
  await panel.getByText(/재시험 통과로 닫힌 실패/).waitFor();
  await shot(page, '10-settings-fish', { clip: { x: 1440 - 450, y: 300, width: 450, height: 600 } });

  await page.keyboard.press('Escape');
  await panel.waitFor({ state: 'hidden' });

  // On the control page: "어떻게 고치나요?" opens the guide; "어디예요?" hops to the card's corner and back.
  const iam = await page.evaluate(async () => (await (await fetch('/api/v1/buddy/feed')).json()).items.find(item => item.control.key === 'IAM-C-03').control.id);
  await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); });
  await page.goto(`${base}/control-items/${iam}`);
  const where = page.locator('.buddy-dock .buddy-bubble').getByRole('button', { name: '어디예요?' });
  await where.waitFor();
  await where.click();
  const perch = page.locator('.buddy-perch');
  await perch.waitFor();
  await page.getByText(/^여기예요\./).waitFor();
  const header = await page.locator(`[data-buddy-target="control:${iam}"]`).boundingBox();
  const cat = await perch.boundingBox();
  assert.ok(Math.abs(cat.x + cat.width - (header.x + header.width)) < 90 && cat.y + cat.height > header.y - 10 && cat.y < header.y + 40, `perched on the corner: ${JSON.stringify({ cat, header })}`);
  await shot(page, '11-perch');
  await page.getByRole('button', { name: '돌아가' }).click();
  await perch.waitFor({ state: 'detached' });
  await page.getByRole('button', { name: '어떻게 고치나요?' }).click();
  await panel.waitFor();
  await guide.getByRole('heading', { level: 3, name: /IAM-C-03/ }).waitFor();
  await page.waitForTimeout(400);
  await shot(page, '12-detail-guide');

  // Motion off: the card's outline pulses instead of the cat moving.
  await panel.getByRole('button', { name: '오늘 할 일' }).click();
  await panel.getByRole('switch', { name: '위치 알려 줄 때 움직이기' }).click();
  await page.keyboard.press('Escape');
  await page.evaluate(() => { localStorage.removeItem('gapzero.buddy.seen.v1:mine'); sessionStorage.clear(); });
  await page.reload();
  await page.locator('.buddy-dock .buddy-bubble').getByRole('button', { name: '어디예요?' }).click();
  await page.locator(`[data-buddy-target="control:${iam}"][data-buddy-pulse="true"]`).waitFor();
  assert.equal(await perch.count(), 0);

  // Hide / recall keeps focus where a keyboard user expects it.
  await launcher.click();
  await panel.getByRole('button', { name: '비서냥 잠깐 숨기기' }).click();
  const recall = page.getByRole('button', { name: '비서냥 다시 부르기' });
  await recall.waitFor();
  assert.equal(await recall.evaluate(element => element === document.activeElement), true, 'focus moves to the recall button');
  await recall.click();
  await launcher.waitFor();

  await page.setViewportSize({ width: 375, height: 812 });
  await launcher.click();
  await panel.waitFor();
  await page.waitForTimeout(450);
  await panel.locator('li.buddy-item').first().getByRole('button', { name: '길잡이' }).click();
  await guide.getByRole('heading', { level: 3 }).waitFor();
  const box = await panel.boundingBox();
  assert.ok(box.x >= 0 && box.x + box.width <= 375 && box.y >= 0 && box.y + box.height <= 812, JSON.stringify(box));
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= 375), true);
  await shot(page, '13-mobile-guide');

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(base + '/');
  await launcher.waitFor();
  await page.waitForTimeout(500);
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await page.waitForTimeout(1500);
  assert.ok(feedStatuses.includes(304), `unchanged polls must be 304: ${feedStatuses}`);
  assert.deepEqual([...new Set(external)], [], 'the browser itself never calls outside services');
  const lookups = sentToBuddy.filter(([path]) => path === '/api/v1/buddy/references').map(([, body]) => JSON.parse(body).id);
  assert.ok(lookups.length && lookups.every(id => /^(cve|ghsa|cwe|prowler):[A-Za-z0-9_.-]+$/.test(id)), JSON.stringify(lookups));
  const known = /favicon|RSC prefetch setup error|사용자 정보를 불러오지 못했습니다|status of 404/;
  assert.deepEqual(errors.filter(text => !known.test(text)), []);
  console.log(`PASS: greeting, top three, guide (why/steps/where/verify/criteria), public lookup, plain words fallback, issue and exception drafts, control answer, guarded search, fix-location versioning, fish, perch and pulse, hide/show, mobile, 304 polling. lookups: ${lookups.join(',')}`);
} finally { await browser.close(); }
