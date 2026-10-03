-- Publish INF-E-02 as an automated, metadata-only Google Drive document check.
-- A referenced revision stays immutable: if it has already produced a Test
-- Run, the changed contract is published as a successor revision instead.
CREATE TEMP TABLE IF NOT EXISTS inf_e_02_google_drive_plan (
    control_key text PRIMARY KEY,
    collection_mode text NOT NULL,
    method text NOT NULL,
    sample text NOT NULL,
    pass_criteria text NOT NULL
) ON COMMIT PRESERVE ROWS;

TRUNCATE inf_e_02_google_drive_plan;

INSERT INTO inf_e_02_google_drive_plan
    (control_key, collection_mode, method, sample, pass_criteria)
VALUES
    (
        'INF-E-02',
        'automated_collection',
        'Google Drive 개인정보 처리현황표·정책서 존재 여부 대조',
        '연결된 Google Drive 증적 범위의 활성 파일 전체',
        '개인정보_처리현황표와 정보보호및개인정보보호_정책서가 모두 존재해야 합니다.'
    );

INSERT INTO testing.test_definitions (id, common_control_id, title)
SELECT '150002700015', control.id, control.control_key || ' · ' || control.title
FROM catalog.common_controls AS control
JOIN inf_e_02_google_drive_plan AS plan ON plan.control_key = control.control_key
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
JOIN inf_e_02_google_drive_plan AS plan ON plan.control_key = control.control_key
WHERE definition.common_control_id = control.id
  AND definition.status = 'active'
  AND definition.title IS DISTINCT FROM control.control_key || ' · ' || control.title;

INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT definition.id,
       1,
       'Google Drive의 필수 개인정보보호 증적 문서 존재 여부를 자동으로 검증합니다.',
       plan.method,
       plan.sample,
       plan.pass_criteria,
       plan.collection_mode,
       '[]'::jsonb
FROM testing.test_definitions AS definition
JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
JOIN inf_e_02_google_drive_plan AS plan ON plan.control_key = control.control_key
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
           plan.collection_mode AS desired_collection_mode,
           plan.method AS desired_method,
           plan.sample AS desired_sample,
           plan.pass_criteria AS desired_pass_criteria
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN inf_e_02_google_drive_plan AS plan ON plan.control_key = control.control_key
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
), changed_revisions AS (
    SELECT *
    FROM latest_revisions
    WHERE collection_mode IS DISTINCT FROM desired_collection_mode
       OR manual_checklist IS DISTINCT FROM '[]'::jsonb
       OR method IS DISTINCT FROM desired_method
       OR sample IS DISTINCT FROM desired_sample
       OR pass_criteria IS DISTINCT FROM desired_pass_criteria
)
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT changed.definition_id,
       changed.revision_no + 1,
       changed.description,
       changed.desired_method,
       changed.desired_sample,
       changed.desired_pass_criteria,
       changed.desired_collection_mode,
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
           plan.collection_mode AS desired_collection_mode,
           plan.method AS desired_method,
           plan.sample AS desired_sample,
           plan.pass_criteria AS desired_pass_criteria
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN inf_e_02_google_drive_plan AS plan ON plan.control_key = control.control_key
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET collection_mode = latest.desired_collection_mode,
    manual_checklist = '[]'::jsonb,
    method = latest.desired_method,
    sample = latest.desired_sample,
    pass_criteria = latest.desired_pass_criteria
FROM latest_revisions AS latest
WHERE revision.id = latest.revision_id
  AND (
      revision.collection_mode IS DISTINCT FROM latest.desired_collection_mode
      OR revision.manual_checklist IS DISTINCT FROM '[]'::jsonb
      OR revision.method IS DISTINCT FROM latest.desired_method
      OR revision.sample IS DISTINCT FROM latest.desired_sample
      OR revision.pass_criteria IS DISTINCT FROM latest.desired_pass_criteria
  );

UPDATE grc.instance_controls AS instance_control
SET frequency = 'daily'
FROM catalog.common_controls AS control
WHERE instance_control.common_control_id = control.id
  AND control.control_key = 'INF-E-02'
  AND instance_control.frequency IS DISTINCT FROM 'daily';
