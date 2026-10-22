# 로컬 개발 안내

저장소 루트에서 실행한다. 개인 PC 경로나 특정 Sprint ZIP에 의존하지 않는다.
Python 3.14, Node.js 22.13.0 이상을 사용한다. PostgreSQL·S3Mock 검증에는 Docker Desktop의 Linux 컨테이너가 필요하다.

## 환경 선택

| 목적 | 실행 경로 | 데이터·기능 한계 |
| --- | --- | --- |
| 화면·인스턴스 업무 빠른 확인 | `BE/local_run.py` | loopback SQLite·고정 개발 신원·합성 카탈로그. PostgreSQL 전용 Overview·재시험·알림 등을 지원하지 않음 |
| PostgreSQL·증적·재시험 통합 | `BE/dev_setup.py`, `BE/workflow_dev_run.py` 또는 `BE/evidence_dev_run.py` | 전용 로컬 DB와 S3Mock. 실제 SAML·운영 RDS 검증 아님 |
| AI 가상 데이터 검증 | `BE/ai_assist_local.py` | 별도 영속 가상 DB. 일반 개발 DB·원본 문서·개인정보를 사용하지 않음 |
| 비서냥·연동 설정 데모 | `BE/buddy_local.py --reset --stub-ai` | 표시된 데모 DB. 연동 설정 값은 데모 전용 테이블에 저장되고 테스트는 `BE/connections_demo.py`가 고정 응답으로 답함([연동 설정](connections-implementation.md#로컬에서-해-보기)) |

AI의 유료 호출과 키 전달은 [AI 연결 가이드](ai-api-connection-guide.md)를 따른다.
일반 개발 명령에 운영 키·RDS 주소를 넣지 않는다. 인증 생략용 개발 실행기를 운영에 배포하지 않는다.

## 1. 의존성 설치

```powershell
python -m venv BE/.venv
BE/.venv/Scripts/python.exe -m pip install -r BE/requirements-dev.txt
cd FE
npm.cmd ci
cd ..
```

`BE/.env`, `.venv`, `node_modules`, 로컬 DB와 `output/`의 검사 산출물은 커밋하지 않는다.

## 2. SQLite 빠른 확인

첫 번째 PowerShell 창에서 저장소 루트 기준:

```powershell
BE/.venv/Scripts/python.exe BE/local_run.py --port 5020 --db BE/instance/local-grc.sqlite3
```

두 번째 창:

```powershell
cd FE
$env:GRC_API_ORIGIN = 'http://127.0.0.1:5020'
$env:NEXT_PUBLIC_EVIDENCE_API = 'mock'
npm.cmd run dev -- --port 5180
```

`http://localhost:5180/instances`에서 목록·생성·통제 이동을 확인한다.
서버는 loopback에만 열고 합성 DB를 사용한다. 미지원 PostgreSQL 기능의 501/503을 연동 성공으로 해석하지 않는다.
FE 샘플 증적이나 localStorage 과제는 다른 팀원·기기의 운영 기록과 공유되지 않는다.

## 3. PostgreSQL 업무·증적 확인

`BE/.env.example`의 로컬 예시를 참고해 `BE/.env`를 준비한다.
Docker 설정·환경변수는 [BE README](../BE/README.md), [FE 증적 데이터 모드](../FE/README.md#증적-화면-데이터-모드)를 함께 확인한다.

```powershell
docker compose -f docker-compose.dev.yml up -d
BE/.venv/Scripts/python.exe BE/dev_setup.py
BE/.venv/Scripts/python.exe BE/workflow_dev_run.py --port 5000
```

`dev_setup.py`는 로컬 DB 마이그레이션·개발 시드와 S3Mock을 준비하는 **쓰기 작업**이다.
실행 전에 대상이 폐기 가능한 로컬 환경인지 확인한다.
재시험 예시가 필요하면 [로컬 재시험 fixture](../database/seeds/retest_demo.sql)를 그 전용 DB에 적용한다.
fixture·개발용 템플릿 seed는 운영 마이그레이션이나 제품 승인 절차를 대신하지 않는다.

증적 전용 확인에는 `workflow_dev_run.py` 대신 `BE/evidence_dev_run.py`를 실행한다. 같은 포트로 두 서버를 함께 실행하지 않는다.
다른 창에서:

```powershell
cd FE
$env:GRC_API_ORIGIN = 'http://127.0.0.1:5000'
$env:NEXT_PUBLIC_EVIDENCE_API = 'live'
npm.cmd run dev
```

기본 FE 주소는 `http://localhost:5173`다. `live`는 빌드/dev 시작 시점에 적용되므로 값을 바꾸면 FE를 다시 실행한다.
실제 파일 업로드는 해당 개발 저장소를 사용하며 운영 S3·Drive 권한이나 외부 계정은 자동 준비하지 않는다.

## 4. 검증

FE 디렉터리:

```powershell
npm.cmd run test:workflow
npm.cmd run test:framework
npm.cmd run test:ai
npm.cmd run qa:design-system
npm.cmd run test:design-system
npx.cmd tsc --noEmit --incremental false
npm.cmd run lint
npm.cmd run build
```

저장소 루트:

```powershell
$env:PYTHONPATH = 'BE;BE/tests'
BE/.venv/Scripts/python.exe -m unittest discover -s BE/tests -v
```

PostgreSQL 통합 테스트에는 별도 폐기 가능한 loopback 서버와 `FRAMEWORK_TEST_ADMIN_DSN`이 필요하다.
[BE 통합 테스트 설정](../BE/README.md#schema-compatibility-and-integration-tests)을 따른다.
DSN 미설정으로 건너뛴 테스트는 통과 건수로 합산하지 않는다. 운영 RDS 주소로 실행하지 않는다.

연동 설정 브라우저 QA는 `BE/buddy_local.py --reset`을 띄운 뒤 FE에서 `node tests/browser-connections.mjs`(Playwright)를 실행한다. 저장을 하므로 다시 돌리기 전에 `--reset`한다.

브라우저 QA의 UI 공통 검사와 한계는 [디자인 시스템](grc-operations-dashboard-design-system.md#ui-검사-재실행)에 있다.
AI 자동 검증·live smoke는 [AI 연결 가이드](ai-api-connection-guide.md)로 분리한다.
테스트용 인증·고정 응답 제공자의 성공은 실제 SSO·외부 API 연결 성공을 보장하지 않는다.

## 데이터 해석과 종료

현재 [운영 대시보드](grc-operations-dashboard-implementation.md)는 API·샘플 증적·로컬 과제·내장 카탈로그를 조합할 수 있다.
PostgreSQL Overview 구현과 대시보드의 해당 집계 API 연결 여부는 별개다.
업무 실행은 [현재 담당자 정책](saml-assignee-authorization.md), 재시험은 [재시험 계약](retest-contract.md)을 따른다.

개발 서버는 각 터미널의 Ctrl+C로 종료한다. 로컬 컨테이너를 중지할 때는 해당 Compose 프로젝트의 `stop`을 사용한다.
AI live 검증 중에는 사용량이 저장된 볼륨·DB를 삭제해 한도를 초기화하지 않는다.
커밋·push는 별도 작업이며 `main` push는 현재 앱 배포 워크플로를 시작할 수 있다.
