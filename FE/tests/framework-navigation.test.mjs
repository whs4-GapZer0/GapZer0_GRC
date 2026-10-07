import test, { afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { defaultFramework, latestRelease, releasePath, listFrameworks, getFrameworkRelease, getFrameworkControl } from '../lib/api-framework-service.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });
const old = { id: '050001000001', version: '9.0', status: 'superseded', source_published_at: '2026-09-01', effective_at: '2026-09-01' };
const current = { ...old, id: '050001000002', version: '10.0', status: 'published' };
const framework = { id: '040001000001', framework_key: 'gapzero', title: 'GapZer0', latest_release_id: current.id, releases: [old, current] };
const catalog = { ...current, framework_id: framework.id, common_control_count: 0, common_controls: [] };
const json = (value, status = 200) => new Response(JSON.stringify(value), { status, headers: { 'content-type': 'application/json' } });
const controlDetail = {
  id: '080001000001', framework_release_id: current.id, control_key: 'GOV-C-01', control_class: 'common',
  version: '0.1', title: '전략 결과 검토·방향 조정', domain: 'Governance', objective: '위험관리 성과 검토',
  statement: '경영진이 승인 결과를 기록합니다.', scope_statement: '조직 전체', responsible_role: 'CEO / CISO',
  stakeholders: '내부감사\n각 업무부서', implementation_guidance: '1) 적용 대상을 확인한다.\n2) 검토 결과를 기록한다.',
  assessment_question: '1) 검토 계획이 있는가?\n2) 승인 기록이 있는가?', evidence_requirements: '계획서, 승인 기록',
  mapped_isms_p_items: ['1.4.2', '1.1.1'], mapped_csf_items: ['GV.OV-01'],
  isms_p_limitation: '국내 기준에서 추가 확인할 범위', csf_coverage: 'CSF 결과에 기여하는 범위',
  status: 'published', instance_control_count: 2,
};

test('loads all control detail fields from the selected release with session, cancellation and no caching', async () => {
  const controller = new AbortController();
  let calls = 0;
  globalThis.fetch = async (url, options) => {
    calls++;
    assert.equal(url, `/api/v1/framework-releases/${current.id}/${controlDetail.id}`);
    assert.equal(options.credentials, 'same-origin');
    assert.equal(options.cache, 'no-store');
    assert.equal(options.signal, controller.signal);
    assert.equal(options.body, undefined);
    return json(controlDetail);
  };
  assert.deepEqual(await getFrameworkControl(current.id, controlDetail.id, controller.signal), controlDetail);
  assert.equal(calls, 1);
});

test('rejects invalid control paths and mismatched release, control or required detail fields', async () => {
  globalThis.fetch = async () => { throw new Error('must not fetch'); };
  for (const [release, control] of [['../release', controlDetail.id], [current.id, '../control'], [current.id, 'GOV-C-01'], [current.id, '090001000001']]) {
    await assert.rejects(getFrameworkControl(release, control), error => error.status === 400);
  }
  for (const payload of [
    { ...controlDetail, id: '080001000002' }, { ...controlDetail, framework_release_id: old.id },
    { ...controlDetail, objective: undefined }, { ...controlDetail, assessment_question: null },
    { ...controlDetail, implementation_guidance: [] },
  ]) {
    globalThis.fetch = async () => json(payload);
    await assert.rejects(getFrameworkControl(current.id, controlDetail.id), error => error.status === 502);
  }
});

test('allows genuinely unregistered optional source fields without inventing detail content', async () => {
  const optional = ['scope_statement', 'stakeholders', 'implementation_guidance', 'evidence_requirements', 'isms_p_limitation', 'csf_coverage', 'instance_control_count'];
  const partial = Object.fromEntries(Object.entries(controlDetail).filter(([key]) => !optional.includes(key)));
  globalThis.fetch = async () => json(partial);
  const result = await getFrameworkControl(current.id, controlDetail.id);
  assert.deepEqual(result, partial);
  for (const key of optional) assert.equal(Object.hasOwn(result, key), false);
});

test('detail errors preserve authentication and availability status without exposing server details', async () => {
  for (const status of [401, 403, 404, 503]) {
    globalThis.fetch = async () => json({ detail: 'sensitive database detail' }, status);
    await assert.rejects(getFrameworkControl(current.id, controlDetail.id), error => error.status === status && !error.message.includes('sensitive'));
  }
});

test('accepts production seed key and unknown publication dates', async () => {
  const seeded = { ...framework, framework_key: 'gapzero-framework' };
  assert.equal(defaultFramework([{ ...framework, framework_key: 'other' }, seeded]), seeded);
  const undated = { ...catalog, source_published_at: null, effective_at: null };
  globalThis.fetch = async () => json(undated);
  assert.deepEqual(await getFrameworkRelease(current.id), undated);
});

test('uses backend latest ID, not first entry or lexical version sorting', () => {
  assert.equal(latestRelease(framework), current.id);
  assert.equal(latestRelease({ ...framework, latest_release_id: null }), null);
  assert.equal(latestRelease({ ...framework, latest_release_id: old.id }), null);
  assert.equal(latestRelease({ ...framework, latest_release_id: '050001999999' }), null);
});
test('selects GapZer0 explicitly and does not pick an arbitrary framework', () => {
  const other = { ...framework, id: '040001000002', framework_key: 'other' };
  assert.equal(defaultFramework([other, framework]), framework);
  assert.equal(defaultFramework([other, { ...other, id: '040001000003' }]), undefined);
  assert.equal(defaultFramework([]), undefined);
});
test('legacy links retain catalog filters and control selection only', () => {
  assert.equal(releasePath(current.id, 'class=Local&mapping=both&control=GOV-C-01&return_to=https://example.com'), '/framework-releases/050001000002?class=Local&mapping=both&control=GOV-C-01');
});
test('reads all framework pages with same-origin credentials and supports cancellation', async () => {
  const controller = new AbortController();
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push(url);
    assert.equal(options.credentials, 'same-origin');
    assert.equal(options.cache, 'no-store');
    assert.equal(options.signal, controller.signal);
    return calls.length === 1 ? json({ data: [], page: { next_cursor: 'a+/=' } }) : json({ data: [framework], page: { next_cursor: null } });
  };
  assert.deepEqual(await listFrameworks(controller.signal), [framework]);
  assert.match(calls[1], /cursor=a%2B%2F%3D/);
});
test('rejects repeated cursors instead of looping indefinitely', async () => {
  globalThis.fetch = async () => json({ data: [], page: { next_cursor: 'same' } });
  await assert.rejects(listFrameworks(), /반복/);
});
test('empty framework list and catalog remain valid empty results', async () => {
  globalThis.fetch = async () => json({ data: [], page: { next_cursor: null } });
  assert.deepEqual(await listFrameworks(), []);
  globalThis.fetch = async () => json(catalog);
  assert.deepEqual(await getFrameworkRelease(current.id), catalog);
});
test('HTTP errors preserve status without falling back to mock data', async () => {
  for (const status of [401, 403, 404, 503]) {
    globalThis.fetch = async () => json({ detail: 'sensitive server detail' }, status);
    await assert.rejects(getFrameworkRelease(current.id), error => error.status === status && !error.message.includes('sensitive'));
  }
});
test('rejects invalid IDs before fetch and malformed or mismatched API responses', async () => {
  globalThis.fetch = async () => { throw new Error('must not fetch'); };
  await assert.rejects(getFrameworkRelease('../other'), error => error.status === 400);
  for (const payload of [{}, { ...catalog, id: old.id }, { ...catalog, common_control_count: 1 }]) {
    globalThis.fetch = async () => json(payload);
    await assert.rejects(getFrameworkRelease(current.id), error => error.status === 502);
  }
  globalThis.fetch = async () => new Response('<html>login</html>');
  await assert.rejects(listFrameworks(), error => error.status === 502);
});
