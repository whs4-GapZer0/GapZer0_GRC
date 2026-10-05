// Synthetic component preview: no backend, credentials or provider requests.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';

const bucket = 'chibbo-foundation-development-security-evidence-bucket';
const sheet = 'https://docs.google.com/spreadsheets/d/opaque-document-id/edit#gid=9&range=A4';

if (process.argv.includes('--serve')) {
  const { createServer } = await import('vite');
  const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
  const preview = `
    import React from 'react';
    import { createRoot } from 'react-dom/client';
    import { LiveTestReview } from '/components/live-test-review.tsx';
    import { NetBoxNetworkBaselineSummary } from '/components/netbox-network-baseline-summary.tsx';
    import { ReferenceLink } from '/components/reference-link.tsx';
    import '/app/globals.css';
    const at = '2026-10-05T01:00:00Z';
    const observations = [
      {source:'AWS S3 API',target:${JSON.stringify(bucket)},reference:${JSON.stringify('s3://' + bucket)},judgment:'passed',summary:'공개 접근 차단과 기본 암호화가 적용되었습니다.',observed_at:at},
      {source:'Google Sheets',target:'인원·권한 관리대장',reference:${JSON.stringify(sheet)},judgment:'passed',summary:'계정 회수 기록이 확인되었습니다.',observed_at:at}
    ];
    const verification = {instance_control_id:'090001000001', definition:{collection_mode:'automated_collection',manual_checklist:[],required_sources:[{source:'Prowler OSS',reference:'evidence:prowler-import'},{source:'AWS S3 API',reference:'s3:ListBuckets'}]},cycle:{evidence_total:2,passed_count:2,failed_count:0,inconclusive_count:0,status:'operating',latest_tested_at:at,next_test_at:null},evidence_results:[],live_observations:observations};
    const baseline = {source:'NetBox Config Context',target:'vpc-approved',reference:'netbox:config-context/42',kind:'network_baseline',judgment:'passed',summary:'승인된 네트워크 기준선입니다.',observed_at:at};
    createRoot(document.getElementById('root')).render(React.createElement('main',{className:'mx-auto max-w-6xl space-y-6 p-4'},
      React.createElement(LiveTestReview,{controlStatement:'승인된 보안 설정과 운영 기록을 확인합니다.',verification,loading:false,error:null,onRefresh:()=>{}}),
      React.createElement(NetBoxNetworkBaselineSummary,{observations:[baseline]}),
      React.createElement('section',{className:'rounded-lg border p-4 text-sm'},React.createElement('h2',{className:'mb-3 font-semibold'},'증적·감사·개선 화면의 공통 출처 표시'),React.createElement('p',null,React.createElement(ReferenceLink,{reference:'https://wiki.example.com/security/%EB%B3%B4%EC%95%88%20%EC%A0%95%EC%B1%85.pdf?version=approved'})))
    ));
  `;
  const server = await createServer({
    root, configFile: false, appType: 'custom', logLevel: 'error',
    resolve: { alias: { '@': root } },
    server: { host: '0.0.0.0', port: 5179, strictPort: true },
    plugins: [{ name: 'source-reference-preview', resolveId(id) { if (id === '/source-reference-preview.js') return '\0source-reference-preview.js'; }, load(id) { if (id === '\0source-reference-preview.js') return preview; } }],
  });
  server.middlewares.use(async (request, response, next) => {
    if (request.url !== '/') return next();
    response.setHeader('Content-Type', 'text/html; charset=utf-8');
    response.end(await server.transformIndexHtml('/', '<!doctype html><html lang="ko"><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body><div id="root"></div><script type="module" src="/source-reference-preview.js"></script></body></html>'));
  });
  await server.listen();
  console.log('Source reference preview listening on 5179');
} else {
  const loaded = await import(pathToFileURL(createRequire(import.meta.url).resolve(process.env.PLAYWRIGHT_MODULE || 'playwright')).href);
  const { chromium } = loaded.default ?? loaded;
  const browser = await chromium.launch({ headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 960 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(process.env.SOURCE_REFERENCE_BASE_URL || 'http://127.0.0.1:5179');
    await page.getByText('S3 버킷 목록', { exact: true }).waitFor();
    await page.getByText('Prowler 보안 점검 보고서', { exact: true }).waitFor();
    assert.ok(!(await page.locator('body').innerText()).includes('s3://'));
    assert.ok(!(await page.locator('body').innerText()).includes('opaque-document-id'));
    const trigger = page.getByRole('button', { name: `S3 버킷 · ${bucket} 출처 정보 보기`, exact: true });
    await trigger.focus();
    await page.keyboard.press('Enter');
    const popover = page.locator('[data-slot="popover-content"]');
    await popover.getByText('원본 출처 정보', { exact: true }).waitFor();
    assert.equal(await popover.locator('code').textContent(), 's3://' + bucket);
    assert.equal(await popover.getByRole('link').count(), 0);
    await page.keyboard.press('Escape');
    await popover.waitFor({ state: 'hidden' });
    assert.equal(await trigger.evaluate(element => element === document.activeElement), true);
    assert.equal(await page.getByRole('link', { name: 'Google Sheets 관리대장 · A4', exact: true }).getAttribute('href'), sheet);
    await page.getByRole('button', { name: 'NetBox 승인 기준선 · 42 출처 정보 보기', exact: true }).click();
    assert.equal(await popover.locator('code').textContent(), 'netbox:config-context/42');
    await page.keyboard.press('Escape');
    if (process.env.SOURCE_REFERENCE_SCREENSHOT) await page.screenshot({ path: process.env.SOURCE_REFERENCE_SCREENSHOT, fullPage: true });
    await page.setViewportSize({ width: 375, height: 812 });
    await trigger.click();
    const bounds = await popover.boundingBox();
    assert.ok(bounds.x >= 0 && bounds.x + bounds.width <= 375);
    assert.equal(await popover.evaluate(element => element.scrollWidth <= element.clientWidth), true);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true);
    assert.deepEqual(errors, []);
    console.log('PASS: readable sources, intact originals and links, keyboard/focus, desktop and mobile layout.');
  } finally { await browser.close(); }
}
