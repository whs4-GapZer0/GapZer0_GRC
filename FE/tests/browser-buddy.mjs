// Browser QA for 비서냥 against `python BE/buddy_local.py --reset --stub-ai` and a FE server on loopback.
//   GRC_TEST_BASE_URL=http://localhost:5173 BUDDY_SCREENSHOTS=/tmp/shots node tests/browser-buddy.mjs
// Run the BE with --stub-ai so the agent path is exercised by the local demo planner (not a model).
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
  // The cat lives in the top bar next to search and notifications, never on top of the page's own content.
  assert.equal(await page.locator('.topbar').getByRole('button', { name: /^비서냥 열기/ }).count(), 1, 'the launcher is in the top bar');
  const bubble = page.locator('.buddy-dock .buddy-bubble');
  await bubble.getByText('제가 챙길게요').waitFor();
  await shot(page, '01-dashboard-greeting');
  await shot(page, '01b-launcher-closeup', { clip: { x: 1440 - 420, y: 0, width: 420, height: 320 } });

  // The top item is not on the dashboard, so the bubble offers the panel rather than "어디예요?".
  assert.equal(await bubble.getByRole('button', { name: '어디예요?' }).count(), 0);
  await bubble.getByRole('button', { name: '지금 볼게요' }).click();
  const panel = page.getByRole('complementary', { name: '비서냥' });
  await panel.waitFor();
  const queueTab = panel.getByRole('tab', { name: /오늘 할 일/ });
  const chatTab = panel.getByRole('tab', { name: '대화' });
  assert.equal(await queueTab.getAttribute('aria-selected'), 'true', 'a bubble opens the queue');
  await page.waitForTimeout(450); // slide-in finished
  const items = panel.locator('[data-slot=item][data-focus]');
  await items.first().waitFor();
  // Rule order first: background enrichment looks the CVE up once; the next check re-ranks the KEV failure to the top.
  await panel.getByRole('radio', { name: '규칙 순서' }).click();
  for (let attempt = 0; attempt < 15 && !/TVM-C-01/.test(await items.first().textContent()); attempt += 1) {
    await panel.getByRole('button', { name: '지금 다시 확인' }).click();
    await page.waitForTimeout(1000);
  }
  const first = await items.first().textContent();
  assert.match(first, /TVM-C-01/, 'the KEV failure is ranked first after enrichment');
  assert.match(first, /실제 악용 확인\(KEV\)/);
  // 비서냥 순서: the model may move items within the rule guards; the rule rank stays visible and one first step is offered.
  await panel.getByRole('radio', { name: '비서냥 순서' }).click();
  const firstStep = panel.getByLabel('먼저 이것부터');
  await firstStep.waitFor();
  await page.waitForTimeout(300);
  await shot(page, '02-panel-queue-ai-order');

  // 길잡이: why, steps in our infrastructure, where, how it is re-checked, and what the GapZer0 Guideline asks.
  await items.filter({ hasText: 'TVM-C-01' }).first().getByRole('button', { name: '길잡이' }).click();
  const guide = panel.locator('article');
  await guide.getByRole('heading', { level: 3, name: /TVM-C-01/ }).waitFor();
  for (const title of ['왜 이런 판정인가요', '이렇게 고쳐요', '고칠 곳', '통과 조건', 'GapZer0 가이드라인 기준']) await guide.getByRole('heading', { level: 4, name: title }).waitFor();
  await guide.getByText(/^확인:/).waitFor();
  assert.equal(await guide.getByRole('heading', { level: 3 }).evaluate(element => element === document.activeElement), true, 'focus lands on the guide title');
  const docs = await guide.getByRole('link', { name: /문서에서 보기/ }).getAttribute('href');
  assert.match(docs, /^https:\/\/docs\.whs4-gapzer0\.kro\.kr\/controls\/.*#tvm-c-01$/);
  await guide.getByRole('button', { name: /이행 단계 \d+/ }).click();
  await guide.getByText('남길 증적').waitFor();
  await shot(page, '03-guide-tvm');
  await guide.getByRole('button', { name: /용어 풀이/ }).first().waitFor();
  await guide.getByRole('heading', { level: 4, name: 'GapZer0 가이드라인 기준' }).scrollIntoViewIfNeeded();
  await shot(page, '03b-guide-guideline');

  // Public lookups send only the identifier, and the card says what was sent.
  await guide.getByRole('button', { name: '공개 정보 찾아보기' }).first().click();
  await guide.getByText(/밖으로 보낸 것|밖으로 보낸 것은 없어요/).first().waitFor();
  await page.waitForTimeout(300);
  await shot(page, '04-guide-lookup');

  // 쉬운 말로 보기 goes through the same guarded model call.
  await guide.getByRole('switch', { name: '쉬운 말로 보기' }).click();
  await page.waitForFunction(() => document.querySelector('[role=switch][id^=plain-]')?.getAttribute('aria-checked') === 'true' && !document.querySelector('[aria-label="다듬는 중"]'));

  // Drafts from the guide: the issue description carries the guide's steps.
  await guide.getByRole('button', { name: '개선과제로 넘기기' }).click();
  const issueDialog = page.getByRole('dialog', { name: '개선과제 초안' });
  await issueDialog.waitFor();
  await issueDialog.getByText('아직 아무것도 바뀌지 않았어요').waitFor();
  await page.waitForTimeout(400);
  assert.match(await issueDialog.getByRole('textbox', { name: '내용' }).inputValue(), /조치 계획\(초안\)\n1\. /);
  await shot(page, '05-draft-issue');
  await issueDialog.getByRole('button', { name: '승인하고 등록' }).click();
  await panel.getByRole('status').filter({ hasText: '개선과제를 등록했어요' }).waitFor();
  await panel.getByRole('button', { name: '돌아가기' }).click();

  // Exception draft from the guide: the reason is the person's to write.
  await queueTab.click();
  const ledger = items.filter({ hasText: 'CON-C-02' }).filter({ hasText: '실패' }).first();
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
  await shot(page, '07-draft-exception');
  await exceptionDialog.getByRole('button', { name: '닫기' }).first().click();
  await exceptionDialog.waitFor({ state: 'hidden' });
  await panel.getByRole('button', { name: '돌아가기' }).click();

  // 대화: the agent plans, reads with tools, cites what it read.
  await chatTab.click();
  await panel.getByLabel('이 화면').getByText(/이 화면 · /).waitFor();
  const composer = panel.getByRole('textbox', { name: '비서냥에게 묻기' });
  const runs = panel.locator('[data-run]');
  const ask = async (question) => {
    const before = await runs.count();
    await composer.fill(question);
    await panel.getByRole('button', { name: '보내기' }).click();
    const run = runs.nth(before);
    await run.waitFor();
    await page.waitForFunction(index => document.querySelectorAll('[data-run]')[index]?.getAttribute('data-status') !== 'running', before, { timeout: 30_000 });
    return run;
  };
  const control = await ask('SNS-C-01 어떻게 고쳐?');
  await control.getByText(/^계획: 데모 플래너/).waitFor();
  await control.getByText(/SNS-C-01 길잡이/).first().waitFor();
  assert.equal(await control.getAttribute('data-status'), 'done');
  await control.getByText('AI가 계획').waitFor();
  const cited = await control.getByLabel('근거').getByRole('link').evaluateAll(links => links.map(link => link.getAttribute('href')));
  assert.ok(cited.some(href => href.startsWith('/control-items/')) && cited.some(href => href.startsWith('https://docs.whs4-gapzer0.kro.kr/')), JSON.stringify(cited));
  await control.getByRole('button', { name: /살펴본 것/ }).last().click();
  await control.getByLabel('근거').scrollIntoViewIfNeeded();
  await page.waitForTimeout(500);
  await shot(page, '08-agent-control');

  // A draft proposal waits for approval in the same dialog; nothing changes before 승인하고 등록.
  const draft = await ask('CON-C-02 예외 초안 만들어줘');
  await draft.getByRole('button', { name: '검토하고 승인' }).waitFor();
  assert.match(await draft.locator('[data-slot=item-title]').first().textContent(), /CON-C-02 예외/);
  await draft.locator('[data-run] li, [data-slot=item]').last().scrollIntoViewIfNeeded();
  await page.waitForTimeout(300);
  await shot(page, '09-agent-proposal');
  await draft.getByRole('button', { name: '검토하고 승인' }).click();
  await exceptionDialog.waitFor();
  await exceptionDialog.getByRole('combobox', { name: '예외 종류' }).selectOption('risk_acceptance');
  await exceptionDialog.getByRole('textbox', { name: '예외 사유' }).fill('다음 반기 복구 훈련 전까지 일일 백업 성공 알림을 매일 확인해 위험을 낮춥니다.');
  await exceptionDialog.getByRole('button', { name: '승인하고 등록' }).click();
  await exceptionDialog.waitFor({ state: 'hidden' });
  await panel.getByRole('status').filter({ hasText: '예외 검토를 등록했어요' }).waitFor();

  // Memory: the conversation is kept until 새 대화.
  await panel.getByText(/이 대화를 기억해요 · 요청 2개/).waitFor();
  await panel.getByRole('button', { name: '새 대화' }).click();
  await panel.getByText('무엇을 도와드릴까요?').waitFor();
  assert.equal(await runs.count(), 0);
  await page.keyboard.press('Escape');
  await panel.waitFor({ state: 'hidden' });

  // 사내 관리: the whole screen is read, including which evidence sources are unstable right now.
  await page.goto(base + '/internal-management');
  await launcher.click();
  await panel.waitFor();
  const here = panel.getByLabel('이 화면');
  await here.getByText(/이 화면 · 사내 관리/).waitFor();
  // Facts are plain sentences: what is wrong and what to do, not raw source names and setting keys.
  await here.getByText(/^네트워크 자산 대장의 승인 기준선\(NetBox\): 접속 설정이 비어/).first().waitFor();
  assert.equal(await here.getByText(/NETBOX_API_TOKEN|연동 설정 없음 \d/).count(), 0, 'no raw keys or label-count pairs in the facts');
  // What is picked on the map (the first item by default) is named in the chip. The demo map is SAMPLE DATA, so the
  // server-side reading of the picked evidence or source is covered by test_buddy_agent_postgres instead.
  await panel.getByText(/이 화면: 사내 관리 · ./).waitFor();
  await page.waitForTimeout(300);
  await shot(page, '10-internal-context');
  await here.getByRole('button', { name: '지금 연결이 불안정한 증적 알려줘' }).click();
  const unstable = runs.first();
  await unstable.waitFor();
  await page.waitForFunction(() => document.querySelector('[data-run]')?.getAttribute('data-status') !== 'running', null, { timeout: 30_000 });
  // The answer leads with plain words, puts exact setting names in parentheses inside 할 일, and explains the terms.
  await unstable.getByText(/^자동 확인에 쓰는 연결/).first().waitFor();
  await unstable.getByText('할 일', { exact: true }).waitFor();
  await unstable.getByText(/NetBox 접속 주소·접속 토큰.*\(NETBOX_API_URL, NETBOX_API_TOKEN/).waitFor();
  await unstable.getByRole('button', { name: /용어 풀이/ }).click();
  const glossary = unstable.getByLabel('용어 풀이');
  await glossary.getByText('NETBOX_API_URL', { exact: true }).waitFor();
  await glossary.getByText(/^NetBox 접속 주소: /).waitFor();
  assert.ok((await unstable.locator('li').allTextContents()).some(text => /연결 상태/.test(text)), 'the connection tool step is shown');
  await page.waitForTimeout(400);
  await shot(page, '11-internal-agent');
  // Without the screen: the chip can be removed, and the next question goes without context.
  await panel.getByRole('button', { name: '이 화면 정보 빼고 묻기' }).click();
  await panel.getByRole('button', { name: '이 화면 정보 함께 보내기' }).waitFor();
  await panel.getByRole('button', { name: '새 대화' }).click();
  await page.keyboard.press('Escape');

  // Fix-location map on SNS-C-01: the assignee edits, a version is kept.
  const feedNow = await page.evaluate(async () => (await (await fetch('/api/v1/buddy/feed?scope=all')).json()).items);
  const sns = feedNow.find(item => item.control.key === 'SNS-C-01')?.control.id;
  assert.ok(sns, 'SNS-C-01 is in the queue');
  await page.goto(`${base}/control-items/${sns}`);
  // 비서냥 hydrates last; once its cat is in the top bar the page's buttons answer taps.
  await page.locator('.topbar').getByRole('button', { name: /^비서냥 열기/ }).waitFor();
  await page.getByRole('button', { name: '어떻게 고치나요?' }).click();
  await panel.waitFor();
  await guide.getByRole('heading', { level: 3, name: /SNS-C-01/ }).waitFor();
  const location = guide.locator('li[data-used]').first();
  const locationTitle = (await location.locator('[data-slot=item-title]').textContent()).trim();
  await location.getByRole('button', { name: /고치기$/ }).click();
  const locationDialog = page.getByRole('dialog', { name: '고칠 곳 고치기' });
  await locationDialog.waitFor();
  await locationDialog.getByRole('textbox', { name: '바꿀 내용' }).fill('공개 서브넷 NACL은 443과 반환 포트만 허용하고, 나머지 공개 인바운드는 지워요.');
  await page.waitForTimeout(300);
  await shot(page, '12-fix-location-edit');
  await locationDialog.getByRole('button', { name: '저장' }).click();
  await guide.getByText('고칠 곳을 고쳤어요. 이전 내용은 버전으로 남아요.').waitFor();
  await guide.locator('li[data-used]').filter({ hasText: locationTitle }).getByText(/우리 버전 1/).waitFor();
  // The page context follows the control page.
  await panel.getByRole('button', { name: '돌아가기' }).click();
  await chatTab.click();
  await panel.getByLabel('이 화면').getByText(/이 화면 · .*SNS-C-01|이 화면 · 통제 상세/).waitFor();

  // Calm settings and the opt-in fish.
  await queueTab.click();
  await panel.getByRole('button', { name: '효과와 설정' }).click();
  await panel.getByRole('switch', { name: /물고기 모으기/ }).click();
  await panel.getByText(/재시험 통과로 닫힌 실패/).waitFor();
  await shot(page, '13-settings-fish', { clip: { x: 1440 - 450, y: 300, width: 450, height: 600 } });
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
  await shot(page, '14-perch');
  await page.getByRole('button', { name: '돌아가' }).click();
  await perch.waitFor({ state: 'detached' });
  await page.getByRole('button', { name: '어떻게 고치나요?' }).click();
  await panel.waitFor();
  await guide.getByRole('heading', { level: 3, name: /IAM-C-03/ }).waitFor();
  await page.waitForTimeout(400);
  await shot(page, '15-detail-guide');

  // Motion off: the card's outline pulses instead of the cat moving.
  await panel.getByRole('button', { name: '돌아가기' }).click();
  await queueTab.click();
  await panel.getByRole('button', { name: '효과와 설정' }).click();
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
  await queueTab.click();
  await items.first().getByRole('button', { name: '길잡이' }).click();
  await guide.getByRole('heading', { level: 3 }).waitFor();
  const box = await panel.boundingBox();
  assert.ok(box.x >= 0 && box.x + box.width <= 375 && box.y >= 0 && box.y + box.height <= 812, JSON.stringify(box));
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= 375), true);
  await shot(page, '16-mobile-guide');
  await panel.getByRole('button', { name: '돌아가기' }).click();
  await chatTab.click();
  await shot(page, '17-mobile-chat');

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
  console.log(`PASS: greeting, rule and 비서냥 queue order, guide with guideline section, public lookup, plain words, issue and exception drafts, agent run with plan/steps/citations, agent draft proposal approved, memory and new thread, 사내 관리 context with unstable sources, context chip, fix-location versioning, fish, perch and pulse, hide/show, mobile, 304 polling. lookups: ${lookups.join(',')}`);
} finally { await browser.close(); }
