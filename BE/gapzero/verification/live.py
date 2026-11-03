"""Read-only, live security-provider checks for the Test & Review tab.

The module deliberately returns an inconclusive observation for an unavailable
provider. A missing credential, expired token, or denied permission must never
look like a passing control.
"""

from __future__ import annotations

import base64
import csv
from hashlib import sha256
import io
import ipaddress
import json
import os
import ssl
import time
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from functools import partial
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from gapzero.verification import iam_c_01, identity_join_store
from gapzero.verification.connectors import (
    continuity_physical,
    greenbone,
    google_sheets,
    image_vulnerability,
    information_event,
    prowler,
    vulnerability_supplier,
    tvm,
)
from gapzero.verification.connectors.runtime_settings import secret_variable_for as runtime_secret_variable_for


AWS_CONFIG = Config(
    retries={"total_max_attempts": 2, "mode": "standard"},
    connect_timeout=5,
    read_timeout=15,
    user_agent_appid="gapzero-grc-connectors",
)


# APP-E-01 consumes a deliberately small, run-scoped evidence bundle.  The
# bundle is produced by CI for the exact commit that the collector observes;
# its manifest prevents an artifact name alone from being mistaken for scan
# evidence from that commit.
APP_E01_ARTIFACT_NAME = "app-e-01-evidence"
APP_E01_MANIFEST_NAME = "app-e-01-manifest.json"
APP_E01_MANIFEST_SCHEMA = "gapzero.app-e-01/v1"
APP_E01_ARTIFACT_MAX_BYTES = 10 * 1024 * 1024
APP_E01_ARTIFACT_MAX_FILES = 8
APP_E01_ARTIFACT_MAX_FILE_BYTES = 4 * 1024 * 1024
APP_E01_REPORT_KINDS = ("trivy", "semgrep", "sbom")
GITHUB_PULL_REQUEST_PAGE_SIZE = 100
GITHUB_PULL_REQUEST_PAGE_LIMIT = 10
TRIVY_REPORT_MAX_AGE = timedelta(hours=48)
IEM_C04_MAX_RESULT_ROWS = 500
IEM_C04_QUERY_TIMEOUT_SECONDS = 40.0
IEM_C04_QUERY_POLL_SECONDS = 1.0
WAZUH_PAGE_SIZE = 500
WAZUH_MAX_PACKAGE_ITEMS = 5_000
WAZUH_SCF_C02_POLICY_KEY = "WAZUH_SCF_C_02_POLICY_JSON"
WAZUH_SCF_C02_POLICY_SCHEMA = "gapzero.wazuh-scf-c-02/v1"
PROVIDER_ERROR_BODY_MAX_BYTES = 64 * 1024
# Microsoft Graph returns this code for reports that require Entra ID P1/P2.
GRAPH_NON_PREMIUM_TENANT_ERROR = "Authentication_RequestFromNonPremiumTenantOrB2CTenant"
# Synthetic code for GitHub's 403 on private repositories whose plan lacks branch
# protection/rulesets ("Upgrade to GitHub Pro or make this repository public ...").
GITHUB_PLAN_FEATURE_UNAVAILABLE = "GitHubPlanFeatureUnavailable"
GRAPH_MAX_PRIVILEGED_USERS = 200
# Authentication methods that satisfy a second factor. Password, e-mail (SSPR
# only) and temporary access passes are intentionally excluded.
GRAPH_MFA_METHOD_TYPES = frozenset({
    "#microsoft.graph.microsoftAuthenticatorAuthenticationMethod",
    "#microsoft.graph.phoneAuthenticationMethod",
    "#microsoft.graph.fido2AuthenticationMethod",
    "#microsoft.graph.softwareOathAuthenticationMethod",
    "#microsoft.graph.hardwareOathAuthenticationMethod",
    "#microsoft.graph.windowsHelloForBusinessAuthenticationMethod",
    "#microsoft.graph.platformCredentialAuthenticationMethod",
})


# The data payload of the read-only NetBox Config Context used as the network
# source of truth.  A context, rather than an application-side allowlist,
# keeps approved public exposure and log requirements with the network asset
# inventory and its owners.
NETBOX_NETWORK_BASELINE_SCHEMA = "gapzero.netbox-network-baseline/v1"
NETBOX_NETWORK_BASELINE_FIELDS = {
    "allow_internet_gateway",
    "allowed_public_tcp_ports",
    "allowed_public_udp_ports",
    "require_vpc_flow_logs",
}

# AST-E-01 has an explicit tenant boundary.  The fixed AWS tag key prevents a
# missing or arbitrary filter from silently widening the Chibbo PoC inventory.
AWS_ASSET_SCOPE_TAG_KEY = "gapzero:asset-scope"


@dataclass(frozen=True)
class RequiredSource:
    """A source declared for a live control in the published verification plan.

    This is configuration, not an observation or fixture.  It lets the UI show
    the complete test contract even while an optional provider adapter has not
    been deployed for a particular source yet.

    ``observed_as`` lists the observation ``source`` labels the collectors
    emit for this declared source (success and error rows); by default the
    declared name itself.  :func:`source_contract_gaps` treats the source as
    observed when any of them appears.  With ``match_reference`` a row
    carrying the declared name itself counts only when its reference starts
    with the declared reference: IAM-C-02's two Microsoft Graph sources share
    that label.
    """

    source: str
    reference: str
    observed_as: tuple[str, ...] = ()
    match_reference: bool = False

    @property
    def labels(self) -> tuple[str, ...]:
        return self.observed_as or (self.source,)

    def observed_by(self, row: Mapping[str, Any]) -> bool:
        label = row.get("source")
        if label not in self.labels:
            return False
        if self.match_reference and label == self.source:
            return str(row.get("reference") or "").startswith(self.reference)
        return True


@dataclass(frozen=True)
class ControlProfile:
    """Published, item-level Test & Review settings from the verification plan.

    ``revision`` changes when the judgment logic changes without a change in
    the published wording, so earlier snapshots are re-judged as well.
    """

    method: str
    sample: str
    pass_criteria: str
    required_sources: tuple[RequiredSource, ...]
    revision: str = ""


@dataclass(frozen=True)
class WazuhScfC02AgentPolicy:
    """Approved SCF-C-02 package and FIM baseline for one named endpoint."""

    allowed_packages: frozenset[str]
    fim_max_age_hours: int


# The published Notion plan is the source for these item-level contracts.  Do
# not infer a control's source from its domain: each control can have a
# different collection path and cadence.
CONTROL_PROFILES: dict[str, ControlProfile] = {
    "IAM-C-01": ControlProfile(
        method="Entra ID·AWS IAM·GitHub 계정 일일 대조",
        sample="Entra ID·AWS IAM·GitHub의 활성 사람·서비스 계정 전체",
        pass_criteria="모든 사람 계정이 승인된 식별자 또는 별칭으로 연결되고, 비활성 Entra 계정에는 AWS IAM·GitHub 접근이 없으며 서비스 계정에는 소유자와 최근 검토일이 있어야 합니다.",
        required_sources=(
            RequiredSource("Microsoft Graph Users", "/users?$select=id,userPrincipalName,mail,displayName,accountEnabled"),
            RequiredSource("AWS IAM Credential Report", "iam:GetCredentialReport"),
            RequiredSource("GitHub Organization Members", "/orgs/{owner}/members"),
        ),
    ),
    "IAM-C-02": ControlProfile(
        method="AWS IAM·Microsoft Graph MFA 및 Conditional Access 자동 대조",
        sample="특권·원격접속 계정 전체",
        pass_criteria="root 계정과 모든 특권·원격접속 계정에 MFA가 등록되고, 제외 대상 없이 모든 사용자·애플리케이션에 MFA를 요구하는 Conditional Access 정책(또는 보안 기본값)이 활성화되어야 합니다.",
        required_sources=(
            RequiredSource("AWS IAM Credential Report", "iam:GetCredentialReport"),
            RequiredSource("Microsoft Graph", "/reports/authenticationMethods/userRegistrationDetails", observed_as=("Microsoft Graph", "Microsoft Graph authentication methods"), match_reference=True),
            RequiredSource("Microsoft Graph", "/identity/conditionalAccess/policies", observed_as=("Microsoft Graph", "Microsoft Graph security defaults"), match_reference=True),
        ),
    ),
    "IAM-C-03": ControlProfile(
        method="Google Drive 인원대장·AWS IAM 퇴직자 접근 회수 자동 대조",
        sample="personnel 대장의 퇴직자와 EmployeeId 태그가 있는 IAM 사람 계정 전체",
        pass_criteria="퇴사일과 유예일을 지난 사람 계정에는 콘솔 비밀번호·IAM Access Key·서비스별 자격증명·SSH 키·서명 인증서가 활성 상태로 남아 있지 않아야 합니다.",
        required_sources=(
            RequiredSource("Google Drive personnel", "05_인원·권한_관리대장.xlsx / personnel"),
            RequiredSource("AWS IAM Credential Report", "iam:GenerateCredentialReport, iam:GetCredentialReport"),
            RequiredSource("AWS IAM User Tags", "iam:ListUserTags"),
            RequiredSource("AWS IAM Credentials", "iam:ListAccessKeys, iam:ListServiceSpecificCredentials, iam:ListSSHPublicKeys, iam:ListSigningCertificates"),
        ),
    ),
    "IAM-E-01": ControlProfile(
        method="Entra ID 신원·자격증명 연결 일일 점검",
        sample="Entra 활성 사용자·서비스 계정 전체",
        pass_criteria="모든 활성 계정에 고유 UPN이 있고, 신원 확인·자격증명 연결은 승인된 대장 또는 예외 기록으로 추적 가능해야 합니다.",
        required_sources=(RequiredSource("Microsoft Graph Users", "/users?$select=id,userPrincipalName,employeeId,accountEnabled"),),
    ),
    "IAM-E-02": ControlProfile(
        method="Microsoft Graph 애플리케이션 자격증명 점검",
        sample="Entra 애플리케이션 전체",
        pass_criteria="web·SPA·public client의 모든 Redirect URI가 HTTPS이고 Secret·Certificate가 유효기간 안이어야 합니다.",
        required_sources=(RequiredSource("Microsoft Graph Applications", "/applications", observed_as=("Microsoft Graph",)),),
    ),
    "IAM-L-01": ControlProfile(
        method="Wazuh Agent·FIM·패키지 수집 상태 대조",
        sample="관리 범위 단말 전체",
        pass_criteria="모든 대상 단말의 Wazuh Agent가 활성이고 최근 FIM 검사와 패키지 수집이 성공해야 합니다.",
        required_sources=(
            RequiredSource("Wazuh Agents", "/agents", observed_as=("Wazuh API",)),
            RequiredSource("Wazuh Syscheck", "/syscheck/{agent_id}/last_scan"),
            RequiredSource("Wazuh Syscollector", "/syscollector/{agent_id}/packages"),
        ),
    ),
    "SCF-C-01": ControlProfile(
        method="Prowler 기준선과 AWS S3 구성 대조",
        sample="클라우드 구성 전체",
        pass_criteria="Prowler 기준선에 High·Critical 구성 위반이 없고, 계정 수준과 버킷별 S3 공개 접근 차단 및 기본 암호화가 적용되어야 합니다. Prowler 기준선이 수집되지 않으면 평가 불가입니다.",
        required_sources=(
            RequiredSource("Prowler OSS", "evidence:prowler-import"),
            RequiredSource("AWS S3 API", "s3:ListBuckets, s3:GetAccountPublicAccessBlock"),
        ),
    ),
    "SCF-C-02": ControlProfile(
        method="Wazuh 패키지·파일 무결성 대조",
        sample="관리 단말 전체",
        pass_criteria="설치 패키지와 FIM 변경이 승인된 허용 목록과 일치해야 합니다.",
        required_sources=(
            RequiredSource("Wazuh Agents", "/agents", observed_as=("Wazuh API",)),
            # The approved baseline (WAZUH_SCF_C_02_POLICY_JSON) is judged in
            # the package rows; its own rows only report a missing baseline.
            RequiredSource("Wazuh Syscollector", "/syscollector/{agent_id}/packages", observed_as=("Wazuh Syscollector", "SCF-C-02 approved baseline")),
            RequiredSource("Wazuh Syscheck", "/syscheck/{agent_id}/last_scan"),
        ),
    ),
    "SNS-C-01": ControlProfile(
        method="AWS VPC 네트워크 규칙과 NetBox 승인 기준선 대조",
        sample="NetBox 기준선에 등록된 AWS VPC의 보안그룹·NACL·경로·Flow Log 전체",
        pass_criteria="외부 공개 SSH/RDP·DB 관리 포트(NetBox 승인과 무관하게 금지)와 NetBox 기준선 밖 인바운드 규칙이 없고, 요구된 VPC의 ALL Traffic Flow Log가 ACTIVE이면서 전달 상태가 SUCCESS여야 합니다(존재만으로는 통과하지 않음).",
        required_sources=(
            # The baseline comparison reports NetBox and the VPCs it names.
            RequiredSource("NetBox Config Context", "/api/extras/config-contexts/{id}/", observed_as=("NetBox network baseline", "AWS VPC inventory")),
            RequiredSource("AWS EC2 Security Groups", "ec2:DescribeSecurityGroups"),
            RequiredSource("AWS VPC Network ACLs", "ec2:DescribeNetworkAcls"),
            RequiredSource("AWS VPC Route Tables", "ec2:DescribeRouteTables"),
            RequiredSource("AWS VPC Flow Logs", "ec2:DescribeFlowLogs"),
        ),
    ),
    "APP-E-01": ControlProfile(
        method="GitHub 보안 게이트·CI 보안 산출물 대조",
        sample="기본 브랜치와 현재 열린 같은 저장소 PR head 브랜치 전체",
        pass_criteria="브랜치 보호에 필수 상태 검사가 하나 이상 설정되고, 대상 커밋의 모든 워크플로가 성공했으며, 오류 없는 보안 검사와 구성요소가 있는 SBOM 결과가 있고 미해결 Critical 경보가 없어야 합니다.",
        required_sources=(
            RequiredSource("GitHub REST API", "/repos/{owner}/{repo}", observed_as=("GitHub REST API", "GitHub Code Scanning", "GitHub Secret Scanning", "GitHub Dependabot")),
            RequiredSource("GitHub Pull Requests", "/repos/{owner}/{repo}/pulls?state=open"),
            RequiredSource("GitHub Actions", "/repos/{owner}/{repo}/actions/runs"),
            RequiredSource("CI security artifacts", "github-actions:app-e-01-evidence", observed_as=("GitHub Actions Trivy", "GitHub Actions Semgrep", "GitHub Actions SBOM")),
        ),
    ),
    "AST-C-06": ControlProfile(
        method="Trivy 보고서 EOL 대조 + 수명주기·패치 기록 수동 검토",
        sample="Trivy 검사 대상 아티팩트 전체",
        pass_criteria="지원 종료(EOSL) 운영체제가 없거나, 모든 EOL 항목에 보완조치 기록이 있어야 합니다.",
        required_sources=(
            RequiredSource("Trivy", "TRIVY_REPORT_S3_URI"),
        ),
    ),
    "AST-E-01": ControlProfile(
        method="AWS 네트워크 구성·NetBox 자산대장 대조 + 승인된 구성도 수동 검토",
        sample="승인된 AWS 자산 범위의 NACL·VPC·EC2 인스턴스 전체",
        pass_criteria="자산대장 등록 구성과 실제 구성이 일치하고, NACL이 인터넷 전체의 SSH/RDP를 허용하지 않으며 각 VPC의 ALL Traffic Flow Log가 ACTIVE이면서 전달 상태가 SUCCESS여야 합니다.",
        required_sources=(
            # One "AWS EC2 Network" row reports a read failure for both.
            RequiredSource("AWS EC2 Network ACL", "ec2:DescribeNetworkAcls", observed_as=("AWS EC2 Network ACL", "AWS EC2 Network")),
            RequiredSource("AWS VPC Flow Logs", "ec2:DescribeFlowLogs", observed_as=("AWS VPC Flow Logs", "AWS EC2 Network")),
            RequiredSource("AWS EC2 · NetBox", "/api/virtualization/virtual-machines/"),
        ),
    ),
    "GOV-C-02": ControlProfile(
        method="Google Drive 정책서 존재 확인",
        sample="치뽀컴퍼니 주식회사의 지정된 정보보호·개인정보보호 정책서 1건",
        pass_criteria="지정된 Drive 파일 ID가 활성 상태이고 파일명이 '01_정보보호및개인정보보호_정책서.docx'와 일치해야 합니다.",
        required_sources=(
            RequiredSource("Google Drive", "01_정보보호및개인정보보호_정책서.docx"),
        ),
    ),
    "HRS-C-01": ControlProfile(
        method="Google Drive 인원·권한 관리대장 권한 회수 기록 규칙 판정",
        sample="05_인원·권한_관리대장 access_log의 회수 행 전체",
        pass_criteria="회수 행마다 처리일·처리자가 있고, 처리일이 요청일보다 늦지 않아야 합니다(퇴사 당일 회수).",
        required_sources=(
            RequiredSource("Google Drive", "05_인원·권한_관리대장.xlsx / access_log"),
        ),
    ),
    "HRS-C-02": ControlProfile(
        method="Google Drive 인원·권한 관리대장 교육 이수 규칙 판정",
        sample="05_인원·권한_관리대장 security_pledge_training의 구성원 행 전체",
        pass_criteria="모든 구성원이 교육을 이수했고 교육일이 1년 이내여야 합니다.",
        required_sources=(
            RequiredSource("Google Drive", "05_인원·권한_관리대장.xlsx / security_pledge_training"),
        ),
    ),
    "CON-C-01": ControlProfile(
        method="AWS Backup·Azure Backup 읽기 전용 복구 시점과 job 상태 대조 + 복구 절차 증적 검토",
        sample="CONTINUITY_EXPECTED_ASSETS에 등록된 AWS 자산과 Azure Backup vault 전체",
        pass_criteria="두 클라우드의 보호 대상과 최근 복구 지점이 구성된 RPO 안에 있고, 실패·중단된 Backup 또는 Restore job이 없어야 합니다.",
        required_sources=(
            RequiredSource("AWS Backup", "backup:ListProtectedResources"),
            RequiredSource("Azure Backup", "Microsoft.RecoveryServices/vaults/backupProtectedItems"),
        ),
    ),
    "CON-C-07": ControlProfile(
        method="AWS Backup 보호 리소스의 일일 존재 여부 확인",
        sample="현재 AWS Backup 보호 리소스 전체",
        pass_criteria="AWS Backup 보호 리소스가 하나 이상 완전하게 조회되어야 합니다. 이 자동 확인은 복원 자산의 무결성이나 복구시험을 대체하지 않습니다.",
        required_sources=(RequiredSource("AWS Backup", "backup:ListProtectedResources"),),
    ),
    "INF-C-01": ControlProfile(
        method="Trivy secret report 읽기 + private S3 Prowler OCSF report(S3 공개 차단·기본 암호화·HTTPS 강제)",
        sample="배포 대상 코드·이미지의 최신 Trivy secret report와 Prowler 정기 스캔 대상 S3 버킷 전체",
        pass_criteria="생성 후 8일(TRIVY_SECRET_REPORT_MAX_AGE_HOURS) 이내의 Trivy secret report에 finding이 없고, 허용된 Prowler S3 check에 실패 finding이 없어야 합니다.",
        required_sources=(
            RequiredSource("Trivy secret scan", "TRIVY_SECRET_REPORT_URL 또는 TRIVY_SECRET_REPORT_S3_URI"),
            RequiredSource("Prowler OSS", "PROWLER_REPORT_S3_URI 또는 EVIDENCE_BUCKET/exports/prowler/chibbo/"),
        ),
    ),
    "INF-E-01": ControlProfile(
        method="private S3 Prowler OCSF report(ELBv2 HTTPS listener·cipher, CloudFront HTTPS) 읽기",
        sample="Prowler 정기 스캔 대상 ELBv2 load balancer와 CloudFront distribution 전체",
        pass_criteria="허용된 Prowler 전송 구간 check가 최신 보고서에 있고 실패 finding이 없어야 합니다.",
        required_sources=(RequiredSource("Prowler OSS", "PROWLER_REPORT_S3_URI 또는 EVIDENCE_BUCKET/exports/prowler/chibbo/"),),
    ),
    "INF-E-02": ControlProfile(
        method="Google Drive 개인정보 처리현황표·정책서 존재 여부 대조",
        sample="연결된 Google Drive 증적 범위의 활성 파일 전체",
        pass_criteria="개인정보_처리현황표와 정보보호및개인정보보호_정책서가 모두 존재해야 합니다.",
        required_sources=(RequiredSource("Google Drive Files", "/drive/v3/files", observed_as=("Google Drive",)),),
    ),
    "IEM-C-01": ControlProfile(
        method="AWS CloudTrail 로그인 기록과 Wazuh alert의 IP·사용자 상관 분석",
        sample="최근 24시간의 AWS 콘솔·Identity Center 로그인 기록과 승인 레벨 이상의 Wazuh alert",
        pass_criteria="두 수집원을 시간창 전체에서 읽었고, AWS 로그인과 같은 IP 또는 같은 사용자의 Wazuh alert가 없어야 합니다.",
        required_sources=(
            # One correlated row per finding covers both sources.
            RequiredSource("AWS CloudTrail", "cloudtrail:LookupEvents", observed_as=("AWS CloudTrail + Wazuh",)),
            RequiredSource("Wazuh", "wazuh-alerts-*/_search", observed_as=("AWS CloudTrail + Wazuh",)),
        ),
    ),
    "IEM-C-04": ControlProfile(
        method="CloudWatch Logs Insights로 AWS VPC Flow Log의 최신성·거부 흐름 수 대조",
        sample="구성된 AWS VPC Flow Log group별 최근 수집 시간창",
        pass_criteria="구성된 모든 Flow Log group에 최신성 기준 안의 기록이 있고, group별 거부 흐름 수가 승인된 임계값을 넘지 않아야 합니다.",
        required_sources=(RequiredSource("CloudWatch Logs Insights", "logs:StartQuery"),),
    ),
    "IEM-C-05": ControlProfile(
        method="Entra 디렉터리 감사 로그의 고위험 작업과 관리자 역할 보유 여부 대조",
        sample="최근 24시간의 Entra 디렉터리 감사 기록과 현재 관리자 역할 구성원",
        pass_criteria="시간창의 감사 기록을 모두 읽었고, 관리자 역할 부여·앱 비밀키 추가·앱 권한 동의·보안 정책 변경·사용자 삭제가 모두 관리자 역할 보유자에 의해 수행되어야 합니다.",
        required_sources=(
            RequiredSource("Microsoft Graph", "/auditLogs/directoryAudits", observed_as=("Microsoft Graph directory audits",)),
            RequiredSource("Microsoft Graph", "/directoryRoles", observed_as=("Microsoft Graph directory audits",)),
        ),
    ),
    "IEM-C-06": ControlProfile(
        method="Wazuh Indexer 고위험 endpoint alert 읽기(agent × rule 단위 집계)",
        sample="최근 24시간의 Wazuh endpoint alert 중 rule level 12 이상(IEM_C06_MIN_RULE_LEVEL로 조정)",
        pass_criteria="고위험 endpoint alert가 없거나 모두 기록된 대응·예외와 연결되어야 합니다. 시간창에 어떤 레벨의 alert도 없으면 수집 여부를 확인할 수 없어 평가 불가입니다.",
        required_sources=(RequiredSource("Wazuh Indexer", "wazuh-alerts-*/_search", observed_as=("Wazuh indexer alerts",)),),
    ),
    "IEM-C-07": ControlProfile(
        method="AWS CloudTrail 추적 동작 확인 + Microsoft Graph·Wazuh event source의 최신 기록 시각 대조",
        sample="계정의 CloudTrail 추적 전체와 최신성 기준 시간창(기본 24시간)의 두 event source",
        pass_criteria="멀티리전 관리 이벤트(읽기·쓰기) 추적이 하나 이상 로깅 중이고 전달 오류 없이 실재하는 S3 버킷으로 24시간 안에 로그를 전달했으며, Graph·Wazuh 두 source 모두 최신성 기준 안의 기록이 있어야 합니다. API 응답이나 추적 존재만으로는 통과하지 않습니다.",
        required_sources=(
            RequiredSource("AWS CloudTrail", "cloudtrail:DescribeTrails, cloudtrail:GetTrailStatus, cloudtrail:GetEventSelectors, s3:HeadBucket"),
            # "Graph + Wazuh freshness" reports a settings error for both.
            RequiredSource("Microsoft Graph", "/auditLogs/signIns (Entra ID Free: /auditLogs/directoryAudits)", observed_as=("Microsoft Graph sign-ins", "Microsoft Graph directory audits", "Graph + Wazuh freshness")),
            RequiredSource("Wazuh Indexer", "wazuh-alerts-*/_search", observed_as=("Wazuh indexer alerts", "Graph + Wazuh freshness")),
        ),
    ),
    "PHY-C-01": ControlProfile(
        method="NetBox 물리 도어 binding과 ThingsBoard 시뮬레이터 telemetry·alarm 대조 + 현장 증적 검토",
        sample="PHYSICAL_DOOR_BINDINGS_JSON에 등록된 도어 전체",
        pass_criteria="각 도어의 NetBox 위치·도어·ThingsBoard binding이 일치하고, 시뮬레이터가 최신 안전 상태이며 활성 alarm이 없어야 합니다.",
        required_sources=(
            RequiredSource("NetBox", "/api/dcim/devices/{id}/", observed_as=("NetBox physical door binding",)),
            RequiredSource("ThingsBoard simulator", "/api/plugins/telemetry/DEVICE/{id}/values/timeseries", observed_as=("ThingsBoard simulated door",)),
        ),
    ),
    "TVM-C-01": ControlProfile(
        method="Greenbone CLI 완료 report·Dependency-Track·배포 이미지 Trivy report 읽기 + private S3 Prowler OCSF report",
        sample="구성된 Greenbone completed report, Dependency-Track project, 운영 중인 애플리케이션 이미지의 일일 Trivy report",
        pass_criteria="30일(GREENBONE_REPORT_MAX_AGE_DAYS) 이내에 완료되어 결과가 있는 Greenbone report, 48시간 이내에 배포 이미지를 digest로 검사한 Trivy report(애플리케이션·OS 패키지), Dependency-Track·Prowler에 High·Critical 취약점이 없거나 모두 승인된 처리·재시험과 연결되어야 합니다. 심각도가 정해지지 않은 취약점은 통과로 보지 않으며, Dependency-Track은 30일 이내 BOM과 7일 이내 분석이 배포 이미지 애플리케이션 패키지의 95% 이상을 같은 이름·버전으로 포함할 때만 통과로 인정합니다.",
        required_sources=(
            RequiredSource("Greenbone", "GREENBONE_REPORT_MANIFEST_S3_URI 또는 EVIDENCE_BUCKET/exports/greenbone/latest.json"),
            RequiredSource("Dependency-Track", "/api/v1/finding/project/{uuid}, /api/v1/project/{uuid}, /api/v1/component/project/{uuid} (배포 이미지 Trivy report의 애플리케이션 패키지와 대조)"),
            RequiredSource("Trivy image scan", "TVM_C01_TRIVY_REPORT_S3_URI 또는 EVIDENCE_BUCKET/exports/trivy/chibbo/latest.json"),
            RequiredSource("Prowler OSS", "PROWLER_REPORT_S3_URI 또는 EVIDENCE_BUCKET/exports/prowler/chibbo/"),
        ),
    ),
    "TVM-C-06": ControlProfile(
        method="변경·예외 대장과 실제 실행 증적 대조 + 위험평가 적절성 검토",
        sample="설정된 인스턴스의 완료된 KST 검사 기간 실행 이력과 예외 전체",
        pass_criteria="변경 전 위험평가·승인, 실제 실행 이력 일치, 예외 기한·보완조치·종결 기록을 확인하고 수동 검토를 통과해야 합니다.",
        required_sources=(
            RequiredSource("Google Drive 변경·예외 대장", "tvm_checks:changes,exceptions"),
            RequiredSource("GitHub·운영 시스템 실행 증적", "tvm_checks:executions,coverage"),
        ),
    ),
    "TVM-E-03": ControlProfile(
        method="인수검사·승인 공급자·서명/해시 검증 보고서·배포 증적 대조 + HW 실물 검토",
        sample="설정된 인스턴스의 완료된 KST 검사 기간 최초 사용·배포 대상 전체",
        pass_criteria="동일 산출물이 신뢰된 출처에서 검증되어 최초 사용 전에 검사됐고 공급경로·HW 실물 증빙의 수동 검토를 통과해야 합니다.",
        required_sources=(
            RequiredSource("Google Drive 도입·공급자·HW 검사 기록", "tvm_checks:intakes,suppliers,hardware"),
            RequiredSource("CI 서명/해시·SBOM 검증 보고서", "tvm_checks:verifications"),
            RequiredSource("GitHub·ECR 배포 증적", "tvm_checks:deployments,coverage"),
        ),
    ),
    "TVM-E-04": ControlProfile(
        method="보안 이벤트·CTI·자산/취약점 맥락·우선순위 규칙·튜닝 기록 대조 + 분석 품질 검토",
        sample="설정된 인스턴스의 완료된 KST 검사 기간 분석 이벤트 전체",
        pass_criteria="분석 시점에 유효한 CTI와 자산·취약점·업무 맥락으로 우선순위·대응 수준이 결정되고 오탐·미탐 개선과 수동 분석 검토를 통과해야 합니다.",
        required_sources=(
            RequiredSource("Wazuh·분석 기록", "tvm_checks:events"),
            RequiredSource("CTI·NetBox·취약점 증적", "tvm_checks:cti,assets"),
            RequiredSource("승인 규칙·개선 검토 기록", "tvm_checks:rules,tuning,coverage"),
        ),
    ),
    "SUP-C-02": ControlProfile(
        method="Dependency-Track 구성요소·취약점 현황 읽기 + 공급망 검토 증적",
        sample="구성된 Dependency-Track project",
        pass_criteria="고위험 공급망 finding이 없거나 소유자·조치기한·승인된 예외가 있어야 합니다. finding이 없다는 결과는 30일 이내 BOM과 7일 이내 분석이 배포 이미지 애플리케이션 패키지의 95% 이상을 같은 이름·버전으로 포함할 때만 통과로 인정합니다.",
        required_sources=(RequiredSource("Dependency-Track", "/api/v1/finding/project/{uuid}, /api/v1/project/{uuid}, /api/v1/component/project/{uuid} (배포 이미지 Trivy report의 애플리케이션 패키지와 대조)"),),
    ),
    "SUP-C-06": ControlProfile(
        method="OpenSSF Scorecard와 필수 OpenSourceMalware package 조회",
        sample="SCORECARD_REPOSITORIES allowlist와 Dependency-Track의 제한된 package inventory",
        pass_criteria="Scorecard 점수가 승인 기준(SCORECARD_MIN_SCORE, 기본 5.0) 이상이고 OpenSourceMalware가 명시적 malicious match를 반환하지 않아야 합니다.",
        required_sources=(
            RequiredSource("OpenSSF Scorecard", "api.securityscorecards.dev/projects/github.com/{owner}/{repo}"),
            RequiredSource("OpenSourceMalware", "api.opensourcemalware.com/functions/v1/check-malicious"),
        ),
    ),
    "SUP-E-04": ControlProfile(
        method="Dependency-Track·OpenSSF Scorecard·필수 OpenSourceMalware 공급망 검토",
        sample="구성된 Dependency-Track project와 SCORECARD_REPOSITORIES allowlist",
        pass_criteria="고위험 Dependency-Track finding과 명시적 OpenSourceMalware malicious match가 없고 Scorecard 점수가 승인 기준(SCORECARD_MIN_SCORE, 기본 5.0) 이상이어야 합니다. Dependency-Track은 30일 이내 BOM과 7일 이내 분석이 배포 이미지 애플리케이션 패키지의 95% 이상을 같은 이름·버전으로 포함할 때만 통과로 인정합니다.",
        required_sources=(
            RequiredSource("Dependency-Track", "/api/v1/finding/project/{uuid}, /api/v1/project/{uuid}, /api/v1/component/project/{uuid} (배포 이미지 Trivy report의 애플리케이션 패키지와 대조)"),
            RequiredSource("OpenSSF Scorecard", "api.securityscorecards.dev/projects/github.com/{owner}/{repo}"),
            RequiredSource("OpenSourceMalware", "api.opensourcemalware.com/functions/v1/check-malicious"),
        ),
    ),
}


def control_profile(control_key: str) -> ControlProfile | None:
    """Return the published profile when this control belongs to the live scope."""

    return CONTROL_PROFILES.get(control_key)


def judgment_basis(control_key: str) -> str | None:
    """Identify the criteria a snapshot was judged under.

    A snapshot keeps its judgment until the next cycle, which is a day to a
    year away.  When the published method, sample, pass criteria, required
    sources or logic revision change, a stored result no longer answers the
    current question: the 2026-10-06 evaluation read an IEM-C-07 "passed"
    taken before the CloudTrail check was deployed.  The worker compares this
    value with the latest snapshot's and re-collects a changed control.
    Adding or removing a collector changes the value too; a change inside a
    collector that keeps the wording needs a new ``revision``.
    """

    profile = CONTROL_PROFILES.get(control_key)
    if profile is None:
        return None
    canonical = json.dumps({
        "method": profile.method,
        "sample": profile.sample,
        "pass_criteria": profile.pass_criteria,
        "required_sources": [
            # The declared-source contract applies only to control-keyed
            # collectors, so only their bases carry its mapping.
            [item.source, item.reference, list(item.labels), item.match_reference] if control_key in COLLECTORS else [item.source, item.reference]
            for item in profile.required_sources
        ],
        "revision": profile.revision,
        **({"source_contract": SOURCE_CONTRACT_VERSION} if control_key in COLLECTORS else {}),
        "collectors": [_collector_identity(item) for item in COLLECTORS.get(control_key, ())],
    }, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + sha256(canonical.encode("utf-8")).hexdigest()


# Bumped when the declared-source contract below changes how results are judged.
SOURCE_CONTRACT_VERSION = "1"


def source_contract_gaps(
    control_key: str,
    observations: list[dict[str, Any]],
    *,
    control_observations: list[dict[str, Any]] | None = None,
    observed_at: datetime | None = None,
) -> list[dict[str, str]]:
    """Inconclusive rows for declared sources a would-be pass never observed.

    A control's pass criteria name its required sources.  When a collector
    returns nothing for one of them (a code path that skips it, a dropped
    row, a label drift), the remaining rows can all pass and the control
    passes without the evidence it declared: the 2026-10-06 evaluation's
    IEM-C-07 pass did not show the CloudTrail signal its criteria require.
    Only results that would otherwise pass are completed; a failure or an
    inconclusive row already keeps the control from passing.  Controls judged
    only by instance-scoped ledger rules declare descriptive sources and are
    not checked.  ``control_observations`` are the control-keyed collectors'
    rows: only they can show a declared source, so an instance ledger row
    that happens to share a label (``Google Drive``) cannot stand in for one.
    """

    profile = CONTROL_PROFILES.get(control_key)
    if profile is None or control_key not in COLLECTORS:
        return []
    if {item.get("judgment") for item in observations} != {"passed"}:
        return []
    evidence = observations if control_observations is None else control_observations
    at = (observed_at or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    gaps: list[dict[str, str]] = []
    reported: set[tuple[str, str]] = set()
    for required in profile.required_sources:
        if any(required.observed_by(row) for row in evidence) or (required.source, required.reference) in reported:
            continue
        reported.add((required.source, required.reference))
        gaps.append({
            "source": required.source,
            "target": "선언된 검증 원천",
            "reference": required.reference,
            "observed_at": at,
            "judgment": "inconclusive",
            "summary": f"이 통제가 판정 기준으로 선언한 검증 원천 '{required.source}'의 관측 결과가 없어 통과로 판정하지 않습니다.",
            "connection_state": "unavailable",
            "kind": "source_contract",
        })
    return gaps


def _collector_identity(collector: Callable[..., Any]) -> str:
    if isinstance(collector, partial):
        arguments = ",".join(repr(item) for item in collector.args)
        return f"{_collector_identity(collector.func)}({arguments})"
    return f"{getattr(collector, '__module__', '')}.{getattr(collector, '__qualname__', type(collector).__name__)}"


class ConnectorError(Exception):
    """A safe connector error that can be shown as an inconclusive result."""


class ConnectorHTTPError(ConnectorError):
    """A provider HTTP error whose status may have a documented meaning.

    ``provider_code`` keeps only a provider's machine-readable error code
    (for example Microsoft Graph's ``error.code``). Error messages and bodies
    are never surfaced because they can contain tenant or request details.
    """

    def __init__(self, status_code: int, provider_code: str | None = None):
        self.status_code = status_code
        self.provider_code = provider_code
        super().__init__(
            "외부 API 읽기 권한 또는 토큰이 유효하지 않습니다."
            if status_code in {401, 403}
            else f"외부 API가 HTTP {status_code} 오류를 반환했습니다."
        )


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def observation(source: str, target: str, reference: str, judgment: str, summary: str, **context: str) -> dict[str, str]:
    return {
        "source": source,
        "target": target,
        "reference": reference,
        "observed_at": now(),
        "judgment": judgment,
        "summary": summary,
        **{key: value for key, value in context.items() if isinstance(value, str) and value},
    }


def _configured(*names: str) -> tuple[str, ...]:
    values = tuple(os.environ.get(name, "").strip() for name in names)
    if not all(values):
        loaded: dict[str, dict[str, Any]] = {}

        def from_secret(name: str) -> str:
            variable = runtime_secret_variable_for(name)
            if variable not in loaded:
                loaded[variable] = _connector_secret_values(variable)
            return str(loaded[variable].get(name, "")).strip()

        values = tuple(value or from_secret(name) for name, value in zip(names, values, strict=True))
    if not all(values):
        required = ", ".join(names)
        raise ConnectorError(
            f"연동 자격증명이 아직 구성되지 않았습니다. {required}를 런타임 환경 변수 또는 "
            "SECURITY_CONNECTOR_SECRET_ID의 JSON에 설정하세요."
        )
    return values


def _connector_secret_values(secret_id_variable: str = "SECURITY_CONNECTOR_SECRET_ID") -> dict[str, Any]:
    """Load external-connector configuration with the runtime's own role.

    The target-account role is deliberately not used here: it can read only
    infrastructure posture, never GapZer0's connector secret.  Keeping this
    lookup separate also prevents recursive role-assumption while resolving
    the target role's ARN.
    """

    secret_id = os.environ.get(secret_id_variable, "").strip()
    if not secret_id:
        return {}
    try:
        payload = _direct_aws_client("secretsmanager").get_secret_value(SecretId=secret_id)
        values = json.loads(payload.get("SecretString", "{}"))
        if not isinstance(values, dict):
            raise ValueError("connector secret must be a JSON object")
        return values
    except (BotoCoreError, ClientError) as error:
        raise _aws_error(error) from error
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise ConnectorError("연동 자격증명 시크릿 형식이 올바르지 않습니다.") from error


def _connector_value(name: str) -> str:
    """Read an environment override or non-disclosed connector secret field."""

    value = os.environ.get(name, "").strip()
    if value:
        return value
    configured = _connector_secret_values(runtime_secret_variable_for(name)).get(name, "")
    return configured.strip() if isinstance(configured, str) else ""


def _optional_configured(name: str) -> str:
    """Read one optional connector value without exposing its value.

    Most NetBox installations use a publicly trusted certificate and need no
    additional setting.  A private, VPC-only installation may explicitly put
    its CA PEM in the connector secret instead.  Leaving the setting unset
    retains Python's normal public trust store; it never disables validation.
    """

    return _connector_value(name)


def _github_open_pull_request_heads(base: str, headers: dict[str, str], repository_name: str) -> tuple[tuple[str, str], ...]:
    """Return current same-repository PR heads, with bounded complete pagination.

    Historic branches and fork heads are deliberately excluded. They are not
    branches of the managed repository; only an open PR created from a branch
    in this repository becomes an APP-E-01 CI/CD target.
    """

    heads: list[tuple[str, str]] = []
    for page in range(1, GITHUB_PULL_REQUEST_PAGE_LIMIT + 1):
        payload = _json_request(
            f"{base}/pulls?state=open&per_page={GITHUB_PULL_REQUEST_PAGE_SIZE}&page={page}", headers=headers,
        )
        if not isinstance(payload, list) or any(not isinstance(item, dict) for item in payload):
            raise ConnectorError("GitHub 열린 Pull Request 목록 응답이 올바르지 않습니다.")
        for pull_request in payload:
            head = pull_request.get("head")
            if not isinstance(head, dict):
                raise ConnectorError("GitHub 열린 Pull Request head 정보가 올바르지 않습니다.")
            head_repository = head.get("repo")
            if not isinstance(head_repository, dict) or head_repository.get("full_name") != repository_name:
                continue
            branch, commit_sha = head.get("ref"), head.get("sha")
            if not isinstance(branch, str) or not branch or not isinstance(commit_sha, str) or not commit_sha:
                raise ConnectorError("GitHub 열린 Pull Request head 정보가 올바르지 않습니다.")
            heads.append((branch, commit_sha))
        if len(payload) < GITHUB_PULL_REQUEST_PAGE_SIZE:
            return tuple(dict.fromkeys(heads))
    raise ConnectorError("GitHub 열린 Pull Request가 너무 많아 전체 CI/CD 범위를 확인하지 못했습니다.")


def _direct_aws_client(service: str, region: str | None = None):
    region = region or os.environ.get("AWS_REGION", "").strip()
    if not region:
        raise ConnectorError("AWS_REGION이 구성되지 않았습니다.")
    return boto3.client(service, region_name=region, config=AWS_CONFIG)


def _aws_client(service: str, region: str | None = None):
    """Create a read-only client for the configured target AWS account.

    Without ``AWS_TARGET_ROLE_ARN`` the existing instance/task role is used.
    With it, the GapZer0 runtime first retrieves the connector configuration
    with its own role, then uses short-lived STS credentials only for target
    posture reads.  No access key is persisted by this module.
    """

    role_arn = os.environ.get("AWS_TARGET_ROLE_ARN", "").strip()
    external_id = os.environ.get("AWS_TARGET_ROLE_EXTERNAL_ID", "").strip()
    if not role_arn:
        secret_values = _connector_secret_values()
        configured_role = secret_values.get("AWS_TARGET_ROLE_ARN", "")
        configured_external_id = secret_values.get("AWS_TARGET_ROLE_EXTERNAL_ID", "")
        role_arn = configured_role.strip() if isinstance(configured_role, str) else ""
        if not external_id and isinstance(configured_external_id, str):
            external_id = configured_external_id.strip()
    elif not external_id:
        configured_external_id = _connector_secret_values().get("AWS_TARGET_ROLE_EXTERNAL_ID", "")
        if isinstance(configured_external_id, str):
            external_id = configured_external_id.strip()
    if not role_arn:
        return _direct_aws_client(service, region)
    if not role_arn.startswith("arn:") or ":role/" not in role_arn:
        raise ConnectorError("AWS 대상 읽기 Role ARN 형식이 올바르지 않습니다.")
    assume_args: dict[str, str] = {"RoleArn": role_arn, "RoleSessionName": "gapzero-live-read"}
    if external_id:
        assume_args["ExternalId"] = external_id
    try:
        credentials = _direct_aws_client("sts").assume_role(**assume_args)["Credentials"]
        return boto3.client(
            service,
            region_name=region or os.environ["AWS_REGION"].strip(),
            config=AWS_CONFIG,
            aws_access_key_id=credentials["AccessKeyId"],
            aws_secret_access_key=credentials["SecretAccessKey"],
            aws_session_token=credentials["SessionToken"],
        )
    except (BotoCoreError, ClientError, KeyError) as error:
        raise _aws_error(error) from error


def _aws_error(error: Exception) -> ConnectorError:
    if isinstance(error, ClientError):
        code = error.response.get("Error", {}).get("Code", "AWS_ERROR")
        if code in {"AccessDenied", "AccessDeniedException", "UnauthorizedOperation"}:
            return ConnectorError("AWS 읽기 권한이 부족합니다.")
        return ConnectorError(f"AWS API가 {code} 오류를 반환했습니다.")
    if isinstance(error, BotoCoreError):
        return ConnectorError("AWS 자격증명 또는 네트워크에 연결할 수 없습니다.")
    return ConnectorError("AWS 수집을 완료하지 못했습니다.")


S3_PUBLIC_ACCESS_BLOCK_FIELDS = ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets")


def _account_public_access_block() -> dict[str, str]:
    """Judge the account-level S3 Block Public Access setting.

    Bucket-level blocks can be removed one bucket at a time; the account
    setting is the guard that prevents a new or changed bucket from becoming
    public.  Every bucket having its own block does not prove it is on.
    """

    reference = "s3control:GetPublicAccessBlock"
    try:
        account_id = _aws_client("sts").get_caller_identity()["Account"]
        client = _aws_client("s3control")
        try:
            block = client.get_public_access_block(AccountId=account_id)["PublicAccessBlockConfiguration"]
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") == "NoSuchPublicAccessBlockConfiguration":
                return observation("AWS S3 API", "AWS account", reference, "failed", "계정 수준 S3 퍼블릭 액세스 차단이 설정되지 않았습니다.")
            raise
        off = [field for field in S3_PUBLIC_ACCESS_BLOCK_FIELDS if block.get(field) is not True]
        if off:
            return observation("AWS S3 API", "AWS account", reference, "failed", f"계정 수준 S3 퍼블릭 액세스 차단 중 {', '.join(off)}가 꺼져 있습니다.")
        return observation("AWS S3 API", "AWS account", reference, "passed", "계정 수준 S3 퍼블릭 액세스 차단 4개 항목이 모두 켜져 있습니다.")
    except ConnectorError as error:
        return observation("AWS S3 API", "AWS account", reference, "inconclusive", str(error))
    except Exception as error:
        return observation("AWS S3 API", "AWS account", reference, "inconclusive", str(_aws_error(error)))


def scf_c_01_prowler_baseline() -> list[dict[str, str]]:
    """The published SCF-C-01 criterion requires a Prowler baseline.

    No collector reads that baseline yet: the scheduled Prowler runs carry
    only the INF-C-01, INF-E-01 and TVM-C-01 check sets, and the manual
    import allowlist has no SCF-C-01 entry.  Until one exists the control
    must not pass on S3 evidence alone.
    """

    return [observation(
        "Prowler OSS", "Prowler baseline", "evidence:prowler-import", "inconclusive",
        "SCF-C-01 판정 기준의 Prowler 기준선(High·Critical 구성 위반) 결과가 아직 수집 경로에 연결되지 않았습니다. S3 결과만으로는 통과로 판정하지 않습니다.",
    )]


def aws_s3_baseline() -> list[dict[str, str]]:
    try:
        client = _aws_client("s3")
        buckets = client.list_buckets().get("Buckets", [])
        account = _account_public_access_block()
        account_blocked = account["judgment"] == "passed"
        results: list[dict[str, str]] = [account]
        for bucket in buckets:
            name = bucket["Name"]
            try:
                try:
                    block = client.get_public_access_block(Bucket=name)["PublicAccessBlockConfiguration"]
                except ClientError as error:
                    # A bucket without its own block inherits a complete
                    # account-level block; without one it is unprotected.
                    if error.response.get("Error", {}).get("Code") != "NoSuchPublicAccessBlockConfiguration":
                        raise
                    block = {field: account_blocked for field in S3_PUBLIC_ACCESS_BLOCK_FIELDS}
                encrypted = True
                try:
                    client.get_bucket_encryption(Bucket=name)
                except ClientError as error:
                    if error.response.get("Error", {}).get("Code") != "ServerSideEncryptionConfigurationNotFoundError":
                        raise
                    encrypted = False
                blocked = all(block.get(field, False) for field in S3_PUBLIC_ACCESS_BLOCK_FIELDS)
                result = "passed" if blocked and encrypted else "failed"
                detail = "공개 접근 차단과 기본 암호화가 적용되었습니다." if result == "passed" else "공개 접근 차단 또는 기본 암호화가 누락되었습니다."
                results.append(observation("AWS S3 API", name, f"s3://{name}", result, detail))
            except ClientError as error:
                results.append(observation("AWS S3 API", name, f"s3://{name}", "inconclusive", _aws_error(error).args[0]))
        if not buckets:
            # An empty listing is indistinguishable from a scoped or failed read.
            results.append(observation("AWS S3 API", "AWS account", "s3:ListBuckets", "inconclusive", "검사 대상 S3 버킷을 하나도 읽지 못해 버킷 구성을 판정하지 않았습니다."))
        return results
    except Exception as error:  # Convert provider failure into a visible non-pass result.
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return [observation("AWS S3 API", "AWS account", "s3:ListBuckets", "inconclusive", str(safe))]


def aws_network_baseline() -> list[dict[str, str]]:
    try:
        client = _aws_client("ec2")
        try:
            baseline, context_id = _netbox_network_baseline()
        except ConnectorError as error:
            # AWS observations still have value without NetBox, but only the
            # narrow, high-confidence SSH/RDP check may be passed.  The rest
            # must not claim that an unknown VPC is approved.
            results = _security_group_observations(client)
            results.append(observation(
                "NetBox network baseline",
                "AWS network inventory",
                "netbox:config-context",
                "inconclusive",
                f"NetBox 승인 기준선을 읽지 못했습니다: {error}",
            ))
            results.extend(_network_acl_observations(client))
            results.extend(_route_table_observations(client))
            results.append(_flow_log_observation(client))
            return results

        results = [observation(
            "NetBox network baseline",
            "AWS network inventory",
            f"netbox:config-context/{context_id}",
            "passed",
            f"NetBox 승인 기준선이 AWS VPC {len(baseline)}개를 대상으로 활성화되어 있습니다.",
        )]
        results.extend(_netbox_network_baseline_observations(baseline, context_id))
        results.extend(_vpc_coverage_observations(client, baseline))
        results.extend(_security_group_observations(client, baseline))
        results.extend(_network_acl_observations(client, baseline))
        results.extend(_route_table_observations(client, baseline))
        results.extend(_flow_log_observations(client, baseline))
        return results
    except Exception as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return [observation("AWS EC2 Security Groups", "AWS account", "ec2:DescribeSecurityGroups", "inconclusive", str(safe))]


def _is_public_cidr(values: list[str | None]) -> bool:
    return any(cidr in {"0.0.0.0/0", "::/0"} for cidr in values)


def _exposes_admin_port(protocol: str | None, from_port: int | None, to_port: int | None) -> bool:
    """Return whether one ACL/SG rule covers SSH or RDP.

    A VPC network ACL with protocol ``-1`` applies to every port even though it
    has no PortRange.  Security groups typically have a numeric port range.
    Public web rules alone must not be classified as an admin exposure.
    """

    if str(protocol) == "-1":
        return True
    return (
        from_port is not None
        and to_port is not None
        and (from_port <= 22 <= to_port or from_port <= 3389 <= to_port)
    )


# SNS-C-01 forbids internet-wide SSH/RDP and database administration ports
# outright.  A NetBox approval cannot make them acceptable: the baseline
# governs service ports such as 80/443.
RESTRICTED_PUBLIC_PORTS = {
    22: "SSH", 3389: "RDP", 1433: "SQL Server", 1521: "Oracle", 3306: "MySQL",
    5432: "PostgreSQL", 6379: "Redis", 27017: "MongoDB",
}


def _restricted_ports(protocol: str | None, from_port: int | None, to_port: int | None) -> list[str]:
    """Names of restricted ports one TCP (or all-protocol) rule exposes."""

    if str(protocol) == "-1":
        return sorted(set(RESTRICTED_PUBLIC_PORTS.values()))
    if str(protocol) not in {"tcp", "6"} or not isinstance(from_port, int) or not isinstance(to_port, int):
        return []
    return [name for port, name in sorted(RESTRICTED_PUBLIC_PORTS.items()) if from_port <= port <= to_port]


def _port_list(value: Any, field: str) -> frozenset[int]:
    if not isinstance(value, list) or any(isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535 for port in value):
        raise ConnectorError(f"NetBox 기준선의 {field} 값은 1~65535 정수 목록이어야 합니다.")
    return frozenset(value)


def _netbox_network_baseline() -> tuple[dict[str, dict[str, Any]], str]:
    """Read and validate the approved AWS network baseline from NetBox.

    The connector deliberately reads one Config Context by id.  It does not
    crawl or mutate the IPAM/DCIM inventory, and it never returns the API token
    or the full configuration context to the browser.
    """

    base_url, token, context_id = _configured(
        "NETBOX_API_URL", "NETBOX_API_TOKEN", "NETBOX_NETWORK_BASELINE_CONTEXT_ID"
    )
    if not base_url.startswith("https://"):
        raise ConnectorError("NetBox API URL은 HTTPS여야 합니다.")
    if not context_id.isdecimal() or int(context_id) <= 0:
        raise ConnectorError("NetBox network baseline context ID가 올바르지 않습니다.")

    context = _netbox_context()
    response = _json_request(
        f"{base_url.rstrip('/')}/api/extras/config-contexts/{quote(context_id, safe='')}/",
        headers=_netbox_headers(token),
        context=context,
    )
    if not isinstance(response, dict) or response.get("is_active") is not True:
        raise ConnectorError("활성 NetBox network baseline context를 찾지 못했습니다.")
    data = response.get("data")
    if not isinstance(data, dict) or data.get("schema_version") != NETBOX_NETWORK_BASELINE_SCHEMA:
        raise ConnectorError("NetBox network baseline schema version이 맞지 않습니다.")
    vpcs = data.get("aws_vpcs")
    if not isinstance(vpcs, dict) or not vpcs:
        raise ConnectorError("NetBox network baseline에 AWS VPC 기준이 없습니다.")

    baseline: dict[str, dict[str, Any]] = {}
    for vpc_id, policy in vpcs.items():
        if not isinstance(vpc_id, str) or not vpc_id.startswith("vpc-") or not isinstance(policy, dict):
            raise ConnectorError("NetBox network baseline의 VPC 항목 형식이 올바르지 않습니다.")
        missing = NETBOX_NETWORK_BASELINE_FIELDS.difference(policy)
        if missing:
            raise ConnectorError("NetBox network baseline의 VPC 기준 필드가 누락되었습니다.")
        if not isinstance(policy["allow_internet_gateway"], bool) or not isinstance(policy["require_vpc_flow_logs"], bool):
            raise ConnectorError("NetBox network baseline의 boolean 필드 형식이 올바르지 않습니다.")
        baseline[vpc_id] = {
            "allow_internet_gateway": policy["allow_internet_gateway"],
            "allowed_public_tcp_ports": _port_list(policy["allowed_public_tcp_ports"], "allowed_public_tcp_ports"),
            "allowed_public_udp_ports": _port_list(policy["allowed_public_udp_ports"], "allowed_public_udp_ports"),
            "require_vpc_flow_logs": policy["require_vpc_flow_logs"],
        }
    return baseline, context_id


def _netbox_network_baseline_observations(baseline: dict[str, dict[str, Any]], context_id: str) -> list[dict[str, str]]:
    """Expose the approved, non-secret per-VPC baseline in the saved snapshot.

    The verification screen must show operators the exact values that the AWS
    observations were compared against.  These values are approval metadata,
    not NetBox credentials; the API token and the full Config Context payload
    still never leave the connector process.
    """

    def ports(values: frozenset[int]) -> str:
        return ", ".join(str(port) for port in sorted(values)) or "없음"

    return [
        observation(
            "NetBox network baseline",
            vpc_id,
            f"netbox:config-context/{context_id}",
            "passed",
            "현재 승인 설정: "
            f"인터넷 게이트웨이 {'허용' if policy['allow_internet_gateway'] else '금지'} · "
            f"공개 TCP {ports(policy['allowed_public_tcp_ports'])} · "
            f"공개 UDP {ports(policy['allowed_public_udp_ports'])} · "
            f"VPC Flow Log(ACTIVE·ALL·전달 성공) {'필수' if policy['require_vpc_flow_logs'] else '예외 승인'}.",
            kind="network_baseline",
        )
        for vpc_id, policy in sorted(baseline.items())
    ]


def _netbox_context() -> ssl.SSLContext:
    """Keep HTTPS verification on while optionally extending trust for NetBox.

    ``NETBOX_CA_BUNDLE`` may be a mounted CA-file path or a PEM string held in
    the connector secret.  The latter is useful for a VPC-only NetBox endpoint
    that uses an internal CA.  An absent value uses only the system trust
    store; a malformed value is a visible inconclusive connector error.
    """

    bundle = _optional_configured("NETBOX_CA_BUNDLE")
    try:
        if not bundle:
            return ssl.create_default_context()
        if "-----BEGIN CERTIFICATE-----" in bundle:
            return ssl.create_default_context(cadata=bundle)
        return ssl.create_default_context(cafile=bundle)
    except (OSError, ssl.SSLError) as error:
        raise ConnectorError("NetBox CA 번들을 검증할 수 없습니다.") from error


def _netbox_headers(token: str) -> dict[str, str]:
    """Use NetBox's token-prefix contract consistently for every read path."""

    scheme = "Bearer" if token.startswith("nbt_") else "Token"
    return {"Accept": "application/json", "Authorization": f"{scheme} {token}"}


def _vpc_coverage_observations(client: Any, baseline: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    try:
        observed_vpcs: set[str] = set()
        for page in client.get_paginator("describe_vpcs").paginate():
            observed_vpcs.update(vpc["VpcId"] for vpc in page.get("Vpcs", []) if isinstance(vpc.get("VpcId"), str))
        unknown = observed_vpcs.difference(baseline)
        stale = set(baseline).difference(observed_vpcs)
        if unknown or stale:
            details = []
            if unknown:
                details.append(f"AWS VPC {len(unknown)}개가 NetBox 기준선에 없습니다")
            if stale:
                details.append(f"NetBox VPC 기준 {len(stale)}개가 현재 리전에 없습니다")
            return [observation(
                "AWS VPC inventory",
                "AWS account",
                "ec2:DescribeVpcs",
                "inconclusive",
                "; ".join(details) + ". 정본을 동기화한 뒤 다시 판정해야 합니다.",
            )]
        return [observation(
            "AWS VPC inventory",
            "AWS account",
            "ec2:DescribeVpcs",
            "passed",
            f"현재 리전의 AWS VPC {len(observed_vpcs)}개가 NetBox 기준선에 모두 등록되어 있습니다.",
        )]
    except Exception as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return [observation("AWS VPC inventory", "AWS account", "ec2:DescribeVpcs", "inconclusive", str(safe))]


def _permission_within_ports(permission: dict[str, Any], policy: dict[str, Any]) -> bool:
    protocol = str(permission.get("IpProtocol"))
    # Security groups use ``tcp``/``udp`` while EC2 Network ACL entries expose
    # the equivalent IANA protocol numbers 6/17.
    if protocol in {"tcp", "6"}:
        allowed = policy["allowed_public_tcp_ports"]
    elif protocol in {"udp", "17"}:
        allowed = policy["allowed_public_udp_ports"]
    else:
        return False
    from_port, to_port = permission.get("FromPort"), permission.get("ToPort")
    if isinstance(from_port, bool) or isinstance(to_port, bool) or not isinstance(from_port, int) or not isinstance(to_port, int):
        return False
    return 1 <= from_port <= to_port <= 65535 and set(range(from_port, to_port + 1)).issubset(allowed)


def _security_group_observations(client: Any, baseline: dict[str, dict[str, Any]] | None = None) -> list[dict[str, str]]:
    try:
        findings: list[dict[str, str]] = []
        paginator = client.get_paginator("describe_security_groups")
        for page in paginator.paginate():
            for group in page.get("SecurityGroups", []):
                public_permissions = []
                for permission in group.get("IpPermissions", []):
                    internet = [item.get("CidrIp") for item in permission.get("IpRanges", [])] + [item.get("CidrIpv6") for item in permission.get("Ipv6Ranges", [])]
                    if _is_public_cidr(internet):
                        public_permissions.append(permission)
                if not public_permissions:
                    continue
                if baseline is None:
                    for permission in public_permissions:
                        if _exposes_admin_port(permission.get("IpProtocol"), permission.get("FromPort"), permission.get("ToPort")):
                            from_port, to_port = permission.get("FromPort"), permission.get("ToPort")
                            port_range = "전체 포트" if str(permission.get("IpProtocol")) == "-1" else f"{from_port}-{to_port}"
                            findings.append(observation(
                                "AWS EC2 Security Groups",
                                group.get("GroupName", group["GroupId"]),
                                f"ec2:security-group/{group['GroupId']}",
                                "failed",
                                f"인터넷 전체에 관리 포트 {port_range} 인바운드가 열려 있습니다.",
                            ))
                    continue
                policy = baseline.get(group.get("VpcId"))
                restricted = sorted({
                    name for permission in public_permissions
                    for name in _restricted_ports(permission.get("IpProtocol"), permission.get("FromPort"), permission.get("ToPort"))
                })
                if restricted:
                    findings.append(observation(
                        "AWS EC2 Security Groups",
                        group.get("GroupName", group["GroupId"]),
                        f"ec2:security-group/{group['GroupId']}",
                        "failed",
                        f"인터넷 전체에 관리·DB 포트({', '.join(restricted)}) 인바운드가 열려 있습니다. NetBox 기준선의 승인과 무관하게 금지된 노출입니다.",
                    ))
                elif policy is None:
                    findings.append(observation(
                        "AWS EC2 Security Groups",
                        group.get("GroupName", group["GroupId"]),
                        f"ec2:security-group/{group['GroupId']}",
                        "inconclusive",
                        "이 보안 그룹의 VPC가 NetBox 승인 기준선에 없습니다.",
                    ))
                elif not all(_permission_within_ports(permission, policy) for permission in public_permissions):
                    findings.append(observation(
                        "AWS EC2 Security Groups",
                        group.get("GroupName", group["GroupId"]),
                        f"ec2:security-group/{group['GroupId']}",
                        "failed",
                        "인터넷 전체 인바운드가 NetBox 승인 포트 기준을 벗어납니다.",
                    ))
                else:
                    findings.append(observation(
                        "AWS EC2 Security Groups",
                        group.get("GroupName", group["GroupId"]),
                        f"ec2:security-group/{group['GroupId']}",
                        "passed",
                        "인터넷 전체 인바운드가 NetBox 승인 포트 기준과 일치합니다.",
                    ))
        if findings:
            return findings
        safe_summary = "인터넷 전체에 열린 SSH/RDP 인바운드 규칙을 찾지 못했습니다." if baseline is None else "인터넷 전체 인바운드 규칙이 없거나 모두 NetBox 승인 기준과 일치합니다."
        return [observation("AWS EC2 Security Groups", "AWS account", "ec2:DescribeSecurityGroups", "passed", safe_summary)]
    except Exception as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return [observation("AWS EC2 Security Groups", "AWS account", "ec2:DescribeSecurityGroups", "inconclusive", str(safe))]


def _network_acl_observations(client: Any, baseline: dict[str, dict[str, Any]] | None = None) -> list[dict[str, str]]:
    """Compare public inbound NACL rules against the per-VPC NetBox policy.

    This is a rule-level boundary check, not a claim that a specific packet can
    reach a workload: NACLs are stateless and routes/security groups remain
    separate observations.
    """

    try:
        findings: list[dict[str, str]] = []
        public_admin_rules = 0
        paginator = client.get_paginator("describe_network_acls")
        for page in paginator.paginate():
            for network_acl in page.get("NetworkAcls", []):
                public_entries = []
                for entry in network_acl.get("Entries", []):
                    port_range = entry.get("PortRange", {})
                    cidrs = [entry.get("CidrBlock"), entry.get("Ipv6CidrBlock")]
                    if (
                        not entry.get("Egress", False)
                        and entry.get("RuleAction") == "allow"
                        and _is_public_cidr(cidrs)
                    ):
                        public_entries.append({
                            "IpProtocol": entry.get("Protocol"),
                            "FromPort": port_range.get("From"),
                            "ToPort": port_range.get("To"),
                        })
                        if _exposes_admin_port(entry.get("Protocol"), port_range.get("From"), port_range.get("To")):
                            public_admin_rules += 1
                if not public_entries or baseline is None:
                    continue
                policy = baseline.get(network_acl.get("VpcId"))
                reference = f"ec2:network-acl/{network_acl.get('NetworkAclId', 'unknown')}"
                restricted = _nacl_restricted_exposure(network_acl.get("Entries", []))
                if restricted:
                    findings.append(observation("AWS VPC Network ACLs", "VPC network ACL", reference, "failed", f"인터넷 전체에 관리·DB 포트({', '.join(restricted)})를 허용하는 NACL 규칙이 있습니다. NetBox 기준선의 승인과 무관하게 금지된 노출입니다."))
                elif policy is None:
                    findings.append(observation("AWS VPC Network ACLs", "VPC network ACL", reference, "inconclusive", "이 NACL의 VPC가 NetBox 승인 기준선에 없습니다."))
                elif not all(_permission_within_ports(entry, policy) for entry in public_entries):
                    findings.append(observation("AWS VPC Network ACLs", "VPC network ACL", reference, "failed", "인터넷 전체 허용 NACL 규칙이 NetBox 승인 포트 기준을 벗어납니다."))
                else:
                    findings.append(observation("AWS VPC Network ACLs", "VPC network ACL", reference, "passed", "인터넷 전체 허용 NACL 규칙이 NetBox 승인 포트 기준과 일치합니다."))
        if baseline is not None:
            return findings or [observation("AWS VPC Network ACLs", "AWS account", "ec2:DescribeNetworkAcls", "passed", "인터넷 전체 허용 NACL 인바운드 규칙이 없거나 모두 NetBox 승인 기준과 일치합니다.")]
        return [observation(
            "AWS VPC Network ACLs",
            "AWS account",
            "ec2:DescribeNetworkAcls",
            "inconclusive",
            f"인터넷 전체에 열려 있는 관리 포트 허용 NACL 규칙 {public_admin_rules}건을 읽었습니다. 효과적 접근 판정에는 NetBox 승인 기준선 대조가 필요합니다.",
        )]
    except Exception as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return [observation("AWS VPC Network ACLs", "AWS account", "ec2:DescribeNetworkAcls", "inconclusive", str(safe))]


def _route_table_observations(client: Any, baseline: dict[str, dict[str, Any]] | None = None) -> list[dict[str, str]]:
    try:
        internet_routes = 0
        findings: list[dict[str, str]] = []
        paginator = client.get_paginator("describe_route_tables")
        for page in paginator.paginate():
            for table in page.get("RouteTables", []):
                routes = [
                    route for route in table.get("Routes", [])
                    if route.get("GatewayId", "").startswith("igw-")
                    and route.get("DestinationCidrBlock") in {"0.0.0.0/0", "::/0"}
                ]
                internet_routes += len(routes)
                if not routes or baseline is None:
                    continue
                policy = baseline.get(table.get("VpcId"))
                reference = f"ec2:route-table/{table.get('RouteTableId', 'unknown')}"
                if policy is None:
                    findings.append(observation("AWS VPC Route Tables", "VPC route table", reference, "inconclusive", "이 라우팅 테이블의 VPC가 NetBox 승인 기준선에 없습니다."))
                elif policy["allow_internet_gateway"]:
                    findings.append(observation("AWS VPC Route Tables", "VPC route table", reference, "passed", "인터넷 게이트웨이 기본 경로가 NetBox 기준선에서 승인되었습니다."))
                else:
                    findings.append(observation("AWS VPC Route Tables", "VPC route table", reference, "failed", "인터넷 게이트웨이 기본 경로가 NetBox 기준선에서 허용되지 않았습니다."))
        if baseline is not None:
            return findings or [observation("AWS VPC Route Tables", "AWS account", "ec2:DescribeRouteTables", "passed", "인터넷 게이트웨이 기본 경로가 없거나 모두 NetBox 기준선과 일치합니다.")]
        return [observation(
            "AWS VPC Route Tables",
            "AWS account",
            "ec2:DescribeRouteTables",
            "inconclusive",
            f"인터넷 게이트웨이 기본 경로 {internet_routes}건을 읽었습니다. 경로의 승인 여부는 NetBox 승인 기준선 대조가 필요합니다.",
        )]
    except Exception as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return [observation("AWS VPC Route Tables", "AWS account", "ec2:DescribeRouteTables", "inconclusive", str(safe))]


# ``FlowLogStatus`` has a single documented value, ``ACTIVE``: it says the
# flow log exists, not that its records arrive.  Delivery is reported
# separately.  AWS documents these three ``DeliverLogsErrorMessage`` values;
# any other text is reduced to a generic description because provider error
# text is never surfaced verbatim.
FLOW_LOG_DELIVERY_ERRORS = {
    "Access error": "Access error: Flow Log 역할에 대상에 기록할 권한이 없습니다",
    "Rate limited": "Rate limited: 대상 서비스가 기록을 제한하고 있습니다",
    "Unknown error": "Unknown error: AWS 내부 전달 오류입니다",
}


@dataclass(frozen=True)
class FlowLogDelivery:
    """Whether one Flow Log is proven to deliver records."""

    flow_log_id: str
    resource_id: str
    traffic_type: str
    state: str  # "delivering", "failed" or "unknown"
    detail: str


def _flow_log_delivery(flow_log: dict[str, Any]) -> FlowLogDelivery:
    """Classify a DescribeFlowLogs item by delivery, not by existence.

    Only ``ACTIVE`` with ``DeliverLogsStatus == "SUCCESS"`` counts as a log
    that is being written.  ``FAILED`` is a defect.  An absent or unexpected
    delivery status cannot be proven either way and stays ``unknown``.
    """

    flow_log_id = str(flow_log.get("FlowLogId") or "unknown")
    resource_id = str(flow_log.get("ResourceId") or "")
    traffic_type = str(flow_log.get("TrafficType") or "")
    if flow_log.get("FlowLogStatus") != "ACTIVE":
        return FlowLogDelivery(flow_log_id, resource_id, traffic_type, "unknown", "Flow Log 상태(FlowLogStatus)가 ACTIVE로 보고되지 않았습니다")
    status = flow_log.get("DeliverLogsStatus")
    if status == "SUCCESS":
        return FlowLogDelivery(flow_log_id, resource_id, traffic_type, "delivering", "전달 상태 SUCCESS")
    if status == "FAILED":
        message = flow_log.get("DeliverLogsErrorMessage")
        detail = FLOW_LOG_DELIVERY_ERRORS.get(message, "전달 오류가 보고되었습니다") if isinstance(message, str) else "전달 오류가 보고되었습니다"
        return FlowLogDelivery(flow_log_id, resource_id, traffic_type, "failed", f"전달 실패({detail})")
    return FlowLogDelivery(flow_log_id, resource_id, traffic_type, "unknown", "전달 상태(DeliverLogsStatus)가 응답에 없습니다")


def _flow_log_deliveries(client: Any) -> list[FlowLogDelivery]:
    # Sorted so the evidence reference does not change with AWS response order.
    return sorted(
        (
            _flow_log_delivery(flow_log)
            for page in client.get_paginator("describe_flow_logs").paginate()
            for flow_log in page.get("FlowLogs", [])
            if isinstance(flow_log, dict)
        ),
        key=lambda item: item.flow_log_id,
    )


def _vpc_flow_log_judgment(vpc_id: str, deliveries: list[FlowLogDelivery], *, require_all_traffic: bool) -> tuple[str, str, str]:
    """Return (judgment, reference, summary) for one VPC's required Flow Log.

    The VPC passes when at least one VPC-scope log of the required traffic
    type is delivering.  Otherwise a log that exists but cannot deliver is
    named in the failure, because a delivering-looking log that writes
    nothing is exactly the false pass this check exists to prevent.
    """

    scope = [item for item in deliveries if item.resource_id == vpc_id]
    eligible = [item for item in scope if item.traffic_type == "ALL" or not require_all_traffic]
    label = "ALL Traffic Flow Log" if require_all_traffic else "Flow Log"
    delivering = next((item for item in eligible if item.state == "delivering"), None)
    if delivering:
        return "passed", f"ec2:flow-log/{delivering.flow_log_id}", f"VPC {vpc_id}의 {label} {delivering.flow_log_id}가 ACTIVE이고 전달 상태가 SUCCESS입니다."
    broken = next((item for item in eligible if item.state == "failed"), None)
    unknown = next((item for item in eligible if item.state == "unknown"), None)
    if unknown:
        # An unknown log may still be delivering, so the VPC is undecided
        # even when another log has visibly failed.
        also = f" 같은 VPC의 {broken.flow_log_id}는 {broken.detail}입니다." if broken else ""
        return "inconclusive", f"ec2:flow-log/{unknown.flow_log_id}", f"VPC {vpc_id}의 {label} {unknown.flow_log_id}는 {unknown.detail}. 기록이 전달되는지 확인하지 못했습니다.{also}"
    if broken:
        return "failed", f"ec2:flow-log/{broken.flow_log_id}", f"VPC {vpc_id}의 {label} {broken.flow_log_id}가 있지만 {broken.detail}. 로그가 쌓이지 않으므로 통과로 볼 수 없습니다."
    partial = sorted({item.traffic_type or "미상" for item in scope})
    extra = f" (트래픽 유형 {', '.join(partial)} Flow Log만 있습니다)" if partial else ""
    return "failed", f"ec2:vpc/{vpc_id}", f"VPC {vpc_id}에서 전달 중인 {label}를 찾지 못했습니다{extra}."


def _flow_log_observations(client: Any, baseline: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    try:
        deliveries = _flow_log_deliveries(client)
        results = []
        for vpc_id, policy in baseline.items():
            if not policy["require_vpc_flow_logs"]:
                results.append(observation("AWS VPC Flow Logs", vpc_id, f"ec2:vpc/{vpc_id}", "passed", "이 VPC의 Flow Log 요구사항은 NetBox 기준선에서 명시적으로 면제되었습니다."))
                continue
            judgment, reference, summary = _vpc_flow_log_judgment(vpc_id, deliveries, require_all_traffic=True)
            results.append(observation("AWS VPC Flow Logs", vpc_id, reference, judgment, summary))
        return results
    except Exception as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return [observation("AWS VPC Flow Logs", "AWS account", "ec2:DescribeFlowLogs", "inconclusive", str(safe))]


def _flow_log_observation(client: Any) -> dict[str, str]:
    """Report counts without treating account-wide presence as compliance."""

    try:
        deliveries = _flow_log_deliveries(client)
        delivering = sum(1 for item in deliveries if item.state == "delivering")
        failed = sum(1 for item in deliveries if item.state == "failed")
        unknown = sum(1 for item in deliveries if item.state == "unknown")
        return observation(
            "AWS VPC Flow Logs",
            "AWS account",
            "ec2:DescribeFlowLogs",
            "inconclusive",
            f"VPC Flow Logs {len(deliveries)}건 중 전달 성공 {delivering}건, 전달 실패 {failed}건, 전달 상태 미확인 {unknown}건을 읽었습니다. "
            "Flow Log 요구 VPC는 NetBox 승인 기준선으로 확정해야 합니다.",
        )
    except Exception as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return observation("AWS VPC Flow Logs", "AWS account", "ec2:DescribeFlowLogs", "inconclusive", str(safe))


def _iem_c_04_integer(name: str, *, minimum: int, maximum: int) -> int:
    """Read a bounded IEM-C-04 threshold without exposing its raw setting."""

    raw = _connector_value(name)
    try:
        value = int(raw)
    except ValueError as error:
        raise ConnectorError(f"{name}에 {minimum}~{maximum} 범위의 정수를 설정해야 합니다.") from error
    if not minimum <= value <= maximum:
        raise ConnectorError(f"{name}에 {minimum}~{maximum} 범위의 정수를 설정해야 합니다.")
    return value


def _iem_c_04_log_groups() -> list[str]:
    raw = _connector_value("IEM_C04_AWS_FLOW_LOG_GROUPS")
    if not raw:
        raise ConnectorError("IEM_C04_AWS_FLOW_LOG_GROUPS가 설정되지 않았습니다. 검증할 VPC Flow Log group을 JSON 배열로 설정하세요.")
    try:
        groups = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ConnectorError("IEM_C04_AWS_FLOW_LOG_GROUPS는 JSON 배열로 설정해야 합니다.") from error
    allowed = set("._-/#ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")
    if (
        not isinstance(groups, list)
        or not 1 <= len(groups) <= 50
        or any(not isinstance(group, str) or not 1 <= len(group) <= 512 or set(group) - allowed for group in groups)
    ):
        raise ConnectorError("IEM_C04_AWS_FLOW_LOG_GROUPS에 1~50개의 유효한 CloudWatch Log group을 설정해야 합니다.")
    return list(dict.fromkeys(groups))


def _cloudwatch_insights_rows(rows: Any) -> list[list[dict[str, str]]]:
    if (
        not isinstance(rows, list)
        or len(rows) > IEM_C04_MAX_RESULT_ROWS
        or any(
            not isinstance(row, list)
            or any(
                not isinstance(cell, dict)
                or not isinstance(cell.get("field"), str)
                or not isinstance(cell.get("value"), str)
                for cell in row
            )
            for row in rows
        )
    ):
        raise ConnectorError("CloudWatch Logs Insights 결과 형식 또는 항목 제한이 올바르지 않습니다.")
    return rows


def _cloudwatch_insights_results(
    client: Any,
    *,
    groups: list[str],
    queries: dict[str, str],
    start: datetime,
    end: datetime,
) -> dict[str, list[list[dict[str, str]]]]:
    """Run bounded Logs Insights queries together and wait for all of them.

    Logs Insights is asynchronous and routinely needs several seconds; the
    queries are started together so the request stays inside the API timeout.
    Unfinished queries are stopped before reporting a timeout.
    """

    query_ids: dict[str, str] = {}
    results: dict[str, list[list[dict[str, str]]]] = {}
    try:
        for name, query in queries.items():
            started = client.start_query(
                logGroupNames=groups,
                startTime=int(start.timestamp()),
                endTime=int(end.timestamp()),
                queryString=query,
            )
            query_id = started.get("queryId") if isinstance(started, dict) else None
            if not isinstance(query_id, str) or not query_id:
                raise ConnectorError("CloudWatch Logs Insights query ID를 받지 못했습니다.")
            query_ids[name] = query_id

        deadline = time.monotonic() + IEM_C04_QUERY_TIMEOUT_SECONDS
        while True:
            for name, query_id in query_ids.items():
                if name in results:
                    continue
                result = client.get_query_results(queryId=query_id)
                if not isinstance(result, dict):
                    raise ConnectorError("CloudWatch Logs Insights 결과 형식이 올바르지 않습니다.")
                status = result.get("status")
                if status == "Complete":
                    results[name] = _cloudwatch_insights_rows(result.get("results"))
                elif status in {"Failed", "Cancelled", "Timeout", "Unknown"}:
                    raise ConnectorError("CloudWatch Logs Insights query가 완료되지 않았습니다.")
            if len(results) == len(query_ids):
                return results
            if time.monotonic() >= deadline:
                raise ConnectorError("CloudWatch Logs Insights query가 제한 시간 안에 완료되지 않았습니다.")
            time.sleep(IEM_C04_QUERY_POLL_SECONDS)
    except Exception:
        # Do not leave a started query running after any failure.
        for name, query_id in query_ids.items():
            if name not in results:
                try:
                    client.stop_query(queryId=query_id)
                except Exception:
                    pass
        raise


def _cloudwatch_field(row: list[dict[str, str]], field: str) -> str | None:
    return next((cell["value"] for cell in row if cell["field"] == field), None)


def _cloudwatch_timestamp(value: str) -> datetime | None:
    if value.isdigit():
        try:
            return datetime.fromtimestamp(int(value) / 1000, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)


def _cloudwatch_rows_by_group(rows: list[list[dict[str, str]]], field: str) -> dict[str, str]:
    """Key ``stats ... by @log`` rows by log group name.

    Logs Insights reports ``@log`` as ``<account-id>:<log-group-name>``.
    """

    values: dict[str, str] = {}
    for row in rows:
        log = _cloudwatch_field(row, "@log")
        value = _cloudwatch_field(row, field)
        if log is None or value is None:
            continue
        values[log.split(":", 1)[1] if ":" in log else log] = value
    return values


def aws_iem_c_04_flow_log_insights() -> list[dict[str, str]]:
    """IEM-C-04: judge each configured AWS VPC Flow Log group.

    Each group must have a record inside the freshness window and no more
    rejected flows than the approved threshold in that window.  The collector
    records counts and timestamps only.  It never snapshots raw flow records,
    source/destination addresses, or query IDs into GRC evidence.
    """

    reference = "logs:StartQuery"
    try:
        groups = _iem_c_04_log_groups()
        max_age_minutes = _iem_c_04_integer("IEM_C04_MAX_LOG_AGE_MINUTES", minimum=1, maximum=24 * 60)
        rejected_threshold = _iem_c_04_integer("IEM_C04_REJECT_FLOW_THRESHOLD", minimum=0, maximum=500_000)
        observed_at = datetime.now(timezone.utc)
        client = _aws_client("logs")
        results = _cloudwatch_insights_results(
            client,
            groups=groups,
            queries={
                "latest": "stats max(@timestamp) as latest by @log",
                "rejected": "filter @message like /REJECT/ | stats count(*) as rejected by @log",
            },
            start=observed_at - timedelta(minutes=max_age_minutes),
            end=observed_at,
        )
        latest_by_group = _cloudwatch_rows_by_group(results["latest"], "latest")
        rejected_by_group = _cloudwatch_rows_by_group(results["rejected"], "rejected")
        observations = []
        for group in groups:
            latest_value = latest_by_group.get(group)
            latest = _cloudwatch_timestamp(latest_value) if latest_value else None
            if latest_value and latest is None:
                raise ConnectorError("CloudWatch Logs Insights 최신 기록 시각 형식이 올바르지 않습니다.")
            try:
                rejected = int(rejected_by_group.get(group, "0"))
            except ValueError as error:
                raise ConnectorError("CloudWatch Logs Insights 거부 흐름 집계값이 올바르지 않습니다.") from error
            if rejected < 0:
                raise ConnectorError("CloudWatch Logs Insights 거부 흐름 집계값이 올바르지 않습니다.")
            if latest is None:
                judgment, summary = "failed", f"최근 {max_age_minutes}분 안에 Flow Log 기록이 없습니다."
            elif observed_at - latest > timedelta(minutes=max_age_minutes):
                judgment, summary = "failed", f"최신 Flow Log 기록이 {max_age_minutes}분 최신성 기준을 초과했습니다."
            elif rejected > rejected_threshold:
                judgment, summary = "failed", f"최근 {max_age_minutes}분 거부 흐름 {rejected}건이 승인 임계값 {rejected_threshold}건을 초과했습니다."
            else:
                judgment, summary = "passed", f"최근 {max_age_minutes}분 안에 Flow Log가 수집되었고 거부 흐름 {rejected}건이 승인 임계값 {rejected_threshold}건 이내입니다."
            observations.append(observation("CloudWatch Logs Insights", group, reference, judgment, summary, kind="flow_log"))
        return observations
    except ConnectorError as error:
        return [observation("CloudWatch Logs Insights", "AWS Flow Logs", reference, "inconclusive", str(error), connection_state="unconnected")]
    except Exception as error:
        safe = _aws_error(error)
        return [observation("CloudWatch Logs Insights", "AWS Flow Logs", reference, "inconclusive", str(safe), connection_state="unavailable")]


IEM_C01_WINDOW = timedelta(hours=24)
IEM_C01_DEFAULT_MIN_ALERT_LEVEL = 7
IEM_C01_MAX_LOOKUP_PAGES = 20
IEM_C01_MAX_FINDINGS = 100
# CloudTrail LookupEvents allows two requests per second per account and region.
IEM_C01_LOOKUP_INTERVAL_SECONDS = 0.5
# Stay well inside the synchronous API timeout (gunicorn --timeout 120).
IEM_C01_TIME_BUDGET_SECONDS = 60.0
# Console sign-ins through the global endpoint are recorded in us-east-1
# (no account-alias cookie) or the lowest-latency of us-east-2, eu-north-1
# and ap-southeast-2 (alias cookie); root sign-ins in us-east-1, us-east-2 or
# us-west-2.  Regional sign-in endpoints record in their own Region.
IEM_C01_GLOBAL_CONSOLE_REGIONS = ("us-east-1", "us-east-2", "us-west-2", "eu-north-1", "ap-southeast-2")
# IAM Identity Center records sign-ins in its own Region; the user name is in
# additionalEventData.UserName of one of these events per successful sign-in.
IEM_C01_IDENTITY_CENTER_EVENTS = ("CredentialChallenge", "UserAuthentication")
# Shared local account names are not personal identities and would correlate
# every privileged shell alert with any AWS sign-in.
IEM_C01_GENERIC_USERS = frozenset({"root", "admin", "administrator", "ubuntu", "ec2-user", "unknown", "system", "hidden_due_to_security_reasons"})


def _iem_c_01_region_list(name: str, default: list[str]) -> list[str]:
    raw = _connector_value(name)
    if not raw:
        return list(dict.fromkeys(region for region in default if region))
    try:
        regions = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ConnectorError(f"{name}는 JSON 배열로 설정해야 합니다.") from error
    if (
        not isinstance(regions, list)
        or not 1 <= len(regions) <= 20
        or any(not isinstance(region, str) or not region.replace("-", "").isalnum() or not 1 <= len(region) <= 32 for region in regions)
    ):
        raise ConnectorError(f"{name}에 1~20개의 AWS 리전을 설정해야 합니다.")
    return list(dict.fromkeys(regions))


def _iem_c_01_min_level() -> int:
    raw = _connector_value("IEM_C01_MIN_ALERT_LEVEL")
    if not raw:
        return IEM_C01_DEFAULT_MIN_ALERT_LEVEL
    try:
        value = int(raw)
    except ValueError as error:
        raise ConnectorError("IEM_C01_MIN_ALERT_LEVEL에 0~16 범위의 정수를 설정해야 합니다.") from error
    if not 0 <= value <= 16:
        raise ConnectorError("IEM_C01_MIN_ALERT_LEVEL에 0~16 범위의 정수를 설정해야 합니다.")
    return value


def _iem_c_01_ip(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


def _iem_c_01_user(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    name = value.strip().lower()
    return name if name and name not in IEM_C01_GENERIC_USERS else None


def _iem_c_01_sign_in(event: dict[str, Any]) -> dict[str, Any]:
    try:
        detail = json.loads(event.get("CloudTrailEvent") or "{}")
    except (TypeError, json.JSONDecodeError) as error:
        raise ConnectorError("AWS CloudTrail 이벤트 형식이 올바르지 않습니다.") from error
    if not isinstance(detail, dict):
        raise ConnectorError("AWS CloudTrail 이벤트 형식이 올바르지 않습니다.")
    identity = detail.get("userIdentity") if isinstance(detail.get("userIdentity"), dict) else {}
    additional = detail.get("additionalEventData") if isinstance(detail.get("additionalEventData"), dict) else {}
    response = detail.get("responseElements") if isinstance(detail.get("responseElements"), dict) else {}
    service = detail.get("serviceEventDetails") if isinstance(detail.get("serviceEventDetails"), dict) else {}
    users = {
        name for name in (
            _iem_c_01_user(identity.get("userName")) if identity.get("type") == "IAMUser" else None,
            _iem_c_01_user(additional.get("UserName")),
        ) if name
    }
    failed = (
        response.get("ConsoleLogin") == "Failure"
        or any(value == "Failure" for value in service.values())
        or bool(detail.get("errorMessage") or detail.get("errorCode"))
    )
    return {
        "event_id": str(event.get("EventId") or detail.get("eventID") or "unknown"),
        "event_name": str(event.get("EventName")),
        "ip": _iem_c_01_ip(detail.get("sourceIPAddress")),
        "users": frozenset(users),
        "label": next(iter(sorted(users)), None) or str(identity.get("type") or "AWS identity"),
        "failed": failed,
    }


def _cloudtrail_sign_ins(lookups: list[tuple[str, str]], since: datetime, until: datetime) -> list[dict[str, Any]]:
    """Read sign-in events by event name for each (region, event name) pair.

    Looking up by event name keeps the read small: an event-source lookup
    would also page through every portal and administration API call.
    """

    deadline = time.monotonic() + IEM_C01_TIME_BUDGET_SECONDS
    clients: dict[str, Any] = {}
    sign_ins: list[dict[str, Any]] = []
    calls = 0
    for region, event_name in lookups:
        client = clients.get(region) or clients.setdefault(region, _aws_client("cloudtrail", region=region))
        next_token: str | None = None
        for _page in range(IEM_C01_MAX_LOOKUP_PAGES):
            if time.monotonic() >= deadline:
                raise ConnectorError("AWS CloudTrail 로그인 기록을 제한 시간 안에 모두 읽지 못했습니다.")
            arguments: dict[str, Any] = {
                "LookupAttributes": [{"AttributeKey": "EventName", "AttributeValue": event_name}],
                "StartTime": since,
                "EndTime": until,
                "MaxResults": 50,
            }
            if next_token:
                arguments["NextToken"] = next_token
            if calls:
                time.sleep(IEM_C01_LOOKUP_INTERVAL_SECONDS)
            calls += 1
            page = client.lookup_events(**arguments)
            events = page.get("Events") if isinstance(page, dict) else None
            if not isinstance(events, list):
                raise ConnectorError("AWS CloudTrail 조회 결과 형식이 올바르지 않습니다.")
            sign_ins.extend(_iem_c_01_sign_in(event) for event in events if isinstance(event, dict) and event.get("EventName") == event_name)
            token = page.get("NextToken")
            if not token:
                break
            next_token = str(token)
        else:
            raise ConnectorError("AWS CloudTrail 로그인 기록이 페이지 제한을 초과해 시간창 전체를 읽지 못했습니다.")
    return sign_ins


def aws_cloudtrail_wazuh_correlation(*, now: datetime | None = None) -> list[dict[str, str]]:
    """IEM-C-01: correlate AWS sign-ins with Wazuh alerts by IP or user.

    Microsoft Graph sign-in logs require Entra ID P1/P2.  AWS console and
    IAM Identity Center sign-ins (successes and failures) are always in the
    CloudTrail event history, so they are the identity-side source.  A
    Wazuh alert at or above the approved level whose source IP or user
    equals an AWS sign-in in the same 24-hour window is a finding.  Both
    windows must be read completely; otherwise the result is inconclusive.
    """

    reference = "cloudtrail:LookupEvents|wazuh-alerts-*/_search"
    try:
        until = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        since = until - IEM_C01_WINDOW
        min_level = _iem_c_01_min_level()
        home = os.environ.get("AWS_REGION", "").strip()
        console_regions = _iem_c_01_region_list("IEM_C01_CONSOLE_LOGIN_REGIONS", [home, *IEM_C01_GLOBAL_CONSOLE_REGIONS])
        identity_center_regions = _iem_c_01_region_list("IEM_C01_IDENTITY_CENTER_REGIONS", [home])
        lookups = [(region, "ConsoleLogin") for region in console_regions] + [
            (region, event_name) for region in identity_center_regions for event_name in IEM_C01_IDENTITY_CENTER_EVENTS
        ]
        sign_ins = _cloudtrail_sign_ins(lookups, since, until)
        try:
            _url, alerts = information_event.wazuh_alert_window(since=since, min_level=min_level)
        except information_event.CollectorError as error:
            raise ConnectorError(str(error)) from error
        seen: set[tuple[str, str, str]] = set()
        findings: list[dict[str, str]] = []
        total = 0
        for alert in alerts:
            data = alert.get("data") if isinstance(alert.get("data"), dict) else {}
            alert_ip = _iem_c_01_ip(data.get("srcip"))
            alert_users = {name for name in (_iem_c_01_user(data.get("srcuser")), _iem_c_01_user(data.get("dstuser"))) if name}
            rule = alert.get("rule") if isinstance(alert.get("rule"), dict) else {}
            agent = alert.get("agent") if isinstance(alert.get("agent"), dict) else {}
            alert_id = str(alert.get("id") or alert.get("timestamp") or "unknown")
            for sign_in in sign_ins:
                same_ip = alert_ip is not None and alert_ip == sign_in["ip"]
                same_user = bool(alert_users & sign_in["users"])
                if not (same_ip or same_user):
                    continue
                matched = "IP와 사용자" if same_ip and same_user else ("IP" if same_ip else "사용자")
                key = (alert_id, sign_in["label"], matched)
                if key in seen:
                    continue
                seen.add(key)
                total += 1
                if len(findings) >= IEM_C01_MAX_FINDINGS:
                    continue
                outcome = "실패한 " if sign_in["failed"] else ""
                findings.append(observation(
                    "AWS CloudTrail + Wazuh",
                    sign_in["label"],
                    f"cloudtrail:{sign_in['event_id']}|wazuh:{alert_id}",
                    "failed",
                    f"AWS {outcome}로그인({sign_in['event_name']})과 같은 {matched}의 Wazuh alert(레벨 {rule.get('level', '?')}, rule {rule.get('id', '?')}, {agent.get('name', 'endpoint')})가 같은 시간창에 있습니다.",
                    finding_id=alert_id,
                    kind="correlation",
                ))
        if findings:
            if total > len(findings):
                findings.insert(0, observation(
                    "AWS CloudTrail + Wazuh", "event time window", reference, "failed",
                    f"상관된 AWS 로그인·Wazuh alert {total}건 중 {len(findings)}건만 개별 기록했습니다.",
                    kind="correlation",
                ))
            return findings
        failed_sign_ins = sum(1 for item in sign_ins if item["failed"])
        return [observation(
            "AWS CloudTrail + Wazuh",
            "event time window",
            reference,
            "passed",
            f"최근 24시간 AWS 로그인 기록 {len(sign_ins)}건(실패 {failed_sign_ins}건)과 레벨 {min_level} 이상 Wazuh alert {len(alerts)}건을 모두 읽었고, 같은 IP·사용자로 상관된 기록이 없습니다.",
            kind="correlation",
        )]
    except ConnectorError as error:
        return [observation("AWS CloudTrail + Wazuh", "event time window", reference, "inconclusive", str(error))]
    except Exception as error:
        return [observation("AWS CloudTrail + Wazuh", "event time window", reference, "inconclusive", str(_aws_error(error)))]


# A trail can exist, be "logging" and still deliver nothing.  The newest
# delivered log file must be recent: CloudTrail writes a file every few
# minutes while an account has any API activity, and this collector's own
# DescribeTrails call is such activity.
CLOUDTRAIL_MAX_DELIVERY_AGE = timedelta(hours=24)
CLOUDTRAIL_MAX_TRAILS = 50
_S3_ERROR_CODE_CHARACTERS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.")


@dataclass(frozen=True)
class TrailAssessment:
    """One trail's management-event coverage, judged by what it delivers."""

    name: str
    arn: str
    state: str  # "qualified", "defective" or "unverified"
    issues: tuple[str, ...]
    latest_delivery: datetime | None = None


def _cloudtrail_management_coverage(selectors: dict[str, Any]) -> str | None:
    """Return ``None`` when every read and write management event is recorded.

    Otherwise return the reason in Korean.  A selector narrowed by event
    source, event name or excluded management sources records only a slice
    of the account's management activity and does not qualify.  Reads and
    writes may be split across two selectors.
    """

    basic = selectors.get("EventSelectors")
    advanced = selectors.get("AdvancedEventSelectors")
    covered: set[str] = set()
    excluded = False
    if isinstance(basic, list) and basic:
        for item in basic:
            if not isinstance(item, dict) or item.get("IncludeManagementEvents") is not True:
                continue
            if item.get("ExcludeManagementEventSources"):
                excluded = True
                continue
            mode = item.get("ReadWriteType")
            covered |= {"read", "write"} if mode == "All" else {"read"} if mode == "ReadOnly" else {"write"} if mode == "WriteOnly" else set()
    elif isinstance(advanced, list) and advanced:
        for item in advanced:
            fields = item.get("FieldSelectors") if isinstance(item, dict) else None
            if not isinstance(fields, list) or any(not isinstance(field, dict) for field in fields):
                continue
            by_field: dict[str, dict[str, Any]] = {}
            for field in fields:
                by_field.setdefault(str(field.get("Field")), field)
            category = by_field.pop("eventCategory", {})
            if category.get("Equals") != ["Management"] or len(category) != 2:
                continue
            read_only = by_field.pop("readOnly", None)
            if by_field:
                excluded = True
                continue
            if read_only is None:
                covered |= {"read", "write"}
            elif set(read_only) == {"Field", "Equals"} and read_only.get("Equals") == ["true"]:
                covered.add("read")
            elif set(read_only) == {"Field", "Equals"} and read_only.get("Equals") == ["false"]:
                covered.add("write")
    elif basic is None and advanced is None:
        return "이벤트 선택기 응답 형식을 판정하지 못했습니다"
    if covered == {"read", "write"}:
        return None
    if excluded:
        return "관리 이벤트 일부(이벤트 소스·이름 제한 또는 제외 소스)만 기록합니다"
    if covered:
        return "관리 이벤트 중 " + ("읽기" if covered == {"read"} else "쓰기") + "만 기록합니다"
    return "관리 이벤트를 기록하지 않습니다"


def _s3_error_label(value: Any) -> str:
    if isinstance(value, str) and 0 < len(value) <= 64 and set(value) <= _S3_ERROR_CODE_CHARACTERS:
        return value
    return "S3 전달 오류"


def _assess_trail(trail: dict[str, Any], now: datetime, clients: dict[str, Any], s3_client: Any) -> TrailAssessment:
    name = str(trail.get("Name") or "unknown")
    arn = str(trail.get("TrailARN") or name)
    region = str(trail.get("HomeRegion") or os.environ.get("AWS_REGION", "")).strip() or None
    issues: list[str] = []
    unverified: list[str] = []
    if trail.get("IsMultiRegionTrail") is not True:
        issues.append("단일 리전 추적입니다")
    try:
        client = clients.get(region or "") or clients.setdefault(region or "", _aws_client("cloudtrail", region=region))
        status = client.get_trail_status(Name=arn)
        selectors = client.get_event_selectors(TrailName=arn)
    except (BotoCoreError, ClientError, ConnectorError) as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return TrailAssessment(name, arn, "unverified", (f"추적 상태를 읽지 못했습니다({safe})",))
    coverage_issue = _cloudtrail_management_coverage(selectors if isinstance(selectors, dict) else {})
    if coverage_issue == "이벤트 선택기 응답 형식을 판정하지 못했습니다":
        unverified.append(coverage_issue)
    elif coverage_issue:
        issues.append(coverage_issue)
    if not isinstance(status, dict) or status.get("IsLogging") is not True:
        issues.append("로깅이 중지되어 있습니다")
    error_code = status.get("LatestDeliveryError") if isinstance(status, dict) else None
    if error_code:
        issues.append(f"최근 S3 전달 오류({_s3_error_label(error_code)})가 있습니다")
    latest = status.get("LatestDeliveryTime") if isinstance(status, dict) else None
    latest_at = (latest if latest.tzinfo else latest.replace(tzinfo=timezone.utc)).astimezone(timezone.utc) if isinstance(latest, datetime) else None
    fresh = latest_at is not None and now - latest_at <= CLOUDTRAIL_MAX_DELIVERY_AGE
    if latest_at is None:
        issues.append("S3로 전달된 로그 파일이 없습니다")
    elif not fresh:
        hours = int((now - latest_at).total_seconds() // 3600)
        issues.append(f"마지막 로그 전달이 {hours}시간 전입니다")
    bucket = trail.get("S3BucketName")
    if not isinstance(bucket, str) or not bucket:
        issues.append("대상 S3 버킷이 지정되지 않았습니다")
    else:
        try:
            s3_client.head_bucket(Bucket=bucket)
        except ClientError as error:
            code = str(error.response.get("Error", {}).get("Code"))
            if code in {"NoSuchBucket", "404", "NotFound"}:
                issues.append(f"대상 S3 버킷 {bucket}이(가) 존재하지 않습니다")
            elif not (fresh and not error_code):
                # A central log bucket in another account is often unreadable
                # by design; recent error-free delivery already proves it.
                unverified.append(f"대상 S3 버킷 {bucket}의 실재를 확인하지 못했습니다({_aws_error(error)})")
        except BotoCoreError as error:
            if not (fresh and not error_code):
                unverified.append(f"대상 S3 버킷 {bucket}의 실재를 확인하지 못했습니다({_aws_error(error)})")
    if issues:
        return TrailAssessment(name, arn, "defective", tuple(issues + unverified), latest_at)
    if unverified:
        return TrailAssessment(name, arn, "unverified", tuple(unverified), latest_at)
    return TrailAssessment(name, arn, "qualified", (), latest_at)


def aws_cloudtrail_trail_coverage(*, now: datetime | None = None) -> list[dict[str, str]]:
    """IEM-C-07: prove a multi-Region management-event trail is delivering.

    ``cloudtrail:LookupEvents`` answers from the 90-day event history even
    when an account has no trail at all, so a sign-in correlation can never
    reveal that nothing is being retained.  This check reads the trails
    themselves and passes only when at least one trail is multi-Region,
    records read and write management events, is logging, reports no S3
    delivery error, delivered a log file recently, and targets a bucket that
    exists.  A trail whose state cannot be read is inconclusive, never a pass.
    """

    reference = "cloudtrail:DescribeTrails"
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    try:
        home = os.environ.get("AWS_REGION", "").strip() or None
        client = _aws_client("cloudtrail", region=home)
        payload = client.describe_trails(includeShadowTrails=True)
        trails = payload.get("trailList") if isinstance(payload, dict) else None
        if not isinstance(trails, list) or any(not isinstance(trail, dict) for trail in trails):
            raise ConnectorError("AWS CloudTrail 추적 목록 형식이 올바르지 않습니다.")
        if len(trails) > CLOUDTRAIL_MAX_TRAILS:
            raise ConnectorError(f"AWS CloudTrail 추적이 {CLOUDTRAIL_MAX_TRAILS}개를 넘어 전체를 판정하지 않았습니다.")
        if not trails:
            return [observation(
                "AWS CloudTrail", "AWS account", reference, "failed",
                "이 계정에 CloudTrail 추적이 하나도 없습니다. LookupEvents의 90일 이벤트 기록은 관리 이벤트를 보관·전달하는 추적을 대신하지 않습니다.",
                kind="trail_coverage",
            )]
        clients: dict[str, Any] = {home or "": client}
        s3_client = _aws_client("s3", region=home)
        assessments = [_assess_trail(trail, current, clients, s3_client) for trail in trails]
    except ConnectorError as error:
        return [observation("AWS CloudTrail", "AWS account", reference, "inconclusive", str(error), kind="trail_coverage")]
    except Exception as error:
        return [observation("AWS CloudTrail", "AWS account", reference, "inconclusive", str(_aws_error(error)), kind="trail_coverage")]

    qualified = [item for item in assessments if item.state == "qualified"]
    if qualified:
        return [observation(
            "AWS CloudTrail", item.name, item.arn, "passed",
            "멀티리전 관리 이벤트(읽기·쓰기) 추적이 로깅 중이며, 전달 오류 없이 실재하는 S3 버킷으로 "
            f"최근 로그를 전달했습니다(마지막 전달 {item.latest_delivery.isoformat(timespec='minutes').replace('+00:00', 'Z')}).",
            kind="trail_coverage",
        ) for item in qualified]
    if any(item.state == "unverified" for item in assessments):
        # No trail is proven, but one that could not be read may qualify.
        return [observation(
            "AWS CloudTrail", item.name, item.arn, "inconclusive",
            ("관리 이벤트 추적 요건을 확인하지 못했습니다: " if item.state == "unverified" else "이 추적은 요건을 충족하지 않습니다: ")
            + "; ".join(item.issues) + ".",
            kind="trail_coverage",
        ) for item in assessments]
    return [observation(
        "AWS CloudTrail", item.name, item.arn, "failed",
        "이 추적은 계정의 관리 이벤트 감사 기록을 보장하지 못합니다: " + "; ".join(item.issues) + ".",
        kind="trail_coverage",
    ) for item in assessments]


def _root_has_no_credentials(client: Any) -> bool:
    """True only when the account summary proves root has no credential at all."""

    try:
        summary = client.get_account_summary().get("SummaryMap", {})
    except (BotoCoreError, ClientError, AttributeError):
        return False
    keys = ("AccountPasswordPresent", "AccountAccessKeysPresent", "AccountSigningCertificatesPresent")
    return isinstance(summary, dict) and all(summary.get(key) == 0 for key in keys)


def aws_iam_mfa() -> list[dict[str, str]]:
    try:
        client = _aws_client("iam")
        state = client.generate_credential_report().get("State")
        if state != "COMPLETE":
            return [observation("AWS IAM Credential Report", "AWS account", "iam:GenerateCredentialReport", "inconclusive", "IAM 자격증명 보고서 생성이 아직 완료되지 않았습니다. 잠시 후 다시 조회하세요.")]
        content = client.get_credential_report()["Content"].decode("utf-8")
        rows = list(csv.DictReader(io.StringIO(content)))
        results = []
        # The root row reports ``password_enabled=not_supported``, so the
        # console-user filter below would skip it.  Root is the most
        # privileged identity in the account and is judged on its own.
        root = next((row for row in rows if row.get("user") == "<root_account>"), None)
        if root is None:
            results.append(observation("AWS IAM Credential Report", "root account", "iam:GetCredentialReport", "inconclusive", "자격증명 보고서에 root 계정 행이 없어 root MFA를 판정하지 못했습니다."))
        elif root.get("mfa_active") == "true":
            results.append(observation("AWS IAM Credential Report", "root account", "iam:GetCredentialReport", "passed", "root 계정에 MFA가 활성화되었습니다."))
        elif _root_has_no_credentials(client):
            # Organizations centralized root access removes member-account
            # root credentials; with nothing to sign in with, MFA is moot.
            results.append(observation("AWS IAM Credential Report", "root account", "iam:GetAccountSummary", "passed", "root 계정에 비밀번호·액세스 키·서명 인증서가 없어 로그인할 수 없습니다."))
        else:
            results.append(observation("AWS IAM Credential Report", "root account", "iam:GetCredentialReport", "failed", "root 계정에 MFA가 없습니다."))
        for row in rows:
            if row.get("user") == "<root_account>" or row.get("password_enabled") != "true":
                continue
            passed = row.get("mfa_active") == "true"
            results.append(observation(
                "AWS IAM Credential Report",
                row.get("user", "unknown"),
                "iam:GetCredentialReport",
                "passed" if passed else "failed",
                "MFA가 활성화되었습니다." if passed else "콘솔 접근 가능한 IAM 사용자에 MFA가 없습니다.",
            ))
        return results
    except Exception as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return [observation("AWS IAM Credential Report", "AWS account", "iam:GetCredentialReport", "inconclusive", str(safe))]


def _aws_iam_credential_accounts() -> list[iam_c_01.ProviderAccount]:
    """Read IAM users and whether each still holds an active credential.

    The ``<root_account>`` row is not an IAM user; IAM-C-02 covers root MFA.
    A report that AWS is still generating is not treated as an empty account
    list.
    """

    client = _aws_client("iam")
    try:
        for attempt in range(3):
            if client.generate_credential_report().get("State") == "COMPLETE":
                break
            if attempt < 2:
                time.sleep(2)
        else:
            raise ConnectorError("IAM 자격증명 보고서 생성이 아직 완료되지 않았습니다. 다음 수집에서 다시 확인합니다.")
    except (BotoCoreError, ClientError, AttributeError) as error:
        raise _aws_error(error) from error
    rows, _digest, _generated_at = _iam_credential_report(client)
    return [
        iam_c_01.ProviderAccount("aws", row["user"], any(str(row.get(field, "")).lower() == "true" for field in IAM_CREDENTIAL_REPORT_ACTIVE_FIELDS))
        for row in rows if row["user"] != iam_c_01.AWS_ROOT_ROW
    ]


IAM_LIFECYCLE_PAGE_LIMIT = 20
IAM_CREDENTIAL_REPORT_ACTIVE_FIELDS = {
    "password_enabled": "console_password",
    "access_key_1_active": "access_key",
    "access_key_2_active": "access_key",
    "cert_1_active": "signing_certificate",
    "cert_2_active": "signing_certificate",
}


IAM_LIFECYCLE_HUMAN_TARGET = "IAM 사람 계정"

def _iam_marker_pages(call: Callable[..., Any], *, items_key: str, **base_args: str) -> list[dict[str, Any]]:
    """Read a classic IAM Marker-paginated response with bounded validation."""

    marker: str | None = None
    results: list[dict[str, Any]] = []
    for _ in range(IAM_LIFECYCLE_PAGE_LIMIT):
        args = dict(base_args)
        if marker:
            args["Marker"] = marker
        try:
            response = call(**args)
        except (BotoCoreError, ClientError) as error:
            raise _aws_error(error) from error
        if not isinstance(response, dict) or not isinstance(response.get(items_key, []), list):
            raise ConnectorError("AWS IAM 자격증명 응답 형식이 올바르지 않습니다.")
        if any(not isinstance(item, dict) for item in response[items_key]):
            raise ConnectorError("AWS IAM 자격증명 항목 형식이 올바르지 않습니다.")
        results.extend(response[items_key])
        if response.get("IsTruncated") is not True:
            return results
        marker = response.get("Marker")
        if not isinstance(marker, str) or not marker:
            raise ConnectorError("AWS IAM 자격증명 페이지 정보가 올바르지 않습니다.")
    raise ConnectorError("AWS IAM 자격증명 페이지 수가 허용 범위를 초과했습니다.")


def _iam_user_tags(client: Any, username: str) -> dict[str, str]:
    tags = _iam_marker_pages(client.list_user_tags, items_key="Tags", UserName=username)
    values: dict[str, str] = {}
    for tag in tags:
        key, value = tag.get("Key"), tag.get("Value")
        if not isinstance(key, str) or not isinstance(value, str):
            raise ConnectorError("AWS IAM 사용자 태그 형식이 올바르지 않습니다.")
        if key in values:
            raise ConnectorError("AWS IAM 사용자 태그 키가 중복되었습니다.")
        values[key] = value
    return values


def _active_iam_credentials(client: Any, username: str, report_row: dict[str, str]) -> tuple[set[str], list[ConnectorError]]:
    """Return known active credential types and collection gaps for one user.

    A positive observation from the credential report is enough to preserve a
    real failure even if one supplemental list call later becomes unavailable.
    The supplemental APIs cover credentials intentionally omitted from the
    report and make absent report fields non-authoritative.
    """

    active = {
        kind
        for field, kind in IAM_CREDENTIAL_REPORT_ACTIVE_FIELDS.items()
        if str(report_row.get(field, "")).casefold() == "true"
    }
    errors: list[ConnectorError] = []

    def collect(kind: str, operation: Callable[..., Any], items_key: str) -> None:
        try:
            items = _iam_marker_pages(operation, items_key=items_key, UserName=username)
            if any(not isinstance(item.get("Status"), str) for item in items):
                raise ConnectorError("AWS IAM 인증수단 상태 응답 형식이 올바르지 않습니다.")
            if any(item["Status"].casefold() == "active" for item in items):
                active.add(kind)
        except ConnectorError as error:
            errors.append(error)

    collect("access_key", client.list_access_keys, "AccessKeyMetadata")
    collect("service_specific_credential", client.list_service_specific_credentials, "ServiceSpecificCredentials")
    collect("ssh_public_key", client.list_ssh_public_keys, "SSHPublicKeys")
    collect("signing_certificate", client.list_signing_certificates, "Certificates")
    return active, errors


def _iam_credential_report(client: Any) -> tuple[list[dict[str, str]], str, str]:
    """Fetch a single account credential report without recording its contents."""

    content, generated_at = iam_credential_report_content(client)
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ConnectorError("AWS IAM 자격증명 보고서 인코딩이 올바르지 않습니다.") from error
    rows = list(csv.DictReader(io.StringIO(text)))
    if any(not isinstance(row, dict) or not isinstance(row.get("user"), str) for row in rows):
        raise ConnectorError("AWS IAM 자격증명 보고서 행 형식이 올바르지 않습니다.")
    return rows, f"sha256:{sha256(content).hexdigest()}", generated_at


def iam_credential_report_content(client: Any) -> tuple[bytes, str]:
    """Return the credential report bytes exactly as AWS served them, with AWS's GeneratedTime."""

    try:
        generated_response = client.generate_credential_report()
        if not isinstance(generated_response, dict):
            raise ConnectorError("AWS IAM 자격증명 보고서 생성 응답 형식이 올바르지 않습니다.")
        state = generated_response.get("State")
        if state != "COMPLETE":
            raise ConnectorError("IAM 자격증명 보고서 생성이 아직 완료되지 않았습니다. 잠시 후 다시 조회하세요.")
        response = client.get_credential_report()
    except (BotoCoreError, ClientError) as error:
        raise _aws_error(error) from error
    if not isinstance(response, dict) or not isinstance(response.get("Content"), bytes):
        raise ConnectorError("AWS IAM 자격증명 보고서 응답 형식이 올바르지 않습니다.")
    generated = response.get("GeneratedTime")
    if isinstance(generated, datetime):
        generated_at = generated.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    elif isinstance(generated, str) and generated:
        generated_at = generated
    else:
        raise ConnectorError("AWS IAM 자격증명 보고서 생성 시각이 없습니다.")
    return response["Content"], generated_at


def _personnel_iam_lifecycle_observations(
    check: google_sheets.PersonnelIamLifecycleCheck,
    *,
    today: datetime | None = None,
    iam_client: Any | None = None,
) -> list[dict[str, str]]:
    """Evaluate overdue personnel departures against tagged IAM human users."""

    day = (today or datetime.now(timezone(timedelta(hours=9)))).date()
    try:
        ledger = google_sheets.personnel_lifecycle_ledger(check)
    except google_sheets.SheetsError as error:
        return [observation(
            "Google Drive personnel",
            f"{check.file} · {check.tab}",
            check.file,
            "inconclusive",
            f"personnel 원장을 읽거나 검증하지 못했습니다: {error}",
        )]
    personnel = {record.employee_id: record for record in ledger.records}
    try:
        client = iam_client or _aws_client("iam")
        report_rows, report_digest, report_generated_at = _iam_credential_report(client)
    except ConnectorError as error:
        return [observation(
            "AWS IAM Credential Report",
            "AWS account",
            "iam:GetCredentialReport",
            "inconclusive",
            str(error),
        )]

    results: list[dict[str, str]] = []
    human_value = check.human_account_value.casefold()
    service_value = check.service_account_value.casefold()
    for report_row in report_rows:
        username = report_row["user"]
        if username == "<root_account>":
            # Root is not an IAM user and cannot carry the employee tag used
            # by this lifecycle control.
            continue
        # A deterministic username hash is still dictionary-reversible for
        # common account names.  Persist no per-user identifier at all; the
        # immutable Drive evidence and AWS report digest retain provenance.
        reference = IAM_LIFECYCLE_HUMAN_TARGET
        try:
            tags = _iam_user_tags(client, username)
        except ConnectorError as error:
            results.append(observation(
                "AWS IAM User Tags", reference, "iam:ListUserTags", "inconclusive",
                f"IAM 계정 유형·사번 태그를 읽지 못했습니다: {error}",
                credential_report_sha256=report_digest,
                credential_report_generated_at=report_generated_at,
            ))
            continue
        account_type = tags.get(check.account_type_tag, "").strip().casefold()
        if account_type == service_value:
            continue
        if account_type != human_value:
            results.append(observation(
                "AWS IAM User Tags", reference, "iam:ListUserTags", "inconclusive",
                "IAM 계정 유형 태그가 사람 계정 또는 서비스 계정으로 명확히 분류되지 않았습니다.",
                credential_report_sha256=report_digest,
                credential_report_generated_at=report_generated_at,
            ))
            continue
        employee_id = tags.get(check.employee_id_tag, "").strip()
        record = personnel.get(employee_id)
        if not employee_id or record is None:
            results.append(observation(
                "Google Drive personnel · AWS IAM", reference, ledger.reference, "inconclusive",
                "IAM 사람 계정의 사번 태그를 personnel 원장과 일대일로 연결하지 못했습니다.",
                credential_report_sha256=report_digest,
                credential_report_generated_at=report_generated_at,
            ))
            continue
        if record.termination_date is None or record.termination_date + timedelta(days=check.offboarding_sla_days) >= day:
            continue
        active, errors = _active_iam_credentials(client, username, report_row)
        if active:
            results.append(observation(
                "Google Drive personnel · AWS IAM", reference, ledger.reference, "failed",
                "퇴사일과 계정 회수 유예일이 지났지만 IAM 인증수단이 활성 상태입니다.",
                credential_kinds=",".join(sorted(active)),
                credential_report_sha256=report_digest,
                credential_report_generated_at=report_generated_at,
            ))
        for error in errors:
            results.append(observation(
                "AWS IAM Credentials", reference, "iam:ListAccessKeys", "inconclusive",
                f"퇴직자 IAM 인증수단 전체를 확인하지 못했습니다: {error}",
                credential_report_sha256=report_digest,
                credential_report_generated_at=report_generated_at,
            ))
    if not results:
        results.append(observation(
            "Google Drive personnel · AWS IAM",
            f"{check.file} · {check.tab}",
            ledger.reference,
            "passed",
            "퇴직자 IAM 접근 회수 대상에서 활성 인증수단을 발견하지 못했습니다.",
            credential_report_sha256=report_digest,
            credential_report_generated_at=report_generated_at,
        ))
    return results


def _provider_error_code(error: HTTPError) -> str | None:
    """Return a bounded, machine-readable provider error code if present."""

    try:
        body = error.read(PROVIDER_ERROR_BODY_MAX_BYTES + 1)
    except (OSError, ValueError, AttributeError):
        return None
    if not isinstance(body, bytes) or len(body) > PROVIDER_ERROR_BODY_MAX_BYTES:
        return None
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    message = payload.get("message") if isinstance(payload, dict) else None
    if isinstance(message, str) and ("Upgrade to GitHub Pro" in message or "make this repository public" in message):
        return GITHUB_PLAN_FEATURE_UNAVAILABLE
    detail = payload.get("error") if isinstance(payload, dict) else None
    code = detail.get("code") if isinstance(detail, dict) else None
    return code if isinstance(code, str) and 0 < len(code) <= 128 and code.replace("_", "").isalnum() else None


def _json_request(url: str, *, headers: dict[str, str] | None = None, data: bytes | None = None, context: ssl.SSLContext | None = None) -> Any:
    request = Request(url, headers=headers or {}, data=data, method="POST" if data is not None else "GET")
    try:
        with urlopen(request, timeout=15, context=context) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise ConnectorHTTPError(error.code, _provider_error_code(error)) from error
    except (URLError, TimeoutError, json.JSONDecodeError) as error:
        raise ConnectorError("외부 API에 연결하거나 응답을 읽지 못했습니다.") from error


class _ArtifactRedirectHandler(HTTPRedirectHandler):
    """Follow GitHub's signed artifact redirect without forwarding its token."""

    def redirect_request(self, req: Request, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Request | None:
        if not newurl.startswith("https://"):
            return None
        # The redirected URL is signed by GitHub; it must never receive the
        # GitHub App/PAT Authorization header from the API request.
        return Request(newurl, headers={"Accept": "application/octet-stream"}, method="GET")


def _bytes_request(url: str, *, headers: dict[str, str] | None = None) -> bytes:
    """Read a bounded GitHub Actions artifact without persisting its contents."""

    request = Request(url, headers=headers or {}, method="GET")
    try:
        opener = build_opener(_ArtifactRedirectHandler())
        with opener.open(request, timeout=15) as response:
            body = response.read(APP_E01_ARTIFACT_MAX_BYTES + 1)
        if len(body) > APP_E01_ARTIFACT_MAX_BYTES:
            raise ConnectorError("GitHub Actions 보안 산출물 크기가 허용 범위를 초과했습니다.")
        return body
    except HTTPError as error:
        raise ConnectorHTTPError(error.code) from error
    except (URLError, TimeoutError, OSError) as error:
        raise ConnectorError("GitHub Actions 보안 산출물을 읽지 못했습니다.") from error


def _wazuh_context() -> ssl.SSLContext:
    """Keep Wazuh TLS verification enabled with an optional private CA."""

    bundle = _optional_configured("WAZUH_CA_BUNDLE")
    try:
        return ssl.create_default_context(cadata=bundle if "-----BEGIN CERTIFICATE-----" in bundle else None, cafile=None if "-----BEGIN CERTIFICATE-----" in bundle else bundle or None)
    except OSError as error:
        raise ConnectorError("Wazuh API CA bundle을 읽지 못했습니다.") from error


def _wazuh_session() -> tuple[str, dict[str, str], ssl.SSLContext]:
    """Authenticate once and return a read-only Wazuh request context."""

    base_url, username, password = _configured("WAZUH_API_URL", "WAZUH_API_USERNAME", "WAZUH_API_PASSWORD")
    if not base_url.startswith("https://"):
        raise ConnectorError("Wazuh API URL은 HTTPS여야 합니다.")
    context = _wazuh_context()
    basic = base64.b64encode(f"{username}:{password}".encode()).decode()
    token_response = _json_request(
        base_url.rstrip("/") + "/security/user/authenticate",
        headers={"Authorization": f"Basic {basic}"},
        data=b"",
        context=context,
    )
    token = token_response.get("data", {}).get("token") if isinstance(token_response, dict) else None
    if not isinstance(token, str) or not token:
        raise ConnectorError("Wazuh API가 인증 토큰을 반환하지 않았습니다.")
    return base_url.rstrip("/"), {"Authorization": f"Bearer {token}"}, context


def _wazuh_agents() -> tuple[str, dict[str, str], ssl.SSLContext, list[dict[str, Any]]]:
    base_url, headers, context = _wazuh_session()
    data = _json_request(
        base_url + "/agents?select=id,name,status&limit=500",
        headers=headers,
        context=context,
    )
    body = (data.get("data") or {}) if isinstance(data, dict) else {}
    agents = body.get("affected_items") if isinstance(body, dict) else None
    if not isinstance(agents, list) or any(not isinstance(agent, dict) for agent in agents):
        raise ConnectorError("Wazuh API가 agent 목록 응답을 반환하지 않았습니다.")
    total = body.get("total_affected_items")
    if isinstance(total, int) and not isinstance(total, bool) and total > len(agents):
        raise ConnectorError(f"Wazuh agent {total}개 중 {len(agents)}개만 읽어 관리 범위 전체를 판정할 수 없습니다.")
    # Agent 000 is the manager monitoring itself.  It is always active, so a
    # manager-only list must not stand in for enrolled endpoints.
    if agents and all(str(agent.get("id")) == "000" for agent in agents):
        raise _WazuhManagerOnly()
    return base_url, headers, context, agents


class _WazuhManagerOnly(ConnectorError):
    """Only the manager's own agent is registered: no endpoint is enrolled."""

    def __init__(self) -> None:
        super().__init__("Wazuh manager 자신(agent 000) 외에 등록된 endpoint agent가 없습니다.")


def wazuh_agents() -> list[dict[str, str]]:
    try:
        _, _, _, agents = _wazuh_agents()
        return [observation(
            "Wazuh API",
            str(agent.get("name") or agent.get("id") or "unknown"),
            f"wazuh:agent/{agent.get('id', 'unknown')}",
            "passed" if agent.get("status") == "active" else "failed",
            "Wazuh agent가 활성 상태입니다." if agent.get("status") == "active" else "Wazuh agent가 활성 상태가 아닙니다.",
        ) for agent in agents] or [observation("Wazuh API", "Wazuh manager", "/agents", "failed", "관리 범위에 등록된 Wazuh agent가 없습니다.")]
    except _WazuhManagerOnly as error:
        return [observation("Wazuh API", "Wazuh manager", "/agents", "failed", str(error))]
    except ConnectorError as error:
        return [observation("Wazuh API", "Wazuh manager", "/agents", "inconclusive", str(error))]


def _wazuh_affected_items(payload: Any, label: str) -> list[dict[str, Any]]:
    items = payload.get("data", {}).get("affected_items") if isinstance(payload, dict) and isinstance(payload.get("data"), dict) else None
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise ConnectorError(f"Wazuh API가 {label} 응답을 반환하지 않았습니다.")
    return items


def _wazuh_scfc02_policies() -> dict[str, WazuhScfC02AgentPolicy]:
    """Read the approved, endpoint-name keyed SCF-C-02 baseline.

    This is an operational policy rather than a credential, but it is loaded
    from the existing server-side connector configuration so the browser never
    receives the complete package inventory or approval list.
    """

    raw = _connector_value(WAZUH_SCF_C02_POLICY_KEY)
    if not raw:
        raise ValueError(f"{WAZUH_SCF_C02_POLICY_KEY}가 구성되지 않았습니다.")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ValueError(f"{WAZUH_SCF_C02_POLICY_KEY} JSON 형식이 올바르지 않습니다.") from error
    if not isinstance(payload, dict) or payload.get("schema") != WAZUH_SCF_C02_POLICY_SCHEMA:
        raise ValueError(f"{WAZUH_SCF_C02_POLICY_KEY} schema가 올바르지 않습니다.")
    configured_agents = payload.get("agents")
    if not isinstance(configured_agents, dict) or not configured_agents:
        raise ValueError(f"{WAZUH_SCF_C02_POLICY_KEY} agents가 비어 있습니다.")
    policies: dict[str, WazuhScfC02AgentPolicy] = {}
    for agent_name, value in configured_agents.items():
        if not isinstance(agent_name, str) or not agent_name.strip() or not isinstance(value, dict):
            raise ValueError(f"{WAZUH_SCF_C02_POLICY_KEY} agent 항목이 올바르지 않습니다.")
        packages = value.get("allowed_packages")
        age = value.get("fim_max_age_hours")
        if (
            not isinstance(packages, list)
            or not 1 <= len(packages) <= WAZUH_MAX_PACKAGE_ITEMS
            or any(not isinstance(package, str) or not package.strip() for package in packages)
            or len({package.strip() for package in packages}) != len(packages)
            or isinstance(age, bool)
            or not isinstance(age, int)
            or not 1 <= age <= 168
        ):
            raise ValueError(f"{WAZUH_SCF_C02_POLICY_KEY} agent 기준선이 올바르지 않습니다.")
        policies[agent_name.strip()] = WazuhScfC02AgentPolicy(
            allowed_packages=frozenset(package.strip() for package in packages),
            fim_max_age_hours=age,
        )
    return policies


def _wazuh_packages(base_url: str, headers: dict[str, str], context: ssl.SSLContext, agent_id: str) -> tuple[str, list[dict[str, Any]]]:
    """Read a complete, bounded package inventory without silent truncation."""

    items: list[dict[str, Any]] = []
    expected_total: int | None = None
    for offset in range(0, WAZUH_MAX_PACKAGE_ITEMS, WAZUH_PAGE_SIZE):
        path = f"/syscollector/{quote(agent_id)}/packages?limit={WAZUH_PAGE_SIZE}&offset={offset}"
        payload = _json_request(base_url + path, headers=headers, context=context)
        page = _wazuh_affected_items(payload, "Syscollector package")
        data = payload["data"]
        total = data.get("total_affected_items")
        if isinstance(total, bool) or not isinstance(total, int) or total < 0 or total > WAZUH_MAX_PACKAGE_ITEMS:
            raise ConnectorError("Wazuh package inventory 항목 수가 허용 범위를 벗어났습니다.")
        if expected_total is None:
            expected_total = total
        elif total != expected_total:
            raise ConnectorError("Wazuh package inventory 전체 수가 수집 중 변경되었습니다.")
        items.extend(page)
        if len(items) >= total:
            if len(items) != total:
                raise ConnectorError("Wazuh package inventory 응답 수가 일치하지 않습니다.")
            return path, items
        if len(page) != WAZUH_PAGE_SIZE:
            raise ConnectorError("Wazuh package inventory가 전체 결과를 반환하지 않았습니다.")
    raise ConnectorError("Wazuh package inventory 항목 제한을 초과했습니다.")


def _wazuh_last_scan(base_url: str, headers: dict[str, str], context: ssl.SSLContext, agent_id: str) -> tuple[str, datetime | None]:
    path = f"/syscheck/{quote(agent_id)}/last_scan"
    payload = _json_request(base_url + path, headers=headers, context=context)
    scans = _wazuh_affected_items(payload, "Syscheck last_scan")
    if len(scans) != 1:
        raise ConnectorError("Wazuh Syscheck last_scan 항목 수가 올바르지 않습니다.")
    ended_at = scans[0].get("end")
    if not isinstance(ended_at, str) or not ended_at:
        return path, None
    try:
        parsed = datetime.fromisoformat(ended_at.replace("Z", "+00:00"))
    except ValueError:
        raise ConnectorError("Wazuh Syscheck 완료 시각 형식이 올바르지 않습니다.") from None
    if parsed.tzinfo is None:
        raise ConnectorError("Wazuh Syscheck 완료 시각에 시간대가 없습니다.")
    return path, parsed.astimezone(timezone.utc)


def wazuh_endpoint_collection() -> list[dict[str, str]]:
    """Verify active endpoints have current package and FIM collection data.

    IAM-L-01 is a collection-health check.  SCF-C-02 performs its stricter
    approved-package comparison in :func:`wazuh_scf_c_02_inventory`.
    """

    try:
        base_url, headers, context, agents = _wazuh_agents()
        active_agents = [agent for agent in agents if agent.get("status") == "active" and isinstance(agent.get("id"), str)]
        if not active_agents:
            return [observation("Wazuh API", "Wazuh manager", "/agents", "failed", "패키지·FIM 수집을 확인할 활성 Wazuh agent가 없습니다.")]
        results: list[dict[str, str]] = []
        for agent in active_agents:
            agent_id = agent["id"]
            target = str(agent.get("name") or agent_id)
            try:
                path, packages = _wazuh_packages(base_url, headers, context, agent_id)
                results.append(observation(
                    "Wazuh Syscollector", target, path,
                    "passed" if packages else "failed",
                    f"패키지 inventory {len(packages)}건이 완전하게 수집되었습니다." if packages else "활성 agent의 패키지 inventory가 비어 있습니다.",
                ))
            except ConnectorError as error:
                results.append(observation("Wazuh Syscollector", target, f"/syscollector/{quote(agent_id)}/packages", "inconclusive", str(error)))
            try:
                path, ended_at = _wazuh_last_scan(base_url, headers, context, agent_id)
                fresh = ended_at is not None and datetime.now(timezone.utc) - ended_at <= timedelta(hours=48)
                results.append(observation(
                    "Wazuh Syscheck", target, path,
                    "passed" if fresh else "failed",
                    "최근 48시간 안에 완료된 파일 무결성 검사가 있습니다." if fresh else "최근 48시간 안에 완료된 파일 무결성 검사가 없습니다.",
                ))
            except ConnectorError as error:
                results.append(observation("Wazuh Syscheck", target, f"/syscheck/{quote(agent_id)}/last_scan", "inconclusive", str(error)))
        return results
    except _WazuhManagerOnly as error:
        return [observation("Wazuh API", "Wazuh manager", "/agents", "failed", str(error))]
    except ConnectorError as error:
        return [observation("Wazuh API", "Wazuh manager", "/agents", "inconclusive", str(error))]


def wazuh_scf_c_02_inventory() -> list[dict[str, str]]:
    """Evaluate SCF-C-02 against an approved package baseline and FIM age."""

    try:
        base_url, headers, context, agents = _wazuh_agents()
    except _WazuhManagerOnly as error:
        return [observation("Wazuh API", "Wazuh manager", "/agents", "failed", str(error))]
    except ConnectorError as error:
        return [observation("Wazuh API", "Wazuh manager", "/agents", "inconclusive", str(error))]
    try:
        policies = _wazuh_scfc02_policies()
    except ValueError as error:
        # The provider is reachable but the required, organization-approved
        # assessment baseline is absent or malformed. This is a control defect,
        # not an unknown external-provider state.
        return [observation("SCF-C-02 approved baseline", "Wazuh managed endpoints", WAZUH_SCF_C02_POLICY_KEY, "failed", str(error))]

    active_agents = [agent for agent in agents if agent.get("status") == "active" and isinstance(agent.get("id"), str)]
    if not active_agents:
        return [observation("Wazuh API", "Wazuh manager", "/agents", "failed", "SCF-C-02 범위에 활성 Wazuh agent가 없습니다.")]

    results: list[dict[str, str]] = []
    active_names = {str(agent.get("name") or agent["id"]) for agent in active_agents}
    for configured_name in sorted(set(policies) - active_names):
        results.append(observation(
            "SCF-C-02 approved baseline", configured_name, WAZUH_SCF_C02_POLICY_KEY, "failed",
            "승인 기준선에 등록된 endpoint가 활성 Wazuh agent 목록에 없습니다.",
        ))
    for agent in active_agents:
        agent_id = agent["id"]
        target = str(agent.get("name") or agent_id)
        policy = policies.get(target)
        if policy is None:
            results.append(observation(
                "SCF-C-02 approved baseline", target, WAZUH_SCF_C02_POLICY_KEY, "failed",
                "활성 Wazuh agent의 승인 패키지·FIM 기준선이 없습니다.",
            ))
            continue
        try:
            package_path, packages = _wazuh_packages(base_url, headers, context, agent_id)
            # RPM/DEB inventories legitimately repeat a name for several
            # installed versions or architectures (kernel, gpg-pubkey). The
            # approval baseline is name-based, so compare the name set; only a
            # row without a usable name makes the inventory incomplete.
            if any(not isinstance(package.get("name"), str) or not package["name"].strip() for package in packages):
                raise ConnectorError("Wazuh package inventory에 이름이 없는 항목이 있습니다.")
            names = {package["name"].strip() for package in packages}
            unexpected = sorted(names - policy.allowed_packages)
            missing = sorted(policy.allowed_packages - names)
            results.append(observation(
                "Wazuh Syscollector", target, package_path,
                "passed" if not unexpected and not missing else "failed",
                "설치 패키지가 승인 목록과 일치합니다." if not unexpected and not missing else
                f"승인 목록 밖 패키지 {len(unexpected)}건, 승인 목록에서 누락된 패키지 {len(missing)}건이 있습니다.",
            ))
        except ConnectorError as error:
            results.append(observation("Wazuh Syscollector", target, f"/syscollector/{quote(agent_id)}/packages", "inconclusive", str(error)))
        try:
            scan_path, ended_at = _wazuh_last_scan(base_url, headers, context, agent_id)
            fresh = ended_at is not None and datetime.now(timezone.utc) - ended_at <= timedelta(hours=policy.fim_max_age_hours)
            results.append(observation(
                "Wazuh Syscheck", target, scan_path,
                "passed" if fresh else "failed",
                f"승인 기준 {policy.fim_max_age_hours}시간 안에 파일 무결성 검사가 완료되었습니다." if fresh else
                f"승인 기준 {policy.fim_max_age_hours}시간 안에 완료된 파일 무결성 검사가 없습니다.",
            ))
        except ConnectorError as error:
            results.append(observation("Wazuh Syscheck", target, f"/syscheck/{quote(agent_id)}/last_scan", "inconclusive", str(error)))
    return results


def _graph_token() -> tuple[str, str]:
    tenant, client_id, secret = _configured("ENTRA_TENANT_ID", "ENTRA_CLIENT_ID", "ENTRA_CLIENT_SECRET")
    body = urlencode({"client_id": client_id, "client_secret": secret, "scope": "https://graph.microsoft.com/.default", "grant_type": "client_credentials"}).encode()
    response = _json_request(f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token", headers={"Content-Type": "application/x-www-form-urlencoded"}, data=body)
    token = response.get("access_token")
    if not token:
        raise ConnectorError("Microsoft Entra가 access token을 반환하지 않았습니다.")
    return token, "https://graph.microsoft.com/v1.0"


def _graph_items(url: str, token: str, *, max_pages: int = 20) -> list[dict[str, Any]]:
    """Read a bounded Graph collection without silently dropping later pages."""

    items: list[dict[str, Any]] = []
    next_url: str | None = url
    pages = 0
    while next_url:
        if pages >= max_pages:
            raise ConnectorError("Microsoft Graph 결과가 페이지 제한을 초과했습니다.")
        data = _json_request(next_url, headers={"Authorization": f"Bearer {token}"})
        values = data.get("value") if isinstance(data, dict) else None
        if not isinstance(values, list):
            raise ConnectorError("Microsoft Graph가 목록 응답을 반환하지 않았습니다.")
        items.extend(item for item in values if isinstance(item, dict))
        candidate = data.get("@odata.nextLink")
        next_url = candidate if isinstance(candidate, str) and candidate else None
        pages += 1
    return items


def _entra_directory_users() -> list[iam_c_01.EntraUser]:
    """Read every Entra user (bounded pages) as the IAM-C-01 join baseline."""

    token, endpoint = _graph_token()
    users = _graph_items(endpoint + iam_c_01.ENTRA_REFERENCE + "&$top=100", token)
    result: list[iam_c_01.EntraUser] = []
    for user in users:
        identifier, upn, enabled = user.get("id"), user.get("userPrincipalName"), user.get("accountEnabled")
        mail, display_name = user.get("mail") or "", user.get("displayName") or ""
        if not all(isinstance(value, str) for value in (identifier, upn, mail, display_name)) or not isinstance(enabled, bool):
            raise ConnectorError("Microsoft Graph 사용자 응답 형식이 올바르지 않습니다.")
        result.append(iam_c_01.EntraUser(identifier, upn, mail, enabled, display_name))
    return result

IDENTITY_BINDING_CONTROL = "IAM-E-01"


def graph_identity_binding_accounts(*, today: date | None = None) -> list[dict[str, str]]:
    """Join every active Entra account to the personnel ledger or an approved exception.

    An account is traceable when its ``employeeId`` is a personnel row whose
    termination date has not passed, or when the account-exception ledger
    names it with a reason, an approver and an unexpired date.  Only counts
    are recorded; no account name or employee ID enters the observation.
    """

    reference = "/users?$select=id,userPrincipalName,employeeId,accountEnabled"
    try:
        token, endpoint = _graph_token()
        users = _graph_items(endpoint + reference + "&$top=100", token)
    except ConnectorError as error:
        return [observation("Microsoft Graph Users", "Entra tenant", reference, "inconclusive", str(error))]
    active_users = [user for user in users if user.get("accountEnabled") is not False]
    missing_upn = [user for user in active_users if not isinstance(user.get("userPrincipalName"), str) or not user["userPrincipalName"].strip()]
    if missing_upn:
        return [observation(
            "Microsoft Graph Users",
            "Entra tenant",
            reference,
            "failed",
            f"활성 Entra 계정 {len(active_users)}건 중 고유 UPN이 없는 계정이 {len(missing_upn)}건입니다.",
        )]
    try:
        ledger = google_sheets.identity_binding_ledger(google_sheets.identity_binding_check(IDENTITY_BINDING_CONTROL))
    except google_sheets.SheetsError as error:
        return [observation(
            "Microsoft Graph Users",
            "Entra tenant",
            reference,
            "inconclusive",
            f"활성 Entra 계정 {len(active_users)}건의 UPN을 읽었지만 인사 대장·계정 예외 대장을 읽지 못했습니다: {error}",
        )]

    day = today or datetime.now(timezone(timedelta(hours=9))).date()
    bound = excepted = departed = unbound = expired = 0
    for user in active_users:
        employee_id = user.get("employeeId")
        employee_id = employee_id.strip() if isinstance(employee_id, str) else ""
        if employee_id and employee_id in ledger.personnel:
            termination = ledger.personnel[employee_id]
            if termination is not None and termination < day:
                departed += 1
            else:
                bound += 1
            continue
        expiry = ledger.exceptions.get(user["userPrincipalName"].strip().casefold())
        if expiry is None:
            unbound += 1
        elif expiry < day:
            expired += 1
        else:
            excepted += 1

    results: list[dict[str, str]] = []
    if departed:
        results.append(observation(
            "Microsoft Graph Users", "Entra tenant", reference, "failed",
            f"퇴사일이 지난 인사 대장 사번에 연결된 활성 Entra 계정이 {departed}건 있습니다.",
        ))
    if unbound or expired:
        detail = f" (예외 기간이 끝난 계정 {expired}건 포함)" if expired else ""
        results.append(observation(
            "Microsoft Graph Users", "Entra tenant", reference, "failed",
            f"인사 대장 사번이나 유효한 계정 예외로 연결되지 않은 활성 Entra 계정이 {unbound + expired}건 있습니다{detail}.",
        ))
    if results:
        return results
    return [observation(
        "Microsoft Graph Users", "Entra tenant", reference, "passed",
        f"활성 Entra 계정 {len(active_users)}건 모두 고유 UPN이 있고 인사 대장 사번 {bound}건, 승인된 계정 예외 {excepted}건으로 연결됩니다.",
    )]


def _graph_requires_premium(error: ConnectorError) -> bool:
    return (
        isinstance(error, ConnectorHTTPError)
        and error.status_code == 403
        and error.provider_code == GRAPH_NON_PREMIUM_TENANT_ERROR
    )


def _graph_privileged_users(token: str, endpoint: str) -> dict[str, str]:
    """Return active directory-role members that are users, keyed by object id.

    ``/directoryRoles`` lists only activated roles, which is where active
    assignments live. Members are read per role with complete pagination
    instead of ``$expand`` because an expansion is capped by Microsoft Graph.
    """

    users: dict[str, str] = {}
    for role in _graph_items(endpoint + "/directoryRoles?$select=id,displayName", token):
        role_id = role.get("id")
        if not isinstance(role_id, str) or not role_id:
            raise ConnectorError("Microsoft Graph directory role 응답 형식이 올바르지 않습니다.")
        members = _graph_items(
            endpoint + f"/directoryRoles/{quote(role_id, safe='')}/members?$select=id,userPrincipalName",
            token,
        )
        for member in members:
            if member.get("@odata.type") != "#microsoft.graph.user":
                continue
            member_id = member.get("id")
            if not isinstance(member_id, str) or not member_id:
                raise ConnectorError("Microsoft Graph directory role member 응답 형식이 올바르지 않습니다.")
            users[member_id] = str(member.get("userPrincipalName") or member_id)
            if len(users) > GRAPH_MAX_PRIVILEGED_USERS:
                raise ConnectorError("Microsoft Graph 관리자 역할 구성원 수가 허용 범위를 초과했습니다.")
    return users


IEM_C05_WINDOW = timedelta(hours=24)
IEM_C05_MAX_FINDINGS = 100
IEM_C05_HIGH_RISK_ACTIVITIES = {
    "add member to role": "관리자 역할 부여",
    "add eligible member to role": "관리자 역할 부여",
    "add scoped member to role": "관리자 역할 부여",
    "add member to role outside of pim (permanent)": "관리자 역할 부여",
    "update application - certificates and secrets management": "앱 비밀키·인증서 추가",
    "add service principal credentials": "앱 비밀키·인증서 추가",
    "consent to application": "앱 권한 동의",
    "add delegated permission grant": "앱 권한 동의",
    "add app role assignment to service principal": "앱 권한 동의",
    "update authorization policy": "보안 정책 변경",
    "add conditional access policy": "보안 정책 변경",
    "update conditional access policy": "보안 정책 변경",
    "delete conditional access policy": "보안 정책 변경",
    "set domain authentication": "보안 정책 변경",
    "set federation settings on domain": "보안 정책 변경",
    "delete user": "사용자 삭제",
    "hard delete user": "사용자 삭제",
}
IEM_C05_POLICY_ACTIVITIES = frozenset({"add policy", "update policy", "delete policy"})


def _iem_c_05_activity(value: Any) -> str:
    text = value if isinstance(value, str) else ""
    return " ".join(text.replace("\u2013", "-").replace("\u2014", "-").lower().split())


def _iem_c_05_modified_true(audit: dict[str, Any], names: frozenset[str]) -> bool:
    for target in audit.get("targetResources") or []:
        if not isinstance(target, dict):
            continue
        for prop in target.get("modifiedProperties") or []:
            if not isinstance(prop, dict) or prop.get("displayName") not in names:
                continue
            value = prop.get("newValue")
            if isinstance(value, str) and value.strip().strip('"').lower() in {"true", "allprincipals"}:
                return True
    return False


# A user consenting for themselves is allowed by Entra's default user-consent
# setting; only tenant-wide (admin) consent is a high-risk change.
IEM_C05_TENANT_WIDE_CONSENT = frozenset({
    "ConsentContext.IsAdminConsent",
    "ConsentContext.OnBehalfOfAll",
    "DelegatedPermissionGrant.ConsentType",
})


def _iem_c_05_high_risk_rule(audit: dict[str, Any]) -> str | None:
    activity = _iem_c_05_activity(audit.get("activityDisplayName"))
    if activity in {"consent to application", "add delegated permission grant"}:
        return "앱 권한 동의" if _iem_c_05_modified_true(audit, IEM_C05_TENANT_WIDE_CONSENT) else None
    if activity in IEM_C05_HIGH_RISK_ACTIVITIES:
        return IEM_C05_HIGH_RISK_ACTIVITIES[activity]
    if audit.get("category") == "Policy" and activity in IEM_C05_POLICY_ACTIVITIES:
        return "보안 정책 변경"
    return None


def _graph_admin_role_members(token: str, endpoint: str) -> dict[str, str]:
    """Return users and service principals holding an activated admin role.

    Only "... Administrator" roles authorize directory changes.  Reader roles,
    Guest Inviter, Directory Synchronization Accounts and the device-local
    administrator role are not treated as administrators.  Membership is the
    current one, not the one at the time of each audited action.
    """

    members_by_id: dict[str, str] = {}
    for role in _graph_items(endpoint + "/directoryRoles?$select=id,displayName", token):
        role_id = role.get("id")
        name = role.get("displayName")
        if not isinstance(role_id, str) or not role_id or not isinstance(name, str):
            raise ConnectorError("Microsoft Graph directory role 응답 형식이 올바르지 않습니다.")
        if "Administrator" not in name or "Device Local Administrator" in name:
            continue
        members = _graph_items(
            endpoint + f"/directoryRoles/{quote(role_id, safe='')}/members?$select=id,userPrincipalName,displayName",
            token,
        )
        for member in members:
            if member.get("@odata.type") not in {"#microsoft.graph.user", "#microsoft.graph.servicePrincipal"}:
                continue
            member_id = member.get("id")
            if not isinstance(member_id, str) or not member_id:
                raise ConnectorError("Microsoft Graph directory role member 응답 형식이 올바르지 않습니다.")
            members_by_id[member_id] = str(member.get("userPrincipalName") or member.get("displayName") or member_id)
            if len(members_by_id) > GRAPH_MAX_PRIVILEGED_USERS:
                raise ConnectorError("Microsoft Graph 관리자 역할 구성원 수가 허용 범위를 초과했습니다.")
    return members_by_id


def _iem_c_05_actor(audit: dict[str, Any]) -> tuple[str | None, str, set[str]]:
    """Return (directory object id, display name, identifiers for the allowlist)."""

    initiated = audit.get("initiatedBy") if isinstance(audit.get("initiatedBy"), dict) else {}
    user = initiated.get("user") if isinstance(initiated.get("user"), dict) else None
    if user and isinstance(user.get("id"), str) and user["id"]:
        upn = user.get("userPrincipalName") if isinstance(user.get("userPrincipalName"), str) else ""
        return user["id"], upn or user["id"], {user["id"].lower(), upn.lower()} - {""}
    app = initiated.get("app") if isinstance(initiated.get("app"), dict) else None
    if app and isinstance(app.get("servicePrincipalId"), str) and app["servicePrincipalId"]:
        app_id = app.get("appId") if isinstance(app.get("appId"), str) else ""
        return (
            app["servicePrincipalId"],
            str(app.get("displayName") or app_id or app["servicePrincipalId"]),
            {app["servicePrincipalId"].lower(), app_id.lower()} - {""},
        )
    return None, "주체 미상", set()


def _iem_c_05_approved_actors() -> set[str]:
    """Optional approved automation or break-glass identities.

    Service principals are usually authorized with Graph application
    permissions rather than directory roles, so approved automation is listed
    explicitly by object id, UPN, service principal id or app id.
    """

    raw = _connector_value("IEM_C05_APPROVED_ACTORS")
    if not raw:
        return set()
    try:
        values = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ConnectorError("IEM_C05_APPROVED_ACTORS는 JSON 배열로 설정해야 합니다.") from error
    if not isinstance(values, list) or len(values) > 200 or any(not isinstance(value, str) or not 1 <= len(value.strip()) <= 256 for value in values):
        raise ConnectorError("IEM_C05_APPROVED_ACTORS에 최대 200개의 식별자 문자열을 설정해야 합니다.")
    return {value.strip().lower() for value in values}


def graph_iem_c_05_directory_audit_review(*, now: datetime | None = None) -> list[dict[str, str]]:
    """IEM-C-05: high-risk Entra directory changes must come from administrators.

    Directory audit logs are available on Entra ID Free, unlike sign-in logs.
    The full 24-hour window is read; a role assignment, application credential,
    consent/permission grant, security policy change or user deletion made
    (or attempted) by an identity without an activated admin role is a
    finding.  Only the actor name, activity and audit id are recorded.
    """

    reference = "/auditLogs/directoryAudits"
    try:
        token, endpoint = _graph_token()
        since = (now or datetime.now(timezone.utc)) - IEM_C05_WINDOW
        since_value = since.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        audits = _graph_items(
            endpoint + f"{reference}?$filter={quote(f'activityDateTime ge {since_value}')}&$top=500",
            token,
        )
        administrators = _graph_admin_role_members(token, endpoint)
        approved = _iem_c_05_approved_actors()
        high_risk = 0
        unknown_actor = 0
        findings: list[dict[str, str]] = []
        for audit in audits:
            rule = _iem_c_05_high_risk_rule(audit)
            if rule is None:
                continue
            high_risk += 1
            actor_id, actor, identifiers = _iem_c_05_actor(audit)
            if actor_id is None:
                unknown_actor += 1
                continue
            if actor_id in administrators or identifiers & approved:
                continue
            audit_id = str(audit.get("id") or "unknown")
            attempted = " 시도" if audit.get("result") == "failure" else ""
            findings.append(observation(
                "Microsoft Graph directory audits",
                actor,
                f"{reference}#{quote(audit_id, safe='')}",
                "failed",
                f"관리자 역할이 없는 주체의 고위험 디렉터리 작업{attempted}: {rule} ({audit.get('activityDisplayName')}).",
                finding_id=audit_id,
                kind="directory_audit",
            ))
        if findings:
            shown = findings[:IEM_C05_MAX_FINDINGS]
            if len(findings) > len(shown):
                shown.insert(0, observation(
                    "Microsoft Graph directory audits", "Entra tenant", reference, "failed",
                    f"관리자 역할이 없는 주체의 고위험 작업 {len(findings)}건 중 최근 {len(shown)}건만 개별 기록했습니다.",
                    kind="directory_audit",
                ))
            return shown
        if unknown_actor:
            return [observation(
                "Microsoft Graph directory audits",
                "Entra tenant",
                reference,
                "inconclusive",
                f"고위험 디렉터리 작업 {unknown_actor}건의 수행 주체를 감사 기록에서 확인할 수 없어 판정하지 않았습니다.",
                kind="directory_audit",
            )]
        return [observation(
            "Microsoft Graph directory audits",
            "Entra tenant",
            reference,
            "passed",
            f"최근 24시간 디렉터리 감사 기록 {len(audits)}건을 모두 읽었고, 고위험 작업 {high_risk}건은 모두 관리자 역할 보유자 또는 승인된 주체가 수행했습니다.",
            kind="directory_audit",
        )]
    except ConnectorError as error:
        return [observation("Microsoft Graph directory audits", "Entra tenant", reference, "inconclusive", str(error))]
    except Exception:
        return [observation("Microsoft Graph directory audits", "Entra tenant", reference, "inconclusive", "Microsoft Graph 디렉터리 감사 기록을 끝까지 읽지 못했습니다.")]


def _graph_admin_mfa_methods(token: str, endpoint: str) -> list[dict[str, str]]:
    """Entra ID Free fallback for IAM-C-02's administrator MFA check.

    ``userRegistrationDetails`` is an Entra ID P1/P2 report. Free tenants can
    still read each privileged user's registered authentication methods, so
    the same question is answered from the authoritative method objects.
    """

    users = _graph_privileged_users(token, endpoint)
    if not users:
        return [observation(
            "Microsoft Graph", "Entra tenant", "/directoryRoles", "failed",
            "활성 관리자 역할 구성원을 찾지 못했습니다.",
        )]
    results = []
    for user_id, principal in sorted(users.items(), key=lambda item: item[1].lower()):
        reference = f"/users/{user_id}/authentication/methods"
        methods = _graph_items(endpoint + f"/users/{quote(user_id, safe='')}/authentication/methods", token)
        registered = {method.get("@odata.type") for method in methods}
        passed = bool(registered & GRAPH_MFA_METHOD_TYPES)
        results.append(observation(
            "Microsoft Graph authentication methods", principal, reference,
            "passed" if passed else "failed",
            "관리자 계정에 MFA 인증 수단이 등록되어 있습니다." if passed else
            "관리자 계정에 MFA 인증 수단(Authenticator·전화·FIDO2·OATH 등)이 등록되어 있지 않습니다.",
        ))
    return results


def graph_mfa() -> list[dict[str, str]]:
    reference = "/reports/authenticationMethods/userRegistrationDetails"
    try:
        token, endpoint = _graph_token()
        try:
            users = _graph_items(
                endpoint + reference + "?$select=userPrincipalName,isMfaRegistered,isAdmin&$top=100",
                token,
            )
        except ConnectorError as error:
            if not _graph_requires_premium(error):
                raise
            # Entra ID Free: the registration report is licensed, the
            # per-user authentication method objects are not.
            return _graph_admin_mfa_methods(token, endpoint)
        results = []
        for user in users:
            if not user.get("isAdmin"):
                continue
            passed = user.get("isMfaRegistered") is True
            results.append(observation("Microsoft Graph", user.get("userPrincipalName", "unknown"), reference, "passed" if passed else "failed", "관리자 MFA가 등록되었습니다." if passed else "관리자 MFA가 등록되지 않았습니다."))
        return results or [observation("Microsoft Graph", "Entra tenant", reference, "inconclusive", "조회된 관리자 MFA 등록 정보가 없습니다.")]
    except ConnectorError as error:
        return [observation("Microsoft Graph", "Entra tenant", reference, "inconclusive", str(error))]


def _is_loopback_uri(uri: str) -> bool:
    try:
        host = urlparse(uri).hostname
    except ValueError:
        return False
    return host in {"localhost", "127.0.0.1", "::1"}


def graph_applications() -> list[dict[str, str]]:
    try:
        token, endpoint = _graph_token()
        applications = _graph_items(endpoint + "/applications?$select=id,displayName,web,spa,publicClient,passwordCredentials,keyCredentials&$top=100", token)
        current = datetime.now(timezone.utc)
        results = []
        for app in applications:
            # Redirect URIs live on three platforms; checking only ``web``
            # passed an ``http://`` single-page-app or public-client URI.
            redirect_uris = [
                uri
                for platform in ("web", "spa", "publicClient")
                for uri in ((app.get(platform) or {}).get("redirectUris") or [])
                if isinstance(uri, str)
                # Native apps redirect to a loopback listener over http
                # (RFC 8252); Entra accepts http only for localhost there.
                and not (platform == "publicClient" and _is_loopback_uri(uri))
            ]
            credentials = [*app.get("passwordCredentials", []), *app.get("keyCredentials", [])]
            expired = any(datetime.fromisoformat(item["endDateTime"].replace("Z", "+00:00")) <= current for item in credentials if item.get("endDateTime"))
            unsafe_uri = any(uri.lower().startswith("http://") for uri in redirect_uris)
            passed = not unsafe_uri and not expired
            summary = "HTTPS redirect URI와 유효한 애플리케이션 자격증명이 확인되었습니다." if passed else "HTTP redirect URI 또는 만료된 애플리케이션 자격증명이 있습니다."
            results.append(observation("Microsoft Graph", app.get("displayName", app.get("id", "unknown")), f"/applications/{app.get('id', 'unknown')}", "passed" if passed else "failed", summary))
        return results or [observation("Microsoft Graph", "Entra tenant", "/applications", "inconclusive", "Entra 애플리케이션을 하나도 읽지 못해 Redirect URI·자격증명을 판정하지 않았습니다.")]
    except (ConnectorError, ValueError) as error:
        return [observation("Microsoft Graph", "Entra tenant", "/applications", "inconclusive", str(error))]


# Built-in authentication strengths that require multifactor authentication
# (MFA, passwordless MFA, phishing-resistant MFA).
GRAPH_MFA_AUTHENTICATION_STRENGTHS = frozenset({
    "00000000-0000-0000-0000-000000000002",
    "00000000-0000-0000-0000-000000000003",
    "00000000-0000-0000-0000-000000000004",
})


def _conditional_access_requires_mfa(controls: Any) -> bool:
    """Every path through the grant must include MFA.

    With ``OR``, any single control satisfies the grant, so the grant forces
    MFA only when MFA is its sole control.  Terms of use, custom factors and
    authentication strengths count as controls too.
    """

    if not isinstance(controls, dict):
        return False
    built_in = controls.get("builtInControls") if isinstance(controls.get("builtInControls"), list) else []
    strength = controls.get("authenticationStrength")
    strength_id = strength.get("id") if isinstance(strength, dict) else None
    mfa_by_strength = strength_id in GRAPH_MFA_AUTHENTICATION_STRENGTHS
    if "mfa" not in built_in and not mfa_by_strength:
        return False
    other_controls = (
        [item for item in built_in if item != "mfa"]
        + list(controls.get("termsOfUse") or [])
        + list(controls.get("customAuthenticationFactors") or [])
        + ([strength_id] if strength_id and not mfa_by_strength else [])
        + (["authenticationStrength"] if mfa_by_strength and "mfa" in built_in else [])
    )
    return not other_controls or (controls.get("operator") or "OR").upper() == "AND"


def _conditional_access_covers_all_users(policy: dict[str, Any], approved_exclusions: frozenset[str] = frozenset()) -> bool:
    """Accept only an enabled MFA policy whose scope is demonstrably global.

    Exclusions are allowed only for object IDs (break-glass accounts, the
    directory-sync role template) approved in IAM_C02_CA_APPROVED_EXCLUSIONS.
    Any include or exclude narrowing by location, platform, client app, risk,
    device, authentication flow or application filter makes it a subset.
    """

    if policy.get("state") != "enabled" or not _conditional_access_requires_mfa(policy.get("grantControls")):
        return False
    conditions = policy.get("conditions")
    if not isinstance(conditions, dict):
        return False
    users = conditions.get("users") if isinstance(conditions.get("users"), dict) else {}
    applications = conditions.get("applications") if isinstance(conditions.get("applications"), dict) else {}
    if users.get("includeUsers") != ["All"] or applications.get("includeApplications") != ["All"]:
        return False
    excluded = [
        str(item)
        for key in ("excludeUsers", "excludeGroups", "excludeRoles")
        for item in (users.get(key) or [])
    ]
    if users.get("excludeGuestsOrExternalUsers") or not set(excluded) <= approved_exclusions:
        return False
    if any(applications.get(key) for key in ("excludeApplications", "includeUserActions", "includeAuthenticationContextClassReferences", "applicationFilter")):
        return False
    locations = conditions.get("locations")
    if isinstance(locations, dict) and (locations.get("excludeLocations") or locations.get("includeLocations") not in (None, [], ["All"])):
        return False
    platforms = conditions.get("platforms")
    if isinstance(platforms, dict) and (platforms.get("excludePlatforms") or (platforms.get("includePlatforms") not in (None, ["all"]))):
        return False
    if conditions.get("clientAppTypes") not in (None, [], ["all"]):
        return False
    devices = conditions.get("devices")
    if isinstance(devices, dict) and any(devices.get(key) for key in ("deviceFilter", "includeDevices", "excludeDevices", "includeDeviceStates", "excludeDeviceStates")):
        return False
    # Risk-filtered or flow-filtered policies apply only to a subset.
    return not any(conditions.get(key) for key in (
        "userRiskLevels", "signInRiskLevels", "servicePrincipalRiskLevels", "insiderRiskLevels", "authenticationFlows",
    ))


def _conditional_access_approved_exclusions() -> frozenset[str]:
    raw = _connector_value("IAM_C02_CA_APPROVED_EXCLUSIONS")
    if not raw:
        return frozenset()
    try:
        values = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ConnectorError("IAM_C02_CA_APPROVED_EXCLUSIONS는 객체 ID JSON 배열이어야 합니다.") from error
    if not isinstance(values, list) or len(values) > 20 or any(not isinstance(item, str) or not 1 <= len(item) <= 64 for item in values):
        raise ConnectorError("IAM_C02_CA_APPROVED_EXCLUSIONS에 최대 20개의 객체 ID를 JSON 배열로 설정해야 합니다.")
    return frozenset(values)


def _graph_security_defaults(token: str, endpoint: str, *, reason: str) -> list[dict[str, str]]:
    """Evaluate Entra security defaults as the tenant-wide MFA enforcement.

    Security defaults and Conditional Access are mutually exclusive. When no
    global Conditional Access MFA policy is available, an enabled security
    defaults policy is the platform's tenant-wide MFA requirement.
    """

    reference = "/policies/identitySecurityDefaultsEnforcementPolicy"
    policy = _json_request(endpoint + reference, headers={"Authorization": f"Bearer {token}"})
    enabled = policy.get("isEnabled") if isinstance(policy, dict) else None
    if not isinstance(enabled, bool):
        raise ConnectorError("Microsoft Graph 보안 기본값 응답 형식이 올바르지 않습니다.")
    if enabled:
        return [observation(
            "Microsoft Graph security defaults", "Entra tenant", reference, "passed",
            f"{reason} 보안 기본값이 활성화되어 모든 사용자에게 MFA가 강제됩니다.",
        )]
    return [observation(
        "Microsoft Graph security defaults", "Entra tenant", reference, "failed",
        f"{reason} 보안 기본값도 비활성화되어 전역 MFA 강제 정책이 없습니다.",
    )]


def graph_conditional_access() -> list[dict[str, str]]:
    """Check tenant-wide MFA enforcement via Conditional Access or security defaults."""

    reference = "/identity/conditionalAccess/policies"
    try:
        token, endpoint = _graph_token()
        try:
            policies = _graph_items(
                endpoint + "/identity/conditionalAccess/policies?$select=id,displayName,state,conditions,grantControls&$top=100",
                token,
            )
        except ConnectorError as error:
            if not _graph_requires_premium(error):
                raise
            return _graph_security_defaults(token, endpoint, reason="Entra ID Free 테넌트라 Conditional Access를 사용할 수 없어,")
        approved = _conditional_access_approved_exclusions()
        if any(_conditional_access_covers_all_users(policy, approved) for policy in policies if isinstance(policy, dict)):
            return [observation("Microsoft Graph", "Entra tenant", reference, "passed", "모든 사용자·애플리케이션에 적용되는 활성 MFA Conditional Access 정책이 있습니다.")]
        if not policies:
            # A tenant without any Conditional Access policy may still enforce
            # MFA globally through security defaults.
            return _graph_security_defaults(token, endpoint, reason="Conditional Access 정책이 없어,")
        return [observation("Microsoft Graph", "Entra tenant", reference, "failed", "모든 사용자·애플리케이션에 적용되는 활성 MFA Conditional Access 정책이 없습니다.")]
    except ConnectorError as error:
        return [observation("Microsoft Graph", "Entra tenant", reference, "inconclusive", str(error))]


def _github_security_alert_observation(
    *,
    base: str,
    headers: dict[str, str],
    path: str,
    source: str,
    target: str,
    has_failing_alert: Callable[[dict[str, Any]], bool],
    success_summary: str,
    failure_summary: str,
    disabled_summary: str,
) -> dict[str, str]:
    """Return a privacy-safe GitHub security gate observation.

    Alert titles, paths, secret values, and dependency names deliberately stay
    at GitHub. GapZer0 records only the endpoint, count-level judgment, and a
    generalized summary.
    """

    reference = f"{base}{path}"
    try:
        alerts = _json_request(reference, headers=headers)
        if not isinstance(alerts, list):
            raise ConnectorError("GitHub 보안 경고 목록 응답이 올바르지 않습니다.")
        if any(has_failing_alert(alert) for alert in alerts if isinstance(alert, dict)):
            return observation(source, target, reference, "failed", failure_summary)
        if len(alerts) >= 100:
            return observation(source, target, reference, "inconclusive", "GitHub 보안 경고 결과가 100건 이상이어서 전체 범위를 확인하지 못했습니다.")
        return observation(source, target, reference, "passed", success_summary)
    except ConnectorHTTPError as error:
        if error.status_code == 404:
            return observation(source, target, reference, "failed", disabled_summary)
        return observation(source, target, reference, "inconclusive", "GitHub 보안 경고 상태를 조회하지 못했습니다.")
    except ConnectorError:
        return observation(source, target, reference, "inconclusive", "GitHub 보안 경고 상태를 조회하지 못했습니다.")


def _github_alert_severity(alert: dict[str, Any]) -> str:
    rule = alert.get("rule")
    if isinstance(rule, dict):
        value = rule.get("security_severity_level") or rule.get("severity")
        if isinstance(value, str):
            return value.lower()
    advisory = alert.get("security_advisory")
    if isinstance(advisory, dict) and isinstance(advisory.get("severity"), str):
        return advisory["severity"].lower()
    return ""


def _github_action_run(payload: Any, *, branch: str, commit_sha: str) -> dict[str, Any] | None:
    """Return the newest completed run for one branch and immutable SHA."""

    if not isinstance(payload, dict) or not isinstance(payload.get("workflow_runs"), list):
        raise ConnectorError("GitHub Actions 실행 목록 응답이 올바르지 않습니다.")
    candidates = [
        item for item in payload["workflow_runs"]
        if isinstance(item, dict)
        and item.get("head_sha") == commit_sha
        and item.get("head_branch") == branch
        and item.get("status") == "completed"
        and isinstance(item.get("id"), int)
    ]
    return max(candidates, key=lambda item: str(item.get("created_at") or ""), default=None)


GITHUB_FAILED_CONCLUSIONS = frozenset({"failure", "timed_out", "startup_failure", "action_required"})


def _github_workflow_outcomes(payload: Any, *, branch: str, commit_sha: str) -> tuple[list[str], int]:
    """(failing workflow names, succeeded workflow count) for one commit.

    Each workflow is judged by its own newest completed run, so a successful
    re-run supersedes an earlier failure.  A cancelled run (superseded by
    concurrency) is neither a failure nor a success.
    """

    newest: dict[str, dict[str, Any]] = {}
    for item in payload.get("workflow_runs", []) if isinstance(payload, dict) else []:
        if not (
            isinstance(item, dict) and item.get("head_sha") == commit_sha and item.get("head_branch") == branch
            and item.get("status") == "completed"
        ):
            continue
        key = str(item.get("workflow_id") or item.get("path") or item.get("name") or "unknown")
        if key not in newest or str(item.get("created_at") or "") > str(newest[key].get("created_at") or ""):
            newest[key] = item
    failing = sorted(
        str(item.get("name") or key)[:80] for key, item in newest.items()
        if str(item.get("conclusion") or "") in GITHUB_FAILED_CONCLUSIONS
    )
    succeeded = sum(1 for item in newest.values() if item.get("conclusion") == "success")
    return failing, succeeded


def _github_ci_context(branch: str, commit_sha: str | None, run: dict[str, Any] | None = None) -> dict[str, str]:
    """Return display-safe provenance that survives the immutable snapshot."""

    context = {"branch": branch}
    if commit_sha:
        context["commit_sha"] = commit_sha
    if run is not None and isinstance(run.get("id"), int):
        context["workflow_run_id"] = str(run["id"])
    return context


def _app_e01_archive_members(body: bytes) -> dict[str, bytes]:
    """Read the small, fixed-shape CI evidence archive without extracting it."""

    try:
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            entries = [entry for entry in archive.infolist() if not entry.is_dir()]
            if not 1 <= len(entries) <= APP_E01_ARTIFACT_MAX_FILES:
                raise ConnectorError("GitHub Actions 보안 산출물 파일 구성이 올바르지 않습니다.")
            files: dict[str, bytes] = {}
            total_size = 0
            for entry in entries:
                name = entry.filename
                if (
                    not name
                    or name.startswith("/")
                    or "\\" in name
                    or "\x00" in name
                    or any(part in {"", ".", ".."} for part in name.split("/"))
                    or entry.file_size > APP_E01_ARTIFACT_MAX_FILE_BYTES
                ):
                    raise ConnectorError("GitHub Actions 보안 산출물 파일 구성이 올바르지 않습니다.")
                with archive.open(entry) as item:
                    content = item.read(APP_E01_ARTIFACT_MAX_FILE_BYTES + 1)
                if len(content) > APP_E01_ARTIFACT_MAX_FILE_BYTES:
                    raise ConnectorError("GitHub Actions 보안 산출물 파일 크기가 허용 범위를 초과했습니다.")
                total_size += len(content)
                if total_size > APP_E01_ARTIFACT_MAX_BYTES or name in files:
                    raise ConnectorError("GitHub Actions 보안 산출물 파일 구성이 올바르지 않습니다.")
                files[name] = content
            return files
    except (OSError, RuntimeError, zipfile.BadZipFile) as error:
        raise ConnectorError("GitHub Actions 보안 산출물이 올바른 ZIP 형식이 아닙니다.") from error


def _app_e01_json(body: bytes, label: str) -> Any:
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ConnectorError(f"{label} 형식이 올바른 JSON이 아닙니다.") from error


def _app_e01_report_payloads(body: bytes, commit_sha: str) -> dict[str, Any]:
    """Validate the SHA-bound manifest and return the three verified reports."""

    files = _app_e01_archive_members(body)
    manifest_body = files.get(APP_E01_MANIFEST_NAME)
    if manifest_body is None:
        raise ConnectorError("GitHub Actions 보안 산출물 manifest가 없습니다.")
    manifest = _app_e01_json(manifest_body, "GitHub Actions 보안 산출물 manifest")
    if (
        not isinstance(manifest, dict)
        or manifest.get("schema") != APP_E01_MANIFEST_SCHEMA
        or manifest.get("commit_sha") != commit_sha
        or not isinstance(manifest.get("reports"), dict)
    ):
        raise ConnectorError("GitHub Actions 보안 산출물 manifest가 대상 커밋과 일치하지 않습니다.")

    reports: dict[str, Any] = {}
    for kind in APP_E01_REPORT_KINDS:
        item = manifest["reports"].get(kind)
        if not isinstance(item, dict):
            raise ConnectorError("GitHub Actions 보안 산출물 manifest가 올바르지 않습니다.")
        path, digest = item.get("path"), item.get("sha256")
        if (
            not isinstance(path, str)
            or path not in files
            or "/" in path
            or not isinstance(digest, str)
            or len(digest) != 64
            or any(character not in "0123456789abcdef" for character in digest.lower())
        ):
            raise ConnectorError("GitHub Actions 보안 산출물 manifest가 올바르지 않습니다.")
        report_body = files[path]
        if sha256(report_body).hexdigest() != digest.lower():
            raise ConnectorError("GitHub Actions 보안 산출물 무결성 검증에 실패했습니다.")
        reports[kind] = _app_e01_json(report_body, f"GitHub Actions {kind} 산출물")
    return reports


def _trivy_critical_findings(report: Any) -> int:
    if not isinstance(report, dict) or not isinstance(report.get("Results"), list):
        raise ConnectorError("GitHub Actions Trivy 산출물 형식이 올바르지 않습니다.")
    findings = 0
    for result in report["Results"]:
        if not isinstance(result, dict):
            raise ConnectorError("GitHub Actions Trivy 산출물 형식이 올바르지 않습니다.")
        for field in ("Vulnerabilities", "Misconfigurations", "Secrets"):
            items = result.get(field, [])
            if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
                raise ConnectorError("GitHub Actions Trivy 산출물 형식이 올바르지 않습니다.")
            findings += sum(str(item.get("Severity", "")).upper() == "CRITICAL" for item in items)
    return findings


def _semgrep_findings(report: Any) -> int:
    if (
        not isinstance(report, dict)
        or not isinstance(report.get("version"), str)
        or not isinstance(report.get("results"), list)
        or any(not isinstance(item, dict) for item in report["results"])
    ):
        raise ConnectorError("GitHub Actions Semgrep 산출물 형식이 올바르지 않습니다.")
    # A scan that failed to load rules or parse files reports zero results
    # alongside its errors; that is not a clean scan.
    errors = report.get("errors", [])
    if not isinstance(errors, list):
        raise ConnectorError("GitHub Actions Semgrep 산출물 형식이 올바르지 않습니다.")
    blocking = [item for item in errors if not isinstance(item, dict) or str(item.get("level", "error")).lower() == "error"]
    if blocking:
        raise ConnectorError(f"Semgrep 실행 오류 {len(blocking)}건이 보고되어 검사 결과를 신뢰할 수 없습니다.")
    paths = report.get("paths")
    scanned = paths.get("scanned") if isinstance(paths, dict) else None
    if isinstance(scanned, list) and not scanned:
        raise ConnectorError("Semgrep이 검사한 파일이 없습니다.")
    return len(report["results"])


def _valid_sbom(report: Any) -> bool:
    if not isinstance(report, dict):
        return False
    # An SBOM that lists no component documents nothing about what shipped.
    if isinstance(report.get("spdxVersion"), str) and report["spdxVersion"].startswith("SPDX-"):
        return isinstance(report.get("packages"), list) and bool(report["packages"])
    return report.get("bomFormat") == "CycloneDX" and isinstance(report.get("components"), list) and bool(report["components"])


def _ci_security_artifact_observations(
    *,
    base: str,
    headers: dict[str, str],
    target: str,
    branch: str,
    run: dict[str, Any] | None,
    commit_sha: str | None,
) -> list[dict[str, str]]:
    """Return one privacy-safe observation for every required CI report type."""

    sources = {
        "trivy": "GitHub Actions Trivy",
        "semgrep": "GitHub Actions Semgrep",
        "sbom": "GitHub Actions SBOM",
    }
    if run is None:
        context = _github_ci_context(branch, commit_sha)
        return [
            observation(source, target, f"{base}/actions/runs", "inconclusive", "대상 브랜치 커밋의 완료된 GitHub Actions 실행을 찾지 못했습니다.", **context)
            for source in sources.values()
        ]

    run_id = run["id"]
    reference = str(run.get("html_url") or f"{base}/actions/runs/{run_id}")
    context = _github_ci_context(branch, commit_sha, run)
    try:
        payload = _json_request(f"{base}/actions/runs/{run_id}/artifacts?per_page=100", headers=headers)
        artifacts = payload.get("artifacts") if isinstance(payload, dict) else None
        if not isinstance(artifacts, list):
            raise ConnectorError("GitHub Actions 산출물 목록 응답이 올바르지 않습니다.")
        artifact = next(
            (
                item for item in artifacts
                if isinstance(item, dict)
                and item.get("name") == APP_E01_ARTIFACT_NAME
                and item.get("expired") is False
                and isinstance(item.get("id"), int)
                and isinstance(item.get("size_in_bytes"), int)
                and 0 < item["size_in_bytes"] <= APP_E01_ARTIFACT_MAX_BYTES
            ),
            None,
        )
        if artifact is None:
            raise ConnectorError("대상 커밋의 필수 GitHub Actions 보안 산출물을 찾지 못했습니다.")
        reports = _app_e01_report_payloads(
            _bytes_request(f"{base}/actions/artifacts/{artifact['id']}/zip", headers=headers),
            commit_sha or "",
        )
    except ConnectorError as error:
        return [observation(source, target, reference, "inconclusive", str(error), **context) for source in sources.values()]

    results: list[dict[str, str]] = []
    try:
        trivy_findings = _trivy_critical_findings(reports["trivy"])
    except ConnectorError as error:
        results.append(observation(sources["trivy"], target, reference, "inconclusive", str(error), **context))
    else:
        results.append(observation(
            sources["trivy"],
            target,
            reference,
            "failed" if trivy_findings else "passed",
            f"대상 커밋의 Trivy 보고서에 Critical finding {trivy_findings}건이 있습니다." if trivy_findings else "대상 커밋과 연결된 Trivy 보고서를 검증했습니다.",
            **context,
        ))
    try:
        semgrep_findings = _semgrep_findings(reports["semgrep"])
    except ConnectorError as error:
        results.append(observation(sources["semgrep"], target, reference, "inconclusive", str(error), **context))
    else:
        results.append(observation(
            sources["semgrep"],
            target,
            reference,
            "failed" if semgrep_findings else "passed",
            f"대상 커밋의 Semgrep 보고서에 finding {semgrep_findings}건이 있습니다." if semgrep_findings else "대상 커밋과 연결된 Semgrep 보고서를 검증했습니다.",
            **context,
        ))
    sbom_is_valid = _valid_sbom(reports["sbom"])
    results.append(observation(
        sources["sbom"],
        target,
        reference,
        "passed" if sbom_is_valid else "inconclusive",
        "대상 커밋과 연결된 SBOM을 검증했습니다." if sbom_is_valid else "GitHub Actions SBOM 산출물 형식이 올바르지 않습니다.",
        **context,
    ))
    return results


def _github_branch_ci_observations(
    *,
    base: str,
    headers: dict[str, str],
    owner: str,
    repository: str,
    branch: str,
    commit_sha: str,
) -> list[dict[str, str]]:
    """Collect one managed branch without allowing it to hide another's result."""

    target = f"{owner}/{repository}:{branch}"
    try:
        runs = _json_request(f"{base}/actions/runs?head_sha={quote(commit_sha, safe='')}&per_page=100", headers=headers)
        latest = _github_action_run(runs, branch=branch, commit_sha=commit_sha)
    except ConnectorError as error:
        context = _github_ci_context(branch, commit_sha)
        return [
            observation("GitHub Actions", target, f"{base}/actions/runs", "inconclusive", str(error), **context),
            *_ci_security_artifact_observations(
                base=base, headers=headers, target=target, branch=branch, run=None, commit_sha=commit_sha,
            ),
        ]

    context = _github_ci_context(branch, commit_sha, latest)
    if latest is None:
        results = [observation(
            "GitHub Actions", target, f"{base}/actions/runs", "inconclusive",
            "대상 브랜치 커밋의 완료된 GitHub Actions 실행을 찾지 못했습니다.", **context,
        )]
    else:
        # The newest run alone can be an unrelated green workflow (docs,
        # lint) that hides a failed security workflow on the same commit.
        failing, succeeded = _github_workflow_outcomes(runs, branch=branch, commit_sha=commit_sha)
        # The newest run may be skipped or cancelled while every workflow is green.
        passed = not failing and succeeded > 0
        results = [observation(
            "GitHub Actions",
            target,
            str(latest.get("html_url") or f"{base}/actions/runs/{latest['id']}"),
            "passed" if passed else "failed",
            "대상 브랜치 커밋의 모든 워크플로가 성공했습니다." if passed
            else f"대상 브랜치 커밋에서 실패한 워크플로가 있습니다: {', '.join(failing)}" if failing
            else f"대상 브랜치 커밋의 워크플로 상태: {latest.get('conclusion') or 'unknown'}",
            **context,
        )]
    results.extend(_ci_security_artifact_observations(
        base=base, headers=headers, target=target, branch=branch, run=latest, commit_sha=commit_sha,
    ))
    return results


def _github_required_check_names(value: Any) -> set[str]:
    """Context names from classic protection; ``contexts`` and ``checks`` repeat each other."""

    if not isinstance(value, dict):
        return set()
    names = {item for item in value.get("contexts") or [] if isinstance(item, str) and item}
    names |= {item.get("context") for item in value.get("checks") or [] if isinstance(item, dict) and isinstance(item.get("context"), str) and item.get("context")}
    return names


def _github_ruleset_check_names(base: str, headers: dict[str, str], branch: str) -> set[str]:
    """Required checks enforced by repository rulesets on this branch."""

    rules = _json_request(f"{base}/rules/branches/{quote(branch, safe='')}", headers=headers)
    if not isinstance(rules, list):
        raise ConnectorError("GitHub 브랜치 룰셋 응답이 올바르지 않습니다.")
    names: set[str] = set()
    for rule in rules:
        if not isinstance(rule, dict) or rule.get("type") != "required_status_checks":
            continue
        parameters = rule.get("parameters") if isinstance(rule.get("parameters"), dict) else {}
        names |= {
            item.get("context") for item in parameters.get("required_status_checks") or []
            if isinstance(item, dict) and isinstance(item.get("context"), str) and item.get("context")
        }
    return names


def _github_protection_observation(base: str, headers: dict[str, str], target: str, branch: str) -> dict[str, str]:
    """APP-E-01 requires branch protection *with* required status checks.

    PR reviews alone, or a protection object whose check list is empty, do
    not stop an unchecked merge.  Required checks may come from classic
    branch protection or from repository rulesets.
    """

    reference = f"{base}/branches/{quote(branch, safe='')}/protection"
    classic_exists = True
    try:
        protection = _json_request(reference, headers=headers)
    except ConnectorHTTPError as error:
        if error.status_code == 403 and error.provider_code == GITHUB_PLAN_FEATURE_UNAVAILABLE:
            # GitHub Free cannot enforce protection or rulesets on a private
            # repository at all, so nothing stops an unchecked merge.
            return observation(
                "GitHub REST API", target, reference, "failed",
                "비공개 저장소가 GitHub 무료 요금제라 기본 브랜치 보호·룰셋을 적용할 수 없어 검사 없이 병합할 수 있습니다.", branch=branch,
            )
        if error.status_code != 404:
            return observation("GitHub REST API", target, reference, "inconclusive", "기본 브랜치 보호 상태를 조회하지 못했습니다.", branch=branch)
        protection, classic_exists = {}, False
    except ConnectorError:
        return observation("GitHub REST API", target, reference, "inconclusive", "기본 브랜치 보호 상태를 조회하지 못했습니다.", branch=branch)
    names = _github_required_check_names(protection.get("required_status_checks") if isinstance(protection, dict) else None)
    if not names:
        try:
            names = _github_ruleset_check_names(base, headers, branch)
        except ConnectorHTTPError as error:
            if error.status_code != 404:
                return observation("GitHub REST API", target, reference, "inconclusive", "브랜치 룰셋의 필수 상태 검사를 조회하지 못했습니다.", branch=branch)
        except ConnectorError:
            return observation("GitHub REST API", target, reference, "inconclusive", "브랜치 룰셋의 필수 상태 검사를 조회하지 못했습니다.", branch=branch)
    if names:
        return observation("GitHub REST API", target, reference, "passed", f"기본 브랜치에 필수 상태 검사 {len(names)}개가 설정되어 있습니다.", branch=branch)
    summary = "기본 브랜치 보호에 필수 상태 검사가 없어 검사 없이 병합할 수 있습니다." if classic_exists else "기본 브랜치 보호가 설정되지 않았습니다."
    return observation("GitHub REST API", target, reference, "failed", summary, branch=branch)


def github_release_gate() -> list[dict[str, str]]:
    try:
        owner, repository, token = _configured("GITHUB_OWNER", "GITHUB_REPOSITORY", "GITHUB_TOKEN")
        headers = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}", "X-GitHub-Api-Version": "2026-03-10"}
        base = f"https://api.github.com/repos/{owner}/{repository}"
        repo = _json_request(base, headers=headers)
        branch = repo.get("default_branch")
        if not isinstance(branch, str) or not branch:
            raise ConnectorError("GitHub 저장소의 기본 브랜치를 확인하지 못했습니다.")
        commit = _json_request(f"{base}/commits/{quote(branch, safe='')}", headers=headers)
        commit_sha = commit.get("sha") if isinstance(commit, dict) else None
        if not isinstance(commit_sha, str) or not commit_sha:
            raise ConnectorError("GitHub 기본 브랜치의 커밋 SHA를 확인하지 못했습니다.")
        protection_observation = _github_protection_observation(base, headers, f"{owner}/{repository}:{branch}", branch)
        results = [protection_observation]
        results.extend(_github_branch_ci_observations(
            base=base, headers=headers, owner=owner, repository=repository, branch=branch, commit_sha=commit_sha,
        ))
        pull_request_reference = f"{base}/pulls?state=open"
        try:
            pull_request_heads = _github_open_pull_request_heads(base, headers, f"{owner}/{repository}")
        except ConnectorError as error:
            results.append(observation(
                "GitHub Pull Requests", f"{owner}/{repository}", pull_request_reference, "inconclusive", str(error),
            ))
        else:
            results.append(observation(
                "GitHub Pull Requests",
                f"{owner}/{repository}",
                pull_request_reference,
                "passed",
                f"열린 동일 저장소 Pull Request {len(pull_request_heads)}개의 head 브랜치를 CI/CD 대상으로 관리합니다.",
            ))
            for ci_branch, ci_commit_sha in pull_request_heads:
                if ci_branch == branch and ci_commit_sha == commit_sha:
                    continue
                results.extend(_github_branch_ci_observations(
                    base=base, headers=headers, owner=owner, repository=repository, branch=ci_branch, commit_sha=ci_commit_sha,
                ))
        target = f"{owner}/{repository}"
        results.extend((
            _github_security_alert_observation(
                base=base,
                headers=headers,
                path="/code-scanning/alerts?state=open&per_page=100",
                source="GitHub Code Scanning",
                target=target,
                has_failing_alert=lambda alert: _github_alert_severity(alert) in {"high", "critical"},
                success_summary="미해결 High/Critical 코드 스캔 경고가 없습니다.",
                failure_summary="미해결 High/Critical 코드 스캔 경고가 있습니다.",
                disabled_summary="GitHub Code Scanning이 설정되지 않았거나 이 저장소에서 사용할 수 없습니다.",
            ),
            _github_security_alert_observation(
                base=base,
                headers=headers,
                path="/secret-scanning/alerts?state=open&per_page=100",
                source="GitHub Secret Scanning",
                target=target,
                has_failing_alert=lambda _alert: True,
                success_summary="미해결 시크릿 스캔 경고가 없습니다.",
                failure_summary="미해결 시크릿 스캔 경고가 있습니다.",
                disabled_summary="GitHub Secret Scanning이 설정되지 않았거나 이 저장소에서 사용할 수 없습니다.",
            ),
            _github_security_alert_observation(
                base=base,
                headers=headers,
                path="/dependabot/alerts?state=open&per_page=100",
                source="GitHub Dependabot",
                target=target,
                has_failing_alert=lambda alert: _github_alert_severity(alert) in {"high", "critical"},
                success_summary="미해결 High/Critical Dependabot 경고가 없습니다.",
                failure_summary="미해결 High/Critical Dependabot 경고가 있습니다.",
                disabled_summary="GitHub Dependabot 경고가 설정되지 않았거나 이 저장소에서 사용할 수 없습니다.",
            ),
        ))
        return results
    except ConnectorError as error:
        return [observation("GitHub REST API", "GitHub repository", "/repos/{owner}/{repo}", "inconclusive", str(error))]


def _https_base(url: str, label: str) -> str:
    if not url.startswith("https://"):
        raise ConnectorError(f"{label} API URL은 HTTPS여야 합니다.")
    return url.rstrip("/")


def _s3_location(uri: str) -> tuple[str, str]:
    if not uri.startswith("s3://") or "/" not in uri[5:]:
        raise ConnectorError("Trivy 보고서 위치는 s3://bucket/key 형식이어야 합니다.")
    bucket, key = uri[5:].split("/", 1)
    if not bucket or not key:
        raise ConnectorError("Trivy 보고서 위치는 s3://bucket/key 형식이어야 합니다.")
    return bucket, key


def trivy_eol_scan() -> list[dict[str, str]]:
    """AST-C-06: read the latest Trivy JSON report and judge each artifact's OS support status.

    Trivy is a scanner, not a query API, so CI stores its JSON report in S3 and
    this collector reads that report. Trivy marks an end-of-life OS with
    ``Metadata.OS.EOSL``; it has no per-package EOL flag.
    """

    try:
        (uri,) = _configured("TRIVY_REPORT_S3_URI")
        bucket, key = _s3_location(uri)
        try:
            # The report is GapZer0-owned evidence, not target-account posture
            # data.  Target roles intentionally cannot read the connector's
            # private evidence bucket, so this must use the runtime role.
            client = _direct_aws_client("s3")
            head = client.head_object(Bucket=bucket, Key=key)
            last_modified = head.get("LastModified")
            if not isinstance(last_modified, datetime):
                raise ConnectorError("Trivy 보고서의 수집 시각을 확인할 수 없습니다.")
            report_age = datetime.now(timezone.utc) - last_modified.astimezone(timezone.utc)
            if report_age > TRIVY_REPORT_MAX_AGE:
                raise ConnectorError("Trivy 보고서가 48시간을 초과해 최신 상태를 판정할 수 없습니다.")
            body = client.get_object(Bucket=bucket, Key=key)["Body"].read()
        except (BotoCoreError, ClientError) as error:
            raise _aws_error(error) from error
        try:
            report = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ConnectorError("Trivy 보고서가 올바른 JSON이 아닙니다.") from error
        artifacts = report if isinstance(report, list) else [report]
        results = []
        for artifact in artifacts:
            if not isinstance(artifact, dict):
                continue
            name = str(artifact.get("ArtifactName") or "unknown artifact")
            reference = f"{uri}#{name}"
            os_info = (artifact.get("Metadata") or {}).get("OS") or {}
            if not os_info.get("Family"):
                results.append(observation("Trivy", name, reference, "inconclusive", "운영체제 정보가 없어 지원 종료 여부를 판정하지 못했습니다."))
                continue
            label = f"{os_info['Family']} {os_info.get('Name', '')}".strip()
            if os_info.get("EOSL") is True:
                results.append(observation("Trivy", name, reference, "failed", f"{label}은(는) 지원이 종료된(EOSL) 운영체제입니다."))
            else:
                results.append(observation("Trivy", name, reference, "passed", f"{label}은(는) 지원 중인 운영체제입니다."))
        return results or [observation("Trivy", "Trivy report", uri, "inconclusive", "Trivy 보고서에 검사 대상이 없습니다.")]
    except ConnectorError as error:
        return [observation("Trivy", "Trivy report", "s3:GetObject", "inconclusive", str(error))]


def _paginate(client: Any, operation: str, key: str) -> list[dict[str, Any]]:
    return [item for page in client.get_paginator(operation).paginate() for item in page.get(key, [])]


def _nacl_allowing_rules(entries: list[dict[str, Any]], port: int) -> list[dict[str, Any]]:
    """The first-matching ingress rule per address family, when it allows internet TCP to ``port``.

    AWS evaluates NACL rules in rule-number order.  IPv4 and IPv6 packets are
    matched by separate rules, so each address family is its own first-match
    chain: a ``::/0`` deny before a ``0.0.0.0/0`` allow does not stop IPv4.
    """

    ordered = sorted((item for item in entries if isinstance(item, dict) and not item.get("Egress")), key=lambda item: item.get("RuleNumber", 32767))
    allowing: list[dict[str, Any]] = []
    for field, internet in (("CidrBlock", "0.0.0.0/0"), ("Ipv6CidrBlock", "::/0")):
        for entry in ordered:
            if entry.get(field) != internet:
                continue
            protocol = str(entry.get("Protocol"))
            port_range = entry.get("PortRange") or {}
            if protocol == "-1" or (protocol == "6" and port_range.get("From", 0) <= port <= port_range.get("To", -1)):
                if entry.get("RuleAction") == "allow":
                    allowing.append(entry)
                break
    return allowing


def _nacl_first_match_allows(entries: list[dict[str, Any]], port: int) -> bool:
    """Evaluate ingress NACL rules for internet traffic to one port, as AWS does."""

    return bool(_nacl_allowing_rules(entries, port))


def _nacl_restricted_exposure(entries: list[dict[str, Any]]) -> list[str]:
    """Restricted ports an explicit NACL port rule lets in from the internet.

    All-protocol allows (such as the default NACL) are judged by the approved
    port comparison instead.  The stateless return-traffic rule for ephemeral
    ports (1024-65535) is a normal NACL requirement; whether a service is
    actually reachable on those ports is the security-group observation.
    """

    exposed = []
    for port, name in sorted(RESTRICTED_PUBLIC_PORTS.items()):
        for rule in _nacl_allowing_rules(entries, port):
            port_range = rule.get("PortRange") or {}
            ephemeral = isinstance(port_range.get("From"), int) and port_range["From"] >= 1024 and port_range.get("To") == 65535
            if str(rule.get("Protocol")) == "6" and not ephemeral:
                exposed.append(name)
                break
    return exposed


def _tag_name(resource: dict[str, Any]) -> str | None:
    return next((tag.get("Value") for tag in resource.get("Tags", []) if tag.get("Key") == "Name"), None)


def _aws_network_observations(client: Any) -> list[dict[str, str]]:
    results = []
    for acl in _paginate(client, "describe_network_acls", "NetworkAcls"):
        exposed = [port for port in (22, 3389) if _nacl_first_match_allows(acl.get("Entries", []), port)]
        results.append(observation(
            "AWS EC2 Network ACL",
            acl["NetworkAclId"],
            f"ec2:network-acl/{acl['NetworkAclId']}",
            "failed" if exposed else "passed",
            f"인터넷 전체에서 관리 포트 {', '.join(map(str, exposed))} 인바운드를 허용합니다." if exposed else "인터넷 전체에서 SSH/RDP 인바운드를 허용하지 않습니다.",
        ))
    deliveries = _flow_log_deliveries(client)
    for vpc in _paginate(client, "describe_vpcs", "Vpcs"):
        judgment, reference, summary = _vpc_flow_log_judgment(vpc["VpcId"], deliveries, require_all_traffic=True)
        results.append(observation("AWS VPC Flow Logs", _tag_name(vpc) or vpc["VpcId"], reference, judgment, summary))
    return results


def _netbox_virtual_machines(
    base_url: str,
    token: str,
    *,
    tenant_slug: str,
    context: ssl.SSLContext,
) -> list[dict[str, Any]]:
    """Read only the configured tenant's VM register with verified TLS."""

    headers = _netbox_headers(token)
    query = urlencode({"limit": 1000, "tenant": tenant_slug})
    url: str | None = f"{base_url}/api/virtualization/virtual-machines/?{query}"
    machines: list[dict[str, Any]] = []
    while url:
        page = _json_request(url, headers=headers, context=context)
        if not isinstance(page, dict):
            raise ConnectorError("NetBox VM 목록 응답 형식이 올바르지 않습니다.")
        results = page.get("results")
        if not isinstance(results, list) or any(not isinstance(machine, dict) for machine in results):
            raise ConnectorError("NetBox VM 목록 항목 형식이 올바르지 않습니다.")
        # Preserve the server-side tenant filter in the URL, but apply the
        # boundary locally as well if a server ignores an over-broad filter.
        machines.extend(
            machine
            for machine in results
            if isinstance(machine.get("tenant"), dict)
            and machine["tenant"].get("slug") == tenant_slug
        )
        next_url = page.get("next")
        if next_url is not None and not isinstance(next_url, str):
            raise ConnectorError("NetBox VM 다음 페이지 주소 형식이 올바르지 않습니다.")
        if next_url and not next_url.startswith(base_url + "/"):
            raise ConnectorError("NetBox가 다른 호스트의 다음 페이지 주소를 반환했습니다.")
        url = next_url
    return machines


def _security_group_ids(value: Any) -> frozenset[str] | None:
    """Validate the JSON-array custom-field contract for EC2 security groups."""

    if not isinstance(value, list) or not value:
        return None
    if any(not isinstance(item, str) or not item.startswith("sg-") for item in value):
        return None
    groups = frozenset(value)
    return groups if len(groups) == len(value) else None


def _netbox_asset_scope() -> tuple[str, str]:
    """Return the reviewed AWS tag value and NetBox tenant slug for AST-E-01."""

    aws_scope = _optional_configured("AWS_ASSET_SCOPE")
    tenant_slug = _optional_configured("NETBOX_VM_TENANT_SLUG")
    if not aws_scope or not tenant_slug:
        raise ConnectorError("AST-E-01 자산 범위(AWS_ASSET_SCOPE 및 NETBOX_VM_TENANT_SLUG)가 구성되지 않았습니다.")
    return aws_scope, tenant_slug


def _netbox_vm_record(machine: dict[str, Any]) -> tuple[str, str, frozenset[str]] | None:
    """Return the required VM identity fields, or ``None`` for bad registry data."""

    fields = machine.get("custom_fields")
    if not isinstance(fields, dict):
        return None
    instance_id = fields.get("aws_instance_id")
    vpc_id = fields.get("aws_vpc_id")
    groups = _security_group_ids(fields.get("aws_security_group_ids"))
    if (
        not isinstance(instance_id, str)
        or not instance_id.startswith("i-")
        or not isinstance(vpc_id, str)
        or not vpc_id.startswith("vpc-")
        or groups is None
    ):
        return None
    return instance_id, vpc_id, groups


def _netbox_register_observations(client: Any) -> list[dict[str, str]]:
    """Compare each EC2 instance's VPC and security groups with the NetBox asset register.

    A NetBox virtual machine represents an EC2 instance through the custom
    fields ``aws_instance_id``, ``aws_vpc_id`` and ``aws_security_group_ids``.
    """

    base_url, token = _configured("NETBOX_API_URL", "NETBOX_API_TOKEN")
    base_url = _https_base(base_url, "NetBox")
    aws_scope, tenant_slug = _netbox_asset_scope()
    registered: dict[str, list[tuple[str, frozenset[str]]]] = {}
    results: list[dict[str, str]] = []
    for machine in _netbox_virtual_machines(
        base_url,
        token,
        tenant_slug=tenant_slug,
        context=_netbox_context(),
    ):
        record = _netbox_vm_record(machine)
        reference = f"netbox:virtual-machine/{machine.get('id', 'unknown')}"
        target = str(machine.get("name") or machine.get("display") or "NetBox VM")
        if record is None:
            results.append(observation(
                "AWS EC2 · NetBox",
                target,
                reference,
                "failed",
                "NetBox VM의 필수 AWS custom field 형식이 올바르지 않습니다.",
            ))
            continue
        instance_id, vpc_id, group_ids = record
        registered.setdefault(instance_id, []).append((vpc_id, group_ids))

    duplicates = {instance_id for instance_id, records in registered.items() if len(records) > 1}
    for instance_id in sorted(duplicates):
        results.append(observation(
            "AWS EC2 · NetBox",
            instance_id,
            f"netbox:virtual-machine/aws-instance/{instance_id}",
            "failed",
            "같은 aws_instance_id를 가진 NetBox VM이 둘 이상 있습니다.",
        ))

    running = set()
    paginator = client.get_paginator("describe_instances")
    filters = [{"Name": f"tag:{AWS_ASSET_SCOPE_TAG_KEY}", "Values": [aws_scope]}]
    for page in paginator.paginate(Filters=filters):
        for reservation in page.get("Reservations", []):
            for instance in reservation.get("Instances", []):
                if instance.get("State", {}).get("Name") == "terminated":
                    continue
                instance_id = instance["InstanceId"]
                running.add(instance_id)
                target = _tag_name(instance) or instance_id
                reference = f"ec2:instance/{instance_id}"
                actual_groups = frozenset(
                    group["GroupId"]
                    for interface in instance.get("NetworkInterfaces", [])
                    for group in interface.get("Groups", [])
                    if isinstance(group.get("GroupId"), str)
                )
                if not actual_groups:
                    actual_groups = frozenset(
                        group["GroupId"]
                        for group in instance.get("SecurityGroups", [])
                        if isinstance(group.get("GroupId"), str)
                    )
                actual = f"{instance.get('VpcId', '-')} · {', '.join(sorted(actual_groups)) or '-'}"
                records = registered.get(instance_id)
                if records is None:
                    results.append(observation("AWS EC2 · NetBox", target, reference, "failed", f"자산대장(NetBox)에 등록되지 않은 인스턴스입니다. 실제 구성: {actual}"))
                    continue
                if instance_id in duplicates:
                    continue
                expected_vpc, expected_groups = records[0]
                expected = f"{expected_vpc} · {', '.join(sorted(expected_groups))}"
                matches = expected_vpc == instance.get("VpcId") and expected_groups == actual_groups
                results.append(observation(
                    "AWS EC2 · NetBox",
                    target,
                    reference,
                    "passed" if matches else "failed",
                    f"자산대장과 실제 구성이 일치합니다: {actual}" if matches else f"자산대장 구성({expected})과 실제 구성({actual})이 다릅니다.",
                ))
    for instance_id in sorted(set(registered) - running - duplicates):
        results.append(observation("AWS EC2 · NetBox", instance_id, f"ec2:instance/{instance_id}", "failed", "자산대장에는 있으나 AWS에서 찾을 수 없는 인스턴스입니다."))
    if not results and not running and not registered:
        return [observation("AWS EC2 · NetBox", "Asset scope", "ec2:DescribeInstances", "inconclusive", "승인된 자산 범위에서 대조할 EC2와 NetBox VM을 찾지 못했습니다.")]
    return results


def aws_network_config_check() -> list[dict[str, str]]:
    """AST-E-01: AWS NACL·Flow Logs baseline plus the NetBox asset-register comparison.

    The two parts fail independently, so an unconfigured NetBox still leaves
    the AWS observations visible.
    """

    try:
        client = _aws_client("ec2")
    except ConnectorError as error:
        return [observation("AWS EC2 Network", "AWS account", "ec2:DescribeNetworkAcls", "inconclusive", str(error))]
    try:
        results = _aws_network_observations(client)
    except Exception as error:  # A malformed page must stay a visible non-pass.
        results = [observation("AWS EC2 Network", "AWS account", "ec2:DescribeNetworkAcls", "inconclusive", _aws_error(error).args[0])]
    try:
        results += _netbox_register_observations(client)
    except (BotoCoreError, ClientError) as error:
        results.append(observation("AWS EC2 · NetBox", "Asset register", "ec2:DescribeInstances", "inconclusive", _aws_error(error).args[0]))
    except ConnectorError as error:
        results.append(observation("AWS EC2 · NetBox", "Asset register", "/api/virtualization/virtual-machines/", "inconclusive", str(error)))
    return results


GITHUB_MEMBER_PAGE_SIZE = 100
GITHUB_MEMBER_MAX_PAGES = 10


def _github_organization_logins(owner: str, token: str) -> list[iam_c_01.ProviderAccount]:
    """Read every organization member page; a full last page means incomplete."""

    headers = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}", "X-GitHub-Api-Version": "2026-03-10"}
    accounts: list[iam_c_01.ProviderAccount] = []
    for page in range(1, GITHUB_MEMBER_MAX_PAGES + 1):
        url = f"https://api.github.com/orgs/{quote(owner, safe='')}/members?per_page={GITHUB_MEMBER_PAGE_SIZE}&page={page}"
        members = _json_request(url, headers=headers)
        if not isinstance(members, list) or any(not isinstance(member, dict) or not isinstance(member.get("login"), str) for member in members):
            raise ConnectorError("GitHub 조직 구성원 목록 응답이 올바르지 않습니다.")
        accounts.extend(iam_c_01.ProviderAccount("github", member["login"], True) for member in members)
        if len(members) < GITHUB_MEMBER_PAGE_SIZE:
            return accounts
    raise ConnectorError(f"GitHub 조직 구성원이 {GITHUB_MEMBER_PAGE_SIZE * GITHUB_MEMBER_MAX_PAGES}건을 넘어 전체 대조 범위를 확인하지 못했습니다.")


@dataclass(frozen=True)
class IdentityJoinSources:
    """IAM-C-01 provider reads; a ``str`` value is a display-safe read error."""

    entra: list[iam_c_01.EntraUser] | str
    aws: list[iam_c_01.ProviderAccount] | str
    github: list[iam_c_01.ProviderAccount] | str
    github_target: str


def iam_c_01_sources() -> IdentityJoinSources:
    """Read Entra users, IAM users and GitHub members; each read fails independently."""

    def read(reader: Callable[[], Any]) -> Any:
        try:
            return reader()
        except ConnectorError as error:
            return str(error)

    github_target = "GitHub organization"

    def github() -> list[iam_c_01.ProviderAccount]:
        nonlocal github_target
        owner, _repository, token = _configured("GITHUB_OWNER", "GITHUB_REPOSITORY", "GITHUB_TOKEN")
        github_target = owner
        return _github_organization_logins(owner, token)

    entra = read(_entra_directory_users)
    aws = read(_aws_iam_credential_accounts)
    members = read(github)
    return IdentityJoinSources(entra, aws, members, github_target)


def iam_c_01_policy() -> tuple[str, str]:
    """Return ``(policy_json, error)``: the latest UI-saved version, else the connector secret."""

    try:
        saved = identity_join_store.latest_policy_for_collection()
    except identity_join_store.PolicyStoreUnavailable as error:
        return "", f"계정 대조 정책을 읽지 못했습니다. {error}"
    if saved is not None:
        return saved, ""
    try:
        return _connector_value(iam_c_01.POLICY_KEY), ""
    except ConnectorError as error:
        return "", f"계정 대조 정책을 읽지 못했습니다. {error}"


def iam_c_01_identity_join() -> list[dict[str, str]]:
    """IAM-C-01: join Entra ID, AWS IAM and GitHub accounts under the approved policy.

    Each provider read fails independently and stays inconclusive; accounts
    are judged only against the approved policy (see ``iam_c_01``).
    """

    sources = iam_c_01_sources()
    policy_raw, policy_error = iam_c_01_policy()
    return iam_c_01.evaluate(
        observation,
        policy_raw=policy_raw,
        policy_error=policy_error,
        entra=sources.entra,
        providers={"aws": sources.aws, "github": sources.github},
        today=datetime.now(timezone.utc).date(),
        github_target=sources.github_target,
    )


COLLECTORS: dict[str, tuple[Callable[[], list[dict[str, Any]]], ...]] = {
    "SCF-C-01": (aws_s3_baseline, scf_c_01_prowler_baseline),
    "SCF-C-02": (wazuh_agents, wazuh_scf_c_02_inventory),
    "SNS-C-01": (aws_network_baseline,),
    "IAM-C-01": (iam_c_01_identity_join,),
    "IAM-C-02": (aws_iam_mfa, graph_mfa, graph_conditional_access),
    "IAM-E-01": (graph_identity_binding_accounts,),
    "IAM-E-02": (graph_applications,),
    "IAM-L-01": (wazuh_agents, wazuh_endpoint_collection),
    "APP-E-01": (github_release_gate,),
    "AST-C-06": (trivy_eol_scan,),
    "AST-E-01": (aws_network_config_check,),
    "CON-C-01": (continuity_physical.collect_con_c_01,),
    "CON-C-07": (continuity_physical.collect_con_c_07,),
    "INF-C-01": (information_event.collect_trivy_secret_report, prowler.collect_inf_c_01),
    "INF-E-01": (prowler.collect_inf_e_01,),
    "INF-E-02": (information_event.collect_inf_e_02,),
    "IEM-C-01": (aws_cloudtrail_wazuh_correlation,),
    "IEM-C-04": (aws_iem_c_04_flow_log_insights,),
    "IEM-C-05": (graph_iem_c_05_directory_audit_review,),
    "IEM-C-06": (information_event.collect_wazuh_endpoint_alerts,),
    "IEM-C-07": (aws_cloudtrail_trail_coverage, information_event.collect_event_source_freshness),
    "PHY-C-01": (continuity_physical.collect_phy_c_01,),
    "TVM-C-01": (
        greenbone.collect_completed_report,
        vulnerability_supplier.dependency_track,
        image_vulnerability.collect_tvm_c_01,
        prowler.collect_tvm_c_01,
    ),
    "SUP-C-02": (partial(vulnerability_supplier.collect, "SUP-C-02"),),
    "SUP-C-06": (partial(vulnerability_supplier.collect, "SUP-C-06"),),
    "SUP-E-04": (partial(vulnerability_supplier.collect, "SUP-E-04"),),
}


def collect(control_key: str) -> list[dict[str, Any]]:
    """Return only real provider observations for a mapped Test & Review control."""

    collectors = COLLECTORS.get(control_key, ())
    if not collectors:
        return []
    return [item for collector in collectors for item in collector()]


# Instance-scoped collectors.  COLLECTORS above are keyed by control only and
# therefore apply to every instance that owns the control.  Drive checks may
# either name one instance or use ``all_active_instances``.  The latter is
# expanded only after the GRC database confirms an active Instance Control.


def instance_collector_targets() -> set[tuple[str, str]]:
    """Explicit (control_key, instance_id) Drive collector pairs."""

    targets: set[tuple[str, str]] = set()
    try:
        targets |= google_sheets.document_presence_targets() | google_sheets.configured_targets()
    except google_sheets.SheetsError:
        pass
    try:
        targets |= tvm.configured_targets()
    except google_sheets.SheetsError:
        pass
    return targets


def all_active_instance_collector_controls() -> set[str]:
    """Drive control keys that dynamically apply to active instances only."""

    try:
        return google_sheets.all_active_instance_collector_controls()
    except google_sheets.SheetsError:
        return set()


def has_instance_collector(control_key: str, instance_id: str, targets: set[tuple[str, str]] | None = None) -> bool:
    pairs = instance_collector_targets() if targets is None else targets
    return (control_key, instance_id) in pairs or control_key in all_active_instance_collector_controls()


def collect_for_instance(control_key: str, instance_id: str) -> list[dict[str, Any]]:
    """Return an active instance-scoped Drive observation, if configured."""

    if control_key in tvm.ROLES:
        return tvm.collect(control_key, instance_id)
    try:
        observations: list[dict[str, Any]] = []
        if google_sheets.has_document_presence_target(control_key, instance_id):
            observations.extend(google_sheets.collect_document_presence_for_instance(control_key, instance_id))
        if (
            (control_key, instance_id) in google_sheets.configured_targets()
            or control_key in google_sheets.all_active_instance_ledger_controls()
        ):
            observations.extend(google_sheets.collect_for_instance(control_key, instance_id))
        for check in google_sheets.personnel_iam_lifecycle_checks(control_key, instance_id):
            observations.extend(_personnel_iam_lifecycle_observations(check))
        return observations
    except google_sheets.SheetsError:
        return []


def instance_collection_mode(control_key: str, instance_id: str) -> str | None:
    """Collection mode for the active instance-scoped Drive control, if any."""

    try:
        if (control_key, instance_id) in tvm.configured_targets():
            return "automated_collection"
        return google_sheets.instance_collection_mode(control_key, instance_id)
    except google_sheets.SheetsError:
        return None
