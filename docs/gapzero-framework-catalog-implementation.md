# GapZer0 프레임워크 카탈로그 조회 구현

프레임워크 항목 기능은 발행된 Framework Release와 그 release에 속한 Common Control을 조회한다. FE는 서버가 지정한 최신 발행본으로 이동하고, 사용자가 release 이력을 선택하면 해당 버전의 카탈로그를 표시한다. 조회 API는 카탈로그의 생성·수정·발행을 수행하지 않는다.

API 계약은 [운영 GRC API 명세 7.2](./gapzero-production-api-spec-v1.md#72-프레임워크공통-통제)와 [OpenAPI](./gapzero-openapi-v1.yaml), 실행·DB 설정은 [BE 안내](../BE/README.md)를 따른다.

## 1. 화면 경로와 탐색

| FE 경로·화면 | 동작 |
| --- | --- |
| `/controls` | `GET /api/v1/frameworks`로 조회한 서버의 `latest_release_id`를 사용해 최신 release 화면으로 이동 |
| `/framework-releases/{releaseId}` | 해당 release의 메타데이터·분류·통제 목록 조회 |
| 추적성 보기 | 프레임워크별 release 버전·상태·발행일·시행일 및 최신/현재 표시. 선택한 release의 카탈로그로 이동 |
| 통제 상세 Sheet | 목록 요약을 즉시 표시하고 상세 API로 통제 목적·적용 조건·운영·평가 기준·매핑 보완 설명 조회 |

프레임워크 선택은 `framework_key`가 `gapzero` 또는 `gapzero-framework`인 후보가 하나면 이를 우선하며, 전체 후보가 하나인 경우에도 자동 선택한다. 여러 후보가 모호하면 선택 화면을 제공한다. 최신 ID가 없거나 발행본 목록과 일치하지 않으면 버전 문자열이나 배열 순서로 대체 추정하지 않는다.

최신 release로 이동할 때 기존 `/controls` 쿼리의 `class`, `mapping`, `control`만 보존한다. release 이력에서 다른 버전을 선택할 때는 이 필터를 초기화한다. 추적성 보기는 대화상자를 열 때 목록을 조회한다.

## 2. 카탈로그 목록과 통제 요약

분류 필터는 Common·Enhancement·Local, 도메인 필터는 응답에 있는 도메인, 매핑 필터는 ISMS-P·CSF·양쪽 연결을 제공한다. 검색은 통제 코드·명칭·담당 역할과 매핑 식별자를 대상으로 한다. 건수와 목록은 선택한 release 응답에서 계산하며 정적 v0.1 카탈로그로 대체하지 않는다.

상단 분류 카드에는 건수와 함께 의미를 표시하며, 카드를 선택하면 해당 분류로 목록을 좁힌다.

| 분류 | 화면 설명 |
| --- | --- |
| Common · 공통 통제 | ISMS-P와 NIST CSF의 요구사항이 충분히 겹치는 영역을 다루는 공통 통제 |
| Enhancement · 보완 통제 | ISMS-P만으로 충분히 다루기 어려운 CSF 요구사항을 보완하는 통제. 관련 ISMS-P 항목이 연결될 수도 있음 |
| Local · 국내 기준 통제 | CSF에 직접 매핑되지 않지만 국내 기준에서 유지하는 통제 |

분류는 중요도나 적용 면제를 뜻하지 않는다. 적용 여부는 조직의 범위와 통제의 적용 조건으로 판단한다. 화면의 건수는 API 응답에서 계산하므로 초기 v0.1의 Common 76개·Enhancement 30개·Local 15개를 고정 표시하지 않는다.

매핑 필터는 기본적으로 접힌 `상세 필터`에서 제공한다. `mapping=isms`, `mapping=csf`, `mapping=both` 링크로 진입하면 상세 필터를 펼쳐 적용된 조건을 보여 준다. 사용자가 접어도 조건은 유지되고 선택된 매핑을 배지로 표시한다. 초기화하면 분류·도메인·검색·매핑을 해제하고 상세 필터를 접는다. 매핑은 연결된 기준 식별자의 존재 여부이며, 분류나 기준 충족 판정을 대신하지 않는다.

표의 Control ID·통제명·운영 문장은 긴 문자열을 줄바꿈하고, 필터·검색 영역은 컨테이너 너비에 따라 재배치한다. 표는 독립 가로 스크롤을 사용한다. 처리 경로가 없는 목업 `변경 제안` 버튼은 제공하지 않는다.

통제를 선택하면 목록 응답의 요약으로 Sheet를 열고 `GET /api/v1/framework-releases/{releaseId}/{controlId}`를 조회한다. 표시용 코드 대신 현재 release와 Common Control의 숫자 ID를 사용하며, 응답의 두 ID가 요청과 일치하는지 검사한다. 패널을 닫거나 선택 통제가 바뀌면 이전 요청을 취소하고 이전 상세 내용을 표시하지 않는다.

상세 패널은 v0.1의 16개 속성을 표시한다. 통제 ID·명칭·분류·도메인·목적·요구사항·적용 조건·담당 역할·협업 역할·ISMS-P/CSF 매핑을 확인할 수 있다. 운영·평가 기준은 `Implementation Guide`, `Assessment Questions`, `Evidence` 세 항목을 기본적으로 펼쳐 제공하고 각각 접을 수 있다. `ISMS-P Limitation`, `CSF Coverage`는 별도의 매핑 보완 설명에서 펼쳐 확인한다. 원문의 줄바꿈과 전체 문장을 유지하며, 상세 API에 없는 선택 항목이나 빈 문자열은 `미등록`으로 표시한다. 정적 목업 카탈로그로 내용을 대체하지 않는다.

상세 조회 로딩·오류 상태는 목록 요약과 구분한다. 오류 시 요약만 표시된 상태임을 안내하고 재시도를 제공하며, 인증 오류에는 기존 로그인 경로를 제공한다. 생성 통제 수는 상세 응답의 값이 있으면 사용하고 없으면 목록 응답 값을 유지한다. 생성된 instance control **목록** API는 아직 이 패널에 연결하지 않는다. `/control-items/{itemId}`는 운영 통제 인스턴스 상세 경로이며 Framework Release의 Common Control 상세 API와 다른 리소스다.

## 3. 조회 API

아래 경로는 `/api/v1` 접두사를 사용한다.

| 메서드·경로 | 반환 내용 | 페이지·필터 |
| --- | --- | --- |
| `GET /frameworks` | framework별 release 이력과 nullable `latest_release_id` | framework 단위 `limit`, `cursor` |
| `GET /framework-releases/{releaseId}` | release 메타데이터, Common Control 목록·운영 문장·매핑·접근 가능한 생성 통제 수 | release 전체 카탈로그 |
| `GET /framework-releases/{releaseId}/{controlId}` | 요청 release에 속한 Common Control의 상세 기준 | release·control 소속 관계 확인 |
| `GET /framework-releases/{releaseId}/{controlId}/instance-controls` | 접근 가능한 생성 통제의 인스턴스·담당자·운영 상태·최신 판정·활성 증적 링크 수 | `limit`, `cursor`, `status`, `owner_id` |

목록의 `limit`은 기본 50, 최대 100이다. `page.next_cursor`가 있으면 같은 조건으로 다음 페이지를 요청한다. 관계 목록 커서는 release·통제·필터에 묶이며, 페이지마다 접근 권한을 다시 확인한다. `owner_id`는 IAM 사용자 문자열 ID의 정확한 값이고 `status`는 시험 판정이 아닌 운영 상태 필터다.

release ID는 `05`, Common Control ID는 `08`로 시작하는 12자리 숫자 문자열이다. 표시용 `control_key`는 URL의 ID를 대신하지 않는다. 존재하는 통제에 접근 가능한 인스턴스가 없으면 `200`과 빈 목록을 반환하며, release와 통제의 소속 관계가 맞지 않으면 `404`를 반환한다.

## 4. DB 조회와 권한

조회 reader는 저장소의 `database/migrations/0001`~`0005` 스키마를 사용한다. v0.1 초기 카탈로그는 [0004 seed](../database/migrations/0004_seed_gapzero_framework_v0_1.sql)에 있다. Common Control의 release 소속을 먼저 확인하고 해당 통제의 최신 revision에서 기준·매핑을 읽는다. 다른 release의 통제나 revision으로 대체하지 않는다.

release 이력에는 `published`, `superseded`, `archived`만 포함한다. 이력은 `source_published_at`, `published_at`, `created_at`, ID 내림차순이며 없는 날짜는 뒤로 보낸다. `latest_release_id`는 이 중 `published` 상태의 최신 ID이며 없으면 `null`이다.

카탈로그 자체는 공용이고 생성 통제의 목록·건수는 서버가 구성한 `CatalogAccess`의 인스턴스 범위를 사용한다. 현재 SAML 구성원은 회사 전체 업무를 조회하며 legacy DB 역할로 실행을 허용하지 않는다. [현행 담당자 정책](saml-assignee-authorization.md)을 따른다. 기본 접근 컨텍스트는 `workspace`이며 원시 요청 헤더로 권한을 부여하지 않는다.

SQL은 매개변수화하고 읽기 전용 repeatable-read 트랜잭션 및 10초 statement timeout을 사용한다. 운영 상태·최신 시험 판정은 `grc.v_instance_control_register` 규칙을 따르며 진행 중·미실행 판정은 `untested`로 표현한다. `evidence_link_count`는 해제되지 않은 링크 수이고 유효 증적 확보율이 아니다.

등록되지 않은 원문 URI·발행일·시행일·담당자는 `null`로 유지한다. 프레임워크·release의 감사 필드는 실제 DB 컬럼에서 읽으며 Common Control에 없는 메타데이터를 임의로 만들지 않는다. 명시적 SQLite 데모 모드에서는 framework·release 목록만 지원하고 PostgreSQL 전용 상세·관계 API는 `503`을 반환한다.

## 5. FE 데이터 검증과 오류 처리

FE API 서비스는 같은 출처의 세션 쿠키와 `no-store` 요청을 사용하고 응답을 Zod 스키마로 검증한다. framework 목록은 모든 페이지를 조회해 ID로 중복 제거하며 반복 커서가 나오면 오류로 처리한다. release 조회에서는 요청 ID와 응답 ID, 통제 건수와 배열 길이, 통제 ID 중복 여부를 확인한다.

| 상황 | 처리 |
| --- | --- |
| 로딩·빈 목록·최신 발행본 없음 | 각각 안내. 발행본이 없으면 이력 조회 제공 |
| `400` | 잘못된 ID·페이지·필터 요청 거부 |
| `401` | 로그인 안내. FE에서 현재 경로를 `return_to`로 전달 |
| `403` | 조회 권한 부족 안내 |
| `404` | 조회할 수 없는 release 또는 잘못된 release·control 관계 안내 |
| `503` | DB·접근 컨텍스트 미구성 또는 일시 장애 안내 |
| 응답 형식·ID·건수 불일치 | FE에서 응답 오류로 처리 |

BE 오류는 `application/problem+json`, 조회 응답은 `private, no-store` 캐시 정책을 사용한다. FE는 오류 시 목업으로 대체하지 않고 재시도를 제공한다. 로컬에서도 같은 출처의 `/api` 프록시와 BE 세션·DB 설정이 필요하다.

## 6. 구현 파일

| 책임 | 파일 |
| --- | --- |
| FE 진입·release 페이지 | [controls/page.tsx](../FE/app/controls/page.tsx), [framework-release-page.tsx](../FE/components/framework-release-page.tsx) |
| 최신 release·이력 탐색 | [framework-navigation.tsx](../FE/components/framework-navigation.tsx) |
| 카탈로그 필터·표·요약 | [common-control-list-page.tsx](../FE/components/common-control-list-page.tsx) |
| 통제 상세 조회·운영 및 평가 기준 | [common-control-detail.tsx](../FE/components/common-control-detail.tsx) |
| FE 요청·응답 검증 | [api-framework-service.ts](../FE/lib/api-framework-service.ts) |
| HTTP·접근 컨텍스트·페이지 처리 | [framework_api.py](../BE/framework_api.py) |
| PostgreSQL 조회 | [framework_repository.py](../BE/framework_repository.py) |

## 7. 검증과 화면 연결 경계

FE 디렉터리에서 `npm run test:framework`를 실행한다. [탐색 테스트](../FE/tests/framework-navigation.test.mjs)는 서버 최신 ID 선택, 기존 링크 필터, 전체 페이지 조회, 반복 커서, 빈 응답, HTTP 오류와 잘못된 응답을 확인한다. 상세 조회는 원문 필드 유지, 세션·취소 신호, release/control ID 불일치, 잘못된 필드와 선택 항목 미등록을 검증한다.

BE 검증은 [API 테스트](../BE/tests/test_framework_api.py)와 [DB reader 테스트](../BE/tests/test_framework_repository.py)를 사용한다. 로컬 PostgreSQL 테스트 DB 설정과 실행 방법은 [BE 안내](../BE/README.md#schema-compatibility-and-integration-tests)에 있다. PostgreSQL 통합 테스트는 DSN을 설정하지 않으면 건너뛰므로 HTTP 테스트만 통과한 결과와 구분한다.

상세 기준 조회 API는 FE에 연결되어 있다. 생성 통제 목록을 표시하려면 이미 구현된 관계 API의 응답을 별도로 연결해야 한다. 운영 배포에서는 마이그레이션 적용, RDS 연결, SAML 세션과 DB 권한 범위를 확인한다. 자동 release 동기화, 버전 간 비교, 검색·알림·AI 구현은 이 조회 기능과 별도 기능이다.
