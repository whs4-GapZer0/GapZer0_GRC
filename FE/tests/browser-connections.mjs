// Browser QA for 연동 설정 against `python BE/buddy_local.py --reset` (connections_demo.py answers in place of real systems).
//   GRC_TEST_BASE_URL=http://127.0.0.1:5173 CONNECTION_SCREENSHOTS=/tmp/shots node tests/browser-connections.mjs
// Saving writes to the demo-only secret table; rerun BE/buddy_local.py --reset afterwards.
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { mkdirSync } from 'node:fs';
import assert from 'node:assert/strict';
const loaded = await import(pathToFileURL(createRequire(import.meta.url).resolve(process.env.PLAYWRIGHT_MODULE || 'playwright')).href);
const { chromium } = loaded.default ?? loaded;
const base = process.env.GRC_TEST_BASE_URL || 'http://localhost:5173';
const shots = process.env.CONNECTION_SCREENSHOTS;
if (shots) mkdirSync(shots, { recursive: true });
const shot = async (page, name, options = {}) => { if (shots) await page.screenshot({ path: `${shots}/${name}.png`, ...options }); };
const SECRETS = ['nbt_demo_0123456789abcdef', 'demo-entra-secret-1', 'ghp_demo_seeded_token_7f3a', 'demo-wazuh-password'];

const browser = await chromium.launch({ headless: true });
let current;
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 960 }, locale: 'ko-KR', timezoneId: 'Asia/Seoul', acceptDownloads: true });
  const page = await context.newPage();
  current = page;
  const errors = []; const external = []; const received = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  page.on('request', request => {
    const url = new URL(request.url());
    if (!['localhost', '127.0.0.1'].includes(url.hostname) && !url.hostname.endsWith('jsdelivr.net')) external.push(url.hostname);
  });
  page.on('response', async response => {
    if (response.url().includes('/api/v1/connections')) { try { received.push(await response.text()); } catch { /* download */ } }
  });

  // 1. The list: progress, the next recommended connection, thirteen cards.
  await page.goto(base + '/connections');
  await page.getByRole('heading', { name: '연동 설정', level: 1 }).waitFor();
  await page.getByText('스스로 확인되는 통제').waitFor();
  const cards = page.locator('[data-connection]');
  await cards.first().waitFor();
  assert.equal(await cards.count(), 13);
  await page.getByText('다음으로 연결하면 좋은 것').waitFor();
  assert.equal(await page.locator('a[href="/connections"][data-active="true"]').count(), 1);
  await shot(page, '01-connections-list');
  await page.getByRole('radio', { name: /손볼 것/ }).click();
  assert.ok(await cards.count() < 13);
  await page.getByRole('radio', { name: /전체/ }).click();

  // 2. NetBox: token, pick the baseline from a list, test with unsaved values, save.
  await page.locator('[data-connection="netbox"]').getByRole('button').click();
  const sheet = page.getByRole('dialog');
  await sheet.getByRole('heading', { name: /네트워크 자산 대장/ }).waitFor();
  await sheet.getByText('준비할 것').waitFor();
  await sheet.getByLabel('읽기 전용 토큰').fill(SECRETS[0]);
  await sheet.getByRole('button', { name: '목록에서 고르기' }).first().click();
  await sheet.getByRole('combobox', { name: '네트워크 기준선 고르기' }).click();
  await page.getByRole('option', { name: '운영망 기준선 2026-10 (#7)' }).click();
  await sheet.getByRole('button', { name: '연결 테스트' }).click();
  await sheet.getByText('연결 테스트 · 모두 통과했어요 (저장 전 값으로)').waitFor();
  await sheet.getByText('NetBox 4.1 (데모)에 연결했어요.', { exact: false }).waitFor();
  await shot(page, '02-netbox-tested');
  await sheet.getByRole('button', { name: '저장' }).click();
  await sheet.getByText(/^저장했어요: /).waitFor();
  await sheet.locator('[data-status="connected"]').first().waitFor();
  await sheet.getByText('설정됨 …cdef').waitFor();
  await sheet.getByText('바꾼 기록').waitFor();
  await shot(page, '03-netbox-saved');
  await page.keyboard.press('Escape');
  await sheet.waitFor({ state: 'hidden' });
  await page.locator('[data-connection="netbox"] [data-status="connected"]').waitFor();

  // 3. A wrong token: the failing step points at the field to fix.
  await page.locator('[data-connection="github"]').getByRole('button').click();
  await sheet.getByRole('button', { name: '읽기 전용 토큰 바꾸기' }).click();
  await sheet.getByLabel('읽기 전용 토큰').fill('bad-token');
  await sheet.getByRole('button', { name: '연결 테스트' }).click();
  await sheet.getByText('연결 테스트 · 연결하지 못했어요 (저장 전 값으로)').waitFor();
  await sheet.getByText(/열쇠\(토큰·비밀번호\)가 맞지 않아요/).waitFor();
  await sheet.getByRole('button', { name: "'읽기 전용 토큰' 칸으로 가기" }).click();
  await page.waitForFunction(() => document.activeElement?.id === 'connection-field-GITHUB_TOKEN');
  await shot(page, '04-github-wrong-token');
  await page.keyboard.press('Escape');
  await sheet.waitFor({ state: 'hidden' });

  // 4. AWS: the one-click role box, then just the account ID.
  await page.locator('[data-connection="aws"]').getByRole('button').click();
  await sheet.getByText('클릭 한 번 역할 만들기', { exact: true }).waitFor();
  const download = sheet.getByRole('link', { name: '템플릿 내려받기' });
  await download.waitFor();
  const [file] = await Promise.all([page.waitForEvent('download'), download.click()]);
  assert.equal(file.suggestedFilename(), 'gapzer0-collector-role.yml');
  await sheet.getByRole('button', { name: '역할에 들어가는 값 보기' }).click();
  await sheet.getByText(/^gz-[0-9a-f]{32}$/).waitFor();
  await sheet.getByLabel('다른 계정 읽기 역할(ARN)').fill('123456789012');
  await sheet.getByRole('button', { name: '연결 테스트' }).click();
  await sheet.getByText('연결 테스트 · 모두 통과했어요 (저장 전 값으로)').waitFor();
  await sheet.getByText('계정 123456789012의 읽기 역할을 빌렸어요.').waitFor();
  await shot(page, '05-aws-one-click');
  await sheet.getByRole('button', { name: '저장' }).click();
  await sheet.getByText(/^저장했어요: 다른 계정 읽기 역할/).waitFor();
  assert.equal(await sheet.getByLabel('다른 계정 읽기 역할(ARN)').inputValue(), 'arn:aws:iam::123456789012:role/GapZer0Collector');
  await page.keyboard.press('Escape');
  await sheet.waitFor({ state: 'hidden' });

  // 5. Entra: paste the app JSON, find nothing by hand, test.
  await page.locator('[data-connection="entra"]').getByRole('button').click();
  await sheet.getByText('앱 정보 한 번에 넣기').waitFor();
  await sheet.getByLabel('조직 ID를 모르면 회사 도메인으로 찾아요.').fill('buddy-demo.test');
  await sheet.getByRole('button', { name: '찾기' }).click();
  await page.waitForFunction(() => document.querySelector('#connection-field-ENTRA_TENANT_ID')?.value === '6f1d2c3b-4a5e-4f60-8a7b-9c0d1e2f3a4b');
  await sheet.getByLabel('앱을 만든 명령이 출력한 JSON을 붙여 넣으면 세 칸이 채워져요.')
    .fill(JSON.stringify({ appId: '0f8fad5b-d9cb-469f-a165-70867728950e', displayName: 'gapzero-collector', password: SECRETS[1], tenant: '6f1d2c3b-4a5e-4f60-8a7b-9c0d1e2f3a4b' }));
  await sheet.getByRole('button', { name: '칸 채우기' }).click();
  assert.equal(await sheet.getByLabel('앱 ID').inputValue(), '0f8fad5b-d9cb-469f-a165-70867728950e');
  await sheet.getByRole('button', { name: '연결 테스트' }).click();
  await sheet.getByText('연결 테스트 · 연결은 됐지만 살펴볼 것이 있어요 (저장 전 값으로)').waitFor();
  await shot(page, '06-entra-pasted');
  await sheet.getByRole('button', { name: '저장' }).click();
  await sheet.getByText(/^저장했어요: /).waitFor();
  await page.keyboard.press('Escape');
  await sheet.waitFor({ state: 'hidden' });

  // 6. A key set by the environment is locked, and a link can open a card directly.
  await page.goto(base + '/connections?system=dependency_track');
  await sheet.getByRole('heading', { name: /Dependency-Track/ }).waitFor();
  await sheet.getByText('환경변수가 정함').waitFor();
  assert.equal(await sheet.locator('#connection-field-DEPENDENCY_TRACK_URL').isDisabled(), true);
  await shot(page, '07-env-locked');
  await page.keyboard.press('Escape');
  await sheet.waitFor({ state: 'hidden' });
  await page.waitForFunction(() => !new URL(location.href).searchParams.has('system'));

  // 7. Phone width.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(base + '/connections');
  await cards.first().waitFor();
  await shot(page, '08-mobile-list', { fullPage: false });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert.ok(overflow <= 1, `horizontal overflow ${overflow}px`);
  await page.locator('[data-connection="wazuh"]').getByRole('button').click();
  await sheet.getByRole('heading', { name: /Wazuh/ }).waitFor();
  await shot(page, '09-mobile-sheet');

  for (const secret of SECRETS) assert.ok(!received.some(text => text.includes(secret)), `a response carried ${secret}`);
  assert.ok(!(await page.content()).includes(SECRETS[0]));
  assert.deepEqual([...new Set(external)], []);
  const known = /favicon|RSC prefetch setup error|사용자 정보를 불러오지 못했습니다|status of 404/;
  assert.deepEqual(errors.filter(text => !known.test(text)), []);
  console.log('connections browser QA: ok');
} catch (error) {
  if (current) await shot(current, 'zz-failure');
  throw error;
} finally {
  await browser.close();
}
