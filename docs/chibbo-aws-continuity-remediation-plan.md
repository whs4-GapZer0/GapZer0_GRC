# 치뽀 AWS 보안 결함 및 CON-C-01 연속성 후속 실행 계획

작성일: 2026-10-03 (KST)
범위: 설계·검증·증적 계획과 2026-10-03 AWS Backup 배포 기록. 이 문서 자체는 AWS, GitHub, Secrets Manager, SSM, Drive 변경이나 원격 명령의 승인 근거가 아니며, 실제 배포는 별도의 사용자 승인을 받아 수행했다.

## 1. 현재 기준과 판정 원칙

### 2026-10-03 실제 배포 기록 — AWS Backup만

사용자 승인에 따라 서울 리전의 Chibbo PostgreSQL DB instance 한 대에만 AWS Backup 구성을 배포했다. 기존 `Environment=dev` 태그와 별개로, 선택 범위를 고정하기 위해 `GapZer0:BackupScope=chibbo-rds-continuity-7d` 태그를 대상 DB에 추가했다. 이 태그와 리소스 유형 `RDS`의 **정확 일치**만을 조건으로 사용했으므로 다른 RDS는 이 계획에 포함되지 않는다.

* 계획 `chibbo-rds-continuity-7d`, 규칙 `rds-pitr-7d`, Default vault, `AWSBackupDefaultServiceRole`을 생성했다.
* 규칙은 Asia/Seoul 기준 매일 00:30, PITR 지속 백업 활성화, 보존 7일이다. 교차 리전/계정 복사, 논리적 air-gapped vault, 멀웨어 스캔, 백업 인덱스와 고객 관리 KMS 키는 이 변경에 포함하지 않았다.
* 리소스 선택 `chibbo-rds-pitr-7d-selection`이 생성된 것은 확인했다. 그러나 생성 직후 AWS Backup의 protected resources와 backup jobs는 모두 0건이었다. available continuous recovery point, 성공 job, RPO 1시간은 아직 증명되지 않았다.

따라서 `AWS-CON-001`은 이 기록만으로 `passed`가 되지 않으며, 6절의 운영 증거가 수집될 때까지 **`failed` 유지(개선 진행 중)** 로 판정한다. IAM MFA, 공용 SSH/RDP, NACL, collector 설정 키, SSM 제어는 이 배포 범위에 포함하지 않았고 기존 판정도 바꾸지 않는다.

다음은 현재 제공된 실제 결함이다. 수집기 설정·권한·네트워크가 없다는 사실은 `inconclusive`(평가 불가)이지만, 이미 확인된 잘못된 구성 자체를 `passed` 또는 단순 `inconclusive`로 바꾸는 근거가 아니다.

| ID | 확인된 사실 | 현재 원시 판정 | 즉시 보존할 증적 |
| --- | --- | --- | --- |
| AWS-IAM-001 | `hkksi`, `jae-yoonlee`, `nadoara00`, `say0`에 MFA가 등록되지 않음 | `failed` | IAM Credential Report 원본 해시·수집 UTC·사용자별 `mfa_active` 값 |
| AWS-NET-001 | `launch-wizard-1/2` 보안 그룹에 인터넷 전체의 22/3389 인바운드가 있음 | `failed` | SG ID·규칙 ID/포트·CIDR·수집 UTC |
| AWS-NET-002 | 두 NACL이 인터넷 전체의 22/3389 인바운드를 허용함 | `failed` | NACL ID·우선순위·방향·프로토콜·포트/CIDR·수집 UTC |
| AWS-CON-001 | RDS는 7일 네이티브 자동백업만 사용하며 AWS Backup에 등록되지 않음 | `failed`인 위험·개선 항목 | RDS ARN/식별자·자동백업 보존일·AWS Backup 보호 리소스 미존재·수집 UTC |
| AWS-CON-002 | `CONTINUITY_EXPECTED_ASSETS`, `CONTINUITY_RPO_HOURS`가 없음 | `inconclusive`인 증적 준비도 결함 | 설정 키 존재 여부만(값·비밀은 저장하지 않음), collector 오류와 UTC |

`AWS-CON-001`과 `AWS-CON-002`는 서로 다른 상태다. 현재 코드는 전자(RDS 네이티브 자동백업)를 읽지 못하고 후자의 설정 누락만 `inconclusive`로 낸다. 따라서 개선대장에는 지금 `AWS-CON-001=failed`를 기록하고, 자동 수집 결과에는 설정·권한 준비 전까지 `inconclusive`를 남긴다. 집계 화면은 **확인된 failed가 하나라도 있으면 failed를 우선**해야 한다.

판정은 아래 네 값으로 분리한다.

| 값 | 의미 | 금지 사항 |
| --- | --- | --- |
| `failed` | 기준이 선언된 뒤 실제 MFA 부재, 공용 관리 포트, 보호/복구 시점 부재, 실패한 job, RPO 초과가 관측됨 | 수집 실패를 이유로 삭제·통과 처리 금지 |
| `inconclusive` | 자산/RPO 기준 미설정, 권한 거부, API/네트워크 오류, 지원되지 않는 RDS 배포 유형 | `passed`로 대체 금지 |
| `passed` | 해당 시점의 모든 필수 원시 검사가 통과하고 증적이 완전함 | 복구 훈련을 자동으로 통과로 추정 금지 |
| `approved_exception` | 원시 `failed`에 기한 있는 독립 위험승인이 연결됨 | 원시 관측값을 `passed`로 수정 금지 |

`approved_exception`은 통제/개선 항목의 **roll-up 상태**다. 원시 AWS 관측과 최초 `failed` Test Run, 대상 ARN/규칙, 승인 전자기록은 그대로 보존한다.

## 2. 결함별 책임·조치·재검증·예외 수용 기준

담당자는 역할이며 개인·조직 명칭은 변경관리에서 확정한다. 동일인이 조치자와 최종 위험승인자가 될 수 없다.

| 결함 | 책임자 | 조치 계획 | 재검증 및 `passed` 기준 | 허용 가능한 예외 기준 |
| --- | --- | --- | --- | --- |
| `AWS-IAM-001` (4명 MFA) | 각 계정 소유자 + IAM 관리자; 보안 통제 소유자가 검증 | 콘솔 접근을 유지하면 사용자별 MFA 등록·로그인 시험. 콘솔이 불필요한 계정이면 password/콘솔 접근을 제거하고 임시 역할·IAM Identity Center 또는 워크로드 역할로 전환. 장기 access key도 별도 회수/검토한다. | 새 Credential Report에서 해당 콘솔 사용자 모두 `mfa_active=true`, 또는 콘솔 password가 비활성화된 것이 확인되고 수집 시각·보고서 해시가 저장됨. IAM-C-02의 사용자별 원시 결과가 `passed`. | 사람 계정의 console MFA 미등록은 예외 대상이 아니다. 기술적으로 전환 중인 계정만: console password 비활성화, 소유자·대체 인증 경로·종료일(최대 30일)·보상통제·보안 책임자 승인까지 모두 있어야 한다. 원시 MFA finding은 남고 roll-up만 `approved_exception`이다. |
| `AWS-NET-001` (SG) | 플랫폼/네트워크 소유자; 서비스 소유자가 영향 검증 | `launch-wizard-1/2`의 `0.0.0.0/0`, `::/0` TCP 22/3389을 제거. 운영 접속은 SSM 또는 VPN/고정 egress CIDR·bastion에서만 허용하고, 필요한 HTTPS 공개 규칙과 관리 규칙을 분리한다. | `DescribeSecurityGroups` 재수집에서 어떤 인바운드 규칙도 인터넷 전체에 22/3389(또는 이를 포함하는 all-port 범위)를 허용하지 않음. 연결성은 허용 경로에서만 별도 smoke test하고, change ID와 전후 규칙 diff를 증적으로 연결. | 인터넷 전체의 22/3389은 예외 불가. 긴급 기간에도 source CIDR을 특정하고, 대상·사업 영향·만료(최대 72시간)·Flow Logs 감시·서비스 소유자 및 보안 책임자 승인이 있어야 한다. 기술 판정은 제한 CIDR로 바뀌면 `passed`; 더 넓은 위험이 남으면 독립 finding/예외로 기록한다. |
| `AWS-NET-002` (NACL) | 플랫폼/네트워크 소유자; 보안 통제 소유자가 rule-order 검토 | 두 NACL의 공용 22/3389 allow를 삭제하거나 그보다 앞선 명시 deny와 정상 반환 트래픽 규칙을 설계한다. NACL은 stateless이므로 SG·route·NACL을 함께 검토한다. | rule-number 순서로 평가한 `DescribeNetworkAcls` 결과가 IPv4/IPv6 인터넷 전체에서 22와 3389을 허용하지 않음. 애플리케이션 정상 반환 트래픽 시험, NACL diff, Flow Logs 표본을 보존. | 인터넷 전체 관리 포트 허용은 예외 불가. 임시 운영 접근이 필요하면 NACL/SG 양쪽의 출발지 제한과 만료(최대 72시간), Flow Logs 경보, 승인·롤백 계획이 있어야 한다. NACL 단독으로 실제 도달 가능성을 주장하지 않는다. |
| `AWS-CON-001` (AWS Backup 미등록) | DB 소유자 + 백업/플랫폼 소유자; 연속성 통제 소유자가 수용 | 3절의 의사결정 게이트를 통과하면 AWS Backup 연속 백업을 도입하고 RDS를 명시 태그로 선택한다. 동시에 4절의 RDS 읽기 수집기를 만든다. | AWS Backup 채택 시: 대상 RDS가 보호 리소스·사용 가능한 continuous recovery point로 나타나고, 1시간 RPO와 성공 job 조건을 모두 만족. RDS 수집기 결과와 복구훈련 증적까지 연결. | AWS Backup을 당장 채택하지 않는 선택은 `passed`가 아니다. 1시간 RPO의 RDS 네이티브 증거, 보존기간 승인, 정기 PITR 훈련, 미도입 이유·대체 보상통제·만료(최대 90일), DB/보안/연속성 책임자의 분리 승인이 있어야만 `approved_exception`이다. |
| `AWS-CON-002` (기준값 미설정) | GapZer0 connector 소유자 + 연속성 통제 소유자 | 자산 정본과 복구 목표를 승인하고 설정 키를 운영 secret에 입력한다. 값은 코드·로그·브라우저 응답에 노출하지 않는다. | 키가 파싱되고, 모든 선언 자산이 수집되며, `CONTINUITY_RPO_HOURS=1`로 결정 경계 테스트가 통과. 설정 누락 `inconclusive`가 사라짐. | 이 항목은 단기 준비 예외만 가능: 소유자·완료일(최대 14일)·수동 일일 증적·자동 결과가 `inconclusive`임을 명시한다. `passed`나 `failed` 삭제의 근거는 아니다. |

## 3. AWS Backup 도입안과 RDS 자동백업 수집기 확장안

### 비교와 권고

| 선택지 | 확인·보장하는 것 | 장점 | 한계/변경 위험 | 결정 |
| --- | --- | --- | --- | --- |
| A. AWS Backup 계획 도입 | 중앙 plan/vault/job/보호 리소스, RDS continuous backup/PITR, 선택적 snapshot copy | 자산 선택·보존·vault·권한을 일관되게 관리하고 현 수집기와 바로 연결 가능 | RDS continuous mode는 AWS Backup이 네이티브 자동백업 보존/창을 관리한다. RDS Multi-AZ **cluster**에는 PITR continuous backup을 지원하지 않으며, continuous backup을 타 리전/계정으로 복사하면 snapshot이 되어 PITR은 유지되지 않는다. 운영 변경·비용·복구 시험이 필요하다. | **승인 후 도입** |
| B. RDS 자동백업 collector 확장 | 현재 RDS의 보존일·PITR watermark(`LatestRestorableTime`)·배포 상태·태그 범위 | AWS 변경 없이 실제 7일 상태와 RPO를 즉시 사실대로 측정. AWS Backup 채택 여부와 무관하게 계속 유효 | vault/중앙 거버넌스/복제/복원 가능성을 만들지 않는다. 메타데이터 pass만으로 데이터 복원성은 증명하지 못함 | **즉시 구현** |

권고 순서는 **B를 먼저 구현하여 현 상태를 `failed`/`inconclusive`/`passed`로 정확히 관찰하고, A는 별도 변경승인 후 도입**이다. A가 승인·배포된 후에도 B를 제거하지 않는다. `LatestRestorableTime`은 1시간 RPO의 직접 증거이고 AWS Backup 관측은 중앙 보호·job 상태의 증거이므로 서로 보완한다.

RDS 자동백업은 retention 1~35일로 구성할 수 있고, RDS는 transaction log를 약 5분마다 업로드하며 `DescribeDBInstances.LatestRestorableTime`으로 현재 복원 가능 시각을 제공한다. 그러므로 “7일” 자체만으로 1시간 RPO 통과를 주장할 수 없고, 매 수집 시각의 timestamp 차이를 확인해야 한다. [RDS PITR](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html), [RDS 보존기간](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_WorkingWithAutomatedBackups.BackupRetention.html)

### A. AWS Backup 계획의 승인 전 설계안

1. **호환성·범위 확인:** 실제 RDS가 DB instance인지 Multi-AZ DB cluster인지, 리전, engine, RDS 상태, 기존 retention·backup/maintenance window, RDS ARN을 읽기 전용으로 기록한다. Multi-AZ *cluster*이면 AWS Backup continuous/PITR 옵션을 선택하지 않고 snapshot/대체 설계를 재결정한다.
2. **명시적 선택:** 승인된 전용 연속성 태그와 자산정본을 모두 만족하는 **RDS DB instance만** 선택한다. “모든 지원 자원” 선택은 금지한다. AWS Backup은 type/ARN/tag selection을 제공하며 복수 태그는 AND로 동작한다. 2026-10-03의 단일 대상 배포는 기존 `Environment=dev`와 구분되는 `GapZer0:BackupScope=chibbo-rds-continuity-7d` 정확 일치 조건을 사용했다. 다른 자산을 추가할 때는 이 전용 태그와 승인된 매칭 ARN 목록을 다시 검토해야 한다. [AWS Backup resource selection](https://docs.aws.amazon.com/aws-backup/latest/devguide/assigning-resources.html)
3. **보호 규칙:** 기본안은 continuous backup retention을 현 정책 이상(최소 7일, 최종 보존일은 BIA 승인)으로 정하고, `CONTINUITY_RPO_HOURS=1`의 준수는 복구 시점으로 판단한다. 장기 보관·타 계정/리전 DR은 별도 periodic snapshot/copy rule로 설계한다. continuous copy는 snapshot이 되어 PITR을 제공하지 않는다는 제약을 문서화한다. [AWS Backup PITR](https://docs.aws.amazon.com/aws-backup/latest/devguide/point-in-time-recovery.html), [feature availability](https://docs.aws.amazon.com/aws-backup/latest/devguide/backup-feature-availability.html)
4. **vault·암호화·분리:** 전용 backup vault, 보존 정책, 복원 권한과 분리된 customer-managed symmetric KMS key를 설계한다. vault/KMS 관리권한, Backup service role, 복원 실행 역할을 분리하고 `iam:PassRole`은 `backup.amazonaws.com`에만 제한한다. RDS의 소스 암호화 상속 여부와 copy destination key policy를 실제 engine/복제 설계로 검토한다. [Backup vault configuration](https://docs.aws.amazon.com/aws-backup/latest/devguide/plan-options-and-configuration.html), [Backup encryption](https://docs.aws.amazon.com/aws-backup/latest/devguide/encryption.html)
5. **전환 변경:** change ticket에는 전후 retention/window, 예상 service 영향, rollback, 비용, 첫 successful backup 확인 기준을 포함한다. AWS Backup이 RDS continuous backup을 관리하면 RDS native automated-backup의 retention/window 제어권이 AWS Backup으로 이동한다. 활성화/비활성화 전환에는 중단 가능성이 있으므로 maintenance window에서만 실행한다. [RDS on AWS Backup](https://docs.aws.amazon.com/aws-backup/latest/devguide/rds-backup.html)
6. **운영 수용:** 최초 continuous recovery point가 `Available`, 대상 RDS가 protected resource, job이 성공, 실패/중단 job 없음, 1시간 RPO 충족, 6절의 복원훈련 증적 연결이 모두 충족될 때만 A 경로의 `passed`를 허용한다.

### B. RDS collector 확장 계약

기존 `CONTINUITY_EXPECTED_ASSETS`와 `CONTINUITY_RPO_HOURS`는 유지하되, 자산별 보호 방식을 표현할 수 있게 versioned JSON 설정을 추가한다. 값은 기존 `gapzero/security-connectors` secret에서만 읽고, 코드·테스트 fixture·로그에는 실제 ARN/식별자/비밀을 넣지 않는다.

```json
{
  "CONTINUITY_RPO_HOURS": "1",
  "CONTINUITY_EXPECTED_ASSETS": "[\"arn:aws:rds:<region>:<account>:db:<db-id>\"]",
  "CONTINUITY_RDS_EXPECTED_INSTANCES": "[{\"arn\":\"arn:aws:rds:<region>:<account>:db:<db-id>\",\"backup_mode\":\"aws_backup_continuous\",\"min_retention_days\":7}]"
}
```

`backup_mode`는 `native_rds` 또는 `aws_backup_continuous`만 허용한다. 새 구현은 `aws_backup_continuous` 자산만 기존 AWS Backup expected-resource 집합에 전달하고, `native_rds` 자산은 RDS 관측으로만 평가한다. 그렇지 않으면 native 선택 자산을 현 AWS Backup collector가 거짓 `failed`로 만들기 때문이다. native 선택은 AWS Backup 미등록을 pass로 바꾸는 우회가 아니다. 위 2절의 별도 예외 승인 또는 AWS Backup 채택 결정이 있어야 하며, 수집기는 그 선택과 실제 상태의 일치를 기록한다.

RDS 수집기는 `DescribeDBInstances` 및 필요 시 `DescribeDBInstanceAutomatedBackups`, `ListTagsForResource`만 호출한다. 각 자산에 대해 ARN/식별자, DB 상태·배포 유형, backup retention day, `LatestRestorableTime`, UTC 수집시각, `pitr_lag_seconds`, tag match, configured backup mode만 저장한다. endpoint, master secret, connection string, 데이터 행, access token은 수집·로그·증적으로 금지한다.

RDS 메타데이터의 `technical_judgment`와 CON-C-01의 `compliance_rollup`을 의도적으로 분리한다. `native_rds`에서 retention/PITR가 정상이어도 그것은 **네이티브 백업 증거가 최신**이라는 뜻일 뿐 `AWS-CON-001`을 종결하지 않는다. 이 사업의 현재 목표에서는 AWS Backup을 사용하지 않는 선택은 승인 예외 경로이며, exception 없는 native 기술 통과는 CON-C-01을 `failed`로 유지한다.

| RDS 관측 규칙 | 원시 판정 |
| --- | --- |
| 선언 자산이 없거나 JSON/RPO가 잘못됨; API 권한·네트워크 오류; 미지원 DB deployment | `inconclusive` |
| 선언한 DB가 실제 목록에 없음; retention=0 또는 승인 최소일 미만; `LatestRestorableTime` 없음; `pitr_lag_seconds > 3600`; 선택한 AWS Backup plan에 보호 리소스/available recovery point가 없음; 필수 Backup/Restore job 실패 | `failed` |
| 모든 선언 자산이 발견되고 retention 충족, `pitr_lag_seconds <= 3600`, 그리고 `aws_backup_continuous`라면 AWS Backup 보호·job·recovery point 조건도 충족 | 자산별 `technical_judgment=passed` |
| `aws_backup_continuous` 선택이고 모든 자산의 technical 조건·AWS Backup 조건·복구훈련 요약이 충족 | `compliance_rollup=passed` |
| `native_rds` 선택이고 AWS Backup 미도입 예외가 없거나, 필수 필드가 빠졌거나, 만료됨 | `compliance_rollup=failed` |
| `native_rds` 선택이고 2절의 1시간 RPO·정기 PITR 훈련·보상통제·독립 승인·만료 조건을 모두 만족 | `compliance_rollup=approved_exception` |

이 계약은 AWS Backup만 조회하는 현 구현(`continuity_physical.py`)의 공백을 메운다. 현 구현은 설정 오류를 `inconclusive`, AWS Backup에서 누락된 declared ARN·실패 job·RPO 초과를 `failed`로 처리하지만 RDS API/PITR은 읽지 않는다. 새 collector도 **읽기 전용**이며 `RestoreDBInstanceToPointInTime`, backup 생성/삭제, 설정 수정 권한은 절대 포함하지 않는다.

## 4. 최소 권한 역할과 SSM 감사 실행 기준

### 수집기 역할: `GapZeroChibboContinuityReadRole` (초안)

* AWS Backup: 현 collector에 필요한 `backup:ListProtectedResources`, `backup:ListBackupJobs`, `backup:ListRestoreJobs`, `backup:ListRecoveryPointsByResource`; plan 검증을 구현할 경우에만 `backup:GetBackupPlan`, `backup:GetBackupSelection`, `backup:ListBackupSelections`, `backup:DescribeBackupVault`를 추가한다.
* RDS: `rds:DescribeDBInstances`, 필요 시 `rds:DescribeDBInstanceAutomatedBackups`, `rds:ListTagsForResource`만 허용한다. RDS Describe 계열은 resource-level ARN 제약을 지원하지 않으므로 `Resource:"*"`가 필요할 수 있다. 대신 `aws:RequestedRegion`을 실제 단일 리전으로 제한하고, 코드·설정의 declared ARN membership 검증, 별도 read-only role, short STS session과 CloudTrail로 범위를 보완한다. [RDS service authorization](https://docs.aws.amazon.com/service-authorization/latest/reference/list_rds.html)
* 설정: 정확히 `gapzero/security-connectors-*`의 `secretsmanager:GetSecretValue`만, KMS 복호화는 그 secret의 CMK에만 필요 시 허용한다. 장기 access key, write API, restore API, `iam:*`, broad `secretsmanager:*`는 금지한다.
* 계정이 분리된 경우 runtime 역할은 external ID 조건이 붙은 대상 read role만 `sts:AssumeRole`한다. 대상 역할은 secret을 읽지 못하게 한다.

### SSM 실행 역할과 문서

수집기 또는 승인된 복구 검증을 `gapzero-web`에서 실행해야 할 경우, SSH·port forwarding·임의 shell은 증적으로 사용하지 않는다.

| 층 | 강제 기준 |
| --- | --- |
| 실행자 역할 | 특정 custom Command document의 정확한 ARN과 고정 version만 `ssm:SendCommand`; `ssm:GetDocument`, `ListCommands`, `ListCommandInvocations`만 읽기 허용. target EC2 instance ARN에는 `ssm:resourceTag/GapZer0AuditTarget=true` **및** `ssm:resourceTag/Environment=chibbo-prod` 조건을 모두 적용한다. `StartSession`, `AWS-RunShellScript`, 모든 AWS-managed shell 문서, 임의 commands 파라미터는 명시적으로 허용하지 않는다. |
| custom 문서 | source-controlled schema 2.2, Linux precondition, parameterless가 원칙. 허용 명령은 (1) version-pinned GapZer0 read-only collector 실행, (2) JSON schema 검사, (3) 민감값을 제거한 결과 해시/상태 출력뿐이다. `curl`, package install, service start/stop, file 삭제, DB DDL/DML, credential 출력, `eval`, user supplied command를 금지한다. 문서 version/hash는 change ticket에 고정한다. 문자열 parameter가 불가피하면 allow-list enum·`allowedPattern`·`interpolationType: ENV_VAR`를 사용하고 최신 SSM agent를 사전 확인한다. [SSM document parameters](https://docs.aws.amazon.com/systems-manager/latest/userguide/documents-syntax-data-elements-parameters.html) |
| managed node 역할 | SSM core 외에는 정확한 CloudWatch log group으로의 output write 및/또는 전용 S3 prefix로의 output write만 허용. log group/bucket 생성, 광범위 S3, secret read, restore 권한을 주지 않는다. |
| CloudWatch Logs | 사전 생성한 log group에 retention을 설정하고, symmetric CMK로 암호화한다. KMS key policy는 해당 log group ARN encryption context와 `kms:ViaService=logs.<region>.amazonaws.com`으로 좁힌다. stdout/stderr 전체를 output으로 보낼 경우 비밀값을 명령·환경·출력에 두지 않는다. [CloudWatch Logs KMS encryption](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/encrypt-log-data-kms.html) |
| S3 증적 복사 | 전용 bucket/prefix, SSE-KMS default encryption과 bucket policy로 같은 CMK를 강제한다. SSM node 역할은 그 prefix에만 write하고, evidence reader는 별도 역할로 분리한다. |
| 실행 증적 | CloudTrail `SendCommand`, command ID, 실행자 role ARN, document version/hash, target IDs와 두 tag, invocation final status, CloudWatch log link/KMS key ID, S3 object version·hash를 Test Run에 연결한다. 비밀은 SSM command text/parameter에 넣지 않는다. |

AWS는 tag 조건으로 Run Command target을 제한하는 IAM 방식을 지원한다. tag 불일치 target은 `AccessDenied`여야 하며, 이것도 정책 검증 test case로 보관한다. [Run Command target restrictions](https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command-setting-up.html)

## 5. 테스트와 재검증 게이트

### 코드·정책 계약 테스트 (외부 변경 없음)

1. **기존 실패 회귀:** IAM credential-report fixture에서 네 사용자 `mfa_active=false`가 각각 `failed`; SG/NACL fixture에서 `0.0.0.0/0`/`::/0` 22, 3389, all-port rule이 `failed`; API/권한 오류는 `inconclusive`임을 고정한다.
2. **RDS collector unit tests:** fixed UTC clock으로 `LatestRestorableTime`이 3,600초 이하면 technical pass, 3,601초면 technical fail, retention 0/부족·timestamp 없음·asset missing·AWS Backup required인데 unprotected/failed job이면 fail, malformed setting/AccessDenied/pagination incomplete/미지원 cluster이면 inconclusive을 검증한다. `native_rds`의 good retention/PITR은 technical pass여도 (a) 예외 없음, (b) 필수 필드 누락, (c) 만료 예외이면 roll-up failed, (d) 유효한 독립 승인 예외일 때만 roll-up approved_exception이라는 test를 추가한다. 실제 AWS SDK의 write/restore method가 호출되지 않는 assert도 넣는다.
3. **AWS Backup 회귀:** 기존 `ListProtectedResources`, backup/restore job, recovery point, incomplete pagination tests를 유지하고 RPO 값을 24시간뿐 아니라 1시간 경계로 추가한다.
4. **정책 정적 테스트:** 역할 정책에 허용 목록 밖 action(`rds:Restore*`, `backup:Start*`, `ssm:StartSession`, `ssm:SendCommand`의 wildcard document)이 없고, SSM의 document ARN/version과 두 target tag 조건, CloudWatch/S3/KMS resource ARN 조건이 존재하는지 검사한다.
5. **문서 검증:** custom SSM document의 명령을 parse하여 allow-list 외 token과 parameterized shell이 없는지, text에 secret value/placeholder가 없는지 검사한다.

### 읽기 전용 운영 재검증 순서 (향후 별도 승인 시)

1. 수집 역할로 account/region, RDS deployment type, RDS ARN/태그, retention, `LatestRestorableTime`, AWS Backup protected-resource/job/recovery-point metadata를 읽는다.
2. `pitr_lag_seconds = collected_at_utc - LatestRestorableTime_utc`를 계산한다. `<= 3,600`만 RPO 1시간 통과다. RDS의 약 5분 transaction-log cadence는 1시간 기준의 면제가 아니다.
3. IAM/SG/NACL을 같은 수집 cycle에서 재조회하고 전후 원시 결과·source response hash·collector commit SHA를 Test Run에 저장한다.
4. 임시 예외가 있으면 2절의 모든 승인 필드를 machine-checkable하게 연결한다. 만료 또는 조건 불일치 시 roll-up은 자동으로 `failed`로 되돌린다.

### 복구훈련은 별도 변경 승인

메타데이터 pass는 복구 가능성·RTO를 증명하지 않는다. 분기별(또는 BIA가 정한 주기) drill은 별도 CAB/변경승인에서만 다음을 수행한다: 원본을 덮어쓰지 않는 고유한 격리 RDS target으로 지정 시점 PITR restore → `available` 대기 → 사전 정의한 read-only 데이터/애플리케이션 integrity check → 실제 RTO·restore point·결과·로그 hash 기록 → 승인된 정리 절차로 test resource 폐기. PITR restore는 새 DB instance를 만들기 때문에 현재 문서의 no-write 범위 밖이다. [RDS point-in-time restore](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html)

## 6. 완료 판정과 산출 증거

각 finding은 아래 두 종결 중 하나만 가능하다.

| 종결 | 필요 증거 | 허용되지 않는 근거 |
| --- | --- | --- |
| `failed → passed` | remediation change ID, 전후 immutable observation, 재수집 UTC/collector SHA, 모든 대상의 technical pass, CON-C-01은 1시간 RPO + 보호 방식 조건 + 가장 최근 승인 복구훈련 요약 | “설정은 바꿨다”는 주장, backup job 하나, 화면 캡처만으로 종결 |
| `failed → approved_exception` | 원시 failure 참조, 자산/규칙 범위, business justification, 보상통제와 점검 주기, 소유자·조치자·독립 보안/위험 승인자, start/end(상기 최대기한 이내), 재검토일, rollback/remediation plan | 무기한 승인, 조치자 단독 승인, raw finding 삭제, `passed`로 재기록 |

`AWS-CON-002` 같은 증적 준비도 결함이 끝나도, 이미 기록된 `AWS-CON-001` 또는 네트워크/IAM failed를 자동 종결하지 않는다. 반대로 하나의 API 오류도 real failure를 `inconclusive`로 덮지 않는다.

## 7. 구현 순서와 권한 경계

1. **P0 — 변경 없이:** 위 네 real failure를 개선대장/Test Run에 원시 증거와 함께 등록하고, owner·기한·exception form을 배정한다. RDS 자산정본, 1시간 RPO, 최소 retention, deployment type을 승인한다.
2. **P1 — 로컬 코드·테스트:** RDS read-only collector, versioned settings validation, 1시간 RPO 경계 test, policy/document static test를 PR로 구현·독립 리뷰한다. 기존 `CON-C-01` hybrid checklist의 design/RPO, recovery test, failure remediation 질문과 연결한다.
3. **P2 — 읽기 전용 검증:** 허가된 최소권한 role/SSM custom document가 배포된 뒤에만 5절의 운영 재검증을 한다. 여전히 config/API 문제가 있으면 `inconclusive`로 기록하고 권한/네트워크 보강 이슈를 만든다.
4. **P3 — AWS 변경 승인:** DB·보안·연속성·비용 소유자가 AWS Backup plan, tag selection, vault/KMS, retention, copy/DR, maintenance-window 영향과 rollback을 서면 승인한다. 이 문서 자체는 그 승인이 아니다.
5. **P4 — 변경 후 검증:** 첫 available continuous recovery point, 1시간 RPO, job 상태, vault/KMS/role, SSM 로그 보호를 재검증한다. 정기 restore drill 결과가 도착할 때까지 recovery readiness는 부분 증거로 표시한다.

## 8. 저장소 근거

* [`continuity_physical.py`](../BE/gapzero/verification/connectors/continuity_physical.py)는 현재 AWS Backup list API만 읽고, 누락/실패/오래된 recovery point는 `failed`, 설정·API 오류는 `inconclusive`로 처리한다. RDS `DescribeDBInstances`/PITR 수집 경로는 없다.
* [`test_continuity_physical_connectors.py`](../BE/tests/test_continuity_physical_connectors.py)는 read-only AWS Backup 호출과 오류 상태를 시험하지만 24시간 fixture만 있으며 1시간 RPO/RDS 자동백업 test는 없다.
* [`live.py`](../BE/gapzero/verification/live.py)는 IAM MFA 및 공용 SSH/RDP를 실제 `failed`로 만들며, `CON-C-01`을 현 AWS Backup/Azure Backup collector에 연결한다.
* [`runtime_settings.py`](../BE/gapzero/verification/connectors/runtime_settings.py)는 `SECURITY_CONNECTOR_SECRET_ID`의 JSON과 환경값만 병합하며 두 continuity 설정에 default를 두지 않는다.
* [`bootstrap.yml`](../infra/aws/bootstrap.yml)는 현 runtime에 AWS Backup read와 IAM/SG read는 주지만 RDS inspection 권한과 audited SSM Command document는 제공하지 않는다.
