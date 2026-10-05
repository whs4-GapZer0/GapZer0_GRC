import assert from 'node:assert/strict';
import { test } from 'node:test';
import { describeSourceReference, externalReferenceUrl } from '../lib/source-reference-display.ts';

test('S3 sources show readable bucket/file names without rewriting original references', () => {
  for (const [original, label] of [
    ['s3:ListBuckets', 'S3 버킷 목록'],
    ['s3://chibbo-foundation-dev', 'S3 버킷 · chibbo-foundation-dev'],
    ['s3://reports/exports/trivy.json#api:1.4', 'S3 보관 파일 · trivy.json · reports'],
    ['evidence:prowler-import', 'Prowler 보안 점검 보고서'],
  ]) {
    const value = describeSourceReference(original);
    assert.equal(value.label, label);
    assert.equal(value.original, original);
    assert.equal(value.href, null);
    assert.equal(value.hasDetails, true);
  }
});

test('published provider API contracts have useful names rather than paths and settings keys', () => {
  for (const [reference, label] of [
    ['/users?$select=id,userPrincipalName', '사용자 계정 정보'],
    ['/syscollector/{agent_id}/packages', '설치된 소프트웨어 목록'],
    ['/api/extras/config-contexts/{id}/', 'NetBox 승인 기준선'],
    ['netbox:config-context/42', 'NetBox 승인 기준선 · 42'],
    ['ec2:network-acl/acl-default', 'VPC 네트워크 접근 규칙 · acl-default'],
    ['logs:StartQuery', 'CloudWatch 로그 분석'],
    ['cloudtrail:LookupEvents|wazuh-alerts-*/_search', 'CloudTrail 감사 이벤트 · Wazuh 보안 경고 기록'],
    ['iam:GenerateCredentialReport, iam:GetCredentialReport', 'IAM 인증정보 보고서'],
    ['PROWLER_REPORT_S3_URI 또는 EVIDENCE_BUCKET/exports/prowler/chibbo/', 'Prowler 보안 점검 보고서'],
    ['TRIVY_SECRET_REPORT_URL 또는 TRIVY_SECRET_REPORT_S3_URI', 'Trivy 비밀정보 탐지 보고서'],
  ]) assert.equal(describeSourceReference(reference).label, label);
});

test('Google and GitHub links retain navigation while hiding opaque IDs and query strings', () => {
  const sheet = 'https://docs.google.com/spreadsheets/d/opaque-id/edit?token=opaque#gid=9&range=A4';
  assert.equal(describeSourceReference(sheet).label, 'Google Sheets 관리대장 · A4');
  assert.equal(describeSourceReference(sheet).href, sheet);
  assert.equal(describeSourceReference('https://drive.google.com/drive/folders/opaque-id').label, 'Google Drive 폴더');
  assert.equal(describeSourceReference('https://github.com/chibbo/grc/actions/runs/42').label, 'GitHub CI 실행 #42 · chibbo / grc');
});

test('document names and cell locations are decoded; arbitrary hosts remain identifiable', () => {
  const original = 'https://wiki.example.com/security/%EB%B3%B4%EC%95%88%20%EC%A0%95%EC%B1%85.pdf?download=1';
  assert.equal(describeSourceReference(original).label, '보안 정책.pdf · wiki.example.com');
  assert.equal(describeSourceReference('https://example.com/opaque-id?token=hidden').label, '웹 문서 · example.com');
  assert.equal(describeSourceReference('https://drive.example/ledger.xlsx#range=A7').label, 'ledger.xlsx · A7 · drive.example');
  assert.doesNotThrow(() => describeSourceReference('https://example.com/%broken.pdf'));
});

test('free text is preserved and unfamiliar technical references use an honest provider label', () => {
  const plain = describeSourceReference('관리대장.xlsx · personnel!A4');
  assert.equal(plain.label, '관리대장.xlsx · personnel!A4');
  assert.equal(plain.hasDetails, false);
  assert.equal(describeSourceReference('fixture:read', { source: 'Fixture Provider' }).label, 'Fixture Provider · 조회 기록');
  assert.equal(describeSourceReference(null).label, '출처 정보 없음');
  assert.equal(describeSourceReference('https://drive.google.com/file/d/id/view', { label: '승인된 보안 정책서' }).label, '승인된 보안 정책서');
});

test('only valid HTTPS references can become external navigation', () => {
  for (const unsafe of ['javascript:alert(1)', 'data:text/html,test', '//example.com/path', 'http://example.com', 'https://', 'https://user:pass@example.com', 'https://example.com/has spaces']) {
    assert.equal(externalReferenceUrl(unsafe), null, unsafe);
    assert.equal(describeSourceReference(unsafe).href, null, unsafe);
  }
  assert.equal(externalReferenceUrl(' https://example.com/path?q=1 '), 'https://example.com/path?q=1');
});
