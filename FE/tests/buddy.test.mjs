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
  effect: { fail_to_pass_days: 4, fail_to_pass_closed: 2, still_failing: 1, overdue: 1, blocked_outbound: 2, redacted_inbound: 0, window_days: 90, verified_today: 0 },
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

test('exception drafts leave the reason to the person and only require compensating controls when chosen', () => {
  const draft = { request: { body: { exception_type: 'risk_acceptance', risk_rationale: '', compensating_controls: '' } }, fields: [
    { name: 'exception_type', label: '예외 종류', type: 'select', value: 'risk_acceptance', options: [{ value: 'risk_acceptance', label: '위험 수용' }, { value: 'compensating_control', label: '보완 통제로 대신함' }] },
    { name: 'risk_rationale', label: '예외 사유', type: 'textarea', value: '', max: 10000 },
    { name: 'compensating_controls', label: '보완 통제', type: 'textarea', value: '', max: 10000, optional: true, required_when: { field: 'exception_type', value: 'compensating_control' } },
  ] };
  assert.throws(() => draftBody(draft, {}), /예외 사유를 적어 주세요/);
  assert.deepEqual(draftBody(draft, { risk_rationale: ' 분기 안에 고쳐요 ' }), { exception_type: 'risk_acceptance', risk_rationale: '분기 안에 고쳐요' });
  assert.throws(() => draftBody(draft, { exception_type: 'compensating_control', risk_rationale: '이유' }), /보완 통제를 적어 주세요/);
  assert.equal(approvedMessage('exception_from_alert'), '예외 검토를 등록했어요. 다음 확인 때 목록에 반영할게요.');
});

test('guide responses are validated and point at exact places', async () => {
  const { readFileSync } = await import('node:fs');
  const guides = JSON.parse(readFileSync(new URL('./fixtures/buddy-guides.json', import.meta.url), 'utf8'));
  const { fetchGuide, lookupReference, polishGuide, saveFixLocation } = await import('../lib/buddy-api.ts');
  const { causeTone, pointerText, repoLink, stepOriginLabel } = await import('../lib/buddy-model.ts');
  const calls = [];
  globalThis.fetch = async (url, options = {}) => {
    calls.push([url, options.method ?? 'GET', options.headers, options.body]);
    if (url.endsWith('/fix-locations')) return json({ instance_control_id: '090001000001', location_key: 'user.ab12cd34ef', version: 1, status: 'active' }, 201);
    if (url.endsWith('/polish')) return json({ instance_control_id: '090001000001', source: 'rules', message: 'AI 문장 다듬기가 꺼져 있어 원래 문장을 보여 드려요.', steps: [] });
    if (url.endsWith('/buddy/references')) return json({ kind: 'prowler', id: 's3_bucket_public_access', status: 'disabled', message: '꺼져 있어요', outbound: null, source_label: 'Prowler Hub' });
    return json(guides['SNS-C-01']);
  };
  const guide = await fetchGuide('090001000001');
  assert.equal(guide.problems[0].cause, 'violation');
  const nacl = guide.fix_locations.find(location => location.pointer.type === 'repo');
  assert.equal(pointerText(nacl), 'infra/lib/platform-stack.ts › ChibboFoundationStack › Vpc');
  assert.match(repoLink(nacl), /^https:\/\/github\.com\/whs4-GapZer0\/virtual_chibbo\/blob\/[0-9a-f]{40}\/infra\/lib\/platform-stack\.ts$/);
  assert.equal(repoLink({ pointer: { type: 'repo', path: '../secrets' }, repo: nacl.repo }), null);
  assert.equal(pointerText({ pointer: { type: 'grc_setting', store: 'security-connectors', keys: ['NETBOX_API_URL'] } }), 'security-connectors › NETBOX_API_URL');
  assert.deepEqual(['violation', 'config_missing', 'evidence_due'].map(causeTone), ['fail', 'pending', 'neutral']);
  assert.equal(stepOriginLabel('location:test.sns-c-01.nacl'), '우리 지도');
  assert.equal((await polishGuide('090001000001')).source, 'rules');
  assert.equal((await lookupReference('prowler', 's3_bucket_public_access')).status, 'disabled');
  assert.equal(calls.at(-1)[3], JSON.stringify({ id: 'prowler:s3_bucket_public_access' }));
  await saveFixLocation('090001000001', { base_version: 0, kind: 'external', title: '콘솔', change: '확인', pointer: { type: 'external', system: 'AWS' } }, 'key-1');
  assert.equal(calls.at(-1)[2]['Idempotency-Key'], 'key-1');
  globalThis.fetch = async () => json({ ...guides['SNS-C-01'], fix_locations: [{ ...nacl, repo: { ...nacl.repo, url: 'javascript:alert(1)' } }] });
  await assert.rejects(fetchGuide('090001000001'), /확인하지 못해/);
  await assert.rejects(fetchGuide('../x'), /찾지 못했어요/);
});

test('every deck guide parses, and feed items carry a guide action', async () => {
  const { readFileSync } = await import('node:fs');
  const { buddyGuide, buddyItem } = await import('../lib/buddy-api.ts');
  const guides = JSON.parse(readFileSync(new URL('./fixtures/buddy-guides.json', import.meta.url), 'utf8'));
  for (const [key, guide] of Object.entries(guides)) assert.equal(buddyGuide.safeParse(guide).success, true, key);
  assert.equal(buddyItem.safeParse(item('x', 1, { actions: [{ type: 'open' }, { type: 'guide', target_id: '090001000001' }, { type: 'draft', draft: 'exception_from_alert', target_id: '200000000001' }] })).success, true);
  assert.equal(buddyItem.safeParse(item('x', 1, { actions: [{ type: 'guide', target_id: '../1' }] })).success, false);
});

/* ── 에이전트 ─────────────────────────────────────────────────────────── */

const { contextFromLocation, pageLabels } = await import('../lib/buddy-page-context.ts');
const { getAgentRun, orderQueue, readPageContext, startAgentRun } = await import('../lib/buddy-api.ts');

test('the page context carries only the page name and record ids from the URL', () => {
  const at = (path, query = '') => contextFromLocation(path, new URLSearchParams(query));
  assert.deepEqual(at('/'), { page: 'overview' });
  assert.deepEqual(at('/control-items/090001000001', 'tab=issue'), { page: 'control', instance_control_id: '090001000001', tab: 'issue' });
  assert.deepEqual(at('/control-items/not-an-id'), { page: 'other' });
  assert.deepEqual(at('/internal-management'), { page: 'internal_management' });
  assert.deepEqual(at('/evidence', 'evidence=200000000001&instance=030001000001&q=secret'), { page: 'evidence', evidence_id: '200000000001', instance_id: '030001000001' });
  assert.deepEqual(at('/evidence/audit-package'), { page: 'audit_package' });
  assert.deepEqual(at('/framework-releases/010000000001', 'control=iam-c-03'), { page: 'catalog_control', control_key: 'IAM-C-03', release_id: '010000000001' });
  assert.deepEqual(at('/improvements', 'issue=400000000001'), { page: 'improvements', issue_id: '400000000001' });
  assert.deepEqual(at('/instances'), { page: 'instances' });
  assert.deepEqual(at('/somewhere/else'), { page: 'other' });
  for (const page of ['overview', 'control', 'internal_management', 'other']) assert.ok(pageLabels[page]);
});

const run = (extra = {}) => ({
  run_id: 'run_' + 'a'.repeat(20), thread_id: 'thr_' + 'b'.repeat(20), question: '사내 관리에서 뭐가 불안정해?', status: 'done', mode: 'llm', page: 'internal_management',
  steps: [
    { ordinal: 0, kind: 'plan', label: '계획: 화면 문맥 확인 → 연결 상태 확인', tool: null, sources: [], error: false, plan: ['화면 문맥 확인', '연결 상태 확인'] },
    { ordinal: 1, kind: 'tool', label: '수집 원천 연결 상태를 확인했어요', tool: 'connection_health',
      sources: [{ label: 'GapZer0 가이드라인 TVM-C-01', url: 'https://docs.whs4-gapzer0.kro.kr/controls#tvm-c-01' }, { label: '사내 관리', href: '/internal-management' }], error: false, plan: [] },
  ],
  answer: { text: 'NetBox 연결이 불안정해요.', citations: [{ label: '사내 관리', href: '/internal-management' }], proposals: [], follow_ups: ['어떤 설정이 필요해?'], mode: 'llm', note: '', focus: ['TVM-C-01'] },
  created_at: '2026-10-23T01:00:00+00:00', finished_at: '2026-10-23T01:00:04+00:00', ...extra,
});

test('agent runs render only https or in-app sources', async () => {
  globalThis.fetch = async () => json(run());
  const ok = await getAgentRun('run_' + 'a'.repeat(20));
  assert.equal(ok.steps[1].sources.length, 2);
  for (const bad of ['javascript:alert(1)', 'http://docs.whs4-gapzer0.kro.kr/', '//evil.test/x']) {
    const broken = run();
    broken.answer.citations = [{ label: 'x', url: bad }];
    globalThis.fetch = async () => json(broken);
    await assert.rejects(getAgentRun('run_' + 'a'.repeat(20)), error => error.status === 502, bad);
  }
  const offsite = run();
  offsite.answer.citations = [{ label: 'x', href: 'https://evil.test/' }];
  globalThis.fetch = async () => json(offsite);
  await assert.rejects(getAgentRun('run_' + 'a'.repeat(20)), error => error.status === 502);
  await assert.rejects(getAgentRun('../runs'), error => error.status === 404);
});

test('용어 풀이 comes only as plain text with an optional https guideline link', async () => {
  const withTerms = run();
  withTerms.answer.terms = [
    { id: 'sys:netbox', term: 'NetBox', plain: '회사의 네트워크·서버·IP 주소를 정리해 두는 자산 대장 시스템이에요.' },
    { id: 'guide:6', term: 'Control Class(통제 유형)', plain: '분류입니다.', url: 'https://docs.whs4-gapzer0.kro.kr/terms/' },
  ];
  globalThis.fetch = async () => json(withTerms);
  assert.equal((await getAgentRun('run_' + 'a'.repeat(20))).answer.terms.length, 2);
  for (const bad of [{ id: 'x', term: 'x', plain: 'x', url: 'javascript:alert(1)' }, { id: 'x', term: 'x', plain: 'x', html: '<b>' }]) {
    const broken = run();
    broken.answer.terms = [bad];
    globalThis.fetch = async () => json(broken);
    await assert.rejects(getAgentRun('run_' + 'a'.repeat(20)), error => error.status === 502, JSON.stringify(bad));
  }
  globalThis.fetch = async () => json(run());  // runs saved before terms existed still read
  assert.equal((await getAgentRun('run_' + 'a'.repeat(20))).answer.terms, undefined);
});

test('a question starts a run with the page context and no other fields', async () => {
  let sent = null;
  globalThis.fetch = async (url, options) => { sent = [url, JSON.parse(options.body)]; return json({ run_id: 'run_' + 'c'.repeat(20), thread_id: 'thr_' + 'd'.repeat(20), status: 'running' }, 202); };
  const started = await startAgentRun('  이 화면에서 뭐부터 해?  ', { page: 'internal_management' }, 'thr_' + 'd'.repeat(20));
  assert.equal(started.run_id, 'run_' + 'c'.repeat(20));
  assert.deepEqual(sent, ['/api/v1/buddy/agent/runs', { question: '이 화면에서 뭐부터 해?', context: { page: 'internal_management' }, thread_id: 'thr_' + 'd'.repeat(20) }]);
  globalThis.fetch = async () => { throw new Error('must not fetch'); };
  await assert.rejects(startAgentRun(' ', null, null), error => error.status === 422);
});

test('queue order and page facts keep to known actions and in-app links', async () => {
  const order = { source: 'ai', order: [{ id: 'issue_overdue:1', why: '기한 3일 초과라 먼저예요.', rule_rank: 2 }], first: { id: 'issue_overdue:1', action: 'guide', why: '길잡이부터 열어요.' }, fingerprint: 'f'.repeat(32), message: '' };
  globalThis.fetch = async () => json(order);
  assert.equal((await orderQueue('mine')).first.action, 'guide');
  globalThis.fetch = async () => json({ ...order, first: { ...order.first, action: 'approve' } });
  await assert.rejects(orderQueue('mine'), error => error.status === 502);
  const brief = { page: 'internal_management', title: '사내 관리', context: { page: 'internal_management' },
    facts: [{ text: 'NetBox 연결 실패 3건', tone: 'fail', href: '/internal-management' }], records: {}, suggestions: ['불안정한 연결 알려줘'], sources: [] };
  globalThis.fetch = async () => json(brief);
  assert.equal((await readPageContext({ page: 'internal_management' })).facts[0].tone, 'fail');
  globalThis.fetch = async () => json({ ...brief, facts: [{ ...brief.facts[0], href: 'https://evil.test/' }] });
  await assert.rejects(readPageContext({ page: 'internal_management' }), error => error.status === 502);
});
