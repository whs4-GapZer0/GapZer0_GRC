> 2026-09-27 Sprint 1 전용 버전: 실행 방법과 현재 구현 범위는 [Sprint 1 안내](sprint1-guide.md)를 먼저 확인하세요.

# Instance 및 개선과제·예외 — 로컬 구현 점검

## 실행 진입점과 기존 구현

이 프로젝트에는 단일 main() 함수가 없다. FE는 app/page.tsx의 Home 및 각 app 하위 page.tsx,
BE는 app.py의 create_app()과 wsgi.py가 진입점이다. 이 점검은 제공된 로컬 폴더 기준이며 원격 main 브랜치와 비교하지 않았다.

| 요구사항 | 기존 상태 | 이번 로컬 구현 |
|---|---|---|
| 법인·서비스·시스템 Instance 목록 | mock 목록, 유형/담당자/검색 필터 구현 | 유지 |
| Instance별 Common Control 목록 및 상세 이동 | /instances/[instanceId] → /control-items/[itemId] 구현 | 도메인/시험결과/검색 필터, Fail 개선과제·Gap 등록 연결 |
| Fail/Gap에서 개선과제 생성 | 개선 화면은 고정 mock, 버튼은 문구만 변경 | Instance Control 참조, 담당자/기한/발견 근거 저장, 중복 활성 과제 차단 |
| 조치 내용·근거 및 재검증 | 미구현 | 조치/증적 참조 저장 → 재시험 대기 → Pass/Fail 기록 → 종결 |
| 위험수용·보상통제 예외 | 정적 표시 | 요청/승인/반려, 승인자·만료일·근거·처리 이력 |
| 만료 알림·재검토 강제 | 고정 “3건” 표시 | 현재 날짜로 산출, 담당자/승인자 표시, 재검토 근거 및 새 만료일 검증 |
| DB·실제 API | BE 모든 업무 API 501 | 기존 API 유지; 이번 데이터는 브라우저 localStorage |
| Instance 하위 ERD | 전체 시스템 설계 문서 있음 | 아래에 담당 범위 집중 ERD 및 제약 명시 |

## 확인 방법

FE에서 npm ci 후 npm run dev. http://localhost:5173/instances 에서:
1. Instance 선택 → Common Control의 Fail 필터 → Fail 개선과제 버튼.
2. 담당자/기한/사유/시험 근거를 입력하고 생성. 새로고침 후 유지되는지 확인.
3. 예외 사유, 승인자, 오늘~7일 이내 만료일을 입력하고 요청. 승인 근거 입력 후 로컬 승인.
4. 만료 알림에 담당자/승인자가 표시된다. 재검토 근거와 7일 이후 새 만료일로 재승인하거나 개선 재개.
5. 조치 내용/근거 입력 → 재시험 요청 → 결과 근거를 입력하고 Pass → 종결.
6. Fail 결과를 기록하면 개선 진행으로 복귀. Pass 전 또는 활성 예외가 있으면 종결 불가.
7. 서로 다른 Instance의 통제에서 생성하여 필터/상세 링크가 분리되는지 확인.

자동 검증: npm run test:workflow, npx tsc --noEmit --incremental false, npm run lint, npm run build.
실행 결과는 작업 완료 메시지에 별도로 기록한다.

## 메인 대시보드 연결 보완 (2026-09-27)

- `/`에서 인스턴스를 선택하면 운영 요약과 작업 목록에 해당 인스턴스의 로컬 과제만 집계한다. `closed`를 제외하고 승인된 예외가 있는 과제도 미완료에 포함한다.
- 미완료 개선과제 카드는 `/improvements?instance={instanceId}&filter=open`으로 이동한다. 개별 작업은 `/improvements?instance={instanceId}&issue={issueId}`로 이동해 해당 과제를 선택한다.
- 실패한 통제의 검토 작업과 이미 등록된 개선과제는 별개다. 대시보드 조회만으로 과제를 자동 생성하거나 시험 결과를 변경하지 않는다.
- 승인된 예외는 만료일을 작업 기한으로 사용한다. 다른 과제는 `dueOn`을 사용하며 기한 초과 → 오늘부터 7일 이내 → 실패 결과 검토 → 그 외 순서로 표시한다. 기한 없는 작업은 전체 목록에만 포함한다.
- 로컬 저장소 오류 시 미완료 과제 수는 `—`로 표시하고 작업 목록이 불완전함을 알린다. 브라우저 저장소는 팀 전체의 운영 DB나 로그인 사용자별 수신함이 아니다.
- 대시보드 선택 저장 키는 `gapzero.dashboard.instance.v1`이며 기존 과제 저장 키와 분리되어 있다. 첫 방문에는 미선택이고 현재 인스턴스 목록에 있는 마지막 선택만 복원한다.
- 과제 생성·수정은 기존 로컬 워크플로를 사용한다. AI 기능, 알림 시스템, 전역 용어 통일이나 서버 집계 API는 이번 보완에 포함하지 않는다.

### 추가 확인 절차

1. `/`에서 인스턴스 미선택 안내를 확인하고 인스턴스를 선택한다. 새로고침 후 선택이 복원되는지 확인한다.
2. 미완료 개선과제 카드를 눌러 인스턴스 및 미완료 필터가 적용되는지 확인한다.
3. 기존 워크플로에서 과제를 생성한 뒤 대시보드로 돌아와 건수와 작업을 확인한다. 다른 인스턴스로 전환하면 해당 과제가 제외되어야 한다.
4. 작업을 눌러 해당 과제 상세로 이동하고, 종결 후 대시보드로 돌아왔을 때 미완료 집계에서 제외되는지 확인한다.
5. 승인된 예외의 만료일, 전체/기한 초과/7일 이내 및 유형 필터를 확인한다. 이 목록은 이메일·푸시 알림 발송을 의미하지 않는다.

대시보드 자동 검증: FE 디렉터리에서 `node --experimental-strip-types --test tests/dashboard-model.test.mjs`.

기록된 검증 결과는 대시보드 집계 6개 및 기존 워크플로 7개 테스트, TypeScript 검사, ESLint, 프로덕션 빌드 통과다. 브라우저에서는 인스턴스 선택·복원·전환, 기한 필터, 미완료 과제 필터 이동, 시험 결과·증적·매핑 상세 연결과 390px·768px·1440px 화면을 확인했다. 위 추가 확인 절차의 과제 생성부터 종결까지 대시보드 연계 전 과정을 새로 수행했다는 의미는 아니다.

현재 대시보드의 섹션·지표·데이터 출처는 [운영 대시보드 구현](./grc-operations-dashboard-implementation.md), 공통 UI는 [레이아웃·디자인 시스템](./grc-operations-dashboard-design-system.md), 운영 전환 기준은 [상용화 구현 안내](./gapzero-production-implementation-guide-v1.md)를 참고한다.

## 로컬 저장 모델과 범위

저장 키: gapzero.local-workflow.v1. Issue 배열 안에 현재 예외와 append-only 처리 이력을 보관한다.
읽기 시 Zod 형식 검증. 손상되거나 저장 권한이 없으면 오류를 표시하고 덮어쓰지 않는다.
저장 실패 시 성공 메시지를 띄우지 않는다. 다른 탭의 storage 이벤트를 구독하고 변경 직전 최신 데이터를 읽는다.
다만 localStorage에는 트랜잭션/서버 잠금이 없어 정확히 동시인 다중 탭 쓰기까지 보장하지 않는다.

한국 시간 날짜 기준: 만료일까지 유효, 다음 날부터 만료. 7일 이내는 재검토 대상.
페이지를 여는 시점 및 열린 동안 30초마다 상태를 갱신한다.
알림은 페이지 내 표시이며 페이지가 닫혀 있을 때 발송되는 이메일/푸시가 아니다.
알림 대상은 등록한 담당자와 승인자이며, 로그인 사용자별 수신함은 아직 없다.

승인/재시험 결과는 로컬 시뮬레이션이다. 실제 권한 분리나 시험 실행을 증명하지 않는다.
mock의 Instance 준수율/시험 통계를 변경하지 않는다. 새 Instance 생성 다이얼로그,
증적 저장소, 기존 통제 상세 화면의 다른 mock 액션은 이번 범위 밖이다.
이번 구현은 아래 운영 ERD를 DB에 적용하는 마이그레이션이 아니다.

## Instance 하위 데이터 ERD (운영 구현 제안)

기존 docs/gapzero-grc-rds-table-view-design.md의 영역 구분에 맞춘 논리 관계다.
아래 PK/FK는 관계 설명용이며 기존 전체 스키마의 최종 물리 컬럼과 마이그레이션 시 맞춰야 한다.

```mermaid
erDiagram
    ACTOR ||--o{ INSTANCE : owns
    INSTANCE o|--o{ INSTANCE : parent
    INSTANCE ||--o{ INSTANCE_CONTROL : provisions
    COMMON_CONTROL ||--o{ INSTANCE_CONTROL : applies
    ACTOR ||--o{ INSTANCE_CONTROL : responsible
    INSTANCE_CONTROL ||--o{ TEST_RUN : tested
    INSTANCE_CONTROL ||--o{ CONTROL_EVIDENCE_LINK : uses
    EVIDENCE_ASSET ||--o{ EVIDENCE_VERSION : versions
    EVIDENCE_ASSET ||--o{ CONTROL_EVIDENCE_LINK : linked
    TEST_RUN ||--o{ TEST_RUN_EVIDENCE : records
    EVIDENCE_VERSION ||--o{ TEST_RUN_EVIDENCE : pinned
    INSTANCE_CONTROL ||--o{ ISSUE : has
    TEST_RUN o|--o{ ISSUE : failure_source
    ISSUE ||--o{ REMEDIATION : actions
    ISSUE ||--o{ ISSUE_EVIDENCE_LINK : supports
    EVIDENCE_VERSION ||--o{ ISSUE_EVIDENCE_LINK : pinned
    ISSUE ||--o{ EXCEPTION : requests
    EXCEPTION ||--o{ EXCEPTION_DECISION : decisions
    EXCEPTION ||--o{ NOTIFICATION : expiry
    ACTOR ||--o{ NOTIFICATION : receives
    ACTOR ||--o{ EXCEPTION_DECISION : approves
    TEST_RUN o|--o{ REMEDIATION : retest

    INSTANCE {
        string id PK
        string parent_id FK
        string owner_id FK
        string name
        string type
        string status
    }
    COMMON_CONTROL {
        string id PK
        string control_key UK
        string title
        string domain
    }
    INSTANCE_CONTROL {
        string id PK
        string instance_id FK
        string common_control_id FK
        string owner_id FK
    }
    TEST_RUN {
        string id PK
        string instance_control_id FK
        string judgment
        datetime completed_at
    }
    ISSUE {
        string id PK
        string instance_control_id FK
        string source_test_run_id FK
        string owner_id FK
        string source_kind
        string gap_reference
        date due_on
        string state
    }
    REMEDIATION {
        string id PK
        string issue_id FK
        string retest_run_id FK
        string action_description
        datetime completed_at
    }
    EXCEPTION {
        string id PK
        string issue_id FK
        string kind
        string rationale
        string approver_id FK
        date expires_on
        string state
    }
    EXCEPTION_DECISION {
        string id PK
        string exception_id FK
        string actor_id FK
        string decision
        string rationale
        date old_expires_on
        date new_expires_on
        datetime decided_at
    }
    NOTIFICATION {
        string id PK
        string exception_id FK
        string recipient_id FK
        date expires_on
        string event_kind
        datetime delivered_at
    }
    EVIDENCE_ASSET {
        string id PK
        string owner_instance_id FK
    }
    EVIDENCE_VERSION {
        string id PK
        string evidence_asset_id FK
        int version_no
        string storage_reference
    }
    CONTROL_EVIDENCE_LINK {
        string id PK
        string instance_control_id FK
        string evidence_asset_id FK
        string snapshot_version_id FK
    }
    TEST_RUN_EVIDENCE {
        string test_run_id PK,FK
        string evidence_version_id PK,FK
    }
    ISSUE_EVIDENCE_LINK {
        string issue_id PK,FK
        string evidence_version_id PK,FK
        string purpose
    }
    ACTOR {
        string id PK
        string display_name
    }
```

### DB/API에서 보장할 제약

- Instance와 Common Control은 N:M이며 INSTANCE_CONTROL이 연결 엔티티.
  UNIQUE(instance_id, common_control_id). 모든 하위 업무는 공통통제 원본 ID 대신 Instance Control ID를 참조.
- 실패 시험 기반 Issue의 source_test_run_id는 같은 Instance Control의 failed 시험이어야 한다.
  Gap은 gap_reference 필수. 발견 근거를 사용자 문자열로 받는 현재 로컬 모델은 운영 시 실제 FK로 전환한다.
- Issue.owner_id / Instance.owner_id / Exception.approver_id는 ACTOR FK.
  Instance 범위 접근 권한과 승인 권한은 서버에서 검증.
- Evidence Version은 불변. 시험·조치 근거는 최신 자산 대신 특정 버전 참조를 보존.
- Issue 종결은 같은 통제에 대한 조치 이후의 재시험 Pass, 검증된 조치, 근거 버전,
  활성/승인 대기 예외 없음 조건을 단일 트랜잭션에서 확인한다.
- 예외 결정은 append-only. 만료는 자동 준수 처리하지 않는다.
  재승인에는 재검토 근거, 승인자, 새 만료일을 기록.
- NOTIFICATION은 UNIQUE(exception_id, recipient_id, expires_on, event_kind)로 중복 발송 방지.
  담당자와 승인자가 같으면 수신자는 하나로 합친다. outbox/재시도로 발송 실패를 처리한다.
- 동시 갱신은 record_version/If-Match 등 낙관적 잠금으로 보호한다.

## 앞으로 해야 할 작업

1. BE app.py의 501 핸들러를 실제 서비스/저장소로 교체. 기존 OpenAPI 응답·오류 계약 준수.
2. RDS 스키마/마이그레이션, 실제 시험 및 증적 버전 FK, Instance 생성 시 통제 자동 생성 트랜잭션.
3. FE api-instance-service.ts의 mock을 실제 API로 교체; 로컬 workflow 저장소도 API로 대체.
4. 로그인/역할/Instance별 접근 제한 및 승인자 권한 분리. 서버 기반 감사 로그.
5. 만료 스케줄러 + 수신함/메일 전달. 서버 시각 기준으로 재검토/종결 제한.
6. 실제 시험 결과와 준수율 동기화. 배포 DB 대상으로 계약·통합·동시성 테스트.

이 작업에서는 커밋, 푸시, 원격 저장소 변경, 배포를 수행하지 않는다.

## 로컬 검증 기록 (2026-09-26)

- 상태 전이·날짜 경계·중복 방지·저장 형식 테스트 7개 통과.
- TypeScript 검사, ESLint, vinext 프로덕션 빌드 통과.
- Chrome 실제 브라우저: 목록 → Instance → Fail 필터 → 과제 생성 → 새로고침 복원 →
  예외 요청/승인 → 만료 알림 → 개선 재개 → 조치 저장 → 재시험 Pass → 종결 → 새로고침 복원 통과.
- 데스크톱 1440px, 모바일 390px 스크린샷 검토. 모바일 가로 넘침 검사 통과.
- 브라우저 테스트는 임시 프로필에서 실행하므로 사용자의 브라우저에 테스트 과제를 남기지 않는다.

브라우저 테스트 소스: FE/tests/browser-workflow.mjs.
로컬 개발 서버와 Chrome이 실행 가능한 환경에서 FE 디렉터리를 기준으로
node tests/browser-workflow.mjs를 실행한다. Playwright가 별도 설치되어 있으면
PLAYWRIGHT_MODULE 환경 변수에 해당 패키지의 절대 경로를 지정한다.
Playwright는 앱 실행에 필요한 의존성이 아니므로 package.json에 추가하지 않았다.
검증 이미지: output/local-workflow-desktop.png, output/local-workflow-mobile.png.


## 최신 main 병합 범위

메인 대시보드 및 통제별 증적·검증 화면을 유지하고 Issues·History를 DB API에 연결했습니다. DB에서 생성한 통제의 이전·다음 이동과 대시보드 목록은 페이지를 모두 조회합니다. 메인 대시보드의 개선과제·예외 집계는 팀원의 기존 localStorage 방식이므로 DB 개선·예외 화면과 동기화되지 않습니다. 해당 집계의 API 전환은 별도 연동 사항입니다. 공통 알림 UI는 포함하지 않습니다.
