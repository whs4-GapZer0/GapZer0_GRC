-- Publish the Governance, Legal and compliance, Asset management and HRS-C-03
-- Test & Review checklists as production data.
--
-- database/seeds/retest_template_plan.sql is development-only: deployment runs
-- `database.py migrate`, never the seeds, so the checklists authored there never
-- reached production.  This migration carries the same question text (copied
-- verbatim from that seed) and follows 0019's publication rules:
--   * an active definition is created only when the control has none;
--   * a latest revision already referenced by a test run is preserved and a
--     successor revision (revision_no + 1) is published;
--   * an unreferenced latest revision is corrected in place.
-- Unlike 0019, only collection_mode and manual_checklist change.  Existing
-- description, method, sample and pass criteria are carried over untouched, and
-- a non-empty checklist already on the revision is treated as authored data.
-- The 1500028000xx IDs are reserved for this migration.
CREATE TEMP TABLE IF NOT EXISTS test_review_checklist_plan (
    control_key text PRIMARY KEY,
    definition_id text NOT NULL UNIQUE,
    collection_mode text NOT NULL,
    manual_checklist jsonb NOT NULL
) ON COMMIT PRESERVE ROWS;

TRUNCATE test_review_checklist_plan;

INSERT INTO test_review_checklist_plan
    (control_key, definition_id, collection_mode, manual_checklist)
VALUES
    ('GOV-C-01', '150002800001', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-C-02', '150002800002', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-C-03', '150002800003', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-C-04', '150002800004', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-C-05', '150002800005', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-C-06', '150002800006', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-C-07', '150002800007', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-C-08', '150002800008', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-C-09', '150002800009', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-C-10', '150002800010', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-C-11', '150002800011', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-E-01', '150002800012', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-E-02', '150002800013', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-E-03', '150002800014', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-E-04', '150002800015', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-E-05', '150002800016', 'manual_upload', jsonb_build_array(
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
    )),
    ('GOV-E-06', '150002800017', 'manual_upload', jsonb_build_array(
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
    )),
    ('LCM-E-01', '150002800018', 'manual_upload', jsonb_build_array(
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
    )),
    ('LCM-L-01', '150002800019', 'manual_upload', jsonb_build_array(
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
    )),
    ('LCM-L-02', '150002800020', 'manual_upload', jsonb_build_array(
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
    )),
    ('LCM-L-03', '150002800021', 'manual_upload', jsonb_build_array(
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
    )),
    ('LCM-L-04', '150002800022', 'manual_upload', jsonb_build_array(
        jsonb_build_object('question_id', 'LCM-L-04-AQ-I-01', 'perspective', 'Implementation', 'question', '마케팅 수신거부(옵트아웃) 요청이 접수 즉시 발송 대상에서 제외되도록 처리되는가?'),
        jsonb_build_object('question_id', 'LCM-L-04-AQ-I-02', 'perspective', 'Implementation', 'question', '동의·수신거부·발송 이력이 각각 식별 가능하게 기록되는가?'),
        jsonb_build_object('question_id', 'LCM-L-04-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '철회일 이후 발송된 건을 대조했을 때 0건인가?')
    )),
    ('LCM-L-05', '150002800023', 'manual_upload', jsonb_build_array(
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
    )),
    ('LCM-L-06', '150002800024', 'manual_upload', jsonb_build_array(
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
    )),
    ('LCM-L-07', '150002800025', 'manual_upload', jsonb_build_array(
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
    )),
    ('LCM-L-08', '150002800026', 'manual_upload', jsonb_build_array(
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
    )),
    ('LCM-L-09', '150002800027', 'manual_upload', jsonb_build_array(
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
    )),
    ('AST-C-01', '150002800028', 'hybrid_collection', jsonb_build_array(
        jsonb_build_object('question_id', 'AST-C-01-AQ-I-01', 'perspective', 'Implementation', 'question', '하드웨어 자산 인벤토리에 자산ID·담당자·설치위치·상태가 최신으로 기록되어 있는가?'),
        jsonb_build_object('question_id', 'AST-C-01-AQ-I-02', 'perspective', 'Implementation', 'question', '신규 도입·폐기된 자산이 인벤토리에 지체 없이 반영되는가?'),
        jsonb_build_object('question_id', 'AST-C-01-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '실사 또는 자동 탐지 결과와 인벤토리를 대조했을 때 누락·불일치 자산이 없는가?')
    )),
    ('AST-C-02', '150002800029', 'hybrid_collection', jsonb_build_array(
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
    )),
    ('AST-C-03', '150002800030', 'manual_upload', jsonb_build_array(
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
    )),
    ('AST-C-04', '150002800031', 'manual_upload', jsonb_build_array(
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
    )),
    ('AST-C-05', '150002800032', 'manual_upload', jsonb_build_array(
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
    )),
    ('AST-C-06', '150002800033', 'hybrid_collection', jsonb_build_array(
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
    )),
    ('AST-C-07', '150002800034', 'manual_upload', jsonb_build_array(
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
    )),
    ('AST-E-01', '150002800035', 'hybrid_collection', jsonb_build_array(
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
    )),
    ('AST-E-02', '150002800036', 'manual_upload', jsonb_build_array(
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
    )),
    ('HRS-C-03', '150002800037', 'manual_upload', jsonb_build_array(
        jsonb_build_object('question_id', 'HRS-C-03-AQ-D-01', 'perspective', 'Design', 'question', '역할별로 요구되는 전문 보안 교육·자격 기준이 역량매트릭스에 정의되어 있는가?'),
        jsonb_build_object('question_id', 'HRS-C-03-AQ-I-01', 'perspective', 'Implementation', 'question', '대상 직원별로 요구 교육·자격의 이수 또는 취득 증빙이 연결되어 있는가?'),
        jsonb_build_object('question_id', 'HRS-C-03-AQ-O-01', 'perspective', 'Operating Effectiveness', 'question', '기준을 충족하지 못한(미이수) 대상자가 없는가, 있다면 조치 기록이 있는가?')
    ));

-- A production database that never ran the development seed has no active
-- definition for most of these controls.
INSERT INTO testing.test_definitions (id, common_control_id, title)
SELECT plan.definition_id,
       control.id,
       control.control_key || ' · ' || control.title
FROM test_review_checklist_plan AS plan
JOIN catalog.common_controls AS control ON control.control_key = plan.control_key
WHERE NOT EXISTS (
    SELECT 1
    FROM testing.test_definitions AS definition
    WHERE definition.common_control_id = control.id
      AND definition.status = 'active'
);

-- Give an active definition without any revision the same first revision the
-- development seed publishes, so production and local data match.
INSERT INTO testing.test_definition_revisions
    (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
SELECT definition.id,
       1,
       '검증 기획 산출물의 증적 취득 방식을 적용한 기본 재시험 템플릿.',
       CASE plan.collection_mode
           WHEN 'hybrid_collection' THEN '수동 증적 검토 + 자동 수집 대조'
           ELSE '증적 문서 수동 검토'
       END,
       NULL,
       '항목별 PASS/FAIL 기준은 검증 기획 산출물의 상세 기준을 따른다.',
       plan.collection_mode,
       plan.manual_checklist
FROM testing.test_definitions AS definition
JOIN catalog.common_controls AS control ON control.id = definition.common_control_id
JOIN test_review_checklist_plan AS plan ON plan.control_key = control.control_key
WHERE definition.status = 'active'
  AND NOT EXISTS (
      SELECT 1
      FROM testing.test_definition_revisions AS revision
      WHERE revision.test_definition_id = definition.id
  );

-- A latest revision referenced by a test run keeps its historical contract:
-- publish a successor that carries every other field over unchanged.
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
    JOIN test_review_checklist_plan AS plan ON plan.control_key = control.control_key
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
       changed.method,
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

-- Unused latest revisions are corrected in place.  The preceding INSERT means
-- referenced revisions are no longer the latest revision here.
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
    JOIN test_review_checklist_plan AS plan ON plan.control_key = control.control_key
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
