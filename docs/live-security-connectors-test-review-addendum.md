# 실제 보안 수집기와 Test & Review 화면 보강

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
| System and network security (`SNS-*`) | AWS EC2 Security Groups | 인터넷 전체에 열린 SSH/RDP 인바운드 규칙 |
| Identity and access management (`IAM-*`) | AWS IAM Credential Report, Microsoft Graph | AWS IAM MFA, Entra 사용자·애플리케이션 설정 |
| Application security (`APP-*`) | GitHub REST API·Actions evidence bundle | 기본 브랜치 보호, 동일 SHA의 Trivy·Semgrep·SBOM |

Prowler는 독립된 원본 결과물(JSON/CSV)을 생성하는 스캐너다. 실행 결과가 이미
배치되면 해당 원본을 수집해 통제 결과로 보관한다. 반면 위 AWS SDK 조회는
Prowler가 아직 설치되지 않은 환경에서도 동일한 실제 AWS 설정을 읽는 보완
경로다. Prowler 또는 Wazuh가 구성되지 않았다고 통과로 바꾸지 않으며, 화면에는
`평가 불가`와 구성 방법을 표시한다.

## 2. 자격증명 원칙

자격증명, JWT, 개인 액세스 토큰 및 Microsoft client secret은 Git 저장소,
PostgreSQL, 증적 메타데이터, 브라우저 응답에 저장하지 않는다. 프로덕션 API는
AWS 기본 자격증명 체인(EC2 instance profile 또는 ECS task role)을 우선 사용한다.
AWS 이외의 비밀은 Secrets Manager에서 주입된 환경 변수로만 읽는다.

| 통합 | 런타임 설정 | 발급 방식 | 최소한의 범위 |
| --- | --- | --- | --- |
| AWS | `AWS_REGION`, 인스턴스 역할, 선택 `AWS_TARGET_ROLE_ARN` | 장기 Access Key 대신 instance role, 대상 계정은 STS AssumeRole | 대상 역할에는 읽기 API만 부여하고 GapZer0 시크릿은 원래 런타임 역할만 읽음 |
| Wazuh | `WAZUH_API_URL`, `WAZUH_API_USERNAME`, `WAZUH_API_PASSWORD`, 선택 `WAZUH_CA_BUNDLE` | Wazuh의 읽기 전용 서비스 계정 | JWT는 요청마다 획득하고 보관하지 않음 |
| Microsoft Graph | `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET` | Entra 앱 등록의 client-credentials | 읽기 전용 application permission과 admin consent |
| GitHub | `GITHUB_OWNER`, `GITHUB_REPOSITORY`, `GITHUB_TOKEN` | 선택 저장소만 설치한 GitHub App 또는 만료일이 있는 fine-grained PAT | Metadata·Contents·Pull requests·Administration·Actions·Code/Secret/Dependabot alerts 및 조직 Members 읽기 |

배포 환경에서는 위 값을 컨테이너 환경변수로 직접 전달하지 않는다. EC2 런타임은
`SECURITY_CONNECTOR_SECRET_ID=gapzero/security-connectors`만 받고, 해당 AWS Secrets
Manager JSON 시크릿에서 필요한 키를 요청 시 읽는다. 런타임 역할에는 이 시크릿 한
개에 대한 `secretsmanager:GetSecretValue`만 부여한다. 대상 AWS가 분리됐거나 논리적
분리 역할을 사용하는 경우에는 `AWS_TARGET_ROLE_ARN`과 선택
`AWS_TARGET_ROLE_EXTERNAL_ID`를 같은 JSON에 두며, 이 값으로 단기 STS 세션을 만든다.
대상 역할에는 이 시크릿을 읽는 권한을 주지 않는다.
이 시크릿은 CloudFormation이 생성·초기화하지 않는 독립 운영 시크릿이며, 배포로
기존 제공자 자격증명이 덮어써지는 것을 막는다.
별도 AWS 계정을 대상으로 지정할 경우에는 GapZer0 bootstrap의
`ChibboTargetReadRoleArn`에 정확히 같은 Role ARN을 설정하고, 대상 Role trust에는
GapZer0 런타임 Role과 `AWS_TARGET_ROLE_EXTERNAL_ID` 조건을 함께 둔다. 기본값은
같은 계정의 `GapZeroReadOnlyRole`이며, 이는 계정 분리가 아닌 역할 기반 논리 분리다.

TLS 인증서는 기본적으로 검증한다. 사설 CA를 쓰는 Wazuh만 `WAZUH_CA_BUNDLE`으로
명시적으로 신뢰한다. 인증서 검증을 끄는 설정은 제공하지 않는다.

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

## 5. 화면 수용 기준

1. 네 대상 도메인의 자동 통제는 고정된 예제 행 대신 API 응답을 표시한다.
2. 화면은 수집원, 결과 시각, 원본 참조, 통과/개선 필요/평가 불가, 판정 근거를
   명확히 구분한다.
3. 외부 API가 아직 구성되지 않은 경우 사용자가 어떤 환경 변수·권한을 보강해야
   하는지 안전하게 안내한다. 비밀값 자체는 절대 표시하지 않는다.
4. 재시험 이력은 별도 재시험 API가 제공하는 불변 이력을 계속 사용한다. 즉시
   조회 결과가 Issue를 자동 종결하거나 상태를 덮어쓰지 않는다.
