-- Publish the PHY-C-03 (환경적 위협으로 인한 기술 자산의 손상과 서비스 중단
-- 방지) Test & Review definition and manual checklist as production data.
--
-- PHY-C-03 is verified as hybrid_collection: the reviewed Drive ledger rule
-- (google_sheets_targets.json PHY-C-03.1, data-centre supplier certification)
-- is the automated half, and a reviewer completes the judgment with the
-- checklist below.  Until now no checklist was published, so the "수동 증적
-- 시험" card showed "발행된 수동 시험 체크리스트가 아직 없습니다.".  In
-- production the snapshot worker has most likely already created a neutral
-- definition for this control (snapshots._ensure_published_definition or
-- _ensure_definition) and test runs reference its latest revision.
--
-- Publication rules follow 0019/0025:
--   * an active definition is created only when the control has none;
--   * the active definition's title is aligned with the catalog, so a
--     connector-only snapshot definition becomes the published one;
--   * a latest revision already referenced by a test run is preserved and a
--     successor revision (revision_no + 1) is published;
--   * an unreferenced latest revision is corrected in place.
-- Authored data is never overwritten: a non-empty checklist stays, and
-- description / method / sample / pass criteria are replaced only when they
-- are empty or still a generic text published by the development seed,
-- 0024 or the snapshot worker.  collection_mode is published as
-- hybrid_collection; the latest rule snapshot still decides the effective
-- mode per instance control.
-- The 1500033000xx IDs are reserved for this migration.
CREATE TEMP TABLE IF NOT EXISTS phy_c_03_test_review_plan (
    control_key text PRIMARY KEY,
    definition_id text NOT NULL UNIQUE,
    description text NOT NULL,
    method text NOT NULL,
    sample text NOT NULL,
    pass_criteria text NOT NULL,
    manual_checklist jsonb NOT NULL
) ON COMMIT PRESERVE ROWS;

TRUNCATE phy_c_03_test_review_plan;

INSERT INTO phy_c_03_test_review_plan
    (control_key, definition_id, description, method, sample, pass_criteria, manual_checklist)
VALUES
    ('PHY-C-03', '150003300001',
     '관리대장 자동 판정과 수동 증적 검토를 함께 적용하는 하이브리드 재시험 템플릿.',
     '공급자 관리대장의 클라우드 데이터센터 보안 인증 자동 판정 + 물리보안 운영대장(설비 점검·조치 기록) 수동 검토',
     '관리대장의 클라우드 데이터센터 공급자 전건과 최근 분기의 설비 점검·조치 기록 전건',
     'PASS: 클라우드 데이터센터 공급자의 보안 인증이 관리대장에 기재되어 있고, 설비 점검 기록에 점검일·이상 유무·조치 내용이 있으며 확인된 이상이 조치되었다. / FAIL: 보안 인증이 기재되지 않은 공급자가 있거나, 점검 기록 누락 또는 미조치 이상이 있다.',
     jsonb_build_array(
        jsonb_build_object('question_id', 'PHY-C-03-AQ-D-01', 'perspective', 'Design', 'question', '환경 위험 평가와 설비 용량 검토 자료에 화재·침수·정전·온습도 등 장소별 위험과 필요한 보호설비 수준이 정의되어 있는가?'),
        jsonb_build_object('question_id', 'PHY-C-03-AQ-I-01', 'perspective', 'Implementation', 'question', '배치·배선도와 보호설비 현황(UPS, 항온항습, 소화·감지 설비)이 실제 설치 상태와 일치하는가?'),
        jsonb_build_object('question_id', 'PHY-C-03-AQ-I-02', 'perspective', 'Implementation', 'question', '설비별 점검 주기와 담당자가 정해져 있고, 점검 기록에 점검일·이상 유무·조치 내용이 기재되어 있는가?'),
        jsonb_build_object('question_id', 'PHY-C-03-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '최근 점검에서 확인된 이상(배터리 수명, 과열, 용량 한계 등)이 담당자·기한과 함께 조치되었는가?'),
        jsonb_build_object('question_id', 'PHY-C-03-AQ-O-02', 'perspective', 'Operating Effectiveness', 'question', '재해 대응·백업 복구 계획과 전환 시험 결과가 있고, 미흡사항의 개선 여부가 확인되는가?')
     ));

-- A production database that never ran the development seed or the snapshot
-- worker has no active PHY-C-03 definition.
INSERT INTO testing.test_definitions (id, common_control_id, title)
SELECT plan.definition_id,
       control.id,
       control.control_key || ' · ' || control.title
FROM phy_c_03_test_review_plan AS plan
JOIN catalog.common_controls AS control ON control.control_key = plan.control_key
WHERE NOT EXISTS (
    SELECT 1
    FROM testing.test_definitions AS definition
    WHERE definition.common_control_id = control.id
      AND definition.status = 'active'
);

-- Keep the definition display title aligned with the published catalog.  A
-- worker snapshot definition ("자동 Test & Review 스냅샷") is ignored by the
-- verification view, so it must carry the published title to show this
-- checklist.
UPDATE testing.test_definitions AS definition
SET title = control.control_key || ' · ' || control.title
FROM catalog.common_controls AS control
JOIN phy_c_03_test_review_plan AS plan ON plan.control_key = control.control_key
WHERE definition.common_control_id = control.id
  AND definition.status = 'active'
  AND definition.title IS DISTINCT FROM control.control_key || ' · ' || control.title;

-- An active definition without any revision receives its first revision.
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT definition.id,
       1,
       plan.description,
       plan.method,
       plan.sample,
       plan.pass_criteria,
       'hybrid_collection',
       plan.manual_checklist
FROM testing.test_definitions AS definition
JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
JOIN phy_c_03_test_review_plan AS plan ON plan.control_key = control.control_key
WHERE definition.status = 'active'
  AND NOT EXISTS (
      SELECT 1
      FROM testing.test_definition_revisions AS revision
      WHERE revision.test_definition_id = definition.id
  );

-- Desired values for the latest revision.  Generic placeholders from the
-- development seed, 0024 and the snapshot worker count as "not authored" and
-- are replaced.
CREATE TEMP TABLE IF NOT EXISTS phy_c_03_test_review_latest (
    definition_id text PRIMARY KEY,
    revision_id bigint NOT NULL,
    revision_no integer NOT NULL,
    description text,
    method text,
    sample text,
    pass_criteria text,
    collection_mode text,
    manual_checklist jsonb,
    desired_description text,
    desired_method text,
    desired_sample text,
    desired_pass_criteria text,
    desired_manual_checklist jsonb
) ON COMMIT PRESERVE ROWS;

TRUNCATE phy_c_03_test_review_latest;

INSERT INTO phy_c_03_test_review_latest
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
           WHEN nullif(btrim(revision.description), '') IS NULL
             OR revision.description = '관리대장·문서 판정 규칙(sheet_rules)을 적용한 기본 재시험 템플릿.'
             OR revision.description LIKE '%의 연결된 보안 제공자 관측값을 고정 증적으로 보관합니다.'
           THEN plan.description ELSE revision.description
       END,
       CASE
           WHEN nullif(btrim(revision.method), '') IS NULL
             OR revision.method IN (
                 '증적 문서 수동 검토',
                 '관리대장 자동 판정 + 필요 시 수동 증적 검토',
                 '주기 실행 API 조회 및 JSON 스냅샷 보관'
             )
           THEN plan.method ELSE revision.method
       END,
       CASE
           WHEN nullif(btrim(revision.sample), '') IS NULL
             OR revision.sample = '현재 접근 가능한 대상 전체'
           THEN plan.sample ELSE revision.sample
       END,
       CASE
           WHEN nullif(btrim(revision.pass_criteria), '') IS NULL
             OR revision.pass_criteria LIKE '항목별 PASS/FAIL 기준은 검증 기획 산출물의 상세 기준%'
             OR revision.pass_criteria = '실패가 없고, 수집 불가 또는 권한 거부가 없는 경우 통과'
           THEN plan.pass_criteria ELSE revision.pass_criteria
       END,
       CASE
           WHEN jsonb_array_length(coalesce(revision.manual_checklist, '[]'::jsonb)) > 0 THEN revision.manual_checklist
           ELSE plan.manual_checklist
       END
FROM testing.test_definitions AS definition
JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
JOIN phy_c_03_test_review_plan AS plan ON plan.control_key = control.control_key
JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
WHERE definition.status = 'active'
ORDER BY definition.id, revision.revision_no DESC, revision.id DESC;

DELETE FROM phy_c_03_test_review_latest
WHERE collection_mode IS NOT DISTINCT FROM 'hybrid_collection'
  AND description IS NOT DISTINCT FROM desired_description
  AND method IS NOT DISTINCT FROM desired_method
  AND sample IS NOT DISTINCT FROM desired_sample
  AND pass_criteria IS NOT DISTINCT FROM desired_pass_criteria
  AND manual_checklist IS NOT DISTINCT FROM desired_manual_checklist;

-- A latest revision referenced by a test run keeps its historical contract:
-- publish a successor revision instead of mutating it.
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT latest.definition_id,
       latest.revision_no + 1,
       latest.desired_description,
       latest.desired_method,
       latest.desired_sample,
       latest.desired_pass_criteria,
       'hybrid_collection',
       latest.desired_manual_checklist
FROM phy_c_03_test_review_latest AS latest
WHERE EXISTS (
    SELECT 1
    FROM testing.test_runs AS run
    WHERE run.test_definition_revision_id = latest.revision_id
);

-- Unused latest revisions are corrected in place.
UPDATE testing.test_definition_revisions AS revision
SET description = latest.desired_description,
    method = latest.desired_method,
    sample = latest.desired_sample,
    pass_criteria = latest.desired_pass_criteria,
    collection_mode = 'hybrid_collection',
    manual_checklist = latest.desired_manual_checklist
FROM phy_c_03_test_review_latest AS latest
WHERE revision.id = latest.revision_id
  AND NOT EXISTS (
      SELECT 1
      FROM testing.test_runs AS run
      WHERE run.test_definition_revision_id = latest.revision_id
  );
