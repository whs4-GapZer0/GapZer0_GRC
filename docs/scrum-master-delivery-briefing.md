# GapZer0 스크럼 마스터 브리핑 — 통제 검증, 증적, 재시험

작성일: 2026-09-30
GitHub 기준점: [`main` / `f68d125`](https://github.com/whs4-GapZer0/GapZer0_GRC/commit/f68d125dddbe834fe25e2aea51831f342c87967c) (PR #29 병합)
목적: 이전 Test & Review 실연동·실시간 스냅샷·재시험 브리핑과 `6kitty`의 병합 이력을 한 문서에서 설명한다.

> 이 문서는 기존 문서를 대체하지 않는다. 기존 문서의 사실을 보존한 **통합 브리핑**이며, GitHub `main`에 병합된 결과와 로컬에서만 준비 중인 초안을 명확히 분리한다.

![통합 구현 구성도](../output/architecture/scrum-implementation-map.png)

- [PlantUML 원본](../output/architecture/scrum-implementation-map.puml)
- [편집 가능한 PowerPoint](../output/architecture/scrum-implementation-map.pptx)

## 1. 한 문장 요약

GapZer0는 카탈로그의 통제를 인스턴스 범위에 적용하고, 증적의 **불변 버전**을 근거로 시험 이력을 남긴다. Test & Review는 네 도메인에서 AWS·Microsoft Graph·GitHub를 실시간으로 읽고, Prowler 결과는 업로드된 증적 버전으로 import하며, 개선과제의 재시험은 통제별 시험 템플릿의 수집 방식을 따라 수동 기록 또는 자동 검증 대기로 갈린다.

## 2. 통합 대상과 상태

| 출처 | 이 문서에 반영한 핵심 | 상태 |
| --- | --- | --- |
| [Test & Review 실연동 브리핑](https://github.com/whs4-GapZer0/GapZer0_GRC/blob/0141cde/docs/scrum-test-review-real-integration-briefing.md) | 실제 제공자 조회, Prowler import, Evidence Version 계보, PR #26·#27 운영 확인 | GitHub 병합 문서 |
| `docs/scrum-live-verification-briefing.md` | 화면 조회와 주기 저장의 분리, 스냅샷 불변성, collector 실패 시 `inconclusive` | 로컬 초안 — 아직 GitHub `main` 병합 전 |
| 재시험 구현 PR #25 | 통제별 템플릿으로 수동/자동 재시험을 결정하고, 개선과제·증적·Test Run을 연결 | GitHub 병합 |
| 도메인 분리·하이브리드 PR #28·#29 | 실시간 화면의 도메인 경계와 `hybrid_collection` 수집 방식을 확정 | GitHub 병합 |

로컬 초안에는 live snapshot worker의 운영 스케줄, NetBox 관련 파일 등 아직 병합되지 않은 변경도 포함되어 있다. 이 브리핑에서는 이를 완료 기능으로 말하지 않고, 아래의 **운영 전제/후속 작업**으로만 다룬다.

## 3. 관계 계보: 클래스 상속이 아니라 관계형 소유와 버전

`Framework → Framework Release → Common Control → Common Control Revision`은 기준 체계와 통제 정의의 계보다. `Instance → Instance Control`은 그 통제를 조직·서비스·시스템 범위에 실제로 적용한 관계다. 같은 `Common Control`이라도 Instance가 다르면 시험·증적·개선과제는 분리된다.

```text
Common Control ──────────────┐
  ├─ Common Control Revision │ 표시 문구·평가 기준의 버전
  └─ Test Definition         │ 통제별 활성 템플릿은 정확히 하나
       └─ Definition Revision│ 수집 방식·시험 방법·통과 기준
                             ▼
Instance ──< Instance Control ──< Test Run >── Test Run Evidence ──> Evidence Version
                                  ▲                                      ▲
Issue / 개선과제 ──< Retest ──────┘                        Evidence Asset ──< Version
```

중요한 구분은 다음과 같다.

- `Evidence Asset`은 증적의 논리적 항목이고, `Evidence Version`은 SHA-256과 저장소 object version을 가진 불변 파일 버전이다.
- `rolling` 증적 연결은 현재 사용 가능한 최신 버전을 찾는다. `snapshot` 연결과 `Test Run Evidence`는 시험 당시의 **정확한 버전**을 고정한다.
- `Test Run`은 어느 `Test Definition Revision`으로 시험했는지와 어느 `Instance Control`을 시험했는지를 함께 보관한다. 따라서 과거 시험의 기준과 근거가 이후 파일 교체에도 바뀌지 않는다.
- 개선과제(`Issue`)는 Instance Control에 귀속된다. 재시험 화면이 별도의 수동/자동 선택지를 제시하지 않고, 해당 통제의 활성 템플릿을 서버가 조회하는 이유다.

## 4. `6kitty`가 GitHub에 병합한 작업 묶음

### 기반 제품과 운영 경로

| 작업 묶음 | 포함 내용 | GitHub 근거 |
| --- | --- | --- |
| 제품 골격과 화면 | 대시보드, 인스턴스·증적 운영, 공통 통제 카탈로그, 화면 정리 | [초기 FE 작업](https://github.com/whs4-GapZer0/GapZer0_GRC/commits/main?author=sixeunseoth%40gmail.com) |
| 배포·인증·API | EC2 OIDC/ECR/RDS/TLS 배포, Flask Swagger/OpenAPI, IAM Identity Center SAML 로그인, 배포 하드닝 | [PR #3](https://github.com/whs4-GapZer0/GapZer0_GRC/pull/3), [PR #7](https://github.com/whs4-GapZer0/GapZer0_GRC/pull/7), [관련 커밋](https://github.com/whs4-GapZer0/GapZer0_GRC/commits/main?author=sixeunseoth%40gmail.com) |
| 통제·검증 UX | 통제 용어 정리, 증적 연결, 인스턴스별 통제 검증 대시보드 | [PR #12](https://github.com/whs4-GapZer0/GapZer0_GRC/pull/12) |

### 이번 검증 흐름

| 순서 | 무엇을 병합했나 | 사용자에게 보이는 결과 | 근거 |
| --- | --- | --- | --- |
| 1 | 재시험 쓰기 모델과 템플릿 기반 컨텍스트 | 개선과제에서 대상 통제·템플릿·사용 가능한 증적을 자동으로 읽는다 | [PR #25](https://github.com/whs4-GapZer0/GapZer0_GRC/pull/25) · [`3019a8d`](https://github.com/whs4-GapZer0/GapZer0_GRC/commit/3019a8d) |
| 2 | 실제 제공자 조회와 Prowler import | AWS·Graph·GitHub 관측값과 저장된 시험 이력을 Test & Review에 함께 표시한다 | [PR #26](https://github.com/whs4-GapZer0/GapZer0_GRC/pull/26) · [`ec16053`](https://github.com/whs4-GapZer0/GapZer0_GRC/commit/ec16053) |
| 3 | Security Group 관리 포트 판정 수정 | 공개 80/443을 실패로 보지 않고, 공개 SSH 22·RDP 3389만 실패 대상으로 판정한다 | [PR #27](https://github.com/whs4-GapZer0/GapZer0_GRC/pull/27) · [`7455924`](https://github.com/whs4-GapZer0/GapZer0_GRC/commit/7455924) |
| 4 | Test & Review 도메인 소유권 분리 | 아래 네 도메인만 새 실시간 제공자 화면을 쓰고, 나머지는 기존 구현을 유지한다 | [PR #28](https://github.com/whs4-GapZer0/GapZer0_GRC/pull/28) · [`0ad18e4`](https://github.com/whs4-GapZer0/GapZer0_GRC/commit/0ad18e4) |
| 5 | 하이브리드 수집 방식 | AST-C-06, AST-E-01은 사람의 승인 증적과 자동 관측을 모두 요구할 수 있다 | [PR #29](https://github.com/whs4-GapZer0/GapZer0_GRC/pull/29) · [`4355246`](https://github.com/whs4-GapZer0/GapZer0_GRC/commit/4355246) |

`6kitty`의 GitHub 커밋은 위 PR 외에도 카탈로그, 데이터베이스 부트스트랩, API 호환성, 배포 문서·검증을 포함한다. 이 문서에서는 스크럼에서 설명할 수 있도록 그 이력을 “기반 제품과 운영 경로” 및 “검증 흐름”으로 묶었다. 개별 커밋 전체는 [GitHub author 이력](https://github.com/whs4-GapZer0/GapZer0_GRC/commits/main?author=sixeunseoth%40gmail.com)에서 확인할 수 있다.

## 5. Test & Review와 Prowler의 실제 동작

### 실시간 제공자 화면

`FE/lib/test-review-domain-mode.ts`는 아래 네 도메인만 `live`로 분기한다. 다른 도메인을 실시간 제공자 화면으로 강제로 바꾸지 않는다.

| 도메인 | 대표 통제 | 제공자 및 관측 |
| --- | --- | --- |
| Secure Configuration | SCF-C-01 | AWS S3 Public Access Block, 기본 암호화 |
| System and Network Security | SNS-C-01 | AWS EC2 Security Group의 인터넷 공개 SSH/RDP |
| Identity and Access Management | IAM-C-02, IAM-E-02 | AWS IAM credential report, Microsoft Graph MFA·redirect URI·자격증명 만료 |
| Application Security | APP-E-01 | GitHub 기본 브랜치 보호, 최근 GitHub Actions |

통제 상세의 조회 요청은 `GET /api/v1/instance-controls/{instanceControlId}/verification`이다. `verification/service.py`는 저장된 `Test Run + Evidence Version` 이력과 `live.collect()`의 현재 관측값을 한 응답으로 조합한다. 화면을 열거나 새로고침해도 증적이나 Test Run을 만들지 않는 읽기 전용 요청이다.

제공자 인증·권한·연결이 실패하면 collector는 Pass를 만들지 않고 `inconclusive`을 반환한다. Wazuh는 private Manager/Indexer 배포 구성으로 전환했다. 연결이 성공한 뒤 SCF-C-02의 승인 기준선 또는 agent가 없으면 이는 `inconclusive`이 아니라 `개선 필요`다.

### Prowler는 실시간 API가 아니다

Prowler JSON/OCSF는 외부에서 생성한다. 이후 아래 흐름으로 불변 시험 근거가 된다.

1. Evidence 업로드로 원본 파일을 S3의 versioned object와 `Evidence Version`으로 저장한다.
2. 대상 `Instance Control`에 rolling 또는 snapshot으로 연결한다.
3. 사용자가 Evidence Version, 시험 정의 revision, 허용된 Prowler check를 명시해 import한다.
4. 서버가 저장된 object와 SHA-256, Instance 범위, 통제 연결을 확인한다.
5. 허용된 check만 특정 `Evidence Version`에 연결된 `Test Run`으로 남긴다.

이 설계는 현재 AWS/GitHub 상태와 과거 특정 시점의 Prowler 파일을 섞지 않는다. 이전 실연동 브리핑 기준으로 실제 운영 Prowler 증적은 아직 업로드되지 않았으므로, 첫 운영 파일을 올려 import하는 작업은 별도로 남아 있다.

## 6. 개선과제 재시험: 템플릿이 흐름을 정한다

재시험 컨텍스트 API는 개선과제에서 `Instance Control → Common Control → 활성 Test Definition Revision`을 조회한다. 활성 템플릿이 하나가 아니면 서버가 설정 오류로 막는다. 사람이 opaque ID를 입력하지 않는다.

| 템플릿의 `collection_mode` | 재시험 UX와 저장 동작 | 현재 경계 |
| --- | --- | --- |
| `manual_upload` | 승인되고 유효한 Evidence Version을 선택한 뒤 결과를 기록한다 | `workflow.retests`, `testing.test_runs`, `test_run_evidence`를 같은 흐름으로 생성 |
| `automated_collection` | 결과 입력을 보이지 않고 **자동 검증 요청**을 만든다 | `planned` Test Run과 `pending_automation` 요청, 화면 문구는 `자동 검증 대기` |
| `hybrid_collection` | 사람의 승인 증적을 근거로 기록할 수 있고 자동 검증 요청도 할 수 있다 | AST-C-06, AST-E-01의 최신 revision에 적용 |

자동 재시험은 최종 Pass/Fail을 꾸며 내지 않는다. 현재 병합된 범위에서 자동 경로는 큐 요청과 계획된 Test Run까지다. 실제 collector/evaluator가 이 요청을 소비해 관측값·증적·최종 판정을 기록하는 운영 연결은 후속 작업이다.

카탈로그 seed 기준 분포는 수동 95개, 자동 24개, 하이브리드 2개다. 이 비율은 UI의 선택값이 아니라 통제별 템플릿 revision에서 결정된다.

## 7. 코드에는 있으나 운영 완료라고 말하면 안 되는 것

| 항목 | 구현 상태 | 운영에 필요한 다음 조건 |
| --- | --- | --- |
| Live verification snapshot worker | `snapshots.py`, worker, migration으로 불변 JSON·Evidence Version·Test Run 저장 로직이 있다 | 플랫폼 스케줄러, 실행 역할, 제공자 secret, 실패 알림을 배포해야 한다 |
| 자동 재시험 최종 판정 | 큐 요청과 `자동 검증 대기`는 있다 | evaluator/collector가 요청을 소비하고 결과와 증적을 작성해야 한다 |
| Prowler 운영 결과 | import 계약·API·UI가 있다 | 실제 JSON/OCSF 파일 업로드, 통제 연결, 허용 check 선택이 필요하다 |
| Wazuh | private Manager/Indexer 템플릿, SCF-C-02 기준선 판정, IEM-C-06/C-07 Indexer 수집을 구현 | 스택 배포, endpoint agent 등록, 사람이 검토·승인한 package/FIM 기준선 주입이 필요하다 |
| 배포 확인 | 이전 브리핑은 PR #27까지의 [배포 실행](https://github.com/whs4-GapZer0/GapZer0_GRC/actions/runs/36663971537)과 브라우저 확인을 기록한다 | PR #28·#29까지 포함한 현재 `main`에 대해서는 배포 후 다시 확인해야 한다 |

## 8. 스크럼에서 60초로 말하면

“이번에는 Test & Review를 화면 목업에서 끝내지 않고, 네 개 보안 도메인에 대해 AWS·Graph·GitHub의 현재 관측값과 저장된 시험 이력을 함께 보이도록 연결했습니다. 단, 화면 새로고침은 읽기 전용이고 자동 저장과는 분리돼 있습니다. Prowler는 실시간 API가 아니라 업로드한 불변 Evidence Version을 통제에 연결해 import합니다. 개선과제의 재시험은 통제별 템플릿이 수동·자동·하이브리드를 결정하므로, 화면에서 임의로 방식을 고르지 않습니다. 자동은 현재 ‘자동 검증 대기’ 요청까지만 만들며, 최종 판정 worker 연결은 남아 있습니다. GitHub `main`에는 재시험, 실연동, 포트 판정 수정, 도메인 분리, 하이브리드 수집까지 병합되어 있고, live snapshot 운영 스케줄과 실제 자동 evaluator는 다음 운영 작업입니다.”

## 9. 근거 코드와 원본 문서

- 실시간 조회 응답: `BE/gapzero/verification/service.py`, `BE/gapzero/verification/live.py`
- 주기 스냅샷 저장: `BE/gapzero/verification/snapshots.py`, `BE/live_verification_snapshot_worker.py`, `database/migrations/0009_live_verification_snapshots.sql`
- Prowler import: `BE/gapzero/prowler/handlers.py`, `BE/gapzero/prowler/service.py`, `database/migrations/0008_prowler_imports.sql`
- 재시험 컨텍스트·수동 기록·자동 요청: `BE/gapzero/retests/service.py`, `database/migrations/0007_retest_results.sql`
- 하이브리드 수집 전환: `database/migrations/0010_hybrid_retest_collection.sql`
- Test & Review 도메인 경계: `FE/lib/test-review-domain-mode.ts`
- 보존한 원본: [실연동 브리핑](https://github.com/whs4-GapZer0/GapZer0_GRC/blob/0141cde/docs/scrum-test-review-real-integration-briefing.md), [실시간 브리핑 초안](scrum-live-verification-briefing.md)
