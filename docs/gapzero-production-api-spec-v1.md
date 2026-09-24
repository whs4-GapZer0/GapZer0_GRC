# GapZer0 운영 GRC API 명세서 v1

> 기준일: 2026-09-22 · 계약 버전: v1 · 상태: 구현 착수용 초안  
> 화면 기준 소스: Sentinel GRC 라이브 UI  
> 기계 계약: [OpenAPI v1](./gapzero-openapi-v1.yaml)

## 0. 문서 원칙

이 문서는 현재 라이브 화면의 mock 데이터를 실제 운영 데이터와 워크플로로 대체하기 위한 API 계약이다. 사람이 읽는 정책, 목적, 설명, 수용 기준은 한국어로 작성한다. URL 경로, JSON 속성명, enum 값, operationId는 SDK 생성·통합·버전 호환성을 위해 영문 식별자를 유지한다.

화면에 보이는 숫자, 조직명, 통제 코드, 사용자명은 데모 데이터일 수 있다. 구현 시 이 값을 상수나 초기 시드로 간주하지 않으며, 모든 목록·집계·상세 값은 조직 테넌트의 권한 있는 운영 데이터에서 계산한다.

## 1. 제품 범위와 화면 기준

라이브 UI에서 확인한 기능을 다음 운영 도메인으로 고정한다.

| 화면/기능 | 실제 제품 책임 | 우선순위 |
| --- | --- | --- |
| 홈 대시보드 | coverage, 통제 수, 증적 기한, 고위험 이슈, 추세, 대기열, 활동을 권한 범위 내에서 집계 | P0 |
| Common Control 목록 | 자동 동기화된 프레임워크 통제를 Common/Enhancement/Local로 분류하고 ISMS-P·CSF 매핑 필드를 제공 | P0 |
| 인스턴스 목록·상세 | 조직/서비스/시스템 범위별 적용 결정, 증적, 검토, 시험, 이슈, 예외, 이력을 하나의 감사 체인으로 제공 | P0 |
| 증적 관리 | 수동 파일 업로드와 AWS·Okta·GitHub 등 자동 수집을 함께 지원, 파일 버전·검토·재사용·악성코드 검사 관리 | P0 |
| 개선·예외 | 시정조치, 재시험, 위험 수용, 보완통제, 만료와 재승인 관리 | P0 |
| AI Copilot | 근거를 인용한 요약·초안·추천만 생성하고 승인·폐기·최종 판정은 사람이 수행 | P2 |
| 외부 연동·웹훅 | 수집 연결, 비동기 작업, 구독 알림 | P1 |

### 1.1 이번 버전에 포함하지 않는 것

- 규제 원문을 자동으로 법적 동등성 판정하는 기능
- AI가 사람의 승인 또는 시험 결론을 확정하는 기능
- 데이터 웨어하우스/BI 제품 전체를 대체하는 자유형 분석
- 고객별 법무·보존기간을 사전 확정하는 정책값

## 2. 핵심 도메인 규칙

### 2.1 프레임워크 카탈로그 무결성

- GapZer0 Framework Release는 자동 동기화 작업이 생성·버전 관리·발행하며, 외부 API는 조회만 제공한다. 발행 후에는 원문, 버전, 해시와 Common Control 카탈로그를 변경할 수 없다.
- 각 Common Control은 자동 동기화된 카탈로그 행이며, ISMS-P와 CSF 매핑 값을 해당 통제의 필드로 함께 가진다. Requirement와 Mapping Assertion은 독립 API 리소스로 노출하지 않는다.
- Common/Enhancement/Local 분류, Control Statement, 적용 조건, 담당자, 구현 가이드, 평가 질문과 증적 요구사항은 같은 카탈로그 행에서 관리한다.

### 2.2 공통 통제·통제 항목 관계

Common Control은 공통 목적·최소 요구사항·검증 방법을 가진 재사용 단위다. 통제 항목(Instance Control)은 조직 범위에 Common Control을 적용한 책임 단위다.

Instance Control 상세는 기존의 단순 탭을 아래 목적 중심 체인으로 제공한다.

1. 적용 결정: 범위, 적용 상태, 제외 사유, 잔여 요구사항, 책임자와 주기
2. 증적·검토: 요청, 자산, 버전, 연결 대상, 제출과 검토 결론
3. 검증·재시험: 시험 정의, 실행, 실패 근거, 재시험 결과
4. 개선·예외: 이슈, 시정조치, 보완통제, 위험 수용, 만료·재승인
5. 이력: 변경자·시각·이전/이후 값·근거·상관관계를 갖는 불변 감사 이력

#### 2.2.1 조직 범위 관리 화면의 준수율 계약

화면에서 `Coverage`라고 표기하는 값은 이 명세에서 **통제 준수율**이다. 범위별 통제 항목의 최신 시험 판정으로 계산하며, 프론트엔드가 목록을 조합하거나 반올림 규칙을 자체 적용하지 않는다.

- 분모는 해당 Instance에 자동 생성된 모든 Instance Control 수다.
- 분자는 분모 중 최신 유효 시험 판정이 `passed`인 건수다. 시험이 없는 건은 `untested`, 최신 판정이 실패인 건은 `failed`로 별도 반환한다. 승인된 예외는 Pass로 바꾸지 않으며 예외 건수로 별도 표시한다.
- 모든 집계에는 `as_of`, `calculation_version`, numerator, denominator를 포함한다. 따라서 화면은 예시의 `68% (76/112)`를 재현할 수 있고, 계산 기준 변경도 추적할 수 있다.
- 범위 확장 요약은 활성 보안 도메인 전체를 반환한다. 현재 15개 도메인은 0건인 도메인도 생략하지 않으며, 2단 배치는 클라이언트 표현 책임이다.

새 Instance를 만들면 서버는 생성 시점의 published Common Control마다 해당 인스턴스의 통제 항목을 하나씩 만든다. `(instance_id, common_control_id)`는 유일해야 하며, 생성 응답은 모든 초기 통제 항목이 준비된 뒤에만 성공으로 반환한다.

#### 2.2.2 공유 증적과 고정 증적 참조

Evidence Asset은 여러 Instance Control에서 재사용하는 논리 증적이고 Evidence Version은 변경 불가능한 제출본이다. 통제에 연결하는 참조는 두 가지다.

- `rolling` 연결은 Asset에 연결한다. 새 버전이 검토 완료·유효 상태가 되면 모든 연결 통제에서 새 **사용 가능 버전**을 조회한다.
- `snapshot` 연결은 특정 Evidence Version에 연결한다. 시험, 검토, 감사 패키지에 이미 사용된 v4는 v5가 제출·승인되어도 바뀌지 않는다.

Asset은 `latest_version`과 `usable_version`을 분리해 반환한다. 예를 들어 v5가 `pending_review`이고 v4가 `accepted`·유효이면 `latest_version=v5`, `usable_version=v4`다. 스캔이 clean이고 독립 검토에서 accepted이며 기준 시각에 유효한 버전만 usable이 될 수 있다.

### 2.3 불변성·동시성

| 대상 | 변경 방식 |
| --- | --- |
| Framework Release, Audit Event, 시험 실행 결과, 승인된 결론 | append-only |
| Evidence Asset | 파일 본문 교체 금지. 새 Evidence Version 생성 |
| 승인된 예외·적용 결정 | 후속 버전 또는 새 상태 전이 |
| 일반 수정 가능 리소스 | If-Match ETag 조건부 갱신 |
| 모든 쓰기 요청 | Idempotency-Key 필수 |

동일 리소스를 두 사용자가 수정하면 서버는 412 Precondition Failed를 반환하고 최신 ETag, 충돌한 리소스 버전, 재조회 링크를 제공한다.

## 3. 상태 전이

| 리소스 | 허용 상태 |
| --- | --- |
| Framework Release | draft → review → published → superseded |
| Evidence Version | pending_upload → uploaded → scanning → available → pending_review → accepted 또는 rejected / needs_information; quarantined·rejected scan은 검토 불가 |
| Evidence Request | draft → open → submitted → in_review → accepted 또는 rejected / cancelled. 기한 초과는 상태 전이가 아닌 서버 계산 `due_state=overdue` |
| Test Run | planned → running → passed 또는 failed 또는 blocked. failed 자체는 개선과제·예외를 자동 생성하지 않음 |
| Improvement Issue | open → in_progress → pending_retest → closed. 재시험 failed는 in_progress로, closed는 passing retest가 있을 때만 가능 |
| Remediation | planned → in_progress → awaiting_validation → verified 또는 cancelled |
| Exception | requested → pending_approval → approved → expired → under_review → (새 승인 revision) 또는 remediation_resumed 또는 closed; pending_approval → rejected |
| Export Job | queued → running → completed 또는 failed 또는 expired |

서버는 상태 건너뛰기, 만료된 예외의 재활성화, 종료된 이슈에 미검증 시정조치를 연결하는 요청을 409 Conflict로 거부한다.

## 4. 공통 HTTP 계약

### 4.1 기본 규칙

- Base URL: https://api.gapzero.example.com/api/v1
- 콘텐츠 유형: application/json; charset=utf-8
- 시간: RFC 3339 UTC 문자열
- 식별자: API ID는 12자리 숫자 문자열이다. 화면에 보이는 통제 코드와 조직명은 ID가 아니다.
- 페이지네이션: cursor 기반. 목록 응답은 data, next_cursor, has_more를 포함한다.
- 필터: 허용 필드만 서버가 화이트리스트로 처리한다.
- 정렬: sort=field:asc 또는 sort=field:desc. 명시되지 않으면 updated_at:desc.

### 4.2 필수 요청 헤더

| 헤더 | 적용 대상 | 목적 |
| --- | --- | --- |
| Authorization | 전체 API | OIDC access token 또는 서비스 토큰 |
| X-Organization-Id | 테넌트 범위 API | 호출 조직을 명시 |
| Idempotency-Key | POST, PATCH, 승인·발행·실행·전송 동작 | 중복 실행 방지 |
| If-Match | PATCH, 상태 변경, 승인 | 낙관적 동시성 제어 |
| X-Correlation-Id | 선택 | 요청·작업·감사 추적 연결 |

### 4.3 오류 형식

모든 오류는 application/problem+json으로 반환한다.

    {
      "type": "https://api.gapzero.example.com/problems/etag-mismatch",
      "title": "리소스가 이미 변경되었습니다",
      "status": 412,
      "code": "ETAG_MISMATCH",
      "detail": "최신 버전을 조회한 뒤 다시 시도하세요.",
      "correlation_id": "cor_...",
      "resource": {"id": "ins_...", "etag": "W/\"17\""}
    }

대표 상태 코드는 400(형식 오류), 401(인증 실패), 403(권한 부족), 404(테넌트 내 미존재), 409(업무 규칙 충돌), 412(ETag 충돌), 422(검증 실패), 429(제한 초과), 503(일시 장애)다.

### 4.4 숫자형 ID 규칙

API ID는 `RR TTTT SSSSSS` 형태의 12자리 숫자 문자열이다. 공백 없이 전송하며, JavaScript에서 큰 수가 바뀌지 않게 JSON에서도 숫자가 아닌 문자열로 보낸다.

| 자리 | 뜻 | 예시 |
| --- | --- | --- |
| `RR` | 리소스 종류 | `03` 조직 범위, `08` 공통 통제, `09` 통제 항목 |
| `TTTT` | 테넌트 번호 | `0001` |
| `SSSSSS` | 같은 종류 안의 순번 | `000001` |

- 조직 범위: `030001000001`
- 공통 통제: `080001000001`
- 통제 항목: `090001000001`

`RR` 값은 API 서버만 발급한다. v1에서 중요한 범주는 `01` 사용자·주체, `03` 조직 범위, `04` 프레임워크, `05` 프레임워크 발행본, `08` 공통 통제, `09` 통제 항목, `11` 증적 자산, `12` 증적 버전, `13` 증적 요청, `14` 증적 링크, `15` 시험 정의, `16` 시험 실행, `18` 이슈, `19` 시정조치, `20` 예외, `21` 재시험, `22` 감사 패키지다. 새 종류는 이 표와 OpenAPI schema를 먼저 갱신한 뒤에만 추가한다.

사람이 읽는 이름과 코드는 별도 필드로 둔다. 예를 들어 `고객 서비스 A`와 `GZ-GOV-001`은 화면 표시와 검색에 쓰고, URL에는 숫자 ID만 사용한다. 화면의 인스턴스 주소는 `/instances/030001000001`, 통제 항목 상세 주소는 `/instance-controls/090001000001`처럼 한 개의 숫자 ID를 사용한다. 단, Common Control은 특정 Framework Release의 불변 카탈로그 행이므로 상세 주소를 `/framework-releases/050001000001/080001000001`처럼 `releaseId`와 `controlId` 두 숫자 ID로 한정한다. `/instances/customer-service-a/controls/gz-gov-001` 같은 표시 이름·코드 기반 주소는 사용하지 않는다.

### 4.5 리소스 관계와 ID 사용 규칙

ID는 부모 값을 물려받지 않는다. 조직 범위, 공통 통제, 통제 항목, 증적 자산과 증적 버전은 각각 자기 12자리 ID를 가진다. 관계는 다음의 별도 필드와 전용 API로만 표현한다.

| 관계 | 서버가 보관하는 연결 | 화면이 쓰는 API |
| --- | --- | --- |
| 공통 통제 → 생성된 통제 항목 | `InstanceControl.common_control_id` | `GET /framework-releases/{releaseId}/{controlId}/instance-controls` |
| 인스턴스 → 통제 항목 | `InstanceControl.instance_id` | `GET /instances/{instanceId}/instance-controls` |
| 통제 항목 → 증적 | `InstanceControlEvidenceLink.instance_control_id` | `GET/POST /instance-controls/{instanceControlId}/evidence-links` |
| 통제 항목 → 증적 요청 | `EvidenceRequest.instance_control_id` | `GET/POST /instance-controls/{instanceControlId}/evidence-requests` |

- `GET /framework-releases/{releaseId}/{controlId}/instance-controls`는 각 행의 `instance_control_id`, 조직 범위 요약, 담당자, 운영 상태, 최신 판정과 증적 수를 반환한다. Common Control 상세의 “생성된 통제 항목”는 이 응답만 사용한다.
- 상세 화면은 `instance_control_id` 하나로 `GET /instance-controls/{instanceControlId}`를 호출한다. 이 응답은 `common_control_id`, `instance_id`와 읽기 전용 요약을 함께 반환하므로 화면이 이름·코드에서 URL을 조합하지 않는다.
- 새 파일 증적은 `POST /instance-controls/{instanceControlId}/evidence-upload-sessions` → 서명 URL 업로드 → `POST /instance-controls/{instanceControlId}/evidence-upload-sessions/{sessionId}/finalize` 순서로 처리한다. 서버는 스캔 통과 뒤 Evidence Asset·불변 Version을 만들고 해당 통제 항목에 연결한다. 이미 있는 증적 자산을 재사용할 때만 `POST /instance-controls/{instanceControlId}/evidence-links`를 호출한다. `instanceControlId`는 경로에서 확정하므로 본문에 다시 넣지 않는다.
- 서버는 관계 대상의 ID 종류, 같은 테넌트인지, 접근 범위와 상태를 모두 검증한다. ID의 테넌트 자리나 숫자 패턴은 인가 수단이 아니며, `X-Organization-Id`와 토큰 권한 검증을 대체하지 않는다.

### 4.6 증적 링크의 DB 무결성

통제 항목에 증적을 연결하는 저장소는 범용 `target_type + target_id` 조합이 아니라 `instance_control_evidence_links` 연결 테이블을 사용한다. 그래서 DB 자체가 잘못된 대상·다른 테넌트·다른 증적 자산의 버전 연결을 막는다.

| 열 | 제약 | 목적 |
| --- | --- | --- |
| `tenant_id, instance_control_id` | `instance_controls(tenant_id, id)` 복합 외래키 | 다른 조직의 통제 항목에 연결하지 못하게 차단 |
| `tenant_id, evidence_asset_id` | `evidence_assets(tenant_id, id)` 복합 외래키 | 해당 조직의 증적 자산만 연결 |
| `tenant_id, evidence_version_id, evidence_asset_id` | `evidence_versions(tenant_id, id, evidence_asset_id)` 복합 외래키 | snapshot 버전이 지정한 증적 자산에 실제로 속하는지 보장 |
| `link_mode, evidence_version_id` | CHECK | `rolling`은 버전 없음, `snapshot`은 버전 필수 |

시험·이슈·증적 요청에 증적을 붙이는 관계도 각각 전용 연결 테이블과 외래키를 둔다. API는 필요하면 이를 공통된 증적 링크 형태로 읽어 주되, 저장 단계에서 다형성 키만으로 무결성을 대신하지 않는다.

## 5. 인증, 권한, 개인정보

### 5.1 인증

- 사용자: OIDC Authorization Code + PKCE, 짧은 수명의 access token
- 서비스·수집기: OAuth client credentials 또는 워크로드 아이덴티티
- 파일 업로드 URL: 단일 자산·짧은 만료·콘텐츠 길이/체크섬/콘텐츠 유형 제한이 있는 서명 URL
- 웹훅: 발송 시각, 이벤트 id, 서명 헤더를 포함하고 수신자는 재전송 방지 창을 적용

### 5.2 권한

RBAC만으로는 부족하다. 서버는 조직, 범위 계층, 담당, 데이터 분류, 기능 권한을 함께 평가하는 ABAC를 사용한다.

| 역할 | 핵심 권한 | 금지/제약 |
| --- | --- | --- |
| Platform Admin | 테넌트·SSO·연동 정책 | 일반 검토자 대신 승인 불가 |
| Framework Steward | 자동 release와 카탈로그 동기화 상태 검토 | 자동 생성된 카탈로그를 직접 발행할 수 없음 |
| Control Owner | 통제 항목·증적 요청·개선 관리 | 범위 밖 열람 불가 |
| Evidence Contributor | 지정 요청의 업로드·제출 | 검토·삭제·만료 연장 불가 |
| Reviewer | 증적·시험 검토 | 본인이 제출한 대상 승인 불가 |
| Approver | 예외·고위험 결재 | 본인이 기안한 대상 승인 불가 |
| Auditor | 읽기·감사 패키지 생성 | 운영 데이터 변경 불가 |

서버는 객체 존재를 숨겨야 할 경우 404를 반환한다. 역할 확인을 클라이언트 UI에만 두지 않는다.

### 5.3 증적 파일과 개인정보

- 업로드는 격리 저장소로 시작하고 바이러스·콘텐츠·DLP 검사 완료 전에는 다운로드나 자동 수집 대상이 될 수 없다.
- checksum, MIME, 크기, 원본 파일명, 분류, 보존 정책, 스캔 결과, 접근 이력을 기록한다.
- 전송·저장 암호화와 별도 키 관리, 최소 권한 다운로드 URL, 접근 로그를 적용한다.
- 데이터 분류가 restricted이면 내보내기·AI 전송·외부 연동을 정책에 따라 차단 또는 마스킹한다.
- 보존·삭제·법적 보류 정책은 조직별 Policy Set으로 설정하며, 증적의 감사 연계 메타데이터는 보존 규칙에 따라 별도 관리한다.

## 6. 리소스 모델

| 리소스 | 필수 핵심 속성 | 구현 유의점 |
| --- | --- | --- |
| Instance | id, type, parent_id, name, owner, lifecycle_status, instance_summary | 법인·서비스·시스템 계층, 권한 범위와 Instance 목록 행의 기준 |
| Framework / Release | id, publisher, version, status, source_uri, content_hash | 발행본 불변 |
| CommonControl | control_code, control_class, objective, mapped_isms_p_items, mapped_csf_items, owner_policy | 자동 동기화된 통제 카탈로그 행; Common/Enhancement/Local 구분 |
| InstanceControl | common_control_id, instance_id, owner, frequency, latest_judgment, evidence_count | 화면의 통제 항목 중심 모델 |
| EvidenceAsset / Version | asset_id, latest_version, usable_version, version, source, checksum, scan_status, review_status, classification | 파일 본문과 버전 메타데이터 분리, 최신·사용 가능 버전 분리 |
| EvidenceLink | evidence_asset_id, link_mode, evidence_version_id?, target_type, target_id, purpose | rolling 또는 snapshot 방식으로 증적을 Control/Test/Issue에 재사용 |
| EvidenceRequest | instance_control_id, due_at, request_policy, submissions, outcome | 기한·검토 흐름의 원천 |
| TestDefinition / Run | method, criteria, sample_policy, executor, result | 정의와 실제 실행을 분리 |
| Issue / Remediation / Retest | severity, root_cause, action, validation, result, workstream | 실패에서 종결까지 추적; 개선/예외 전환을 구분 |
| Exception | reason, risk_acceptance, compensating_controls, expires_at, approvers, resolution | 반드시 만료·재승인, 개선 재개 또는 종결 근거 |
| AuditEvent / Package | actor, action, before_after, reason, hash_chain, snapshot_manifest | 불변 감사 체인·선택 시점 감사 패키지 |

## 7. API 목록

정확한 request/response schema와 enum은 OpenAPI 파일을 표준으로 한다. 아래 표는 제품 관점의 색인이다.

### 7.1 사용자·조직·대시보드

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET | /me | 현재 사용자, 역할, 권한, 접근 범위 조회 |
| GET/POST | /instances | 인스턴스 목록/생성 |
| GET/PATCH | /instances/{instanceId} | 인스턴스 상세/수정 |
| GET | /instances/{instanceId}/overview | 인스턴스 상세 상단 요약 |
| GET | /instances/{instanceId}/instance-controls | 해당 인스턴스의 Common Control 등록부; 도메인·최신 판정·검색 필터 지원 |
| GET | /instances/{instanceId}/control-summary | 행 확장용 도메인별 준수율과 Fail 상위 5개 |
| GET | /dashboard/overview | coverage, 통제, 증적, 위험 요약 |
| GET | /dashboard/coverage-trend | 기간별 coverage 추세 |
| GET | /dashboard/queues | 기한 임박 증적·시험·예외·조치 대기열 |
| GET | /metrics/coverage | 필터 가능한 coverage 지표 |
| GET | /activity | 권한 범위의 최근 활동 |

대시보드는 프론트엔드가 여러 목록을 조합해 계산하지 않는다. 서버가 권한·보존·필터 조건을 적용한 집계와 기준 시각 as_of를 반환한다.

`GET /instances`는 `type`, `owner_id`, `q`, `include=instance_summary`를 지원한다. 인스턴스 관리 화면에서는 `instance_summary`를 포함해 생성된 통제 항목 수, 통제 준수율, 미결 이슈 수를 한 번에 읽는다. 행을 펼칠 때만 `control-summary`를 호출한다. 이 응답은 활성 도메인 전체와 최신 Fail 상위 5개를 반환하며, UI가 15개 도메인을 두 열로 배치하는 방식은 API 계약에 고정하지 않는다.

### 7.2 프레임워크·공통 통제

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET/POST | /frameworks | 프레임워크 목록/등록 |
| GET | /frameworks/{frameworkId}/releases | 자동 생성된 release 목록 |
| GET | /framework-releases/{releaseId} | release 상세와 이 release에 속한 Common Control 목록 |
| GET | /framework-releases/{releaseId}/changes | release 간 변경점 |
| GET | /framework-releases/{releaseId}/{controlId} | 해당 release의 Common Control 상세 |
| GET | /framework-releases/{releaseId}/{controlId}/instance-controls | 해당 Common Control에서 생성된 통제 항목 목록 |

`GET /framework-releases/{releaseId}`의 `common_controls`는 control_class, 보안 도메인, 담당자, 카탈로그에 내장된 ISMS-P·CSF 매핑, 생성된 통제 항목 수를 포함한다. 이는 해당 release가 소유한 고정 카탈로그 전체이며 전역 `/common-controls` 목록은 제공하지 않는다. 통제 생성·수정 API도 없고, 목록의 행은 `GET /framework-releases/{releaseId}/{controlId}`로만 연다. 상세의 “생성된 통제 항목”은 별도 관계 API가 반환한 실제 통제 항목만 표시하며, 임의로 조직 범위 목록 일부를 잘라 보여주지 않는다. 원본 ID가 없는 현재 화면의 임시 행 식별자는 운영 데이터에서 stable id와 provenance로 대체한다.

### 7.3 통제 항목 상세

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET/PATCH | /instance-controls/{instanceControlId} | 상세/운영 메타데이터 수정 |
| GET/POST | /instance-controls/{instanceControlId}/evidence-links | 이 통제 항목에 연결된 증적 조회/연결 |
| POST | /instance-controls/{instanceControlId}/evidence-upload-sessions | 증적 탭 업로드 버튼의 파일 전송 세션·서명 URL 생성 |
| POST | /instance-controls/{instanceControlId}/evidence-upload-sessions/{sessionId}/finalize | 업로드 체크섬 확정·스캔 시작·이 통제 항목 증적으로 연결 |
| GET/POST | /instance-controls/{instanceControlId}/evidence-requests | 증적 탭의 요청·제출·검토 상태 목록/요청 생성 |
| GET | /instance-controls/{instanceControlId}/verification | 검증·재시험 탭의 검증 정의·사이클·증적별 시험 결과 |
| POST | /instance-controls/{instanceControlId}/verification-results | 검증·재시험 탭의 시험 결과 기록 |
| GET | /instance-controls/{instanceControlId}/verification-alerts | 개선·예외 탭의 미처리 검증 경고 |
| POST | /instance-controls/{instanceControlId}/verification-alerts/{alertId}/resolution | 경고를 개선과제·예외 또는 후속 조치 없음으로 처리 |
| GET | /instance-controls/{instanceControlId}/timeline | 전 영역을 묶은 감사 타임라인 |

Instance Control 상세의 기본 탭은 Overview다. 인스턴스 상세의 등록부 행에는 Common Control 코드·제목, 도메인, 최신 판정, 최근 시험일, 연결 증적 수, 담당자와 12자리 `instance_control_id`를 함께 반환한다. 화면은 이 값으로 `/instance-controls/{instanceControlId}`로 이동한다. `GET /instance-controls/{instanceControlId}`는 Overview 탭의 운영 정보를 반환한다. 증적 탭의 업로드 버튼은 하위 upload session을 만들고, 서명 URL 전송 후 같은 하위 `finalize`를 호출한다. 스캔이 통과하면 서버가 Evidence Asset·Version을 만들고 이 Instance Control에 연결한다. 검증·재시험 탭은 `GET /verification` 한 번으로 검증 정의, 현재 사이클, 증적별 판정·재시험 기한을 함께 읽고, 결과 기록만 `POST /verification-results`로 처리한다. 개선·예외 탭은 아직 개선과제나 예외가 아닌 미처리 검증 경고를 `GET /verification-alerts`로 표시한다. 카드의 개선과제 등록·예외 처리 버튼은 해당 alert의 `resolution`을 생성한다. `GET /instance-controls/{instanceControlId}/timeline`은 Evidence·Test·Issue·Exception 상태 변경을 actor, 발생 시각, 이전/이후 상태, 연결 객체와 함께 반환하므로 History 탭은 별도 이력 저장소를 만들지 않는다.

### 7.4 증적 수명주기

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET/POST | /evidence-assets | 증적 자산 목록/등록 |
| GET | /evidence-assets/{assetId} | 자산 상세 |
| GET/POST | /evidence-assets/{assetId}/versions | 버전 조회/외부 참조 버전 추가 |
| GET | /evidence-assets/{assetId}/usages | 연결된 통제·시험·요청과 rolling/snapshot 참조 조회 |
| POST | /evidence-assets/{assetId}/collections | connector 증적의 지금 수집 실행 |
| POST | /evidence-upload-sessions | 파일 업로드 세션·서명 URL 생성 |
| POST | /evidence-upload-sessions/{sessionId}/finalize | 체크섬 확정·스캔 대기 전환 |
| GET/POST | /evidence-links | 자산 버전을 시험·이슈 등 비(非)통제 항목 대상에 연결 |
| GET/POST | /evidence-requests | 증적 요청 목록/생성 |
| GET/PATCH | /evidence-requests/{requestId} | 요청 상세/기한 등 수정 |
| POST | /evidence-requests/{requestId}/submissions | 증적 제출 |
| POST | /evidence-versions/{versionId}/verification-requests | 증적 상세의 검증 요청 버튼: 지정 검토자에게 해당 버전 검증 요청 |
| POST | /evidence-versions/{versionId}/reviews | 검토 결론 기록 |
| POST | /evidence-versions/{versionId}/downloads | 권한·분류·스캔 상태 확인 후 단기 다운로드 URL 발급 |

증적 관리 목록은 권한 있는 인스턴스만 조회하며 `instance_id`, `review_status`, `validity_status`, `source_type`, `q`를 필터로 지원한다. 각 행에는 증적명, 최신 버전, 최신 검토 상태, 유효기한, 사용처 수, 제출자와 자동 수집의 마지막 상태·실패 사유를 반환한다. "확인 대기", "7일 이내 만료", "요청 기한 초과"는 각각 바로 적용 가능한 목록 필터 또는 `GET /evidence-requests?due_state=overdue` 링크를 반환한다. 기한 초과 항목은 요청별 요약으로 반환하고, 선택 시 `instance_control_id`를 통해 해당 통제의 Evidence 탭으로 이동한다. 증적 상세의 **검증 요청**은 `POST /evidence-versions/{versionId}/verification-requests`로 clean 버전의 검토자·기한·메시지를 배정한다. 그 뒤 검토자가 `POST /evidence-versions/{versionId}/reviews`로 accepted/rejected/needs_information 결론을 기록한다. 통제 상세의 Evidence 탭은 `evidence-links`, 하위 upload session, `evidence-requests`만 사용하므로 화면이 범용 `target_type`과 `target_id`를 직접 조합하지 않는다.

수동 PDF/JSON/DOCX/XLSX/ZIP 업로드와 자동 수집 결과는 같은 EvidenceAsset 모델로 수렴한다. 새 버전은 기존 파일을 덮어쓰지 않고 다음 `version_no`로 생성한다. rolling 연결이 세 개인 Asset에 새 버전을 등록하면 세 통제에서 해당 최신 버전을 볼 수 있지만, usable 버전은 독립 검토가 accepted가 되기 전까지 바뀌지 않는다. ZIP은 정책상 허용될 때만 제한된 깊이의 압축 해제 검사와 악성코드 검사를 수행한다. 스캔 실패 또는 보류된 파일은 검토·다운로드·AI 활용이 금지된다.

### 7.5 시험, 이슈, 개선, 예외

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET/POST | /test-definitions | 반복 가능한 시험 정의 |
| POST | /test-definitions/{definitionId}/approve | 시험 정의 승인 |
| GET/POST | /test-runs | 시험 실행 조회/생성 |
| POST | /instance-controls/{instanceControlId}/verification-alerts/{alertId}/resolution | 검증 경고 후 사람의 개선과제/예외/조치 없음 판정 기록 |
| GET/POST | /issues | 이슈 목록/등록 |
| GET/PATCH | /issues/{issueId} | 이슈 상세/수정 |
| POST | /issues/{issueId}/remediations | 시정조치 생성 |
| POST | /issues/{issueId}/exceptions | 예외·위험 수용 기안 |
| POST | /issues/{issueId}/retests | 재시험 요청 |
| POST | /issues/{issueId}/close | 검증 후 종결 |
| POST | /exceptions/{exceptionId}/approve | 독립 승인 |
| POST | /exceptions/{exceptionId}/renew | 새 기간의 갱신 기안 |
| GET | /exceptions | 예외 관리 탭의 전역 목록·만료 임박 필터 |
| GET | /exceptions/{exceptionId} | 예외 상세 패널 |
| POST | /exceptions/{exceptionId}/resume-remediation | 만료/재검토 예외에서 개선과제로 복귀 |
| POST | /exceptions/{exceptionId}/close | 더 이상 필요 없는 예외의 종결 기록 |

전역 개선과제 화면은 `GET /issues`, 전역 예외 관리 화면은 `GET /exceptions`를 사용한다. Instance Control 상세의 개선·예외 탭은 아직 생성되지 않은 개선과제·예외가 아니라 `GET /instance-controls/{instanceControlId}/verification-alerts`의 미처리 검증 경고를 표시한다. 경고를 처리해 만들어진 개선과제나 예외는 각 전역 화면에서 담당자·기한·상태·연결 Instance Control 요약과 함께 관리한다.

증적 검증 또는 Test Run이 `failed`가 되어도 서버는 Issue를 자동 생성하지 않는다. 서버는 Instance Control 아래에 검증 경고를 만들고, 권한 있는 사용자가 `POST /instance-controls/{instanceControlId}/verification-alerts/{alertId}/resolution`으로 아래 중 하나를 명시적으로 판정해야 한다.

- `create_improvement_issue`: 실패 근거와 담당자·기한으로 개선과제를 생성한다.
- `propose_exception`: 동일한 실패 근거에서 Issue와 예외 신청을 원자적으로 생성해 예외 결재로 보낸다. 예외 승인 전에도 Pass로 계산하지 않는다.
- `no_follow_up`: 오탐, 중복 또는 범위 제외 등 조치하지 않는 이유와 검토자를 불변 기록으로 남긴다.

따라서 클라이언트는 `createIssue(instanceControlId, testId)` 같은 임의 함수를 호출하지 않는다. 실패 처리와 후속 생성은 검증 경고의 `resolution` API 및 request/response 계약으로만 처리한다.

이슈 종결은 담당자가 버튼을 누르는 것으로 완료되지 않는다. `GET /issues`와 `GET /issues/{issueId}`는 `closure_eligibility.can_close`, `passing_retest_id`, `blockers`를 반환한다. 연결 시정조치가 verified이고 해당 이슈의 최신 재시험이 passed일 때만 `can_close=true`이며, 그때만 UI가 `[종결]`을 활성화한다. 승인된 예외는 일시적 위험 수용일 뿐 Pass나 이슈 종결 근거가 될 수 없다. 재시험이 failed면 이슈는 `in_progress`로 돌아간다. 예외 신청·반려·만료·재검토·연장·개선 재개·종결은 모두 append-only 감사 이벤트와 원 이슈의 `workstream` 변경을 남긴다.

### 7.6 변경 영향, 작업, 알림, 감사·내보내기

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET/POST | /impact-reviews | release/통제 변경 영향 검토 |
| GET/POST | /tasks | 할 일 목록/생성 |
| GET/PATCH | /tasks/{taskId} | 할 일 상세/수정 |
| GET | /notifications | 사용자 알림 inbox |
| GET/PUT | /notification-preferences | 이벤트·채널·빈도 설정 |
| GET | /notification-dispatches | 발송 이력과 실패 원인 |
| POST | /exports | 비동기 일반 보고서/CSV/PDF 내보내기 |
| GET | /audit-events | 필터 가능한 불변 감사 이벤트 |
| GET/POST | /audit-packages | 감사 패키지 목록/생성 |
| GET | /audit-packages/{packageId} | 패키지 준비 상태·다운로드 권한 |

감사 패키지는 감사인 포털·질의응답을 포함하지 않는다. 선택한 `instance_control_ids`의 기준 시각(`as_of`) 이전 최신 사용 가능 증적 버전과 최신 시험 실행 결과를 freeze하여 manifest와 함께 묶는 export 범위다. `POST /audit-packages`는 202과 package id를 반환하고, sealed 이후 최신 증적·시험이 바뀌어도 manifest는 변하지 않는다. 결과 파일은 만료되는 최소 권한 URL로만 제공하고, 대상 범위·분류·생성자·다운로드 이벤트를 감사한다.

### 7.7 연동, 웹훅, AI

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET/POST | /integrations/connections | AWS·Okta·GitHub 등 연결 등록 |
| POST | /integrations/connections/{connectionId}/collections | 수집 작업 시작 |
| GET/POST | /webhook-subscriptions | 이벤트 구독 등록 |
| GET/POST | /ai-proposals | 근거 인용형 AI 초안 생성 |
| POST | /ai-proposals/{proposalId}/accept | 사용자 수정 후 초안을 업무 객체로 반영 |

AI Proposal은 model version, prompt template version, input evidence version ids, retrieval citations, policy decision, 생성 시각을 저장한다. AI 출력은 승인·예외 활성화·이슈 종결·시험 통과를 직접 실행할 수 없다.

## 8. 필수 업무 흐름

### 8.1 프레임워크 변경부터 적용까지

1. 자동 동기화 작업이 GapZer0 Framework release를 생성·버전 관리·발행하고, 고정된 Common Control 카탈로그와 각 행의 ISMS-P·CSF 매핑을 반영한다.
2. 새 release가 자동 발행되면 서버가 영향받는 Common Control과 Instance Control에 Impact Review를 만든다.
3. Control Owner가 적용 결정을 내려 증적 요청·시험·작업을 생성한다.
4. 감사 타임라인은 release → common control → instance control의 연결을 보존한다.

### 8.2 증적 업로드와 검토

1. Contributor가 Instance Control 증적 탭, Evidence Request 또는 전역 자산 등록 화면에서 upload session을 요청한다.
2. 클라이언트는 반환된 서명 URL에 파일을 전송한다.
3. finalize가 체크섬·크기·MIME를 확정하고 scanning 상태로 바꾼다.
4. 스캔 통과 후에만 Evidence Version을 Evidence Link로 연결할 수 있다.
5. Contributor 또는 Control Owner가 증적 상세의 검증 요청으로 clean 버전을 지정 Reviewer에게 배정한다.
6. Reviewer가 accept/reject/needs_information 결론과 코멘트를 기록한다.
7. accepted·유효 버전만 Asset의 usable_version으로 승격한다. 최신 제출본이 pending_review여도 직전 usable_version은 유지한다.
8. 필요한 경우 Asset을 rolling 방식으로 다른 통제 항목에 재사용하고, 시험·기존 검토·감사 패키지에는 특정 버전을 snapshot으로 연결한다. 연결 목적과 재사용 근거를 기록한다.

### 8.3 실패, 개선, 재시험, 예외

1. Test Run 실패 또는 증적 검토 반려는 원본 결과와 Instance Control 아래의 검증 경고만 기록한다. 서버는 Issue를 자동 생성하지 않는다.
2. Control Owner 또는 Reviewer가 검증 경고의 resolution API로 개선과제 생성, 예외 신청 또는 조치 없음(근거 필수)을 명시적으로 선택한다.
3. 개선과제로 판정되면 Control Owner가 Remediation과 완료 기준을 등록하고 Issue를 `in_progress`로 전환한다.
4. 예외로 판정되면 서버는 Issue와 pending-approval Exception을 원자적으로 만들고, 독립 Approver가 승인하거나 반려한다. 반려되면 원 Issue는 개선 workstream으로 돌아간다.
5. 만료된 예외는 재검토 후 새 revision으로 연장하거나, 개선을 재개하거나, 더 이상 필요 없는 경우 근거와 함께 종결한다.
6. 조치가 완료되면 Issue를 `pending_retest`로 전환해 Retest를 실행하고 결과 증적을 snapshot으로 연결한다. Retest failed는 `in_progress`로 되돌린다.
7. 서버가 `closure_eligibility.can_close=true`를 반환한 경우에만 `[종결]`을 활성화하고 Issue close API를 허용한다.

## 9. 비기능·보안 수용 기준

### 9.1 성능과 신뢰성

- 일반 목록·상세 GET의 p95 목표는 800ms 이하, 집계 API는 2초 이하로 측정한다.
- 수집·내보내기·스캔은 비동기 Job으로 처리하며 재시도 정책, 지수 백오프, dead-letter 처리와 상태 조회 API를 제공한다.
- Idempotency Key는 최소 24시간 보존한다.
- 웹훅은 at-least-once 발송이며 수신자가 event id로 중복 제거한다.
- 사용자 시간대 표시를 위해 timezone을 저장하되 이벤트 원본은 UTC로 유지한다.

### 9.2 보안 테스트

- 조직 A의 토큰으로 조직 B의 id를 넣은 모든 객체 API가 데이터 없이 404 또는 403을 반환하는지 검증한다.
- 담당자 변경, 예외 승인, 이슈 종결, 자동 release 발행의 무결성에 대해 권한·상태 검증을 우회할 수 없는지 검증한다.
- BOLA/IDOR, 기능 수준 인가, 속성 수준 인가, 과도한 데이터 노출, 페이지네이션 우회, mass assignment를 자동 테스트한다.
- 업로드 파일의 확장자 위장, polyglot, ZIP bomb, 악성코드, 초과 크기, 체크섬 불일치, 스캔 미완료 접근을 테스트한다.
- ETag 없는 변경, 오래된 ETag 변경, 같은 Idempotency-Key 재시도, 다른 payload의 키 재사용을 테스트한다.
- 감사 이벤트를 변경·삭제할 수 없고 export·다운로드·권한 거부도 기록되는지 검증한다.

## 10. 구현 준비 확인표

| 항목 | 완료 조건 |
| --- | --- |
| 테넌트 격리 | 모든 repository/query에 organization_id 강제, 인가 테스트 통과 |
| 식별자·원본 추적 | 화면 표시 코드와 내부 id 분리, source/provenance 보존 |
| 상태 전이 | 서버 상태 머신·권한·SoD·ETag·감사 이벤트 적용 |
| 증적 저장소 | 직접 업로드, 외부 참조, 버전, 격리, 스캔, 보존, 재사용 링크 구현 |
| 대시보드 | 실제 운영 데이터에서 as_of 포함 집계, 권한 범위 반영 |
| 감사성 | 모든 쓰기·승인·다운로드·AI 반영이 immutable event로 추적 |
| 비동기 작업 | 수집·스캔·내보내기·웹훅 상태, 재시도, 실패 가시화 |
| 계약 검증 | OpenAPI lint, 요청/응답 contract test, 권한·동시성·상태 전이 E2E 통과 |

## 11. 구현 전에 결정할 운영 정책

| 결정 항목 | 기본 제안 | 책임 주체 |
| --- | --- | --- |
| 테넌트·범위 모델 | organization + 계층형 scope, 상속은 명시적 허용 목록만 | 제품/보안 |
| 증적 보존기간 | 분류·규정·법적 보류가 결합된 Policy Set | 법무/보안 |
| 위험 등급·SLA | Critical/High/Medium/Low별 기한과 에스컬레이션 | GRC 책임자 |
| 예외 결재선 | 위험·데이터 분류·범위별 다단계 승인 | 보안/리스크 |
| 자동 수집 최소 권한 | 읽기 전용, 공급자별 별도 서비스 계정 | 플랫폼/보안 |
| 감사 패키지 포맷 | 범위·기간·프레임워크별 PDF/CSV/증적 manifest | 감사/제품 |
| 통제 준수율 | 자동 생성된 모든 통제를 분모, 최신 유효 시험 passed만 분자; 예외는 Pass로 계산하지 않음 | GRC/감사 |
| AI 허용 데이터 | 분류별 masking·전송 금지·보존·모델 제공자 기준 | 보안/법무 |

이 정책값을 소스 코드 enum이나 화면 상수로 고정하지 않는다. 버전이 있는 Policy Set으로 관리하고, 정책 변경도 감사 이벤트에 남긴다.

## 12. 조사 근거와 한계

이번 명세는 라이브 UI 관찰을 제품 범위의 1차 기준으로 두고, 다음 외부 기준을 API 설계 위험 검토에 사용했다.

| 주제 | 설계 반영 | 근거 |
| --- | --- | --- |
| NIST CSF 2.0 | Current/Target Profile, gap/action plan, 참조 자료를 증적 자체로 오인하지 않는 모델 | [NIST CSF 2.0](https://www.nist.gov/cyberframework), [Organizational Profiles QSG](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.1302.ipd.pdf) |
| ISMS-P | 자동 동기화된 Common Control 카탈로그의 ISMS-P 매핑 필드 기준 | [KISA ISMS-P](https://isms.kisa.or.kr/main/ispims/notice/) |
| 개인정보 보호 | 접근 로그, 암호화, 안전조치, 불필요 정보 파기·분리 요구를 증적 보관·접근 모델에 반영 | [개인정보 보호법](https://www.law.go.kr/법령/개인정보보호법), [시행령](https://www.law.go.kr/법령/개인정보보호법시행령) |
| API 인가 | 객체·기능·속성 수준 인가와 대량 노출 방지 | [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) |
| API 계약 | OpenAPI 3.1.1, OAuth 보안 관행, 이벤트 상호운용 | [OpenAPI 3.1.1](https://spec.openapis.org/oas/v3.1.1.html), [OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700), [CloudEvents](https://cloudevents.io/) |
| 관계·증적 모델 | 자원 관계를 API 계약에 명시하고, 통제 구현·평가 결과·증적·개선 흐름을 분리 | [Microsoft Graph Navigation Property](https://github.com/microsoft/api-guidelines/blob/vNext/graph/patterns/navigation-property.md), [NIST OSCAL Layers and Models](https://pages.nist.gov/OSCAL/learn/concepts/layer/), [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) |

한계: 라이브 사이트는 동작·문구·정보구조를 확인하기 위한 기준일 뿐 백엔드 데이터 모델이나 권한 규칙의 증거는 아니다. 법령 적용, 보존기간, 위험 수용 결재선, 공급자별 연동 권한은 고객 조직의 법무·보안·감사 책임자가 확정해야 한다.

## 13. 인수인계

- 사람용 설계·업무 규칙: 이 문서
- 기계 판독 API 계약: [gapzero-openapi-v1.yaml](./gapzero-openapi-v1.yaml)
- 구현 우선순위: P0의 테넌트·조직 범위·공통 통제·통제 항목·증적·시험·이슈·예외·감사부터 세로 슬라이스로 제공
- 첫 E2E 시나리오: 프레임워크 변경 → 통제 항목 영향 검토 → 증적 업로드/검토 → 시험 실패 → 시정조치/재시험 → 감사 패키지 생성
