# 실제 보안 수집기와 Test & Review 연동 계약

> 이 문서는 기존 OpenAPI와 설계 문서를 대체하지 않는다. Secure configuration,
> System and network security, Identity and access management, Application security의
> 실제 연동을 위한 추가 계약이다.

## 1. 목적과 범위

이전 FE 데모의 고정 행은 운영 결과가 아니다. 이 보강의 대상 화면은 Instance
Control 상세의 **검증·재시험** 탭이며, 사용자는 각 행에서 실제 수집원, 수집
시각, 원본 참조, 판정과 실패 사유를 함께 확인할 수 있어야 한다.

| 통제 영역 | 우선 실제 수집원 | 최초 판정 범위 |
| --- | --- | --- |
| Secure configuration (`SCF-*`) | AWS S3/KMS, Wazuh API | S3 공개 차단·기본 암호화, Wazuh agent/수집 상태 |
| System and network security (`SNS-*`) | AWS VPC/SG/NACL/Route/Flow Log + NetBox | 승인된 네트워크 기준선과 실제 구성 대조 |
| Identity and access management (`IAM-*`) | AWS IAM Credential Report, Microsoft Graph | AWS IAM MFA, Entra 사용자·애플리케이션 설정 |
| Application security (`APP-*`) | GitHub REST API·Actions evidence bundle | 기본 브랜치 보호, 동일 SHA의 Trivy·Semgrep·SBOM |

Prowler는 독립된 원본 결과물(JSON/CSV)을 생성하는 스캐너다. 실행 결과가 이미
배치되면 해당 원본을 수집해 통제 결과로 보관한다. 반면 위 AWS SDK 조회는
Prowler가 아직 설치되지 않은 환경에서도 동일한 실제 AWS 설정을 읽는 보완
경로다. Prowler 또는 Wazuh가 구성되지 않았다고 통과로 바꾸지 않는다. 단, Wazuh가 연결되어
있고 SCF-C-02의 승인 기준선·관리 대상 agent가 빠진 경우는 **수집 불가**가 아니라
검증 가능한 통제 결함이므로 `개선 필요`로 표시한다. 인증·권한·TLS·네트워크 때문에
원본을 읽지 못한 경우에만 `평가 불가`와 구성 방법을 표시한다.

SNS-C-01의 실제 판정·TLS·승인 포트 경계는 [NetBox 기준선 계약](netbox-network-baseline-contract.md)을 따른다.
이 문서의 등록 기능·설정 예시는 운영 배포 완료나 외부 계정 승인을 뜻하지 않는다.

## 2. 자격증명 원칙

자격증명, JWT, 개인 액세스 토큰 및 Microsoft client secret은 Git 저장소,
PostgreSQL, 증적 메타데이터, 브라우저 응답에 저장하지 않는다. 프로덕션 API는
AWS 기본 자격증명 체인(EC2 instance profile 또는 ECS task role)을 우선 사용한다.
AWS 이외의 비밀은 Secrets Manager에서 주입된 환경 변수로만 읽는다.

| 통합 | 런타임 설정 | 발급 방식 | 최소한의 범위 |
| --- | --- | --- | --- |
| AWS | `AWS_REGION`, 인스턴스 역할, 선택 `AWS_TARGET_ROLE_ARN` | 장기 Access Key 대신 instance role, 대상 계정은 STS AssumeRole | 대상 역할에는 읽기 API만 부여하고 GapZer0 시크릿은 원래 런타임 역할만 읽음 |
| Wazuh API (SCF-C-02) | `WAZUH_API_URL`, `WAZUH_API_USERNAME`, `WAZUH_API_PASSWORD`, 선택 `WAZUH_CA_BUNDLE` | Wazuh의 읽기 전용 서비스 계정 | JWT는 요청마다 획득하고 보관하지 않음 |
| Wazuh Indexer (IEM-C-06/C-07) | `WAZUH_INDEXER_URL`, `WAZUH_INDEXER_USERNAME`, `WAZUH_INDEXER_PASSWORD`, 선택 `WAZUH_INDEXER_CA_BUNDLE` | `wazuh-alerts-*` 읽기 전용 계정 | Indexer credential은 서버에만 두고 TLS를 검증함 |
| Microsoft Graph | `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET` | Entra 앱 등록의 client-credentials | IAM-C-02는 `AuditLog.Read.All`, `Policy.Read.All`, `UserAuthenticationMethod.Read.All`, `RoleManagement.Read.Directory` application permission과 tenant admin consent |
| GitHub | `GITHUB_OWNER`, `GITHUB_REPOSITORY`, `GITHUB_TOKEN` | 선택 저장소만 설치한 GitHub App 또는 만료일이 있는 fine-grained PAT | Metadata·Contents·Pull requests·Administration·Actions·Code/Secret/Dependabot alerts 및 조직 Members 읽기 |

배포 환경에서는 위 값을 컨테이너 환경변수로 직접 전달하지 않는다. EC2 런타임은
`SECURITY_CONNECTOR_SECRET_ID=gapzero/security-connectors`와
`WAZUH_CONNECTOR_SECRET_ID=gapzero/wazuh-connector`만 받고, 해당 AWS Secrets Manager
JSON 시크릿에서 필요한 키를 요청 시 읽는다. Wazuh 전용 시크릿에는 `WAZUH_*` 키만
병합되며 런타임 역할은 두 시크릿에 대한 `secretsmanager:GetSecretValue`만 부여한다.
대상 AWS가 분리됐거나 논리적
분리 역할을 사용하는 경우에는 `AWS_TARGET_ROLE_ARN`과 선택
`AWS_TARGET_ROLE_EXTERNAL_ID`를 같은 JSON에 두며, 이 값으로 단기 STS 세션을 만든다.
대상 역할에는 이 시크릿을 읽는 권한을 주지 않는다.
이 시크릿은 CloudFormation이 생성·초기화하지 않는 독립 운영 시크릿이며, 배포로
기존 제공자 자격증명이 덮어써지는 것을 막는다.

### IAM-C-02 Microsoft Graph 수집 설정

`gapzero/security-connectors`의 JSON에 아래 세 키를 추가한다. 로컬 개발에서는
동일한 이름을 `BE/.env`에만 둔다. 값은 API 응답·로그·증적에 저장하지 않는다.

```json
{
  "ENTRA_TENANT_ID": "<tenant-id>",
  "ENTRA_CLIENT_ID": "<app-client-id>",
  "ENTRA_CLIENT_SECRET": "<client-secret>"
}
```

앱 등록에는 **application** 권한 `AuditLog.Read.All`, `Policy.Read.All`,
`UserAuthenticationMethod.Read.All`, `RoleManagement.Read.Directory`를 추가하고 각 권한에
tenant admin consent를 부여한다. `AuditLog.Read.All`은 관리자 MFA 등록 보고서,
`Policy.Read.All`은 Conditional Access 정책과 보안 기본값, 나머지 두 권한은 Entra ID
Free 테넌트용 대체 경로(관리자 역할 구성원과 인증 방법)를 읽는 데 필요하다.

Entra ID Free 테넌트에서 Graph는 P1/P2 전용 보고서(`userRegistrationDetails`,
`auditLogs/signIns`)에 `Authentication_RequestFromNonPremiumTenantOrB2CTenant` 403을
반환한다. 이 코드일 때만 다음 대체 경로를 사용한다.

- 관리자 MFA: `/directoryRoles`의 활성 역할 사용자 구성원별
  `/users/{id}/authentication/methods`에 Authenticator·전화·FIDO2·OATH·Windows Hello
  등 2차 인증 수단이 있는지 확인한다. 비밀번호·이메일·임시 액세스 패스는 MFA로 보지 않는다.
- 전역 MFA: Conditional Access 정책이 없거나 라이선스상 사용할 수 없으면
  `/policies/identitySecurityDefaultsEnforcementPolicy`의 보안 기본값 활성화 여부로
  판정한다(보안 기본값과 Conditional Access는 상호 배타적이다).
- IEM-C-07의 Graph 최신성: sign-in 로그 대신 최신성 시간창의
  `/auditLogs/directoryAudits` 최신 기록 1건을 읽는다.
- IEM-C-05와 IEM-C-01은 sign-in 로그에 의존하지 않는다(아래 "Entra ID Free 대체 판정").

자격증명이 없거나 위 코드 외의 401/403이면 의도적으로 `평가 불가`를 유지한다.
조회가 성공했지만 관리자에게 MFA 수단이 없거나, 전역 MFA Conditional Access 정책과
보안 기본값이 모두 없으면 `개선 필요`로 판정한다.
별도 AWS 계정을 대상으로 지정할 경우에는 GapZer0 bootstrap의
`ChibboTargetReadRoleArn`에 정확히 같은 Role ARN을 설정하고, 대상 Role trust에는
GapZer0 런타임 Role과 `AWS_TARGET_ROLE_EXTERNAL_ID` 조건을 함께 둔다. 기본값은
같은 계정의 `GapZeroReadOnlyRole`이며, 이는 계정 분리가 아닌 역할 기반 논리 분리다.

### INF-C-01 Trivy secret report

`INF-C-01`은 임시 presigned URL이나 공개 artifact를 읽지 않는다. main push 및 매주
월요일 09:17 KST에 실행되는 `trivy-secret-report.yml`이 Trivy filesystem secret scan을
수행한 뒤, matched text를 제거한 JSON만 private evidence bucket의
`evidence/trivy/secret/latest.json`에 저장한다. 버전 관리된 S3 객체이므로 snapshot은
판정에 사용한 정확한 object version을 reference로 남긴다.

`gapzero/security-connectors` JSON에 다음 중 **하나만** 설정한다. 운영 환경에서는
첫 번째 private S3 source를 사용한다. 두 키가 모두 없거나 함께 있으면 INF-C-01은
명시적으로 `평가 불가`가 된다.

```json
{
  "TRIVY_SECRET_REPORT_S3_URI": "s3://gapzero-evidence-<account>-ap-northeast-2/evidence/trivy/secret/latest.json"
}
```

대체 경로인 `TRIVY_SECRET_REPORT_URL`은 HTTPS JSON endpoint에만 사용한다. 보고서의
`Match`, `Code`, `CauseMetadata` 등 secret 값을 포함할 수 있는 필드는 업로드하거나
API/스냅샷에 기록하지 않는다.

운영 반영은 bootstrap stack에 추가된 report-publisher의 S3 쓰기 권한을 먼저 적용한
뒤, 위 source key를 connector secret에 넣고 workflow를 한 번 실행하는 순서다. 첫
보고서가 저장되면 다음 INF-C-01 snapshot은 `평가 불가` 대신 실제 Trivy 결과를 기록한다.

### AST-C-06 Trivy OS lifecycle report

`AST-C-06`은 secret scan이 아니라 deployed container image의 OS lifecycle metadata를
판정하므로 `TRIVY_SECRET_REPORT_S3_URI`를 재사용하지 않는다. `trivy-eol-report.yml`은
배포 성공 후와 매일 09:37 KST에 최신 ECR image 세 개를 검사하고, private bucket의
`evidence/trivy/eol/latest.json`에 Trivy JSON array를 저장한다. runtime connector
secret에는 아래 키를 추가한다.

```json
{
  "TRIVY_REPORT_S3_URI": "s3://gapzero-evidence-<account>-ap-northeast-2/evidence/trivy/eol/latest.json"
}
```

이 보고서는 취약점·OS 메타데이터를 private evidence bucket에만 저장한다. collector는
`Metadata.OS.EOSL`을 기준으로 각 container image OS의 지원 종료 여부를 판정하며,
보고서가 48시간을 넘기면 의도적으로 `평가 불가`가 된다.

### Prowler S3 정기 스캔 (INF-C-01 · INF-E-01 · TVM-C-01)

Prowler 결과는 화면에서 파일을 골라 가져오지 않는다. 통제 상세의 "Prowler 결과
가져오기" 창은 모든 통제에서 제거했다. Chibbo Prowler scanner가 OCSF JSON을 private
evidence bucket의 `exports/prowler/chibbo/`에 직접 쓰고, 정기 snapshot 수집기가 그
prefix에서 최신성 기준(기본 48시간, `PROWLER_REPORT_MAX_AGE_HOURS`) 안의 가장 최근
보고서 중 해당 통제의 허용 check가 들어 있는 것을 읽는다. 여러 scanner run이 같은
prefix를 쓰므로 가장 최근 파일에 그 통제의 check가 없으면 이전의 최신 파일로 내려간다.

| 통제 | 허용 Prowler check | 현재 scanner run |
| --- | --- | --- |
| `INF-C-01` | `s3_bucket_level_public_access_block`, `s3_bucket_default_encryption`, `s3_bucket_secure_transport_policy` | `chibbo-prowler-s3` (매일 03:15 KST, resume·audit bucket) |
| `INF-E-01` | `elbv2_ssl_listeners`, `elbv2_insecure_ssl_ciphers`, `cloudfront_distributions_https_enabled` | 없음 — ELBv2·CloudFront run이 추가되기 전까지 `평가 불가` |
| `TVM-C-01` | `ec2_instance_older_than_specific_days`, `ec2_instance_with_outdated_ami`, `rds_instance_no_public_access` | TVM run |

INF-C-01은 Trivy secret report와 Prowler S3 check를 함께 판정한다. 보고서가 없거나
오래됐거나 허용 check가 없으면 통과로 바꾸지 않고 `평가 불가`로 기록한다.
`POST /instance-controls/{id}/prowler-imports` API는 예외적인 수동 보정용으로만 남는다.

TLS 인증서는 기본적으로 검증한다. 사설 CA를 쓰는 Wazuh는 `WAZUH_CA_BUNDLE` 및
`WAZUH_INDEXER_CA_BUNDLE`으로 명시적으로 신뢰한다. 로컬에서는 PEM 파일 경로,
전용 Secret에서는 PEM 본문을 사용한다. 인증서 검증을 끄는 설정은 제공하지 않는다.

### SCF-C-02 / IEM-C-06 / IEM-C-07 Wazuh 판정

`SCF-C-02`는 Wazuh API에서 활성 agent의 전체 Syscollector package inventory와 FIM
마지막 완료 시각을 읽는다. 각 활성 agent의 package 이름 전체와 FIM 최대 허용 시간을
`WAZUH_SCF_C_02_POLICY_JSON`의 승인 기준선에 명시적으로 넣어야 한다. 기준선이
누락되거나 agent가 없거나 package 차이가 있거나 FIM이 오래되면 `개선 필요`다. API
연결·인증·TLS 오류만 `평가 불가`다. 이 수집은 탐지와 대조이며 endpoint의 실제 실행
차단을 증명하지는 않는다.

`IEM-C-06`은 Wazuh **Indexer**의 `wazuh-alerts-*`에서 제한된 시간창(24시간)의
**고위험** endpoint alert만 판정한다. 기본 기준은 Wazuh 심각도 구간의 high·critical인
rule level 12 이상이며, connector 설정 `IEM_C06_MIN_RULE_LEVEL`(1~16)로 조정한다.
기준 이상 alert가 있으면 agent × rule 단위로 묶어 건수·최고 레벨·규칙 설명을 기록하고
`개선 필요`, 없으면 `통과`, 읽기 오류면 `평가 불가`다. 기준 미만 alert(SCA 결과, 포트·패키지
변경, 세션 알림 등)는 판정에서 제외하고 건수만 요약에 남긴다. 기준 이상 alert가 500건을
넘으면 총건수와 최근 500건을 규칙별로 기록한다. 상관 분석(IEM-C-01)은 레벨 7 이상이면서
출발지 IP나 사용자가 있는 alert의 완전한 시간창이 필요하므로, 그 alert가 500건을 넘으면 `평가 불가`다.
`IEM-C-07`은 같은 Indexer와 Microsoft Graph를 함께 조회하되, API가 응답했다는 사실이
아니라 **각 수집원의 최신 기록 시각**으로 판정한다. 최신성 기준은 기본 24시간이며
`IEM_C07_MAX_EVENT_AGE_HOURS`(1~168)로 좁힐 수 있다.

| 수집원 | 통과 | 개선 필요 | 평가 불가 |
| --- | --- | --- | --- |
| Wazuh Indexer (시간창 제한 없이 레벨 무관 최신 alert 1건) | 최신 alert가 기준 안에 있음 | index에 alert가 없거나, 마지막 alert 시각이 기준보다 오래됨(그 시각을 근거로 기록). 연결된 agent는 낮은 레벨 alert를 계속 만들므로 공백은 수집 중단으로 본다 | 응답 형식·timestamp 해석 오류, 연결 실패 |
| Graph sign-in(Free 테넌트는 `directoryAudits`), 기준 시간창 `$filter` + `$top=1` | 기준 안의 기록이 있음 | — | 기준 안 기록 0건(조용한 테넌트와 수집 중단을 구분할 수 없음), 시각 해석 불가, 연결 실패 |

같은 통제에서 AWS CloudTrail 추적도 판정한다. `LookupEvents`는 추적이 하나도 없어도
90일 이벤트 기록으로 응답하므로, 추적의 존재·동작은 아래 조건을 모두 충족하는 추적이
하나 이상 있을 때만 `통과`다.

1. `DescribeTrails(includeShadowTrails=true)`에서 멀티리전 추적이다.
2. `GetEventSelectors`가 관리 이벤트를 읽기·쓰기 모두 기록한다. 기본 선택기는
   `ReadWriteType=All`(또는 `ReadOnly`·`WriteOnly` 두 선택기)이고 `ExcludeManagementEventSources`가
   비어 있어야 한다. 고급 선택기는 `eventCategory=Management` 외의 필드가 없어야 하며,
   `readOnly`로 읽기·쓰기를 두 선택기에 나눈 경우만 허용한다. 이벤트 소스·이름 제한이나
   제외 소스가 있으면 관리 이벤트 일부만 기록하므로 결함이다.
3. `GetTrailStatus`가 `IsLogging=true`이고 `LatestDeliveryError`가 비어 있으며
   `LatestDeliveryTime`이 24시간 이내다.
4. 대상 S3 버킷이 `HeadBucket`으로 실재한다(404면 결함). 다른 계정의 중앙 로그 버킷처럼
   읽을 수 없는 버킷은 3의 오류 없는 최근 전달이 실재를 증명하므로 판정을 막지 않는다.

조건을 충족하는 추적이 없으면 추적마다 어긴 조건을 근거로 `개선 필요`다. 추적이 0개여도
`개선 필요`다. 상태·선택기·버킷을 권한 부족 등으로 읽지 못한 추적만 있으면 `평가 불가`다.
조건을 충족하는 추적이 있으면 그 추적만 증적으로 남기고, 다른 깨진 추적은 판정에 넣지 않는다.
추적 상태는 추적의 `HomeRegion` 클라이언트로 읽는다. 호출은 `GapZeroReadOnlyRole`의
`cloudtrail:Describe*`·`cloudtrail:Get*` 범위 안에 있다(`HeadBucket`은 `s3:ListBucket`이 없어
403이 될 수 있으며, 그때는 위 4의 전달 증거로 판정한다).

알려진 한계: AWS 문서는 `LatestDeliveryError`가 이후 전달 성공 시 지워지는지 명시하지 않는다.
버킷을 바꾼 뒤에도 오류가 남아 `개선 필요`가 계속되면 추적을 다시 만들거나 이 규칙을 조정한다.
VPC Flow Log의 `DeliverLogsStatus`는 S3·Firehose 대상에서도 보고되지만, 문서화된 오류 종류는
CloudWatch Logs 기준이다. CloudWatch Logs 대상의 실제 기록 최신성은 IEM-C-04가 별도로 판정한다. 두 통제는 Wazuh manager API의 `/security/events` 같은 비-alert 경로를
사용하지 않는다.

### Entra ID Free 대체 판정 (IEM-C-01 / IEM-C-05)

Entra ID Free에서는 Graph `/auditLogs/signIns`가 403이므로 두 통제를 Free에서도 읽을 수
있는 수집원으로 판정한다.

**IEM-C-05.** 최근 24시간 `/auditLogs/directoryAudits` 전체와 활성 관리자 역할 구성원
(`/directoryRoles` 중 이름에 Administrator가 들어간 역할, 기기 로컬 관리자 역할 제외)을
읽는다. 다음 작업을 고위험으로 본다: 관리자 역할 부여(`Add member to role` 등), 앱
비밀키·인증서 추가, 테넌트 전체 권한 동의(`ConsentContext.IsAdminConsent`/`OnBehalfOfAll`이
True이거나 위임 권한 `ConsentType`이 AllPrincipals인 경우, 사용자 본인 동의는 제외), 앱
역할(애플리케이션 권한) 부여, 보안 정책 변경(`Policy` 범주의 정책 추가·변경·삭제, 권한
부여 정책, Conditional Access, 도메인 페더레이션), 사용자 삭제. 관리자 역할도 없고
`IEM_C05_APPROVED_ACTORS`(선택, 객체 ID·UPN·서비스 주체 ID·앱 ID의 JSON 배열)에도 없는
사용자나 서비스 주체가 이 작업을 수행했거나 시도했으면 `개선 필요`, 아니면 `통과`다.
Graph 애플리케이션 권한으로 동작하는 자동화 서비스 주체는 이 목록에 넣는다. 수행 주체가
없는 고위험 기록, 읽기 실패, 페이지 상한(500건 × 20페이지) 초과는 `평가 불가`다. 역할
보유 여부는 작업 시점이 아니라 수집 시점 기준이다. 증적에는 주체 이름, 작업 이름, 감사
ID만 남고 IP는 남지 않는다.

**IEM-C-01.** AWS CloudTrail 이벤트 기록(`cloudtrail:LookupEvents`, 이벤트 이름별 조회)에서
최근 24시간 로그인을 성공·실패 모두 읽는다.

- 콘솔 로그인 `ConsoleLogin`: 전역 로그인 기록이 남는 `us-east-1`, `us-east-2`,
  `us-west-2`, `eu-north-1`, `ap-southeast-2`와 `AWS_REGION`. `IEM_C01_CONSOLE_LOGIN_REGIONS`
  (JSON 배열)로 바꿀 수 있다.
- IAM Identity Center 로그인 `CredentialChallenge`·`UserAuthentication`: `AWS_REGION`.
  `IEM_C01_IDENTITY_CENTER_REGIONS`로 바꿀 수 있다. 사용자 이름은
  `additionalEventData.UserName`에서 읽는다. Identity Center가 대상 역할과 다른 계정에
  있으면 그 계정의 로그인은 보이지 않는다.

Wazuh indexer에서는 같은 시간창의 `rule.level` ≥ `IEM_C01_MIN_ALERT_LEVEL`(기본 7)이고
`data.srcip`·`data.srcuser`·`data.dstuser` 중 하나가 있는 alert를 모두 읽는다. alert의 `data.srcip`가 로그인 IP와 같거나 `data.srcuser`/`data.dstuser`가
로그인 사용자와 같으면 `개선 필요`다. `root`, `ubuntu`, `ec2-user` 같은 공용 계정 이름으로는
상관하지 않는다. 두 수집원 중 하나라도 시간창 전체를 읽지 못하거나 CloudTrail 조회가 60초를
넘기면 `평가 불가`다. AWS 호출은 `GapZeroReadOnlyRole`의 `cloudtrail:LookupEvents`를 쓰며
초당 2회 한도에 맞춰 0.5초 간격으로 호출한다.

### IEM-C-04 AWS VPC Flow Log 판정

`IEM-C-04`는 AWS VPC Flow Log만으로 판정한다. 치뽀 환경에는 Azure 네트워크 Flow Log
수집원이 없으므로 Azure 수집기는 제거했다. `gapzero/security-connectors`에 아래 키를 둔다.

```json
{
  "IEM_C04_AWS_FLOW_LOG_GROUPS": "[\"/chibbo/dev/flow\"]",
  "IEM_C04_MAX_LOG_AGE_MINUTES": "60",
  "IEM_C04_REJECT_FLOW_THRESHOLD": "<승인된 group별 거부 흐름 상한>"
}
```

수집기는 Logs Insights 쿼리 두 개(`stats max(@timestamp) by @log`,
`filter @message like /REJECT/ | stats count(*) by @log`)를 함께 시작하고 최대 40초까지
완료를 기다린다. 끝나지 않은 쿼리는 `StopQuery`로 멈추고 `평가 불가`로 남긴다.
group마다 최신성 시간창 안에 기록이 없거나 거부 흐름이 임계값을 넘으면 `개선 필요`,
모든 group이 기준 안이면 `통과`다. 증적에는 group 이름·건수·시각만 남고 IP나 원본
flow record는 남지 않는다. AWS 호출은 다른 AWS 통제와 같이 `AWS_TARGET_ROLE_ARN`의
`GapZeroReadOnlyRole`(치뽀 Foundation 스택, `logs:StartQuery`·`GetQueryResults`·`StopQuery`
포함)을 쓴다.

## 3. APP-E-01 Actions 증적 계약

APP-E-01은 기본 브랜치와 **현재 열린 동일 저장소 Pull Request의 head 브랜치**만
수집한다. 수집기는 Pull Request 목록의 `head.ref`·`head.sha` 및 Actions run의
`head_branch`·`head_sha`가 모두 일치하는 완료된 run만 사용한다. 닫힌 PR, PR이 없는
브랜치, fork head는 관리 범위에서 제외한다. 열린 PR 목록을 읽지 못하거나 페이지 제한을
넘어 전체 범위를 확인하지 못하면 `GitHub Pull Requests` 관측값은 `inconclusive`다.
branch protection 또는 run 성공만으로는 통과가 아니다.

`pull_request` workflow에서는 GitHub의 `GITHUB_SHA`가 임시 merge commit일 수 있다.
따라서 manifest의 `commit_sha`는 `github.event.pull_request.head.sha`를 우선 사용하고,
그 이벤트가 아닐 때만 `github.sha`를 사용해야 한다. 이 값은 Actions run의 `head_sha`와
동일해야 한다.

해당 run은 이름이 `app-e-01-evidence`인 비만료 Actions artifact를 하나 생성해야
한다. ZIP 루트에는 `app-e-01-manifest.json`, Trivy JSON, Semgrep JSON, SPDX 또는
CycloneDX JSON SBOM이 있어야 한다. manifest는
`schema: gapzero.app-e-01/v1`, 정확한 `commit_sha`, 세 보고서의 root-relative path와
SHA-256을 기록한다. 수집기는 manifest SHA와 각 보고서의 SHA-256을 검증한 뒤
Trivy·Semgrep·SBOM을 독립 관측값으로 보관한다. 각 행에는 branch, commit SHA,
workflow run ID를 함께 보존하므로 GRC 화면과 immutable snapshot에서 어떤 브랜치의
CI/CD 결과인지 구분할 수 있다. 허용된 브랜치의 한 행이라도 `failed`이면 해당
APP-E-01 snapshot과 Test Run은 `failed`로 집계된다.

필수 artifact의 부재·만료, SHA/해시 불일치, 권한 거부, 다운로드 실패, ZIP/보고서
형식 오류는 `inconclusive`다. 실제 Trivy Critical finding 또는 Semgrep finding은
`failed`다. 다운로드 URL의 서명 query, 토큰, finding 상세, 코드 경로·의존성 이름은
증적 요약이나 API 응답에 저장하지 않는다.

## 4. 결과와 오류의 처리

* 수집기가 응답한 원본 기준 시각을 `tested_at`으로 표시한다. 수집 완료 시각을
  원본 생성 시각으로 위장하지 않는다.
* API 권한 거부, 토큰 발급 실패, 네트워크 오류, 지원되지 않는 통제는
  `inconclusive`/`평가 불가`로 나타낸다. `passed`로 바꾸지 않는다.
* 안전하게 확인 가능한 원본 URL 또는 API 경로만 `evidence_reference`에 표시하며,
  authorization header, query token, client secret은 절대 응답에 넣지 않는다.
* 외부 수집 결과를 장기 감사 증거로 확정하려면 원본을 object storage에 보관하고
  Evidence Version과 Test Run으로 기록하는 별도 collection job을 사용한다. 상세
  탭의 즉시 조회는 운영 상태 확인용이며, 재시험 종결 근거를 자동으로 만들지 않는다.

### 존재·응답만으로 통과하지 않는 규칙 (2026-10-06 전수점검)

2026-10-06 인프라 보안 검토에서 Flow Log 전달 실패와 CloudTrail 공백을 통과로 보고한 뒤,
모든 수집기의 `passed` 분기를 점검했다. 아래는 그 결과 바뀐 판정이다. 각 사례는
`BE/tests/test_false_pass_regressions.py`에 결함을 심은 픽스처로 고정되어 있다.

| 통제 | 이전 통과 조건 | 바뀐 판정 |
| --- | --- | --- |
| SUP-C-02 · SUP-E-04 · TVM-C-01 (Dependency-Track) | 최상위 `severity`(존재하지 않는 필드)를 읽어 항상 통과 | `vulnerability.severity`가 High·Critical이면 개선 필요. suppressed는 제외. severity를 못 읽으면 평가 불가. 한 페이지가 가득 찼는데 고위험이 없으면 `/api/v1/metrics/project/{uuid}/current`의 critical·high로 판정하고, 그것도 못 읽으면 평가 불가 |
| CON-C-01 | 복구 job을 `State`·`ResourceArn`(백업 job 필드)로 읽어 실패 복구를 놓침. Azure는 없는 `lastRecoveryPointTime` 대신 마지막 시도 시각 사용 | 복구 job은 `Status`·`SourceResourceArn`. PARTIAL 백업은 실패. recovery point는 `COMPLETED`·`AVAILABLE`만 RPO에 인정. Azure는 `lastRecoveryPoint`, `lastBackupStatus`, `protectionState`를 본다 |
| APP-E-01 | PR 리뷰만 있거나 검사 목록이 빈 보호도 통과. 같은 커밋의 아무 워크플로나 최신 성공이면 통과 | 클래식 보호 또는 저장소 룰셋(`/rules/branches/{branch}`)에 필수 상태 검사가 하나 이상 있어야 통과. 워크플로별 최신 실행 중 실패가 있으면 개선 필요, 성공한 워크플로가 하나도 없으면 통과 아님. Semgrep `errors`(level=error)나 검사 파일 0건은 평가 불가. 구성요소가 빈 SBOM은 유효하지 않음 |
| TVM-C-01 (Greenbone) | 완료 report면 시점·결과 수와 무관하게 통과 | `GREENBONE_REPORT_MAX_AGE_DAYS`(기본 30일) 초과, 결과 0건, `scan_run_status`가 Done이 아니면 평가 불가 |
| INF-C-01 (Trivy secret) | 보고서 시점 미확인 | 보고서의 `GeneratedAt`·`CreatedAt`이 `TRIVY_SECRET_REPORT_MAX_AGE_HOURS`(기본 192시간) 안이어야 한다(다시 복사된 객체의 S3 `LastModified`는 쓰지 않는다). Trivy는 finding이 있는 대상만 나열하므로 빈 `Results`는 그대로 깨끗한 결과다 |
| IAM-C-02 | root 행은 `password_enabled=not_supported`라 건너뜀. CA 정책의 제외·OR 조건 무시 | root MFA를 별도 판정(Organizations 중앙 root 관리로 root 자격증명이 전혀 없으면 통과). CA는 `IAM_C02_CA_APPROVED_EXCLUSIONS`(break-glass 계정 등 객체 ID JSON 배열)에 없는 사용자·그룹·역할 제외, 게스트·앱 제외, 위치·플랫폼·클라이언트·위험·인증 흐름·기기·앱 필터 범위 제한, MFA 외 다른 통제와의 `OR`가 있으면 전역 MFA로 인정하지 않음. MFA 인증 강도(기본 제공 ID)는 MFA로 인정 |
| IAM-E-02 | `web.redirectUris`만 확인 | `spa`·`publicClient` Redirect URI도 HTTPS여야 한다. 단 public client의 loopback(`localhost`·`127.0.0.1`·`::1`)은 RFC 8252에 따라 허용한다. 애플리케이션 0건은 평가 불가 |
| IAM-L-01 · SCF-C-02 (Wazuh agents) | manager(agent 000)만 있어도 통과, 500개 초과 시 잘림 | manager만 있으면 개선 필요, `total_affected_items`가 읽은 수보다 많으면 평가 불가 |
| IEM-C-06 | 고위험 alert 0건이면 통과 | 시간창에 manager(agent 000) 외 endpoint alert가 하나도 없으면 평가 불가. IEM-C-07 Wazuh 최신성도 manager 자체 alert를 제외한다 |
| SNS-C-01 | NetBox가 승인하면 공개 SSH·RDP·DB 포트도 통과 | 22·3389·1433·1521·3306·5432·6379·27017의 인터넷 전체 공개는 승인과 무관하게 개선 필요. NACL은 규칙 순서대로 평가하며, 반환 트래픽용 1024-65535 규칙만으로는 이 사유로 보지 않는다 |
| AST-E-01 (NACL) | IPv4·IPv6 규칙을 한 체인으로 평가 | 주소 체계별 first-match 체인을 따로 평가 |
| SCF-C-01 | 버킷이 0개여도 통과, 필수 수집원 Prowler 기준선 미수집 | 계정 수준 S3 퍼블릭 액세스 차단(`s3:GetAccountPublicAccessBlock`)을 판정하고, 자체 차단 설정이 없는 버킷은 계정 수준 차단이 완전할 때만 차단으로 본다. 버킷 0개는 평가 불가. Prowler 기준선 수집 경로가 생기기 전까지 평가 불가 행을 남긴다 |
| SUP-C-06 · SUP-E-04 (Scorecard) | 점수와 무관하게 통과(요약에는 "검토 필요") | `SCORECARD_MIN_SCORE`(기본 5.0) 미만이면 개선 필요 |

SCF-C-01 계정 수준 판정에는 대상 읽기 역할(`GapZeroReadOnlyRole`)에
`s3:GetAccountPublicAccessBlock`이 필요하다. 권한이 없으면 그 행은 평가 불가로 남는다.

### TVM-C-01 배포 이미지 취약점과 Dependency-Track 범위 (2026-10-07)

2026-10-06 탐지 평가에서 운영 이미지에 심은 `next@16.0.0`(CVE-2025-55182, Critical)이
TVM-C-01 통과로 남았다. Dependency-Track project에는 배포 패키지 213개 중 8개만 등록되어
있었고, 등록되지 않은 패키지는 "고위험 없음"으로 읽혔다. 다음 규칙으로 막는다.

* **배포 이미지 Trivy report.** Chibbo scanner(`chibbo-trivy-platform.timer`, 매일 03:30 KST)는
  실행 중인 ECS service의 image digest를 Trivy 0.75로 검사해 `exports/trivy/chibbo/latest.json`에
  쓴다. scanner가 AST-C-06(OS 지원 상태)용으로 만드는 이 보고서를 TVM-C-01도 읽는다.
  * High·Critical 취약점이 있는 패키지마다 개선 필요 행을 남긴다(대상 `패키지@버전`,
    애플리케이션/OS 패키지 구분, CVE와 수정 버전, 판정에 쓴 S3 `versionId`). OS 패키지도
    배포 이미지의 취약점이므로 판정한다. 수정 버전이 없는 취약점은 예외 승인 흐름으로 처리한다.
  * 심각도는 `Severity`, `VendorSeverity`, CVSS v3/v4 점수 중 가장 높은 값이다. 어느 것도 없는
    취약점(`UNKNOWN`)이 있으면 평가 불가 행을 남긴다. 고위험 finding이 있으면 그대로 개선 필요다.
  * 보고서가 `TVM_C01_TRIVY_MAX_AGE_HOURS`(기본 48시간)보다 오래됐거나, `CreatedAt`이 없거나
    현재보다 미래이거나, 검사 대상이 `저장소@sha256:digest` 형식이 아니면 평가 불가다(오래된
    보고서의 고위험 패키지 수는 요약에 남긴다). `TVM_C01_TRIVY_EXPECTED_REPOSITORY`를 설정하면
    검사 대상 저장소도 그 값과 같아야 한다.
  * 애플리케이션 패키지를 하나도 찾지 못한 보고서는 의존성을 보지 않은 것이므로 통과가 아니다.
  * 경로는 `TVM_C01_TRIVY_REPORT_S3_URI`로 바꿀 수 있고, 없으면 `EVIDENCE_BUCKET`의 기본 key를
    쓴다. 런타임 역할은 이미 `exports/*` 읽기 권한이 있다.
* **Dependency-Track 범위(TVM-C-01·SUP-C-02·SUP-E-04).** 고위험 finding은 범위와 무관하게
  개선 필요다. `UNASSIGNED`이거나 읽을 수 없는 심각도의 finding이 있으면(첫 페이지가 가득 찼다면
  metrics의 `unassigned`까지) 평가 불가다. finding이 없을 때 통과하려면 마지막 BOM import가
  30일(`DEPENDENCY_TRACK_MAX_BOM_AGE_DAYS`), 마지막 분석이 7일(`DEPENDENCY_TRACK_MAX_ANALYSIS_AGE_DAYS`)
  이내이면서 마지막 import 이후여야 하고, 위 Trivy report의 애플리케이션 패키지 중
  95%(`DEPENDENCY_TRACK_MIN_COVERAGE`) 이상이 같은 이름·버전으로 project 구성요소에 있어야 한다.
  Trivy가 High·Critical 또는 심각도 미확정 취약점을 보고한 애플리케이션 패키지는 비율과 무관하게
  모두 있어야 한다(SUP-C-02·SUP-E-04에는 Trivy 행이 없으므로). 구성요소는
  `/api/v1/component/project/{uuid}`를 100개씩 페이지로 읽고, 서버가 페이지 요청을 무시하면 평가
  불가다. scoped npm 패키지는 `group/name`으로 맞춘다. 구성요소 수만 비교하지 않으므로 OS 패키지나
  이전 릴리스 버전으로는 범위를 채울 수 없다. 이름은 대소문자를 구분하지 않는다(Trivy SBOM의 npm
  이름은 소문자 purl에서 온다). 기준 보고서를 읽지 못하면 평가 불가다.

**배포 이미지 SBOM의 Dependency-Track 등록(WS2).** Chibbo scanner는 같은 실행에서 Trivy 보고서를
`trivy convert`로 CycloneDX SBOM으로 바꿔 `exports/trivy/chibbo/sbom-latest.cdx.json`에 보고서보다
먼저 올린다(virtual_chibbo `run-trivy-chibbo-platform.sh`). Dependency-Track 실습 인스턴스는 GapZer0
런타임 보안 그룹에서만 접근할 수 있으므로 업로드는 GapZer0 수집 워커가 한다
(`connectors/dependency_track_bom.py`).

* 워커는 매 실행 처음에 project를 읽고 SBOM 객체를 HEAD로 확인해, project의 `lastBomImport`보다
  새 객체일 때만 읽어 `POST /api/v1/bom`(multipart, 저장된 바이트 그대로)으로 올린다. SBOM의 대상
  (`metadata.component.name`)이 TVM-C-01이 판정하는 Trivy 보고서의 `ArtifactName`(digest)과 같아야
  하고, 구성요소가 있는 CycloneDX여야 한다(20 MiB 이하).
* project 조회는 `DEPENDENCY_TRACK_API_KEY`(VIEW_PORTFOLIO)로, 업로드는
  `DEPENDENCY_TRACK_BOM_UPLOAD_API_KEY`(BOM_UPLOAD)가 있으면 그것으로 한다. 없으면 조회 키로
  올리므로 그 키에 BOM_UPLOAD가 있어야 한다. 권한이 없으면 워커 오류(`dependency_track_bom`)로
  보고한다. SBOM 위치는 `DEPENDENCY_TRACK_SBOM_S3_URI`로 바꿀 수 있다.
* 업로드한 SBOM 객체 버전은 `exports/dependency-track/chibbo/upload-state.json`에 기록한다.
  Dependency-Track이 가져오지 못하면(처리 실패 시 `lastBomImport`가 바뀌지 않음) 1시간 동안은
  `processing`, 그 뒤에는 오류로 보고하고 같은 버전은 다시 올리지 않는다. 다음 스캔의 SBOM은
  새 버전이므로 다시 올린다.
* Dependency-Track 5.1은 Trivy 0.75가 쓰는 CycloneDX 1.7을 받는다. 거부 사유(problem+json의
  title·detail)는 오류에 함께 남긴다.
* 업로드 뒤 분석은 비동기다. 분석이 import 이후에 끝나야 Dependency-Track 행이 통과·개선 필요로
  판정되고, 그 전에는 평가 불가다.
* 업로드가 실패해도 스냅샷은 계속 수집하고, Dependency-Track 행은 범위 미달로 평가 불가로 남는다.
  배포 이미지의 취약점은 Trivy 행이 판정한다. Dependency-Track 실습 스택은 2026-10-17에 삭제하도록
  되어 있으므로, 그 뒤에는 연결 실패가 오류로 보고된다.

### 판정 기준이 바뀐 스냅샷의 재수집 (2026-10-07)

스냅샷은 다음 주기(일~연)까지 판정을 유지한다. 2026-10-06 평가에서 IEM-C-07이 통과로
읽힌 것은 CloudTrail 판정이 배포되기 전에 수집된 월간 스냅샷이었기 때문이다.

* 스냅샷 payload와 Evidence Version metadata에 `judgment_basis`를 기록한다. 통제의 발행된
  method·sample·pass_criteria·required_sources, `ControlProfile.revision`, 수집기 목록으로 만든
  `sha256:` 값이다. 문구는 그대로 두고 수집기 내부 판정만 바꾸는 변경은 해당 통제의
  `revision`을 올려야 한다. canary 실행(`--only-instance-rules`)은 통제 단위 수집기를 건너뛰므로,
  그런 수집기가 있는 통제의 canary 스냅샷에는 기록하지 않는다.
* 수집 워커는 정기 주기·설정 재시도·재시험을 커밋한 뒤 **별도 트랜잭션**에서, 최신 스냅샷의
  `judgment_basis`가 현재 값과 다르거나 없는 정기 수집 통제를 `collection_trigger=criteria_change`로
  다시 수집한다. 실행당 10개, 워커 시작부터 300초가 지나면 새 수집을 시작하지 않는다(systemd
  제한 10분). 이 단계가 실패해도 앞 단계 결과는 남는다. 실행 시각보다 새 스냅샷이 이미 있으면
  건너뛴다. 결과가 같아도 새 스냅샷을 쓰고, 정기 주기처럼 다음 시험일을 다시 잡는다. 설정 재시도가
  같은 결과를 얻은 통제도 기준이 바뀌었으면 `criteria_change`로 기록한다.
* ad hoc·event driven 통제처럼 워커가 정기 수집하지 않는 통제는 자동 재수집하지 않는다.
  다음 수동 저장 때 현재 기준으로 기록된다.
* 이 변경이 배포된 직후에는 기준 값이 없는 기존 스냅샷이 모두 대상이므로 몇 차례 실행에 걸쳐
  한 번씩 재수집되고, 그 통제들의 다음 시험일이 재수집 시각 기준으로 다시 잡힌다. 이미 실패 중인
  통제는 정기 주기와 마찬가지로 새 실패 Test Run과 검증 경고가 하나씩 생긴다.
* `GET /instance-controls/{id}/verification`의 `live_observation_basis`는 `current`·`outdated`·
  `unknown`이다. `outdated`이면 화면은 결과 위에 "이전 기준의 판정"임을 표시한다.

### 선언된 검증 원천 계약 (WS3, 2026-10-07)

통제의 `pass_criteria`는 `required_sources`에 선언한 원천을 근거로 한다. 수집기가 그중 하나를
아예 관측하지 않았는데(분기 누락, 정규화에서 버려진 행, 라벨 변경) 나머지 행이 모두 통과면
통제가 근거 없이 통과한다.

* `RequiredSource.observed_as`는 그 원천에 대해 수집기가 내보내는 관측 `source` 라벨이다(성공·오류
  행 모두. 없으면 선언 이름). 예: IAM-L-01 `Wazuh Agents` → `Wazuh API`, IEM-C-07 `Microsoft Graph` →
  `Microsoft Graph sign-ins`·`Microsoft Graph directory audits`·`Graph + Wazuh freshness`.
  SCF-C-02에는 실제로 쓰던 `Wazuh Agents`(`/agents`)를 원천으로 추가했다.
* 정기 스냅샷·수동 저장·재수집(`snapshots._collect_observations`)과 자동 재시험이 같은 규칙을 쓴다.
  통제 단위 수집기가 있는 통제에서 모든 행이 통과인데 선언 원천의 라벨이 하나도 없으면,
  그 원천마다 `kind=source_contract` 평가 불가 행을 덧붙인다. 이미 개선 필요·평가 불가인 결과는
  바꾸지 않는다. 인스턴스별 대장 규칙만 쓰는 통제(TVM-C-06 등)는 대상이 아니다.
* 계약 판정에는 통제 단위 수집기의 행만 쓴다. 인스턴스 대장 행(`Google Drive` 등)이 같은 라벨이어도
  선언 원천을 대신하지 못한다. IAM-C-02의 두 `Microsoft Graph` 원천은 라벨이 같아 reference 경로로
  구분한다(`match_reference`). 자동 재시험도 스냅샷과 같이 행을 정규화한 뒤 판정한다.
* `BE/tests/test_source_contract.py`가 2026-10-07 전수 조사한 통제별 라벨 목록(`EMITTED_LABELS`)을
  코드와 양방향으로 묶는다. 목록의 라벨이 수집기 코드에서 사라지면(이름 변경) 실패하고, 수집기
  코드에 목록 밖 라벨 리터럴이 생기면 실패한다. 또 모든 라벨이 선언 원천에 속하는지, 모든 선언
  원천을 내보내는 수집기가 있는지, 설정 없이 네트워크를 끊고 돌린 수집기가 목록 밖 라벨이나 통과를
  내지 않는지 확인한다. 라벨을 바꾸면 목록과 `observed_as`를 함께 고친다.
* 매핑은 통제 단위 수집기가 있는 통제의 판정 기준(`judgment_basis`)에 포함되므로 배포 후 그 통제들의 스냅샷은 재수집된다.

## 5. 화면 수용 기준

1. 네 대상 도메인의 자동 통제는 고정된 예제 행 대신 API 응답을 표시한다.
2. 화면은 수집원, 결과 시각, 원본 참조, 통과/개선 필요/평가 불가, 판정 근거를
   명확히 구분한다.
3. 외부 API가 아직 구성되지 않은 경우 사용자가 어떤 환경 변수·권한을 보강해야
   하는지 안전하게 안내한다. 비밀값 자체는 절대 표시하지 않는다.
4. 재시험 이력은 별도 재시험 API가 제공하는 불변 이력을 계속 사용한다. 즉시
   조회 결과가 Issue를 자동 종결하거나 상태를 덮어쓰지 않는다.
