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
| Common Control 목록 | 프레임워크 요구사항을 재사용 통제로 정규화하고 Common/Enhancement/Local 분류 및 매핑 근거 제공 | P0 |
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

### 2.1 매핑 무결성

- Framework Release는 발행 후 원문, 버전, 해시, 요구사항 관계를 변경할 수 없다.
- Requirement는 특정 release에만 속한다.
- Mapping Assertion은 요구사항과 Common Control의 관계, 방향, 매핑 유형(Direct/Partial/Related/Gap), 근거, 제안자·검토자·승인자를 모두 기록한다.
- 하나의 통제가 여러 요구사항을 충족할 수 있고, 하나의 요구사항이 여러 통제와 함께 충족될 수 있다. 단일 매핑으로 충족 여부를 자동 확정하지 않는다.
- Partial 또는 Related 매핑은 보완 통제 또는 잔여 요구사항을 필수로 둔다.
- 승인된 매핑을 수정하려면 기존 레코드를 덮어쓰지 않고 새 draft와 감사 이벤트를 생성한다.

### 2.2 통제·인스턴스 관계

Common Control은 공통 목적·최소 요구사항·검증 방법을 가진 재사용 단위다. Control Instance는 조직 범위에 Common Control을 적용한 책임 단위다.

Control Instance 상세는 기존의 단순 탭을 아래 목적 중심 체인으로 제공한다.

1. 적용 결정: 범위, 적용 상태, 제외 사유, 잔여 요구사항, 책임자와 주기
2. 증적·검토: 요청, 자산, 버전, 연결 대상, 제출과 검토 결론
3. 검증·재시험: 시험 정의, 실행, 실패 근거, 재시험 결과
4. 개선·예외: 이슈, 시정조치, 보완통제, 위험 수용, 만료·재승인
5. 이력: 변경자·시각·이전/이후 값·근거·상관관계를 갖는 불변 감사 이력

### 2.3 불변성·동시성

| 대상 | 변경 방식 |
| --- | --- |
| Framework Release, Audit Event, 시험 실행 결과, 승인된 결론 | append-only |
| Evidence Asset | 파일 본문 교체 금지. 새 Evidence Version 생성 |
| 승인된 매핑·예외·적용 결정 | 후속 버전 또는 새 상태 전이 |
| 일반 수정 가능 리소스 | If-Match ETag 조건부 갱신 |
| 모든 쓰기 요청 | Idempotency-Key 필수 |

동일 리소스를 두 사용자가 수정하면 서버는 412 Precondition Failed를 반환하고 최신 ETag, 충돌한 리소스 버전, 재조회 링크를 제공한다.

## 3. 상태 전이

| 리소스 | 허용 상태 |
| --- | --- |
| Framework Release | draft → review → published → superseded |
| Mapping Assertion | draft → review → approved 또는 rejected → superseded |
| Applicability Decision | pending → applicable 또는 not_applicable → reviewed |
| Evidence Version | pending_upload → uploaded → scanning → available 또는 quarantined → reviewed |
| Evidence Request | open → submitted → under_review → accepted 또는 rejected → overdue |
| Test Run | planned → running → passed 또는 failed 또는 blocked |
| Issue | open → in_progress → pending_retest → resolved 또는 closed |
| Remediation | planned → in_progress → awaiting_validation → verified 또는 cancelled |
| Exception | draft → pending_approval → active → expiring → expired 또는 rejected 또는 revoked |
| Export Job | queued → running → completed 또는 failed 또는 expired |

서버는 상태 건너뛰기, 만료된 예외의 재활성화, 종료된 이슈에 미검증 시정조치를 연결하는 요청을 409 Conflict로 거부한다.

## 4. 공통 HTTP 계약

### 4.1 기본 규칙

- Base URL: https://api.gapzero.example.com/v1
- 콘텐츠 유형: application/json; charset=utf-8
- 시간: RFC 3339 UTC 문자열
- 식별자: URL-safe opaque string. 화면 코드(FRM-080, INS-GP-01 등)와 내부 id를 혼동하지 않는다.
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
| Framework Steward | release·요구사항·매핑 초안 | 자신의 매핑 단독 승인 불가 |
| Control Owner | 인스턴스·증적 요청·개선 관리 | 범위 밖 열람 불가 |
| Evidence Contributor | 지정 요청의 업로드·제출 | 검토·삭제·만료 연장 불가 |
| Reviewer | 증적·시험 검토 | 본인이 제출한 대상 승인 불가 |
| Approver | 매핑·예외·고위험 결재 | 본인이 기안한 대상 승인 불가 |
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
| OrganizationScope | id, type, parent_id, name, lifecycle_status | 법인·서비스·시스템 계층, 권한 범위의 기준 |
| Framework / Release | id, publisher, version, status, source_uri, content_hash | 발행본 불변 |
| Requirement | id, release_id, reference, text, domain | 규정의 원자 단위 |
| MappingAssertion | requirement_id, control_id, mapping_type, rationale, evidence_refs, status | 주장과 증명을 분리 |
| CommonControl | control_code, control_class, objective, requirements, owner_policy | Common/Enhancement/Local 구분 |
| ControlInstance | control_id, scope_id, applicability, owner, frequency, coverage | 화면의 통제 인스턴스 중심 모델 |
| EvidenceAsset / Version | asset_id, version, source, checksum, scan_status, classification | 파일 본문과 버전 메타데이터 분리 |
| EvidenceLink | evidence_version_id, target_type, target_id, purpose | 증적을 Control/Test/Issue에 재사용 |
| EvidenceRequest | instance_id, due_at, request_policy, submissions, outcome | 기한·검토 흐름의 원천 |
| TestDefinition / Run | method, criteria, sample_policy, executor, result | 정의와 실제 실행을 분리 |
| Issue / Remediation / Retest | severity, root_cause, action, validation, result | 실패에서 종결까지 추적 |
| Exception | reason, risk_acceptance, compensating_controls, expires_at, approvers | 반드시 만료·재승인 |
| AuditEvent / Package | actor, action, before_after, reason, hash_chain | 불변 감사 체인·감사 패키지 |

## 7. API 목록

정확한 request/response schema와 enum은 OpenAPI 파일을 표준으로 한다. 아래 표는 제품 관점의 색인이다.

### 7.1 사용자·조직·대시보드

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET | /me | 현재 사용자, 역할, 권한, 접근 범위 조회 |
| GET/POST | /organization-scopes | 범위 목록/생성 |
| GET/PATCH | /organization-scopes/{scopeId} | 범위 상세/수정 |
| GET | /organization-scopes/{scopeId}/overview | 인스턴스 상세 상단 요약 |
| GET | /dashboard/overview | coverage, 통제, 증적, 위험 요약 |
| GET | /dashboard/coverage-trend | 기간별 coverage 추세 |
| GET | /dashboard/queues | 기한 임박 증적·시험·예외·조치 대기열 |
| GET | /metrics/coverage | 필터 가능한 coverage 지표 |
| GET | /activity | 권한 범위의 최근 활동 |

대시보드는 프론트엔드가 여러 목록을 조합해 계산하지 않는다. 서버가 권한·보존·필터 조건을 적용한 집계와 기준 시각 as_of를 반환한다.

### 7.2 프레임워크·요구사항·매핑·공통 통제

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET/POST | /frameworks | 프레임워크 목록/등록 |
| GET/POST | /frameworks/{frameworkId}/releases | release 목록/초안 생성 |
| GET | /framework-releases/{releaseId} | release 상세 |
| POST | /framework-releases/{releaseId}/publish | review 통과 release 발행 |
| GET | /framework-releases/{releaseId}/changes | release 간 변경점 |
| GET/POST | /requirements | 요구사항 목록/등록 |
| GET/POST | /mapping-assertions | 매핑 목록/기안 |
| GET/PATCH | /mapping-assertions/{mappingId} | 매핑 상세/수정 |
| POST | /mapping-assertions/{mappingId}/approve | 독립 승인 |
| GET/POST | /common-controls | 공통 통제 목록/생성 |
| GET/PATCH | /common-controls/{controlId} | 통제 상세/수정 |

공통 통제 목록은 control_class, 보안 도메인, 담당자, 프레임워크별 매핑, 생성된 인스턴스 수를 포함한다. 원본 ID가 없는 현재 화면의 임시 행 식별자는 운영 데이터에서 stable id와 provenance로 대체한다.

### 7.3 통제 인스턴스와 적용 결정

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET/POST | /control-instances | 범위별 인스턴스 목록/생성 |
| GET/PATCH | /control-instances/{instanceId} | 상세/운영 메타데이터 수정 |
| POST | /control-instances/{instanceId}/applicability-decisions | 적용·비적용 결정 기안 |
| GET | /control-instances/{instanceId}/timeline | 전 영역을 묶은 감사 타임라인 |

적용 결정의 비적용 사유는 자유 텍스트만으로 끝나지 않는다. 적용 범위, 배제 근거, 검토자, 검토일, 재검토 기한, 영향받는 요구사항과 잔여 위험을 가진다.

### 7.4 증적 수명주기

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET/POST | /evidence-assets | 증적 자산 목록/등록 |
| GET | /evidence-assets/{assetId} | 자산 상세 |
| GET/POST | /evidence-assets/{assetId}/versions | 버전 조회/외부 참조 버전 추가 |
| POST | /evidence-upload-sessions | 파일 업로드 세션·서명 URL 생성 |
| POST | /evidence-upload-sessions/{sessionId}/finalize | 체크섬 확정·스캔 대기 전환 |
| GET/POST | /evidence-links | 자산 버전을 통제·시험·이슈에 연결 |
| GET/POST | /evidence-requests | 증적 요청 목록/생성 |
| GET/PATCH | /evidence-requests/{requestId} | 요청 상세/기한 등 수정 |
| POST | /evidence-requests/{requestId}/submissions | 증적 제출 |
| POST | /evidence-versions/{versionId}/reviews | 검토 결론 기록 |

수동 PDF/JSON/DOCX/XLSX/ZIP 업로드와 자동 수집 결과는 같은 EvidenceAsset 모델로 수렴한다. ZIP은 정책상 허용될 때만 제한된 깊이의 압축 해제 검사와 악성코드 검사를 수행한다. 스캔 실패 또는 보류된 파일은 검토·다운로드·AI 활용이 금지된다.

### 7.5 시험, 이슈, 개선, 예외

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET/POST | /test-definitions | 반복 가능한 시험 정의 |
| POST | /test-definitions/{definitionId}/approve | 시험 정의 승인 |
| GET/POST | /test-runs | 시험 실행 조회/생성 |
| GET/POST | /issues | 이슈 목록/등록 |
| GET/PATCH | /issues/{issueId} | 이슈 상세/수정 |
| POST | /issues/{issueId}/remediations | 시정조치 생성 |
| POST | /issues/{issueId}/exceptions | 예외·위험 수용 기안 |
| POST | /issues/{issueId}/retests | 재시험 요청 |
| POST | /issues/{issueId}/close | 검증 후 종결 |
| POST | /exceptions/{exceptionId}/approve | 독립 승인 |
| POST | /exceptions/{exceptionId}/renew | 새 기간의 갱신 기안 |

이슈 종결은 담당자가 버튼을 누르는 것으로 완료되지 않는다. 연결된 시정조치가 verified 상태이고, 필요한 재시험이 passed이며, 예외가 active이면 해당 예외의 만료·승인·보완통제가 유효한지 확인해야 한다.

### 7.6 변경 영향, 작업, 알림, 감사·내보내기

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET/POST | /impact-reviews | release/통제 변경 영향 검토 |
| GET/POST | /tasks | 할 일 목록/생성 |
| GET/PATCH | /tasks/{taskId} | 할 일 상세/수정 |
| GET | /notifications | 사용자 알림 inbox |
| GET/PUT | /notification-preferences | 이벤트·채널·빈도 설정 |
| GET | /notification-dispatches | 발송 이력과 실패 원인 |
| POST | /exports | 비동기 감사 패키지/CSV/PDF 내보내기 |
| GET | /audit-events | 필터 가능한 불변 감사 이벤트 |
| GET/POST | /audit-packages | 감사 패키지 목록/생성 |
| GET | /audit-packages/{packageId} | 패키지 준비 상태·다운로드 권한 |

대용량 내보내기는 202 Accepted와 ExportJob을 반환한다. 결과 파일은 만료되는 최소 권한 URL로만 제공하고, 대상 범위·분류·생성자·다운로드 이벤트를 감사한다.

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

1. Steward가 release 초안을 등록하고 Requirement를 분해한다.
2. 매핑 후보를 MappingAssertion으로 기안하고 근거·복합 충족 조건·gap을 첨부한다.
3. 독립 Approver가 매핑을 승인하거나 반려한다.
4. release를 publish하면 서버가 영향받는 Common Control과 Control Instance에 Impact Review를 만든다.
5. Control Owner가 적용 결정을 내려 증적 요청·시험·작업을 생성한다.
6. 감사 타임라인은 release → requirement → mapping → control → instance의 연결을 보존한다.

### 8.2 증적 업로드와 검토

1. Contributor가 Evidence Request 또는 자산 등록 화면에서 upload session을 요청한다.
2. 클라이언트는 반환된 서명 URL에 파일을 전송한다.
3. finalize가 체크섬·크기·MIME를 확정하고 scanning 상태로 바꾼다.
4. 스캔 통과 후에만 Evidence Version을 Evidence Link로 연결할 수 있다.
5. Reviewer가 accept/reject/needs_changes 결론과 코멘트를 기록한다.
6. 필요한 경우 동일 자산 버전을 다른 통제 인스턴스와 시험에 재사용하되, 연결 목적과 재사용 근거를 기록한다.

### 8.3 실패, 개선, 재시험, 예외

1. Test Run 실패 또는 검토 반려가 Issue를 생성하거나 기존 이슈에 연결한다.
2. Control Owner가 Remediation과 완료 기준을 등록한다.
3. 위험을 일시적으로 수용해야 하면 Exception에 만료일, 수용자, 보완통제, 근거를 기안한다.
4. 독립 Approver가 예외를 승인한다.
5. 조치가 완료되면 Retest를 실행하고 결과 증적을 연결한다.
6. 모든 종결 조건이 충족된 경우에만 이슈를 close한다.

## 9. 비기능·보안 수용 기준

### 9.1 성능과 신뢰성

- 일반 목록·상세 GET의 p95 목표는 800ms 이하, 집계 API는 2초 이하로 측정한다.
- 수집·내보내기·스캔은 비동기 Job으로 처리하며 재시도 정책, 지수 백오프, dead-letter 처리와 상태 조회 API를 제공한다.
- Idempotency Key는 최소 24시간 보존한다.
- 웹훅은 at-least-once 발송이며 수신자가 event id로 중복 제거한다.
- 사용자 시간대 표시를 위해 timezone을 저장하되 이벤트 원본은 UTC로 유지한다.

### 9.2 보안 테스트

- 조직 A의 토큰으로 조직 B의 id를 넣은 모든 객체 API가 데이터 없이 404 또는 403을 반환하는지 검증한다.
- 담당자 변경, 예외 승인, 이슈 종결, release 발행에 대해 SoD를 우회할 수 없는지 검증한다.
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
| AI 허용 데이터 | 분류별 masking·전송 금지·보존·모델 제공자 기준 | 보안/법무 |

이 정책값을 소스 코드 enum이나 화면 상수로 고정하지 않는다. 버전이 있는 Policy Set으로 관리하고, 정책 변경도 감사 이벤트에 남긴다.

## 12. 조사 근거와 한계

이번 명세는 라이브 UI 관찰을 제품 범위의 1차 기준으로 두고, 다음 외부 기준을 API 설계 위험 검토에 사용했다.

| 주제 | 설계 반영 | 근거 |
| --- | --- | --- |
| NIST CSF 2.0 | Current/Target Profile, gap/action plan, 참조 자료를 증적 자체로 오인하지 않는 모델 | [NIST CSF 2.0](https://www.nist.gov/cyberframework), [Organizational Profiles QSG](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.1302.ipd.pdf) |
| ISMS-P | 한국 공인 관리체계 맥락의 프레임워크·통제 매핑 분리 | [KISA ISMS-P](https://isms.kisa.or.kr/main/ispims/notice/) |
| 개인정보 보호 | 접근 로그, 암호화, 안전조치, 불필요 정보 파기·분리 요구를 증적 보관·접근 모델에 반영 | [개인정보 보호법](https://www.law.go.kr/법령/개인정보보호법), [시행령](https://www.law.go.kr/법령/개인정보보호법시행령) |
| API 인가 | 객체·기능·속성 수준 인가와 대량 노출 방지 | [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) |
| API 계약 | OpenAPI 3.1.1, OAuth 보안 관행, 이벤트 상호운용 | [OpenAPI 3.1.1](https://spec.openapis.org/oas/v3.1.1.html), [OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700), [CloudEvents](https://cloudevents.io/) |

한계: 라이브 사이트는 동작·문구·정보구조를 확인하기 위한 기준일 뿐 백엔드 데이터 모델이나 권한 규칙의 증거는 아니다. 법령 적용, 보존기간, 위험 수용 결재선, 공급자별 연동 권한은 고객 조직의 법무·보안·감사 책임자가 확정해야 한다.

## 13. 인수인계

- 사람용 설계·업무 규칙: 이 문서
- 기계 판독 API 계약: [gapzero-openapi-v1.yaml](./gapzero-openapi-v1.yaml)
- 구현 우선순위: P0의 테넌트·범위·통제·인스턴스·증적·시험·이슈·예외·감사부터 세로 슬라이스로 제공
- 첫 E2E 시나리오: 프레임워크 변경 → 통제 인스턴스 영향 검토 → 증적 업로드/검토 → 시험 실패 → 시정조치/재시험 → 감사 패키지 생성

