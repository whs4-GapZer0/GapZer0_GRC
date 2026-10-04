# 업무 감사 기록 — 운영 요청 로그와 별도

## 무엇을 남기나
| 업무 | 기록 |
|---|---|
| 담당자 인계 | 변경 수행자, 시각, 대상, 이전 담당자, 새 담당자 |
| 증적 업로드·새 버전 | 수행자, 시각, 증적 버전 ID, 증적 이름 |
| 증적 제출 요청 | 요청자, 시각, 요청 ID·제목, 소속 인스턴스 |
| 증적 승인·반려·보완 요청 | 검토 수행자, 시각, 버전 ID, accepted/rejected/needs_information |
| 증적 검토자 변경 | 수행자, 이전·새 검토자 |
| 기존 증적 제출 | 제출자, 시각, 제출 요청 |

새 모듈은 BE/gapzero/business_audit.py이다. HTTP 요청·오류 로깅 파일은 그대로 유지한다.

## 저장 방식
기존 audit.audit_events와 workflow.assignment_events가 이미 업무 성공과 같은
트랜잭션 안에서 기록하므로 새 테이블에 복제하지 않는다. 기존 증적 서비스의
_audit는 별도 모듈의 record_event로 위임한다. 실패하거나 DB 저장이 취소되면
성공 감사 이벤트도 취소된다. 업무 API가 제공하는 중복 요청 방지 정책도 유지한다.
담당자 인계는 기존 assignment_events에 변경 전후와 수행자를 저장한다.
기존 기록도 조회 가능하며, 새로운 조회 요청 자체는 감사 이벤트를 만들지 않는다.

## 조회
로그인 후 GET /api/v1/business-audit.
필터: instance_id, actor_id, action, limit(1~100), cursor.
페이지는 발생 시각과 고유 이벤트 ID의 역순이다. next_cursor로 다음 페이지 조회.
예: /api/v1/business-audit?action=evidence.reviewed
기존 정책에 따라 한 회사의 로그인 사용자가 업무 기록을 조회한다.
이 API는 읽기 전용이며 기록 수정·삭제 기능은 제공하지 않는다.
임의 DB 관리자에 대한 변조 방지/외부 불변 보관까지 구현한 것은 아니다.

응답에는 actor(수행자 ID·표시명), occurred_at(시각), action(업무),
instance(소속), subject(대상), details(결정/변경 전후 ID)가 있다.
표시명과 대상 이름은 현재 디렉터리 값이며, 당시 신원은 저장된 ID로 추적한다.
원본 감사 JSON의 저장소 경로, 외부 URL, 자유 입력 의견은 통합 조회에 노출하지 않는다.
원본 증적·리뷰 이력 데이터는 기존 테이블에서 그대로 유지된다.

## 적용과 검증
기존 DB 테이블을 이용하므로 새 마이그레이션은 없다.
앱의 HANDLERS와 OpenAPI에 listBusinessAudit를 등록했다. 화면은 이번 범위에 없다.
BE/tests/test_business_audit.py는 실제 로컬 PostgreSQL에서 기록·담당자 인계·검토
중복 방지·취소·권한·필터·페이지네이션을 검증한다.
별도 제공 business-audit.patch는 앞서 작성한 요청 로깅 변경 이후 상태를 기준으로
이 업무 감사 변경만 담고 있다. 기존 작업을 덮어쓰거나 자동 커밋하지 않는다.
