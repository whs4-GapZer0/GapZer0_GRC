-- Development-only template configuration derived from the Notion planning
-- artifact "증적 검증 방법 (멘토링용)" on 2026-09-30.
--
-- Catalog titles are deliberately read from catalog.common_controls rather
-- than copied from Notion. The first 94 rows are exact Notion key matches.
-- The final 27 rows are a separately documented, research-backed supplement;
-- they do not treat CON/CNT or INF/INP as aliases.
-- Existing active templates keep their IDs and revisions.  Their display title
-- is normalized to the current catalog name so the catalog stays the name SoT.

WITH verification_plan(control_key, collection_mode) AS (
    VALUES
        ('GOV-C-01', 'manual_upload'), ('GOV-C-02', 'manual_upload'),
        ('GOV-C-03', 'manual_upload'), ('GOV-C-04', 'manual_upload'),
        ('GOV-C-05', 'manual_upload'), ('GOV-C-06', 'manual_upload'),
        ('GOV-C-07', 'manual_upload'), ('GOV-C-08', 'manual_upload'),
        ('GOV-C-09', 'manual_upload'), ('GOV-C-10', 'manual_upload'),
        ('GOV-C-11', 'manual_upload'), ('GOV-E-01', 'manual_upload'),
        ('GOV-E-02', 'manual_upload'), ('GOV-E-03', 'manual_upload'),
        ('GOV-E-04', 'manual_upload'), ('GOV-E-05', 'manual_upload'),
        ('GOV-E-06', 'manual_upload'),
        ('LCM-E-01', 'manual_upload'), ('LCM-L-01', 'manual_upload'),
        ('LCM-L-02', 'manual_upload'), ('LCM-L-03', 'manual_upload'),
        ('LCM-L-04', 'manual_upload'), ('LCM-L-05', 'manual_upload'),
        ('LCM-L-06', 'manual_upload'), ('LCM-L-07', 'manual_upload'),
        ('IAM-C-01', 'automated_collection'), ('IAM-C-02', 'automated_collection'),
        ('IAM-C-03', 'manual_upload'), ('IAM-E-01', 'automated_collection'),
        ('IAM-E-02', 'automated_collection'), ('IAM-L-01', 'automated_collection'),
        ('SCF-C-01', 'automated_collection'), ('SCF-C-02', 'automated_collection'),
        ('HRS-C-01', 'automated_collection'), ('HRS-C-02', 'automated_collection'),
        ('HRS-C-03', 'manual_upload'),
        ('AST-C-01', 'manual_upload'), ('AST-C-02', 'manual_upload'),
        ('AST-C-03', 'manual_upload'), ('AST-C-04', 'manual_upload'),
        ('AST-C-05', 'manual_upload'), ('AST-C-06', 'hybrid_collection'),
        ('AST-C-07', 'manual_upload'), ('AST-E-01', 'hybrid_collection'),
        ('AST-E-02', 'manual_upload'),
        ('APP-E-01', 'automated_collection'), ('SNS-C-01', 'automated_collection'),
        ('ISA-C-01', 'manual_upload'), ('ISA-C-02', 'manual_upload'),
        ('ISA-C-03', 'manual_upload'), ('ISA-C-04', 'manual_upload'),
        ('ISA-C-05', 'manual_upload'),
        ('IEM-C-01', 'automated_collection'), ('IEM-C-02', 'manual_upload'),
        ('IEM-C-03', 'manual_upload'), ('IEM-C-04', 'automated_collection'),
        ('IEM-C-05', 'automated_collection'), ('IEM-C-06', 'automated_collection'),
        ('IEM-C-07', 'automated_collection'), ('IEM-C-08', 'manual_upload'),
        ('IEM-C-09', 'manual_upload'), ('IEM-C-10', 'manual_upload'),
        ('IEM-C-11', 'manual_upload'), ('IEM-C-12', 'manual_upload'),
        ('IEM-C-13', 'manual_upload'), ('IEM-C-14', 'manual_upload'),
        ('IEM-C-15', 'manual_upload'), ('IEM-C-16', 'manual_upload'),
        ('IEM-C-17', 'manual_upload'), ('IEM-C-18', 'manual_upload'),
        ('IEM-E-01', 'manual_upload'), ('IEM-E-02', 'manual_upload'),
        ('IEM-E-03', 'manual_upload'), ('IEM-E-04', 'manual_upload'),
        ('SUP-C-01', 'manual_upload'), ('SUP-C-02', 'manual_upload'),
        ('SUP-C-03', 'manual_upload'), ('SUP-C-04', 'automated_collection'),
        ('SUP-C-05', 'automated_collection'), ('SUP-C-06', 'automated_collection'),
        ('SUP-C-07', 'manual_upload'),
        ('TVM-C-01', 'automated_collection'), ('TVM-C-02', 'manual_upload'),
        ('TVM-C-03', 'manual_upload'), ('TVM-C-04', 'manual_upload'),
        ('TVM-C-05', 'manual_upload'), ('TVM-C-06', 'hybrid_collection'),
        ('TVM-E-01', 'manual_upload'), ('TVM-E-02', 'manual_upload'),
        ('TVM-E-03', 'hybrid_collection'), ('TVM-E-04', 'hybrid_collection'),
        ('PHY-C-01', 'manual_upload'), ('PHY-C-02', 'automated_collection'),
        ('PHY-C-03', 'manual_upload'),
        -- No exact Notion row: research-backed supplement. See
        -- docs/retest-template-coverage-research.md for item-level rationale.
        ('CON-C-01', 'manual_upload'), ('CON-C-02', 'manual_upload'),
        ('CON-C-03', 'automated_collection'), ('CON-C-04', 'manual_upload'),
        ('CON-C-05', 'manual_upload'), ('CON-C-06', 'manual_upload'),
        ('CON-C-07', 'automated_collection'), ('CON-C-08', 'manual_upload'),
        ('CON-E-01', 'manual_upload'), ('CON-E-02', 'manual_upload'),
        ('CON-E-03', 'manual_upload'),
        ('INF-C-01', 'automated_collection'), ('INF-E-01', 'automated_collection'),
        ('INF-E-02', 'manual_upload'), ('INF-L-01', 'manual_upload'),
        ('INF-L-02', 'manual_upload'), ('INF-L-03', 'manual_upload'),
        ('LCM-L-08', 'manual_upload'), ('LCM-L-09', 'manual_upload'),
        ('PHY-L-01', 'manual_upload'), ('SUP-C-08', 'manual_upload'),
        ('SUP-E-01', 'manual_upload'), ('SUP-E-02', 'manual_upload'),
        ('SUP-E-03', 'manual_upload'), ('SUP-E-04', 'manual_upload'),
        ('SUP-E-05', 'manual_upload'), ('SUP-L-01', 'manual_upload')
), supplemental_template_ids(control_key, template_id) AS (
    -- Keep research supplements in a dedicated ID range. The original exact
    -- Notion seed may already have used the 150001100xxx range on a running
    -- local DB, so deriving IDs from only the currently-missing rows can
    -- collide on a later, incremental seed run.
    VALUES
        ('CON-C-01', '150001900001'), ('CON-C-02', '150001900002'),
        ('CON-C-03', '150001900003'), ('CON-C-04', '150001900004'),
        ('CON-C-05', '150001900005'), ('CON-C-06', '150001900006'),
        ('CON-C-07', '150001900007'), ('CON-C-08', '150001900008'),
        ('CON-E-01', '150001900009'), ('CON-E-02', '150001900010'),
        ('CON-E-03', '150001900011'), ('INF-C-01', '150001900012'),
        ('INF-E-01', '150001900013'), ('INF-E-02', '150001900014'),
        ('INF-L-01', '150001900015'), ('INF-L-02', '150001900016'),
        ('INF-L-03', '150001900017'), ('LCM-L-08', '150001900018'),
        ('LCM-L-09', '150001900019'), ('PHY-L-01', '150001900020'),
        ('SUP-C-08', '150001900021'), ('SUP-E-01', '150001900022'),
        ('SUP-E-02', '150001900023'), ('SUP-E-03', '150001900024'),
        ('SUP-E-04', '150001900025'), ('SUP-E-05', '150001900026'),
        ('SUP-L-01', '150001900027')
), missing_templates AS (
    SELECT control.id AS common_control_id, control.control_key, control.title,
           coalesce(supplement.template_id,
                    '150001' || lpad((100000 + row_number() OVER (ORDER BY control.control_key))::text, 6, '0'))
             AS template_id
    FROM catalog.common_controls AS control
    JOIN verification_plan AS plan ON plan.control_key = control.control_key
    LEFT JOIN supplemental_template_ids AS supplement ON supplement.control_key = control.control_key
    WHERE NOT EXISTS (
        SELECT 1
        FROM testing.test_definitions AS definition
        WHERE definition.common_control_id = control.id
          AND definition.status = 'active'
    )
), created_templates AS (
    INSERT INTO testing.test_definitions (id, common_control_id, title)
    SELECT template_id,
           common_control_id,
           control_key || ' · ' || title
    FROM missing_templates
    ON CONFLICT (id) DO NOTHING
    RETURNING id, common_control_id
), normalized_template_names AS (
    UPDATE testing.test_definitions AS definition
    SET title = control.control_key || ' · ' || control.title
    FROM catalog.common_controls AS control
    JOIN verification_plan AS plan ON plan.control_key = control.control_key
    WHERE definition.common_control_id = control.id
      AND definition.status = 'active'
    RETURNING definition.id
)
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode)
SELECT definition.id,
       1,
       '검증 기획 산출물의 증적 취득 방식을 적용한 기본 재시험 템플릿.',
       CASE plan.collection_mode
           WHEN 'automated_collection' THEN '자동 수집 결과 검증'
           WHEN 'hybrid_collection' THEN '수동 증적 검토 + 자동 수집 대조'
           ELSE '증적 문서 수동 검토'
       END,
       NULL,
       '항목별 PASS/FAIL 기준은 검증 기획 산출물의 상세 기준을 따른다.',
       plan.collection_mode
FROM created_templates AS definition
JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
JOIN verification_plan AS plan ON plan.control_key = control.control_key;

-- Assessment Questions sheet: IAM-C-03 is the only manual-upload control in
-- the four Test & Review domains owned by Eunsuh.  Store its checklist on the
-- latest active test-definition revision; automatic controls retain their
-- provider-query flow and receive no manual checklist.
WITH latest_iam_c_03 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'IAM-C-03'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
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
)
FROM latest_iam_c_03
WHERE revision.id = latest_iam_c_03.id;

-- 세영's domains (Governance, Legal and compliance, Asset management):
-- Assessment Question checklists for their manual-upload controls, reusing
-- the question text already authored in control-verification-dashboard.tsx's
-- getManualEvidenceContract() overrides (previously rendered in
-- ManualEvidenceBoard's static table; now dead data there since round-1
-- moved the interactive checklist to ManualEvidenceChecklist). Mirrors the
-- latest_iam_c_03 pattern above exactly.
--
-- NOTE: the Design/Implementation/Operating Effectiveness split below is a
-- mechanical best guess (Q1/Q2 -> Implementation, Q3 -> Operating
-- Effectiveness), since none of these question sets include an explicit
-- "is a policy/procedure defined" Design-type question the way IAM-C-03's
-- does. Sanity-check the perspective tags before treating this as final.
--
-- Still missing real checklist content anywhere in the codebase (not
-- generated here — need the control's actual requirement text first):
-- LCM-L-04, AST-C-01, HRS-C-03 (since authored and published by 0024).
-- ISA-C-01..05: published by migration 0025_publish_isa_test_review_checklists.sql
-- (checklist, method, sample and pass criteria from the planning artifact).

WITH latest_gov_c_01 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-C-01'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-C-01-AQ-I-01',
            'perspective', 'Implementation',
            'question', '관리체계 점검결과 보고서가 제출되었는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-01-AQ-I-02',
            'perspective', 'Implementation',
            'question', '경영진 회의록에 참석자, 승인 일자, 후속조치 사항이 모두 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-01-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '결정 사항이 누락된 회의록이 없는가?'
        )
)
FROM latest_gov_c_01
WHERE revision.id = latest_gov_c_01.id;

WITH latest_gov_c_02 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-C-02'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-C-02-AQ-I-01',
            'perspective', 'Implementation',
            'question', '정보보호 정책서 승인본에서 승인자 서명과 서명 일자가 OCR로 인식되는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-02-AQ-I-02',
            'perspective', 'Implementation',
            'question', '미승인본이 아닌 최종 승인본인지 확인했는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-02-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '서명 또는 일자가 인식되지 않는 경우 원본을 재확인했는가?'
        )
)
FROM latest_gov_c_02
WHERE revision.id = latest_gov_c_02.id;

WITH latest_gov_c_03 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-C-03'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-C-03-AQ-I-01',
            'perspective', 'Implementation',
            'question', '정책 검토주기 내 검토일자가 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-03-AQ-I-02',
            'perspective', 'Implementation',
            'question', '개정이 있었던 경우 버전, 개정사유, 승인자가 이력에 남아있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-03-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '검토일자나 개정이력이 누락된 정책이 없는가?'
        )
)
FROM latest_gov_c_03
WHERE revision.id = latest_gov_c_03.id;

WITH latest_gov_c_04 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-C-04'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-C-04-AQ-I-01',
            'perspective', 'Implementation',
            'question', '위험관리 연간계획에 목표값·기한·담당자가 모두 명시되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-04-AQ-I-02',
            'perspective', 'Implementation',
            'question', '경영진 서명(승인)이 확인되는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-04-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '목표값이 빠져있거나 승인서가 없는 계획이 없는가?'
        )
)
FROM latest_gov_c_04
WHERE revision.id = latest_gov_c_04.id;

WITH latest_gov_c_05 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-C-05'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-C-05-AQ-I-01',
            'perspective', 'Implementation',
            'question', '위험유형별로 허용한계 수치가 구체적으로 명시되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-05-AQ-I-02',
            'perspective', 'Implementation',
            'question', '정의서에 승인일자가 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-05-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '수치 기준이 없거나 승인이 누락된 위험유형이 없는가?'
        )
)
FROM latest_gov_c_05
WHERE revision.id = latest_gov_c_05.id;

WITH latest_gov_c_06 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-C-06'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-C-06-AQ-I-01',
            'perspective', 'Implementation',
            'question', '위험별로 대응방식(수용/회피/전가/감소)·담당자·기한이 명시되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-06-AQ-I-02',
            'perspective', 'Implementation',
            'question', '승인기록이 확인되는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-06-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '대응방식이 기재되지 않은 위험이 없는가?'
        )
)
FROM latest_gov_c_06
WHERE revision.id = latest_gov_c_06.id;

WITH latest_gov_c_07 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-C-07'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-C-07-AQ-I-01',
            'perspective', 'Implementation',
            'question', '위험 중요도별 보고기한이 정의되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-07-AQ-I-02',
            'perspective', 'Implementation',
            'question', '실제 전달일자가 보고기한 이내인가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-07-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '전달 이력이 누락되거나 기한을 넘긴 건이 없는가?'
        )
)
FROM latest_gov_c_07
WHERE revision.id = latest_gov_c_07.id;

WITH latest_gov_c_08 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-C-08'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-C-08-AQ-I-01',
            'perspective', 'Implementation',
            'question', '전 영역의 위험이 위험등록부에 등급·산정근거와 함께 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-08-AQ-I-02',
            'perspective', 'Implementation',
            'question', '연 1회 이상 평가일자가 확인되는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-08-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '평가 범위가 누락되거나 등급 근거가 없는 위험이 없는가?'
        )
)
FROM latest_gov_c_08
WHERE revision.id = latest_gov_c_08.id;

WITH latest_gov_c_09 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-C-09'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-C-09-AQ-I-01',
            'perspective', 'Implementation',
            'question', 'CISO/CPO 지정서에 성명·직위·지정일이 모두 확인되는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-09-AQ-I-02',
            'perspective', 'Implementation',
            'question', '경영진 회의록에 참석 서명이 남아있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-09-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '지정서가 미제출되었거나 참석기록이 없는 경우가 없는가?'
        )
)
FROM latest_gov_c_09
WHERE revision.id = latest_gov_c_09.id;

WITH latest_gov_c_10 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-C-10'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-C-10-AQ-I-01',
            'perspective', 'Implementation',
            'question', '활동별로 책임자·승인자 성명이 RACI 표에 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-10-AQ-I-02',
            'perspective', 'Implementation',
            'question', '표의 성명·직위가 조직도와 일치하는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-10-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '책임자가 공란이거나 조직도와 불일치하는 항목이 없는가?'
        )
)
FROM latest_gov_c_10
WHERE revision.id = latest_gov_c_10.id;

WITH latest_gov_c_11 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-C-11'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-C-11-AQ-I-01',
            'perspective', 'Implementation',
            'question', '자원 산정서의 금액·인력이 예산 승인기록의 승인 금액과 일치하는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-11-AQ-I-02',
            'perspective', 'Implementation',
            'question', '승인 누락 없이 모든 산정 항목이 승인되었는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-C-11-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '산정 대비 집행이 불일치하는 항목이 없는가?'
        )
)
FROM latest_gov_c_11
WHERE revision.id = latest_gov_c_11.id;

WITH latest_gov_e_01 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-E-01'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-E-01-AQ-I-01',
            'perspective', 'Implementation',
            'question', '사업목표별로 위험 우선순위가 매핑되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-E-01-AQ-I-02',
            'perspective', 'Implementation',
            'question', '연계표에 승인일자가 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-E-01-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '매핑이 누락된 사업목표가 없는가?'
        )
)
FROM latest_gov_e_01
WHERE revision.id = latest_gov_e_01.id;

WITH latest_gov_e_02 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-E-02'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-E-02-AQ-I-01',
            'perspective', 'Implementation',
            'question', '이해관계자 요구사항별로 반영된 정책·통제가 연결되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-E-02-AQ-I-02',
            'perspective', 'Implementation',
            'question', '요구사항 목록이 최신 상태로 관리되고 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-E-02-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '반영처가 기재되지 않은 요구사항이 없는가?'
        )
)
FROM latest_gov_e_02
WHERE revision.id = latest_gov_e_02.id;

WITH latest_gov_e_03 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-E-03'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-E-03-AQ-I-01',
            'perspective', 'Implementation',
            'question', '반기 내 외부 이해관계자 소통 일자·대상·논의 내용이 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-E-03-AQ-I-02',
            'perspective', 'Implementation',
            'question', '의존관계(dependency)가 최신으로 반영되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-E-03-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '해당 기간 소통 이력이 누락되지 않았는가?'
        )
)
FROM latest_gov_e_03
WHERE revision.id = latest_gov_e_03.id;

WITH latest_gov_e_04 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-E-04'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-E-04-AQ-I-01',
            'perspective', 'Implementation',
            'question', '위험전략 검토보고서에 요구사항·위험 포괄성 평가결과가 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-E-04-AQ-I-02',
            'perspective', 'Implementation',
            'question', '경영진 승인이 문서에서 확인되는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-E-04-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '평가결과나 승인 중 하나라도 누락된 경우가 없는가?'
        )
)
FROM latest_gov_e_04
WHERE revision.id = latest_gov_e_04.id;

WITH latest_gov_e_05 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-E-05'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-E-05-AQ-I-01',
            'perspective', 'Implementation',
            'question', '사이버보안 위험 항목이 공통 식별자(risk_id)로 전사 통합(ERM) 위험등록부에 등재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-E-05-AQ-I-02',
            'perspective', 'Implementation',
            'question', '경영진 보고자료에 해당 위험이 반영되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-E-05-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', 'ERM 등록부에 등재되지 않은 사이버보안 위험이 없는가?'
        )
)
FROM latest_gov_e_05
WHERE revision.id = latest_gov_e_05.id;

WITH latest_gov_e_06 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'GOV-E-06'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'GOV-E-06-AQ-I-01',
            'perspective', 'Implementation',
            'question', '전략적 기회 항목별로 검토결과(추진/보류)가 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-E-06-AQ-I-02',
            'perspective', 'Implementation',
            'question', '경영진 의견이 논의기록에 남아있는가?'
        ),
        jsonb_build_object(
            'question_id', 'GOV-E-06-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '논의기록이 없는 기회 항목이 없는가?'
        )
)
FROM latest_gov_e_06
WHERE revision.id = latest_gov_e_06.id;

WITH latest_lcm_e_01 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'LCM-E-01'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'LCM-E-01-AQ-I-01',
            'perspective', 'Implementation',
            'question', '법규·계약 요구사항 항목별로 법적근거·책임자·준수상태가 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-E-01-AQ-I-02',
            'perspective', 'Implementation',
            'question', '최근 계약서에 보안조항이 포함되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-E-01-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '등록부에 누락된 항목이나 조항 미반영 계약이 없는가?'
        )
)
FROM latest_lcm_e_01
WHERE revision.id = latest_lcm_e_01.id;

WITH latest_lcm_l_01 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'LCM-L-01'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'LCM-L-01-AQ-I-01',
            'perspective', 'Implementation',
            'question', '동의화면에 수집목적·수집항목·보유기간이 모두 고지되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-01-AQ-I-02',
            'perspective', 'Implementation',
            'question', '아동 대상 서비스인 경우 법정대리인 동의가 별도로 확인되는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-01-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '필수 고지사항이 누락된 동의 건이 없는가?'
        )
)
FROM latest_lcm_l_01
WHERE revision.id = latest_lcm_l_01.id;

WITH latest_lcm_l_02 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'LCM-L-02'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'LCM-L-02-AQ-I-01',
            'perspective', 'Implementation',
            'question', '주민등록번호 처리 항목별로 구체적 법적근거가 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-02-AQ-I-02',
            'perspective', 'Implementation',
            'question', '온라인 가입화면에 아이핀 등 대체수단이 존재하는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-02-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '법적근거가 없거나 대체수단이 없는 처리 항목이 없는가?'
        )
)
FROM latest_lcm_l_02
WHERE revision.id = latest_lcm_l_02.id;

WITH latest_lcm_l_03 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'LCM-L-03'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'LCM-L-03-AQ-I-01',
            'perspective', 'Implementation',
            'question', '간접수집 건별로 출처와 법정근거가 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-03-AQ-I-02',
            'perspective', 'Implementation',
            'question', '법정 통지대상 건에 통지일자가 확인되는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-03-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '통지가 누락된 대상 건이 없는가?'
        )
)
FROM latest_lcm_l_03
WHERE revision.id = latest_lcm_l_03.id;

WITH latest_lcm_l_05 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'LCM-L-05'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'LCM-L-05-AQ-I-01',
            'perspective', 'Implementation',
            'question', '목적외이용·제공 처리 건별로 법적근거 조문이 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-05-AQ-I-02',
            'perspective', 'Implementation',
            'question', '승인자와 승인일자가 확인되는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-05-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '법적근거가 없는 처리 건이 없는가?'
        )
)
FROM latest_lcm_l_05
WHERE revision.id = latest_lcm_l_05.id;

WITH latest_lcm_l_06 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'LCM-L-06'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'LCM-L-06-AQ-I-01',
            'perspective', 'Implementation',
            'question', '정보주체 권리요청 접수일자와 처리완료일자가 모두 기록되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-06-AQ-I-02',
            'perspective', 'Implementation',
            'question', '처리완료일자가 법정기한(열람·정정 10일 등) 이내인가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-06-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '결과 통지기록이 없거나 기한을 초과한 건이 없는가?'
        )
)
FROM latest_lcm_l_06
WHERE revision.id = latest_lcm_l_06.id;

WITH latest_lcm_l_07 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'LCM-L-07'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'LCM-L-07-AQ-I-01',
            'perspective', 'Implementation',
            'question', '정보주체 통지 대상자 목록의 산출기준이 확인되는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-07-AQ-I-02',
            'perspective', 'Implementation',
            'question', '연 1회 이상 통지 실적(통지일자·대상자 수)이 기록되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-07-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '통지가 누락되거나 미발송된 대상자 그룹이 없는가?'
        )
)
FROM latest_lcm_l_07
WHERE revision.id = latest_lcm_l_07.id;

WITH latest_lcm_l_08 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'LCM-L-08'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'LCM-L-08-AQ-I-01',
            'perspective', 'Implementation',
            'question', '제3자 제공 건별로 제공 근거(동의/법령)와 수령자·제공 항목이 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-08-AQ-I-02',
            'perspective', 'Implementation',
            'question', '전송·접근통제 보호조치 기록이 존재하는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-08-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '법적근거가 없거나 보호조치 기록이 누락된 제공 건이 없는가?'
        )
)
FROM latest_lcm_l_08
WHERE revision.id = latest_lcm_l_08.id;

WITH latest_lcm_l_09 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'LCM-L-09'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'LCM-L-09-AQ-I-01',
            'perspective', 'Implementation',
            'question', '국외이전 건별로 이전국가·수령자·고지·동의(또는 적법요건)가 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-09-AQ-I-02',
            'perspective', 'Implementation',
            'question', '보호조치 계약사항이 확인되는가?'
        ),
        jsonb_build_object(
            'question_id', 'LCM-L-09-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '고지·동의가 누락되거나 보호조치 계약이 미비한 이전 건이 없는가?'
        )
)
FROM latest_lcm_l_09
WHERE revision.id = latest_lcm_l_09.id;

WITH latest_ast_c_02 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'AST-C-02'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'AST-C-02-AQ-I-01',
            'perspective', 'Implementation',
            'question', '소프트웨어·서비스 목록에 리소스 ID·서비스명·미승인 여부가 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-C-02-AQ-I-02',
            'perspective', 'Implementation',
            'question', '미승인 SaaS·서비스가 발견된 경우 즉시 조치기록이 남아있는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-C-02-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '미조치 상태로 방치된 미승인 항목이 없는가?'
        )
)
FROM latest_ast_c_02
WHERE revision.id = latest_ast_c_02.id;

WITH latest_ast_c_03 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'AST-C-03'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'AST-C-03-AQ-I-01',
            'perspective', 'Implementation',
            'question', '공급자 목록의 건수·내용이 계약 현황과 일치하는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-C-03-AQ-I-02',
            'perspective', 'Implementation',
            'question', '공급자별로 계약서·SLA가 첨부되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-C-03-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '목록에 없는 미등록 공급자나 첨부 누락 건이 없는가?'
        )
)
FROM latest_ast_c_03
WHERE revision.id = latest_ast_c_03.id;

WITH latest_ast_c_04 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'AST-C-04'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'AST-C-04-AQ-I-01',
            'perspective', 'Implementation',
            'question', '자산별로 중요도 등급·접근권·소유자가 평가표에 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-C-04-AQ-I-02',
            'perspective', 'Implementation',
            'question', '평가 기준이 최신 자산 목록과 일치하는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-C-04-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '중요도 평가가 누락된 자산이 없는가?'
        )
)
FROM latest_ast_c_04
WHERE revision.id = latest_ast_c_04.id;

WITH latest_ast_c_05 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'AST-C-05'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'AST-C-05-AQ-I-01',
            'perspective', 'Implementation',
            'question', '데이터 목록과 개인정보 현황표의 처리목적·보유기간·흐름이 서로 일치하는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-C-05-AQ-I-02',
            'perspective', 'Implementation',
            'question', '대조 결과 불일치 항목이 있다면 조치기록이 남아있는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-C-05-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '불일치가 발견됐는데 미조치 상태인 항목이 없는가?'
        )
)
FROM latest_ast_c_05
WHERE revision.id = latest_ast_c_05.id;

WITH latest_ast_c_07 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'AST-C-07'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'AST-C-07-AQ-I-01',
            'perspective', 'Implementation',
            'question', '폐기 건별로 담당자 서명과 확인자 서명이 모두 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-C-07-AQ-I-02',
            'perspective', 'Implementation',
            'question', '처리방법(초기화/물리파쇄 등)이 기재되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-C-07-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '확인증(서명·처리방법 기록) 없이 폐기된 건이 없는가?'
        )
)
FROM latest_ast_c_07
WHERE revision.id = latest_ast_c_07.id;

WITH latest_ast_e_02 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'AST-E-02'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'AST-E-02-AQ-I-01',
            'perspective', 'Implementation',
            'question', '종료된 자산 목록 전체에 대해 잔존점검 기록이 업로드되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-E-02-AQ-I-02',
            'perspective', 'Implementation',
            'question', '접근권한 잔존 확인 결과가 0건인가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-E-02-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '데이터 잔존이 발견된 종료 자산이 없는가?'
        )
)
FROM latest_ast_e_02
WHERE revision.id = latest_ast_e_02.id;

WITH latest_ast_c_06 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'AST-C-06'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'AST-C-06-AQ-I-01',
            'perspective', 'Implementation',
            'question', 'lifecycle_status에 패키지명·EOL 상태·CVE 조치 상태가 기록되어 있는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-C-06-AQ-I-02',
            'perspective', 'Implementation',
            'question', 'EOL로 판정된 모든 소프트웨어에 remediation_log의 보완조치 기록이 연결되는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-C-06-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', 'Trivy 등 자동 수집 결과와 수동 기록의 미조치 EOL 항목이 없는가?'
        )
)
FROM latest_ast_c_06
WHERE revision.id = latest_ast_c_06.id;

WITH latest_ast_e_01 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'AST-E-01'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
        jsonb_build_object(
            'question_id', 'AST-E-01-AQ-I-01',
            'perspective', 'Implementation',
            'question', '승인된 네트워크 구성도와 데이터 흐름도가 최신 승인 버전으로 제출되었는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-E-01-AQ-I-02',
            'perspective', 'Implementation',
            'question', 'AWS SG/NACL/VPC Flow Logs·NetBox의 실제 연결이 승인된 흐름과 모두 일치하는가?'
        ),
        jsonb_build_object(
            'question_id', 'AST-E-01-AQ-O-01',
            'perspective', 'Operating Effectiveness',
            'question', '자동 대조에서 미등록 연결이 발견되지 않았는가?'
        )
)
FROM latest_ast_e_01
WHERE revision.id = latest_ast_e_01.id;

-- Round 2: AST-C-01 / LCM-L-04 / HRS-C-03 체크리스트 + AST-C-01/AST-C-02 collection_mode 변경

WITH latest_ast_c_01 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'AST-C-01'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET collection_mode = 'hybrid_collection',
    manual_checklist = jsonb_build_array(
        jsonb_build_object('question_id', 'AST-C-01-AQ-I-01', 'perspective', 'Implementation', 'question', '하드웨어 자산 인벤토리에 자산ID·담당자·설치위치·상태가 최신으로 기록되어 있는가?'),
        jsonb_build_object('question_id', 'AST-C-01-AQ-I-02', 'perspective', 'Implementation', 'question', '신규 도입·폐기된 자산이 인벤토리에 지체 없이 반영되는가?'),
        jsonb_build_object('question_id', 'AST-C-01-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '실사 또는 자동 탐지 결과와 인벤토리를 대조했을 때 누락·불일치 자산이 없는가?')
    )
FROM latest_ast_c_01
WHERE revision.id = latest_ast_c_01.id;

WITH latest_ast_c_02 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'AST-C-02'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET collection_mode = 'hybrid_collection'
FROM latest_ast_c_02
WHERE revision.id = latest_ast_c_02.id;

WITH latest_lcm_l_04 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'LCM-L-04'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
    jsonb_build_object('question_id', 'LCM-L-04-AQ-I-01', 'perspective', 'Implementation', 'question', '마케팅 수신거부(옵트아웃) 요청이 접수 즉시 발송 대상에서 제외되도록 처리되는가?'),
    jsonb_build_object('question_id', 'LCM-L-04-AQ-I-02', 'perspective', 'Implementation', 'question', '동의·수신거부·발송 이력이 각각 식별 가능하게 기록되는가?'),
    jsonb_build_object('question_id', 'LCM-L-04-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '철회일 이후 발송된 건을 대조했을 때 0건인가?')
)
FROM latest_lcm_l_04
WHERE revision.id = latest_lcm_l_04.id;

WITH latest_hrs_c_03 AS (
    SELECT DISTINCT ON (definition.id) revision.id
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key = 'HRS-C-03'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET manual_checklist = jsonb_build_array(
    jsonb_build_object('question_id', 'HRS-C-03-AQ-D-01', 'perspective', 'Design', 'question', '역할별로 요구되는 전문 보안 교육·자격 기준이 역량매트릭스에 정의되어 있는가?'),
    jsonb_build_object('question_id', 'HRS-C-03-AQ-I-01', 'perspective', 'Implementation', 'question', '대상 직원별로 요구 교육·자격의 이수 또는 취득 증빙이 연결되어 있는가?'),
    jsonb_build_object('question_id', 'HRS-C-03-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '기준을 충족하지 못한(미이수) 대상자가 없는가, 있다면 조치 기록이 있는가?')
)
FROM latest_hrs_c_03
WHERE revision.id = latest_hrs_c_03.id;

-- Re-running this development seed updates only the currently effective
-- revisions. Historical definition revisions remain an audit record.
WITH checklists(control_key, checklist) AS (
    VALUES
        ('CON-C-01', jsonb_build_array(
            jsonb_build_object('question_id', 'CON-C-01-D-01', 'perspective', 'Design', 'question', '백업 대상·주기·RPO·복구 책임자와 절차가 승인된 문서에 정의되어 있는가?'),
            jsonb_build_object('question_id', 'CON-C-01-O-01', 'perspective', 'Operating Effectiveness', 'question', '최근 복구시험에서 복구 결과와 업무 데이터 검증 기록을 확인할 수 있는가?'),
            jsonb_build_object('question_id', 'CON-C-01-O-02', 'perspective', 'Operating Effectiveness', 'question', '백업 또는 복구 실패에 대한 원인·조치·재시험 기록이 남아 있는가?')
        )),
        ('PHY-C-01', jsonb_build_array(
            jsonb_build_object('question_id', 'PHY-C-01-D-01', 'perspective', 'Design', 'question', '보호구역·도어별 출입 권한, 책임자, 검토 주기와 예외 승인 기준이 정의되어 있는가?'),
            jsonb_build_object('question_id', 'PHY-C-01-O-01', 'perspective', 'Operating Effectiveness', 'question', '출입·방문자·경보 표본에서 비인가 또는 반복 실패 사건의 확인·조치 기록이 있는가?'),
            jsonb_build_object('question_id', 'PHY-C-01-O-02', 'perspective', 'Operating Effectiveness', 'question', '물리 설비 점검과 이상 대응 기록이 최신이며 담당자에게 연결되는가?')
        )),
        ('SUP-C-02', jsonb_build_array(
            jsonb_build_object('question_id', 'SUP-C-02-D-01', 'perspective', 'Design', 'question', '외부 의존성별 서비스·데이터 접근 범위·위험 등급·책임자가 등록되어 있는가?'),
            jsonb_build_object('question_id', 'SUP-C-02-I-01', 'perspective', 'Implementation', 'question', '공급자 계약 또는 SLA에 보안 책임·통지·감사·종료 시 접근회수 요구가 반영되어 있는가?'),
            jsonb_build_object('question_id', 'SUP-C-02-O-01', 'perspective', 'Operating Effectiveness', 'question', '고위험 공급자와 미해결 공급망 finding에 대한 검토·조치·예외 기록이 있는가?')
        )),
        ('SUP-E-04', jsonb_build_array(
            jsonb_build_object('question_id', 'SUP-E-04-D-01', 'perspective', 'Design', 'question', '공급 제품·서비스 수명주기별 보안 KPI·검토 주기·개선 책임자가 정의되어 있는가?'),
            jsonb_build_object('question_id', 'SUP-E-04-I-01', 'perspective', 'Implementation', 'question', '공급망 위험·성능 결과가 조직의 위험관리 또는 개선조치 흐름에 연결되어 있는가?'),
            jsonb_build_object('question_id', 'SUP-E-04-O-01', 'perspective', 'Operating Effectiveness', 'question', '최근 공급망 성과 검토에서 미흡사항의 담당자·기한·종결 또는 예외 승인 기록이 있는가?')
        ))
), latest_revisions AS (
    SELECT DISTINCT ON (definition.id) revision.id, control.control_key
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
      AND control.control_key IN ('CON-C-01', 'PHY-C-01', 'SUP-C-02', 'SUP-E-04')
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET collection_mode = 'hybrid_collection',
    manual_checklist = CASE
        WHEN jsonb_array_length(revision.manual_checklist) > 0 THEN revision.manual_checklist
        ELSE checklists.checklist
    END
FROM latest_revisions
JOIN checklists ON checklists.control_key = latest_revisions.control_key
WHERE revision.id = latest_revisions.id
  AND (
      revision.collection_mode IS DISTINCT FROM 'hybrid_collection'
      OR jsonb_array_length(revision.manual_checklist) = 0
  );
