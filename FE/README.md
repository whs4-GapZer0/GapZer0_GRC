> 2026-09-27 Sprint 1 전용 버전: 실행 방법과 현재 구현 범위는 [Sprint 1 안내](../docs/sprint1-guide.md)를 먼저 확인하세요.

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

## 메인 대시보드

- 첫 방문에는 인스턴스를 선택하며, 이후 이 브라우저에 저장된 유효한 마지막 선택을 복원합니다. 워크스페이스 전환과 별도입니다.
- 선택한 인스턴스의 운영 요약, 우선 확인 항목, 도메인별 현황, 기한·유형별 작업 목록을 표시합니다.
- 적용 통제와 시험 통과율은 상세 통제 목록에서 집계합니다. 기존 목업 overview의 요약 숫자는 사용하지 않습니다. 유효 증적은 승인 시점·만료 시점·콘텐츠·보관 상태를 확인한 연결 버전 기준이며, snapshot은 고정 버전을 확인합니다.
- 개선과제·예외는 현재 브라우저의 로컬 저장 데이터입니다. 실패 결과 검토와 등록된 개선과제는 별개로 표시합니다.
- 운영 데이터는 데모 서비스 기반이며 운영 DB 집계 API는 아직 연결하지 않았습니다. 통제/증적 기준 시각과 서울 기준 기한 분류일을 표시합니다.
- 프레임워크 구성 및 ISMS-P/CSF 매핑은 전체 v0.1 카탈로그 기준입니다. 매핑 통제 수는 준수율이 아니며 두 기준에 연결된 통제는 중복될 수 있습니다.
- 요약에서 `/instances/:scopeId?judgment=passed`, `?domain=...`, `/improvements?instance=...&filter=open`, `/evidence?instance=...&evidence=...`, `/controls?class=...` 및 `?mapping=isms|csf|both`로 이동할 수 있습니다.
- AI 기능, 알림 시스템, 전역 용어 통일은 이번 범위에 포함하지 않습니다.

대시보드 집계 검증: `node --experimental-strip-types --test tests/dashboard-model.test.mjs`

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


## 최신 main 병합 범위

메인 대시보드 및 통제별 증적·검증 화면을 유지하고 Issues·History를 DB API에 연결했습니다. DB에서 생성한 통제의 이전·다음 이동과 대시보드 목록은 페이지를 모두 조회합니다. 메인 대시보드의 개선과제·예외 집계는 팀원의 기존 localStorage 방식이므로 DB 개선·예외 화면과 동기화되지 않습니다. 해당 집계의 API 전환은 별도 연동 사항입니다. 공통 알림 UI는 포함하지 않습니다.
