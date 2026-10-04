# 업무 감사 기록

업무 수행·결정의 이력이며 HTTP 요청·오류 로그와 별개다.
새 조회는 성공 업무 이벤트를 만들거나 기존 기록을 변경하지 않는다.

## 기록 범위

| 업무 | 기록 |
| --- | --- |
| 담당자 인계 | 수행자·시각·대상·이전 담당자·새 담당자 |
| 증적 업로드·새 버전 | 수행자·시각·증적 버전 ID·증적 이름 |
| 증적 제출 요청 | 요청자·시각·요청 ID·제목·소속 인스턴스 |
| 증적 승인·반려·보완 요청 | 수행자·시각·버전 ID·검토 결정 |
| 증적 검토자 변경 | 수행자·이전 검토자·새 검토자 |
| 기존 증적 제출 | 제출자·시각·제출 요청 |

## 저장과 무결성

[업무 감사 모듈](../BE/gapzero/business_audit.py)은 기존 `audit.audit_events`와
`workflow.assignment_events`를 이용한다. 새 테이블에 성공 업무를 복제하지 않는다.
증적 서비스의 `_audit`는 `record_event`에 위임하고 기존 중복 요청 방지 정책을 유지한다.

감사 이벤트는 업무 성공과 같은 트랜잭션에서 저장한다.
업무 저장이 취소되면 성공 감사 이벤트도 취소된다.
담당자 인계는 변경 전후와 수행자를 assignment_events에 남긴다.

## 조회 API

`GET /api/v1/business-audit`는 읽기 전용이며 수정·삭제 API를 제공하지 않는다.
필터는 `instance_id`, `actor_id`, `action`, `limit`(1~100), `cursor`다.
발생 시각·고유 이벤트 ID 역순이고 `next_cursor`로 다음 페이지를 조회한다.
예: `/api/v1/business-audit?action=evidence.reviewed`.

조회 권한은 [현행 SAML·담당자 정책](saml-assignee-authorization.md)을 따른다.
현재 한 회사 내부 서비스의 로그인 사용자가 업무 기록을 조회한다.

응답은 `actor`, `occurred_at`, `action`, `instance`, `subject`, `details`를 포함한다.
표시명·대상 이름은 현재 디렉터리 값이고 당시 신원은 저장된 ID로 추적한다.
원본 감사 JSON의 저장소 경로·외부 URL·자유 입력 의견은 통합 조회에 노출하지 않는다.
원본 증적·리뷰 이력 데이터는 기존 테이블에서 유지한다.

## 적용과 검증

기존 테이블을 이용하므로 이 조회 기능을 위한 새 마이그레이션은 없다.
현재 handler와 [OpenAPI](gapzero-openapi-v1.yaml)에 `listBusinessAudit`가 등록돼 있으며,
별도 감사 조회 화면은 이 모듈의 구현 범위에 포함되지 않는다.

[test_business_audit.py](../BE/tests/test_business_audit.py)는 실제 로컬 PostgreSQL에서
기록·담당자 인계·검토 중복·트랜잭션 취소·권한·필터·페이지네이션을 검증한다.
[BE 안내](../BE/README.md#schema-compatibility-and-integration-tests)의 폐기 가능한 DB를 준비하고 실행한다.

## 한계

이 구현은 임의 DB 관리자에 대한 변조 방지나 외부 불변 보관까지 보장하지 않는다.
업무 감사 이력·운영 요청 로그·S3 원본 보존 정책은 각각 확인해야 한다.
