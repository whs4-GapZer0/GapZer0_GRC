-- Publish TVM hybrid contracts without modifying any historical revision.
-- Collection remains explicitly instance-scoped via tvm_checks; no external
-- identifiers, credentials or manufactured evidence are inserted here.
CREATE TEMP TABLE IF NOT EXISTS tvm_verification_plan (
    control_key text PRIMARY KEY, definition_id text NOT NULL,
    method text NOT NULL, sample text NOT NULL, pass_criteria text NOT NULL,
    manual_checklist jsonb NOT NULL
) ON COMMIT DROP;
TRUNCATE tvm_verification_plan;

INSERT INTO tvm_verification_plan VALUES
('TVM-C-06', '150003100001',
 '변경·예외 대장과 실제 실행 증적 대조 + 위험평가 적절성 검토',
 '설정된 인스턴스의 완료된 KST 검사 기간 실행 이력과 예외 전체',
 '변경 전 위험평가·승인, 실제 실행 이력 일치, 예외 기한·보완조치·종결 기록을 확인하고 수동 검토를 통과해야 한다.',
 jsonb_build_array(
   jsonb_build_object('question_id','TVM-C-06-D-01','perspective','Design','question','변경·예외의 위험평가·승인권한·보완조치·재검토·종결 기준이 승인된 절차에 정의되어 있는가?'),
   jsonb_build_object('question_id','TVM-C-06-O-01','perspective','Operating Effectiveness','question','위험평가와 보완조치가 변경의 성능·보안 영향과 잔여 위험을 적절히 다루고 승인 이력이 원본으로 입증되는가?'),
   jsonb_build_object('question_id','TVM-C-06-O-02','perspective','Operating Effectiveness','question','실제 실행·예외 전체를 수집했으며 누락·기한 초과·종결 결과를 검토했는가?')
 )),
('TVM-E-03', '150003100002',
 '인수검사·승인 공급자·서명/해시 검증 보고서·배포 증적 대조 + HW 실물 검토',
 '설정된 인스턴스의 완료된 KST 검사 기간 최초 사용·배포 대상 전체',
 '동일 산출물이 신뢰된 출처에서 검증되어 최초 사용 전에 검사됐고 공급경로·HW 실물 증빙의 수동 검토를 통과해야 한다.',
 jsonb_build_array(
   jsonb_build_object('question_id','TVM-E-03-D-01','perspective','Design','question','승인 공급자·유통경로·신뢰 기준과 도입 전 인수검사·예외승인 절차가 정의되어 있는가?'),
   jsonb_build_object('question_id','TVM-E-03-I-01','perspective','Implementation','question','동일 산출물의 CI 검증 보고서·서명자 신뢰·제조사 해시 출처와 SBOM 근거가 진위성·무결성을 입증하는가?'),
   jsonb_build_object('question_id','TVM-E-03-O-01','perspective','Operating Effectiveness','question','해당되는 HW의 제조사 증빙·시리얼·봉인·실물을 확인하고 도입 전 검사 및 예외 승인을 검토했는가?')
 )),
('TVM-E-04', '150003100003',
 '보안 이벤트·CTI·자산/취약점 맥락·우선순위 규칙·튜닝 기록 대조 + 분석 품질 검토',
 '설정된 인스턴스의 완료된 KST 검사 기간 분석 이벤트 전체',
 '분석 시점에 유효한 CTI와 자산·취약점·업무 맥락으로 우선순위·대응 수준이 결정되고 오탐·미탐 개선과 수동 분석 검토를 통과해야 한다.',
 jsonb_build_array(
   jsonb_build_object('question_id','TVM-E-04-D-01','perspective','Design','question','승인된 CTI 출처·신뢰도·유효기간과 자산·취약점·업무 맥락 및 우선순위 규칙이 정의되어 있는가?'),
   jsonb_build_object('question_id','TVM-E-04-O-01','perspective','Operating Effectiveness','question','원본 이벤트·CTI·자산 정보를 분석 결과와 대조하여 조사·대응 판단의 적절성을 확인했는가?'),
   jsonb_build_object('question_id','TVM-E-04-O-02','perspective','Operating Effectiveness','question','오탐·미탐·사고 결과를 검토하고 규칙·플레이북 변경 또는 유지 결정의 근거를 확인했는가?')
 ));

INSERT INTO testing.test_definitions (id, common_control_id, title)
SELECT plan.definition_id, control.id, control.control_key || ' · ' || control.title
FROM tvm_verification_plan AS plan
JOIN catalog.common_controls AS control ON control.control_key = plan.control_key
WHERE NOT EXISTS (
    SELECT 1 FROM testing.test_definitions AS definition
    WHERE definition.common_control_id = control.id AND definition.status = 'active'
);

WITH latest AS (
    SELECT definition.id, plan.*,
           revision.revision_no, revision.collection_mode,
           revision.description AS old_description,
           revision.manual_checklist AS old_checklist
    FROM testing.test_definitions AS definition
    JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
    JOIN tvm_verification_plan AS plan ON plan.control_key = control.control_key
    LEFT JOIN LATERAL (
        SELECT * FROM testing.test_definition_revisions
        WHERE test_definition_id = definition.id
        ORDER BY revision_no DESC, id DESC LIMIT 1
    ) AS revision ON true
    WHERE definition.status = 'active'
)
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT id, coalesce(revision_no, 0) + 1, 'gapzero.tvm/v1: 인스턴스별 원본 대조 및 수동 검토',
       method, sample, pass_criteria, 'hybrid_collection',
       CASE WHEN jsonb_array_length(old_checklist) > 0 THEN old_checklist ELSE manual_checklist END
FROM latest
WHERE old_description IS DISTINCT FROM 'gapzero.tvm/v1: 인스턴스별 원본 대조 및 수동 검토'
   OR collection_mode IS DISTINCT FROM 'hybrid_collection';
