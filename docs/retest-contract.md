# 재시험 계약과 결과 이력

재시험은 특정 개선과제(Issue)의 조치가 해당 Instance Control에서 효과가 있는지 확인하는 시험이다.
일반 시험 실행과 개선과제 재시험을 혼합하지 않고 `workflow.retests` 관계로 결과를 추적한다.
요청·응답은 [OpenAPI](gapzero-openapi-v1.yaml), 현행 권한은 [SAML·담당자 정책](saml-assignee-authorization.md)을 따른다.
이 문서는 과거 연구·입력 화면 보강안의 서로 대체된 내용을 현행 코드 기준으로 정리한다.

## 대상·권한·템플릿

로그인한 회사 구성원은 결과와 문맥을 조회한다. 쓰기는 현재 과제 담당자이며,
미지정 시 통제·인스턴스 담당자를 상속한다. 별도 관리자 역할로 담당자 검사를 우회하지 않는다.
서버는 상태·담당자·정의·증적 소속을 트랜잭션 안에서 다시 확인한다.

`GET /issues/{issueId}/retest-context`는 대상 통제·인스턴스, `permissions`,
`test_template`, 사용 가능 증적, `hybrid_progress`를 반환한다.

- 대상 통제의 활성 시험 템플릿 하나를 서버가 해석한다. 사용자가 수동/자동이나 시험 정의를 임의로 고르지 않는다.
- 템플릿이 없으면 `test_template: null`로 설정 필요 상태를 표시하고, 둘 이상이면 구성 오류로 거부한다.
- 취득 방식은 `collection_mode`다. 인스턴스별 실제 규칙을 반영한 유효 방식을 사용하며, 표시명은 현행 카탈로그의 코드·제목을 따른다.
- 증적은 해당 통제의 활성 연결 범위에서 원본 보관·`available`·최신 검토 `accepted`·유효기간을 만족해야 한다.
- `snapshot`은 고정 버전, `rolling`은 최신 사용 가능 버전만 후보다. 입력한 ID도 서버가 다시 검사한다.
- 업로드 성공과 확인 완료를 구분한다. 새 업로드는 확인 전까지 수동 재시험 근거로 선택할 수 없다.

## API 목록

아래 경로는 `/api/v1` 접두사를 사용한다.

| 메서드·경로 | 역할 |
| --- | --- |
| `GET /issues/{issueId}/retest-context` | 대상 통제·단일 템플릿·사용 가능 증적·진행 문맥 |
| `GET /issues/{issueId}/retests` | 완료된 재시험 결과 이력 |
| `POST /issues/{issueId}/retests` | 수집기가 없는 통제의 수동 재시험, 또는 하이브리드의 수동 절반 기록 |
| `GET /issues/{issueId}/automated-retests` | 워커가 처리할 자동 요청의 상태 조회. 최종 결과 이력과 구분 |
| `POST /issues/{issueId}/automated-retests` | 워커 처리 자동 재검증 요청(화면은 더 이상 만들지 않음) |
| `POST /issues/{issueId}/status-transitions` | `open → in_progress → pending_retest` 전환. pending_retest 전환은 수집기가 있는 통제의 기존 검증을 다시 실행한다 |
| `POST /issues/{issueId}/verification-retests` | 이미 pending_retest인 과제에서 기존 검증을 다시 실행해 재시험으로 기록 |

모든 POST는 UUID `Idempotency-Key`를 요구한다.
상태 전환에는 `If-Match`도 필요하다. 동일 키의 동일 요청은 기존 응답을 재사용하고 다른 본문으로 재사용하면 충돌한다.
정확한 필수 속성·HTTP 상태·enum은 OpenAPI와 handler를 기준으로 확인한다.

## 재시험 = 기존 검증 재실행

담당자가 **재시험 요청**을 누르면(`status-transitions`, `to_status: pending_retest`)
서버는 과제를 pending_retest로 바꾸고, 통제에 실시간 수집기가 있으면 같은 트랜잭션에서
그 통제의 기존 검증을 한 번 더 실행한다. 통제 상세 검증 탭의 명시적 저장
(`POST /instance-controls/{id}/verification-snapshots`)과 같은 수집·불변 스냅샷·Test Run이며,
스냅샷 메타데이터의 `collection_trigger`는 `retest`다. 정기 주기 기준 시각은 바뀌지 않는다.

- 판정이 그대로 재시험 결과가 된다. 재시험의 Test Run이 곧 스냅샷 Test Run이고, 스냅샷 증적 버전이 재시험 증적이다. 실행자는 버튼을 누른 담당자다.
- passed는 pending_retest를 유지해 종결할 수 있고, failed·inconclusive는 과제를 in_progress로 돌린다. 다시 **재시험 요청**하면 검증이 또 실행된다.
- 응답은 갱신된 Issue에 `retest`(Retest, 하이브리드면 자동 절반 RetestComponent, 수집기가 없으면 null)를 더한 것이다.
- 하이브리드 통제는 재실행 결과가 자동 절반이다. 수동 절반은 `POST /retests`로 기록하며 둘 다 통과해야 최종 passed다.
- 수집기가 없는 통제는 상태만 바뀐다. 결과는 지금처럼 증적을 선택해 `POST /retests`로 기록한다.
- 스냅샷을 저장하지 못하면(503) 상태 전환도 함께 취소되어 과제는 in_progress에 남고, 이미 올린 스냅샷 객체는 지운다.
- 정기 스냅샷 워커는 한 트랜잭션 동안 통제 잠금과 ID 할당 잠금을 쥔 채 Issue를 잠근다. 재시험은 필요한 잠금을 기다리지 않고 짧게 재시도해 얻으며, 못 얻으면 `409 LIVE_VERIFICATION_BUSY`로 다시 시도하라고 안내한다(워커와 교착되어 워커 실행 전체가 취소되는 것을 막기 위함).
- 수집기 판단은 검증 저장과 같다: 통제 단위 `live.COLLECTORS`, 또는 그 인스턴스에 적용되는 Drive 수집기(전체 활성 인스턴스 규칙은 활성 인스턴스만). Drive 원본은 먼저 별도 트랜잭션으로 증적에 저장한다.
- 같은 과제에 남아 있던 워커 대기 요청(`pending_automation`)은 기존 검증을 다시 실행하면 취소된다(하이브리드 포함).

이미 pending_retest인데 확정된 재시험이 없는 과제(이 변경 이전에 넘어간 과제 등)는
`POST /verification-retests`로 같은 재실행을 한다. 수집기가 없으면 `409 LIVE_PROVIDER_NOT_CONFIGURED`이며
화면은 수동 기록 폼으로 돌아간다. `retest-context.live_verification`은 화면이 재실행 버튼과 수동 폼 중
무엇을 보일지 정하는 DB 기반 값이다(30초마다 조회되므로 커넥터 설정을 읽지 않는다).

## 취득 방식과 완료 조건

| `collection_mode` | 사용자 행동 | 결과 확정 |
| --- | --- | --- |
| `manual_upload` | 확인 완료 증적을 하나 이상 선택하고 결과·실행 시각·결론 기록 | 수동 판정이 Test Run·불변 Retest로 저장 |
| `automated_collection` | 재시험 요청 시 기존 검증 재실행(수집기 없으면 실행 불가) | 재실행 판정이 곧 완료 결과. 예전 워커 요청은 worker가 처리 |
| `hybrid_collection` | 자동 절반은 재시험 요청 시 기존 검증 재실행, 수동 절반은 증적 검토 기록 | 두 절반 모두 passed여야 최종 passed |

자동 요청 본문은 `test_definition_id`만 사용하며,
수동 `outcome`·`executed_at`·`conclusion`을 받아 자동 판정을 가장하지 않는다.
선택 ID는 화면의 서버 문맥에서 가져온다. 같은 Issue의 중복 `pending_automation` 요청은 거부한다.

자동 경로는 `planned` Test Run과 `pending_automation` 요청을 먼저 만든다.
collector가 없는 대상은 대기에 남으며, 요청 성공을 Pass로 표시하지 않는다.
현재 worker에는 대기 요청 소비·완료 경로가 있으나 실제 운영 완료는 제공자 설정·원본·worker 실행 증거가 있어야 확인할 수 있다.

하이브리드는 각 절반의 기록을 `workflow.retest_components`로 보존한다.
한 절반만 passed면 아직 최종 Retest가 없으며 수동 기록은 `202`일 수 있다.
어느 절반이 failed/inconclusive면 해당 실패/판정 불가로 즉시 결정된다.
둘 모두 passed일 때 최종 Retest를 만들고 양쪽의 정확한 증적 버전을 최종 Test Run에 고정한다.
이미 통과한 같은 절반을 중복 기록·요청하지 않는다.

TVM-C-06/E-03/E-04는 migration 0038 이후 자동 대조 방식이므로 이전 하이브리드·수동 체크리스트 설명을 적용하지 않는다.
세부 원본 계약은 [TVM 자동 검증](tvm-hybrid-verification.md)을 따른다.

## 결과·상태·기한

`GET /retests`는 `executed_at DESC, id DESC`로 조회한다.
`limit`은 기본 50, 허용 1~100이며 불투명 `cursor`를 사용한다.
`page`는 `next_cursor`, `limit`만 제공한다. 과거 기획의 `total_estimate`를 기대하지 않는다.
결과는 대상 Issue, 정의, 실행자·시각, 결론, 정확한 Evidence Version ID를 포함하며 수정·삭제 API는 없다.

기록·요청은 `pending_retest`에서만 가능하다. DB의 대응 저장 상태는 `resolved`다.
활성/승인 대기 예외가 있으면 개선 재시험을 진행하지 않는다.
failed/inconclusive 최종 재시험은 개선을 `in_progress`로 돌리고, passed는 종결 가능한 근거가 될 뿐 자동 종결하지 않는다.

`pending_retest` 상태 전환에서 `retest_due_at`을 지정하며 생략 시 전환 시각의 7일 후다. 화면은 기한을 입력받지 않는다(수집기가 있으면 같은 요청에서 재시험이 확정되어 바로 해제된다).
과거 기한은 거부하고, 최종 재시험 결정 시 대기 기한을 해제한다.
이 기한은 정기 검토 주기나 미래 `next_review_window`를 대체하지 않는다.

## 구현과 검증

| 책임 | 파일 |
| --- | --- |
| HTTP·요청 키·상태 코드 | [handlers.py](../BE/gapzero/retests/handlers.py) |
| 문맥·증적·수동/자동/하이브리드·전환·기존 검증 재실행 | [service.py](../BE/gapzero/retests/service.py) |
| 수집·스냅샷·자동 요청 처리 | [snapshot worker](../BE/live_verification_snapshot_worker.py), [snapshots.py](../BE/gapzero/verification/snapshots.py) |
| 개발용 결과 fixture | [retest_demo.sql](../database/seeds/retest_demo.sql) |
| 개발 템플릿 seed | [retest_template_plan.sql](../database/seeds/retest_template_plan.sql) |

실행·테스트 DB 설정은 [로컬 개발 안내](local-development-guide.md)를 따른다.
SQLite 간이 모드는 이 PostgreSQL 재시험 API를 제공하지 않는다.
통제별 mode 분포는 초기 seed의 숫자로 고정하지 않고 최신 revision·인스턴스별 실제 규칙으로 확인한다.
카탈로그와 외부 기획의 코드가 다르면 이름 유사성으로 별칭 매핑하거나 미설정 템플릿을 자동 생성하지 않는다.

회귀 검증은 담당자 인계 후 재시도 차단, 대상/증적 범위, 확인 전·만료 증적 거부,
상태·If-Match·중복 키, 결과 순서·페이지, 자동 대기 무결과, 하이브리드 AND 완료·실패를 포함한다.
과거 조사·테스트 건수는 [개발 이력 요약](development-history-summary.md)에 분리했다.
