# GapZer0 인프라 구성과 추가 비용 점검

기준일: 2026-09-30 KST · 상태: **로컬 작업 문서, Git push 금지**

이 문서는 현재 저장소 설정과 AWS의 읽기 전용 상태 조회를 함께 정리한 것이다. 실제로 생성된 NetBox 인프라와, 아직 이 작업트리에만 있는 GapZer0 연동 코드를 구분한다. 즉, “구현 파일이 있다”와 “배포 서버가 그 파일을 실행 중이다”를 같은 뜻으로 쓰지 않는다.

![GapZer0 인프라 구성도](../output/architecture/gapzero-live-infrastructure-current.png)

편집 가능한 원본은 [PlantUML](../output/architecture/gapzero-live-infrastructure-current.puml)과 [PowerPoint](../output/architecture/gapzero-live-infrastructure-current.pptx)로도 남긴다.

## 지금 실제로 확인한 상태

| 구분 | 확인된 상태 | 근거 |
| --- | --- | --- |
| NetBox CloudFormation | `gapzero-netbox`이 서울 리전에서 `CREATE_COMPLETE` | 2026-09-30 AWS CLI read-only 조회 |
| NetBox 런타임 | private IP만 가진 `t3.medium` EC2가 running | AWS CLI read-only 조회; 템플릿도 public IP 미할당 |
| NetBox DB | private, 암호화, single-AZ `db.t4g.medium`, gp3 40 GiB, 7일 backup | AWS CLI read-only 조회 및 [netbox.yml](../infra/aws/netbox.yml) |
| 네트워크 감사 로그 | 대상 VPC에 `ACTIVE`, `ALL`, S3 목적지, 600초 aggregation Flow Log | AWS CLI read-only 조회 |
| 공개 GapZer0 진입 | `whs4-gapzer0.kro.kr`의 Nginx가 HTTPS를 종료하고 `/`는 FE, `/api/`는 API로 프록시 | [nginx.conf](../FE/nginx.conf) |
| NetBox 기준선 조회 코드 | AWS VPC/SG/NACL/Route/Flow Log와 NetBox Config Context를 대조하도록 구현됨 | [live.py](../BE/gapzero/verification/live.py) |
| 실패→개선·예외 연결 | 실시간 실패를 명시적으로 저장하면 Test Run 실패 트리거가 검증 경고를 생성하도록 **이 작업트리에서 구현 중** | [handlers.py](../BE/gapzero/verification/handlers.py), [snapshots.py](../BE/gapzero/verification/snapshots.py) |

마지막 두 줄은 아직 이 작업트리의 로컬 변경이다. Push나 배포를 하지 않았으므로 현재 공개 서버가 NetBox 조회나 새 “실패 결과 저장·경고 반영” API를 이미 제공한다고 말하면 안 된다.

## 요청 경로와 신뢰 경계

```mermaid
flowchart LR
  U[사용자] --> D[공개 DNS / HTTPS]
  D --> N[Nginx]
  N --> F[GapZer0 FE :3000]
  N --> A[GapZer0 API :8000]
  F --> A
  A --> G[(GapZer0 PostgreSQL)]
  A --> AWS[AWS 읽기 API: S3·EC2/VPC·IAM]
  A -. 로컬 코드만; HTTPS/443 .-> PDNS[Route 53 Private DNS]
  PDNS --> NB[NetBox EC2 private]
  NB --> NDB[(NetBox RDS private)]
  NB --> NAT[NAT Gateway]
  NAT --> OPS[SSM·Secrets Manager·이미지 레지스트리]
  AWS --> FL[VPC Flow Log ACTIVE/ALL]
  FL --> S3[S3 로그 보관]
```

공개 사용자는 NetBox에 직접 접근하지 않는다. NetBox EC2 보안 그룹의 인바운드는 기존 GapZer0 web 보안 그룹의 TCP 443뿐이고, 운영 접속은 SSH가 아니라 SSM이다. NetBox PostgreSQL은 NetBox EC2 보안 그룹에서만 TCP 5432를 허용한다. 내부 DNS와 private CA를 사용하므로, public 도메인이나 인터넷 공개 포트는 NetBox에 필요하지 않다.

실시간 Test & Review의 쓰기 흐름도 분리했다. `GET /verification`과 화면의 “새로고침”은 현재 상태를 읽기만 한다. 실패가 보인 사용자가 “실패 결과 저장·경고 반영”을 누르면 현재 관측을 immutable Evidence Version과 Test Run으로 저장한다. Test Run이 `failed`이면 기존 `workflow.capture_test_failure` 트리거가 verification alert를 만들고, 화면은 개선·예외 탭으로 이동한다. 이것이 감사 이력을 보기만 해도 바꾸지 않도록 하는 경계다.

## 네 도메인 적용 범위

공통 저장/경고 경로는 아래 실제 수집기 등록 통제에 적용된다. 도메인별로 별도 구현을 복제하지 않는다.

| 담당 도메인 | 실제 수집 통제 | 관측 원천 |
| --- | --- | --- |
| Secure configuration | `SCF-C-01` | AWS S3 baseline |
| System and network security | `SNS-C-01` | AWS EC2/VPC + NetBox network baseline |
| Identity and access management | `IAM-C-02`, `IAM-E-02` | AWS IAM + Microsoft Graph |
| Application security | `APP-E-01` | GitHub REST/Actions |

Wazuh는 `infra/aws/wazuh.yml`로 서울 VPC의 private Manager/Indexer를 구축하도록
전환했다. 실제 스택 배포와 endpoint agent 등록 전에는 Wazuh 의존 통제가 통과하지
않으며, 연결 이후 승인 기준선이 없으면 SCF-C-02는 `개선 필요`로 표시된다. 연동이
없는 같은 도메인의 다른 통제에 대해서는 실패 관측을 꾸며내거나 저장 버튼을 제공하지 않는다.

## 새로 비용이 붙거나 사용량에 따라 커지는 곳

정확한 금액은 서울 리전 단가, 예약/크레딧 적용 여부, 실제 트래픽과 보존기간에 따라 매일 달라진다. 아래는 이번 구성에서 실제로 생긴 비용 축이며, 금액을 임의로 합산하지 않은 이유다.

| 비용 축 | 현재 구성 | 과금이 커지는 요인 | 관리 포인트 |
| --- | --- | --- | --- |
| NetBox EC2 | `t3.medium`, root gp3 40 GiB | 실행 시간, EBS 용량·스냅샷, 인터넷 egress | 사용하지 않는 기간 중지 여부와 EBS 잔존 비용을 함께 본다. |
| NetBox RDS | `db.t4g.medium`, gp3 40→100 GiB autoscaling, single-AZ | DB 인스턴스 시간, 저장소 증가, 백업·스냅샷, 향후 Multi-AZ 전환 | 현재 7일 보존과 deletion protection이므로 단순 중지/삭제가 비용을 즉시 0으로 만들지 않는다. |
| NAT Gateway | private subnet의 HTTPS egress에 1개 | 시간당 실행료와 NAT를 통과한 GB | 현재 구조에서 가장 먼저 예산 경보를 걸 항목이다. SSM·Secrets Manager·컨테이너 이미지 pull도 이 경로를 쓴다. |
| Public IPv4 / EIP | NAT Gateway에 연결된 EIP | 공인 IPv4 보유 시간 정책 | NAT에 연결돼 있어도 현행 public IPv4 과금 정책의 대상인지 Cost Explorer에서 확인한다. |
| VPC Flow Logs → S3 | `ACTIVE`, `ALL`, 600초 | Vended Logs 수집량, S3 저장기간, 요청·복원, 분석 쿼리 | 감사 필요기간을 lifecycle rule로 정하고, 필요 없는 장기 보관과 빈번한 조회를 막는다. |
| Secrets Manager | NetBox application secret, RDS managed secret, TLS/connector secret | secret 개수와 API 호출 | 값은 API/UI/log에 노출하지 않고 rotation·폐기 시에도 새 secret 개수가 늘지 않는지 확인한다. |
| Route 53 Private Hosted Zone | `gapzero.internal` + private record | hosted zone 월 비용과 DNS query 수 | NetBox 내부 이름 전용으로 유지하고, 별도 public zone을 중복 생성하지 않는다. |
| 데이터 전송 | NAT와 외부 GitHub/Graph/AWS 서비스 호출 | 리전 밖 전송, NAT 경유량, 이미지 다운로드 | 제공자 조회는 필요한 필드·페이지 수만 읽고, 대용량 로그 원문을 API 응답으로 중계하지 않는다. |

Security Group, IAM Role, VPC Route Table, CloudFormation 자체는 일반적으로 직접 리소스 시간 과금의 주된 축이 아니다. 다만 이들이 열어 준 NAT, 로그 보관, 컴퓨팅과 데이터 전송이 비용을 만든다.

공식 단가와 무료 범위는 배포 시점에 다시 확인해야 한다: [Amazon VPC pricing](https://aws.amazon.com/vpc/pricing/), [Amazon RDS for PostgreSQL pricing](https://aws.amazon.com/rds/postgresql/pricing/), [Amazon CloudWatch pricing](https://aws.amazon.com/cloudwatch/pricing/), [Amazon Route 53 pricing](https://aws.amazon.com/route53/pricing/). 이 문서는 가격표의 특정 숫자를 고정하지 않는다.

## 배포 전 확인 순서

1. 새 API와 FE를 push/PR/배포하기 전, `0011` 스냅샷 trigger 수정 migration이 `0009` 뒤에 적용되는지 확인한다. 이것이 없으면 snapshot 대상의 update가 조용히 무시되는 기존 결함이 남는다.
2. GapZer0 API 런타임 역할에 필요한 AWS 읽기 권한과 `gapzero/security-connectors` secret read 권한을 최소 범위로 확인한다. 쓰기 권한이나 장기 access key는 추가하지 않는다.
3. 배포 서버가 `netbox.gapzero.internal`을 private DNS로 해석하고 private CA를 신뢰하는지 확인한다. TLS 검증 우회는 허용하지 않는다.
4. Cost Explorer/Budgets에서 NAT Gateway, RDS, EC2, S3 Flow Logs를 각각 비용 태그 또는 사용 유형으로 분리해 예산 경보를 설정한다.
5. 실제 실패 한 건에 대해 Test Run, Evidence Version, verification alert, 개선·예외 화면이 같은 control ID로 이어지는지 운영 데이터에서 확인한다.

## 이 문서의 한계

- 기존 공개 GapZer0 런타임의 EC2/RDS 크기와 CI/CD 실제 실행 상태는 이 문서 작성 시점에 다시 조회하지 않았다. 저장소의 Nginx·컨테이너 구성만 근거로 표기했다.
- NetBox stack은 AWS에서 실제 상태를 확인했지만, 이번 로컬 변경이 공개 서버로 배포된 상태는 아니다.
- 비용은 사용량과 계약/크레딧을 제외한 구조적 비용 축만 정리했다. 월 예상액은 Cost Explorer의 최근 7~30일 사용량을 기준으로 별도 산정해야 한다.
