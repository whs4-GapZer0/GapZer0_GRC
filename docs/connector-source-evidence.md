# 연동 원본 증적 (Connector source evidence)

Test & Review 스냅샷에는 수집기가 내린 판정과 요약만 저장되고, 판정의 근거가 된 제공자 원본은 저장되지 않습니다.
심사원이 "원본을 보여 달라"고 하면 제공자를 다시 조회해야 하는데, 그 사이 상태가 바뀌어 당시 값을 재현할 수 없습니다.
이 문서는 연동 원본을 GRC Evidence Version으로 보관하는 방식과, 사내 관리 화면에 연동 소스를 표시하는 방식을 설명합니다.

## 무엇을 저장하나

| 구분 | 대상 | 저장 방식 |
| --- | --- | --- |
| 보고서형 연동 | AWS IAM Credential Report (구현), Prowler, Greenbone, Trivy, GitHub 알림, AWS Backup 작업 목록 (다음 단계) | 원본 바이트 + 수집 증명 정보를 Evidence Version으로 저장 |
| 로그형 연동 | CloudTrail, VPC Flow Logs, Wazuh alert, Microsoft Graph 로그인 기록 | 원본은 복사하지 않음. 스냅샷에 조회 조건·기간·건수·대표 ID를 남기고, 원본은 원천 시스템에서 보관(2.9.4 로그 및 접속기록 관리 대상) |

로그 원본을 복사하지 않는 이유는 양이 많고 개인정보가 섞여 있어 최소 수집 원칙과 충돌하기 때문입니다.

## AWS IAM Credential Report

`BE/gapzero/verification/connector_evidence.py`, worker가 스냅샷 수집 직전에 실행합니다.

- **원본**: AWS가 반환한 CSV 바이트를 그대로 `text/csv`로 저장합니다. SHA-256은 서버가 계산하며, IAM-C-03 관찰값의 `credential_report_sha256`과 같은 값입니다.
- **수집 증명 정보** (Evidence Version `metadata`):
  - `aws_account_id`, `collector_principal_arn`: STS `GetCallerIdentity` 결과
  - `provider_api`: `iam:GenerateCredentialReport, iam:GetCredentialReport`
  - `source_generated_at`: AWS의 `GeneratedTime`
  - `collected_at`, `content_fingerprint`, `row_count`, `storage_version_id`
- **자산 단위**: 조직 범위(instance) × AWS 계정마다 하나. 제목은 `AWS IAM Credential Report`, 분류는 `confidential`.
- **버전**: 원본 바이트가 바뀔 때만 새 버전을 만듭니다. AWS는 보고서를 최대 4시간에 한 번 재생성하므로 1시간에 한 번만 조회합니다.
- **조회 이력**: 조회할 때마다(내용이 같아도) `evidence.source_checked` 감사 이벤트를 남겨 지속적으로 확인했다는 기록을 보존합니다.
- **연결**: 최신 스냅샷이 `AWS IAM Credential Report` 또는 `Google Drive personnel · AWS IAM` 소스를 사용한 통제(IAM-C-01, IAM-C-02, IAM-C-03 등)에 rolling 연결합니다.
- **판정 연결**: 다음 스냅샷의 Test Run에 `test_run_evidence(purpose='source_document')`로 해당 버전을 고정하고, 스냅샷 JSON의 `source_evidence_version_ids`에도 기록합니다.
- **감사 패키지**: 연동 증적은 Test Run으로 판정되므로 감사 패키지에서 확인된 증적으로 선정되고, manifest에 SHA-256이 들어갑니다.

## 사내 관리의 연동 소스 표시

원본을 저장하지 않는 연동도 사내 관리에서 보이도록 스냅샷이 사용한 소스를 색인합니다.

- `testing.live_verification_snapshot_sources` / `..._source_scans` (migration 0039): 스냅샷×소스 단위의 append-only 색인. 스냅샷 Evidence Version은 불변이므로 옆에 따로 둡니다.
- 새 스냅샷은 저장 시 색인하고, 기존 스냅샷은 worker가 S3 객체를 SHA-256 검증 후 백필합니다.
- `GET /evidence/connector-sources`: 통제별 최신 스냅샷이 사용한 소스를 묶어 반환합니다. Drive 계열 소스는 원본 파일이 이미 증적이므로 제외합니다.
- 화면은 소스마다 "자동 수집 연동" 행을 만들고, 같은 이름의 Evidence Asset이 있으면(예: AWS IAM Credential Report) 그 증적 행으로 합칩니다.

## 남은 일

1. 나머지 보고서형 연동(Prowler, Greenbone, Trivy는 이미 S3 파일을 읽으므로 우선) 원본 저장
2. 증적 버킷 S3 Object Lock 적용 (현재는 버전 관리만 활성화되어 있어 객체 삭제가 가능)
3. 감사 패키지에 원본·수집 증명·판정·검토자·조치 이력을 묶은 사람이 읽는 요약(PDF) 추가
