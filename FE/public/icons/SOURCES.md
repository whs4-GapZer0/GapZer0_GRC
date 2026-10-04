# 연동 아이콘 출처 (2026-10-05 수집)

벤더 SVG는 받은 파일을 이름만 바꿔 넣었습니다. 색·비율·내용은 바꾸지 않았습니다. 화면에서는 중립 카드 안에 upright로 두고, 옆에 정식 제품명 라벨과 `aria-label`을 붙입니다.

| 파일 | 원본 | 출처 | 사용 조건 요약 |
|---|---|---|---|
| `aws.svg` | `Architecture-Group-Icons_07312026/AWS-Cloud-logo_32.svg` | [AWS Architecture Icons](https://aws.amazon.com/architecture/icons/) 2026-07-31 팩 | 아키텍처 다이어그램 용도. 자르기·회전·색 변경 금지. 제품 UI 사용은 약관에 없으므로 상업 판매 전 허가 요청 |
| `microsoft-entra.svg` | `Microsoft Entra Product Family.svg` | [Microsoft Entra architecture icons](https://learn.microsoft.com/en-us/entra/architecture/architecture-icons) (2023-10) | 다이어그램·교육·문서 용도. 제품명 인접 표기, 변경 금지. 허가 요청 대상 |
| `github.svg` | `GitHub_Invertocat_Black.svg` | [GitHub brand · Logo](https://brand.github.com/foundations/logo) (`GitHub_Logos.zip`) | 연동 표시 허용. 자사 브랜딩보다 덜 두드러지게. 어두운 배경이면 같은 팩의 White 변형으로 교체 |
| `wazuh.svg` | `Wazuh-Logo.svg` (표준) | [Wazuh Trademark area and limits](https://wazuh.com/legal-resources/trademark-area-and-limits/) | 식별 목적 사용. 변경·보증 암시·마케팅 사용은 서면 동의 |
| `trivy.svg` | `Trivy-OSS-Logo-Color-Symbol-RGB-2022.svg` | [Aqua brand](https://www.aquasec.com/brand/) OSS Logos zip | 공식 심볼 변형. Aqua 상표 가이드 준수 |
| `google-drive.svg` | `google-drive.svg` (192×192 벡터, 2026 새 로고) | 사용자 제공 공식 벡터 (2026-10-05) | 사전 승인 불필요, 크기 조정만 허용. 첫 언급은 "Google Drive™". 자사 로고가 더 커야 함 |
| `prowler.svg` | `docs/img/prowler-logo-black.png` (2469×410) | [prowler-cloud/prowler](https://github.com/prowler-cloud/prowler) 저장소 | 상표는 Apache-2.0에 포함되지 않음. 명목적 사용, 변경 금지. 상업 UI 사용 전 허가 요청 권장 |
| `aws/*.svg` | `Arch_<서비스>_48`, `Res_Amazon-VPC_<리소스>_48` | [AWS Architecture Icons](https://aws.amazon.com/architecture/icons/) 2026-01-30 팩 (npm `aws-icons@3.3.0`, MIT 래퍼에 svgo 최적화만 적용) | `aws.svg`와 같은 조건. AWS 구역의 건물마다 해당 서비스 아이콘을 씀(아래 표) |
| `greenbone.svg` | 자체 제작 중립 글리프 | — | 공개 로고 라이선스 없음(info@greenbone.net). 허가 획득 전 대체안 |

## 참고
- Google Sheets 파일도 Drive에서 동기화된 파일이므로 별도 아이콘 없이 `google-drive.svg`를 씁니다.
- `prowler.svg`는 공식 SVG가 없어 공식 PNG를 SVG 안에 그대로 넣었습니다(`<image>` data URI). `google-drive.svg`는 2026년 새 로고 벡터로 교체했습니다(이전 PNG 래핑본 대체).
- `wazuh.svg`는 Illustrator `<style>`(`.st0`)을 씁니다. `<img>`로 쓰면 문제없고, 인라인 SVG로 여러 개를 한 문서에 넣으면 클래스가 충돌할 수 있습니다.
- `prowler.svg`(약 6:1), `wazuh.svg`(약 2.5:1)는 가로형이라 정사각형 아이콘과 같은 높이로 맞추면 넓어집니다. 폭 기준으로 맞추세요.

## AWS 서비스 아이콘 (`aws/`)

AWS 구역 건물의 간판은 그 증적이 읽는 서비스의 공식 아이콘입니다. 서비스 아이콘(색 정사각형)은 작은 간판에서도 읽히므로 기본으로 쓰고, 모두 같은 보라색 VPC 정사각형이 될 VPC 하위 항목만 리소스 아이콘으로 구분합니다.

| 파일 | 원본 아이콘 | 쓰는 증적 |
|---|---|---|
| `iam.svg` | Arch_AWS-Identity-and-Access-Management_48 | AWS IAM Credential Report, IAM User Tags |
| `s3.svg` | Arch_Amazon-Simple-Storage-Service_48 | AWS S3 API |
| `cloudtrail.svg` | Arch_AWS-CloudTrail_48 | AWS CloudTrail + Wazuh |
| `backup.svg` | Arch_AWS-Backup_48 | AWS Backup |
| `ec2.svg` | Arch_Amazon-EC2_48 | AWS EC2 Security Groups(전용 아이콘 없음, 조회 API 기준), AWS EC2 · NetBox |
| `vpc.svg` | Arch_Amazon-Virtual-Private-Cloud_48 | 그 밖의 VPC 증적 |
| `vpc-flow-logs.svg` | Res_Amazon-VPC_Flow-Logs_48 | AWS VPC Flow Logs |
| `vpc-network-acl.svg` | Res_Amazon-VPC_Network-Access-Control-List_48 | AWS VPC Network ACLs |
| `vpc-router.svg` | Res_Amazon-VPC_Router_48 | AWS VPC Route Tables |
| `cloudwatch.svg` | Arch_Amazon-CloudWatch_48 | CloudWatch 계열 증적 |

2026-07-31 팩(`aws.svg` 출처)을 받으면 같은 이름의 `_48.svg`로 덮어써도 됩니다.
