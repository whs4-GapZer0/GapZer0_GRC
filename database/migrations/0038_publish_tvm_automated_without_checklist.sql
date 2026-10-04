-- TVM-C-06, TVM-E-03 and TVM-E-04 drop the manual checklist half of the
-- hybrid contract published in 0030. The instance-scoped Drive export
-- comparison is now the whole test: a passing comparison passes the control.
-- Revisions already referenced by Test Runs stay immutable.
CREATE TEMP TABLE IF NOT EXISTS tvm_automated_definition_plan (
    control_key text PRIMARY KEY,
    description text NOT NULL,
    method text NOT NULL,
    sample text NOT NULL,
    pass_criteria text NOT NULL
) ON COMMIT PRESERVE ROWS;

TRUNCATE tvm_automated_definition_plan;

INSERT INTO tvm_automated_definition_plan VALUES
('TVM-C-06',
 'gapzero.tvm/v1: 인스턴스별 원본 자동 대조',
 '변경·예외 대장과 실제 실행 증적 자동 대조',
 '설정된 인스턴스의 완료된 KST 검사 기간 실행 이력과 예외 전체',
 '변경 전 위험평가·승인, 실제 실행 이력 일치, 예외 기한·보완조치·종결 기록이 원본 대조에서 모두 확인되어야 한다.'),
('TVM-E-03',
 'gapzero.tvm/v1: 인스턴스별 원본 자동 대조',
 '인수검사·승인 공급자·서명/해시 검증 보고서·배포 증적 자동 대조',
 '설정된 인스턴스의 완료된 KST 검사 기간 최초 사용·배포 대상 전체',
 '동일 산출물이 신뢰된 출처에서 검증되어 최초 사용 전에 검사되었음이 원본 대조에서 확인되어야 한다.'),
('TVM-E-04',
 'gapzero.tvm/v1: 인스턴스별 원본 자동 대조',
 '보안 이벤트·CTI·자산/취약점 맥락·우선순위 규칙·튜닝 기록 자동 대조',
 '설정된 인스턴스의 완료된 KST 검사 기간 분석 이벤트 전체',
 '분석 시점에 유효한 CTI와 자산·취약점·업무 맥락으로 우선순위·대응 수준이 결정되고 오탐·미탐 튜닝 기록이 원본 대조에서 확인되어야 한다.');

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
    JOIN tvm_automated_definition_plan AS plan ON plan.control_key = control.control_key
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
    JOIN tvm_automated_definition_plan AS plan ON plan.control_key = control.control_key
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
