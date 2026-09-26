# GapZer0 GRC RDS 테이블·뷰 현황

작성일: 2026-09-26
대상 DB: GapZer0 PostgreSQL RDS (`gapzero` 데이터베이스)
적용 상태: `database/migrations/0001~0003`에 문서상 명시된 업무 테이블 41개와 view 8개를 정의했다. `0004`는 GapZer0 Framework v0.1 통제 121건을 적재한다.
이번 적용 범위: 증적 메타데이터, 프레임워크 변경·영향 검토, 감사 패키지, 준수율 이력
보류 범위: 워크스페이스·권한, 알림·작업 큐, 자동 수집·커넥터, 실제 서비스/API 연동

## 1. 용어와 결론

| 제품 용어 | 물리 테이블 | 뜻 |
|---|---|---|
| Instance(인스턴스) | `grc.instances` | 법인·서비스·시스템처럼 통제를 적용받는 대상. 예: 고객 서비스 A |
| Common Control(공통 통제) | `catalog.common_controls` | 프레임워크에서 재사용하는 통제 정의. 예: AC-01 접근권한 관리 |
| 통제 항목 / 적용 통제 | `grc.instance_controls` | 특정 Instance에 실제 적용된 공통 통제. 증적·시험·이슈의 중심 |

`Scope`, `ControlInstance`는 이 문서에서 사용하지 않는다. 화면에는 **인스턴스**, **통제 항목** 또는 **적용 통제**를 사용하고, DB 물리명은 `instance_controls`로 고정한다.

이 RDS는 파일 원본을 저장하는 장소가 아니라 GRC 업무의 관계·상태·이력 원천이다. 증적 파일의 실제 저장소는 아직 정하지 않았으며, 이번 스키마는 이를 강제하지 않는다. `evidence_versions.storage_reference`에는 미래의 S3 객체 키, 다른 저장소의 불변 키, 외부 원본 URL 중 하나를 **opaque reference**로 저장할 수 있다.

## 2. 전체 관계

```mermaid
erDiagram
    INSTANCE ||--o{ INSTANCE_CONTROL : applies
    COMMON_CONTROL_REVISION ||--o{ INSTANCE_CONTROL : defines
    INSTANCE_CONTROL ||--o{ APPLICABILITY_DECISION : records

    EVIDENCE_ASSET ||--|{ EVIDENCE_VERSION : versions
    EVIDENCE_VERSION ||--o{ EVIDENCE_VERSION_REVIEW : reviewed_by
    EVIDENCE_VERSION ||--o{ EVIDENCE_VERSION_COVERAGE : covers
    INSTANCE_CONTROL ||--o{ CONTROL_EVIDENCE_LINK : links
    EVIDENCE_ASSET ||--o{ CONTROL_EVIDENCE_LINK : reused_by
    INSTANCE_CONTROL ||--o{ EVIDENCE_REQUEST : requests
    EVIDENCE_REQUEST ||--o{ EVIDENCE_REQUEST_SUBMISSION : receives
    EVIDENCE_VERSION ||--o{ EVIDENCE_REQUEST_SUBMISSION : submitted_as

    INSTANCE_CONTROL ||--o{ TEST_RUN : tested
    TEST_RUN ||--o{ TEST_RUN_EVIDENCE : uses
    EVIDENCE_VERSION ||--o{ TEST_RUN_EVIDENCE : fixed_as_basis
    INSTANCE_CONTROL ||--o{ ISSUE : has
    ISSUE ||--o{ ISSUE_EVIDENCE_LINK : supported_by
    EVIDENCE_VERSION ||--o{ ISSUE_EVIDENCE_LINK : fixed_as_basis
    ISSUE ||--o{ REMEDIATION : resolved_by
    ISSUE ||--o{ EXCEPTION : may_accept_risk

    RELEASE_CHANGE ||--o{ IMPACT_REVIEW : creates
    INSTANCE_CONTROL ||--o{ IMPACT_REVIEW : affected

    INSTANCE ||--o{ AUDIT_PACKAGE : packages
    AUDIT_PACKAGE ||--o{ AUDIT_PACKAGE_CONTROL_ITEM : fixes
    AUDIT_PACKAGE ||--o{ AUDIT_PACKAGE_EVIDENCE_VERSION : fixes
    AUDIT_PACKAGE ||--o{ AUDIT_PACKAGE_TEST_RUN : fixes
```

## 3. 적용된 테이블

### 3.1 Core: 사용자, 인스턴스, 카탈로그

| 스키마 | 테이블 | 역할 |
|---|---|---|
| `iam` | `users`, `roles`, `instance_role_assignments` | 제품 사용자·역할·Instance 단위 역할 부여 |
| `grc` | `instances`, `instance_closure` | 인스턴스와 계층 탐색 |
| `grc` | `instance_controls`, `applicability_decisions` | 통제 항목과 append-only 적용 결정. 적용 결정 테이블은 DB에 보존하지만 v1 목업·API에는 아직 노출하지 않음 |
| `catalog` | `frameworks`, `framework_releases`, `requirements` | 프레임워크 발행본과 원자 요구사항 |
| `catalog` | `common_controls`, `common_control_revisions` | 공통 통제와 내용 revision. revision에 `domain` 보유 |
| `catalog` | `control_requirement_mappings`, `mapping_reviews` | 요구사항-통제 매핑과 독립 검토 이력 |
| `catalog` | `release_changes`, `impact_reviews` | 발행본 변경점과 영향을 받는 통제 항목의 검토 |

`release_changes`는 이전/현재 release가 같은 Framework에 속하는지 DB trigger로 확인한다. `impact_reviews`는 `(release_change_id, instance_control_id)` 중복을 막는다.

### 3.2 Evidence: 파일 저장소와 분리된 증적 업무 데이터

| 테이블 | 핵심 필드 | 역할 |
|---|---|---|
| `evidence.evidence_assets` | `owner_instance_id`, `title`, `classification` | “IAM 자격증명 보고서” 같은 논리 증적 자산 |
| `evidence.evidence_versions` | `evidence_asset_id`, `version_no`, `storage_reference`, `original_url`, `sha256`, `content_status`, `valid_*` | 제출 당시의 원본·수집·무결성 메타데이터를 가진 불변 버전 |
| `evidence.evidence_version_coverages` | `evidence_version_id`, `instance_id`, `coverage_start/end` | 해당 증적이 입증하는 대상과 기간 |
| `evidence.evidence_version_reviews` | `evidence_version_id`, `decision`, `reviewer_id` | accept/reject/추가정보 요청의 append-only 검토 결론 |
| `evidence.control_evidence_links` | `instance_control_id`, `evidence_asset_id`, `link_mode`, `snapshot_version_id` | 통제 항목의 rolling/snapshot 증적 연결 이력 |
| `evidence.evidence_requests` | `instance_control_id`, `assignee_id`, `due_at`, `target_period_*`, `state` | 증적 제출 요청 |
| `evidence.evidence_request_submissions` | `request_id`, `evidence_version_id`, `submission_no` | 최초 제출 및 재제출 이력 |

`evidence_versions`는 파일 바이트를 저장하지 않는다. `storage_reference` 또는 `original_url` 중 하나는 반드시 있어야 하며, 이는 저장소 결정이 난 뒤에도 변경하지 않는다. `content_status`만 대기 → 사용 가능/격리/사용 불가로 전이할 수 있다.

### 3.3 시험·개선·예외의 증적 근거

| 테이블 | 역할 |
|---|---|
| `testing.test_definitions`, `testing.test_definition_revisions`, `testing.test_runs` | 시험 기준과 실제 시험 결과 |
| `testing.test_run_evidence` | 시험이 사용한 **Evidence Version** 고정 참조 |
| `testing.failure_assessments` | Fail 후 개선과제/예외/후속 없음의 사람 판단 |
| `workflow.issues`, `workflow.remediations`, `workflow.exceptions`, `workflow.exception_decisions` | 개선과제·조치·예외 승인 흐름 |
| `workflow.issue_evidence_links` | 개선·예외의 원인·조치·예외 근거 Version 참조 |

시험과 이슈는 `evidence_asset_id`가 아니라 반드시 `evidence_version_id`를 참조한다. 새 증적 버전이 생겨도 이미 종료한 시험·감사 패키지의 근거는 변하지 않는다.

### 3.4 감사 패키지와 준수율 이력

| 테이블 | 역할 |
|---|---|
| `audit.audit_streams`, `audit.audit_events` | Instance별 append-only 업무 감사 체인 |
| `audit.audit_packages` | 특정 Instance와 기준 시각(`as_of_at`)의 감사 패키지 |
| `audit.audit_package_control_items` | 패키지에 포함한 통제 항목의 JSON snapshot |
| `audit.audit_package_evidence_versions` | 패키지에 포함한 증적 Version의 JSON snapshot |
| `audit.audit_package_test_runs` | 패키지에 포함한 시험의 JSON snapshot |
| `grc.instance_coverage_snapshots` | Instance별 과거 준수율·증적준비도 수치 |
| `grc.instance_domain_coverage_snapshots` | 위 snapshot의 도메인별 수치 |

감사 패키지는 `sealed`가 되려면 `manifest_hash`, `sealed_by`, `sealed_at`이 모두 필요하다. sealed 이후 패키지와 구성원은 변경할 수 없다. 패키지에 넣는 통제 항목과 시험은 반드시 같은 Instance에 속해야 한다.

## 4. 데이터 규칙

| 규칙 | DB 적용 방식 |
|---|---|
| 같은 자산의 버전 번호는 하나 | `UNIQUE (evidence_asset_id, version_no)` |
| 버전 원본·제출 메타데이터는 수정/삭제 금지 | `trg_evidence_versions_immutable_content` |
| 제출자·수집자는 자기 증적을 검토할 수 없음 | `trg_evidence_version_reviews_independent` |
| snapshot은 지정 자산에 속한 버전이어야 함 | `trg_control_evidence_links_snapshot_asset` |
| 동일 통제 항목-자산의 활성 연결은 하나 | partial unique index |
| 연결 해제는 행 삭제가 아니라 1회성 `unlinked_by/at` 기록 | `trg_control_evidence_links_unlink_only` |
| 검토·제출·시험 근거·이슈 근거·준수율 snapshot은 append-only | `audit.prevent_history_mutation` 재사용 |
| mapping 기안자는 자기 매핑을 승인할 수 없음 | `trg_mapping_reviews_independent` |
| Issue 종결은 검증된 조치와 Pass 재시험 필요 | 기존 `workflow.v_issue_closure_eligibility` |

## 5. 화면 조회에 사용할 View

| View | 반환 목적 |
|---|---|
| `grc.v_instance_control_register` | 통제 항목별 적용성, 최신 시험, 열린 이슈, 승인 예외, 도메인, usable 증적 수, 운영 상태 |
| `grc.v_instance_coverage` | Instance별 분모·통과·실패·미시험·차단·증적 준비 수·준수율 |
| `grc.v_instance_domain_coverage` | 인스턴스 상세의 도메인별 준수율 |
| `evidence.v_usable_versions` | 사용 가능한 버전: `available` + 최신 검토 `accepted` + 유효기간 충족 |
| `evidence.v_asset_current_status` | 증적 목록의 latest version과 usable version을 분리해 제공 |
| `evidence.v_request_current_submission` | 요청별 최신 제출, 기한 경과 여부 |
| `workflow.v_issue_closure_eligibility` | 종결 가능 여부와 blocker |
| `audit.v_instance_timeline` | Instance 타임라인 |

`v_instance_control_register.operational_state`는 `not_ready`, `exception_active`, `retest_due`, `issue_open`, `evidence_due`, `operating`, `under_review` 중 하나를 계산한다. 상태를 여러 화면이 임의로 계산하지 않도록 하기 위함이다.

## 6. Evidence 상태 흐름

```text
EvidenceAsset 생성
  → EvidenceVersion 생성 (원본 reference·해시·제출 정보 고정)
  → content_status = available
  → 독립 EvidenceVersionReview = accepted
  → 유효기간 충족
  → usable version
  → rolling 연결은 최신 usable version을 사용

snapshot 연결 / TestRun / Issue / AuditPackage
  → 특정 EvidenceVersion을 직접 참조하여 과거 근거를 고정
```

파일 업로드·검사·다운로드 URL은 이후 저장소와 API 방식을 확정할 때 별도 구현한다. 이 결정이 없어도 증적의 자산/버전/검토/연결/요청/제출 데이터는 지금부터 RDS에서 관리할 수 있다.

## 7. 이번에 의도적으로 보류한 항목

| 보류 영역 | 이유 | 현재 대체 상태 |
|---|---|---|
| 워크스페이스·멤버십·ABAC/RLS | 단일 Instance 역할만 있는 현재 모델을 넘는 제품 경계 결정 필요 | `iam.instance_role_assignments`만 사용 |
| 알림함·사용자 환경설정·통합 작업 큐 | 채널·재시도·담당자 경험을 포함한 운영 정책 필요 | 기존 `ops.notification_dispatches`만 유지 |
| Connector 설정·자동 수집 작업 | 연동 대상, 비밀 관리, 재시도 정책이 미확정 | `source_type='connector'` 예약만 함 |
| S3 등 객체 저장소·업로드 세션·다운로드 | 담당자 검토 중 | 저장소 중립 `storage_reference`만 보유 |
| 프런트엔드/API의 PostgreSQL 연결 | 별도 구현 작업 | 현 UI의 목업 데이터는 변경하지 않음 |

## 8. 적용 파일과 검증

아래 SQL은 레포의 `database/migrations/`에 포함한다. 원래 문서에는 base table 44개라고만 적혀 있었지만, 표와 본문에서 명시한 물리 테이블은 41개였다. 원본 SQL이 남아 있지 않아 이름·역할이 문서에 없는 3개 테이블은 임의로 만들지 않았다.

- `database/migrations/0001_grc_core_without_s3.sql`
- `database/migrations/0002_rename_scope_role_assignments.sql`
- `database/migrations/0003_grc_evidence_governance_without_storage_or_connectors.sql`
- `database/migrations/0004_seed_gapzero_framework_v0_1.sql`

로컬 PostgreSQL에서 전체 마이그레이션을 실행해 다음을 검증했다.

- 독립 검토가 완료된 증적 Version의 usable 판정
- 통제 항목 rolling 연결과 증적 수 집계
- 증적 요청·제출 이력 및 시험의 Version 고정 참조
- release change → impact review
- 감사 패키지 구성 후 sealed 처리
- 100% coverage 및 도메인 snapshot
- 제출자 자기 검토 차단

Framework v0.1 시드는 76 Common, 30 Enhancement, 15 Local 통제와 ISMS-P·NIST CSF 2.0 요구사항 매핑 379건을 생성한다. 원본 Excel SHA-256은 `6b1007c518d162e6de3f5d7f23c97281551d73e3af2b231c7cff3653da553895`다.
