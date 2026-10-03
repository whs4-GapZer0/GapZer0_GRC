-- Local/demo data for the evidence screens. Mirrors FE/lib/evidence-mock-data.ts so the
-- same screens show the same rows in mock and live mode. Safe to re-run.
-- Instance control IDs match the FE routes (/control-items/{id}).
-- Not a migration: never applied automatically in AWS.

INSERT INTO iam.users (id, email, display_name) VALUES
    ('010001000001', 'kim@demo.gapzero', '김대리'),
    ('010001000002', 'lee@demo.gapzero', '이과장'),
    ('010001000003', 'yuk@demo.gapzero', '육은서'),
    ('010001000004', 'jaeyoon@demo.gapzero', '재윤 이'),
    ('010001000005', 'park@demo.gapzero', '박과장'),
    ('010001000901', 'aws-iam-collector@demo.gapzero', 'AWS IAM 수집기'),
    ('010001000902', 'github-collector@demo.gapzero', 'GitHub 수집기'),
    ('010001000903', 'mock-collector@demo.gapzero', 'Mock 수집기')
ON CONFLICT (id) DO NOTHING;

INSERT INTO grc.instances (id, instance_type, name, owner_id) VALUES
    ('030001000001', 'service', '고객 서비스 A', '010001000001'),
    ('030001000002', 'legal_entity', '해외 법인 C', '010001000002'),
    ('030001000003', 'system', '본사 보안 플랫폼', '010001000003'),
    ('030001000004', 'system', 'AWS 운영 플랫폼', '010001000004')
ON CONFLICT (id) DO NOTHING;

INSERT INTO grc.instance_controls (id, instance_id, common_control_id, owner_id, frequency) VALUES
    ('090001000001', '030001000001', '080000000001', '010001000001', 'quarterly'),  -- GOV-C-01
    ('090001000002', '030001000001', '080000000002', '010001000001', 'annual'),     -- GOV-C-02
    ('090001000066', '030001000001', '080000000018', '010001000001', 'quarterly'),  -- AST-C-01
    ('090001000089', '030001000001', '080000000041', '010001000001', 'quarterly'),  -- IAM-C-01
    ('090001000091', '030001000001', '080000000043', '010001000001', 'quarterly'),  -- IAM-C-03
    ('090001000160', '030001000001', '080000000112', '010001000001', 'quarterly'),  -- TVM-C-01
    ('090001000404', '030001000004', '080000000041', '010001000004', 'daily'),      -- IAM-C-01
    ('090001000458', '030001000004', '080000000095', '010001000004', 'daily'),      -- SCF-C-01
    ('090001000457', '030001000004', '080000000094', '010001000004', 'daily')       -- APP-E-01
ON CONFLICT (id) DO NOTHING;

INSERT INTO evidence.evidence_assets (id, asset_key, owner_instance_id, owner_id, title, media_type, source_type, classification, created_at) VALUES
    ('110001000001', 'EVD-001', '030001000001', '010001000901', 'IAM 자격증명 보고서', 'text/csv', 'connector', 'confidential', '2026-05-17T01:00:00Z'),
    ('110001000002', 'EVD-002', '030001000001', '010001000005', '퇴사자 계정 회수 내역', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'manual_upload', 'confidential', '2026-09-10T02:00:00Z'),
    ('110001000003', 'EVD-003', '030001000004', '010001000902', 'main 브랜치 보호 설정', 'application/json', 'connector', 'internal', '2026-08-15T00:00:00Z'),
    ('110001000004', 'EVD-004', '030001000001', '010001000001', '정보보호 전략·정책', 'application/pdf', 'manual_upload', 'internal', '2025-03-31T00:00:00Z'),
    ('110001000005', 'EVD-005', '030001000001', '010001000005', '경영진 보고·승인 기록', 'application/pdf', 'manual_upload', 'internal', '2026-07-02T00:00:00Z'),
    ('110001000006', 'EVD-006', '030001000001', '010001000004', 'KPI/KRI 및 개선계획', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'manual_upload', 'internal', '2026-09-12T00:00:00Z'),
    ('110001000007', 'EVD-007', '030001000001', '010001000001', '자산 목록', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'manual_upload', 'internal', '2026-04-01T00:00:00Z'),
    ('110001000008', 'EVD-008', '030001000001', '010001000001', '취약점 점검 결과', 'text/html', 'external_reference', 'confidential', '2026-08-20T00:00:00Z'),
    ('110001000009', 'EVD-009', '030001000004', '010001000903', '보안 설정 점검 결과 (Mock)', 'application/json', 'connector', 'internal', '2026-09-01T00:00:00Z'),
    ('110001000010', 'EVD-010', '030001000001', '010001000005', '위험등록부 검토본', 'application/pdf', 'manual_upload', 'internal', '2026-09-19T00:00:00Z')
ON CONFLICT (id) DO NOTHING;

-- storage_reference 'evidence/0001/seed/...' objects are created by BE/dev_setup.py (placeholder bytes + real SHA-256).
INSERT INTO evidence.evidence_versions (id, evidence_asset_id, version_no, storage_reference, original_url, content_status, submitted_by, submitted_at, valid_until, metadata) VALUES
    ('120001000001', '110001000001', 3, 'evidence/0001/seed/120001000001', NULL, 'available', '010001000901', '2026-06-16T00:10:00Z', '2026-08-15', '{"original_filename": "credential-report-2026-06-16.csv", "connector": "aws_iam", "source_generated_at": "2026-06-15T22:41:00Z", "collected_at": "2026-06-16T00:10:00Z"}'),
    ('120001000002', '110001000001', 4, 'evidence/0001/seed/120001000002', NULL, 'available', '010001000901', '2026-08-17T00:10:00Z', '2026-11-01', '{"original_filename": "credential-report-2026-08-17.csv", "connector": "aws_iam", "source_generated_at": "2026-08-16T21:05:00Z", "collected_at": "2026-08-17T00:10:00Z"}'),
    ('120001000003', '110001000001', 5, 'evidence/0001/seed/120001000003', NULL, 'available', '010001000901', '2026-09-22T00:10:00Z', '2026-12-21', '{"original_filename": "credential-report-2026-09-22.csv", "connector": "aws_iam", "source_generated_at": "2026-09-21T23:30:00Z", "collected_at": "2026-09-22T00:10:00Z"}'),
    ('120001000004', '110001000002', 1, 'evidence/0001/seed/120001000004', NULL, 'available', '010001000005', '2026-09-10T02:00:00Z', NULL, '{"original_filename": "leaver-accounts-2026-07.xlsx"}'),
    ('120001000005', '110001000002', 2, 'evidence/0001/seed/120001000005', NULL, 'available', '010001000005', '2026-09-21T06:00:00Z', NULL, '{"original_filename": "leaver-accounts-2026-08.xlsx"}'),
    ('120001000006', '110001000003', 1, 'evidence/0001/seed/120001000006', NULL, 'available', '010001000902', '2026-08-15T00:00:00Z', '2026-09-20', '{"original_filename": "branch-protection-main.json", "connector": "github", "source_generated_at": "2026-08-15T00:00:00Z", "collected_at": "2026-08-15T00:00:00Z"}'),
    ('120001000007', '110001000004', 2, 'evidence/0001/seed/120001000007', NULL, 'available', '010001000001', '2025-03-31T00:00:00Z', '2026-03-31', '{"original_filename": "security-strategy-policy-v2.pdf"}'),
    ('120001000008', '110001000004', 3, 'evidence/0001/seed/120001000008', NULL, 'available', '010001000001', '2026-03-30T00:00:00Z', '2027-03-31', '{"original_filename": "security-strategy-policy-v3.pdf"}'),
    ('120001000009', '110001000005', 1, 'evidence/0001/seed/120001000009', NULL, 'available', '010001000005', '2026-07-02T00:00:00Z', '2026-09-30', '{"original_filename": "security-committee-minutes-q2.pdf"}'),
    ('120001000010', '110001000006', 1, 'evidence/0001/seed/120001000010', NULL, 'available', '010001000004', '2026-09-12T00:00:00Z', NULL, '{"original_filename": "risk-kpi-kri-improvement-plan.xlsx"}'),
    ('120001000011', '110001000006', 2, 'evidence/0001/seed/120001000011', NULL, 'available', '010001000004', '2026-09-23T00:00:00Z', NULL, '{"original_filename": "risk-kpi-kri-improvement-plan-signed.xlsx"}'),
    ('120001000012', '110001000007', 1, 'evidence/0001/seed/120001000012', NULL, 'available', '010001000001', '2026-04-01T00:00:00Z', '2026-07-01', '{"original_filename": "asset-inventory-2026-q1.xlsx"}'),
    ('120001000013', '110001000007', 2, 'evidence/0001/seed/120001000013', NULL, 'available', '010001000001', '2026-07-01T00:00:00Z', '2026-12-31', '{"original_filename": "asset-inventory-2026-q3.xlsx"}'),
    ('120001000014', '110001000008', 1, NULL, 'https://wiki.example.com/security/vuln-scan-2026-08', 'available', '010001000001', '2026-08-20T00:00:00Z', '2026-11-20', '{}'),
    ('120001000015', '110001000009', 1, 'evidence/0001/seed/120001000015', NULL, 'available', '010001000903', '2026-09-01T00:00:00Z', '2026-12-01', '{"original_filename": "mock-config-check.json", "connector": "mock", "source_generated_at": "2026-09-01T00:00:00Z", "collected_at": "2026-09-01T00:00:00Z"}'),
    ('120001000016', '110001000010', 1, 'evidence/0001/seed/120001000016', NULL, 'available', '010001000005', '2026-09-19T00:00:00Z', NULL, '{"original_filename": "risk-register-review.pdf"}')
ON CONFLICT (id) DO NOTHING;

INSERT INTO evidence.evidence_version_coverages (evidence_version_id, instance_id, coverage_start, coverage_end) VALUES
    ('120001000004', '030001000001', '2026-07-01', '2026-07-31'),
    ('120001000005', '030001000001', '2026-08-01', '2026-08-31')
ON CONFLICT DO NOTHING;

-- Review history (append-only; the trigger forbids a submitter reviewing their own version).
INSERT INTO evidence.evidence_version_reviews (evidence_version_id, reviewer_id, decision, comment, reviewed_at)
SELECT seed.* FROM (VALUES
    ('120001000001', '010001000003', 'accepted', NULL, '2026-06-17T01:00:00Z'::timestamptz),
    ('120001000002', '010001000003', 'accepted', NULL, '2026-08-18T02:00:00Z'::timestamptz),
    ('120001000004', '010001000004', 'rejected', '요청한 8월 자료 대신 7월 자료가 제출되었습니다.', '2026-09-11T05:00:00Z'::timestamptz),
    ('120001000006', '010001000003', 'accepted', NULL, '2026-08-16T00:00:00Z'::timestamptz),
    ('120001000007', '010001000003', 'accepted', NULL, '2025-04-02T00:00:00Z'::timestamptz),
    ('120001000008', '010001000003', 'accepted', NULL, '2026-04-01T00:00:00Z'::timestamptz),
    ('120001000009', '010001000003', 'accepted', NULL, '2026-07-03T00:00:00Z'::timestamptz),
    ('120001000010', '010001000003', 'rejected', 'KRI 임계치 변경 승인자 서명이 누락되었습니다.', '2026-09-18T00:00:00Z'::timestamptz),
    ('120001000012', '010001000003', 'accepted', NULL, '2026-04-02T00:00:00Z'::timestamptz),
    ('120001000013', '010001000003', 'accepted', NULL, '2026-07-02T00:00:00Z'::timestamptz),
    ('120001000014', '010001000003', 'accepted', NULL, '2026-08-21T00:00:00Z'::timestamptz),
    ('120001000015', '010001000003', 'accepted', NULL, '2026-09-02T00:00:00Z'::timestamptz),
    ('120001000016', '010001000004', 'rejected', '검토 책임자 서명이 누락되었습니다.', '2026-09-20T00:00:00Z'::timestamptz)
) AS seed (evidence_version_id, reviewer_id, decision, comment, reviewed_at)
WHERE NOT EXISTS (
    SELECT 1 FROM evidence.evidence_version_reviews AS existing WHERE existing.evidence_version_id = seed.evidence_version_id
);

INSERT INTO evidence.control_evidence_links (id, instance_control_id, evidence_asset_id, link_mode, purpose, linked_by, linked_at, unlinked_by, unlinked_at) VALUES
    ('140001000001', '090001000089', '110001000001', 'rolling', 'primary', '010001000001', '2026-05-17T01:00:00Z', NULL, NULL),
    ('140001000002', '090001000091', '110001000001', 'rolling', 'primary', '010001000001', '2026-05-17T01:00:00Z', NULL, NULL),
    ('140001000003', '090001000404', '110001000001', 'rolling', 'primary', '010001000004', '2026-06-20T01:00:00Z', NULL, NULL),
    ('140001000004', '090001000091', '110001000002', 'rolling', 'primary', '010001000005', '2026-09-10T02:00:00Z', NULL, NULL),
    ('140001000005', '090001000458', '110001000003', 'rolling', 'primary', '010001000004', '2026-08-15T00:00:00Z', NULL, NULL),
    ('140001000006', '090001000457', '110001000003', 'rolling', 'primary', '010001000004', '2026-08-15T00:00:00Z', NULL, NULL),
    ('140001000007', '090001000001', '110001000004', 'rolling', 'primary', '010001000001', '2025-03-31T00:00:00Z', NULL, NULL),
    ('140001000008', '090001000002', '110001000004', 'rolling', 'primary', '010001000001', '2025-03-31T00:00:00Z', NULL, NULL),
    ('140001000009', '090001000001', '110001000005', 'rolling', 'primary', '010001000005', '2026-07-02T00:00:00Z', NULL, NULL),
    ('140001000010', '090001000001', '110001000006', 'rolling', 'primary', '010001000004', '2026-09-12T00:00:00Z', NULL, NULL),
    ('140001000011', '090001000066', '110001000007', 'rolling', 'primary', '010001000001', '2026-04-01T00:00:00Z', NULL, NULL),
    ('140001000012', '090001000160', '110001000008', 'rolling', 'primary', '010001000001', '2026-08-20T00:00:00Z', NULL, NULL),
    ('140001000013', '090001000458', '110001000009', 'rolling', 'primary', '010001000004', '2026-09-01T00:00:00Z', NULL, NULL),
    ('140001000014', '090001000001', '110001000010', 'rolling', 'primary', '010001000005', '2026-09-19T00:00:00Z', NULL, NULL),
    ('140001000015', '090001000160', '110001000007', 'rolling', 'primary', '010001000001', '2026-04-01T00:00:00Z', '010001000001', '2026-09-05T00:00:00Z')
ON CONFLICT (id) DO NOTHING;

INSERT INTO evidence.evidence_requests (id, instance_control_id, assignee_id, requested_by, title, request_policy, due_at, target_period_start, target_period_end, state, created_at) VALUES
    ('130001000001', '090001000001', '010001000001', '010001000003', '3분기 정보보호위원회 회의록', '3분기 위원회 회의록과 경영진 서명 페이지를 제출해 주세요.', '2026-09-29T14:59:59Z', '2026-07-01', '2026-09-30', 'open', '2026-09-15T00:00:00Z'),
    ('130001000002', '090001000001', '010001000004', '010001000003', 'KPI/KRI 변경 승인 근거', 'KRI 임계치 변경에 대한 승인자 서명과 적용일이 포함된 자료.', '2026-09-24T14:59:59Z', NULL, NULL, 'submitted', '2026-09-08T00:00:00Z'),
    ('130001000003', '090001000001', '010001000005', '010001000004', '위험등록부 검토 서명본', '분기 위험등록부 검토 결과와 검토 책임자 서명.', '2026-09-24T14:59:59Z', '2026-07-01', '2026-09-30', 'rejected', '2026-09-12T00:00:00Z'),
    ('130001000004', '090001000001', '010001000001', '010001000003', '정보보호 전략·정책 연간 개정본', '2026년 개정 승인본.', '2026-03-31T14:59:59Z', '2026-01-01', '2026-12-31', 'accepted', '2026-03-01T00:00:00Z'),
    ('130001000005', '090001000091', '010001000005', '010001000004', '8월 퇴사자 계정 회수 내역', '8월 퇴사자 전원의 계정 비활성화 일시와 처리자.', '2026-09-25T14:59:59Z', '2026-08-01', '2026-08-31', 'submitted', '2026-09-05T00:00:00Z'),
    ('130001000006', '090001000091', '010001000001', '010001000004', '분기 권한 목록', '3분기 말 기준 시스템별 권한 보유자 목록.', '2026-09-22T14:59:59Z', '2026-07-01', '2026-09-30', 'open', '2026-09-01T00:00:00Z'),
    ('130001000007', '090001000458', '010001000004', '010001000003', '브랜치 보호 설정 갱신', '만료된 main 브랜치 보호 설정 수집본을 갱신해 주세요.', '2026-09-20T14:59:59Z', NULL, NULL, 'open', '2026-09-10T00:00:00Z')
ON CONFLICT (id) DO NOTHING;

INSERT INTO evidence.evidence_request_submissions (request_id, evidence_version_id, submission_no, submitted_by, submitted_at) VALUES
    ('130001000002', '120001000010', 1, '010001000004', '2026-09-12T00:00:00Z'),
    ('130001000002', '120001000011', 2, '010001000004', '2026-09-23T00:00:00Z'),
    ('130001000003', '120001000016', 1, '010001000005', '2026-09-19T00:00:00Z'),
    ('130001000004', '120001000008', 1, '010001000001', '2026-03-30T00:00:00Z'),
    ('130001000005', '120001000004', 1, '010001000005', '2026-09-10T02:00:00Z'),
    ('130001000005', '120001000005', 2, '010001000005', '2026-09-21T06:00:00Z')
ON CONFLICT (request_id, submission_no) DO NOTHING;

-- Tests (검증 기준 15, 검증 결과 16) so evidence can be linked to a test run at upload.
-- A control has one active test definition. Published migrations may already provide it, so the demo
-- definition is added only where none exists and the demo runs use whichever definition is active.
INSERT INTO testing.test_definitions (id, common_control_id, title)
SELECT seed.id, seed.common_control_id, seed.title
FROM (VALUES
    ('150001000001', '080000000001', '관리체계 점검결과·경영진 승인 확인'),
    ('150001000002', '080000000043', '분기 접근권한 검토 확인')
) AS seed (id, common_control_id, title)
WHERE NOT EXISTS (SELECT 1 FROM testing.test_definitions AS existing WHERE existing.common_control_id = seed.common_control_id AND existing.status = 'active')
ON CONFLICT (id) DO NOTHING;

INSERT INTO testing.test_definition_revisions (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode)
SELECT definition_id, 1, description, method, sample, pass_criteria, collection_mode
FROM (VALUES
    ('150001000001', '점검결과 보고서와 경영진 회의록을 대조한다.', '문서 검토', '최근 1회 점검', '점검결과 보고서 제출 AND 승인일자·후속조치 기재', 'manual_upload'),
    ('150001000002', '분기 권한 목록과 검토 서명을 확인한다.', '표본 검토', '시스템별 권한 보유자 25건', '검토 서명 AND 불필요 권한 회수 기록', 'manual_upload')
) AS seed (definition_id, description, method, sample, pass_criteria, collection_mode)
WHERE EXISTS (SELECT 1 FROM testing.test_definitions WHERE id = seed.definition_id)
  AND NOT EXISTS (SELECT 1 FROM testing.test_definition_revisions WHERE test_definition_id = seed.definition_id AND revision_no = 1);

INSERT INTO testing.test_runs (id, instance_control_id, test_definition_revision_id, executed_by, status, started_at, completed_at)
SELECT run_id, control_id, revision.id, '010001000003', run_status, started::timestamptz, completed::timestamptz
FROM (VALUES
    ('160001000001', '090001000001', '080000000001', 'passed', '2026-09-20T01:00:00Z', '2026-09-20T02:00:00Z'),
    ('160001000002', '090001000091', '080000000043', 'planned', NULL, NULL)
) AS seed (run_id, control_id, common_control_id, run_status, started, completed)
JOIN testing.test_definitions AS definition ON definition.common_control_id = seed.common_control_id AND definition.status = 'active'
JOIN LATERAL (
    SELECT id FROM testing.test_definition_revisions WHERE test_definition_id = definition.id ORDER BY revision_no DESC LIMIT 1
) AS revision ON true
ON CONFLICT (id) DO NOTHING;
