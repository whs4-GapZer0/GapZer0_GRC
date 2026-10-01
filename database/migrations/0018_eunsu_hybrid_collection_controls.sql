-- Eunsu's connector-backed controls require both an uploaded-evidence
-- checklist and a later automated observation. Change only the latest
-- revision of active definitions so previously executed tests retain their
-- historical contract. Re-running is safe and preserves a non-empty,
-- already-published checklist.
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
