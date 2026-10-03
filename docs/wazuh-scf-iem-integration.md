# Wazuh: SCF-C-02, IEM-C-06, IEM-C-07 운영 구성

2026-10-03 기준 이 구성은 `infra/aws/wazuh.yml`로 서울 리전 VPC의 NAT private
subnet에 Wazuh Manager와 Indexer만 설치한다. Dashboard나 공인 listener는 만들지
않는다. Manager API(55000)와 Indexer(9200)는 GapZer0 runtime security group에서만,
agent event/enrollment 포트(1514 TCP/UDP, 1515 TCP)는 승인된 endpoint CIDR에서만
수신한다.

## 배포 순서

1. 먼저 기존 `gapzero-mvp-bootstrap-2`를 갱신해 `gapzero/wazuh-connector` 읽기 권한을
   런타임 role에 추가한다.
2. `gapzero-wazuh` stack을 private NAT subnet, GapZer0 runtime security group,
   endpoint CIDR 파라미터로 배포한다. 템플릿은 4 vCPU/16 GiB `t3.xlarge`, 80 GiB gp3,
   `vm.max_map_count=262144`을 사용한다.
3. Wazuh node bootstrap이 전용 Secrets Manager 값에 API·Indexer의 읽기 전용 계정과
   private CA를 기록한다. 비밀값을 출력하거나 Git에 저장하지 않는다.
4. application release가 `WAZUH_CONNECTOR_SECRET_ID=gapzero/wazuh-connector`을 API와
   snapshot worker에 전달한다. `infra/aws/bootstrap.yml`의 runtime role도 이 시크릿만
   추가로 읽을 수 있다.
5. 관리 endpoint에 같은 Wazuh 버전의 agent를 등록한다. package inventory와 FIM 첫
   scan이 완료된 뒤, 보안 담당자가 결과를 검토한다.
6. 검토가 끝난 endpoint별 package 이름 전체와 FIM 주기를
   `WAZUH_SCF_C_02_POLICY_JSON`에 승인 기준선으로 기록한다.

## 승인 기준선 계약

전용 Wazuh secret의 `WAZUH_SCF_C_02_POLICY_JSON`은 아래 형식이다. agent 이름은
Wazuh가 보고한 이름과 정확히 일치해야 하며, package 목록은 자동으로 승인하지 않는다.

```json
{
  "schema": "gapzero.wazuh-scf-c-02/v1",
  "agents": {
    "gapzero-web": {
      "allowed_packages": ["example-approved-package"],
      "fim_max_age_hours": 24
    }
  }
}
```

package 비교는 이름 집합 기준이다. 같은 이름이 여러 버전·아키텍처로 설치된 경우
(`kernel`, `gpg-pubkey` 등)는 정상 inventory로 보고, 이름이 없는 항목만 수집 불완전으로
처리한다.

기준선 부재, 활성 agent 부재, 비승인/누락 package, 오래된 FIM scan은 모두
`개선 필요`다. Wazuh API를 읽지 못할 때만 `평가 불가`다. 따라서 초기 agent 등록은
SCF-C-02를 자동 통과시키지 않으며, 검토 대기 상태를 숨기지도 않는다.

## 통제별 수집원

| 통제 | 수집원 | 통과 기준 | 실패 기준 |
| --- | --- | --- | --- |
| SCF-C-02 | Wazuh Manager API: agent, Syscollector package, Syscheck last scan | 모든 활성 agent가 승인 package/FIM 기준선을 만족 | 기준선·agent 누락, package 차이, FIM 지연 |
| IEM-C-06 | Wazuh Indexer: `wazuh-alerts-*` | 24시간 내 고위험(rule level ≥ `IEM_C06_MIN_RULE_LEVEL`, 기본 12) alert 없음 | 고위험 endpoint alert 존재(agent × rule 단위 기록) |
| IEM-C-07 | Microsoft Graph + Wazuh Indexer | 두 수집원의 제한된 시간창을 정상 조회 | 어느 수집원도 최신성 조건을 충족하지 못함 |

TLS 검증은 항상 켜져 있다. 전용 Secret에서는 CA PEM 본문을 쓰며 로컬에서는 PEM 파일
경로도 사용할 수 있다. Wazuh는 inventory·FIM·alert를 탐지하고 비교하는 수집원이다.
endpoint 실행 차단 자체의 증명은 OS package policy, EDR 또는 별도 enforcement 증적으로
보완해야 한다.
