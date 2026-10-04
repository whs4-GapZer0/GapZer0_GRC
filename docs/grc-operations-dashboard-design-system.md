# GapZer0 GRC 공통 레이아웃 및 디자인 시스템

이 문서는 GapZer0 GRC 화면에서 공통으로 사용하는 레이아웃, 색상·모서리·글꼴 토큰과 UI 컴포넌트 기준을 설명한다. 화면을 추가하거나 수정할 때는 이 문서와 `FE/components/ui/`의 컴포넌트 계약을 함께 따른다. 화면별 동작은 [운영 대시보드 구현](./grc-operations-dashboard-implementation.md)과 [프레임워크 카탈로그 구현](./gapzero-framework-catalog-implementation.md)에 정리한다.

## 제품 범위와 기술 기준

- GRC 및 워크스페이스 운영 현황을 한 화면에서 확인하는 운영 대시보드
- React 19, TypeScript, Next.js 호환 Vinext, Tailwind CSS 4, Shadcn/ui, Lucide React 사용
- 페이지별 데이터 조회·집계는 화면 서비스와 모델에서 담당하며, 공통 AppShell은 탐색과 화면 배치를 담당한다.

## 공통 레이아웃

| 구성 | 역할 | 구현 |
| --- | --- | --- |
| AppShell | 페이지 본문을 Sidebar와 상단 헤더 안에 배치. `current`로 활성 메뉴, `title`로 현재 페이지 표시 | [app-shell.tsx](../FE/components/app-shell.tsx) |
| Sidebar | 운영 개요, 프레임워크 항목, 통제 항목, 증적 관리, 사내 관리, 개선·예외 메뉴. 브랜드·사용자 영역 포함 | Shadcn Sidebar 계층 |
| 상단 헤더 | 좁은 화면의 메뉴 열기, 고정 브랜드명 `GapZer0`·현재 페이지 Breadcrumb, 검색 버튼 | AppShell 내부 |
| 전역 스타일 | 색상·모서리·타이포그래피·화면 간격과 공통 컴포넌트 스타일 | [globals.css](../FE/app/globals.css) |
| 글꼴·문서 기본값 | Pretendard 로드와 페이지 전역 설정 | [layout.tsx](../FE/app/layout.tsx) |

Sidebar는 차콜 배경과 밝은 전경을 사용하고 활성 메뉴를 별도 토큰으로 표시한다. 상단 검색은 GlobalSearch로 제공한다. 워크스페이스 전환 UI와 선택 상태는 제공하지 않으며, 대시보드의 조회 대상은 인스턴스 선택으로 지정한다.

## 필수 구현 규칙

1. 모든 제품 상호작용은 프로젝트의 Shadcn/ui 계층으로 구현한다.
   - 동작 버튼은 Button, 선택/더보기 메뉴는 DropdownMenu, 상태는 Badge, 인물은 Avatar, 진행률은 Progress, 데이터 목록은 Table, 탐색은 Sidebar와 Breadcrumb, 보조 설명은 Tooltip을 사용한다.
   - 원시 button, 클릭 가능한 div 또는 span, 자체 제작 상태칩·메뉴·대화상자·입력·테이블을 새로 만들지 않는다.
   - 같은 Shadcn/ui 패턴이 없으면 먼저 components/ui에 TypeScript 래퍼를 추가하고, 이 문서에 역할·접근성 계약·사용 예를 기록한다.
2. 페이지는 TypeScript/TSX로 작성한다.
   - 재사용 화면 단위는 명시적 props 타입을 가진 함수 컴포넌트로 분리한다.
   - API 전 데이터는 type 또는 interface로 모델링한다. 화면 JSX 안에 무형식 객체·상태 문자열을 만들지 않는다.
   - 레이아웃을 위한 main, section, header, footer, 제목, 단락 같은 의미론적 HTML은 유지한다. Shadcn/ui는 DOM 전체를 대체하는 도구가 아니라 검증된 UI 프리미티브 계층이다.
3. TSX에서는 색상값·임의 반지름·컴포넌트별 폰트 값을 직접 쓰지 않는다.
   - app/globals.css의 의미 토큰과 Shadcn의 bg-background, text-foreground, border-border, ring-ring 계열 유틸리티를 사용한다.
   - 새 브랜드·상태 색상은 먼저 CSS 변수와 Tailwind 노출 토큰을 만들고, 그 다음 컴포넌트에서 사용한다.
4. 새 Shadcn 컴포넌트는 기존 파일을 일괄 덮어쓰지 않는다. 필요한 컴포넌트만 추가하고, 변경 이유와 영향 범위를 PR에 기록한다.

## 컴포넌트 결정 표

| 목적 | 반드시 우선할 컴포넌트 | 금지 또는 대체 대상 |
| --- | --- | --- |
| 주요·보조·아이콘 액션 | Button | 원시 button, 클릭 가능한 아이콘 |
| 메뉴/컨텍스트 선택 | DropdownMenu, Select, Command | div 기반 팝오버, 자체 키보드 처리 |
| 단순 값 선택·HTML 폼 입력 | NativeSelect + NativeSelectOption | 화면에서 직접 작성한 select·option |
| 입력 레이블 연결 | Label 또는 FormField | 레이블과 연결되지 않은 입력 |
| 카드·패널·요약 지표 | Card | 임의 테두리 div 카드 |
| 상태·분류·샘플 표시 | Badge | 스타일 전용 span |
| 사람/조직 이니셜 | Avatar, AvatarFallback | 스타일 전용 이니셜 원형 |
| 진행 상태 | Progress | 스타일 전용 진행 막대 |
| 표 형식 운영 데이터 | Table | 그리드 div 표 |
| 구조화된 탐색 | Sidebar, Breadcrumb, Tabs | 직접 만든 메뉴 바 |
| 아이콘 전용 제어 | Button + aria-label, 필요 시 Tooltip | 라벨 없는 SVG 클릭 |

Button은 서버 상태를 바꾸는 액션에, a href는 실제 URL 이동에 사용한다. 링크를 Button처럼 보여야 할 때는 buttonVariants를 사용한다. 라우팅이 생기기 전의 목업 액션은 type=button을 명시한다.

`NativeSelect`는 `FE/components/ui/native-select.tsx`의 공통 래퍼다. 높이 36px, 글자 14px, 의미 색상 토큰, `focus-visible` 링을 사용하고 컨테이너 너비에 맞춘다. 실제 `<select>`를 유지하므로 키보드 조작, `disabled`, `required`, `name`과 기본 폼 동작을 브라우저가 처리한다. 펼쳐진 옵션 목록은 운영체제·브라우저의 기본 UI를 사용한다. 검색·복합 옵션 또는 팝오버 디자인이 필요하면 기존 Radix `Select`·`Command`를 사용한다.

`FormField`는 Input·Textarea·NativeSelect 하나를 받으며, 기존 `id`를 보존하거나 `useId`로 ID를 생성해 `Label.htmlFor`와 연결한다. 여러 입력을 묶는 그룹에는 `fieldset`·`legend` 또는 각 입력의 Label을 사용한다. Radix Select의 경우 `SelectTrigger`에 직접 Label을 연결한다.

```tsx
<FormField label="인스턴스 선택">
  <NativeSelect value={instanceId} onChange={(event) => setInstanceId(event.target.value)}>
    <NativeSelectOption value="">전체 보기</NativeSelectOption>
    <NativeSelectOption value="example">고객 서비스 A</NativeSelectOption>
  </NativeSelect>
</FormField>
```

## 토큰과 표면

FE/app/globals.css의 Shadcn 의미 토큰이 제품의 기본 팔레트다.

| 토큰군 | 용도 | GapZer0 적용 |
| --- | --- | --- |
| background / foreground | 앱 바탕과 기본 텍스트 | 밝은 운영 화면의 기본 대비 |
| card / card-foreground | 카드·요약 패널 | 모든 운영 요약의 기본 표면 |
| popover / popover-foreground | 메뉴·오버레이 | DropdownMenu와 Tooltip의 표면 |
| primary / primary-foreground | 한 화면의 대표 행동 | 틸 #31B59F 계열 |
| secondary, muted, accent | 보조 행동·낮은 강조·호버 | 과도한 브랜드색 사용 방지 |
| destructive | 오류·위험 조치 | 빨간색은 삭제·실패·긴급 상태에만 사용 |
| border, input, ring | 구획·입력·포커스 | 임의 회색 대신 공통 토큰 사용 |
| sidebar-* | 좌측 탐색 전용 | 차콜 배경과 메뉴 상태 |
| chart-1~chart-5 | 차트·분포 | 같은 데이터 의미에 같은 색 재사용 |

브랜드 확장 토큰은 --brand-lime: #7FB94D, --brand-teal: #31B59F, --brand-charcoal: #333333이다. 라임은 성공·진행 보조 강조, 틸은 주 행동·활성 상태, 차콜은 브랜드 표면과 높은 대비의 구조 영역에 사용한다. 상태는 색만으로 전달하지 않고 항상 텍스트 레이블·수치·아이콘 중 하나를 함께 제공한다.

통제 목록, 검증·재시험, 사내 관리의 시험 결과는 공통 `StatusBadge`에서 Shadcn Badge와 `--judgment-*` 토큰을 사용한다. `Pass · 통과`·통과는 초록색·체크, `Fail · 실패`·실패·개선 필요는 빨간색·X, 미시험은 회색·시계, 시험 불가는 회색·빼기, 판정 보류·평가 불가는 호박색·물음표로 구분한다. 아이콘은 장식용으로 숨기고 텍스트 레이블로 상태를 전달한다. 통제 목록의 시험 날짜와 증적 건수는 배지 아래 보조 정보로 배치하며, 증적 건수만으로 통과·실패를 추정하지 않는다.

기본 모서리 값은 `--radius: 0.875rem`에서 파생한다. 새 컴포넌트의 카드·요약·입력·오버레이는 `rounded-sm`부터 `rounded-xl`까지의 파생 스케일을 사용하고 임의 픽셀 반지름을 추가하지 않는다. 색상과 모서리 토큰은 서로 독립적이므로 모서리 조정에 브랜드 팔레트 변경이 필요하지 않다.

## 타이포그래피

운영 UI의 기본 글꼴은 **Pretendard Variable**이다. FE/app/layout.tsx에서 Pretendard의 동적 서브셋 웹폰트를 v1.3.9로 고정해 로드하고, --font-sans에 한국어·시스템 폴백을 둔다. 이 값은 최신이라는 주장이 아니라 재현 가능한 고정 자산 버전이다.

| 역할 | 권장 크기 / 행간 | 굵기 | 용도 |
| --- | --- | --- | --- |
| 페이지 제목 | 28–38px / 1.2 | 700–760 | 화면의 단일 H1 |
| 섹션 제목 | 16–20px / 1.35 | 650–740 | 카드·섹션 H2 |
| 본문 | 14–16px / 1.5 이상 | 400–500 | 설명·상세 내용 |
| 데이터 표·보조 레이블 | 12–14px / 1.4 이상 | 500–700 | 표 셀·상태·메타데이터 |

- 코드·단축키·식별자는 --font-mono를 사용한다.
- 한국어 UI는 lang=ko를 유지하고, 긴 라벨은 의미가 깨지지 않는 범위에서 줄바꿈한다.
- 고정 높이·잘림으로 인해 사용자가 행간 1.5, 문자 간격 0.12em, 단어 간격 0.16em을 적용했을 때 정보가 사라지지 않아야 한다.

## 간격, 밀도, 반응형

- 4px 기본 단위를 사용한다. 자주 쓰는 간격은 4, 8, 12, 16, 24, 32px이다.
- 카드는 한 화면에 하나의 주 행동만 primary로 둔다. 그 외 행동은 outline, secondary, ghost, link로 위계를 분리한다.
- 터치/포인터 제어 영역은 최소 24×24 CSS px를 보장한다. 운영 화면의 단독 아이콘 행동은 기본 Button의 icon 크기를 사용해 더 넉넉한 표적을 제공한다.
- 320 CSS px 너비와 400% 확대에서 요약·제어·필터는 한 열로 재배치되어야 한다. 표처럼 본질적으로 2차원인 데이터만 독립 스크롤 영역을 허용한다.
- 모바일에서는 주 탐색을 SidebarTrigger로 제공하며, 장식용 정보는 숨길 수 있어도 기능·상태·조치 항목은 숨기지 않는다.

## 접근성 기준

목표는 **WCAG 2.2 AA**이며, 구현 전에 자동으로 준수라고 선언하지 않는다. 키보드·스크린리더·확대 테스트가 통과한 화면만 그 주장을 할 수 있다.

- 일반 텍스트는 배경과 최소 4.5:1, 큰 텍스트는 3:1의 대비를 유지한다.
- 버튼·입력·선택 상태·의미 있는 아이콘·차트 표식은 인접 색과 최소 3:1 대비를 유지한다.
- focus-visible을 제거하지 않는다. 모든 키보드 조작 요소에는 명확한 포커스 표시가 있고 sticky 헤더나 오버레이가 포커스 요소를 완전히 가리지 않아야 한다.
- 원시 의미 요소를 우선한다. 행동은 button, 이동은 링크, 입력은 label과 연결된 native input, 데이터는 native table 기반 Shadcn Table을 사용한다.
- 아이콘 전용 Button에는 짧고 구체적인 aria-label을 제공한다. 클릭 가능한 div/span과 ARIA 역할 흉내내기는 금지한다.
- Progress에는 무엇을 의미하는지와 현재 값을 전달한다. 상태는 색상 단독이 아닌 텍스트·아이콘·수치 조합으로 표시한다.

## 페이지 구현 계약

- FE/app/ 아래 페이지는 화면 데이터 타입, 섹션 컴포넌트, Shadcn 조합만 담당한다.
- 색상 토큰·반응형 배치·컴포넌트별 시각 오버라이드는 FE/app/globals.css에 둔다. Shadcn의 data-slot과 의미 토큰을 우선해 스타일 범위를 좁힌다.
- 데이터 배열은 향후 API DTO로 교체한다. API 연결 전 샘플 상태는 화면에 SAMPLE DATA 배지로 명확히 표시한다.
- 새 화면은 FE/components/ui의 기존 컴포넌트를 재사용한다. 여러 페이지에 공통인 제품 패턴은 FE/components에 별도 TypeScript 컴포넌트로 올리고 app/page.tsx에 복제하지 않는다.

## 화면별 UI 적용

- **운영 대시보드:** 요약 카드는 좁은 화면에서 재배치하고 작업 표는 독립 가로 스크롤을 사용한다. 증적 확보 상세는 접었다 펼칠 수 있고 목록 내부 스크롤을 제공한다. 섹션·지표·이동 경로는 [대시보드 구현](./grc-operations-dashboard-implementation.md)에 있다.
- **프레임워크 카탈로그:** 필터·검색은 컨테이너 너비에 따라 재배치하고 Control ID·통제명·운영 문장은 줄바꿈한다. release 이력은 Dialog, 통제 요약은 Sheet를 사용한다. 데이터 탐색은 [카탈로그 구현](./gapzero-framework-catalog-implementation.md)에 있다.
- **컴포넌트 경계:** 선택 입력은 NativeSelect 또는 Select, 작업 표는 Table, 액션은 Button을 사용한다. 네이티브 DOM 구현은 `components/ui` 안에서 관리한다. 제품 TSX의 원시 입력·버튼·표와 직접 지정한 팔레트 색상은 `npm run qa:design-system`으로 검사한다.

날짜별 적용 점검과 결과는 [개발 이력 요약](development-history-summary.md#2-디자인-시스템담당자-설정-qa)에 분리한다. 정적 검사는 일부 소스 패턴만 검사하므로 화면 검증과 함께 수행한다.

## 설계 근거

아래는 프로젝트의 컴포넌트·글꼴·접근성 선택에 사용한 참고 자료다. 근거 강도와 실제 제품의 접근성 검증은 별개다.

| 살아남은 주장 | 근거 | 확신도 |
| --- | --- | --- |
| Shadcn은 CSS 변수와 의미 토큰을 권장하며 Card, Popover, Sidebar, ring 토큰의 역할을 명시한다. | [Shadcn Theming](https://ui.shadcn.com/docs/theming) | 높음 |
| 현재 프로젝트처럼 Tailwind v4와 React 19를 쓰는 앱은 기존 컴포넌트를 유지한 채 필요한 Shadcn 구성요소를 조합할 수 있다. | [Shadcn Tailwind v4](https://ui.shadcn.com/docs/tailwind-v4), [components.json](https://ui.shadcn.com/docs/components-json) | 높음 |
| Button, Card, Badge, DropdownMenu, Progress, Sidebar, Table, Tooltip 조합이 운영 대시보드의 표준 상호작용을 덮는다. | [Shadcn Components](https://ui.shadcn.com/docs/components), [Data Table](https://ui.shadcn.com/docs/components/base/data-table) | 높음 |
| Pretendard는 가변·동적 서브셋 웹폰트와 한국어/시스템 폴백을 제공한다. | [Pretendard upstream](https://github.com/orioncactus/pretendard/blob/main/packages/pretendard/docs/en/README.md#webfonts) | 높음 |
| 일반 텍스트 4.5:1, UI·그래픽 3:1, 최소 24×24 CSS px 조작 표적은 WCAG 2.2의 해당 성공 기준에 근거한다. | [WCAG 2.2](https://www.w3.org/TR/wcag/), [Contrast](https://www.w3.org/TR/wcag/#contrast-minimum), [Non-text contrast](https://www.w3.org/TR/wcag/#non-text-contrast), [Target size](https://www.w3.org/TR/wcag/#target-size-minimum) | 높음 |

반증되어 제외한 표현:

- 모든 보이는 DOM을 Shadcn 컴포넌트로 바꿔야 한다는 규칙은 공식 문서에 없다. 이 프로젝트의 규칙은 **모든 상호작용과 표준 UI 패턴을 Shadcn/ui로 통일**하고 의미론적 레이아웃은 TSX로 조합하는 것이다.
- Shadcn을 쓰면 자동으로 WCAG를 준수한다는 주장은 성립하지 않는다. 키보드, 포커스, 대비, 반응형, 실제 데이터 상태를 화면별로 검증해야 한다.
- Shadcn이 특정 제품 글꼴을 강제한다는 근거는 없다. Pretendard Variable은 한국어 GRC 운영 화면을 위해 이 프로젝트가 선택·고정한 글꼴이다.

## 검증 체크리스트

- [ ] npm run lint
- [ ] npm run qa:design-system 및 npm run test:design-system
- [ ] npm run build
- [ ] 320px 및 400% 확대에서 요약/행동/탐색 확인
- [ ] 키보드만으로 탐색·드롭다운·작업 메뉴·아이콘 버튼 확인
- [ ] 포커스 표시와 sticky 헤더에 의한 가림 여부 확인
- [ ] 기본/호버/선택/오류 상태의 대비와 상태 레이블 확인
- [ ] API 연결 후 로딩·빈 상태·오류·권한 없음 상태 추가 검증

## UI 검사 재실행

FE 디렉터리에서 의존성을 설치한 뒤 정적 검사·타입·빌드를 실행한다.

```powershell
npm.cmd run qa:design-system
npm.cmd run test:design-system
node --experimental-strip-types --test tests/*.test.mjs
npx.cmd tsc --noEmit --incremental false
npm.cmd run lint
npm.cmd run build
```

브라우저 검사는 설치된 Google Chrome과 Playwright가 필요하다.
앱 의존성을 바꾸지 않고 테스트용 패키지를 별도로 설치할 수 있다.

```powershell
# FE 디렉터리
npm.cmd install --prefix ../output/design-system-qa/runtime --no-save --package-lock=false playwright
```

첫 터미널에서 FE를 실행한다.

```powershell
# FE 디렉터리
$env:GRC_API_ORIGIN = 'http://127.0.0.1:5027'
$env:NEXT_PUBLIC_EVIDENCE_API = 'mock'
npm.cmd run dev -- --port 5187
```

다른 터미널에서 검사한다. 5027 포트는 비어 있어야 한다.

```powershell
# FE 디렉터리
$env:PLAYWRIGHT_MODULE = "$PWD/../output/design-system-qa/runtime/node_modules/playwright"
node tests/browser-design-system.mjs
```

[브라우저 검사 스크립트](../FE/tests/browser-design-system.mjs)가 loopback 읽기 전용 fixture API를 5027에 열고 종료 시 닫는다.
결과 JSON·캡처는 `output/design-system-qa/`에 생성된다.
패키지·캐시·로그·캡처는 Git 미포함 산출물이며 새 팀원의 checkout에 존재한다고 가정하지 않는다.

### 검사 범위와 한계

정적 검사는 제품 `app`·`components`의 TSX를 대상으로 원시 UI·직접 지정 색상·일부 구문 오류를 확인하며,
UI 프리미티브 구현인 `components/ui`는 제외한다.
모든 임의 간격·CSS·상호작용 SVG를 검사하는 것은 아니다.

브라우저 검사는 일부 선택 입력·키보드 포커스·필터·배지·320px 재배치와 JavaScript 오류를 확인한다.
표 내부 가로 스크롤은 허용한다.
이는 fixture 기반 검사이며 운영 API·전체 로딩/오류/권한 조합·스크린리더·대비 수치·
실제 400% 확대·다른 브라우저 검증을 대신하지 않는다. 320px 통과를 WCAG 전체 준수로 선언하지 않는다.
