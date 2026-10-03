-- IAM-C-03 gains an automated offboarding check, not an automatic attestation
-- of the whole control. Least-privilege and separation-of-duties assertions
-- remain a published manual checklist in hybrid_collection.
--
-- Preserve every historical Test Run by creating a successor revision when a
-- current revision has already been used. Empty, unused definitions can be
-- repaired in place.

INSERT INTO testing.test_definitions (id, common_control_id, title)
SELECT '150002700016', control.id, control.control_key || ' · ' || control.title
FROM catalog.common_controls AS control
WHERE control.control_key = 'IAM-C-03'
  AND NOT EXISTS (
      SELECT 1
      FROM testing.test_definitions AS definition
      WHERE definition.common_control_id = control.id
        AND definition.status = 'active'
  );

UPDATE testing.test_definitions AS definition
SET title = control.control_key || ' · ' || control.title
FROM catalog.common_controls AS control
WHERE definition.common_control_id = control.id
  AND control.control_key = 'IAM-C-03'
  AND definition.status = 'active'
  AND definition.title IS DISTINCT FROM control.control_key || ' · ' || control.title;

WITH manual AS (
    SELECT jsonb_build_array(
        jsonb_build_object(
            'question_id', 'IAM-C-03-AQ-D-01',
            'perspective', 'Design',
            'question', '직무별 최소권한과 상충 직무 분리, 분리 불가 시 보완통제 및 권한 신청·승인·부여·회수 절차를 정하고 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'IAM-C-03-AQ-I-01',
            'perspective', 'Implementation',
            'question', '필요성·기간을 승인하여 일반·특수권한을 부여하고, 응용 기능·조회·다운로드·출력과 DB 세부 권한을 제한하며 사용자에게 보안책임을 알리고 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'IAM-C-03-AQ-I-02',
            'perspective', 'Implementation',
            'question', '인사변경·임시기간 종료 시 권한을 회수하고 변경 이력 및 정기 권한 검토에서 과다·잔존·직무분리 위반을 조치하고 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'IAM-C-03-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '평가기간의 권한·사용 표본에서 업무 외 정보·기능 접근과 자기 승인에 의한 권한 확대가 제한되고 불필요 권한의 회수가 완료되었음을 확인할 수 있는가?'
        )
    ) AS checklist
)
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT definition.id,
       1,
       'personnel 퇴사일과 AWS IAM 사람 계정의 활성 인증수단을 자동 대조하고, 최소권한·직무분리는 수동 증적으로 검토한다.',
       'Google Drive personnel·AWS IAM 태그·자격증명 자동 대조 + 수동 권한 검토',
       'EmployeeId 태그가 있는 IAM 사람 계정과 personnel 퇴직자 전체, 권한 검토 증적',
       '퇴사일과 회수 유예일이 지난 사람 계정에 활성 IAM 인증수단이 없어야 하며, 최소권한·직무분리 수동 체크리스트도 충족해야 한다. 식별자·원장·외부 조회가 불완전하면 inconclusive로 남긴다.',
       'hybrid_collection',
       manual.checklist
FROM testing.test_definitions AS definition
JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
CROSS JOIN manual
WHERE definition.status = 'active'
  AND control.control_key = 'IAM-C-03'
  AND NOT EXISTS (
      SELECT 1
      FROM testing.test_definition_revisions AS revision
      WHERE revision.test_definition_id = definition.id
  );

WITH manual AS (
    SELECT jsonb_build_array(
        jsonb_build_object('question_id', 'IAM-C-03-AQ-D-01', 'perspective', 'Design', 'question', '직무별 최소권한과 상충 직무 분리, 분리 불가 시 보완통제 및 권한 신청·승인·부여·회수 절차를 정하고 있는가?'),
        jsonb_build_object('question_id', 'IAM-C-03-AQ-I-01', 'perspective', 'Implementation', 'question', '필요성·기간을 승인하여 일반·특수권한을 부여하고, 응용 기능·조회·다운로드·출력과 DB 세부 권한을 제한하며 사용자에게 보안책임을 알리고 있는가?'),
        jsonb_build_object('question_id', 'IAM-C-03-AQ-I-02', 'perspective', 'Implementation', 'question', '인사변경·임시기간 종료 시 권한을 회수하고 변경 이력 및 정기 권한 검토에서 과다·잔존·직무분리 위반을 조치하고 있는가?'),
        jsonb_build_object('question_id', 'IAM-C-03-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '평가기간의 권한·사용 표본에서 업무 외 정보·기능 접근과 자기 승인에 의한 권한 확대가 제한되고 불필요 권한의 회수가 완료되었음을 확인할 수 있는가?')
    ) AS checklist
), latest AS (
    SELECT DISTINCT ON (definition.id)
           definition.id AS definition_id,
           revision.id AS revision_id,
           revision.revision_no,
           revision.manual_checklist
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'IAM-C-03'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT latest.definition_id,
       latest.revision_no + 1,
       'personnel 퇴사일과 AWS IAM 사람 계정의 활성 인증수단을 자동 대조하고, 최소권한·직무분리는 수동 증적으로 검토한다.',
       'Google Drive personnel·AWS IAM 태그·자격증명 자동 대조 + 수동 권한 검토',
       'EmployeeId 태그가 있는 IAM 사람 계정과 personnel 퇴직자 전체, 권한 검토 증적',
       '퇴사일과 회수 유예일이 지난 사람 계정에 활성 IAM 인증수단이 없어야 하며, 최소권한·직무분리 수동 체크리스트도 충족해야 한다. 식별자·원장·외부 조회가 불완전하면 inconclusive로 남긴다.',
       'hybrid_collection',
       COALESCE(NULLIF(latest.manual_checklist, '[]'::jsonb), manual.checklist)
FROM latest
CROSS JOIN manual
WHERE EXISTS (
    SELECT 1
    FROM testing.test_runs AS run
    WHERE run.test_definition_revision_id = latest.revision_id
);

WITH manual AS (
    SELECT jsonb_build_array(
        jsonb_build_object('question_id', 'IAM-C-03-AQ-D-01', 'perspective', 'Design', 'question', '직무별 최소권한과 상충 직무 분리, 분리 불가 시 보완통제 및 권한 신청·승인·부여·회수 절차를 정하고 있는가?'),
        jsonb_build_object('question_id', 'IAM-C-03-AQ-I-01', 'perspective', 'Implementation', 'question', '필요성·기간을 승인하여 일반·특수권한을 부여하고, 응용 기능·조회·다운로드·출력과 DB 세부 권한을 제한하며 사용자에게 보안책임을 알리고 있는가?'),
        jsonb_build_object('question_id', 'IAM-C-03-AQ-I-02', 'perspective', 'Implementation', 'question', '인사변경·임시기간 종료 시 권한을 회수하고 변경 이력 및 정기 권한 검토에서 과다·잔존·직무분리 위반을 조치하고 있는가?'),
        jsonb_build_object('question_id', 'IAM-C-03-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '평가기간의 권한·사용 표본에서 업무 외 정보·기능 접근과 자기 승인에 의한 권한 확대가 제한되고 불필요 권한의 회수가 완료되었음을 확인할 수 있는가?')
    ) AS checklist
), latest AS (
    SELECT DISTINCT ON (definition.id)
           revision.id AS revision_id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'IAM-C-03'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET description = 'personnel 퇴사일과 AWS IAM 사람 계정의 활성 인증수단을 자동 대조하고, 최소권한·직무분리는 수동 증적으로 검토한다.',
    method = 'Google Drive personnel·AWS IAM 태그·자격증명 자동 대조 + 수동 권한 검토',
    sample = 'EmployeeId 태그가 있는 IAM 사람 계정과 personnel 퇴직자 전체, 권한 검토 증적',
    pass_criteria = '퇴사일과 회수 유예일이 지난 사람 계정에 활성 IAM 인증수단이 없어야 하며, 최소권한·직무분리 수동 체크리스트도 충족해야 한다. 식별자·원장·외부 조회가 불완전하면 inconclusive로 남긴다.',
    collection_mode = 'hybrid_collection',
    manual_checklist = COALESCE(NULLIF(revision.manual_checklist, '[]'::jsonb), manual.checklist)
FROM latest
CROSS JOIN manual
WHERE revision.id = latest.revision_id
  AND NOT EXISTS (
      SELECT 1
      FROM testing.test_runs AS run
      WHERE run.test_definition_revision_id = revision.id
  );
