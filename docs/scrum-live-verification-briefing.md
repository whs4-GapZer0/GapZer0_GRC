# 실시간 Test & Review 스크럼 브리핑

## 이번 작업의 결과

통제 상세의 Test & Review 탭이 실제 보안 제공자 조회 결과를 표시합니다. 화면은 `GET /api/v1/instance-controls/{instanceControlId}/verification`에서 시험 정의, 주기 요약, 저장된 증적별 시험 결과, 실시간 관측값을 함께 받습니다. 관측값은 출처, 대상, 수집 시각, 판정, 원본 참조, 요약으로 구성됩니다.

별도의 주기 워커는 기한이 된 통제를 수집해 JSON 증적과 시험 실행 이력을 만듭니다. 사용자가 탭을 열거나 새로고침해도 증적이나 다음 시험 일정은 바뀌지 않습니다.

![실시간 Test & Review 구성도](../output/architecture/live-verification-test-review.png)

- [PlantUML 원본](../output/architecture/live-verification-test-review.puml)
- [편집 가능한 PowerPoint](../output/architecture/live-verification-test-review.pptx)

## 구성과 데이터 관계

이 구현에는 Python 클래스 상속 계층이 없습니다. 대신 통제, 시험 정의, 증적, 시험 실행이 외래 키와 연결 테이블로 이어집니다. 스크럼에서 말하는 "상속"은 이 데이터 계보를 뜻합니다.

```text
catalog.common_controls
  ├─ 최신 common_control_revision → Instance Control의 표시·통과 기준
  ├─ testing.test_definitions
  │    └─ test_definition_revisions
  └─ grc.instance_controls
       └─ testing.test_runs → test_definition_revision
            └─ testing.test_run_evidence
                 └─ evidence.evidence_versions
                      └─ evidence.evidence_assets

testing.live_verification_snapshots
  ├─ test_run_id        → testing.test_runs
  ├─ evidence_version_id → evidence.evidence_versions
  └─ (instance_control_id, scheduled_for) 1회성 주기 키
```

`service.control()`은 Instance Control에서 Common Control과 최신 revision을 읽어 화면의 설명과 통과 기준을 구성합니다. 스냅샷 워커는 같은 Common Control에 `자동 Test & Review 스냅샷` 시험 정의와 revision을 재사용하거나 처음 한 번 만듭니다. 그 revision을 Test Run에 기록하고, Test Run과 Evidence Version을 `test_run_evidence`로 연결합니다.

스냅샷 레지스트리는 Test Run을 기본 키로, Evidence Version을 유일 키로 둡니다. 또 통제와 예정 시각의 조합도 유일합니다. 따라서 같은 주기를 두 번 적재할 수 없습니다. DB 트리거는 스냅샷 레지스트리, 연결된 Test Run, 연결된 Evidence Version의 수정과 삭제를 막습니다.

## 요청 흐름과 저장 흐름

### 화면 조회

통제 상세 페이지는 `getInstanceControlVerification()`으로 verification endpoint를 호출하고, 응답을 `LiveTestReview`에 전달합니다. 백엔드는 권한 범위 안의 Instance Control을 확인한 뒤 다음 두 종류의 데이터를 합칩니다.

1. `testing.test_runs`, `test_run_evidence`, `evidence_versions`, `evidence_assets`에서 읽은 저장된 시험 이력
2. 통제 키에 매핑된 실제 제공자 collector가 반환한 실시간 관측값

이 요청은 읽기 전용입니다. 화면 조회가 증적을 만들지 않도록 서비스와 스냅샷 워커를 분리했습니다.

### 주기 스냅샷

플랫폼 스케줄러가 `live_verification_snapshot_worker`를 실행하면 워커는 대상 통제의 최근 완료 시각과 주기를 비교합니다. 기한이 아니면 제공자 호출과 저장을 모두 건너뜁니다. 기한이 되면 다음 순서로 처리합니다.

1. 실제 collector 결과를 정규화하고 전체 판정을 계산합니다.
2. 관측값과 예정 시각을 포함한 정렬된 JSON을 만들고 SHA-256을 계산합니다.
3. JSON을 private evidence object store에 버전으로 저장합니다.
4. Evidence Asset과 Evidence Version, rolling control link, Test Run, Test Run Evidence를 만듭니다.
5. snapshot registry와 audit event를 같은 트랜잭션에 기록합니다.

통제별 advisory lock을 제공자 호출 전에 획득합니다. 워커가 동시에 떠도 같은 예정 시각의 JSON 버전과 Test Run이 중복 생성되지 않습니다.

## 통제와 제공자 매핑

| 통제 | 실제 조회 대상 | 판정 예시 |
| --- | --- | --- |
| `SCF-C-01` | AWS S3의 public access block과 기본 암호화 | 모두 적용이면 통과, 누락이면 실패 |
| `SNS-C-01` | AWS EC2 Security Groups의 인터넷 공개 SSH/RDP | 공개 관리 포트가 있으면 실패 |
| `IAM-C-02` | AWS IAM credential report와 Microsoft Graph 관리자 MFA | MFA 미등록이면 실패 |
| `IAM-E-02` | Microsoft Graph 애플리케이션 redirect URI와 자격증명 만료 | HTTP redirect URI 또는 만료 자격증명이 있으면 실패 |
| `APP-E-01` | GitHub 기본 브랜치 보호와 최근 Actions 실행 | 보호 부재 또는 최근 workflow 실패면 실패 |
| `SCF-C-02` | Wazuh API agent 상태 | 비활성 agent면 실패 |

AWS, Graph, GitHub, Wazuh에서 연결 실패, 토큰 만료, 자격증명 부재, 401/403, 권한 거부가 발생하면 collector는 `inconclusive`을 반환합니다. 이 상태는 통과로 바뀌지 않습니다. 관측값이 비어 있거나 알 수 없는 판정값이어도 스냅샷은 `inconclusive`으로 보관합니다.

## 화면에서 보이는 것

Test & Review 탭은 기존 레이아웃을 유지하면서 다음을 표시합니다.

- 실시간 제공자 조회 카드: 출처, 대상, 수집 시각, 원본 reference, 판정 badge, 요약
- 검증 사이클 카드: 저장된 통과 수, 최근 시험, 다음 시험 예정, 조치가 필요한 결과 수
- 저장된 증적별 시험 결과: 증적 제목과 reference, 시험 시각, 판정, 사유

판정 badge는 통과, 실패, 평가 불가를 서로 다른 모양으로 표시합니다. 실패와 평가 불가는 주기 요약에서 함께 조치 대상으로 집계되고, 실패 결과는 기존 재시험 흐름에서 후속 조치합니다.

## 검증 근거

백엔드 테스트는 AWS, Graph, GitHub, Wazuh의 연결 실패와 권한 거부가 `inconclusive`으로 귀결되는지 확인합니다. 또한 대상 통제의 collector 매핑, verification API 응답 계약, 월 단위 예정 시각, 기한 전 미수집, JSON 증적과 Test Run 및 audit 연결을 검증합니다.

프런트 테스트는 Test & Review가 API observation의 출처, 대상, 수집 시각, 판정, 원본 reference를 모두 렌더링하는지 확인합니다. 통과, 실패, 평가 불가의 badge variant가 서로 다른지도 확인합니다.

실행한 명령과 결과는 다음과 같습니다.

```text
BE: python -m unittest discover -s tests -p 'test_live_verification.py' -v
결과: 13 passed

BE: python -m unittest discover -s tests -p 'test_app.py' -v
결과: 14 passed

FE: npm run lint
FE: tsc --noEmit
FE: node --test --test-reporter=spec tests/live-test-review.test.mjs
결과: lint, 타입 검사, 3개 렌더링 테스트 통과
```

## 운영 전 확인할 일

주기 워커와 저장 로직은 구현됐지만, 이 작업에서는 배포 인프라 파일을 건드리지 않았습니다. 운영 환경에서는 플랫폼 스케줄러가 `live_verification_snapshot_worker`를 정해진 간격으로 호출하도록 별도 배포 설정이 필요합니다. 제공자 자격증명도 각 조직의 승인된 secret 관리 경로에서 준비해야 합니다. 이 문서와 테스트는 자격증명을 만들거나 콘솔에 접속하지 않았습니다.

## 코드 위치

- API 등록과 handler: [BE/app.py](../BE/app.py), [BE/gapzero/verification/handlers.py](../BE/gapzero/verification/handlers.py)
- 응답 조합과 collector 매핑: [BE/gapzero/verification/service.py](../BE/gapzero/verification/service.py), [BE/gapzero/verification/live.py](../BE/gapzero/verification/live.py)
- 스케줄 실행과 불변 저장: [BE/live_verification_snapshot_worker.py](../BE/live_verification_snapshot_worker.py), [BE/gapzero/verification/snapshots.py](../BE/gapzero/verification/snapshots.py), [database/migrations/0009_live_verification_snapshots.sql](../database/migrations/0009_live_verification_snapshots.sql)
- 화면과 계약 테스트: [FE/components/live-test-review.tsx](../FE/components/live-test-review.tsx), [FE/tests/live-test-review.test.mjs](../FE/tests/live-test-review.test.mjs), [BE/tests/test_live_verification.py](../BE/tests/test_live_verification.py)
