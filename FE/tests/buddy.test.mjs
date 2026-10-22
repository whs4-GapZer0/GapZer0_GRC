import test, { afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { askBuddy, draftAction, fetchBuddyFeed, researchCve } from '../lib/buddy-api.ts';
import { approvedMessage, barWidth, bubbleFor, draftBody, newItems, readSeen, resolveMood, statBars, writeSeen } from '../lib/buddy-model.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });
const control = { id: '090001000001', key: 'IAM-C-03', title: '퇴사자 계정', instance_id: '030001000001', instance_name: '치뽀' };
const item = (id, rank, extra = {}) => ({
  id, rank, kind: 'issue_overdue', kind_label: '기한 지난 개선과제', score: 80, reasons: ['기한 3일 초과'], say: 'IAM-C-03 개선 기한이 3일 지났어요.',
  subject_type: 'issues', subject_id: '400000000001', title: '퇴사자 계정 비활성화', status: 'open', severity: 'high', control,
  due_at: '2026-10-19T14:59:59+00:00', since_at: '2026-10-17T01:00:00+00:00', assigned_to_me: true, can_execute: true, record_version: 1,
  cve_ids: [], href: '/control-items/090001000001?tab=issue', actions: [{ type: 'open' }], ...extra,
});
const feed = (items, extra = {}) => ({
  scope: 'mine', data_as_of: '2026-10-22T01:00:00+00:00', display_name: '육은서', mood: 'worried',
  headline: '오늘 먼저 볼 일 1건, 제가 챙길게요.', top_line: items[0]?.say ?? '', items,
  counts: { overdue: 1, failed: 0, retest: 0, soon: 0, review: 0, pending: 0, total: items.length },
  effect: { fail_to_pass_days: 4, fail_to_pass_closed: 2, still_failing: 1, overdue: 1, blocked_outbound: 2, redacted_inbound: 0, window_days: 90 },
  unavailable_sources: [], fingerprint: 'a'.repeat(32), ...extra,
});
const json = (data, status = 200, headers = {}) => new Response(JSON.stringify(data), { status, headers });

test('feed polling sends the last ETag and treats 304 as unchanged', async () => {
  const seen = [];
  globalThis.fetch = async (url, options) => {
    seen.push([url, options.headers]);
    assert.equal(options.credentials, 'same-origin');
    return seen.length === 1 ? json(feed([item('issue_overdue:1', 1)]), 200, { ETag: 'W/"abc"' }) : new Response(null, { status: 304 });
  };
  const first = await fetchBuddyFeed('mine', null);
  assert.equal(first.changed, true);
  assert.equal(first.etag, 'W/"abc"');
  assert.deepEqual(await fetchBuddyFeed('mine', first.etag), { changed: false });
  assert.deepEqual(seen.map(([url]) => url), ['/api/v1/buddy/feed?scope=mine', '/api/v1/buddy/feed?scope=mine']);
  assert.deepEqual(seen[1][1], { 'If-None-Match': 'W/"abc"' });
});

test('unsafe links, unknown fields and foreign draft paths are rejected', async () => {
  globalThis.fetch = async () => json(feed([item('x', 1, { href: '//evil.test/x' })]));
  await assert.rejects(fetchBuddyFeed('mine', null), error => error.status === 502);
  globalThis.fetch = async () => json({ ...feed([]), injected: true });
  await assert.rejects(fetchBuddyFeed('mine', null), error => error.status === 502);
  globalThis.fetch = async () => json({ kind: 'issue_start', title: 't', summary: 's', requires_approval: true, can_execute: true,
    assignee: { id: null, display_name: '' }, control, fields: [], basis: [], generated_at: 'now',
    request: { method: 'POST', path: '/admin/delete-everything', body: {} } });
  await assert.rejects(draftAction('issue_start', '400000000001'), error => error.status === 502);
  await assert.rejects(draftAction('issue_start', '../x'), error => error.status === 404);
});

test('research links must be https', async () => {
  const research = (url) => ({ status: 'fresh', cve_id: 'CVE-2017-10271', stripped: [], outbound: { host: 'services.nvd.nist.gov', sent: 'cveId=CVE-2017-10271' },
    steps: [{ order: 1, text: '패치', source: { url, label: '벤더 보안 권고' } }] });
  globalThis.fetch = async () => json(research('https://www.oracle.com/security-alerts/cpuoct2017.html'));
  assert.equal((await researchCve('CVE-2017-10271')).steps[0].source.url, 'https://www.oracle.com/security-alerts/cpuoct2017.html');
  for (const bad of ['http://www.oracle.com/a', 'javascript:alert(1)', 'data:text/html,x', 'https://x.test/"onmouseover=1']) {
    globalThis.fetch = async () => json(research(bad));
    await assert.rejects(researchCve('CVE-2017-10271'), error => error.status === 502, bad);
  }
});

test('questions are length-checked before any request', async () => {
  globalThis.fetch = async () => { throw new Error('must not fetch'); };
  await assert.rejects(askBuddy('   '), error => error.status === 422);
  await assert.rejects(askBuddy('x'.repeat(501)), error => error.status === 422);
});

test('mood follows data, then time of day, and a pet wins for a moment', () => {
  const day = new Date('2026-10-22T03:00:00Z'); const night = new Date('2026-10-22T15:00:00Z');
  assert.equal(resolveMood({ feed: feed([item('a', 1)]), loading: false, error: false, petted: false, now: night }), 'worried');
  assert.equal(resolveMood({ feed: feed([], { mood: 'happy' }), loading: false, error: false, petted: false, now: night }), 'sleepy');
  assert.equal(resolveMood({ feed: feed([], { mood: 'happy' }), loading: false, error: false, petted: false, now: day }), 'happy');
  assert.equal(resolveMood({ feed: null, loading: true, error: false, petted: false, now: day }), 'thinking');
  assert.equal(resolveMood({ feed: null, loading: false, error: true, petted: false, now: day }), 'confused');
  assert.equal(resolveMood({ feed: feed([item('a', 1)]), loading: false, error: false, petted: true, now: day }), 'love');
});

test('the cat speaks first only for a greeting or something new', () => {
  const current = feed([item('a', 1), item('b', 2)]);
  assert.match(bubbleFor(current, [], true).text, /^오늘 먼저 볼 일 1건, 제가 챙길게요\. IAM-C-03/);
  assert.equal(bubbleFor(current, [], false), null);
  const fresh = newItems(current, new Set(['a']));
  assert.deepEqual(fresh.map(entry => entry.id), ['b']);
  const bubble = bubbleFor(current, fresh, false);
  assert.equal(bubble.itemId, 'b');
  assert.match(bubble.text, /새로 들어온/);
});

test('seen items are a per-viewer convenience that survives storage failures', () => {
  const store = new Map();
  const storage = { getItem: key => store.get(key) ?? null, setItem: (key, value) => store.set(key, value) };
  assert.equal(readSeen(storage, 'mine'), null);
  writeSeen(storage, 'mine', feed([item('a', 1)]));
  assert.deepEqual([...readSeen(storage, 'mine')], ['a']);
  const broken = { getItem: () => { throw new Error('blocked'); }, setItem: () => { throw new Error('blocked'); } };
  assert.equal(readSeen(broken, 'mine'), null);
  assert.doesNotThrow(() => writeSeen(broken, 'mine', feed([])));
});

test('stat bars and draft bodies', () => {
  assert.deepEqual(statBars(feed([]).counts).map(bar => bar.label), ['기한 초과', '판정 기다리는 실패', '재시험 대기', '기한·만료 임박']);
  assert.deepEqual([0, 2, 5, 9].map(barWidth), [0, 40, 100, 100]);
  const draft = { request: { body: { instance_control_id: control.id, severity: 'high', title: 'old', due_at: 'x' } }, fields: [
    { name: 'title', label: '제목', type: 'text', value: 'old', max: 300 },
    { name: 'severity', label: '심각도', type: 'select', value: 'high', options: [{ value: 'high', label: '높음' }, { value: 'low', label: '낮음' }] },
    { name: 'due_at', label: '개선 기한', type: 'date', value: '2026-11-05' },
  ] };
  assert.deepEqual(draftBody(draft, { title: '  새 제목 ', severity: 'low' }),
    { instance_control_id: control.id, severity: 'low', title: '새 제목', due_at: '2026-11-05T14:59:59.000Z' });
  assert.throws(() => draftBody(draft, { severity: 'urgent' }), /심각도/);
  assert.throws(() => draftBody(draft, { title: ' ' }), /제목/);
  assert.throws(() => draftBody(draft, { due_at: '11/05' }), /개선 기한/);
});

test('approval messages use the right object particle', () => {
  assert.equal(approvedMessage('issue_from_alert'), '개선과제를 등록했어요. 다음 확인 때 목록에 반영할게요.');
  assert.match(approvedMessage('issue_start'), /^조치 시작을 /);
  assert.match(approvedMessage('retest_request'), /^재시험 요청을 /);
});
