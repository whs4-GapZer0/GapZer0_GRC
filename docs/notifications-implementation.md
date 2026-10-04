# 공통 알림 (2026-10-04)

## 범위
- 저장된 검증 실패 → 통제 담당자 (미지정 시 인스턴스 담당자)
- 증적 제출 요청 → 요청의 담당자
- 검토 가능한 새 증적 버전 → 지정 검토자 (미지정 시 증적 소유자)
- 반려 또는 추가 정보 요청 → 해당 버전 제출자

기한 알림, 승인 완료, 담당자 변경 알림, 이메일/외부 발송은 포함하지 않는다.
`read_at`은 알림 확인 상태일 뿐이다. 증적 검토·과제·예외·시험 상태를 바꾸지 않는다.

## 저장과 API
`0036_business_notifications.sql`을 먼저 적용한다. workflow.notifications와 인덱스,
4종 업무 테이블의 트랜잭션 종료 시 실행되는 알림 트리거를 추가한다.
원래 업무 저장이 취소되면 알림도 취소된다. 자동 수집 결과와 수동 결과 모두
저장된 failed 시험에 한해 알린다. 화면 조회나 실패하지 않은 결과는 알림을 만들지 않는다.
같은 수신자·이벤트 종류·원본 ID는 중복되지 않는다. 별개의 실패 시험은 새 알림이다.
검토 알림은 같은 트랜잭션에서 이미 검토된 버전과 검토자 없는 자동 수집 증적을 제외한다.
이전 기록을 대량 소급 생성하지 않는다. 적용 후 발생한 이벤트부터 생성된다.

- GET /api/v1/notifications?filter=all|unread&limit=20&before=<cursor>
- POST /api/v1/notifications/{id}/read
- POST /api/v1/notifications/read-all (JSON: {"through_id":"목록에서 받은 값"})

조회/읽음은 서버가 확인한 현재 사용자만 대상이다. 다른 수신자의 ID는 404.
쓰기에는 기존 세션 및 same-origin 보호가 적용된다. 모두 읽음은 응답에 포함된
ID 경계까지 처리하므로 이후 새 ID로 도착한 알림은 미읽음으로 남는다.

## 공통 UI
모든 AppShell 상단 검색 옆 종 버튼. 미읽음 100건 이상은 99+.
최근순 20건, 더 보기, 전체/읽지 않음, 모두 읽음, 로딩/빈 목록/오류/재시도.
알림을 열 때와 창으로 돌아올 때 갱신하고, 닫혀 있는 동안 보이는 창에서는 60초마다 갱신.
링크 클릭 시 읽음 저장 성공 후 이동. 실패 시 화면에 남아 재시도한다.
증적 요청/버전 링크는 대상 항목을 강조한다. 외부 메시지는 발송하지 않는다.

## 적용
최신 main에 패치를 반영한 뒤 테스트하고 PR을 만든다.
운영 배포 전에 기존 배포 절차의 migrate로 새 마이그레이션을 적용한다.
DB 작업은 이 구현에서 수행하지 않았으며 로컬 테스트 DB만 사용했다.
기존 SQLite 간이 데모는 이 PostgreSQL 알림 기능을 제공하지 않는다.
로컬 실데이터 검증은 PostgreSQL 환경을 사용한다.

## 검증
BE: FRAMEWORK_TEST_ADMIN_DSN을 폐기 가능한 loopback PostgreSQL로 지정하고
PYTHONPATH=BE;BE/tests 환경에서 python -m unittest test_notifications.NotificationTest test_app -v.
9개 알림 통합 테스트: 4종 생성/수신자/원본 링크, 읽음-업무 분리,
수신자 격리/인증/Origin, 트랜잭션 취소, 자동 검토 제외, pending→available,
페이지네이션/모두 읽음 경계, 요청 초안 활성화/중복 방지, 담당자 상속.
FE: tsc --noEmit --incremental false 및 변경된 컴포넌트 ESLint.
FE dev 서버 localhost:5186에서 node tests/browser-notifications.mjs.
Playwright는 PLAYWRIGHT_MODULE로 외부 설치 경로도 지정할 수 있다.
브라우저 테스트는 가상 API를 사용하며 운영 사이트나 운영 데이터를 건드리지 않는다.
