# 개발 이력·검증 기록 요약

> 용도: 과거 개발 판단과 검증 범위를 보존하는 참고 기록. 현재 API 계약·운영 상태·실행 승인 문서가 아니다.
>
> 정리일: 2026-10-05 · 원본 기준 커밋: `a1e816be334f4f933236d8bf7c9b88c53a0d3fdb`

개인 기획, 스크럼 발표, 일회성 QA 및 특정 PR/Sprint 자료를 한 문서로 통합했다.
현재 개발·운영에 필요한 계약과 재현 가능한 절차는 [문서 안내](README.md)의 공식 문서로 이관했다.
아래 결과는 원문에 기록된 당시 결과이며 이번 문서 정리에서 테스트·배포·외부 서비스 조회를 다시 수행한 것이 아니다.

## 통합 대상과 분류

| 기존 파일 | 정리 이유 | 유지한 내용·현재 안내 |
| --- | --- | --- |
| `ai-assist-feature-plan.md` | 개인 담당·일정 및 구현 안내 중복 | 수동 생성·DB 근거·자동 판정 금지 → [AI 구현](ai-assist-implementation.md) |
| `chibbo-company-preparation-draft.md` | GRC 제품 외 가상기업 준비 초안 | 합성 데이터·5인 역할·SaaS 시나리오 → 아래 가상기업 요약 |
| `design-system-qa-2026-10-05.md` | 날짜별 검사 보고 및 Git 미포함 산출물 링크 | 검증 결과 → 아래 QA 요약, 실행 절차 → [디자인 시스템](grc-operations-dashboard-design-system.md) |
| `instance-workflow-local.md` | localStorage 초기 구현·과거 501 설명·중복 ERD | 프로토타입 한계 → 아래 Sprint 요약, 현재 실행 → [로컬 개발](local-development-guide.md) |
| `local-infrastructure-and-costs.md` | 특정 날짜 AWS 관측·로컬 미배포 메모 | 확인 범위·구조적 비용 축 → 아래 인프라 요약 |
| `pr-57-remote-e2e-runbook.md` | 특정 PR head의 No-Go 판정·현재 수집기와 다른 인자 계약 | 당시 차단 조건 → 아래 PR 요약, 현재 canary → [Drive 수집기](google-sheets-ledger-collector.md) |
| `retest-result-history-research-and-plan-addendum.md` | 서로 대체된 입력·템플릿·권한 기획 누적 | 확정된 재시험 의미 → [재시험 계약](retest-contract.md), 변경 과정 → 아래 조사 요약 |
| `retest-template-coverage-research.md` | 조사 과정·당시 seed 분포를 현재 전체 계약처럼 표기 | 출처·별칭 매핑 금지·결과 위조 금지 → 아래 조사 요약 |
| `scrum-live-verification-briefing.md` | 발표용 설명·당시 완료/미배포 상태 | 조회와 저장 분리·불변 스냅샷 → 아래 검증 계보 요약 |
| `scrum-master-delivery-briefing.md` | 작성자별 병합 실적·발표 대본·중복 기술 설명 | 주요 PR·검증 계보 → 아래 검증 계보 요약 |
| `sprint1-files.md` | 특정 ZIP/브랜치 기준 변경 파일 목록 | 변경 범주 → 아래 Sprint 요약. 전체 파일은 Git 원문 참고 |
| `sprint1-guide.md` | 개인 PC 경로·ZIP 배포·과거 Sprint 범위 | 당시 기능·검증 경계 → 아래 Sprint 요약, 재사용 명령 → [로컬 개발](local-development-guide.md) |

기존 `pf검증방법.md`는 공식 검증 템플릿이므로 삭제·요약하지 않고 `proof-finding-verification.md`로 이름을 정리했다.
API·보안·연동 계약은 별도 공식 문서로 유지했다.

## 1. AI 기획과 로컬 검증

2026-09-30~10-01 기획은 통제 상세 네 카드와 인스턴스별 운영 브리핑을 한 요청씩 수동 생성하는 범위였다.
초기 개인 일정은 10월 5일 개발 마감, 6~7일 통합 QA를 목표로 했으며 완료나 배포를 보장하는 일정은 아니었다.
고정 목업 문장, FE 통계, 브라우저 로컬 과제를 실제 AI 근거로 사용하지 않고 서버가 읽은 DB 기록만 사용하기로 했다.
자유 질문·원본 문서 검색·자동 조치·새 준수 판정·결과 영구 저장은 제외했다.

후속 확정은 Responses 유지, `gpt-6-luna`, 일일 예산 기본 $5, 가상 데이터 우선 검증이다.
실제 운영 메타데이터 전송은 팀 내부 승인 후 허용하며 원본 문서·개인정보는 보내지 않는다.
API 키·비용은 홍석현님, AWS 설정·운영 배포는 육은서님 담당이다. 설정과 절차의 기준은 [AI 연결 가이드](ai-api-connection-guide.md)다.

2026-10-05 구현 기록:

| 검증 | 당시 결과·한계 |
| --- | --- |
| AI BE | Python 3.14·실제 로컬 PostgreSQL 16에서 39개 통과 |
| 배포 비밀값 경계 | 5개 통과, bash/jq 직렬화 1개는 도구 부재로 건너뜀 |
| FE | AI 9개, 타입·lint·빌드 통과. 기존 미사용 함수 경고 3개 |
| CloudFormation 정적 검사 | 오류 없음, 기존 경고 3개. 실제 스택 적용 아님 |
| 가상 smoke | 두 내부 API `200 / complete`, 재실행 후 예약 2회/$0.0072 유지 |
| 실제 OpenAI·운영 | 키 미설정으로 실제 OpenAI 미호출. 운영 데이터 전송·AWS 적용·활성화 미실행 |

DB 검증은 격리된 로컬 Python/PostgreSQL 환경에서 수행됐고 Docker Compose 실행 검증은 아니었다.
2026-10-01의 npm audit 13건(critical 1, high 7, moderate 3, low 2)은 당시 lockfile 조사 기록이며,
현재 취약점 수나 실제 악용 가능성의 판정으로 쓰지 않는다.

## 2. 디자인 시스템·담당자 설정 QA

2026-10-05 UI 정리는 NativeSelect·FormField·Table·Button·StatusBadge와 의미 색상 토큰을 공통화했다.
증적 관리의 320px 가로 넘침, 입력 Label 연결과 대기 배지 표현을 보완했다.
변경 전 `5961472`의 제품 TSX 45개에서 소스 규칙 위반 159건(원시 UI 127, 직접 팔레트 32)이었고,
변경 후 46개 파일에서 0건이었다. 이는 사용자 결함 159개의 독립 검증을 뜻하지 않는다.

당시 headless Chrome의 1440×1000·320×800에서 20개 확인 지점, FE 전체 테스트 103개,
검사기 테스트 6개(전체 103개에 포함), 타입·lint·빌드가 통과했다.
API 화면은 loopback 읽기 전용 fixture, 일부 증적 화면은 로컬 샘플 모드였다.
운영 API·DB, 모든 로딩/권한 조합, 스크린리더, 실제 400% 확대, 대비 수치·다른 브라우저는 미검증이었다.
320px 통과나 Shadcn/ui 사용을 전체 접근성 준수로 보고하지 않는다.

담당자 설정 탭은 같은 날짜의 읽기 전용 fixture·Chrome에서 순서·직접 링크·키보드 이동·조회 전용 제어 숨김·
데스크톱/320px 등 4개 확인 지점을 통과했다. 실제 담당자 변경 요청·운영 배포는 수행하지 않았다.
2026-10-03 권한 기록은 BE 347개 중 319개 통과/28개 건너뜀, 추가 권한 회귀 8개, FE 25개 및 타입·빌드 통과였다.
현행 권한 기준은 [SAML·담당자 권한](saml-assignee-authorization.md), 재실행은 각 공식 문서를 따른다.

## 3. Sprint 1과 브라우저 로컬 프로토타입

초기 `16e857a` 기반 ZIP/브랜치 작업은 인스턴스 조회·생성, Common Control 일괄 적용,
실패 경고의 개선·예외 연결, Issues·History DB 연결과 개발 프록시 통합을 다뤘다.
`sprint1-files.md`는 BE 도메인 서비스·저장소, FE 인스턴스/개선 화면, 프록시, migration 0005 및 테스트의 변경 목록이었다.

2026-09-26 localStorage 프로토타입은 과제 생성·조치·예외 승인·재시험·종결과 만료 안내를 시뮬레이션했다.
저장 키는 `gapzero.local-workflow.v1`이며 다중 탭의 완전한 동시성·서버 권한·팀 공유 DB를 보장하지 않았다.
대시보드 집계 보완은 선택 인스턴스별 미종결 로컬 과제와 기한 정렬·상세 링크를 연결했다.
현재 대시보드의 해당 로컬 집계와 DB 기반 개선 화면이 동기화되지 않는 경계는 [대시보드 구현](grc-operations-dashboard-implementation.md)에 남긴다.

당시 초기 workflow 7개, 후속 dashboard 6개 등과 타입·lint·빌드·브라우저 동선이 확인됐다.
Sprint 병합 기록은 FE 14개, BE 61개 중 55개 통과/6개 PostgreSQL 환경 의존 건너뜀이었다.
Windows 빌드는 최초 libuv 종료 오류 후 재실행 exit 0이었다. 운영 RDS 검증은 아니었다.
당시 “공통 알림 제외”는 현재 제품 전체 설명이 아니다. 후속 [공통 알림](notifications-implementation.md)이 별도로 구현됐다.
이전 ZIP 덮어쓰기·개인 PC 경로는 재사용 절차에서 제외했다.

## 4. 재시험 설계 변경과 템플릿 조사

기획은 결과 이력 조회 → 수동 ID 입력 → 후보 선택 → 통제별 활성 템플릿 하나로 발전했다.
`execution_mode` 및 복수 시험 정의 선택 기획은 현행 `collection_mode`·단일 `test_template` 계약으로 대체됐다.
증적은 같은 통제에 연결된 사용 가능 버전으로 한정하고, 자동 요청을 최종 결과처럼 표시하지 않는 원칙을 유지했다.
초기 역할 기반 조회·tester 전용 쓰기는 이후 담당자 기반 정책으로 바뀌었다.

노션 기획의 110개와 초기 카탈로그 121개 중 코드가 정확히 일치한 94개를 우선 매핑했다.
`CNT/CON`, `INP/INF` 등을 이름만으로 자동 별칭 처리하지 않았고, 나머지 27개는 통제 목적·원천·평가 한계를 별도로 검토했다.
조사 문서에는 단계별로 수동 95/자동 24/하이브리드 2, 이후 수동 94/자동 24/하이브리드 3 등이 기록됐다.
그 뒤 TVM 자동화와 인스턴스별 취득 방식이 변경됐으므로 이 숫자를 현재 전체 분포로 고정하지 않는다.

근거는 [NIST CSF 2.0](https://www.nist.gov/cyberframework), [SP 800-53](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final),
[SP 800-53A](https://csrc.nist.gov/pubs/sp/800/53/a/r5/final), 개인정보 보호법 등 원문 조사였다.
REST 경로·커서·수동/자동 분류는 표준이 직접 지정한 것이 아니라 제품 결정이었다.
복구 성공·승인 적절성·법적 근거를 단일 API 플래그만으로 증명할 수 없다는 한계를 유지한다.
당시 노션 원문과 조사 결과를 이번 검수에서 다시 열람·검증하지 않았다.

현재 수동/자동/하이브리드 완료 조건, 담당자 검사, 이력과 대기 요청의 구분은 [재시험 계약](retest-contract.md)을 따른다.

## 5. Test & Review 계보와 병합 브리핑

2026-09-30 브리핑은 PR #25 재시험, #26 실제 제공자·Prowler import, #27 관리 포트 판정,
#28 도메인 분리, #29 하이브리드 수집의 병합을 설명했다. 당시 기준점은 `f68d125`였다.
현재 수집 범위·운영 확인의 근거로 당시 PR 목록만 재사용하지 않는다.

핵심 관계는 Common Control → Instance Control → Test Run → 특정 Evidence Version이다.
이는 Python 클래스 상속이 아니라 관계형 소유·외래 키·불변 버전 계보다.
화면 GET/새로고침은 조회이고, 주기 워커 또는 명시적 저장만 시험·스냅샷을 만든다.
`rolling`은 사용 가능한 버전을 찾고 `snapshot`/Test Run은 당시 버전을 고정한다.
제공자 인증·TLS·네트워크·형식 오류를 Pass로 바꾸지 않는다.

당시 live 브리핑은 BE live 13개·app 14개, FE 렌더링 3개와 타입·lint 통과를 기록했다.
스케줄러·worker·제공자 설정·자동 evaluator의 당시 미배포 상태는 현재 운영 상태를 뜻하지 않는다.
Prowler 업로드 창·직접 import 설명은 현재 정기 S3 수집 및 예외적 수동 보정 계약과 구분한다.

## 6. PR #57 원격 검증 계획

2026-10-03 런북은 PR head `9615280294c014d71efb50e322244b5ed566f342`를 기준으로 작성됐으며 실제 원격 실행은 하지 않았다.
당시 `--instance-id` 부재, 배포 unit의 격리 인자 누락, Drive IDs·62개 규칙·raw XLSX 계보 미확인으로 **No-Go**였다.
“규칙 1–7, 25, 29 기대 Fail”은 그 입력 manifest의 조건이지 현재 모든 수집의 기대 결과가 아니다.

보존한 일반 원칙은 배포 SHA/digest 확인, 전용 인스턴스 격리, 고정 입력·시각,
before/after와 다른 인스턴스 불변성, 원본 버전·해시·판정 연결, 중복 실행 검증이다.
권한 거부·timeout은 inconclusive, 실제 불일치는 failed이며 부분 실패도 성공처럼 보고하지 않는다.
중단·복구는 새 실행과 scheduler를 통제하고 불변 증적·시험·감사 기록을 삭제하지 않는 방식이다.
SSH·임의 셸·포트 포워딩을 전용 검증의 승인 수단으로 확대하지 않는다.

현재 수집기는 raw XLSX와 `--only-instance-rules --instance-id`를 지원한다.
실행 조건은 [Drive 수집기](google-sheets-ledger-collector.md)의 현행 canary·중단·복구 절차를 따른다.
과거 No-Go가 자동 해제됐거나 운영 검증이 완료됐다고 간주하지 않는다.

## 7. 인프라 관측과 비용 축

2026-09-30 읽기 전용 AWS 조회 기록은 NetBox stack CREATE_COMPLETE, private EC2 `t3.medium`,
private·암호화·single-AZ RDS `db.t4g.medium`/gp3 40GiB/7일 백업, VPC ALL Flow Log를 확인했다.
그 문서의 NetBox 연동·실패 저장 경로는 당시 로컬 변경이었으며 공개 GapZer0 런타임의 크기·CI 실행은 재확인하지 않았다.

관리할 비용 축은 EC2/EBS, RDS/백업·autoscaling, NAT 시간·처리량, public IPv4,
Flow Logs/S3 보존·요청, Secrets Manager, private DNS와 외부 데이터 전송이다.
구체적 월 금액은 산출하지 않았고 현재 비용은 담당자가 실제 계정의 Cost Explorer/Budgets와 해당 시점 단가로 확인해야 한다.
비밀값 출력·TLS 검증 우회·감사 기록 삭제를 비용 절감이나 복구 절차로 사용하지 않는다.
구성 계약은 [AWS 안내](../infra/aws/README.md), [NetBox 기준선](netbox-network-baseline-contract.md)을 따른다.

## 8. 가상기업 준비 초안

치뽀컴퍼니 초안은 5인 채용 지원 SaaS의 운영 흔적을 만드는 별도 PoC였다.
법인·채용지원 서비스·플랫폼·HR·자산관리 시스템은 관리 범위이고,
AWS·GitHub·Entra·NetBox는 운영 근거의 공급원으로 구분했다.

합성 고객사 2곳, 공고 3개, 지원자 15명, 이력서 5개를 제안했다.
실제 개인정보·이력서·고객사 자료는 제외하고 운영 요청자와 승인자를 나누는 역할표를 준비하기로 했다.
회사 역할표, 데이터 흐름, 개인정보 안내, 보유·파기 기준, 접근권한 대장, 자산·공급자 대장,
변경·취약점 기록, 사고·복구 기록을 최소 운영 자료로 제안했다.

격리된 시험 환경에서 보유기간 초과·교차 테넌트 차단·삭제 요청·공개 파일 위험·퇴사자 회수·백업 복구를 검증하는 기획이었다.
보유기간·배포 위치·시험 경계를 확정해야 하며, 실제 구축·법적 적합성·GRC 출시 완료를 증명한 문서는 아니다.
팀원의 실제 역할과 유사한 가상 직원 이름, 개인 원본 경로와 장문 일정은 요약에서 제외했다.

## 원문 조회와 복구

통합한 12개 원본은 정리 전 Git 커밋에 보존돼 있다. 예를 들어 저장소 루트에서:

```bash
git show a1e816be334f4f933236d8bf7c9b88c53a0d3fdb:docs/pr-57-remote-e2e-runbook.md
```

이 명령은 원문을 읽기만 한다. 다른 원문은 위 통합 대상 표의 파일명으로 바꿔 조회한다.
현재 실행 절차를 복구하기 위해 과거 ZIP·스크립트로 프로젝트 전체를 덮어쓰지 않는다.
