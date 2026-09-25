# GapZer0 GRC FE

GapZer0 Framework v0.1 기반의 GRC 운영 화면입니다. 인스턴스, 통제 준수, 증적 수명주기, 개선과제·예외를 한 FE 프로젝트에서 관리합니다.

## 주요 경로

- `/` — 운영 개요
- `/controls` — 프레임워크 전체 카탈로그와 통제 정의 상세
- `/instances` — 조직 범위 인스턴스 목록과 준수 요약
- `/instances/:scopeId` — 숫자형 조직 범위 ID로 보는 통제 관리
- `/control-items/:itemId` — 숫자형 통제 항목 ID로 보는 상세
- `/evidence` — 증적 버전·검토 관리
- `/improvements` — 개선과제·예외 관리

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
