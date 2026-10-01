-- Publish the connector-backed Test & Review templates as production data.
--
-- The development retest seed is intentionally not a production dependency.
-- These are the controls with a concrete connector or imported-observation
-- path in the Eunsu delivery scope.  The fixed IDs are reserved for this
-- migration and the partial unique index on active definitions remains the
-- authority that prevents a second active template for a control.
CREATE TEMP TABLE IF NOT EXISTS eunsu_test_review_plan (
    control_key text PRIMARY KEY,
    definition_id text NOT NULL UNIQUE,
    collection_mode text NOT NULL,
    manual_checklist jsonb NOT NULL
) ON COMMIT PRESERVE ROWS;

TRUNCATE eunsu_test_review_plan;

INSERT INTO eunsu_test_review_plan
    (control_key, definition_id, collection_mode, manual_checklist)
VALUES
    ('CON-C-01', '150002700001', 'hybrid_collection', jsonb_build_array(
        jsonb_build_object('question_id', 'CON-C-01-D-01', 'perspective', 'Design', 'question', '백업 대상·주기·RPO·복구 책임자와 절차가 승인된 문서에 정의되어 있는가?'),
        jsonb_build_object('question_id', 'CON-C-01-O-01', 'perspective', 'Operating Effectiveness', 'question', '최근 복구시험에서 복구 결과와 업무 데이터 검증 기록을 확인할 수 있는가?'),
        jsonb_build_object('question_id', 'CON-C-01-O-02', 'perspective', 'Operating Effectiveness', 'question', '백업 또는 복구 실패에 대한 원인·조치·재시험 기록이 남아 있는가?')
    )),
    ('INF-C-01', '150002700002', 'automated_collection', '[]'::jsonb),
    ('INF-E-01', '150002700003', 'automated_collection', '[]'::jsonb),
    ('IEM-C-01', '150002700004', 'automated_collection', '[]'::jsonb),
    ('IEM-C-05', '150002700005', 'automated_collection', '[]'::jsonb),
    ('IEM-C-06', '150002700006', 'automated_collection', '[]'::jsonb),
    ('IEM-C-07', '150002700007', 'automated_collection', '[]'::jsonb),
    ('PHY-C-01', '150002700008', 'hybrid_collection', jsonb_build_array(
        jsonb_build_object('question_id', 'PHY-C-01-D-01', 'perspective', 'Design', 'question', '보호구역·도어별 출입 권한, 책임자, 검토 주기와 예외 승인 기준이 정의되어 있는가?'),
        jsonb_build_object('question_id', 'PHY-C-01-O-01', 'perspective', 'Operating Effectiveness', 'question', '출입·방문자·경보 표본에서 비인가 또는 반복 실패 사건의 확인·조치 기록이 있는가?'),
        jsonb_build_object('question_id', 'PHY-C-01-O-02', 'perspective', 'Operating Effectiveness', 'question', '물리 설비 점검과 이상 대응 기록이 최신이며 담당자에게 연결되는가?')
    )),
    ('TVM-C-01', '150002700009', 'automated_collection', '[]'::jsonb),
    ('SUP-C-02', '150002700010', 'hybrid_collection', jsonb_build_array(
        jsonb_build_object('question_id', 'SUP-C-02-D-01', 'perspective', 'Design', 'question', '외부 의존성별 서비스·데이터 접근 범위·위험 등급·책임자가 등록되어 있는가?'),
        jsonb_build_object('question_id', 'SUP-C-02-I-01', 'perspective', 'Implementation', 'question', '공급자 계약 또는 SLA에 보안 책임·통지·감사·종료 시 접근회수 요구가 반영되어 있는가?'),
        jsonb_build_object('question_id', 'SUP-C-02-O-01', 'perspective', 'Operating Effectiveness', 'question', '고위험 공급자와 미해결 공급망 finding에 대한 검토·조치·예외 기록이 있는가?')
    )),
    ('SUP-C-06', '150002700011', 'automated_collection', '[]'::jsonb),
    ('SUP-E-04', '150002700012', 'hybrid_collection', jsonb_build_array(
        jsonb_build_object('question_id', 'SUP-E-04-D-01', 'perspective', 'Design', 'question', '공급 제품·서비스 수명주기별 보안 KPI·검토 주기·개선 책임자가 정의되어 있는가?'),
        jsonb_build_object('question_id', 'SUP-E-04-I-01', 'perspective', 'Implementation', 'question', '공급망 위험·성능 결과가 조직의 위험관리 또는 개선조치 흐름에 연결되어 있는가?'),
        jsonb_build_object('question_id', 'SUP-E-04-O-01', 'perspective', 'Operating Effectiveness', 'question', '최근 공급망 성과 검토에서 미흡사항의 담당자·기한·종결 또는 예외 승인 기록이 있는가?')
    ));

-- A fresh production database has the catalog, but no development seed.  Add
-- the one active definition required for each published connector control.
INSERT INTO testing.test_definitions (id, common_control_id, title)
SELECT plan.definition_id,
       control.id,
       control.control_key || ' · ' || control.title
FROM eunsu_test_review_plan AS plan
JOIN catalog.common_controls AS control ON control.control_key = plan.control_key
WHERE NOT EXISTS (
    SELECT 1
    FROM testing.test_definitions AS definition
    WHERE definition.common_control_id = control.id
      AND definition.status = 'active'
);

-- Keep the definition display title aligned with the published catalog.
UPDATE testing.test_definitions AS definition
SET title = control.control_key || ' · ' || control.title
FROM catalog.common_controls AS control
JOIN eunsu_test_review_plan AS plan ON plan.control_key = control.control_key
WHERE definition.common_control_id = control.id
  AND definition.status = 'active'
  AND definition.title IS DISTINCT FROM control.control_key || ' · ' || control.title;

-- Repair an incomplete active definition without relying on revision 1 being
-- free.  This also makes a partial previous setup safe to migrate.
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT definition.id,
       1,
       '운영 환경에서 수집되는 Test & Review 관찰을 검토하기 위한 기본 템플릿.',
       CASE plan.collection_mode
           WHEN 'automated_collection' THEN '자동 수집 결과 검증'
           ELSE '수동 증적 검토 + 자동 수집 대조'
       END,
       NULL,
       '수집 결과와 연결된 증적을 검토하고, 실패 또는 미결정 결과는 후속조치 또는 예외와 연결한다.',
       plan.collection_mode,
       plan.manual_checklist
FROM testing.test_definitions AS definition
JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
JOIN eunsu_test_review_plan AS plan ON plan.control_key = control.control_key
WHERE definition.status = 'active'
  AND NOT EXISTS (
      SELECT 1
      FROM testing.test_definition_revisions AS revision
      WHERE revision.test_definition_id = definition.id
  );

-- If the currently effective revision is already referenced by a test run,
-- preserve that historical contract by publishing a successor revision rather
-- than mutating it.  Existing non-empty checklists are intentional authored
-- data and therefore take precedence over this migration's default checklist.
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
           CASE
               WHEN jsonb_array_length(revision.manual_checklist) > 0 THEN revision.manual_checklist
               ELSE plan.manual_checklist
           END AS desired_manual_checklist
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN eunsu_test_review_plan AS plan ON plan.control_key = control.control_key
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
), changed_revisions AS (
    SELECT *
    FROM latest_revisions
    WHERE collection_mode IS DISTINCT FROM desired_collection_mode
       OR manual_checklist IS DISTINCT FROM desired_manual_checklist
)
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT changed.definition_id,
       changed.revision_no + 1,
       changed.description,
       CASE changed.desired_collection_mode
           WHEN 'automated_collection' THEN '자동 수집 결과 검증'
           ELSE '수동 증적 검토 + 자동 수집 대조'
       END,
       changed.sample,
       changed.pass_criteria,
       changed.desired_collection_mode,
       changed.desired_manual_checklist
FROM changed_revisions AS changed
WHERE EXISTS (
    SELECT 1
    FROM testing.test_runs AS run
    WHERE run.test_definition_revision_id = changed.revision_id
);

-- Unused effective revisions can be corrected in place.  The preceding
-- INSERT means referenced revisions are no longer the latest revision here.
WITH latest_revisions AS (
    SELECT DISTINCT ON (definition.id)
           revision.id AS revision_id,
           revision.collection_mode,
           revision.manual_checklist,
           plan.collection_mode AS desired_collection_mode,
           CASE
               WHEN jsonb_array_length(revision.manual_checklist) > 0 THEN revision.manual_checklist
               ELSE plan.manual_checklist
           END AS desired_manual_checklist
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN eunsu_test_review_plan AS plan ON plan.control_key = control.control_key
    JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
    WHERE definition.status = 'active'
    ORDER BY definition.id, revision.revision_no DESC, revision.id DESC
)
UPDATE testing.test_definition_revisions AS revision
SET collection_mode = latest.desired_collection_mode,
    manual_checklist = latest.desired_manual_checklist
FROM latest_revisions AS latest
WHERE revision.id = latest.revision_id
  AND (
      revision.collection_mode IS DISTINCT FROM latest.desired_collection_mode
      OR revision.manual_checklist IS DISTINCT FROM latest.desired_manual_checklist
  );
