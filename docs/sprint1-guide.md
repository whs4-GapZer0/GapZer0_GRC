# Sprint 1 전용 소스 안내

작업 위치: `C:/Users/nadoa/Downloads/GapZer0_GRC-instance-issues-exceptions`.
사용자가 제공한 최신 ZIP에 Sprint 1 담당 기능과 통합 오류 수정을 적용한 버전이다.
Sprint 2 공통 알림 UI는 포함하지 않는다. 이전 통합 폴더와 ZIP은 별도로 보존했다.
이 폴더는 main 16e857a 기반의 codex/sprint1-only 브랜치이다. 커밋·푸시·운영 배포는 수행하지 않았다.

## 포함된 Sprint 1 담당 기능

- Instance 목록의 DB 조회·생성, 이름 검색·유형 필터, 담당자 열 제거.
- published Common Control 기준 Instance Control 일괄 생성, 도메인별 집계·최신 Fail 상위 5개, 상세 이동.
- 개선과제·예외 목록/상세/등록, 개선↔예외 전환 API 연결.
- 검증 경고의 alert_id와 instance_control_id 자동 연결 및 서버 소속 검증.
- 통제 상세의 Issues·History 실제 DB 연결.
- 개선·예외 페이지 안의 예외 만료·7일 이내 만료/재검토 대상 안내.
- 로그인·실제 DB 스키마·SSR 쿠키 전달·로컬 개발 프록시의 통합 오류 수정.

새 업데이트의 사용자 프로필과 증적 화면 등 기존 팀원 코드는 유지했다. Overview, Evidence, Test & Review의 담당 기능을 새로 구현한 것으로 간주하지 않는다.

## 제외된 Sprint 2 기능

- 상단 종 아이콘의 공통 알림 목록과 미확인 수.
- 여러 기능의 알림 취합, 유형/읽지 않은 알림 필터.
- 읽음 처리 및 sessionStorage 읽음 상태.
- 공통 알림의 주기적 조회와 알림 클릭용 과제 바로가기 연결.
- 공통 알림 컴포넌트/데이터 가공 코드/전용 단위·브라우저 테스트 및 실행 스크립트.

제외 파일: `FE/components/notification-center.tsx`, `FE/lib/notifications.ts`, `FE/tests/notifications.test.mjs`, `FE/tests/browser-notifications.mjs`.

`grc-workflow-changed` 이벤트는 과제 저장 후 History 갱신에도 사용하므로 유지했다. 이 이벤트 자체는 공통 알림이 아니다.
페이지의 만료 안내는 서버가 반환한 `expiry_state`를 사용하며 별도 공통 알림 계산·읽음 상태를 두지 않는다.

## ZIP 기반 원본 검증 기록 (최신 main 병합 전)

- FE 타입 검사·lint·build 통과.
- 기존 업무 단위 테스트 8건 통과.
- 브라우저: Instance 생성/121개 통제, 필터, 경고 ID 자동 입력, 개선→예외→개선 전환, 예외 만료 안내, 이력 유지, Instance 격리, 모바일 확인 통과.
- 브라우저: 로컬 로그인 404 없음, 새 증적 탭 유지, 헤더 공통 알림 없음, 대시보드에서 알림용 issues/exceptions 조회 없음 확인.
- BE 실행 코드·API 계약·DB migration은 앞서 PostgreSQL 포함 61건을 통과한 통합본과 동일함을 파일 대조했다. 이번 변경은 FE 범위 분리이며 운영 RDS에 적용하지 않았다.

## 로컬 실행

저장소 루트에서 실행한다. 처음에는 의존성을 준비한다.

```powershell
cd "C:\Users\nadoa\Downloads\GapZer0_GRC-instance-issues-exceptions"
py -m venv BE/.venv
BE/.venv/Scripts/python.exe -m pip install -r BE/requirements-dev.txt
cd FE
npm.cmd ci --ignore-scripts
cd ..
```

첫 번째 PowerShell 창 (저장소 루트):
```powershell
BE/.venv/Scripts/python.exe BE/local_run.py --port 5020 --db BE/instance/local-grc.sqlite3
```

두 번째 PowerShell 창 (저장소 루트):
```powershell
cd FE
$env:GRC_API_ORIGIN = "http://127.0.0.1:5020"
npm.cmd run dev -- --port 5180
```

http://localhost:5180/instances 에서 확인한다. 종료는 각 창에서 Ctrl+C, 일괄 작업 종료 질문에는 Y.

테스트 담당자 ID: `100000000001`. Instance 생성 후 통제 121개를 확인한다.
개선과제 등록은 기존 고객 서비스 A의 미처리 Fail 통제에서 진행한다. 재검토일을 오늘+2일, 만료일을 오늘+5일로 지정하면 페이지 안의 만료 안내를 확인할 수 있다.
새 Instance에는 실제 실패 시험이 없으므로 검증 경고가 없는 것이 정상이다.

```powershell
# FE
npx.cmd tsc --noEmit --incremental false
npm.cmd run lint
npm.cmd run test:workflow
npm.cmd run build
# BE
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
PostgreSQL 통합 테스트는 별도 로컬 테스트 서버와 FRAMEWORK_TEST_ADMIN_DSN 설정이 있을 때만 실행한다. 설정하지 않으면 해당 6건은 건너뛴다.

## DB 및 운영 적용 범위

`database/migrations/0005_workflow_api_integration.sql`은 실제 catalog/grc/workflow 테이블에 필요한 필드를 추가하고 `workflow_api` 호환 뷰로 업무 API를 연결한다. 운영 업무 테이블을 별도로 복제하지 않는다.
SAML로 확인한 이메일을 `iam.users` 디렉터리에 연결한다. 로그인 사용자는 전체 업무를 조회하고, 실행은 앱의 현재 업무 담당자로 판단한다. 별도 관리자 우회 권한은 없다. 상세 정책과 migration 0026 적용 순서는 [SAML·담당자 권한 안내](saml-assignee-authorization.md)를 참고한다.
현재 실제 스키마는 단일 workspace 구조다. 실제 테넌트 전환에 연결되지 않았던 workspace 선택 예시 UI는 제거했다. 대시보드의 조회 대상은 인스턴스 선택으로 지정한다.
운영에서는 새 migration과 업무 담당자 지정이 필요하다. 실제 SAML 왕복 로그인, RDS 적용, Docker 배포는 별도 검증 대상이다.
재시험·승인·종결 API와 다른 담당자의 증적/시험 데이터 연동은 기존 담당 범위로 남긴다. 예외 요청 등록을 승인 완료로 취급하지 않는다.

## 주요 ERD 관계

```mermaid
erDiagram
    iam_users ||--o{ grc_instances : owns
    grc_instances ||--o{ grc_instance_controls : contains
    catalog_common_controls ||--o{ grc_instance_controls : applies
    grc_instance_controls ||--o{ workflow_verification_alerts : warns
    workflow_verification_alerts o|--o| workflow_issues : links
    workflow_issues ||--o{ workflow_exceptions : requests
    grc_instance_controls ||--o{ workflow_control_events : records
```

## Git 반영

사용자의 최신 Git 저장소에서 별도 브랜치에 변경 파일을 검토해 반영한다. 변경 목록은 `sprint1-files.md`를 참고한다. 기존 저장소 전체를 덮어쓰지 않는다.
`.git`, `.env`, `.venv`, node_modules, 로컬 DB, 테스트 스크린샷은 업로드하지 않는다.

## 최신 main 병합 검증

- 타입 검사, ESLint, 워크플로·대시보드 단위 테스트 14건 통과.
- 빌드는 첫 실행의 산출물 생성 후 Windows libuv 종료 오류가 발생했으나 재실행은 exit 0으로 완료.
- BE 61건 중 55건 통과, PostgreSQL 설정이 필요한 6건은 건너뜀. 운영 DB 검증이 아님.
- 브라우저 업무 흐름 및 기존 증적 탭·로컬 인증·공통 알림 제외 검증 통과.
- 최신 메인 대시보드와 통제별 검증 화면을 보존함. 메인 대시보드의 로컬 개선과제 집계는 DB 화면과 아직 동기화되지 않음.
