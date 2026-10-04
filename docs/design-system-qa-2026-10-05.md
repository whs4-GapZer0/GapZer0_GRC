# 디자인 시스템 QA 결과 · 2026-10-05

첨부된 개선과제 화면의 `Instance 선택`을 포함해 공통 UI 적용을 점검하고 발견한 항목을 수정했다. 제품 TSX 46개 파일에 정적 검사를 수행했으며, 로컬 Chrome에서 데스크톱·320px 화면 20개 확인 지점을 통과했다. 운영 환경 배포는 수행하지 않았다.

## 발견 항목과 수정

| 발견 항목 | 수정 |
| --- | --- |
| 개선과제의 선택 입력이 다른 화면과 높이·글자·포커스 스타일이 다름 | NativeSelect·Label 적용. 기본 높이 36px, 글자 14px, 키보드 포커스 링 사용 |
| 대시보드·인스턴스·통제·수동 검증·예외 화면의 원시 선택 입력 | 공통 NativeSelect·NativeSelectOption으로 교체. 기존 값·변경 이벤트·필수/비활성 동작 유지 |
| 입력 레이블 연결 방식이 화면마다 다름 | FormField에서 Label과 입력 ID 연결. 기존 ID가 있으면 보존 |
| 데이터 표·요약 버튼·과제 링크 버튼이 공통 컴포넌트를 사용하지 않음 | Table·Button 적용. 표의 가로 스크롤을 내부 영역으로 제한 |
| 화면별 Tailwind 팔레트 색상이 직접 지정됨 | 경고·실패·성공·링크를 기존 의미 색상 토큰으로 교체 |
| 과제·예외·재시험 상태의 표시 방식이 다름 | StatusBadge 사용. 승인/재시험 대기는 시계 아이콘·대기 토큰으로 표시하고 승인 완료와 구분 |
| 증적 관리 화면이 320px에서 361px까지 가로로 넘침 | 그리드·상세 패널 최소 너비 수정. 확인자 선택을 모바일에서 세로 배치하고 버전 정보 줄바꿈 허용. 수정 후 문서 너비 320px |

정적 위반 수는 변경 전 커밋 `5961472`의 제품 TSX 45개 파일과 비교했다. 원시 UI 127건, 직접 팔레트 색상 32건으로 **12개 파일에서 총 159건 → 수정 후 0건**이다. 숫자는 소스 규칙의 발생 횟수이며 서로 독립된 사용자 결함 159개를 뜻하지 않는다. 공통 FormField가 추가되어 수정 후 검사 파일은 46개다.

상세 소스 위치: [변경 전후 정적 검사 결과](../output/design-system-qa/static-before-after.json).

## 화면 QA

Windows의 headless Google Chrome에서 1440×1000과 320×800 CSS px로 검증했다. API 화면은 loopback 읽기 전용 응답을 사용했고, 증적 관리·사내 관리·감사 묶음은 기존 로컬 샘플 데이터 모드로 확인했다. 운영 API·DB 변경은 없었다.

| 화면·상태 | 확인 지점 | 결과 |
| --- | ---: | --- |
| 개선과제 전체/통제 선택, 예외 목록 | 5 | 통과 |
| 인스턴스 목록·요약 | 2 | 통과 |
| 인스턴스 통제 목록의 결과 필터 | 1 | 통과 |
| 통제 상세의 수동 검증·저장 증적 선택 | 2 | 통과 |
| 운영 대시보드·인스턴스 선택 | 2 | 통과 |
| 프레임워크 카탈로그 | 2 | 통과 |
| 증적 관리 | 2 | 통과 |
| 증적 기반 사내 관리 | 2 | 통과 |
| 감사 증적 묶음 | 2 | 통과 |
| 합계 | 20 | 통과 |

자동 검증은 공통 선택 입력의 높이·글자·너비·실제 Tab 포커스 표시, 인스턴스/통제/시험 결과 필터, 대기 배지 아이콘, 문서 전체 가로 넘침과 JavaScript `pageerror`를 확인한다. 표 내부의 가로 스크롤은 허용한다. [브라우저 검사 결과](../output/design-system-qa/browser-results.json)에 확인 지점별 너비와 오류 목록을 저장했다.

대표 캡처:

- 개선과제: [데스크톱](../output/design-system-qa/improvements-desktop.png), [320px](../output/design-system-qa/improvements-mobile-320.png)
- 예외: [데스크톱](../output/design-system-qa/exceptions-desktop.png), [320px](../output/design-system-qa/exceptions-mobile-320.png)
- 증적 관리: [데스크톱](../output/design-system-qa/evidence-desktop.png), [320px](../output/design-system-qa/evidence-mobile-320.png)
- 사내 관리: [데스크톱](../output/design-system-qa/internal-management-desktop.png), [320px](../output/design-system-qa/internal-management-mobile-320.png)

## 개발 검사

| 검사 | 결과 |
| --- | --- |
| `npm run qa:design-system` | 46개 제품 TSX, 위반 0건 |
| `npm run test:design-system` | 검사기 테스트 6개 통과 |
| `node --experimental-strip-types --test tests/*.test.mjs` | 전체 테스트 103개 통과. 위 검사기 테스트 6개 포함 |
| `npx tsc --noEmit --incremental false` | 통과 |
| `npm run lint` | 오류 0건, 기존 경고 3건 |
| `npm run build` | 통과 |

기존 lint 경고는 `control-verification-dashboard.tsx`의 미사용 `IdentityEventBoard`, `EndpointEventBoard`, `LogAvailabilityBoard`다. 이번 변경의 기능과 관계없는 기존 구현은 유지했다. 전체 검사 과정에서 발견한 브라우저 알림 테스트의 예약 변수명 오류와, 이미 변경된 권한·확인자 동작을 과거 구현으로 검사하던 테스트 조건도 정리했다.

## 재실행

FE 디렉터리에서 의존성을 설치한 뒤 위 정적 검사·테스트 명령을 실행한다. 브라우저 QA에는 설치된 Google Chrome과 Playwright가 필요하다. 테스트 도구는 별도 출력 디렉터리에 설치할 수 있다.

```powershell
# FE 디렉터리
npm.cmd install --prefix ../output/design-system-qa/runtime --no-save --package-lock=false playwright
```

첫 번째 터미널에서 로컬 FE를 실행한다.

```powershell
# FE 디렉터리
$env:GRC_API_ORIGIN='http://127.0.0.1:5027'
$env:NEXT_PUBLIC_EVIDENCE_API='mock'
npm.cmd run dev -- --port 5187
```

두 번째 터미널에서 검사한다. 스크립트가 읽기 전용 테스트 API를 5027 포트에 열고 종료 시 닫는다. 해당 포트는 비어 있어야 한다.

```powershell
# FE 디렉터리
$env:PLAYWRIGHT_MODULE="$PWD/../output/design-system-qa/runtime/node_modules/playwright"
node tests/browser-design-system.mjs
```

캡처와 JSON은 `output/design-system-qa/`에 저장된다. 런타임 설치 파일·캐시·검사 로그는 Git에서 제외한다.

## 검증 범위의 한계

- 정적 규칙은 제품 `app`·`components`의 TSX를 검사하고 `components/ui`를 제외한다. 원시 입력·버튼·표, 지정 팔레트 클래스, JSX 속성의 직접 색상 값과 구문 오류를 검사한다. 모든 임의 간격·반지름·CSS·상호작용 SVG 패턴을 검사하지는 않는다.
- NativeSelect의 펼쳐진 옵션 목록은 운영체제·브라우저 기본 UI다. 제품 안의 선택 입력 표면과 포커스는 공통 스타일을 사용한다.
- 운영 API 데이터, 전체 로딩/오류/권한 조합, 스크린리더, 색상 대비 수치, 실제 400% 확대와 다른 브라우저는 이번 검증에 포함되지 않는다. 320px 재배치 통과를 전체 접근성 준수로 해석하지 않는다.
