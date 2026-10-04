import test from 'node:test';
import assert from 'node:assert/strict';
import { frameworkCatalog } from '../lib/framework-catalog.ts';
import { sortFrameworkControls } from '../lib/framework-order.ts';

const controls = keys => keys.map(control_key => ({ control_key }));
const keys = items => items.map(item => item.control_key);

test('uses the complete worksheet domain order, starting with GOV', () => {
  const expected = ['GOV', 'AST', 'CON', 'HRS', 'IAM', 'INF', 'ISA', 'IEM', 'LCM', 'PHY', 'APP', 'SCF', 'SUP', 'SNS', 'TVM'];
  const alphabetical = expected.map(domain => `${domain}-C-01`).sort();
  assert.deepEqual(keys(sortFrameworkControls(controls(alphabetical))), expected.map(domain => `${domain}-C-01`));
});

test('matches every one of the 121 source catalog rows, not just the first domain', () => {
  const expected = frameworkCatalog.map(control => control.id);
  assert.equal(expected.length, 121);
  assert.equal(expected[0], 'GOV-C-01');
  assert.deepEqual(keys(sortFrameworkControls(controls([...expected].sort()))), expected);
  assert.deepEqual(keys(sortFrameworkControls(controls([...expected].reverse()))), expected);
});

test('orders Common, Enhancement, Local and control numbers naturally within a domain', () => {
  const input = ['GOV-E-01', 'GOV-C-10', 'GOV-L-01', 'GOV-C-2', 'GOV-C-01'];
  assert.deepEqual(keys(sortFrameworkControls(controls(input))), ['GOV-C-01', 'GOV-C-2', 'GOV-C-10', 'GOV-E-01', 'GOV-L-01']);
});

test('retains unknown domains and classes with a deterministic fallback order', () => {
  const input = ['ZZZ-C-10', 'GOV-X-01', 'AAA-C-01', 'TVM-E-01', 'GOV-E-01', 'ZZZ-C-2'];
  assert.deepEqual(keys(sortFrameworkControls(controls(input))), ['GOV-E-01', 'GOV-X-01', 'TVM-E-01', 'AAA-C-01', 'ZZZ-C-2', 'ZZZ-C-10']);
});

test('does not mutate the API array or replace control objects and their metadata', () => {
  const source = Object.freeze([
    Object.freeze({ control_key: 'AST-C-01', id: '060001000018', title: 'Asset', instance_control_count: 3 }),
    Object.freeze({ control_key: 'GOV-C-01', id: '060001000001', title: 'Governance', instance_control_count: 2 }),
  ]);
  const sorted = sortFrameworkControls(source);
  assert.notEqual(sorted, source);
  assert.equal(sorted[0], source[1]);
  assert.equal(sorted[1], source[0]);
  assert.deepEqual(keys(source), ['AST-C-01', 'GOV-C-01']);
});

test('class and domain filtering preserves worksheet order', () => {
  const sorted = sortFrameworkControls(controls(frameworkCatalog.map(control => control.id).reverse()));
  for (const matches of [key => key.includes('-E-'), key => key.startsWith('IAM-')]) {
    assert.deepEqual(keys(sorted.filter(control => matches(control.control_key))), frameworkCatalog.map(control => control.id).filter(matches));
  }
});

test('handles empty and single-item releases', () => {
  assert.deepEqual(sortFrameworkControls([]), []);
  assert.deepEqual(keys(sortFrameworkControls(controls(['GOV-C-01']))), ['GOV-C-01']);
});
