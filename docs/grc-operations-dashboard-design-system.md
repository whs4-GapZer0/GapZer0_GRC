# GapZer0 GRC 운영 대시보드 디자인 시스템 및 인계 기준

이 문서는 GapZer0 GRC 운영 대시보드의 단일 디자인 시스템 기준입니다. 화면을 추가하거나 수정할 때는 이 문서와 FE/components/ui/의 컴포넌트 계약을 함께 따른다.

## 제품 범위와 기술 기준

- GRC 및 워크스페이스 운영 현황을 한 화면에서 확인하는 운영 대시보드
- React 19, TypeScript, Next.js 호환 Vinext, Tailwind CSS 4, Shadcn/ui, Lucide React 사용
- 현재 운영 지표는 데모 상세 데이터와 브라우저의 로컬 개선과제에서 집계한다. 공통 메뉴와 대시보드의 상세 화면 이동은 연결되어 있으며, 운영 DB 기반 집계 연동은 후속 범위다.
- Framework v0.1의 121개 통제, 15개 Security Domain, Common / Enhancement / Local 분류를 표시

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
| 카드·패널·요약 지표 | Card | 임의 테두리 div 카드 |
| 상태·분류·샘플 표시 | Badge | 스타일 전용 span |
| 사람/조직 이니셜 | Avatar, AvatarFallback | 스타일 전용 이니셜 원형 |
| 진행 상태 | Progress | 스타일 전용 진행 막대 |
| 표 형식 운영 데이터 | Table | 그리드 div 표 |
| 구조화된 탐색 | Sidebar, Breadcrumb, Tabs | 직접 만든 메뉴 바 |
| 아이콘 전용 제어 | Button + aria-label, 필요 시 Tooltip | 라벨 없는 SVG 클릭 |

Button은 서버 상태를 바꾸는 액션에, a href는 실제 URL 이동에 사용한다. 링크를 Button처럼 보여야 할 때는 buttonVariants를 사용한다. 라우팅이 생기기 전의 목업 액션은 type=button을 명시한다.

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

기본 모서리 값은 --radius 하나에서 파생한다. 새 컴포넌트는 rounded-sm부터 rounded-xl까지의 파생 스케일만 사용하며 임의 픽셀 반지름을 추가하지 않는다.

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

## 후속 개발 연결점

1. 공통 AppShell의 메뉴와 대시보드 상세 링크 연결을 유지하고, 실제 워크스페이스 권한 범위와 조회 인스턴스를 연동한다.
2. `FE/lib/dashboard-service.ts`의 데모 조회 경계를 운영 집계 API로 교체한다. 현재 `DashboardSource`와 `dashboard-model.ts`의 FE 집계는 데모 단계 구현이며 서버 집계 계약을 대체하지 않는다.
3. Framework release 비교 API로 영향받는 Control Item 수와 목록을 표시한다.
4. 검색 Button에 Command를 연결해 Common Control·Instance·Evidence 통합 검색을 제공한다.
5. 권한 모델 확정 후 워크스페이스 역할별 메뉴와 행동의 노출 범위를 적용한다.

## 메인 대시보드 보완 현황 (2026-09-27)

`FE/app/page.tsx`는 공통 AppShell 안에 `OperationsDashboard`를 배치한다. 기존 틸·라임·차콜 팔레트와 공통 모서리 토큰을 유지한다.

| 구성 | 현재 동작 |
| --- | --- |
| 조회 인스턴스 | 첫 방문에는 선택하지 않는다. 목록에 존재하는 마지막 선택만 복원하며 워크스페이스 전환과 별도로 취급한다. |
| 운영 요약 | 적용 통제, 최신 시험 통과율, 유효 증적 확보율, 미완료 개선과제를 표시한다. 카드를 선택하면 근거 목록 또는 증적 확보 상세로 이동한다. |
| 우선 확인 항목 | 기한 초과 → 오늘부터 7일 이내 → 실패 결과 검토 → 그 외 순서로 최대 5건을 표시한다. |
| 도메인별 현황 | 선택 인스턴스의 적용 통제가 있는 도메인별 통과·실패·미시험·보류/불가 건수와 통과 비율을 표시하고 도메인 필터 목록으로 연결한다. |
| 작업 목록 | 실패 결과 검토, 증적 요청·확인, 로컬 개선과제·승인된 예외 재검토를 모은다. 전체/기한 초과/7일 이내 및 유형 필터를 제공한다. |
| 프레임워크 구성·매핑 | 전체 v0.1 카탈로그의 Common/Enhancement/Local 구성과 ISMS-P·CSF·양쪽 연결 통제 수를 표시하고 카탈로그 필터로 연결한다. |

- 통제·증적 기준 시각과 서울 기준 기한 분류일을 표시한다. 화면에는 `데모 데이터 · 운영 DB 미연결`을 명시하며 로컬 과제의 저장 범위도 설명한다.
- 인스턴스 미선택, 목록 로딩·오류·재시도, 적용 통제 없음, 필터 결과 없음, 로컬 저장소 오류를 구분한다. 저장소 오류를 정상적인 과제 0건으로 표시하지 않는다.
- 매핑은 실제 기준 식별자가 있는 통제별로 집계한다. `N/A`는 제외하고, 양쪽 연결은 중복 부분이므로 합산하지 않는다. 매핑 수나 시험 통과율을 법적 준수 판정으로 표현하지 않는다.
- 좁은 화면에서는 카드와 필터를 재배치하고 작업 표는 독립 가로 스크롤을 사용한다. 증적 확보 상세는 접었다 펼칠 수 있고 목록 내부 스크롤을 제공한다.
- 현재 일부 선택 입력과 작업 표는 native `select`·`table`, 요약 링크는 별도 CSS 클래스를 사용한다. 이는 위 Shadcn/ui 통일 기준과 차이가 있는 구현 현황이며, 기준의 예외 승인이나 완화가 아니다. 공통 UI 계층으로 정리할 후속 항목으로 남긴다.
- AI 기능 개발, 알림 시스템 구현, 전역 용어 통일은 이번 보완 범위에서 제외한다.

검증 기록: 대시보드 집계 6개와 기존 워크플로 7개 테스트, ESLint, TypeScript 검사, 프로덕션 빌드를 통과했다. Chrome에서 390px·768px·1440px 화면, 좁은 화면의 가로 넘침, 선택 복원·전환, 기한 필터, 시험 결과·개선과제·증적·매핑 상세 연결을 확인했다. 320px·400% 확대 및 전체 접근성 체크리스트를 완료했다는 의미는 아니다.

## 리서치 근거와 검증 결과

2026-09-22에 공식/원문 자료를 대상으로 주제 분리, 출처 교차 확인, 반증 검토를 수행했다. 아래 확신도는 구현 결정을 위한 근거 강도이며 제품 자체의 접근성 인증을 뜻하지 않는다.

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
- [ ] npm run build
- [ ] 320px 및 400% 확대에서 요약/행동/탐색 확인
- [ ] 키보드만으로 탐색·드롭다운·작업 메뉴·아이콘 버튼 확인
- [ ] 포커스 표시와 sticky 헤더에 의한 가림 여부 확인
- [ ] 기본/호버/선택/오류 상태의 대비와 상태 레이블 확인
- [ ] API 연결 후 로딩·빈 상태·오류·권한 없음 상태 추가 검증
