# NetBox 네트워크 기준선 연동 계약

## 목적

`SNS-C-01`의 실시간 검증은 AWS 설정 하나만 보고 공개 노출을 단정하지 않는다. 읽기 전용 NetBox Config Context를 네트워크 정본으로 삼아 AWS VPC, Security Group, Network ACL, Route Table, VPC Flow Log를 함께 대조한다.

이 방식에서 NetBox는 각 VPC의 소유·승인 경계를 기록하고, AWS는 현재 구성 상태를 제공한다. 두 데이터가 모두 있어야 `통과`를 낼 수 있다. NetBox에 등록되지 않은 AWS VPC는 통과가 아니라 `평가 불가`다.

## 기준선 설계 근거

- AWS Security Hub의 EC2.18 기본값은 인터넷 전체에 공개하는 TCP 포트를 `80`, `443`으로 제한하되, 조직이 승인 포트를 바꿀 수 있게 한다. 따라서 `80/443`은 전역 법칙이 아니라 처음 설정할 때의 보수적 출발점이며, 실제 서비스 포트는 NetBox 기준선에 명시적으로 승인한다.
- Security Group과 NACL은 각각 상태 저장·비상태 저장 방식으로 동작한다. 특히 NACL은 반환 트래픽 규칙도 필요하므로, NACL 한 줄만으로 실제 도달 가능성을 단정하지 않는다. 본 연동은 공개 허용 규칙을 기준선과 비교하고, SG·라우팅 결과를 별도 관측값으로 남긴다.
- 인터넷 게이트웨이 기본 경로는 public subnet에 필요한 정상 구성이기도 하다. 따라서 `0.0.0.0/0 -> igw-*`만으로 실패시키지 않고, VPC별 `allow_internet_gateway` 승인값과 비교한다.
- Flow Log는 VPC·서브넷·ENI 단위로 만들 수 있다. 이 계약은 감사 범위를 명확히 하기 위해 VPC 단위 `ALL` Traffic Flow Log를 요구한다. 면제가 필요하면 NetBox에 명시한다.
- `DescribeFlowLogs`의 `FlowLogStatus`는 문서상 값이 `ACTIVE` 하나뿐이라 존재만 알려 준다. 기록이 실제로 쌓이는지는 `DeliverLogsStatus`(`SUCCESS`|`FAILED`)와 `DeliverLogsErrorMessage`로 판정한다.

출처: [AWS Security Hub EC2 controls](https://docs.aws.amazon.com/securityhub/latest/userguide/ec2-controls.html), [AWS NACL 예시](https://docs.aws.amazon.com/vpc/latest/userguide/nacl-examples.html), [AWS subnet route tables](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-route-tables.html), [AWS Flow Logs basics](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs-basics.html).

## NetBox 설정

NetBox에서 활성화된 Config Context 하나를 만들고 `data`에 아래 구조를 저장한다. 운영 API 토큰에는 이 Context를 읽을 권한만 부여한다.

```json
{
  "schema_version": "gapzero.netbox-network-baseline/v1",
  "aws_vpcs": {
    "vpc-EXAMPLE": {
      "allow_internet_gateway": true,
      "allowed_public_tcp_ports": [80, 443],
      "allowed_public_udp_ports": [],
      "require_vpc_flow_logs": true
    }
  }
}
```

- `allow_internet_gateway`: 이 VPC에서 IPv4/IPv6 기본 경로가 인터넷 게이트웨이를 향해도 되는지.
- `allowed_public_tcp_ports`, `allowed_public_udp_ports`: `0.0.0.0/0` 또는 `::/0`에 공개 가능한 포트의 정확한 목록. 범위 규칙은 목록의 모든 포트가 있어야 승인된다.
- `require_vpc_flow_logs`: `true`이면 VPC 자체에 연결된 `ACTIVE` + `ALL` Flow Log 중 하나 이상의 전달 상태가 `SUCCESS`여야 한다. `false`는 승인된 예외이며, 근거와 만료일은 NetBox의 변경 기록으로 관리한다.

## 애플리케이션 설정

`gapzero/security-connectors` Secrets Manager JSON에 다음 세 키를 추가한다. 값은 화면·로그·API 응답에 반환되지 않는다.

```text
NETBOX_API_URL=https://netbox.gapzero.internal
NETBOX_API_TOKEN=<read-only API token>
NETBOX_NETWORK_BASELINE_CONTEXT_ID=<numeric config context id>
NETBOX_CA_BUNDLE=<internal CA PEM>
```

서비스는 `GET /api/extras/config-contexts/{id}/`만 호출한다. `nbt_`로 시작하는 최신 NetBox 토큰은 Bearer 인증을, 이전 형식 토큰은 Token 인증을 사용한다. API URL은 HTTPS가 아니면 거절한다.

NetBox를 VPC 안에서만 운영한다면 외부 도메인이나 공개 수신 포트는 필요 없다. 이 경우 VPC private hosted zone의 이름(예: `netbox.gapzero.internal`)과 내부 CA가 발급한 서버 인증서를 사용한다. `NETBOX_CA_BUNDLE`에 그 CA PEM을 connector secret의 JSON 문자열로 넣으면 GapZer0는 **기본 공개 CA 검증을 유지한 채** 해당 내부 CA만 추가로 신뢰한다. 이 값이 비어 있으면 운영체제의 기본 CA 저장소만 사용하며, 인증서 검증을 끄는 설정은 제공하지 않는다.

## 판정표

| 대상 | 통과 | 실패 | 평가 불가 |
| --- | --- | --- | --- |
| VPC 인벤토리 | AWS VPC와 NetBox VPC 기준이 일치 | - | 기준 누락 또는 오래된 기준 |
| Security Group | 공개 규칙의 모든 포트가 승인 목록에 있음 | 승인되지 않은 공개 포트 | VPC 기준 누락 |
| Network ACL | 공개 inbound 허용 규칙이 승인 목록에 있음 | 승인되지 않은 공개 포트 | VPC 기준 누락 |
| Route table | IGW 기본 경로가 승인됨 또는 경로 없음 | 기준선에서 IGW 미승인 | VPC 기준 누락 |
| Flow Log | VPC 범위 `ACTIVE` + `ALL` + `DeliverLogsStatus=SUCCESS` | 기준선 요구 Flow Log 부재, 또는 Flow Log가 있으나 전달 실패(`FAILED`, 오류 종류를 근거로 기록) | NetBox 기준선 미연결, AWS 조회 실패, 또는 전달 상태가 응답에 없음 |

## 운영 절차

1. NetBox에서 VPC 소유자와 외부 공개 필요성을 승인하고 Context를 갱신한다.
2. AWS에 변경을 적용한다. Flow Log는 대상 VPC에 `ALL`로 생성하고 S3 또는 CloudWatch 보존 정책을 별도로 관리한다.
3. GapZer0의 실시간 제공자 조회가 NetBox Context와 AWS 읽기 API를 다시 대조한다.
4. 실패는 기존 verification alert 트리거를 통해 개선·예외 흐름으로 보낸다. 예외를 승인할 때는 AWS 규칙을 느슨하게 바꾸는 대신 NetBox 기준선에 승인 사유와 만료일을 남긴다.

## 범위와 한계

이 검증은 AWS의 현재 규칙과 승인 기준의 일치 여부를 판정한다. 패킷 단위의 전체 도달성 분석이나 Flow Log 레코드 자체의 실시간 수집은 하지 않는다. 서브넷 단위 예외, Transit Gateway, Firewall Manager 정책은 다음 기준선 스키마 버전에서 별도로 모델링해야 한다.
