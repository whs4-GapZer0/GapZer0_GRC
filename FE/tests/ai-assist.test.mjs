import test, { afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { generateAi } from '../lib/api-ai-service.ts';
import { AiSession } from '../lib/ai-session.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });
const id = '090001000001';
const stamp = '2026-10-01T01:00:00+00:00';
const result = { status: 'complete', target_id: id, generated_at: stamp, data_as_of: stamp,
  sections: Object.fromEntries(['evidence','verification','improvement','history'].map(key => [key, { summary: '저장된 기록을 확인하세요.', reference_ids: ['r1'] }])),
  references: { r1: { record_type: 'evidence', record_id: '110001000001', control_id: id, label: '증적 연결', href: `/control-items/${id}?tab=evidence`, recorded_at: stamp, state: 'available', due_at: null } },
  facts: { evidence: { count: 1, latest_at: stamp, truncated: false } }, unavailable_sources: [],
  window: { recent_from: stamp, recent_until: stamp, upcoming_from: stamp, upcoming_until: stamp, timezone: 'Asia/Seoul' } };
const json = (data, status = 200) => new Response(JSON.stringify(data), { status });

test('generation is one bodyless same-origin POST with unique key and no caching', async () => {
  let calls = 0;
  globalThis.fetch = async (url, options) => {
    calls++; assert.equal(url, `/api/v1/instance-controls/${id}/ai-summary`);
    assert.equal(options.method, 'POST'); assert.equal(options.body, undefined);
    assert.equal(options.credentials, 'same-origin'); assert.equal(options.cache, 'no-store');
    assert.match(options.headers['Idempotency-Key'], /^[\da-f-]{36}$/);
    return json(result);
  };
  assert.deepEqual(await generateAi('control', id, crypto.randomUUID()), result);
  assert.equal(calls, 1);
});

test('invalid targets do not request and errors preserve status without provider details', async () => {
  globalThis.fetch = async () => { throw new Error('must not fetch'); };
  await assert.rejects(generateAi('control', '../bad', crypto.randomUUID()), error => error.status === 422);
  for (const status of [401,403,404,409,422,429,502,503]) {
    globalThis.fetch = async () => json({ detail: 'secret provider payload' }, status);
    await assert.rejects(generateAi('control', id, crypto.randomUUID()), error => error.status === status && !error.message.includes('secret'));
  }
});

test('accepts server-named descriptions with exact counts and validates every detail citation', async () => {
  const named = structuredClone(result);
  named.sections.evidence.details = [{ text: '증적 ‘패치 현황 보고서’ 외 6건: 사용 가능 조건을 충족했습니다.', reference_ids: ['r2'] }];
  named.sections.evidence.details_truncated = false;
  named.references.r2 = { ...named.references.r1, record_id: '110001000002', label: '증적 연결 · 패치 현황 보고서' };
  globalThis.fetch = async () => json(named);
  assert.deepEqual(await generateAi('control', id, crypto.randomUUID()), named);
  for (const refs of [['r999'], ['r2', 'r2'], []]) {
    const bad = structuredClone(named);
    bad.sections.evidence.details[0].reference_ids = refs;
    globalThis.fetch = async () => json(bad);
    await assert.rejects(generateAi('control', id, crypto.randomUUID()), error => error.status === 502);
  }
});

test('rejects mismatched targets, missing citations, wrong section sets, and unsafe URLs', async () => {
  for (const bad of [{ ...result, target_id: '090001999999' }, { ...result, references: {} },
    { ...result, references: { r1: { ...result.references.r1, href: 'https://evil.test' } } },
    { ...result, references: { r1: { ...result.references.r1, control_id: '090001999999' } } }]) {
    globalThis.fetch = async () => json(bad);
    await assert.rejects(generateAi('control', id, crypto.randomUUID()), error => error.status === 502);
  }
  globalThis.fetch = async () => json({ ...result, target_id: '030001000001' });
  await assert.rejects(generateAi('instance', '030001000001', crypto.randomUUID()), error => error.status === 502);
});

test('known errors distinguish activation, policy, usage and provider without displaying raw details', async () => {
  for (const [status, code, expected] of [
    [503, 'AI_DISABLED', '활성화'], [503, 'AI_DATA_POLICY_NOT_APPROVED', '전송 승인'],
    [503, 'AI_NOT_CONFIGURED', '모델·키·예산'], [503, 'AI_USAGE_UNAVAILABLE', '사용량'],
    [503, 'AI_PROVIDER_UNAVAILABLE', '응답'], [429, 'AI_DAILY_LIMIT', '자정'], [429, 'AI_BUSY', '진행 중'],
  ]) {
    globalThis.fetch = async () => json({ code, detail: 'secret key / provider raw response' }, status);
    await assert.rejects(generateAi('control', id, crypto.randomUUID()), error =>
      error.status === status && error.message.includes(expected) && !error.message.includes('secret'));
  }
  globalThis.fetch = async () => json({ code: 'unknown-secret-sentinel', detail: 'secret' }, 503);
  await assert.rejects(generateAi('control', id, crypto.randomUUID()), error => !error.message.includes('secret'));
});

test('subscriptions, target construction, and mutations never auto-generate', () => {
  let calls = 0;
  const session = new AiSession('control', id, async () => { calls++; return result; });
  session.subscribe(() => {}); session.markChanged(); session.dispose();
  new AiSession('instance', '030001000001', async () => { calls++; return result; });
  assert.equal(calls, 0);
});

test('double clicks issue one request and changes during or after generation mark stale', async () => {
  let resolve, calls = 0;
  const session = new AiSession('control', id, () => { calls++; return new Promise(done => { resolve = done; }); });
  const pending = session.generate(); await session.generate(); session.markChanged(); resolve(result); await pending;
  assert.equal(calls, 1); assert.equal(session.snapshot().stale, true);
  const fresh = new AiSession('control', id, async () => result); await fresh.generate();
  assert.equal(fresh.snapshot().stale, false); fresh.markChanged(); assert.equal(fresh.snapshot().stale, true);
});

test('target disposal aborts and late results cannot populate the new target', async () => {
  let resolve, signal;
  const old = new AiSession('control', id, (...args) => { signal = args[3]; return new Promise(done => { resolve = done; }); });
  const pending = old.generate(); old.dispose();
  const next = new AiSession('control', '090001000002', async () => { throw new Error('must not call'); });
  resolve(result); await pending;
  assert.equal(signal.aborted, true); assert.equal(old.snapshot().result, null); assert.equal(next.snapshot().result, null);
});

test('failed manual regeneration clears old result and does not retry', async () => {
  let calls = 0;
  const session = new AiSession('control', id, async () => { if (++calls > 1) throw new Error('timeout'); return result; });
  await session.generate(); assert.ok(session.snapshot().result);
  await session.generate(); assert.equal(session.snapshot().result, null); assert.ok(session.snapshot().error); assert.equal(calls, 2);
});
