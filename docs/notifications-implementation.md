# 공통 업무 알림

저장된 업무 이벤트를 현재 수신자의 알림함에 표시한다.
알림 읽음은 업무 완료가 아니며 증적·과제·예외·시험 상태를 바꾸지 않는다.

## 지원 범위

| 이벤트 | 수신자 |
| --- | --- |
| 저장된 검증 실패 | 통제 담당자. 미지정 시 인스턴스 담당자 |
| 증적 제출 요청 | 요청 담당자 |
| 검토 가능한 새 증적 버전 | 지정 검토자. 미지정 시 증적 소유자 |
| 반려·추가 정보 요청 | 해당 버전 제출자 |

기한 알림·승인 완료·담당자 변경 알림·이메일/외부 발송은 지원 범위가 아니다.
이전 Sprint 1 문서의 “공통 알림 제외”는 현재 구현 상태를 설명하지 않는다.

## 저장과 API

[0036 migration](../database/migrations/0036_business_notifications.sql)을 먼저 적용한다.
`workflow.notifications`, 인덱스와 업무 트랜잭션 종료 시 실행되는 알림 트리거를 사용한다.
원래 업무가 취소되면 알림도 취소된다.
자동·수동 모두 저장된 failed 시험만 알림을 만들며 화면 조회·다른 결과는 만들지 않는다.

같은 수신자·이벤트 종류·원본 ID는 중복되지 않는다. 별개의 실패 시험은 새 알림이다.
검토 알림은 같은 트랜잭션에서 이미 검토된 버전과 검토자 없는 자동 수집 증적을 제외한다.
마이그레이션 적용 이전 기록을 대량 소급 생성하지 않는다.

| 메서드·경로 | 역할 |
| --- | --- |
| `GET /api/v1/notifications?filter=all\|unread&limit=20&before=<cursor>` | 현재 사용자 알림 목록 |
| `GET /api/v1/notifications/unread-count` | 현재 사용자 미읽음 건수 |
| `POST /api/v1/notifications/{id}/read` | 해당 알림 읽음 |
| `POST /api/v1/notifications/read-all` | 본문 `{"through_id":"목록에서 받은 값"}`의 경계까지 읽음 |

조회·읽음은 서버가 확인한 현재 사용자만 대상이며 다른 수신자의 ID는 404다.
쓰기는 기존 세션·same-origin 보호를 적용한다.
모두 읽음의 ID 경계 이후 도착한 알림은 미읽음으로 남긴다.
정확한 응답 계약은 [OpenAPI](gapzero-openapi-v1.yaml)를 확인한다.

## 공통 UI

모든 AppShell 상단 검색 옆의 종 버튼으로 진입한다.
미읽음 100건 이상은 99+로 표시한다.
최근순 20건·더 보기·전체/미읽음·모두 읽음과 로딩·빈 목록·오류·재시도를 제공한다.

알림을 열 때와 창으로 돌아올 때 갱신한다. 패널이 닫혀 있어도 보이는 창에서는 60초마다 갱신한다.
링크 선택은 읽음 저장 성공 뒤 이동하고 실패 시 재시도할 수 있도록 현재 화면에 남는다.
증적 요청·버전 링크는 대상 항목을 강조한다. 외부 메시지를 발송하지 않는다.

## 적용과 검증

DB 마이그레이션과 BE·FE의 같은 릴리스를 적용하고 기존 배포 절차의 migrate를 사용한다.
SQLite 간이 데모는 이 PostgreSQL 알림 기능을 제공하지 않는다.
실제 운영 DB 적용·배포 여부는 운영 담당자가 확인한다.

폐기 가능한 loopback PostgreSQL에 `FRAMEWORK_TEST_ADMIN_DSN`을 설정한 후 저장소 루트에서:

```powershell
$env:PYTHONPATH = 'BE;BE/tests'
BE/.venv/Scripts/python.exe -m unittest test_notifications.NotificationTest test_app -v
```

[test_notifications.py](../BE/tests/test_notifications.py)는 이벤트 생성·수신자·원본 링크,
읽음/업무 분리·수신자 격리·인증/Origin·취소·자동 검토 제외·페이지와 모두 읽음 경계를 검사한다.
FE 타입·lint·빌드를 실행하고 `FE/tests/browser-notifications.mjs`로 브라우저 흐름을 확인한다.
브라우저 검사는 가상 API를 사용하므로 운영 서비스·데이터 검증을 대신하지 않는다.
Playwright 외부 설치 경로는 `PLAYWRIGHT_MODULE`로 전달할 수 있다.
