# GapZer0 GRC FE

공식 가이드는 [프로젝트 문서 안내](../docs/README.md), 팀원 PC의 실행은 [로컬 개발 안내](../docs/local-development-guide.md)를 참고하세요.

GapZer0 Framework v0.1 기반의 GRC 운영 화면입니다. 인스턴스, 통제 준수, 증적 수명주기, 개선과제·예외를 한 FE 프로젝트에서 관리합니다.

## 주요 경로

- `/` — 운영 개요
- `/controls` — API에서 최신 release를 확인해 해당 카탈로그 화면으로 이동
- `/framework-releases/:releaseId` — 선택한 release의 카탈로그와 release 이력 조회
- `/instances` — 조직 범위 인스턴스 목록과 준수 요약
- `/instances/:scopeId` — 숫자형 조직 범위 ID로 보는 통제 관리
- `/control-items/:itemId` — 숫자형 통제 항목 ID로 보는 상세
- `/evidence` — 증적 버전·검토 관리
- `/internal-management` — 증적별 재사용 통제와 최신 시험 결과 조회
- `/improvements` — 개선과제·예외 관리

## 메인 대시보드

- 첫 방문에는 인스턴스를 선택하며, 이후 이 브라우저에 저장된 유효한 마지막 선택을 복원합니다. 공통 사이드바에는 워크스페이스 전환 기능을 제공하지 않습니다.
- 선택한 인스턴스의 운영 요약, 우선 확인 항목, 도메인별 현황, 기한·유형별 작업 목록을 표시합니다.
- 적용 통제와 시험 통과율은 상세 통제 목록에서 집계합니다. 기존 목업 overview의 요약 숫자는 사용하지 않습니다. 유효 증적은 승인 시점·만료 시점·콘텐츠·보관 상태를 확인한 연결 버전 기준이며, snapshot은 고정 버전을 확인합니다.
- 개선과제·예외는 현재 브라우저의 로컬 저장 데이터입니다. 실패 결과 검토와 등록된 개선과제는 별개로 표시합니다.
- 운영 데이터는 데모 서비스 기반이며 운영 DB 집계 API는 아직 연결하지 않았습니다. 통제/증적 기준 시각과 서울 기준 기한 분류일을 표시합니다.
- 프레임워크 구성 및 ISMS-P/CSF 매핑은 전체 v0.1 카탈로그 기준입니다. 매핑 통제 수는 준수율이 아니며 두 기준에 연결된 통제는 중복될 수 있습니다.
- 요약에서 `/instances/:scopeId?judgment=passed`, `?domain=...`, `/improvements?instance=...&filter=open`, `/evidence?instance=...&evidence=...`, `/controls?class=...` 및 `?mapping=isms|csf|both`로 이동할 수 있습니다.
- 제목 우측 `AI Assistant` 버튼으로 여는 보조 패널에서 AI 운영 브리핑을 수동 생성합니다. 패널을 열고 닫는 것만으로는 호출하지 않으며 같은 인스턴스의 생성 상태·결과를 유지합니다. 서버 DB 기록을 사용하며 승인·키 등록·활성화 전에는 기본 비활성화입니다. 기존 데모 통계·로컬 과제를 입력에 포함하지 않습니다. [AI 운영 보조 기능](../docs/ai-assist-implementation.md)을 참조하세요.

대시보드 집계 검증: `node --experimental-strip-types --test tests/dashboard-model.test.mjs`

## 프레임워크 release 탐색

- 프레임워크 메뉴의 `/controls` 진입 시 같은 출처의 `GET /api/v1/frameworks`를 세션 쿠키와 함께 조회합니다. 페이지네이션을 끝까지 조회하고 서버의 `latest_release_id`를 사용합니다. 버전 문자열이나 배열 순서로 최신 버전을 추정하지 않습니다.
- GapZer0 프레임워크가 하나면 우선 선택합니다. 단일 프레임워크도 자동 선택하며, 여러 후보가 모호하면 사용자가 선택합니다. 최신 발행본이 없으면 안내와 release 이력을 제공합니다.
- `/framework-releases/{releaseId}`에서 `GET /api/v1/framework-releases/{releaseId}`의 통제 목록·분류·담당 역할·매핑·생성된 통제 수를 표시합니다. 정적 v0.1 데이터로 대체하지 않습니다.
- `추적성 보기`는 `/frameworks` 응답의 release 버전, 상태, 발행일, 시행일과 최신/현재 표시를 제공합니다. 과거 release를 선택하면 URL과 카탈로그가 함께 바뀝니다.
- 기존 `/controls?class=...&mapping=...&control=...` 링크의 필터와 통제 선택은 최신 release 이동 시 보존합니다. release 이력에서 다른 버전을 선택하면 필터는 초기화합니다.
- 로딩, 빈 목록, 최신 발행본 없음, 401/403/404/503 및 잘못된 응답을 구분하고 재시도를 제공합니다. 로컬 FE만 실행할 경우 API 서버가 없으므로 실제 응답이 제공되지 않습니다. 개발 환경에도 같은 출처의 `/api` 라우팅이 필요합니다.
- 통제 상세 패널은 선택한 release·control의 상세 API를 조회해 통제 목적·적용 조건·협업 역할과 구현 가이드·평가 질문·증적 요구사항·매핑 보완 설명을 표시합니다. 미등록 필드는 명시하고, 조회 실패 시 목록 요약과 재시도 안내를 제공합니다. 생성된 통제 관계 목록은 후속 업무이며, 정적 목업으로 보완하지 않습니다. 처리 경로가 없는 목업 `변경 제안` 버튼은 제공하지 않습니다.
- BE의 운영 DB 스키마·접근 범위 설정 및 RDS 통합 검증은 별도입니다. 메인 대시보드의 데모 카탈로그 수치가 운영 API 결과와 같다고 가정하지 않습니다.

검증: `npm run test:framework`.

## 원본 출처 표시

검증·재시험, 기준선, 검증 경고, 개선과제, 증적 버전과 감사 묶음의 출처는 `components/reference-link.tsx`를 사용합니다. `lib/source-reference-display.ts`에서 API 참조·S3 주소·문서 링크를 읽기 쉬운 이름으로 바꾸고, 정보 아이콘에서 전체 원본 참조를 확인할 수 있습니다. HTTPS 링크는 원래 주소로 열리며 저장 데이터와 감사 내보내기 값은 그대로 유지됩니다.

표시 규칙 검증은 `npm run test:sources`로 실행합니다. 브라우저 검증은 FE 디렉터리에서 `node tests/browser-source-reference.mjs --serve`로 샘플 화면을 띄운 뒤, Playwright와 Chromium이 준비된 환경의 다른 터미널에서 `node tests/browser-source-reference.mjs`를 실행합니다. 실제 컴포넌트의 원본 확인·링크·키보드 조작·모바일 표시를 검사하며 서버나 제공자 API를 호출하지 않습니다.

## 실행 및 검증

Node.js 22.13.0 이상이 필요합니다.

```bash
npm ci
npm run dev
npm run lint
npm run build
npm run start
```

디자인 토큰과 Shadcn/ui 사용 기준은 [운영 대시보드 디자인 시스템](../docs/grc-operations-dashboard-design-system.md)을 따릅니다.

제품 화면의 원시 입력·버튼·표, 직접 지정한 팔레트·색상 값과 잘못된 TSX를 검사합니다. UI 프리미티브 구현인 `components/ui`는 제외합니다.

```bash
npm run qa:design-system
npm run test:design-system
node --experimental-strip-types --test tests/*.test.mjs
```

정적 검사 외에 로컬 Chrome으로 선택 입력·키보드 포커스·필터·320px 레이아웃을 확인하는 `tests/browser-design-system.mjs`를 제공합니다. 실행 준비·산출물·검증 한계는 [디자인 시스템 검사](../docs/grc-operations-dashboard-design-system.md#ui-검사-재실행), 당시 결과는 [개발 이력 요약](../docs/development-history-summary.md)을 확인하세요.


## 데이터 연결 경계

Issues·History는 DB API를 사용합니다. DB에서 생성한 통제의 이전·다음 이동과 대시보드 목록은 페이지를 모두 조회합니다. 메인 대시보드의 개선과제·예외 집계는 localStorage 방식이므로 DB 개선·예외 화면과 동기화되지 않습니다. 해당 집계의 API 전환은 별도 연동 사항입니다. 현재 AppShell의 공통 알림 UI와 API는 [공통 알림 계약](../docs/notifications-implementation.md)을 따릅니다.

## 증적 화면 데이터 모드

증적 관리·통제 증적 탭·감사 증적 묶음은 `NEXT_PUBLIC_EVIDENCE_API`로 데이터 출처를 고릅니다(빌드/dev 시점에 결정).

| 값 | 동작 |
|---|---|
| (없음) / `mock` | 브라우저 메모리의 샘플 데이터. 화면에 `SAMPLE DATA` 표시. 로컬 dev 기본값 |
| `live` | 실제 API(`/api/v1/evidence…`). 배포 이미지는 이 값으로 빌드한다(`FE/Dockerfile`). 업로드·다운로드·새 버전·요청 제출과 재제출·연결·확인이 동작한다. 기존 증적 선택 제출과 감사 증적 묶음(미리보기·ZIP)도 동작한다. 파일 없이 https 링크만 등록할 수도 있다(원본 미보관으로 표시). 통제 없이 등록(확인자 필수), 요청 취소, 미사용 증적 보관 처리, 확인자 변경, 감사 묶음 이력·시험 결과도 동작한다 |

로컬에서 live로 확인:

```bash
docker compose -f docker-compose.dev.yml up -d   # 저장소 루트
python BE/dev_setup.py                            # 로컬 DB 마이그레이션·시드, S3Mock 준비
python BE/evidence_dev_run.py                     # API :5000 (loopback 전용, 시드 사용자로 동작)
cd FE && NEXT_PUBLIC_EVIDENCE_API=live npm run dev
```
