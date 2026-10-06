# 2026-10-06 인프라 보안 검토 개선 적용 절차

「GRC 보안 개선 기획안」(2026-10-06)의 과제를 코드로 반영한 내용과, 코드로 할 수 없어
계정에서 직접 처리해야 하는 일을 순서대로 정리한다. 이 문서는 적용 절차이며 운영 적용
완료를 뜻하지 않는다. 각 항목은 "했다"가 아니라 아래 확인 명령으로 "확인됐다"로 닫는다.

## 1. 과제별 반영 위치

| ID | 내용 | 반영 | 남은 일 |
| --- | --- | --- | --- |
| M-1 | Flow Log 전달 실패를 통과로 보고 | PR #156: `DeliverLogsStatus` 판정 | Flow Log 역할 권한 복구(3.1) |
| H-1 | CloudTrail 공백 미탐지 | PR #156: IEM-C-07 추적 점검. `account-security-baseline.yml` 추적 스택 | 스택 배포, `cloudsec-lab-trail` 정리 |
| 공통 | 존재·ACTIVE만 보고 통과 | PR #157: 전수점검 | PR 본문의 미해결 설계 결정 |
| H-5 | 보고서 워크플로가 배포 역할 재사용 | 이 PR: `gapzero-github-report-publisher`, 액션 SHA 고정 | GitHub environment 생성(2.2) |
| M-7 | RDS 백업 1일·삭제 방지 꺼짐 | 이 PR: 7일, 삭제 방지, AWS Backup 계획 | 사설 서브넷 이전(4장) |
| M-8 | 런타임 역할에 코드 밖 임시 정책 | `scripts/check-iam-role-drift.sh` | 정책 확인·제거·비밀 교체(3.4) |
| M-9 | 증적 버킷 무결성 보호 약함 | 이 PR: 출처별 쓰기 거부, 버전 영구 삭제 거부, 액세스 로그 | 객체 잠금(4장) |
| M-10 | Greenbone이 커넥터 비밀 전체 읽음 | 이 PR: 전용 비밀만 읽도록 변경 | 비밀 생성, 유닛 변경 또는 스택 삭제(3.5) |
| M-11 | 점검 스케줄 역할이 임의 셸 실행 가능 | 이 PR: 고정 SSM 문서 + SourceArn·SourceAccount | 스택 업데이트 |
| M-13 | 공개 nginx EOL·보안 헤더 없음 | 이 PR: 1.30.5 다이제스트 고정, 헤더, default server | 배포 |
| L-6 | DB TLS | 이 PR: `verify-full` + RDS 루트 CA 번들 | 배포 전 CA 확인(2.1) |
| L-13 | 개발 포트 | 이 PR: 로컬 compose 포트를 127.0.0.1에만 | — |
| L-3·L-4·L-5 | 퍼블릭 서브넷·IMDS·env 비밀 | 결정 필요(4장) | — |
| H-2·H-3 | MFA 없는 콘솔 로그인 | GRC가 IAM-C-02로 탐지(PR #157) | 계정 설정(3.2) |
| I-2 | GapZeroReadOnlyRole 계정 전체 읽기 | 문서화 유지 | 계정 분리 검토 |
| I-3 | 야간 스케줄러가 코드 밖에서 EC2 중지 | — | 찾아서 IaC 반영 또는 삭제(3.6) |
| M-2 | GuardDuty·Security Hub 꺼짐, Config 범위 | `account-security-baseline.yml` 선택 파라미터 | 감지기 확인 후 활성화, Config 범위 합의 |
| M-3 | 계정 수준 S3 퍼블릭 차단 꺼짐 | GRC가 SCF-C-01로 탐지(PR #157) | 계정 설정(3.3) |
| 전체 | 과제 추적·예외 관리 | — | GRC 개선과제로 등록 |

## 2. 배포 전 확인

### 2.1 RDS CA (L-6)

애플리케이션이 `sslmode=verify-full`로 바뀌므로 RDS 인스턴스의 CA가 번들에 있어야 한다.

```bash
aws rds describe-db-instances --db-instance-identifier gapzero-rds \
  --query 'DBInstances[0].CACertificateIdentifier' --output text
# rds-ca-rsa2048-g1, rds-ca-rsa4096-g1, rds-ca-ecc384-g1 중 하나여야 한다.
```

다른 값이면 병합 전에 `modify-db-instance --ca-certificate-identifier rds-ca-rsa2048-g1`을 계획하거나,
이 PR의 DB TLS 커밋을 분리한다. main push 배포는 컨테이너를 바꾸기 전에 `migrate`를 먼저 돌리므로,
CA가 맞지 않으면 배포가 그 단계에서 멈추고 기존 컨테이너가 계속 서비스한다. 수동 배포는
`database_action=none`이 아니라 `inspect`로 처음 한 번 확인한다.

### 2.2 GitHub environment (H-5) — 병합 전에 반드시

저장소 Settings → Environments에 `gapzer0-report-publisher`를 만들고 Deployment branches를
`main`만 허용한다. environment subject에는 브랜치가 없으므로, 이 정책이 없으면 아무 브랜치의
push나 `workflow_dispatch`가 보고서 역할을 맡아 `evidence/trivy/*/latest.json`을 덮어쓸 수 있다.
GitHub는 없는 environment를 첫 사용 때 보호 없이 만들어 버리므로 병합 전에 만들어야 한다.

```bash
gh api repos/whs4-GapZer0/GapZer0_GRC/environments/gapzer0-report-publisher \
  --jq '{name, deployment_branch_policy}'
```

보고서 job의 OIDC subject가
`repo:whs4-GapZer0@331039235/GapZer0_GRC@1378313896:environment:gapzer0-report-publisher`가 되어,
배포 역할(`…:ref:refs/heads/main`)을 맡을 수 없다. 첫 실행이 `AssumeRoleWithWebIdentity` 거부로
실패하면 실제 subject를 확인해 스택 파라미터 `GitHubReportPublisherOidcSubject`를 맞춘다.

### 2.3 이름 충돌 (M-7, H-5)

새 고정 이름(`gapzero-backup-service`, `gapzero-github-report-publisher`, `gapzero-backup-vault`,
`gapzero-access-logs-<account>-<region>`)이 이미 있으면 bootstrap 업데이트 전체가 롤백된다.

```bash
aws iam get-role --role-name gapzero-backup-service
aws iam get-role --role-name gapzero-github-report-publisher
aws backup describe-backup-vault --backup-vault-name gapzero-backup-vault
```

### 2.4 쓰기 주체 이름 (M-9)

증적 버킷 정책은 prefix마다 쓰기 주체를 하나로 묶는다. 다음 역할 이름이 실제와 같은지 확인한다.

```bash
aws iam get-role --role-name chibbo-dev-prowler-scanner --query Role.Arn
aws iam get-role --role-name gapzero-greenbone-practice-runtime --query Role.Arn
aws iam get-role --role-name chibbo-dev-tvm-exporter --query Role.Arn
```

이름이 다르면 `ChibboProwlerScannerRoleName`·`GreenboneRuntimeRoleName`을 넘긴다. 틀리면 해당
수집기의 보고서가 갱신되지 않아 평가 불가로 바뀐다(통과로 새지는 않는다).

## 3. 적용 순서

### 3.1 즉시: 탐지 수정과 추적 (G1)

1. PR #156, #157을 병합한다. 다음 수집에서 SNS-C-01·AST-E-01·IEM-C-07·IAM-C-02·SCF-C-01이
   **개선 필요**로 바뀌는 것이 정상이다.
2. 추적 스택을 만든다.
   ```bash
   aws guardduty list-detectors --region ap-northeast-2   # 비어 있으면 EnableGuardDuty=true
   aws cloudformation deploy --region ap-northeast-2 \
     --stack-name gapzero-account-security-baseline \
     --template-file infra/aws/account-security-baseline.yml \
     --parameter-overrides EnableGuardDuty=true
   ```
   한 시간쯤 뒤 로그와 digest가 모두 전달되는지 본다. 버킷 정책은 CloudTrail 외 쓰기를 모두
   거부하므로, 둘 중 하나라도 오류면 정책을 먼저 의심한다.
   ```bash
   aws cloudtrail get-trail-status --name gapzero-management-trail \
     --query '{logging:IsLogging,delivered:LatestDeliveryTime,error:LatestDeliveryError,digest:LatestDigestDeliveryTime,digestError:LatestDigestDeliveryError}'
   ```
3. 깨진 추적을 정리한다. 관리 이벤트 추적이 둘이면 두 번째 사본부터 과금된다.
   ```bash
   aws cloudtrail get-trail-status --name cloudsec-lab-trail
   aws cloudtrail delete-trail --name cloudsec-lab-trail
   ```
4. Flow Log 전달 오류를 고친다. `Access error`는 Flow Log 역할이 로그 그룹에 쓸 권한이 없다는 뜻이다.
   ```bash
   aws ec2 describe-flow-logs --flow-log-ids fl-084ac29ef0f6d2b77 \
     --query 'FlowLogs[0].{role:DeliverLogsPermissionArn,group:LogGroupName,status:DeliverLogsStatus,error:DeliverLogsErrorMessage}'
   ```
   역할의 신뢰 정책(`vpc-flow-logs.amazonaws.com`)과 `logs:CreateLogStream`·`logs:PutLogEvents`·
   `logs:DescribeLogStreams` 권한을 확인한다. 치뽀 CDK가 만든 역할이면 콘솔에서 고치지 말고
   virtual_chibbo 스택으로 되돌린다.

### 3.2 즉시: 콘솔 MFA (H-2, H-3)

- IAM 사용자 `gapzero-platform` 등 콘솔 비밀번호가 있는 사용자: 필요 없으면
  `aws iam delete-login-profile --user-name <user>`. 사람 사용자는 Identity Center로 옮긴다.
  옮기기 전까지는 MFA 장치를 등록하게 하고, MFA 없이 거의 모든 작업을 거부하는
  `aws:MultiFactorAuthPresent` 조건 정책을 붙인다.
- IAM Identity Center → Settings → Authentication → Multi-factor authentication:
  "Every time they sign in (always-on)", 등록 장치가 없으면 로그인 시 등록 요구.
- 확인: `aws iam generate-credential-report && aws iam get-credential-report`에서
  `password_enabled=true`이면서 `mfa_active=false`인 행이 없어야 하고, IAM-C-02가 통과해야 한다.

### 3.3 즉시: 계정 수준 S3 퍼블릭 차단 (M-3)

```bash
account_id="$(aws sts get-caller-identity --query Account --output text)"
aws s3control put-public-access-block --account-id "$account_id" \
  --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
```

GRC가 이 설정을 읽으려면 virtual_chibbo의 `GapZeroReadOnlyRole`에
`s3:GetAccountPublicAccessBlock`을 추가해야 한다.

### 3.4 이번 주: bootstrap 스택과 임시 정책 (H-5, M-7, M-8, M-9)

1. 임시 정책을 먼저 찾는다. 스택 업데이트는 템플릿 밖 정책을 지우지 않는다.
   ```bash
   scripts/check-iam-role-drift.sh
   ```
   나온 정책이 읽을 수 있던 비밀(`gapzero/security-connectors` 등)은 제거 후 교체한다.
2. bootstrap 스택을 업데이트한다(변경 세트로 교체 대상이 없는지 먼저 본다).
   ```bash
   aws cloudformation create-change-set --stack-name <bootstrap-stack> \
     --template-body file://infra/aws/bootstrap.yml --change-set-name security-review-2026-10-06 \
     --capabilities CAPABILITY_NAMED_IAM --parameters <기존 파라미터 UsePreviousValue=true>
   aws cloudformation describe-change-set --stack-name <bootstrap-stack> \
     --change-set-name security-review-2026-10-06 --query 'Changes[].ResourceChange.[LogicalResourceId,Action,Replacement]'
   ```
   `Database`, `EvidenceBucket`, `WebInstance`의 `Replacement`가 `True`이면 적용하지 않는다.
3. 순서는 **(a) GitHub environment 생성(2.2) → (b) bootstrap 업데이트 → (c) 이 PR 병합**이다.
   (b)와 (c) 사이에 main에 push되면 기존 보고서 워크플로가 배포 역할의 권한 제거로 실패하고,
   (c)를 먼저 하면 보고서 역할이 아직 없어 실패한다. 앱은 멈추지 않지만 보고서가 오래되어
   INF-C-01·AST-C-06이 평가 불가가 되므로, 병합 후 `workflow_dispatch`로 두 워크플로를 다시 돌린다.
4. 확인: `scripts/check-iam-role-drift.sh`가 0으로 끝나고, INF-C-01·AST-C-06 보고서가 갱신되며,
   `aws backup list-protected-resources`에 `gapzero-rds`가 나타난다(CON-C-07). 일일 점검 스케줄
   스택을 업데이트했다면 다음 날 `aws ssm list-commands --filters key=DocumentName,value=<문서 이름>`과
   규칙의 `FailedInvocations` 지표로 실행을 확인한다.
5. 참고: `evidence/` 아래에서는 누구도 `s3:DeleteObjectVersion`을 할 수 없으므로 delete marker도
   지울 수 없다. 지워진 증적을 되살릴 때는 이전 버전을 런타임 역할로 복사한다. VersionId로 읽는
   기존 Evidence Version은 영향이 없다.

### 3.5 이번 주: Greenbone 비밀 분리 (M-10)

실습이 끝났으면 스택을 삭제하는 것이 가장 간단하다(만료 2026-10-17).
계속 쓴다면:

```bash
# 1) 전용 비밀 생성 (GMP 사용자·비밀번호·작업 ID만)
aws secretsmanager create-secret --name gapzero/greenbone-practice --secret-string \
  '{"GREENBONE_GMP_USERNAME":"…","GREENBONE_GMP_PASSWORD":"…","GREENBONE_TASK_ID":"…"}'
# 2) 스택 업데이트(역할이 이 비밀만 읽게 바뀐다)
# 3) 이미 떠 있는 인스턴스의 유닛은 UserData가 다시 돌지 않으므로 직접 바꾼다
aws ssm send-command --instance-ids <greenbone-instance> --document-name AWS-RunShellScript \
  --parameters 'commands=["sed -i s#CONNECTOR_SECRET_ID=gapzero/security-connectors#CONNECTOR_SECRET_ID=gapzero/greenbone-practice# /etc/systemd/system/greenbone-completed-report-export.service","systemctl daemon-reload"]'
# 4) gapzero/security-connectors에서 GREENBONE_GMP_* 키를 지운다
```

### 3.6 이번 주: 코드 밖 스케줄러 (I-3)

```bash
aws scheduler list-schedules --query 'Schedules[].[Name,GroupName,State,Target.Arn]'
aws events list-rules --query 'Rules[].[Name,ScheduleExpression,State]'
```

EC2 `StopInstances`를 부르는 대상이 의도한 것이면 IaC와 `infra/aws/README.md`에 넣고, 아니면 지운다.
README는 "계획된 운영 조치로만 중지"를 원칙으로 둔다.

## 4. 결정이 필요한 항목 (10월 검증 전)

- **L-3 RDS 사설 서브넷:** 지금은 기본 VPC 서브넷(공개 접근은 꺼짐)이다. 서브넷 그룹 변경은 DB
  교체가 될 수 있어 IaC 한 줄로 바꾸지 않는다. 사설 서브넷 그룹 생성 → 스냅샷 복원 → 엔드포인트
  전환 순서의 별도 작업으로 계획한다.
- **L-4 IMDS:** 호스트 hop limit 2는 API 컨테이너가 인스턴스 역할을 쓰기 위한 설정이라, 1로 내리면
  API가 멈춘다. 프록시·프런트엔드 컨테이너만 IMDS를 못 쓰게 하려면 Docker 네트워크 분리와
  `DOCKER-USER` 체인 규칙이 함께 필요하며, 운영 호스트에서 검증한 뒤 배포 문서에 넣는다.
- **L-5 env 비밀:** AI 키는 비활성 상태라 현재 값이 없다. 활성화 전에 env 파일 대신 읽기 전용
  파일 마운트로 바꾼다.
- **M-9 객체 잠금:** 기존 증적 버킷에 CloudFormation으로 객체 잠금을 켜면 교체 위험이 있어
  이 PR에는 넣지 않았다. 버킷 기본 보존 규칙은 `exports/`(1일 만료)에도 적용되므로, 기본 규칙
  대신 Evidence Version 객체별 보존 기간을 쓰는 방식을 정한 뒤
  `aws s3api put-object-lock-configuration`으로 켜고 템플릿에 반영한다.
- **I-2:** `GapZeroReadOnlyRole`은 계정 전체 읽기다. GRC와 치뽀를 다른 계정으로 나누는 장기 과제로 둔다.

## 5. 검증 기준

| 지표 | 확인 방법 |
| --- | --- |
| GRC 거짓 통과 0 | `PYTHONPATH=BE python3 -m unittest BE.tests.test_false_pass_regressions` (결함 심은 픽스처) |
| Critical·High 미해결 0 | 항목별 재점검 + GRC IAM-C-02·IEM-C-07·SNS-C-01 통과 |
| 멀티리전 관리 추적 1개 전달 성공 | `aws cloudtrail get-trail-status --name gapzero-management-trail` 의 `IsLogging`, `LatestDeliveryTime`; GRC IEM-C-07 통과 |
| MFA 없는 콘솔 로그인 0 | 자격 증명 보고서, IdC MFA 설정, GRC IAM-C-02 통과 |
| 재발 감지 자동화 | `EnableConfigRules=true` 후 Config 규칙 준수 상태 |
| 코드 밖 리소스 0 | `scripts/check-iam-role-drift.sh`, 스택 드리프트 감지 |
| IaC 회귀 | `PYTHONPATH=BE python3 -m unittest BE.tests.test_infrastructure_hardening` |
