import test, { afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ConnectionError, connectionList, getConnection, listConnections, saveConnection, storeNames, testConnection } from '../lib/connections-api.ts';
import { buildDraft, emptyRequired, hasChanges, listItems, parseAppJson, sections, toggleItem } from '../lib/connections-model.ts';

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

const status = (code = 'partial', extra = {}) => ({ code, label: code === 'connected' ? '연결됨' : '일부만 연결됨', missing: ['저장소'], env_overrides: [], ...extra });
const card = (extra = {}) => ({
  id: 'github', name: '코드 저장소(GitHub)', technical: 'GitHub REST API', summary: '기본 브랜치 보호를 읽어요.', order: 3, needs: [],
  status: status(), controls: ['SCF-C-01'], control_count: 1, last_test: null, last_save: null, ...extra,
});
const field = (key, extra = {}) => ({
  key, label: key, help: '', kind: 'text', required: false, advanced: false, default: '', example: '', discover: null, one_of: null,
  deployment: false, group: '', source: 'unset', configured: false, editable: true, value: '', hint: '', ...extra,
});
const detail = (extra = {}) => ({
  system: card(), can_manage: true, version: 'a'.repeat(24),
  fields: [field('GITHUB_TOKEN', { kind: 'secret', required: true, configured: true, source: 'secret', hint: '…7f3a', value: null }),
    field('GITHUB_OWNER', { required: true, value: 'acme', source: 'secret', configured: true }), field('GITHUB_REPOSITORY', { required: true })],
  prerequisites: ['토큰을 만들어요.'], permissions: [], docs: [], needs: [], controls: [{ key: 'SCF-C-01', title: '' }], history: [],
  store: { label: '메모리', available: { security: true, wazuh: true, lab: false }, writable: true }, aws: null, google: null, ...extra,
});
const respond = (body, statusCode = 200) => async () => new Response(JSON.stringify(body), { status: statusCode, headers: { 'Content-Type': 'application/json' } });

test('the list and a card are validated, and an unexpected field is refused', async () => {
  const list = { can_manage: false, store: { label: 'AWS Secrets Manager', available: { security: true, wazuh: true, lab: false }, writable: true },
    summary: { controls_total: 33, controls_ready: 4, connected: 2, partial: 1, missing: 10, total: 13, next: { system: 'aws', gain: 5 } }, systems: [card()] };
  globalThis.fetch = respond(list);
  assert.equal((await listConnections()).summary.next.system, 'aws');
  globalThis.fetch = respond({ ...list, systems: [{ ...card(), value: 'leak' }] });
  await assert.rejects(listConnections(), (error) => error instanceof ConnectionError && error.status === 502);
  globalThis.fetch = respond(detail());
  assert.equal((await getConnection('github')).fields[0].hint, '…7f3a');
});

// The screen refuses any response it does not recognise, so a secret the server adds must be added here too
// (a third secret, `lab`, once broke the whole page this way).
test('the secrets the screen expects are the secrets the server reads', () => {
  const store = readFileSync(new URL('../../BE/gapzero/connections/store.py', import.meta.url), 'utf8');
  const names = store.match(/^NAMES = \(([^)]*)\)/m)[1].match(/"(\w+)"/g).map(name => name.slice(1, -1));
  assert.deepEqual([...storeNames].sort(), [...names].sort());
  assert.deepEqual(Object.keys(connectionList.shape.store.shape.available.shape).sort(), [...names].sort());
});

test('problems become plain messages with their code', async () => {
  globalThis.fetch = respond({ status: 409, code: 'CONNECTION_VERSION_CONFLICT', detail: '그사이 다른 사람이 이 연결을 바꿨어요.' }, 409);
  await assert.rejects(saveConnection('github', 'a'.repeat(24), { values: {}, secrets: {}, clear: [] }, crypto.randomUUID()),
    (error) => error.code === 'CONNECTION_VERSION_CONFLICT' && error.message.startsWith('그사이'));
  globalThis.fetch = async () => { throw new TypeError('offline'); };
  await assert.rejects(getConnection('github'), (error) => error.status === 0);
});

test('only changed values and typed secrets are sent; saving sends the idempotency key', async () => {
  const fields = detail().fields;
  const draft = buildDraft(fields, { GITHUB_OWNER: 'acme', GITHUB_REPOSITORY: 'web' }, { GITHUB_TOKEN: '  ' }, new Set());
  assert.deepEqual(draft, { values: { GITHUB_REPOSITORY: 'web' }, secrets: {}, clear: [] });
  assert.equal(hasChanges(buildDraft(fields, { GITHUB_OWNER: 'acme' }, {}, new Set())), false);
  const cleared = buildDraft(fields, {}, { GITHUB_TOKEN: 'new' }, new Set(['GITHUB_TOKEN']));
  assert.deepEqual(cleared, { values: {}, secrets: {}, clear: ['GITHUB_TOKEN'] });
  let sent;
  globalThis.fetch = async (url, init) => { sent = { url, init }; return respond({ system: 'github', outcome: 'ok', steps: [], tested_at: 'x', unsaved: true })(); };
  await testConnection('github', draft);
  assert.equal(sent.url, '/api/v1/connections/github/test');
  assert.deepEqual(JSON.parse(sent.init.body), { values: { GITHUB_REPOSITORY: 'web' }, secrets: {} });
  globalThis.fetch = async (url, init) => { sent = { url, init }; return respond({ status: 403, detail: '연동 관리자만 할 수 있어요.' }, 403)(); };
  const key = crypto.randomUUID();
  await assert.rejects(saveConnection('github', 'a'.repeat(24), draft, key));
  assert.equal(sent.init.method, 'PUT');
  assert.equal(sent.init.headers['Idempotency-Key'], key);
});

test('pasted app JSON fills the three boxes from either output shape', () => {
  assert.deepEqual(parseAppJson('{"appId":"a","displayName":"x","password":"p","tenant":"t"}'), { tenant: 't', clientId: 'a', secret: 'p' });
  assert.deepEqual(parseAppJson('{"clientId":"a","clientSecret":"p","tenantId":"t"}'), { tenant: 't', clientId: 'a', secret: 'p' });
  assert.equal(parseAppJson('not json'), null);
  assert.equal(parseAppJson('[1]'), null);
});

test('lists are one per line on screen and toggle from a picked list', () => {
  assert.deepEqual(listItems('["/a","/b"]'), ['/a', '/b']);
  assert.deepEqual(listItems('a/b, c/d\nc/d'), ['a/b', 'c/d']);
  assert.equal(toggleItem('a\nb', 'b'), 'a');
  assert.equal(toggleItem('a', 'c'), 'a\nc');
});

test('empty required boxes and grouping', () => {
  const fields = [
    field('URL', { required: true }), field('KEY', { kind: 'secret', one_of: 'auth' }), field('TOKEN', { kind: 'secret', one_of: 'auth', advanced: true }),
    field('REGION', { deployment: true }), field('LIMIT', { advanced: true, kind: 'number' }), field('A', { group: 'Prowler' }), field('ENV', { required: true, source: 'env', editable: false }),
  ];
  assert.deepEqual(emptyRequired(fields, {}, {}, new Set()), ['URL', 'KEY']);
  assert.deepEqual(emptyRequired(fields, { URL: 'https://x' }, { TOKEN: 't' }, new Set()), []);
  const grouped = sections(fields);
  assert.deepEqual(grouped.basic.map((section) => [section.group, section.fields.map((item) => item.key)]), [['', ['URL', 'KEY', 'ENV']], ['Prowler', ['A']]]);
  assert.deepEqual(grouped.advanced.map((item) => item.key), ['TOKEN', 'LIMIT']);
  assert.deepEqual(grouped.deployment.map((item) => item.key), ['REGION']);
});
