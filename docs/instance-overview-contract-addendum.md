# InstanceOverview 집계 계약

`GET /api/v1/instances/{instanceId}/overview`는 PostgreSQL의 통제 상태·증적·개선 기록을 집계한다.
2026-10-05 저장소 코드와 [OpenAPI](gapzero-openapi-v1.yaml)의 현행 구현 기준이다.
기존 파일명은 링크 호환을 위해 유지한다. 과거 “501 scaffold”·개발 우선순위는 현재 PostgreSQL 구현에 적용하지 않는다.

SQLite 간이 모드는 `501 OVERVIEW_POSTGRES_REQUIRED`를 반환한다.
BE 구현이 있다는 사실은 FE 대시보드 연결이나 실제 운영 RDS 배포 완료를 뜻하지 않는다.
현재 FE 데이터 조합은 [대시보드 구현](grc-operations-dashboard-implementation.md)을 따른다.

## 집계 응답과 기준 시각

응답은 `instance`, `as_of`, `linked_instance_controls`, `coverage`, `compliance`,
`evidence`, `tests`, `issues`를 포함한다.
업무 접근은 [SAML·담당자 정책](saml-assignee-authorization.md)을 따른다.

통제 상태와 취득 방식은 같은 `as_of`를 DB 함수에 전달해 계산한다.
`coverage`의 계산 버전은 `usable-evidence-v1`이며 분자·분모·제외 목록을 반환한다.
서버의 계산 결과를 FE가 새 상태 규칙이나 임의 날짜로 대체하지 않는다.

## 증적 준비도와 시험 통과율

| 지표 | 분자 | 분모·제외 | 해석 |
| --- | --- | --- | --- |
| `coverage.metrics[].name=usable_evidence_control_coverage` | 사용 가능한 Evidence Version을 하나 이상 가진 대상 통제 | 유효 취득 방식이 `automated_collection`인 통제를 제외. hybrid·manual·미설정 통제는 포함 | 증적 준비도. 통제 효과성이나 시험 Pass가 아님 |
| `compliance` | 최신 유효 시험 판정이 `passed`인 통제 | 인스턴스에 생성된 전체 통제 | 기존 `instance_summary.compliance`와 같은 시험 통과 기준 |

자동 수집 통제는 시험 실행으로 원본을 판정하므로 별도 증적 검토를 전제로 하는 coverage 분모에서 제외한다.
`excluded_count`와 `exclusions`에 코드·ID·취득 방식 사유를 남긴다. 여러 usable 버전이 있어도 통제당 한 번 센다.
사용 가능 버전은 내용 사용 가능·최신 검토 accepted·기준일 유효기간을 만족한다.
승인 예외를 passed 분자에 더하지 않는다. 분모 0을 법적 준수 또는 100%로 표시하지 않는다.

## 단일 통제 상태

`grc.instance_control_states(as_of)`가 상태의 단일 원천이며,
`grc.v_instance_control_register`와 Overview가 이를 사용한다.
migration 0041이 상태 함수를 도입했고 0042가 취득 방식 함수를 분리·반영했다.
각 통제는 아래 순서에서 최초로 해당하는 상태 하나를 갖는다.

| 우선순위 | 상태 | 주요 조건 |
| --- | --- | --- |
| 1 | `exception_active` | 승인/활성 예외가 있고 기준 시각에 미만료 |
| 2 | `retest_due` | 대기 재시험 기한이 지났고 통과 재시험이 없음 |
| 3 | `issue_open` | 진행 중인 개선 과제가 있음 |
| 4 | `evidence_due` | 자동·hybrid가 아닌 통제에 usable 증적이 없고 반려·만료·기한 초과 문제가 있음 |
| 5 | `not_ready` | 완료 시험과 진행 시험이 없음 |
| 6 | `under_review` | 진행 시험, 최신 failed/blocked/inconclusive 또는 기한 전 재시험 대기 |
| 7 | `operating` | 최신 passed이며, 수동/미설정 통제는 usable 증적도 확보 |
| fallback | `evidence_due` | 위 조건에서 정상 운영을 만족하지 못한 나머지 |

자동·hybrid의 시험 판정과 증적 준비도는 다른 지표다.
hybrid는 정상 운영 상태에서 별도 usable 증적을 강제하지 않지만 coverage 분모에는 포함한다.
이를 FE에서 같은 분모·같은 조건으로 합치지 않는다.

상태 묶음은 `operating → healthy`, `under_review → testing`, 나머지 다섯 상태 `→ needs_attention`이다.

```text
total = healthy + needs_attention + testing
```

취득 방식은 `grc.instance_control_collection_modes(as_of)`로 확인한다.
최신 인스턴스 스냅샷의 automated/hybrid 설정을 우선하고, 없으면 발행 시험 정의의 방식,
collector 스냅샷만 있으면 automated, 둘 다 없으면 미설정(증적 필요)으로 해석한다.
자세한 predicate는 SQL 함수를 기준으로 하고 초기 뷰의 CASE나 seed 분포로 추정하지 않는다.

## 업무량 필드

- `evidence.due/overdue/approved`: 해당 인스턴스의 증적 summary. 요청 업무량과 사용 가능 증적 자산 수다.
- `tests.passed/failed`: compliance와 같은 최신 판정 건수.
- `tests.pending`: `total - passed - failed`. 미시험·판정 보류 등을 포함한다.
- `tests.retest_due`: canonical state가 retest_due인 통제 수. failed와도 겹칠 수 있어 전체를 합산하지 않는다.
- `issues.open/high_critical`: closed가 아닌 과제 전체와 그중 critical/high.
- `issues.active_exceptions`: active이며 만료 시각이 as_of보다 늦은 예외 수. 이 값의 계산과 예외 승인 API 구현 여부는 별개다.

## 다음 검토 일정의 미구현 경계

`next_review_window`는 OpenAPI에 계획된 선택 필드지만 **현 릴리스 응답에 포함되지 않는다**.
재시험의 `retest_due_at`만으로 정기 검토 일정·향후 N일 범위를 만들어 넣지 않는다.
통제별 주기·유효 검토일·이벤트 검증과 시간대 계약이 준비된 뒤 별도 구현·수용 검증이 필요하다.
후속 nullable/동점/공집합 설계는 아직 현행 응답 계약이 아니다.

## 구현과 검증

| 책임 | 파일 |
| --- | --- |
| Overview 응답·coverage 제외 | [domain_service.py](../BE/domain_service.py) |
| canonical 상태·usable 버전 | [0041 migration](../database/migrations/0041_instance_control_state_function.sql) |
| 취득 방식·상태 보강 | [0042 migration](../database/migrations/0042_instance_control_collection_modes.sql) |
| Overview 회귀 | [test_instance_overview.py](../BE/tests/test_instance_overview.py) |
| 상태 벡터·뷰 일치 | [test_instance_control_states.py](../BE/tests/test_instance_control_states.py), [공통 벡터](../BE/tests/fixtures/instance_control_state_vectors.json) |

[BE 통합 테스트](../BE/README.md#schema-compatibility-and-integration-tests)의 폐기 가능한 loopback PostgreSQL을 준비한 뒤 저장소 루트에서 실행한다.

```powershell
$env:PYTHONPATH = 'BE;BE/tests'
BE/.venv/Scripts/python.exe -m unittest test_instance_overview test_instance_control_states -v
```

증적 자동 제외·hybrid 포함, 상태 우선순위·묶음 불변식, 만료 예외 제외,
같은 인스턴스 범위와 SQLite 미지원 경계를 검증한다.
PostgreSQL 테스트가 건너뛰면 운영 집계의 통합 검증이 통과한 것으로 보고하지 않는다.
