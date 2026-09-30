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
        ('TVM-C-05', 'manual_upload'), ('TVM-C-06', 'manual_upload'),
        ('TVM-E-01', 'manual_upload'), ('TVM-E-02', 'manual_upload'),
        ('TVM-E-03', 'manual_upload'), ('TVM-E-04', 'manual_upload'),
        ('PHY-C-01', 'manual_upload'), ('PHY-C-02', 'automated_collection'),
        ('PHY-C-03', 'manual_upload'),
        -- No exact Notion row: research-backed supplement. See
        -- docs/retest-template-coverage-research.md for item-level rationale.
        ('CON-C-01', 'manual_upload'), ('CON-C-02', 'manual_upload'),
        ('CON-C-03', 'automated_collection'), ('CON-C-04', 'manual_upload'),
        ('CON-C-05', 'manual_upload'), ('CON-C-06', 'manual_upload'),
        ('CON-C-07', 'manual_upload'), ('CON-C-08', 'manual_upload'),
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
