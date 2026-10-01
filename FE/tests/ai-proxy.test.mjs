import test from 'node:test';
import assert from 'node:assert/strict';
import { POST, GET } from '../app/api/v1/[...path]/route.ts';

test('AI proxy preserves bodyless request, session/origin/key and allows the generation deadline', async () => {
  const originalFetch = globalThis.fetch;
  const originalTimeout = AbortSignal.timeout;
  const durations = [];
  const calls = [];
  AbortSignal.timeout = milliseconds => { durations.push(milliseconds); return new AbortController().signal; };
  globalThis.fetch = async (url, options) => { calls.push({ url, options }); return new Response('{}', { status: 200 }); };
  try {
    for (const [handler, method, path, timeout] of [
      [POST, 'POST', ['instance-controls','090001000001','ai-summary'], 60000],
      [POST, 'POST', ['instances','030001000001','ai-briefing'], 60000],
      [GET, 'GET', ['instances'], 15000],
      [POST, 'POST', ['issues'], 15000],
    ]) {
      const headers = new Headers({ cookie: 'session=test', origin: 'https://gapzero.test', 'Idempotency-Key': 'test-key' });
      const request = { method, headers, nextUrl: new URL('https://gapzero.test/api/v1/' + path.join('/')), text: async () => '' };
      const response = await handler(request, { params: Promise.resolve({ path }) });
      assert.equal(response.status, 200); assert.equal(durations.at(-1), timeout);
      assert.equal(calls.at(-1).options.headers.get('cookie'), 'session=test');
      assert.equal(calls.at(-1).options.headers.get('origin'), 'https://gapzero.test');
      assert.equal(calls.at(-1).options.headers.get('idempotency-key'), 'test-key');
      assert.equal(calls.at(-1).options.redirect, 'manual');
      assert.equal(response.headers.get('cache-control'), 'no-store');
    }
  } finally { globalThis.fetch = originalFetch; AbortSignal.timeout = originalTimeout; }
});
