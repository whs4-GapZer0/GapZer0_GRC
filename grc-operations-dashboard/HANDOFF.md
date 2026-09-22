# GapZer0 GRC 운영 대시보드 인계 문서

## 구현 범위

- GRC 및 워크스페이스 운영 현황을 한 화면에서 확인하는 메인 대시보드
- 메뉴는 화면 구조만 제공하며 라우팅은 연결하지 않음
- Framework v0.1의 121개 통제, 15개 Security Domain, Common/Enhancement/Local 분류 반영
- 회의록의 1차 Sprint 8개 도메인 우선순위와 9/29·10/05 마일스톤 반영
- Instance, 증적, 개선과제, 예외, Framework release 영향 확인을 위한 후속 화면 진입점 구성

## 기술 스택

- React 19 + TypeScript
- Next.js 호환 Vinext 런타임
- Tailwind CSS 4
- Shadcn/Radix UI 컴포넌트
- Lucide React 아이콘
- Cloudflare Workers 호환 Sites 배포 구조

## 디자인 시스템

- WhiteHat School BI 원본의 핵심 색상 `#7FB94D`(라임), `#31B59F`(틸), `#333333`(차콜)을 공통 토큰으로 관리
- Vanta의 at-a-glance 준비도·과제 구조, Drata의 지속 모니터링·task forecast, Delve의 AI 증적 자동화 관점을 메인 페이지 정보 구조에 반영
- Sidebar, Button, Progress, Table은 `components/ui`의 공통 컴포넌트를 재사용
- 페이지별 컴포넌트는 `app/page.tsx`의 데이터 배열과 섹션 단위 마크업을 분리해 후속 API 연동이 가능하도록 구성
- 상태 표현은 색상만 사용하지 않고 레이블과 수치를 함께 제공

## 후속 개발 연결점

1. `primaryNav`, `workspaceNav`에 실제 라우트를 추가하고 `SidebarMenuButton`을 Link로 교체
2. `stats`, `posture`, `domains`, `actionItems`를 API 응답 타입으로 분리
3. Framework release 비교 API를 연결해 영향받는 Control Instance 수와 목록을 표시
4. 검색 버튼에 Command 컴포넌트를 연결하고 Common Control·Instance·Evidence 통합 검색 제공
5. 권한 모델 확정 후 워크스페이스 역할별 메뉴·액션 노출 범위 적용

## 데이터 기준

- Framework 지표와 Domain별 통제 수는 `GapZer0_프레임워크_v0.1.xlsx` 기준
- 운영 준수율, Instance 수, 조치 항목은 화면 검증용 샘플 데이터
