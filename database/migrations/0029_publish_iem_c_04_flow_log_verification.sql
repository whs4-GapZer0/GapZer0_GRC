-- Publish IEM-C-04's automated Flow Log verification without changing the
-- already-released 0019 migration. A referenced revision remains immutable.
CREATE TEMP TABLE IF NOT EXISTS iem_c_04_verification_plan (
    control_key text PRIMARY KEY,
    definition_id text NOT NULL UNIQUE,
    collection_mode text NOT NULL,
    manual_checklist jsonb NOT NULL
) ON COMMIT PRESERVE ROWS;

TRUNCATE iem_c_04_verification_plan;

INSERT INTO iem_c_04_verification_plan
    (control_key, definition_id, collection_mode, manual_checklist)
VALUES
    ('IEM-C-04', '150002700014', 'automated_collection', '[]'::jsonb);

INSERT INTO testing.test_definitions (id, common_control_id, title)
SELECT plan.definition_id,
       control.id,
       control.control_key || ' · ' || control.title
FROM iem_c_04_verification_plan AS plan
JOIN catalog.common_controls AS control ON control.control_key = plan.control_key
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
JOIN iem_c_04_verification_plan AS plan ON plan.control_key = control.control_key
WHERE definition.common_control_id = control.id
  AND definition.status = 'active'
  AND definition.title IS DISTINCT FROM control.control_key || ' · ' || control.title;

INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT definition.id,
       1,
       'CloudWatch Logs Insights와 Azure Flow Log의 일일 자동 검증.',
       '자동 수집 결과 검증',
       '구성된 AWS Flow Log group과 Azure Log Analytics workspace의 최근 수집 시간창',
       '두 Flow Log source가 최신성 기준 안에 있고 거부 흐름 수가 승인된 임계값을 넘지 않아야 합니다.',
       plan.collection_mode,
       plan.manual_checklist
FROM testing.test_definitions AS definition
JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
JOIN iem_c_04_verification_plan AS plan ON plan.control_key = control.control_key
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
           plan.manual_checklist AS desired_manual_checklist
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN iem_c_04_verification_plan AS plan ON plan.control_key = control.control_key
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
), changed_revisions AS (
    SELECT *
    FROM latest_revisions
    WHERE collection_mode IS DISTINCT FROM desired_collection_mode
       OR manual_checklist IS DISTINCT FROM desired_manual_checklist
       OR description IS DISTINCT FROM 'CloudWatch Logs Insights와 Azure Flow Log의 일일 자동 검증.'
       OR method IS DISTINCT FROM '자동 수집 결과 검증'
       OR sample IS DISTINCT FROM '구성된 AWS Flow Log group과 Azure Log Analytics workspace의 최근 수집 시간창'
       OR pass_criteria IS DISTINCT FROM '두 Flow Log source가 최신성 기준 안에 있고 거부 흐름 수가 승인된 임계값을 넘지 않아야 합니다.'
)
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT changed.definition_id,
       changed.revision_no + 1,
       'CloudWatch Logs Insights와 Azure Flow Log의 일일 자동 검증.',
       '자동 수집 결과 검증',
       '구성된 AWS Flow Log group과 Azure Log Analytics workspace의 최근 수집 시간창',
       '두 Flow Log source가 최신성 기준 안에 있고 거부 흐름 수가 승인된 임계값을 넘지 않아야 합니다.',
       changed.desired_collection_mode,
       changed.desired_manual_checklist
FROM changed_revisions AS changed
WHERE EXISTS (
    SELECT 1
    FROM testing.test_runs AS run
    WHERE run.test_definition_revision_id = changed.revision_id
);

WITH latest_revisions AS (
    SELECT DISTINCT ON (definition.id)
           revision.id AS revision_id,
           revision.collection_mode,
           revision.manual_checklist,
           plan.collection_mode AS desired_collection_mode,
           plan.manual_checklist AS desired_manual_checklist
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN iem_c_04_verification_plan AS plan ON plan.control_key = control.control_key
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET description = 'CloudWatch Logs Insights와 Azure Flow Log의 일일 자동 검증.',
    method = '자동 수집 결과 검증',
    sample = '구성된 AWS Flow Log group과 Azure Log Analytics workspace의 최근 수집 시간창',
    pass_criteria = '두 Flow Log source가 최신성 기준 안에 있고 거부 흐름 수가 승인된 임계값을 넘지 않아야 합니다.',
    collection_mode = latest.desired_collection_mode,
    manual_checklist = latest.desired_manual_checklist
FROM latest_revisions AS latest
WHERE revision.id = latest.revision_id
  AND (
      revision.description IS DISTINCT FROM 'CloudWatch Logs Insights와 Azure Flow Log의 일일 자동 검증.'
      OR revision.method IS DISTINCT FROM '자동 수집 결과 검증'
      OR revision.sample IS DISTINCT FROM '구성된 AWS Flow Log group과 Azure Log Analytics workspace의 최근 수집 시간창'
      OR revision.pass_criteria IS DISTINCT FROM '두 Flow Log source가 최신성 기준 안에 있고 거부 흐름 수가 승인된 임계값을 넘지 않아야 합니다.'
      OR revision.collection_mode IS DISTINCT FROM latest.desired_collection_mode
      OR revision.manual_checklist IS DISTINCT FROM latest.desired_manual_checklist
  );

UPDATE grc.instance_controls AS instance_control
SET frequency = 'daily'
FROM catalog.common_controls AS control
WHERE instance_control.common_control_id = control.id
  AND control.control_key = 'IEM-C-04'
  AND instance_control.frequency IS DISTINCT FROM 'daily';
