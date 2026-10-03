-- Entra ID Free cannot read Microsoft Graph sign-in logs.  IEM-C-01 now
-- correlates AWS CloudTrail sign-ins with Wazuh alerts, and IEM-C-05 judges
-- high-risk Entra directory audit activity against admin role holders.
-- Revisions already referenced by Test Runs stay immutable.
CREATE TEMP TABLE IF NOT EXISTS iem_entra_free_definition_plan (
    control_key text PRIMARY KEY,
    definition_id text NOT NULL UNIQUE,
    description text NOT NULL,
    method text NOT NULL,
    sample text NOT NULL,
    pass_criteria text NOT NULL
) ON COMMIT PRESERVE ROWS;

TRUNCATE iem_entra_free_definition_plan;

INSERT INTO iem_entra_free_definition_plan
    (control_key, definition_id, description, method, sample, pass_criteria)
VALUES
    (
        'IEM-C-01',
        '150002700004',
        'AWS CloudTrail의 콘솔·Identity Center 로그인 기록과 Wazuh alert를 IP·사용자로 상관 분석하는 일일 자동 검증입니다.',
        'AWS CloudTrail 로그인 기록과 Wazuh alert의 IP·사용자 상관 분석',
        '최근 24시간의 AWS 콘솔·Identity Center 로그인 기록과 승인 레벨 이상의 Wazuh alert',
        '두 수집원을 시간창 전체에서 읽었고, AWS 로그인과 같은 IP 또는 같은 사용자의 Wazuh alert가 없어야 합니다.'
    ),
    (
        'IEM-C-05',
        '150002700005',
        'Entra 디렉터리 감사 로그의 고위험 작업을 현재 관리자 역할 구성원과 대조하는 일일 자동 검증입니다.',
        'Entra 디렉터리 감사 로그의 고위험 작업과 관리자 역할 보유 여부 대조',
        '최근 24시간의 Entra 디렉터리 감사 기록과 현재 관리자 역할 구성원',
        '시간창의 감사 기록을 모두 읽었고, 관리자 역할 부여·앱 비밀키 추가·앱 권한 동의·보안 정책 변경·사용자 삭제가 모두 관리자 역할 보유자에 의해 수행되어야 합니다.'
    );

INSERT INTO testing.test_definitions (id, common_control_id, title)
SELECT plan.definition_id, control.id, control.control_key || ' · ' || control.title
FROM catalog.common_controls AS control
JOIN iem_entra_free_definition_plan AS plan ON plan.control_key = control.control_key
WHERE NOT EXISTS (
    SELECT 1
    FROM testing.test_definitions AS definition
    WHERE definition.common_control_id = control.id
      AND definition.status = 'active'
)
ON CONFLICT (id) DO NOTHING;

UPDATE testing.test_definitions AS definition
SET title = control.control_key || ' · ' || control.title
FROM catalog.common_controls AS control
JOIN iem_entra_free_definition_plan AS plan ON plan.control_key = control.control_key
WHERE definition.common_control_id = control.id
  AND definition.status = 'active'
  AND definition.title IS DISTINCT FROM control.control_key || ' · ' || control.title;

INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT definition.id,
       1,
       plan.description,
       plan.method,
       plan.sample,
       plan.pass_criteria,
       'automated_collection',
       '[]'::jsonb
FROM testing.test_definitions AS definition
JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
JOIN iem_entra_free_definition_plan AS plan ON plan.control_key = control.control_key
WHERE definition.status = 'active'
  AND NOT EXISTS (
      SELECT 1
      FROM testing.test_definition_revisions AS revision
      WHERE revision.test_definition_id = definition.id
  );

WITH latest_revisions AS (
    SELECT DISTINCT ON (definition.id)
           definition.id AS definition_id,
           revision.id AS revision_id,
           revision.revision_no,
           revision.description,
           revision.method,
           revision.sample,
           revision.pass_criteria,
           revision.collection_mode,
           revision.manual_checklist,
           plan.description AS desired_description,
           plan.method AS desired_method,
           plan.sample AS desired_sample,
           plan.pass_criteria AS desired_pass_criteria
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN iem_entra_free_definition_plan AS plan ON plan.control_key = control.control_key
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
), changed_revisions AS (
    SELECT *
    FROM latest_revisions
    WHERE description IS DISTINCT FROM desired_description
       OR method IS DISTINCT FROM desired_method
       OR sample IS DISTINCT FROM desired_sample
       OR pass_criteria IS DISTINCT FROM desired_pass_criteria
       OR collection_mode IS DISTINCT FROM 'automated_collection'
       OR manual_checklist IS DISTINCT FROM '[]'::jsonb
)
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT changed.definition_id,
       changed.revision_no + 1,
       changed.desired_description,
       changed.desired_method,
       changed.desired_sample,
       changed.desired_pass_criteria,
       'automated_collection',
       '[]'::jsonb
FROM changed_revisions AS changed
WHERE EXISTS (
    SELECT 1
    FROM testing.test_runs AS run
    WHERE run.test_definition_revision_id = changed.revision_id
);

WITH latest_revisions AS (
    SELECT DISTINCT ON (definition.id)
           revision.id AS revision_id,
           plan.description AS desired_description,
           plan.method AS desired_method,
           plan.sample AS desired_sample,
           plan.pass_criteria AS desired_pass_criteria
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN iem_entra_free_definition_plan AS plan ON plan.control_key = control.control_key
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET description = latest.desired_description,
    method = latest.desired_method,
    sample = latest.desired_sample,
    pass_criteria = latest.desired_pass_criteria,
    collection_mode = 'automated_collection',
    manual_checklist = '[]'::jsonb
FROM latest_revisions AS latest
WHERE revision.id = latest.revision_id
  AND (
      revision.description IS DISTINCT FROM latest.desired_description
      OR revision.method IS DISTINCT FROM latest.desired_method
      OR revision.sample IS DISTINCT FROM latest.desired_sample
      OR revision.pass_criteria IS DISTINCT FROM latest.desired_pass_criteria
      OR revision.collection_mode IS DISTINCT FROM 'automated_collection'
      OR revision.manual_checklist IS DISTINCT FROM '[]'::jsonb
  );
