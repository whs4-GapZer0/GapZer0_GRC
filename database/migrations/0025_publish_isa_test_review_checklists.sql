-- Publish the Information security assurance (ISA-C-01..05) Test & Review
-- definitions and manual checklists as production data.
--
-- All five ISA controls are manual-upload items.  0024 published the
-- Governance, Legal and compliance, Asset management and HRS-C-03 checklists,
-- but the development seed never had ISA question text ("still missing ...
-- ISA-C-01..05"), so the ISA verification tab showed no checklist and no test
-- method, sample or pass criteria.  The question text and criteria below are
-- written from the planning artifact "증적 검증 방법 (멘토링용)" (Information
-- security assurance, item-level PASS/FAIL table).
--
-- Publication rules are the same as 0019/0024:
--   * an active definition is created only when the control has none;
--   * a latest revision already referenced by a test run is preserved and a
--     successor revision (revision_no + 1) is published;
--   * an unreferenced latest revision is corrected in place.
-- Authored data is never overwritten: a non-empty checklist stays, and
-- method / sample / pass criteria are replaced only when they are empty or
-- still the generic text the development seed and 0024 publish.
-- The 1500029000xx IDs are reserved for this migration.
CREATE TEMP TABLE IF NOT EXISTS isa_test_review_plan (
    control_key text PRIMARY KEY,
    definition_id text NOT NULL UNIQUE,
    method text NOT NULL,
    sample text NOT NULL,
    pass_criteria text NOT NULL,
    manual_checklist jsonb NOT NULL
) ON COMMIT PRESERVE ROWS;

TRUNCATE isa_test_review_plan;

INSERT INTO isa_test_review_plan
    (control_key, definition_id, method, sample, pass_criteria, manual_checklist)
VALUES
    ('ISA-C-01', '150002900001',
     '평가 검토 자료(평가계획·위험등록부·검토회의록·CAPA 목록) 수동 검토',
     '해당 분기 평가 범위 전체와 High/Critical 위험 전건',
     'PASS: 평가계획이 범위를 정하고, High/Critical 위험마다 책임자·처리결정·다음 검토일이 있다. / FAIL: 평가 누락 또는 처리결정 없는 High/Critical 위험이 있다.',
     jsonb_build_array(
        jsonb_build_object('question_id', 'ISA-C-01-AQ-D-01', 'perspective', 'Design', 'question', '평가계획에 평가 범위·대상·주기·평가자가 정의되어 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-01-AQ-I-01', 'perspective', 'Implementation', 'question', '평가 검토 자료에 평가계획, 위험등록부, 검토회의록, CAPA 목록이 모두 포함되어 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-01-AQ-I-02', 'perspective', 'Implementation', 'question', '위험등록부의 High/Critical 위험마다 책임자, 처리결정(수용·회피·전가·감소), 다음 검토일이 기재되어 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-01-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '평가 범위에서 빠진 대상이나 처리결정이 없는 High/Critical 위험이 없는가?')
     )),
    ('ISA-C-02', '150002900002',
     '평가 Finding 목록(assessment_findings) 수동 검토',
     '평가에서 도출된 Finding 전건',
     'PASS: 모든 Finding에 통제 ID·심각도·근본원인·담당자·기한·재시험 결과가 있다. / FAIL: Finding의 책임자·기한·재시험 중 하나가 없다.',
     jsonb_build_array(
        jsonb_build_object('question_id', 'ISA-C-02-AQ-D-01', 'perspective', 'Design', 'question', 'Finding 목록에 Finding ID, 통제 ID, 심각도, 근본원인, 담당자, 기한, 재시험 결과 항목이 정의되어 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-02-AQ-I-01', 'perspective', 'Implementation', 'question', '모든 Finding에 통제 ID, 심각도, 근본원인이 기재되어 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-02-AQ-I-02', 'perspective', 'Implementation', 'question', '모든 Finding에 담당자와 조치 기한이 지정되어 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-02-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '담당자·기한·재시험 결과 중 하나라도 비어 있는 Finding이 없는가?')
     )),
    ('ISA-C-03', '150002900003',
     '훈련 결과보고서와 훈련 개선과제(CAPA) 목록 대조 검토',
     '평가기간에 수행한 시험·훈련과 확인된 문제점 전건',
     'PASS: 훈련에서 확인된 모든 문제점이 개선 과제와 재시험으로 연결된다. / FAIL: 훈련 문제점에 담당자·기한·재시험이 없다.',
     jsonb_build_array(
        jsonb_build_object('question_id', 'ISA-C-03-AQ-I-01', 'perspective', 'Implementation', 'question', '훈련 결과보고서에 훈련 중 확인된 문제점이 기록되어 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-03-AQ-I-02', 'perspective', 'Implementation', 'question', '보고서의 문제점마다 개선 과제가 등록되고 담당자와 기한이 지정되어 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-03-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '개선 과제마다 재시험 결과가 연결되어 있고, 개선 과제나 재시험이 없는 문제점이 없는가?')
     )),
    ('ISA-C-04', '150002900004',
     '운영 시정조치 대장(operational_capa_register) 수동 검토',
     '해당 월에 추적 중이거나 종료된 운영 Finding 전건',
     'PASS: 반복 통제 실패가 원인·담당자·기한·종료 증거와 함께 추적된다. / FAIL: 같은 실패가 반복되는데 시정조치가 없다.',
     jsonb_build_array(
        jsonb_build_object('question_id', 'ISA-C-04-AQ-D-01', 'perspective', 'Design', 'question', '시정조치 대장에 Finding ID, 반복 횟수, 근본원인, 담당자, 기한, 종료 증거 항목이 정의되어 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-04-AQ-I-01', 'perspective', 'Implementation', 'question', '반복 발생한 통제 실패마다 근본원인, 담당자, 기한이 기재되어 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-04-AQ-I-02', 'perspective', 'Implementation', 'question', '종료 처리된 항목마다 종료 증거가 첨부 또는 참조되어 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-04-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '같은 실패가 반복되는데 시정조치가 등록되지 않은 항목이 없는가?')
     )),
    ('ISA-C-05', '150002900005',
     '사이버보안(사고대응) 계획서와 계획 개정 이력 수동 검토',
     '현행 계획서와 최근 1년간의 개정 이력, 같은 기간의 훈련·사고·조직 변경',
     'PASS: 계획에 책임자·연락망·복구 절차·승인자·최종 검토일이 있고, 훈련/사고 후 개정 이력이 있다. / FAIL: 필수 항목 또는 개정 이력이 없다.',
     jsonb_build_array(
        jsonb_build_object('question_id', 'ISA-C-05-AQ-D-01', 'perspective', 'Design', 'question', '사이버보안(사고대응) 계획에 책임자, 비상연락망, 복구 절차가 정의되어 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-05-AQ-I-01', 'perspective', 'Implementation', 'question', '계획에 승인자와 최종 검토일이 기재되어 있고, 최종 검토일이 연 1회 검토 주기 안에 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-05-AQ-I-02', 'perspective', 'Implementation', 'question', '훈련 또는 사고 이후의 개정 내용이 개정 이력(버전·사유·승인)에 기록되어 있는가?'),
        jsonb_build_object('question_id', 'ISA-C-05-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '최근 훈련·사고·조직 변경에서 나온 개선 사항이 현행 계획에 반영되어 있는가?')
     ));

-- A production database that never ran the development seed has no active
-- ISA definition.
INSERT INTO testing.test_definitions (id, common_control_id, title)
SELECT plan.definition_id,
       control.id,
       control.control_key || ' · ' || control.title
FROM isa_test_review_plan AS plan
JOIN catalog.common_controls AS control ON control.control_key = plan.control_key
WHERE NOT EXISTS (
    SELECT 1
    FROM testing.test_definitions AS definition
    WHERE definition.common_control_id = control.id
      AND definition.status = 'active'
);

-- An active definition without any revision receives its first revision.
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT definition.id,
       1,
       '검증 기획 산출물의 증적 취득 방식을 적용한 기본 재시험 템플릿.',
       plan.method,
       plan.sample,
       plan.pass_criteria,
       'manual_upload',
       plan.manual_checklist
FROM testing.test_definitions AS definition
JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
JOIN isa_test_review_plan AS plan ON plan.control_key = control.control_key
WHERE definition.status = 'active'
  AND NOT EXISTS (
      SELECT 1
      FROM testing.test_definition_revisions AS revision
      WHERE revision.test_definition_id = definition.id
  );

-- Desired values for each latest revision.  Generic placeholders from the
-- development seed / 0024 count as "not authored" and are replaced.
CREATE TEMP TABLE IF NOT EXISTS isa_test_review_latest (
    definition_id text PRIMARY KEY,
    revision_id bigint NOT NULL,
    revision_no integer NOT NULL,
    description text,
    method text,
    sample text,
    pass_criteria text,
    collection_mode text,
    manual_checklist jsonb,
    desired_method text,
    desired_sample text,
    desired_pass_criteria text,
    desired_manual_checklist jsonb
) ON COMMIT PRESERVE ROWS;

TRUNCATE isa_test_review_latest;

INSERT INTO isa_test_review_latest
SELECT DISTINCT ON (definition.id)
       definition.id,
       revision.id,
       revision.revision_no,
       revision.description,
       revision.method,
       revision.sample,
       revision.pass_criteria,
       revision.collection_mode,
       revision.manual_checklist,
       CASE
           WHEN nullif(btrim(revision.method), '') IS NULL
             OR revision.method = '증적 문서 수동 검토'
           THEN plan.method ELSE revision.method
       END,
       CASE
           WHEN nullif(btrim(revision.sample), '') IS NULL THEN plan.sample ELSE revision.sample
       END,
       CASE
           WHEN nullif(btrim(revision.pass_criteria), '') IS NULL
             OR revision.pass_criteria LIKE '항목별 PASS/FAIL 기준은 검증 기획 산출물의 상세 기준%'
           THEN plan.pass_criteria ELSE revision.pass_criteria
       END,
       CASE
           WHEN jsonb_array_length(coalesce(revision.manual_checklist, '[]'::jsonb)) > 0 THEN revision.manual_checklist
           ELSE plan.manual_checklist
       END
FROM testing.test_definitions AS definition
JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
JOIN isa_test_review_plan AS plan ON plan.control_key = control.control_key
JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
WHERE definition.status = 'active'
ORDER BY definition.id, revision.revision_no DESC, revision.id DESC;

DELETE FROM isa_test_review_latest
WHERE collection_mode IS NOT DISTINCT FROM 'manual_upload'
  AND method IS NOT DISTINCT FROM desired_method
  AND sample IS NOT DISTINCT FROM desired_sample
  AND pass_criteria IS NOT DISTINCT FROM desired_pass_criteria
  AND manual_checklist IS NOT DISTINCT FROM desired_manual_checklist;

-- A latest revision referenced by a test run keeps its historical contract:
-- publish a successor that carries the description over unchanged.
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT latest.definition_id,
       latest.revision_no + 1,
       latest.description,
       latest.desired_method,
       latest.desired_sample,
       latest.desired_pass_criteria,
       'manual_upload',
       latest.desired_manual_checklist
FROM isa_test_review_latest AS latest
WHERE EXISTS (
    SELECT 1
    FROM testing.test_runs AS run
    WHERE run.test_definition_revision_id = latest.revision_id
);

-- Unused latest revisions are corrected in place.
UPDATE testing.test_definition_revisions AS revision
SET method = latest.desired_method,
    sample = latest.desired_sample,
    pass_criteria = latest.desired_pass_criteria,
    collection_mode = 'manual_upload',
    manual_checklist = latest.desired_manual_checklist
FROM isa_test_review_latest AS latest
WHERE revision.id = latest.revision_id
  AND NOT EXISTS (
      SELECT 1
      FROM testing.test_runs AS run
      WHERE run.test_definition_revision_id = latest.revision_id
  );
