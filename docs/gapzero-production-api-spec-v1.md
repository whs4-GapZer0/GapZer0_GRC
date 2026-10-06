# GapZer0 운영 GRC API 명세서 v1

> 초기 설계: 2026-09-22 · 문서 검수: 2026-10-05 · 계약 버전: v1
> 용도: 사람용 도메인·API 참고. 향후 출시 목표를 포함하며 배포 완료 명세가 아니다.
> 기계 계약: [OpenAPI v1](./gapzero-openapi-v1.yaml)

현행 내부 서비스는 단일 회사·SAML 구성원 전체 조회·업무 담당자 실행 방식이다.
[담당자 권한 정책](saml-assignee-authorization.md)이 초기 역할·독립 승인 설계보다 우선한다.
다중 테넌트·ABAC·SoD·파일 검사·성능 수치 등 출시 목표는 구현·운영 검증 없이 충족됐다고 해석하지 않는다.
기능별 경계는 [문서 안내](README.md), 요청·응답 차이는 OpenAPI를 먼저 확인한다.

## 0. 문서 원칙

이 문서는 현재 라이브 화면의 mock 데이터를 실제 운영 데이터와 워크플로로 대체하기 위한 API 계약이다. 사람이 읽는 정책, 목적, 설명, 수용 기준은 한국어로 작성한다. URL 경로, JSON 속성명, enum 값, operationId는 SDK 생성·통합·버전 호환성을 위해 영문 식별자를 유지한다.

화면에 보이는 숫자, 조직명, 통제 코드, 사용자명은 데모 데이터일 수 있다. 구현 시 이 값을 상수나 초기 시드로 간주하지 않으며, 모든 목록·집계·상세 값은 조직 테넌트의 권한 있는 운영 데이터에서 계산한다.

## 1. 제품 범위와 화면 기준

라이브 UI에서 확인한 기능을 다음 운영 도메인으로 고정한다.

| 화면/기능 | 실제 제품 책임 | 우선순위 |
| --- | --- | --- |
| Common Control 목록 | 자동 동기화된 프레임워크 통제를 Common/Enhancement/Local로 분류하고 ISMS-P·CSF 매핑 필드를 제공 | P0 |
| 인스턴스 목록·상세 | 조직/서비스/시스템 범위별 통제의 증적, 검토, 시험, 개선·예외, 이력을 하나의 운영 체인으로 제공 | P0 |
| 증적 관리 | 수동 파일 업로드, 파일 버전·검토·재사용·악성코드 검사 관리 | P0 |
| 개선·예외 | 검증 실패 경고에서 개선과제 또는 예외를 만들고 재시험과 상태를 관리 | P0 |

## 2. 핵심 도메인 규칙

### 2.1 프레임워크 카탈로그 무결성

- GapZer0 Framework Release는 자동 동기화 작업이 생성·버전 관리·발행하며, 외부 API는 조회만 제공한다. 발행 후에는 원문, 버전, 해시와 Common Control 카탈로그를 변경할 수 없다.
- 각 Common Control은 자동 동기화된 카탈로그 행이며, ISMS-P와 CSF 매핑 값을 해당 통제의 필드로 함께 가진다. Requirement와 Mapping Assertion은 독립 API 리소스로 노출하지 않는다.
- Common/Enhancement/Local 분류, Control Statement, 적용 조건, 담당자, 구현 가이드, 평가 질문과 증적 요구사항은 같은 카탈로그 행에서 관리한다.

### 2.2 공통 통제·통제 항목 관계

Common Control은 공통 목적·최소 요구사항·검증 방법을 가진 재사용 단위다. 통제 항목(Instance Control)은 조직 범위에 Common Control을 적용한 책임 단위다.

Instance Control 상세는 기존의 단순 탭을 아래 목적 중심 체인으로 제공한다.

1. 개요: Common Control 기준, 책임자, 주기와 최신 판정
2. 증적·검토: 요청, 자산, 버전, 연결 대상, 제출과 검토 결론
3. 검증·재시험: 시험 정의, 실행, 실패 근거, 재시험 결과
4. 개선·예외: 이슈, 보완 통제, 위험 사유, 만료일과 검토일
5. 이력: 변경자·시각·이전/이후 값·근거·상관관계를 갖는 불변 감사 이력

#### 2.2.1 조직 범위 관리 화면의 준수율 계약

초기 화면의 `Coverage`라는 통과 비율은 현재 API에서 `compliance`로 구분한다.
Overview의 `coverage`는 별도 증적 준비도이며 [집계 계약](instance-overview-contract-addendum.md)을 따른다.
운영 서버 집계와 현재 FE 대시보드의 목록 조합 방식은 구분한다.

- 분모는 해당 Instance에 자동 생성된 모든 Instance Control 수다.
- 분자는 분모 중 최신 유효 시험 판정이 `passed`인 건수다. 시험이 없는 건은 `untested`, 최신 판정이 실패인 건은 `failed`로 별도 반환한다. 예외는 Pass로 바꾸지 않으며 예외 건수로 별도 표시한다.
- 모든 집계에는 `as_of`, `calculation_version`, numerator, denominator를 포함한다. 따라서 화면은 예시의 `68% (76/112)`를 재현할 수 있고, 계산 기준 변경도 추적할 수 있다.
- 범위 확장 요약은 활성 보안 도메인 전체를 반환한다. 현재 15개 도메인은 0건인 도메인도 생략하지 않으며, 2단 배치는 클라이언트 표현 책임이다.

새 Instance를 만들면 서버는 생성 시점의 published Common Control마다 해당 인스턴스의 통제 항목을 하나씩 만든다. `(instance_id, common_control_id)`는 유일해야 하며, 생성 응답은 모든 초기 통제 항목이 준비된 뒤에만 성공으로 반환한다.

#### 2.2.2 공유 증적과 고정 증적 참조

Evidence Asset은 여러 Instance Control에서 재사용하는 논리 증적이고 Evidence Version은 변경 불가능한 제출본이다. 통제에 연결하는 참조는 두 가지다.

- `rolling` 연결은 Asset에 연결한다. 새 버전이 검토 완료·유효 상태가 되면 모든 연결 통제에서 새 **사용 가능 버전**을 조회한다.
- `snapshot` 연결은 특정 Evidence Version에 연결한다. 이미 완료된 시험이나 검토에 사용된 v4는 v5가 제출·승인되어도 바뀌지 않는다.

Asset은 `latest_version`과 `usable_version`을 분리해 반환한다. 예를 들어 v5가 `pending_review`이고 v4가 `accepted`·유효이면 `latest_version=v5`, `usable_version=v4`다. 내용 사용 가능·accepted 검토·기준 시각 유효기간을 만족해야 한다. 현행 자기 검토 허용과 독립 승인 목표를 혼동하지 않는다.

### 2.3 불변성·동시성

| 대상 | 변경 방식 |
| --- | --- |
| Framework Release, 증적 검토·시험 결과 | append-only |
| Evidence Asset | 파일 본문 교체 금지. 새 Evidence Version 생성 |
| 예외 | 후속 상태 전이 |
| 일반 수정 가능 리소스 | If-Match ETag 조건부 갱신 |
| 모든 쓰기 요청 | Idempotency-Key 필수 |

동일 리소스를 두 사용자가 수정하면 서버는 412 Precondition Failed를 반환하고 최신 ETag, 충돌한 리소스 버전, 재조회 링크를 제공한다.

## 3. 상태 전이

| 리소스 | 허용 상태 |
| --- | --- |
| Framework Release | 자동 동기화 → published → superseded |
| Evidence Version | pending_upload → uploaded → scanning → available → pending_review → accepted 또는 rejected / needs_information; quarantined·rejected scan은 검토 불가 |
| Evidence Request | draft → open → submitted → in_review → accepted 또는 rejected / cancelled. 기한 초과는 상태 전이가 아닌 서버 계산 `due_state=overdue` |
| Verification Result | planned → running → passed 또는 failed 또는 blocked. failed 자체는 개선과제·예외를 자동 생성하지 않음 |
| Improvement Issue | open → in_progress → pending_retest → closed. 재시험 failed는 in_progress로, closed는 passing retest가 있을 때만 가능. closed에서는 어떤 전환도 없음(재오픈 없음) |
| Exception | open → active → expired 또는 closed |

서버는 상태 건너뛰기, 만료된 예외의 재활성화, passing retest 없이 이슈를 종결하는 요청을 409 Conflict로 거부한다.

Issue 종결(`POST /issues/{issueId}/closure`, `closeIssue`) 규칙:

- Issue 담당자만 종결할 수 있다(다른 Issue 실행 API와 같은 담당자 규칙, 아니면 403).
- Issue가 pending_retest이고, 그 Issue의 재시험 중 통과(passed)한 것이 1건 이상 있어야 한다.
- 그 Issue에 연결된 예외 중 진행 중인 것이 없어야 한다. 승인 대기이거나, 승인되었고 아직 만료되지 않은 예외가 진행 중이다. 만료된 예외는 막지 않는다.
- 조건을 못 채우면 409 `ISSUE_NOT_CLOSABLE`이고 `details.blockers`에 이유를 담는다. 같은 판정이 Issue 응답의 `closure_eligibility`로 미리 보인다.
- 종결은 되돌릴 수 없다. 종결된 Issue에는 상태 전환, 재시험, 재시험 증적 업로드, 담당자 변경을 할 수 없고(409), 후속 조치가 필요하면 새 Issue를 만든다.
- Idempotency-Key는 필수, If-Match는 선택이며 record_version이 다르면 412다.

## 4. 공통 HTTP 계약

### 4.1 기본 규칙

- Base path: `/api/v1`. 브라우저는 같은 출처의 API 프록시를 사용하며 예시 도메인은 실제 배포 주소가 아니다.
- 콘텐츠 유형: application/json; charset=utf-8
- 시간: RFC 3339 UTC 문자열
- 식별자: API ID는 12자리 숫자 문자열이다. 화면에 보이는 통제 코드와 조직명은 ID가 아니다.
- 페이지네이션: 엔드포인트별 계약을 따른다. 일반 목록은 `data`와 `page.next_cursor`·`page.limit`를 사용한다. 알림의 `before` 등 별도 규칙과 구분한다.
- 필터: 허용 필드만 서버가 화이트리스트로 처리한다.
- 정렬: 각 목록이 명시한 순서·커서 필드만 사용한다. 모든 API에 임의 `sort`나 `updated_at:desc` 기본값이 있다고 가정하지 않는다.

### 4.2 필수 요청 헤더

| 헤더 | 적용 대상 | 목적 |
| --- | --- | --- |
| Cookie `session` | 내부 사용자 API | IAM Identity Center SAML 로그인 뒤 서버가 발급한 짧은 수명의 HttpOnly 세션 |
| X-Organization-Id | 향후 다중 테넌트 계약 | 현행 단일 회사의 권한 원천이나 공통 필수 헤더가 아님 |
| Idempotency-Key | POST 동작 | 중복 실행 방지 |
| If-Match | 종결 등 상태 변경(`closeIssue`, `transitionIssueStatus`는 선택, 보내면 다를 때 412) | 낙관적 동시성 제어 |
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
      "resource": {"id": "030001000001", "etag": "W/\"17\""}
    }

대표 상태 코드는 400(형식 오류), 401(인증 실패), 403(권한 부족), 404(테넌트 내 미존재), 409(업무 규칙 충돌), 412(ETag 충돌), 422(검증 실패), 429(제한 초과), 503(일시 장애)다.

### 4.4 숫자형 ID 규칙

API ID는 `RR TTTT SSSSSS` 형태의 12자리 숫자 문자열이다. 공백 없이 전송하며, JavaScript에서 큰 수가 바뀌지 않게 JSON에서도 숫자가 아닌 문자열로 보낸다.

| 자리 | 뜻 | 예시 |
| --- | --- | --- |
| `RR` | 리소스 종류 | `03` 인스턴스, `08` 공통 통제, `09` 인스턴스 통제 항목 |
| `TTTT` | 테넌트 번호 | `0001` |
| `SSSSSS` | 같은 종류 안의 순번 | `000001` |

- 인스턴스: `030001000001`
- 공통 통제: `080001000001`
- 인스턴스 통제 항목: `090001000001`

`RR` 값은 API 서버만 발급한다. v1에서 중요한 범주는 `01` 사용자·주체, `03` 인스턴스, `04` 프레임워크, `05` 프레임워크 발행본, `08` 공통 통제, `09` 인스턴스 통제 항목, `11` 증적 자산, `12` 증적 버전, `13` 증적 요청, `14` 증적 링크, `15` 검증 기준, `16` 검증 결과, `18` 이슈, `20` 예외, `21` 재시험, `22` 증적 수집 작업, `23` 증적 요청 제출, `25` 감사 증적 묶음이다. 새 종류는 이 표와 OpenAPI schema를 먼저 갱신한 뒤에만 추가한다.

사람이 읽는 이름과 코드는 별도 필드로 둔다. 예를 들어 `고객 서비스 A`와 `GZ-GOV-001`은 화면 표시와 검색에 쓰고, URL에는 숫자 ID만 사용한다. 화면의 인스턴스 주소는 `/instances/030001000001`, 통제 항목 상세 주소는 `/instance-controls/090001000001`처럼 한 개의 숫자 ID를 사용한다. 단, Common Control은 특정 Framework Release의 불변 카탈로그 행이므로 상세 주소를 `/framework-releases/050001000001/080001000001`처럼 `releaseId`와 `controlId` 두 숫자 ID로 한정한다. `/instances/customer-service-a/controls/gz-gov-001` 같은 표시 이름·코드 기반 주소는 사용하지 않는다.

### 4.5 리소스 관계와 ID 사용 규칙

ID는 부모 값을 물려받지 않는다. 인스턴스, 공통 통제, 인스턴스 통제 항목, 증적 자산과 증적 버전은 각각 자기 12자리 ID를 가진다. 관계는 다음의 별도 필드와 전용 API로만 표현한다.

| 관계 | 서버가 보관하는 연결 | 화면이 쓰는 API |
| --- | --- | --- |
| 공통 통제 → 생성된 통제 항목 | `InstanceControl.common_control_id` | `GET /framework-releases/{releaseId}/{controlId}/instance-controls` |
| 인스턴스 → 통제 항목 | `InstanceControl.instance_id` | `GET /instances/{instanceId}/instance-controls` |
| 통제 항목 → 증적 | `InstanceControlEvidenceLink.instance_control_id` | `GET /instance-controls/{instanceControlId}/evidence-links` |
| 통제 항목 → 증적 요청 | `EvidenceRequest.instance_control_id` | `POST /evidence-requests` 본문의 `instance_control_id` |

- `GET /framework-releases/{releaseId}/{controlId}/instance-controls`는 각 행의 `instance_control_id`, 인스턴스 요약, 담당자, 운영 상태, 최신 판정과 증적 수를 반환한다. Common Control 상세의 “생성된 통제 항목”는 이 응답만 사용한다.
- 상세 화면은 `instance_control_id` 하나로 `GET /instance-controls/{instanceControlId}`를 호출한다. 이 응답은 `common_control_id`, `instance_id`와 읽기 전용 요약을 함께 반환하므로 화면이 이름·코드에서 URL을 조합하지 않는다.
- 새 파일 증적은 `POST /evidence-upload`로 처리한다. 증적 탭은 현재 `instance_control_id`를 본문에 자동으로 넣고, 서버는 업로드한 파일로 Evidence Asset·불변 Version을 만든 뒤 해당 통제 항목에 연결한다. 추가 연결 대상은 `additional_instance_control_ids`, `verification_result_ids`로 함께 보내 중복 파일 제출 없이 재사용한다. 증적 요청 버튼도 `POST /evidence-requests` 본문에 같은 `instance_control_id`를 자동으로 넣는다.
- 서버는 관계 대상의 ID 종류, 소속·접근 범위와 상태를 검증한다. ID 자리나 패턴은 인가 수단이 아니며 검증된 세션·서버 문맥·현재 담당자 검사를 대체하지 않는다. 원시 요청 헤더로 권한을 부여하지 않는다.

### 4.6 증적 링크의 DB 무결성 목표

아래 `tenant_id` 복합 키는 초기 다중 테넌트 설계다. 현재 canonical DB의 물리 이름·제약은 [핵심 데이터 모델](gapzero-grc-rds-table-view-design.md)과 마이그레이션을 따른다. API 명칭과 물리 테이블명이 같다고 가정하지 않는다.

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

- 내부 실험 사용자: AWS IAM Identity Center SAML 2.0 SP-initiated 로그인 뒤,
  서버가 발급한 1시간 HttpOnly·Secure 세션 cookie. IAM User 비밀번호·access key는
  로그인 수단이 아니다.
- 고객용 IdP와 서비스 토큰은 별도 외부 연동 단계에서 API 계약을 확장해 도입한다.
- 파일 업로드 URL: 단일 자산·짧은 만료·콘텐츠 길이/체크섬/콘텐츠 유형 제한이 있는 서명 URL

### 5.2 현행 권한과 확장 목표

현행 인증·실행은 [SAML·담당자 정책](saml-assignee-authorization.md)을 따른다.
회사 구성원은 전체 업무를 조회하고 실행은 저장된 담당자로 검사한다.
legacy 역할·DB GRANT·RLS는 현재 사용자 실행 권한의 원천이 아니며 자기 검토를 허용한다.

아래 역할 표와 ABAC·독립 승인 분리는 **향후 상용화 목표**다. 현재 보안 보장으로 인용하지 않는다.

| 역할 | 핵심 권한 | 금지/제약 |
| --- | --- | --- |
| Platform Admin | 테넌트·SSO 정책 | 일반 검토자 대신 승인 불가 |
| Framework Steward | 자동 release와 카탈로그 동기화 상태 검토 | 자동 생성된 카탈로그를 직접 발행할 수 없음 |
| Control Owner | 통제 항목·증적 요청·개선 관리 | 범위 밖 열람 불가 |
| Evidence Contributor | 지정 요청의 업로드·제출 | 검토·삭제·만료 연장 불가 |
| Reviewer | 증적·시험 검토 | 본인이 제출한 대상 승인 불가 |
| Auditor | 읽기 | 운영 데이터 변경 불가 |

서버는 객체 존재를 숨겨야 할 경우 404를 반환한다. 역할 확인을 클라이언트 UI에만 두지 않는다.

### 5.3 증적 파일·개인정보의 출시 목표

아래 격리·스캔·DLP·조직별 정책은 출시 요구사항이다. 현재 원본 저장·상태·다운로드 계약과 목표의 달성 여부는 별도 검증한다.

- 업로드는 격리 저장소로 시작하고 바이러스·콘텐츠·DLP 검사 완료 전에는 다운로드할 수 없다.
- checksum, MIME, 크기, 원본 파일명, 분류, 보존 정책, 스캔 결과, 접근 이력을 기록한다.
- 전송·저장 암호화와 별도 키 관리, 최소 권한 다운로드 URL, 접근 로그를 적용한다.
- 데이터 분류가 restricted이면 다운로드를 정책에 따라 차단 또는 마스킹한다.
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
| Verification Definition / Result | method, criteria, sample_policy, executor, result | 검증 기준과 실제 결과를 분리 |
| Issue / Retest | severity, root_cause, action, result | 실패에서 종결까지 추적 |
| Exception | risk_rationale, compensating_controls, expiry_at, review_at, residual_risk | 검증 실패를 예외로 처리할 때의 사유와 기한 |

## 7. API 목록

정확한 request/response schema와 enum은 OpenAPI 파일을 표준으로 한다. 아래 표는 제품 관점의 색인이다.

### 7.1 인스턴스

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET/POST | /instances | 인스턴스 목록/생성 |
| GET | /instances/{instanceId} | 인스턴스 상세 |
| GET | /instances/{instanceId}/overview | 인스턴스 상세 상단 요약 |
| GET | /instances/{instanceId}/instance-controls | 해당 인스턴스의 Common Control 등록부; 도메인·최신 판정·검색 필터 지원 |
| GET | /instances/{instanceId}/control-summary | 행 확장용 도메인별 준수율과 Fail 상위 5개 |

`GET /instances`는 `type`, `owner_id`, `q`, `include=instance_summary`를 지원한다. 인스턴스 관리 화면에서는 `instance_summary`를 포함해 생성된 통제 항목 수, 통제 준수율, 미결 이슈 수를 한 번에 읽는다. 행을 펼칠 때만 `control-summary`를 호출한다. 이 응답은 활성 도메인 전체와 최신 Fail 상위 5개를 반환하며, UI가 15개 도메인을 두 열로 배치하는 방식은 API 계약에 고정하지 않는다.

### 7.2 프레임워크·공통 통제

FE의 최신 release 이동·이력·필터와 BE 조회 흐름은 [프레임워크 카탈로그 구현](./gapzero-framework-catalog-implementation.md)에 정리한다.

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET | /frameworks | 자동 관리되는 GapZer0 Framework와 최신 release 목록 |
| GET | /framework-releases/{releaseId} | release 상세와 이 release에 속한 Common Control 목록 |
| GET | /framework-releases/{releaseId}/{controlId} | 해당 release의 Common Control 상세 |
| GET | /framework-releases/{releaseId}/{controlId}/instance-controls | 해당 Common Control에서 생성된 통제 항목 목록 |

`GET /frameworks`는 프레임워크 단위로 페이지를 나눈 `{data, page}`를 반환한다.

현재 DB 조회 구현은 `database/migrations/0001`~`0005`를 기준으로 한다.
카탈로그는 공용이며, 검증된 접근 범위의 인스턴스만 통제 항목 목록과 건수에 포함한다.
Common Control은 요청한 release 소속인지 확인한 뒤 해당 통제의 최신 revision을 조회한다.
발행본 불변성은 발행·동기화 경로에서 보장해야 하며 조회 API가 별도 스냅샷을 생성하지 않는다.
프레임워크와 release의 생성자·수정자·record_version은 `0005`가 추가한 DB 컬럼에서 조회한다. 해당 컬럼이 없는 Common Control에는 임의로 만들지 않는다.
등록되지 않은 원문 URI·발행일·시행일과 미지정 담당자는 `null`이다.

생성된 통제 항목 목록은 `limit`(기본 50, 최대 100), `cursor`, `status`(운영 상태),
`owner_id`(IAM 사용자 문자열 ID)를 지원한다. 커서는 release·통제·필터가 같을 때만 재사용한다.
운영 상태와 최신 판정 선택은 `grc.v_instance_control_register`의 기존 규칙을 사용하며,
진행 중·계획·미실행 판정은 `untested`로 표현한다. 증적 수는 해제되지 않은 링크 수이다.
존재하는 통제에 조회 가능한 인스턴스가 없으면 빈 목록을 반환하고,
release와 통제의 소속 관계가 맞지 않으면 404를 반환한다.
기본 연동은 검증된 SAML 구성원의 `workspace` 및 인스턴스 범위를 구성한다. 현행 담당자 정책과 후속 마이그레이션이 필요하며 초기 `0005`만 적용한 것을 전체 운영 준비로 간주하지 않는다.
각 프레임워크의 `releases`에는 발행된 release와 과거 발행본(`published`, `superseded`, `archived`)의 ID·버전·상태·발행일·적용일을 포함한다.
정렬은 `source_published_at`, `published_at`, `created_at`, ID 순으로 내림차순이며 없는 날짜는 뒤로 보낸다. `latest_release_id`는 이 중 `published` 상태의 최신 ID이며, 없으면 `null`이다.
FE는 이 ID로 release 카탈로그를 조회한다. `limit`은 기본 50, 최대 100이고 다음 페이지에는 응답의 `page.next_cursor`를 그대로 전달한다.

release 목록의 통제 요약에는 FE의 운영 문장 표시를 위한 `statement`를 포함한다.
`releaseId`는 `05`로 시작하는 12자리 숫자 문자열이며, 잘못된 ID·페이지 인자는 400, 조회할 수 없는 발행본은 404를 반환한다.
인증 실패는 401, 접근 권한 부족은 403, DB 또는 인증 연동 미구성·일시 장애는 503이며 오류 형식은 `application/problem+json`이다.

구현 상태: 위 네 API의 HTTP 처리와 PostgreSQL 조회 SQL이 구현되어 있다. 저장소의 실제 마이그레이션과 초기 데이터를 로컬 PostgreSQL에 적용해 통합 테스트한다.
현재 FE의 통제 요약 Sheet는 release 응답의 요약 필드를 사용하며 상세 전용 API·생성 통제 목록 API는 아직 호출하지 않는다. 아래의 상세 화면 연결 규칙은 해당 API를 연결할 때 적용한다.
배포된 RDS의 마이그레이션 적용 상태, 운영 데이터 및 인증 연결은 배포 전에 별도로 확인해야 한다.
기본 DB reader는 등록되어 있다. SAML 로그인 세션이 없으면 401을 반환하며, 로그인 후에도 검증된 카탈로그 접근·인스턴스 권한 컨텍스트가 연결되지 않으면 `503 CATALOG_NOT_CONFIGURED`를 반환한다. 상세 진행 상태와 테스트 방법은 `BE/README.md`를 참조한다.

`GET /framework-releases/{releaseId}`의 `common_controls`는 control_class, 보안 도메인, 담당자, 카탈로그에 내장된 ISMS-P·CSF 매핑, 생성된 통제 항목 수를 포함한다. 이는 해당 release가 소유한 고정 카탈로그 전체이며 전역 `/common-controls` 목록은 제공하지 않는다. 통제 생성·수정 API도 없고, 목록의 행은 `GET /framework-releases/{releaseId}/{controlId}`로만 연다. 상세의 “생성된 통제 항목”은 별도 관계 API가 반환한 실제 통제 항목만 표시하며, 임의로 조직 범위 목록 일부를 잘라 보여주지 않는다. 원본 ID가 없는 현재 화면의 임시 행 식별자는 운영 데이터에서 stable id와 provenance로 대체한다.

### 7.3 통제 항목 상세

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET | /instance-controls/{instanceControlId} | Overview 탭 상세 |
| GET | /instance-controls/{instanceControlId}/evidence-links | 이 통제 항목에 연결된 증적 조회 |
| POST | /evidence-upload | 증적 탭 업로드 버튼; 본문의 `instance_control_id`는 현재 통제 항목으로 자동 완성 |
| POST | /evidence-requests | 증적 탭 요청 생성 버튼; 본문의 `instance_control_id`는 현재 통제 항목으로 자동 완성 |
| GET | /instance-controls/{instanceControlId}/verification | 검증·재시험 탭의 검증 정의·사이클·증적별 시험 결과 |
| GET | /instance-controls/{instanceControlId}/verification-alerts | 개선·예외 탭의 미처리 검증 경고 |
| GET | /instance-controls/{instanceControlId}/timeline | 전 영역을 묶은 감사 타임라인 |

Instance Control 상세의 기본 탭은 Overview다. 인스턴스 상세의 등록부 행에는 Common Control 코드·제목, 도메인, 최신 판정, 최근 시험일, 연결 증적 수, 담당자와 12자리 `instance_control_id`를 함께 반환한다. 화면은 이 값으로 `/instance-controls/{instanceControlId}`로 이동한다. `GET /instance-controls/{instanceControlId}`는 Overview 탭의 운영 정보를 반환한다. 증적 탭의 업로드 버튼은 `POST /evidence-upload` 본문에 현재 `instance_control_id`를 자동으로 넣고 파일을 전송한다. 증적 요청 버튼도 `POST /evidence-requests` 본문에 같은 값을 자동으로 넣는다. 스캔이 통과하면 서버가 Evidence·Version을 만들고 이 Instance Control에 연결한다. 검증·재시험 탭은 `GET /instance-controls/{instanceControlId}/verification` 한 번으로 검증 정의, 현재 사이클, 증적별 판정·재시험 기한을 읽는다. 개선·예외 탭은 `GET /instance-controls/{instanceControlId}/verification-alerts`의 미처리 검증 경고를 표시한다. 카드의 개선과제 등록 버튼은 `POST /issues`, 예외 처리 버튼은 `POST /exceptions`를 호출한다. 두 요청 모두 본문의 `instance_control_id`, `alert_id`를 서버가 검증한 뒤 해당 경고·통제 항목의 기본 정보를 채운다. `GET /instance-controls/{instanceControlId}/timeline`은 Evidence·Test·Issue·Exception 상태 변경을 actor, 발생 시각, 이전/이후 상태, 연결 객체와 함께 반환하므로 History 탭은 별도 이력 저장소를 만들지 않는다.

### 7.4 증적 수명주기

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET | /evidence | 증적 관리 목록 (`source_type` 필터 포함) |
| GET | /evidence/summary | 상단 현황: 확인 대기, 7일 이내 만료, 요청 기한 초과 건수 |
| GET | /evidence/{evidenceId} | 증적 상세. `include=versions,usages`로 버전 이력과 연결 통제를 함께 조회 |
| POST | /evidence-upload | 파일 업로드. `instance_control_id`가 있으면 연결, 없으면 `reviewer_id` 필수 |
| POST | /evidence/{evidenceId}/versions | 새 버전 등록 (덮어쓰기 없음) |
| POST | /evidence-versions/{versionId}/reviews | 증적 확인·반려 (제출 요건 확인. 통제 Pass/Fail 판정 아님) |
| GET | /evidence-versions/{versionId}/download | 권한 확인 후 짧은 수명의 presigned 다운로드 URL |
| POST | /instance-controls/{instanceControlId}/evidence-links | 기존 증적 연결 (파일 재업로드 없음) |
| POST | /evidence-links/{linkId}/unlink | 연결 해제 (행 삭제 없이 `unlinked_at` 기록) |
| GET/POST | /evidence-requests | 증적 요청 목록/생성 (`target_period_*` 포함) |
| POST | /evidence-requests/{requestId}/submissions | 요청에 제출·재제출 (새 파일 또는 기존 증적) |
| GET/POST | /evidence/{evidenceId}/collection-jobs | 수집 작업 이력(최근 상태) / 지금 수집 (비동기 작업) |
| GET | /collection-jobs/{jobId} | 수집 작업 상태·실패 사유 |
| POST | /audit-packages | 감사 증적 묶음 미리보기(draft) 생성, 선정 버전 고정 |
| GET | /audit-packages/{packageId} | 감사 묶음 조회 |
| POST | /audit-packages/{packageId}/exports | ZIP(files/, manifest.csv, missing.csv, bundle.json) 생성 후 presigned URL |

증적 관리 목록은 권한 있는 인스턴스만 조회하며 `instance_id`, `review_status`, `validity_status`, `q`를 필터로 지원한다. 각 행에는 증적명, 최신 버전, 최신 검토 상태, 유효기한, 사용처 수, 제출자와 마지막 상태·실패 사유를 반환한다. "확인 대기", "7일 이내 만료", "요청 기한 초과"는 각각 바로 적용 가능한 목록 필터 또는 `GET /evidence-requests?due_state=overdue` 링크를 반환한다. 기한 초과 항목은 요청별 요약으로 반환하고, 선택 시 `instance_control_id`를 통해 해당 통제의 Evidence 탭으로 이동한다. 통제 상세의 Evidence 탭은 하위 `evidence-links`만 조회하고, 업로드·요청 버튼은 각각 전역 `POST /evidence-upload`, `POST /evidence-requests`를 현재 `instance_control_id`와 함께 호출한다.

수동 PDF/JSON/DOCX/XLSX/ZIP 업로드는 같은 EvidenceAsset 모델로 수렴한다. 새 버전은 기존 파일을 덮어쓰지 않고 다음 `version_no`로 생성한다. rolling 연결이 세 개인 Asset에 새 버전을 등록하면 세 통제에서 해당 최신 버전을 볼 수 있지만, usable 버전은 accepted·내용 사용 가능·유효기간 조건을 만족해야 바뀐다. 허용 파일 형식과 실제 검사 상태는 현재 업로드 구현을 따른다. ZIP·악성코드 검사 등 출시 목표의 구현 여부를 별도 확인하고 미완료를 완료 상태로 표시하지 않는다.

#### 7.4.1 증적 확인·재사용·감사 묶음 규칙

- **파일 저장:** EC2의 API 서버가 파일을 받아 크기·확장자·실제 형식을 검사하고 SHA-256을 계산한 뒤 비공개 S3 버킷에 저장한다. RDS에는 객체 키(`storage_reference`), 해시, 크기, 상태 같은 메타데이터만 기록한다. S3 저장이 실패하면 DB에 아무것도 쓰지 않고, DB 트랜잭션이 실패하면 방금 저장한 객체를 삭제한다.
- **증적 확인과 준수 판정 분리:** `POST /evidence-versions/{versionId}/reviews`는 요청한 대상·기간·필수 항목·서명 충족 여부만 판단한다(accepted/rejected). 통제 준수 여부(passed/failed)는 검증·재시험 API가 판단한다. 현재 지정 검토자가 실행하며 자기 제출 검토도 허용한다. 반려 사유·중복 검토 제약은 해당 API의 현행 계약을 따른다.
- **요청 상태:** `display_state`(not_submitted/submitted/completed/rejected)는 현재 제출 버전의 확인 상태로 서버가 계산한다. 기한 초과는 not_submitted 또는 rejected이면서 `due_at`이 지난 경우다. 완료된 요청은 제출 버전이 나중에 만료돼도 완료를 유지한다.
- **링크 증적:** URL만 등록한 버전은 `storage_state=not_stored`(원본 미보관)이며 다운로드·감사 ZIP 파일에서 제외하고 `missing.csv`에 링크와 사유를 남긴다.
- **감사 묶음 선정:** 기준 시점에 적용된 통제 → 그 시점에 활성이던 연결 → 그 시점까지 확인 완료·유효·원본 보관된 버전 중 최고 버전. 기준 시점 이후 확인된 버전은 제외한다. 선정 결과는 `audit_package_*`에 고정하고 내보내기는 이 결과만 사용한다.
- **자동 수집:** 원본 저장까지 끝난 경우에만 버전을 만들고 최초 상태는 pending_review다. 권한 부족(`permission_denied`)을 설정 없음(`not_configured`)으로 보고하지 않는다.

### 7.5 시험, 이슈, 개선, 예외

| 메서드 | 경로 | 용도 |
| --- | --- | --- |
| GET/POST | /issues | 개선과제 목록/등록 |
| GET | /issues/{issueId} | 개선과제 상세 |
| POST | /issues/{issueId}/retests | 수동 재시험 결과 기록(수집기가 없는 통제, 하이브리드의 수동 절반) |
| GET | /issues/{issueId}/retest-context | 단일 템플릿·사용 가능 증적·권한 |
| GET | /issues/{issueId}/retests | 완료된 재시험 결과 이력 |
| GET/POST | /issues/{issueId}/automated-retests | 워커 처리 자동 요청 조회/생성(화면은 더 이상 생성하지 않음) |
| POST | /issues/{issueId}/verification-retests | 이미 재시험 대기인 과제에서 기존 검증을 다시 실행해 재시험으로 기록 |
| POST | /issues/{issueId}/status-transitions | open → in_progress → pending_retest. pending_retest 전환 시 수집기가 있는 통제는 기존 검증을 다시 실행해 재시험으로 기록 |
| POST | /issues/{issueId}/closure | 개선과제 종결(통과한 재시험 필요, 재오픈 없음) |
| GET/POST | /exceptions | 예외 관리 전역 목록/등록 |

단일 템플릿·수동/자동/hybrid·증적 고정·완료/대기의 구분은 [재시험 계약](retest-contract.md)을 따른다. 통과 결과는 과제를 자동 종결하지 않는다.

전역 개선과제 화면은 `GET /issues`, 전역 예외 관리 화면은 `GET /exceptions`를 사용한다. Instance Control 상세의 개선·예외 탭은 아직 생성되지 않은 개선과제·예외가 아니라 `GET /instance-controls/{instanceControlId}/verification-alerts`의 미처리 검증 경고를 표시한다. 경고를 처리해 만들어진 개선과제나 예외는 각 전역 화면에서 담당자·기한·상태·연결 Instance Control 요약과 함께 관리한다.

증적 검증 또는 시험 결과가 `failed`가 되어도 서버는 Issue를 자동 생성하지 않는다. 사용자가 경고 카드에서 **개선과제 등록**을 누르면 `POST /issues`에 `instance_control_id`, `alert_id`를 보낸다. 서버는 두 값의 소속과 미처리 상태를 검증하고, 경고의 제목·실패 근거와 통제 항목의 담당자를 자동으로 채워 Issue를 만든 뒤 해당 alert을 처리 완료로 표시한다. 필요할 때만 `severity`, `title`, `description`, `owner_id`, `due_at`을 본문으로 덮어쓴다.

**예외 처리**는 `POST /exceptions`에 같은 `instance_control_id`, `alert_id`와 예외 사유·보완 통제·만료일을 보낸다. 서버가 연결 Issue와 Exception을 원자적으로 만든다. 동일 alert을 두 번 처리하거나 다른 Instance Control의 alert을 넣으면 `409`으로 거절한다.

## 8. 필수 업무 흐름

### 8.1 프레임워크부터 인스턴스까지

1. 자동 동기화 작업이 GapZer0 Framework release를 생성·버전 관리·발행하고, 고정된 Common Control 카탈로그와 각 행의 ISMS-P·CSF 매핑을 반영한다.
2. 새 Instance를 생성하면 서버가 현재 release의 Common Control마다 Instance Control을 자동으로 만든다.
3. 인스턴스 등록부는 생성된 Instance Control을 반환하고, 감사 타임라인은 release → common control → instance control의 연결을 보존한다.

### 8.2 증적 업로드와 검토

1. Contributor가 Instance Control 증적 탭 또는 전역 `/evidence` 화면에서 `POST /evidence-upload`로 파일을 전송한다. 상세 탭은 현재 `instance_control_id`를 본문에 자동으로 넣는다.
2. 서버가 체크섬·크기·MIME를 확정하고 scanning 상태로 바꾼다.
3. 스캔 통과 후에만 Evidence Version을 해당 Instance Control에 연결할 수 있다.
4. 같은 증적은 `additional_instance_control_ids`, `verification_result_ids`로 필요한 다른 통제·검증에 재사용할 수 있다.

### 8.3 실패, 개선, 재시험, 예외

1. 증적 검증 또는 시험 결과가 실패하면 원본 결과와 Instance Control 아래의 검증 경고만 기록한다. 서버는 Issue를 자동 생성하지 않는다.
2. 사용자가 개선과제 등록을 선택하면 `POST /issues`가 alert·Instance Control을 검증해 Issue를 만든다.
3. 사용자가 예외 처리를 선택하면 `POST /exceptions`가 같은 alert에서 연결 Issue와 Exception을 함께 만든다.
4. 개선과제 화면의 **재시험 요청**은 `POST /issues/{issueId}/status-transitions`(`to_status: pending_retest`)를 호출한다. 통제에 실시간 수집기가 있으면 같은 요청이 그 통제의 기존 검증을 한 번 더 실행해 판정을 재시험으로 기록한다(통과: 재시험 대기 유지·종결 가능, 실패·판정 불가: 조치 진행 복귀). 수집기가 없는 통제는 재시험 대기로만 넘어가고 `POST /issues/{issueId}/retests`로 결과를 직접 기록한다.

## 9. 비기능·보안 출시 목표

### 9.1 성능과 신뢰성

- 일반 목록·상세 GET의 p95 목표는 800ms 이하, 집계 API는 2초 이하로 측정한다.
- 파일 스캔은 비동기로 처리하며 재시도 정책과 실패 상태를 기록한다.
- Idempotency Key는 최소 24시간 보존한다.
- 사용자 시간대 표시를 위해 timezone을 저장하되 이벤트 원본은 UTC로 유지한다.

### 9.2 보안 테스트

- 조직 A의 토큰으로 조직 B의 id를 넣은 모든 객체 API가 데이터 없이 404 또는 403을 반환하는지 검증한다.
- 인스턴스 생성, 증적 업로드, 이슈·예외 등록, 재시험과 자동 release 발행의 무결성에 대해 권한·상태 검증을 우회할 수 없는지 검증한다.
- BOLA/IDOR, 기능 수준 인가, 속성 수준 인가, 과도한 데이터 노출, 페이지네이션 우회, mass assignment를 자동 테스트한다.
- 업로드 파일의 확장자 위장, polyglot, ZIP bomb, 악성코드, 초과 크기, 체크섬 불일치, 스캔 미완료 접근을 테스트한다.
- ETag 없는 변경, 오래된 ETag 변경, 같은 Idempotency-Key 재시도, 다른 payload의 키 재사용을 테스트한다.
- 이력 이벤트를 변경·삭제할 수 없고 다운로드·권한 거부도 기록되는지 검증한다.

## 10. 상용화 준비 확인표

| 항목 | 완료 조건 |
| --- | --- |
| 테넌트 격리 | 모든 repository/query에 organization_id 강제, 인가 테스트 통과 |
| 식별자·원본 추적 | 화면 표시 코드와 내부 id 분리, source/provenance 보존 |
| 상태 전이 | 서버 상태 머신·권한·SoD·ETag·이력 이벤트 적용 |
| 증적 저장소 | 직접 업로드, 외부 참조, 버전, 격리, 스캔, 보존, 재사용 링크 구현 |
| 이력 | 모든 쓰기·검토·다운로드가 변경 이력으로 추적 |
| 파일 처리 | 업로드·스캔 상태와 실패 사유를 가시화 |
| 계약 검증 | OpenAPI lint, 요청/응답 contract test, 권한·동시성·상태 전이 E2E 통과 |

## 11. 상용화 전에 결정할 운영 정책

| 결정 항목 | 기본 제안 | 책임 주체 |
| --- | --- | --- |
| 테넌트·인스턴스 모델 | organization + 계층형 instance, 상속은 명시적 허용 목록만 | 제품/보안 |
| 증적 보존기간 | 분류·규정·법적 보류가 결합된 Policy Set | 법무/보안 |
| 위험 등급·SLA | Critical/High/Medium/Low별 기한과 에스컬레이션 | GRC 책임자 |
| 예외 처리 기준 | 위험 사유·보완 통제·만료일·검토일의 최소 입력 기준 | 보안/리스크 |
| 통제 준수율 | 자동 생성된 모든 통제를 분모, 최신 유효 시험 passed만 분자; 예외는 Pass로 계산하지 않음 | GRC/감사 |

이 정책값을 소스 코드 enum이나 화면 상수로 고정하지 않는다. 버전이 있는 Policy Set으로 관리하고, 정책 변경도 이력에 남긴다.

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

한계: 라이브 사이트는 동작·문구·정보구조를 확인하기 위한 기준일 뿐 백엔드 데이터 모델이나 권한 규칙의 증거는 아니다. 법령 적용, 보존기간과 위험 수용 기준은 고객 조직의 법무·보안·감사 책임자가 확정해야 한다.

## 13. 인수인계

- 사람용 설계·업무 규칙: 이 문서
- 기계 판독 API 계약: [gapzero-openapi-v1.yaml](./gapzero-openapi-v1.yaml)
- 구현 우선순위: P0의 테넌트·인스턴스·공통 통제·인스턴스 통제 항목·증적·검증·이슈·예외부터 세로 슬라이스로 제공
- 첫 E2E 시나리오: 자동 프레임워크 release 반영 → Instance 생성 → 증적 업로드/검토 → 검증 실패 → 개선과제 또는 예외 등록 → 재시험
