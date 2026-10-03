import test from 'node:test';
import assert from 'node:assert/strict';
import { buildDashboard, filterTasks, seoulDay, usableVersion } from '../lib/dashboard-model.ts';
import { matchesMapping } from '../lib/catalog-mapping.ts';

const at = '2026-09-27T00:00:00Z';
const row = (id, judgment = 'passed') => ({ instance_control_id: id, common_control: { title: id, domain: 'Governance' }, owner: { display_name: 'owner' }, latest_judgment: judgment });
const version = { id: 'v1', review_status: 'accepted', content_status: 'available', storage_state: 'stored', reviewed_at: '2026-09-26T00:00:00Z', expires_at: null };
const link = (id, mode = 'rolling', snapshot = null) => ({ evidence_link: { instance_control_id: id, status: 'active', link_mode: mode, evidence_version_id: snapshot }, evidence_asset: { id: 'a1' }, usable_version: { id: 'v1' } });
const source = { instanceId: 'i1', asOf: at, evidenceAsOf: at, rows: [], links: [], assets: [], requests: [] };

test('empty data has no fabricated totals or tasks', () => {
  const result = buildDashboard(source, [], '2026-09-27');
  assert.deepEqual([result.total, result.passed, result.covered, result.openIssues], [0, 0, 0, 0]);
  assert.deepEqual(result.tasks, []);
});
test('deduplicates controls and evidence coverage, honors snapshot versions', () => {
  const result = buildDashboard({ ...source, rows: [row('c1'), row('c1'), row('c2', 'failed'), row('c3', 'untested')], links: [link('c1'), link('c1'), link('c2', 'snapshot', 'v0'), link('outside')], assets: [{ id: 'a1', versions: [version, { ...version, id: 'v0', review_status: 'rejected' }] }] }, [], '2026-09-27');
  assert.deepEqual([result.total, result.passed, result.covered], [3, 1, 1]);
  assert.equal(result.tasks.length, 1);
  assert.equal(result.tasks[0].kind, '실패 결과 검토');
  assert.equal(result.openIssues, 0);
  assert.deepEqual(result.domains[0], { name: 'Governance', total: 3, passed: 1, failed: 1, untested: 1, pending: 0 });
});
test('rejects unreviewed, unavailable, unretained and expired evidence including expiry boundary', () => {
  assert.equal(usableVersion(version, at), true);
  for (const changes of [{ reviewed_at: null }, { reviewed_at: '2026-09-28T00:00:00Z' }, { review_status: 'pending_review' }, { content_status: 'unavailable' }, { storage_state: 'not_stored' }, { expires_at: at }]) {
    assert.equal(usableVersion({ ...version, ...changes }, at), false);
  }
});
test('scopes local issues, excludes closed, uses approved exception expiry and sorts deadlines', () => {
  const issue = { id: 'one', instanceId: 'i1', state: 'open', owner: 'owner', dueOn: '2026-10-01', controlTitle: 'task', exception: null };
  const result = buildDashboard(source, [issue, issue, { ...issue, id: 'closed', state: 'closed' }, { ...issue, id: 'other', instanceId: 'i2' }, { ...issue, id: 'exception', exception: { status: 'approved', expiresOn: '2026-09-26' } }], '2026-09-27');
  assert.equal(result.openIssues, 2);
  assert.equal(result.tasks[0].id, 'issue:exception');
  assert.equal(result.tasks[0].due, '2026-09-26');
  assert.equal(result.tasks[0].kind, '예외 재검토');
});
test('deadline buckets include today through day seven, exclude undated tasks', () => {
  const tasks = [null, '2026-09-26', '2026-09-27', '2026-10-04', '2026-10-05'].map(due => ({ due }));
  assert.equal(filterTasks(tasks, 'all', '2026-09-27').length, 5);
  assert.deepEqual(filterTasks(tasks, 'overdue', '2026-09-27').map(t => t.due), ['2026-09-26']);
  assert.deepEqual(filterTasks(tasks, 'week', '2026-09-27').map(t => t.due), ['2026-09-27', '2026-10-04']);
  assert.equal(seoulDay('2026-09-26T15:00:00Z'), '2026-09-27');
});
test('mapping filters count controls with either or both mappings', () => {
  const controls = [{ ismsP: '1.1.1', nistCsf: 'GV.OC-01' }, { ismsP: '1.2.1', nistCsf: 'N/A' }, { ismsP: ' ', nistCsf: 'ID.AM-01' }];
  assert.equal(controls.filter(c => matchesMapping(c, 'isms')).length, 2);
  assert.equal(controls.filter(c => matchesMapping(c, 'csf')).length, 2);
  assert.equal(controls.filter(c => matchesMapping(c, 'both')).length, 1);
});


test('attention links open the matching control tab and preserve evidence selection', () => {
  const issue = { id: 'local-one', instanceId: 'i1', controlId: 'c1', state: 'open', owner: 'owner', dueOn: '2026-10-01', controlTitle: 'task' };
  const result = buildDashboard({ ...source, rows: [row('c1', 'failed')],
    requests: [{ id: 'r1', instance_control_id: 'c1', title: 'request', due_at: at, status: 'open' }],
    links: [link('c1')], assets: [{ id: 'a1', title: 'asset', latest_version: { ...version, review_status: 'pending_review' }, versions: [version] }]
  }, [issue], '2026-09-27');
  const href = id => result.tasks.find(task => task.id === id).href;
  assert.equal(href('test:c1'), '/control-items/c1?tab=test');
  assert.equal(href('issue:local-one'), '/control-items/c1?tab=issue');
  assert.equal(href('request:r1'), '/control-items/c1?tab=evidence');
  assert.equal(href('asset:a1'), '/evidence?evidence=a1&instance=i1');
});
