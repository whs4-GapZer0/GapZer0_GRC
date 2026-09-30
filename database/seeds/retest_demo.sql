-- Disposable local-browser fixture for the real PostgreSQL retest API.
-- It is intentionally separate from evidence_demo.sql and is never applied by
-- a production migration. Re-running it preserves the same deterministic rows.

INSERT INTO iam.roles (id, role_key, display_name) VALUES
    ('role-local-admin', 'tenant_admin', '로컬 관리자'),
    ('role-local-tester', 'tester', '로컬 시험 담당자')
ON CONFLICT (role_key) DO NOTHING;

INSERT INTO iam.global_role_assignments (user_id, role_id)
SELECT '010001000003', role.id
FROM iam.roles AS role
WHERE role.role_key IN ('tenant_admin', 'tester')
ON CONFLICT DO NOTHING;

-- The first Issue has a historic failed retest. The second and third resolved
-- rows are presented as ``pending_retest`` by workflow_api. The third uses an
-- automated collection template and intentionally has no terminal retest.
INSERT INTO workflow.issues (
    id, instance_control_id, source_test_run_id, title, description, status,
    owner_id, opened_at, alert_id, severity, due_at, workstream,
    created_by, updated_by
) VALUES (
    '400001000001', '090001000001', '160001000001',
    '경영진 검토 결과 보완', '점검결과 보고서와 경영진 회의록의 승인·후속조치 근거를 보완합니다.',
    'in_progress', '010001000003', '2026-09-25T01:00:00Z', NULL, 'medium',
    '2026-10-15T14:59:59Z', 'remediation', '010001000003', '010001000003'
)
ON CONFLICT (id) DO UPDATE SET
    title = EXCLUDED.title,
    description = EXCLUDED.description,
    status = EXCLUDED.status,
    updated_at = now(),
    updated_by = EXCLUDED.updated_by;

INSERT INTO workflow.issues (
    id, instance_control_id, source_test_run_id, title, description, status,
    owner_id, opened_at, alert_id, severity, due_at, workstream,
    created_by, updated_by
) VALUES (
    '400001000002', '090001000001', '160001000001',
    '경영진 검토 증적 재확인', '보완한 점검결과 보고서와 경영진 회의록으로 재시험을 진행합니다.',
    'resolved', '010001000003', '2026-09-27T01:00:00Z', NULL, 'medium',
    '2026-10-15T14:59:59Z', 'remediation', '010001000003', '010001000003'
)
ON CONFLICT (id) DO UPDATE SET
    title = EXCLUDED.title,
    description = EXCLUDED.description,
    status = EXCLUDED.status,
    updated_at = now(),
    updated_by = EXCLUDED.updated_by;

-- An earlier automated check found an IAM lifecycle gap. Its follow-up Issue
-- lets the browser exercise the automatic path: request -> pending automation
-- -> (future connector/evaluator result). It is not pre-seeded as a Pass/Fail.
INSERT INTO testing.test_runs (
    id, instance_control_id, test_definition_revision_id, executed_by, status,
    finding_summary, started_at, completed_at
)
SELECT
    '160001000004', '090001000089', revision.id, '010001000003', 'failed',
    '자동 수집 결과에서 계정·자격증명 lifecycle 보완이 필요합니다.',
    '2026-09-27T01:00:00Z', '2026-09-27T01:30:00Z'
FROM testing.test_definition_revisions AS revision
JOIN testing.test_definitions AS definition ON definition.id = revision.test_definition_id
JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
WHERE control.control_key = 'IAM-C-01'
  AND definition.status = 'active'
  AND revision.revision_no = 1
ON CONFLICT (id) DO NOTHING;

INSERT INTO workflow.issues (
    id, instance_control_id, source_test_run_id, title, description, status,
    owner_id, opened_at, alert_id, severity, due_at, workstream,
    created_by, updated_by
) VALUES (
    '400001000003', '090001000089', '160001000004',
    'IAM 계정 Lifecycle 자동 재검증', '자동 수집으로 계정·자격증명 lifecycle 설정을 다시 검증합니다.',
    'resolved', '010001000003', '2026-09-28T01:00:00Z', NULL, 'medium',
    '2026-10-15T14:59:59Z', 'remediation', '010001000003', '010001000003'
)
ON CONFLICT (id) DO UPDATE SET
    title = EXCLUDED.title,
    description = EXCLUDED.description,
    status = EXCLUDED.status,
    updated_at = now(),
    updated_by = EXCLUDED.updated_by;

INSERT INTO testing.test_runs (
    id, instance_control_id, test_definition_revision_id, executed_by, status,
    finding_summary, started_at, completed_at
)
SELECT
    '160001000003', '090001000001', revision.id, '010001000003', 'failed',
    '경영진 검토 결과와 후속조치 기록 보완이 필요합니다.',
    '2026-09-26T01:00:00Z', '2026-09-26T01:30:00Z'
FROM testing.test_definition_revisions AS revision
WHERE revision.test_definition_id = '150001000001' AND revision.revision_no = 1
ON CONFLICT (id) DO NOTHING;

INSERT INTO workflow.retests (
    id, issue_id, test_run_id, test_definition_id, outcome, executed_at,
    executed_by, conclusion, created_at, created_by
) VALUES (
    '210001000001', '400001000001', '160001000003', '150001000001', 'failed',
    '2026-09-26T01:30:00Z', '010001000003',
    '경영진 검토 결과와 후속조치 기록 보완이 필요합니다.', '2026-09-26T01:30:00Z', '010001000003'
)
ON CONFLICT (id) DO NOTHING;

INSERT INTO testing.test_run_evidence (test_run_id, evidence_version_id, purpose)
VALUES ('160001000003', '120001000001', 'retest sample')
ON CONFLICT DO NOTHING;
