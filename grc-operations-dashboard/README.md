# GapZer0 GRC 운영 대시보드

GapZer0 Framework v0.1 기반의 GRC 및 워크스페이스 운영 현황 메인 대시보드 초안입니다.

## 주요 화면

- Framework 준비도 및 Common / Enhancement / Local 통제 구성
- Security Domain별 준비도와 1차 Sprint 진행률
- 지속 모니터링 및 증적 자동화 상태
- 우선 조치 항목과 주간 작업 큐
- WhiteHat School BI 기반 색상 시스템

> 현재 화면의 준수율, Instance 수 및 작업 현황은 UI 검증용 샘플 데이터입니다. 메뉴 라우팅과 실제 API 연동은 후속 개발 범위입니다.

## 기술 스택

- React 19 + TypeScript
- Next.js 호환 Vinext
- Tailwind CSS 4
- Shadcn/Radix UI
- Lucide React
- Cloudflare Workers 호환 Sites 배포 구조

## 로컬 실행

Node.js 22.13.0 이상이 필요합니다.

```bash
npm ci
npm run dev
```

기본 개발 서버는 `http://localhost:5173`에서 실행됩니다.

## 검증

```bash
npm run lint
npm run build
```

## 배포 화면

- 운영 대시보드: https://gapzero-grc-ops-2026.ghdtjrgus6424.chatgpt.site/
- 디자인 시스템·구현 범위·후속 연결 지점: [grc-operations-dashboard-design-system.md](../docs/grc-operations-dashboard-design-system.md)

## 주요 소스

- `app/page.tsx`: 대시보드 데이터 및 화면 구조
- `app/globals.css`: 디자인 토큰과 반응형 레이아웃
- `components/ui/`: 재사용 UI 컴포넌트
- `public/favicon.svg`: 브랜드 컬러 기반 파비콘
