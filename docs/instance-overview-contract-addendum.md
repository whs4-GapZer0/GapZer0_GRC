# InstanceOverview 계약 보강안

> 이 문서는 `gapzero-production-api-spec-v1.md`와 `gapzero-openapi-v1.yaml`을 **대체하거나 삭제하지 않는다.** 두 문서에 비어 있던 `InstanceOverview`의 계산 기준과 구현 선행조건만 추가한다.
>
> 기준일: 2026-09-30 · 상태: 구현 전 합의 필요 항목을 포함한 보강안

## 1. `coverage`와 `compliance`의 역할

`compliance`는 기존 2.2.1의 정의를 그대로 따른다. 즉 분자는 최신 유효 시험 판정이 `passed`인 Provisioned Instance Control 수이고, 분모는 전체 Provisioned Instance Control 수다. 승인된 예외는 별도 수치이며 분자에 더하지 않는다.

`coverage`는 이 결과 비율을 한 번 더 담는 필드가 아니다. 유지할 이유가 있는 유일한 범위는 **검증에 쓸 수 있는 증적이 통제 범위에 얼마나 준비되어 있는지**다. 기존 운영 DB의 `grc.v_instance_coverage.usable_evidence_controls`와 대시보드의 “유효 증적 확보율”도 이 의미에 맞는다.

v1에서 `coverage.metrics`는 아래 하나를 반드시 제공한다.

| `name` | 분자 | 분모 | 제외 | 해석 |
| --- | --- | --- | --- | --- |
| `usable_evidence_control_coverage` | 활성 Evidence Link을 통해 사용 가능한 Evidence Version을 하나 이상 가진 Provisioned Instance Control 수 | 전체 Provisioned Instance Control 수 | 현재는 `0`, `[]` | 증적의 **존재·사용 가능성** 범위이지 통제 효과성이나 시험 통과를 뜻하지 않는다. |

사용 가능한 버전은 최소한 `accepted`, 내용·보관 가능, 유효기간 미만료를 만족해야 한다. 여러 증적은 통제당 한 번만 센다. 이 정의는 `evidence`의 `due/overdue/approved` 건수와 중복되지 않는다. 전자는 전체 통제 대비 비율이고, 후자는 증적 요청·승인 업무량이다.

`current_assessment_coverage` 같은 “현재성 있는 시험 범위”는 아직 추가하지 않는다. 이 비율에는 통제별 주기와 `next_review_at`이 필요하다. 주기 이관이 끝난 뒤 별도 `metrics[]` 항목으로 추가할 수 있다. 따라서 현 시점에 `coverage`를 `compliance`와 같게 채우거나, 임의의 `evidence_linked`를 실제 사용 가능 증적으로 표기해서는 안 된다.

NIST SP 800-53A는 평가 범위(coverage)와 통제 효과성 판정을 구분한다. 다만 이 API의 필드명과 분모는 제품 계약의 결정이며 NIST가 강제하지 않는다. [SP 800-53A Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/a/r5/final), [SP 800-55 Vol. 1](https://csrc.nist.gov/pubs/sp/800/55/v1/final)

## 2. `linked_instance_controls`의 단일 원천과 묶음

화면은 각 통제의 canonical `operational_state`를 다시 계산하지 않고, 단일 서버/DB 계산 결과만 집계한다. 다음 불변식을 응답 테스트로 고정한다.

```text
total = healthy + needs_attention + testing
```

표시 묶음은 다음과 같다.

| Overview 묶음 | canonical `operational_state` | 이유 |
| --- | --- | --- |
| `healthy` | `operating` | 최신 유효 상태가 정상 운영이다. |
| `needs_attention` | `not_ready`, `evidence_due`, `issue_open`, `exception_active`, `retest_due` | 담당자의 확인·조치·승인 또는 기한 대응이 필요하다. |
| `testing` | `under_review` | 검증 또는 판정이 진행 중이어서 최종 운영 판정을 낼 수 없다. |

`retest_due`는 이름 그대로 재시험 기한이 도래한 상태이므로 `testing`보다 `needs_attention`에 넣는다. “재시험이 예정되어 있으나 아직 기한 전”을 별도로 보이고 싶다면, 이를 `retest_due`로 오용하지 말고 향후 `retest_pending` 같은 별도 상태를 계약에 추가해야 한다.

현재 `v_instance_control_register`의 CASE는 `issue_open`, `evidence_due`, `not_ready`, `under_review`, `operating` 다섯 값만 생성한다. 또한 `failed` 시험을 실제 Issue 유무와 무관하게 `issue_open`으로 분류하고, 증적 없음 조건이 먼저 평가되어 `not_ready`가 거의 도달하지 않는다. 따라서 이 묶음은 **현재 뷰를 그대로 집계해서 구현하면 안 된다.**

새 마이그레이션에서 단일 뷰를 보강할 때 최소한 아래의 우선순위와 predicate를 명시한다.

1. `exception_active`: 만료되지 않은 승인/활성 예외가 있다.
2. `retest_due`: `pending_retest`인 Issue에 연결된 재시험 기한이 `as_of` 이전이다.
3. `issue_open`: 실제 미종결 Issue가 있고 2에 해당하지 않는다.
4. `evidence_due`: 미해결 증적 검증 실패 또는 기한이 지난 Evidence Request가 있다.
5. `not_ready`: 검증 이력이 없고, 아직 진행 중인 검증·이슈·증적 기한 사유가 없다.
6. `under_review`: 시험이 실행 중이거나 최신 결과가 `blocked`/`inconclusive`, 또는 실패 결과가 아직 Issue/예외 판단으로 전환되지 않았다.
7. `operating`: 그 밖에 최신 유효 시험이 `passed`이고 사용 가능한 증적 조건을 충족한다.

같은 통제에 여러 사실이 겹치면 위 번호가 더 낮은(더 우선인) 상태를 하나만 반환한다. 이 규칙은 현재 운영 DB 뷰와 로컬 SQLite adapter에 같은 테스트 벡터로 구현한다.

## 3. `next_review_window`의 의미

`retest_due_at`은 정기 검증 주기의 근거가 아니다. 현재 값은 `workflow.verification_alerts`에 있는 nullable 재시험 알림 기한이며, 시드에서도 비어 있다. 이는 이슈가 재시험 단계에 진입했을 때의 기한으로만 사용한다.

현 필드 이름과 달리, v1의 `{ due_before, instance_control_ids }`는 임의의 “향후 N일” 범위가 아니라 **다음으로 도래하는 정확한 검토 시각 묶음**으로 정의한다.

```text
candidates =
  applicable control의 next_review_at
  + 활성 예외의 review_at
  + pending_retest Issue의 retest_due_at

due_before = min(candidates)
instance_control_ids = due_before와 정확히 같은 시각을 가진 distinct control IDs
```

`as_of`보다 지난 시각도 후보에 포함한다. 그래야 이미 놓친 검토를 숨기지 않는다. Evidence Request·Issue 개선 `due_at`은 각각 제출·조치 기한이므로 이 필드에 섞지 않고 기존 `evidence`/`issues` 영역에서 보여 준다.

후보가 없을 수 있으므로 `next_review_window`은 `null`을 허용하도록 OpenAPI와 FE 타입을 **후방 호환적으로** 확장해야 한다. `due_before`에 임의의 오늘 날짜를 넣고 빈 ID 배열을 반환하면 데이터가 없는 경우와 오늘 마감인 경우를 구별할 수 없다. 진짜 범위 UX가 필요하면 v1.1에서 `window_start`/`window_end`를 추가한다. `due_before`만으로 범위를 추정하지 않는다.

## 4. 주기 데이터와 다음 검토일

다음 검토일을 만들려면 “주기”와 “마지막 유효 검토일”이 모두 필요하다.

| 항목 유형 | 마지막 유효 검토일 | 다음 일자 계산 |
| --- | --- | --- |
| 자동 시험(Prowler, Entra, CI 등) | 최신 완료된 `testing.test_runs.completed_at` | 해당 통제의 calendar cadence를 더한다. |
| 수동 증적 | 제출 시각이 아니라 승인된 Evidence Version의 검토/승인 시각 | 해당 통제의 calendar cadence를 더한다. |
| PR·빌드·릴리스·인사 이벤트 | 마지막 이벤트 처리/승인 시각 | 시간 간격을 더하지 않는다. 새 이벤트가 발생했을 때 검토 후보를 만든다. |

ISMS-P 또는 국내 법령이 명시한 주기는 해당 요구사항을 우선 적용한다. 그 외에는 시스템 중요도, 통제 변화율, 위험·개선 상태를 근거로 통제별 cadence를 정한다. 플랫폼 공통의 고정 N일 규칙은 두지 않는다. 이 접근은 위험 기반 지속 모니터링 주기를 요구하는 [NIST SP 800-37 Rev. 2](https://csrc.nist.gov/pubs/sp/800/37/r2/final) 및 [NIST SP 800-137](https://csrc.nist.gov/pubs/sp/800/137/final)와 일관된다.

주기 데이터가 없는 현재 상태에서는 `next_review_at`을 추정하지 않는다. 별도 WBS 작업으로 다음을 수행한다.

1. 80개 이상 통제의 cadence를 법정/ISMS-P/위험기반/이벤트기반으로 이관하고 출처를 남긴다.
2. `last_effective_review_at`, `next_review_at`, timezone 및 event-trigger를 저장·계산한다.
3. 자동 시험·수동 승인·이벤트 검증에 대한 계산 테스트와 `next_review_window` 동점/공집합 테스트를 추가한다.

## 5. 개발 우선순위와 소유 경계

1. **WBS 146–147 — 외부 연동 Mock 수집:** 재윤의 `collection_jobs`와 `evidence_assets.connector` 보강을 먼저 완료한다. `control_owner`는 앱의 인스턴스 범위 역할이며 RDS/AWS 권한이 아니다. 자동 수집 시작과 증적 등록 권한에 쓰고, DB 관리자 권한을 주지 않는다.
2. **WBS 158–159 — 재시험 기록과 조회:** `pending_retest → 결과 기록 → 통과 시 종결 가능/실패 시 개선 재개`을 실제 API·UI·이력으로 연결한다. `retest_due_at`은 여기서만 채운다.
3. **Overview 상태 단일화:** 2절의 canonical 뷰/adapter와 집계 불변식 테스트를 구현한다. 이 마이그레이션은 수집기 변경과 충돌하지 않도록 재윤의 0006과 분리한다.
4. **주기 이관·계산:** 4절의 별도 작업을 끝낸 뒤 `next_review_window`을 실제 값으로 구현한다.
5. **Overview API/FE 연결:** 그 뒤에만 `GET /instances/{instanceId}/overview`의 501 scaffold를 실데이터로 대체한다. 그 전에는 mock 날짜나 pass/fail을 상태 묶음으로 재사용하지 않는다.

## 6. 완료 조건

- `coverage`와 `compliance`의 분자·분모·제외가 응답에 명시되고 서로 같은 비율을 복제하지 않는다.
- 모든 활성 Instance Control은 정확히 하나의 canonical state 및 하나의 overview 묶음에 속한다.
- DB 뷰와 로컬 adapter가 동일한 상태 벡터를 통과한다.
- `next_review_window`은 동점 ID, 과거 기한, 후보 없음, calendar/event 기반 주기를 각각 테스트한다.
- 수동 증적의 기준일은 제출일이 아닌 승인일로 테스트되어 있다.
