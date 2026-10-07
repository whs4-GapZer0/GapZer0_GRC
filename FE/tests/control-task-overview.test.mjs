import test from 'node:test';
import assert from 'node:assert/strict';
import { buildControlTaskCards } from '../lib/control-task-overview-model.ts';

const stamp = '2026-10-05T01:00:00+00:00';
const summaries = {
  evidence: '연결된 증적과 요청 상태를 확인하세요.',
  verification: '최신 완료 시험의 결과를 확인하세요.',
  improvement: '재시험을 기다리는 개선과제를 확인하세요.',
  history: '저장된 변경과 감사 기록을 확인하세요.',
};
const fact = count => ({ count, latest_at: stamp, truncated: false });
const result = {
  status: 'complete',
  sections: Object.fromEntries(Object.entries(summaries).map(([key, summary]) => [key, { summary, reference_ids: [] }])),
  facts: { evidence: fact(2), requests: fact(3), verification: fact(1), issues: fact(4), exceptions: fact(2), history: fact(7), audit: fact(3) },
  unavailable_sources: [],
};

test('each card keeps its generated summary and counts the matching snapshot sources', () => {
  const original = structuredClone(result);
  const cards = buildControlTaskCards(result, value => value);
  assert.deepEqual(cards.map(card => card.compactSummary), Object.values(summaries));
  assert.deepEqual(cards.map(card => card.count), [5, 1, 6, 10]);
  assert.ok(cards.every(card => card.aiGenerated));
  assert.match(cards[2].detail, /미완료 과제 4건 · 진행 중 예외 2건/);
  assert.match(cards[3].detail, /변경 이력 7건 · 감사 이력 3건/);
  assert.deepEqual(result, original);
});

test('partial or missing sources remain unknown without replacing the generated prose', () => {
  const partial = structuredClone(result);
  partial.status = 'partial';
  partial.unavailable_sources = ['issues'];
  delete partial.facts.issues;
  partial.facts.history.truncated = true;
  const cards = buildControlTaskCards(partial, value => value);
  assert.equal(cards[2].count, null);
  assert.equal(cards[2].compactSummary, summaries.improvement);
  assert.match(cards[2].detail, /조회 불가/);
  assert.equal(cards[3].count, 10);
  assert.match(cards[3].detail, /일부 근거만 요약/);
  delete partial.facts.requests;
  assert.equal(buildControlTaskCards(partial, value => value)[0].count, null);
});

test('each card displays only its own server descriptions without deriving counts from them', () => {
  const named = structuredClone(result);
  named.sections.verification.details = [{ text: '최신 완료 시험 ‘패치 적용 점검’: 통과 상태입니다.', reference_ids: ['r1'] }];
  named.sections.verification.details_truncated = true;
  const cards = buildControlTaskCards(named, value => value);
  assert.deepEqual(cards[1].recordDetails, ['최신 완료 시험 ‘패치 적용 점검’: 통과 상태입니다.']);
  assert.equal(cards[1].detailsTruncated, true);
  assert.equal(cards[1].count, 1);
  assert.equal(cards[0].recordDetails, undefined);
});

test('before generation counts are unknown and empty results do not claim AI generation', () => {
  const before = buildControlTaskCards(null, value => value);
  assert.ok(before.every(card => card.count === null && !card.aiGenerated));
  const empty = structuredClone(result);
  empty.status = 'insufficient_data';
  for (const section of Object.values(empty.sections)) section.summary = '확인 가능한 기록 없음';
  for (const source of Object.keys(empty.facts)) empty.facts[source] = fact(0);
  const cards = buildControlTaskCards(empty, value => value);
  assert.ok(cards.every(card => card.count === 0 && !card.aiGenerated && card.compactSummary === '확인 가능한 기록 없음'));
});
