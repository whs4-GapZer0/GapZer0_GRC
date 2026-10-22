# 프로젝트 문서 안내

이 디렉터리는 팀원이 개발·검증·운영에 재사용하는 공식 프로젝트 문서를 관리한다.
검수 기준은 2026-10-05의 저장소 커밋 `a1e816be334f4f933236d8bf7c9b88c53a0d3fdb`다.
이번 검수는 로컬 문서·코드를 대상으로 했으며 운영 서버, 외부 서비스, AWS 배포 상태를 재검증하지 않았다.

## 문서 사용 기준

- **구현 안내·실행 가이드:** 저장소 코드의 동작과 실행 조건을 설명한다. 코드 존재를 운영 배포 완료로 해석하지 않는다.
- **계약 문서:** 요청·응답은 [OpenAPI](gapzero-openapi-v1.yaml)를 확인하고, 업무 의미와 제약은 기능별 문서를 함께 읽는다.
- **상용화 목표:** 출시 요구사항이며 현재 내부 서비스의 구현·보안 수준을 보장하지 않는다.
- **개발 이력 요약:** 과거 기획·조사·QA의 참고 기록이다. 현재 계약이나 배포 지침으로 사용하지 않는다.

현재 서비스는 단일 회사 내부 서비스다. 인증·업무 실행은 [SAML·담당자 권한](saml-assignee-authorization.md)이 기준이며,
초기 설계의 다중 테넌트·역할 기반 권한·독립 승인 목표와 구분한다.
현재 정책은 자기 제출·시험 결과의 자기 승인을 허용한다. 이는 독립 승인이나 상용 GRC 보안 요건을 충족했다는 뜻이 아니다.

## 시작하기

| 목적 | 문서 |
| --- | --- |
| 로컬 실행과 데이터 모드 구분 | [로컬 개발 안내](local-development-guide.md) |
| FE 명령·프로젝트 구조 | [FE README](../FE/README.md) |
| BE 실행·DB·테스트 설정 | [BE README](../BE/README.md) |
| AWS 구성·배포 절차 | [AWS README](../infra/aws/README.md) |
| API 요청·응답 스키마 | [OpenAPI v1](gapzero-openapi-v1.yaml) |

## 공식 문서 목록

### 제품·화면·데이터

| 문서 | 용도와 적용 범위 |
| --- | --- |
| [상용화 구현 안내](gapzero-production-implementation-guide-v1.md) | 향후 출시 목표·수용 기준. 현재 내부 서비스와 구분 |
| [운영 GRC API 명세](gapzero-production-api-spec-v1.md) | 사람용 API 의미·도메인 규칙. 초기 목표와 현행 계약의 차이 명시 |
| [핵심 데이터 모델](gapzero-grc-rds-table-view-design.md) | 초기 핵심 관계·불변 버전·뷰 및 후속 마이그레이션 경계 |
| [공통 레이아웃·디자인 시스템](grc-operations-dashboard-design-system.md) | Shadcn/ui, 토큰, 반응형·접근성·재실행 가능한 UI 검사 |
| [운영 대시보드 구현](grc-operations-dashboard-implementation.md) | 현재 FE 집계·데이터 출처·상세 이동 |
| [프레임워크 카탈로그 구현](gapzero-framework-catalog-implementation.md) | 발행본 탐색·조회 API·요약 Sheet |
| [InstanceOverview 계약](instance-overview-contract-addendum.md) | PostgreSQL 집계·상태 분류·증적 분모·미제공 필드 |

### 인증·업무·AI

| 문서 | 용도와 적용 범위 |
| --- | --- |
| [IAM Identity Center 로그인 설정](iam-identity-center-login-setup.md) | 내부 SAML 설정·세션·허용 목록 |
| [SAML·담당자 권한](saml-assignee-authorization.md) | 현행 조회·실행·담당자 인계 정책 |
| [재시험 계약](retest-contract.md) | 단일 템플릿·수동/자동/하이브리드·이력·상태 전환 |
| [업무 감사 기록](business-audit.md) | 감사 기록 저장·조회·범위와 한계 |
| [공통 알림](notifications-implementation.md) | 수신자별 업무 알림·읽음 처리·검증 절차 |
| [AI 비서냥](biseo-nyang-implementation.md) | 상주형 비서 에이전트: 화면 문맥 인식·계획과 도구 실행·가림과 답 검증·대화 기억·할 일 AI 정렬·GapZer0 가이드라인 색인, 상시 피드·규칙 우선순위·121개 통제 길잡이·공개 식별자 조회·가드레일·초안 승인·로컬 데모 |
| [AI 운영 보조 기능](ai-assist-implementation.md) | 수동 생성·DB 근거·API·검증 경계 |
| [AI 연결 가이드](ai-api-connection-guide.md) | 가상 데이터 로컬 검증·비밀키·예산·승인 후 활성화 |
| [AWS AI 활성화 전달문](ai-aws-server-handoff.txt) | 서버 담당자에게 전달할 적용 순서·설정·준비 검사·완료 기준 |

### 연동·검증

| 문서 | 용도와 적용 범위 |
| --- | --- |
| [연동 설정](connections-implementation.md) | 화면에서 증적 연결: 카드 13개·값 규칙·연결 테스트·클릭 한 번 AWS 역할·연동 관리자·배포 준비 |
| [실제 보안 수집기·Test & Review](live-security-connectors-test-review-addendum.md) | 제공자 설정·관측·오류·Actions 증적 계약 |
| [Google Drive 증적 수집기](google-sheets-ledger-collector.md) | WIF·대장 규칙·원본 보관·인스턴스 canary |
| [연동 원본 증적](connector-source-evidence.md) | 원본 Evidence Version과 소스 색인 |
| [NetBox 네트워크 기준선](netbox-network-baseline-contract.md) | 승인 기준선·AWS 대조·TLS·판정 |
| [Prowler 수동 보정 계약](prowler-import-contract-addendum.md) | 저장된 원본의 예외적 import. 정기 S3 수집과 구분 |
| [PF 검증 기준](proof-finding-verification.md) | Proof/Finding 작성 템플릿·통제별 판정·회귀 검증 |
| [TVM 자동 검증](tvm-hybrid-verification.md) | 현재 자동 원본 대조·표 계약. 파일명은 기존 링크 호환을 위해 유지 |
| [Wazuh 운영 구성](wazuh-scf-iem-integration.md) | private Manager/Indexer·승인 package/FIM 기준선 |
| [2026-10-06 보안 검토 개선 적용 절차](security-review-2026-10-06-remediation.md) | 과제별 반영 위치·배포 전 확인·계정 설정·결정 필요 항목·검증 기준 |

`tvm-targets.example.json`, `instance-type-applicable-controls-draft.csv`는 참고 설정·초안 데이터다.
Markdown 정리 대상과 별개로 원본을 유지했으며, 운영 설정이나 적용성 승인 결과로 간주하지 않는다.

## 통합한 개발 기록

개인 작업 계획, 일회성 QA, 스크럼 브리핑, PR 전용 검증 계획, Sprint 1/ZIP 기록 등 12개 문서는
[개발 이력·검증 기록 요약](development-history-summary.md) 하나로 통합했다.
원본 파일명, 정리 이유, 핵심 결정과 당시 검증 한계를 함께 남겼다.
원문은 요약에 기록한 Git 기준 커밋에서 복구할 수 있다.

## 유지보수 원칙

새 문서는 목적·적용 범위·선행조건·검증 방법·한계를 명시한다.
개인 PC 절대 경로, 대화용 지시, 일회성 패치 전달 메모와 중복 진행 보고는 공식 문서에 넣지 않는다.
검증 결과에는 기준 커밋·환경·실행 여부를 구분하며, 과거 통과 건수를 현재 보장으로 재사용하지 않는다.
로컬 산출물은 `output/`에 생성될 수 있으나 Git 미포함 캡처를 필수 문서 링크로 만들지 않는다.
문서 변경 시 관련 README·상대 링크와 실제 파일 경로를 함께 확인한다.
