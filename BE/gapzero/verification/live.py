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
import json
import os
import ssl
import zipfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import partial
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from gapzero.verification.connectors import continuity_physical, google_sheets, information_event, vulnerability_supplier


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
    """

    source: str
    reference: str


@dataclass(frozen=True)
class ControlProfile:
    """Published, item-level Test & Review settings from the verification plan."""

    method: str
    sample: str
    pass_criteria: str
    required_sources: tuple[RequiredSource, ...]


# The published Notion plan is the source for these item-level contracts.  Do
# not infer a control's source from its domain: each control can have a
# different collection path and cadence.
CONTROL_PROFILES: dict[str, ControlProfile] = {
    "IAM-C-01": ControlProfile(
        method="Frappe HR·Entra ID·AWS IAM·GitHub 계정 일일 대조",
        sample="재직·이동·퇴직 원장과 연결된 계정 전체",
        pass_criteria="모든 사람 계정이 직원 ID로 연결되고, 퇴직 계정은 SLA 안에 비활성화되며 서비스 계정에는 소유자와 최근 검토일이 있어야 합니다.",
        required_sources=(
            RequiredSource("Frappe HR", "/api/resource/Employee"),
            RequiredSource("Microsoft Graph Users", "/users?$select=id,userPrincipalName,employeeId,accountEnabled"),
            RequiredSource("AWS IAM Credential Report", "iam:GetCredentialReport"),
            RequiredSource("GitHub Organization Members", "/orgs/{owner}/members"),
        ),
    ),
    "IAM-C-02": ControlProfile(
        method="AWS IAM·Microsoft Graph MFA 및 Conditional Access 자동 대조",
        sample="특권·원격접속 계정 전체",
        pass_criteria="모든 특권·원격접속 계정에 MFA가 등록되고, 전역 MFA Conditional Access 정책이 활성화되어야 합니다.",
        required_sources=(
            RequiredSource("AWS IAM Credential Report", "iam:GetCredentialReport"),
            RequiredSource("Microsoft Graph", "/reports/authenticationMethods/userRegistrationDetails"),
            RequiredSource("Microsoft Graph", "/identity/conditionalAccess/policies"),
        ),
    ),
    "IAM-E-01": ControlProfile(
        method="Frappe HR·Entra ID 직원 식별자 일일 대조",
        sample="재직자 원장과 Entra 사용자 전체",
        pass_criteria="재직자 직원 ID와 Entra Object ID·UPN이 일대일로 연결되고, 중복·미결합·미승인 예외가 없어야 합니다.",
        required_sources=(
            RequiredSource("Frappe HR", "/api/resource/Employee"),
            RequiredSource("Microsoft Graph Users", "/users?$select=id,userPrincipalName,employeeId,accountEnabled"),
        ),
    ),
    "IAM-E-02": ControlProfile(
        method="Microsoft Graph 애플리케이션 자격증명 점검",
        sample="Entra 애플리케이션 전체",
        pass_criteria="모든 Redirect URI가 HTTPS이고 Secret·Certificate가 유효기간 안이어야 합니다.",
        required_sources=(RequiredSource("Microsoft Graph Applications", "/applications"),),
    ),
    "IAM-L-01": ControlProfile(
        method="Wazuh Agent·FIM·패키지 수집 상태 대조",
        sample="관리 범위 단말 전체",
        pass_criteria="모든 대상 단말의 Wazuh Agent가 활성이고 최근 FIM 검사와 패키지 수집이 성공해야 합니다.",
        required_sources=(
            RequiredSource("Wazuh Agents", "/agents"),
            RequiredSource("Wazuh Syscheck", "/syscheck/{agent_id}/last_scan"),
            RequiredSource("Wazuh Syscollector", "/syscollector/{agent_id}/packages"),
        ),
    ),
    "SCF-C-01": ControlProfile(
        method="Prowler 기준선과 AWS S3 구성 대조",
        sample="클라우드 구성 전체",
        pass_criteria="Prowler 기준선에 High·Critical 구성 위반이 없고, S3 공개 접근 차단 및 기본 암호화가 적용되어야 합니다.",
        required_sources=(
            RequiredSource("Prowler OSS", "evidence:prowler-import"),
            RequiredSource("AWS S3 API", "s3:ListBuckets"),
        ),
    ),
    "SCF-C-02": ControlProfile(
        method="Wazuh 패키지·파일 무결성 대조",
        sample="관리 단말 전체",
        pass_criteria="설치 패키지와 FIM 변경이 승인된 허용 목록과 일치해야 합니다.",
        required_sources=(
            RequiredSource("Wazuh Syscollector", "/syscollector/{agent_id}/packages"),
            RequiredSource("Wazuh Syscheck", "/syscheck/{agent_id}/last_scan"),
        ),
    ),
    "SNS-C-01": ControlProfile(
        method="AWS·Azure 네트워크 규칙과 승인 기준선 대조",
        sample="네트워크 보안그룹·NACL·경로·NSG 전체",
        pass_criteria="외부 공개 SSH/RDP·DB 관리 포트와 기준선 밖 인바운드 규칙이 없어야 합니다.",
        required_sources=(
            RequiredSource("AWS EC2 Security Groups", "ec2:DescribeSecurityGroups"),
            RequiredSource("CloudWatch Logs Insights", "logs:StartQuery"),
            RequiredSource("Azure Network Security Groups", "azure:network-nsg"),
        ),
    ),
    "APP-E-01": ControlProfile(
        method="GitHub 보안 게이트·CI 보안 산출물 대조",
        sample="기본 브랜치와 현재 열린 같은 저장소 PR head 브랜치 전체",
        pass_criteria="브랜치 보호와 필수 검사가 설정되고, 보안 검사·SBOM 결과가 있으며 미해결 Critical 경보가 없어야 합니다.",
        required_sources=(
            RequiredSource("GitHub REST API", "/repos/{owner}/{repo}"),
            RequiredSource("GitHub Pull Requests", "/repos/{owner}/{repo}/pulls?state=open"),
            RequiredSource("GitHub Actions", "/repos/{owner}/{repo}/actions/runs"),
            RequiredSource("CI security artifacts", "github-actions:app-e-01-evidence"),
        ),
    ),
    "AST-C-06": ControlProfile(
        method="Trivy 보고서 EOL 대조 + 수명주기·패치 기록 수동 검토",
        sample="Trivy 검사 대상 아티팩트 전체",
        pass_criteria="지원 종료(EOSL) 운영체제가 없거나, 모든 EOL 항목에 보완조치 기록이 있어야 합니다.",
        required_sources=(
            RequiredSource("Trivy", "s3:GetObject"),
        ),
    ),
    "AST-E-01": ControlProfile(
        method="AWS 네트워크 구성·NetBox 자산대장 대조 + 승인된 구성도 수동 검토",
        sample="승인된 AWS 자산 범위의 NACL·VPC·EC2 인스턴스 전체",
        pass_criteria="자산대장 등록 구성과 실제 구성이 일치하고, NACL이 인터넷 전체의 SSH/RDP를 허용하지 않으며 VPC Flow Logs가 활성이어야 합니다.",
        required_sources=(
            RequiredSource("AWS EC2 Network ACL", "ec2:DescribeNetworkAcls"),
            RequiredSource("AWS VPC Flow Logs", "ec2:DescribeFlowLogs"),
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
        method="Google Sheets 인사·권한 관리대장 규칙 판정",
        sample="해당 인스턴스에 연결된 인사 lifecycle 관리대장 행 전체",
        pass_criteria="승인된 sheet_rules의 계정·권한 회수 조건에 위반 행이 없어야 합니다.",
        required_sources=(
            RequiredSource("Google Sheets", "sheet_rules"),
        ),
    ),
    "HRS-C-02": ControlProfile(
        method="Google Sheets 교육 운영대장 규칙 판정",
        sample="해당 인스턴스에 연결된 교육 이수 관리대장 행 전체",
        pass_criteria="승인된 sheet_rules의 필수 보안교육 이수 조건에 위반 행이 없어야 합니다.",
        required_sources=(
            RequiredSource("Google Sheets", "sheet_rules"),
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
        method="Trivy secret report 읽기 + 허용된 Prowler 불변 증적 import",
        sample="배포 대상 코드·이미지의 최신 Trivy secret report와 연결된 Prowler 증적",
        pass_criteria="Trivy secret finding이 없고, 허용된 Prowler check의 실패 finding이 없거나 승인된 후속조치가 연결되어야 합니다.",
        required_sources=(
            RequiredSource("Trivy secret scan", "TRIVY_SECRET_REPORT_URL 또는 TRIVY_SECRET_REPORT_S3_URI"),
            RequiredSource("Prowler OSS", "evidence:prowler-import"),
        ),
    ),
    "INF-E-01": ControlProfile(
        method="허용된 Prowler check의 불변 증적 import",
        sample="이 통제에 연결된 최신 Prowler JSON 또는 OCSF Evidence Version",
        pass_criteria="허용된 Prowler check 결과가 불변 Evidence Version에서 materialize되고 실패 finding이 없거나 승인된 후속조치가 연결되어야 합니다.",
        required_sources=(RequiredSource("Prowler OSS", "evidence:prowler-import"),),
    ),
    "IEM-C-01": ControlProfile(
        method="Microsoft Graph sign-in과 Wazuh alert의 제한된 시간창 상관 분석",
        sample="최근 24시간의 Entra sign-in 및 Wazuh event",
        pass_criteria="두 수집원이 모두 읽히고 동일 식별자의 미승인 상관 event가 없어야 합니다.",
        required_sources=(
            RequiredSource("Microsoft Graph", "/auditLogs/signIns"),
            RequiredSource("Wazuh", "/security/events"),
        ),
    ),
    "IEM-C-05": ControlProfile(
        method="Microsoft Graph sign-in·directory activity 읽기",
        sample="최근 24시간의 Entra sign-in 기록",
        pass_criteria="범위가 완전히 읽히고 정의된 검토 기준에 따라 기록이 분석되어야 합니다.",
        required_sources=(RequiredSource("Microsoft Graph", "/auditLogs/signIns"),),
    ),
    "IEM-C-06": ControlProfile(
        method="Wazuh endpoint alert 읽기",
        sample="최근 24시간의 Wazuh endpoint alert",
        pass_criteria="고위험 endpoint alert가 없거나 모두 기록된 대응·예외와 연결되어야 합니다.",
        required_sources=(RequiredSource("Wazuh", "/security/events"),),
    ),
    "IEM-C-07": ControlProfile(
        method="Microsoft Graph·Wazuh event source 최신성 확인",
        sample="같은 제한된 시간창의 두 event source",
        pass_criteria="두 source 모두 읽히고 조직이 정한 최신성 기준을 충족해야 합니다.",
        required_sources=(
            RequiredSource("Microsoft Graph", "/auditLogs/signIns"),
            RequiredSource("Wazuh", "/security/events"),
        ),
    ),
    "PHY-C-01": ControlProfile(
        method="NetBox 물리 도어 binding과 ThingsBoard 시뮬레이터 telemetry·alarm 대조 + 현장 증적 검토",
        sample="PHYSICAL_DOOR_BINDINGS_JSON에 등록된 도어 전체",
        pass_criteria="각 도어의 NetBox 위치·도어·ThingsBoard binding이 일치하고, 시뮬레이터가 최신 안전 상태이며 활성 alarm이 없어야 합니다.",
        required_sources=(
            RequiredSource("NetBox", "/api/dcim/devices/{id}/"),
            RequiredSource("ThingsBoard simulator", "/api/plugins/telemetry/DEVICE/{id}/values/timeseries"),
        ),
    ),
    "TVM-C-01": ControlProfile(
        method="Greenbone 완료 report·Dependency-Track 읽기 + 허용된 Prowler 불변 증적 import",
        sample="구성된 Greenbone completed report와 Dependency-Track project",
        pass_criteria="High·Critical 취약점이 없거나 모두 승인된 처리·재시험과 연결되어야 합니다.",
        required_sources=(
            RequiredSource("Greenbone", "GREENBONE_COMPLETED_REPORT_URL"),
            RequiredSource("Dependency-Track", "/api/v1/finding/project/{uuid}"),
            RequiredSource("Prowler OSS", "evidence:prowler-import"),
        ),
    ),
    "SUP-C-02": ControlProfile(
        method="Dependency-Track 구성요소·취약점 현황 읽기 + 공급망 검토 증적",
        sample="구성된 Dependency-Track project",
        pass_criteria="고위험 공급망 finding이 없거나 소유자·조치기한·승인된 예외가 있어야 합니다.",
        required_sources=(RequiredSource("Dependency-Track", "/api/v1/finding/project/{uuid}"),),
    ),
    "SUP-C-06": ControlProfile(
        method="OpenSSF Scorecard와 필수 OpenSourceMalware package 조회",
        sample="SCORECARD_REPOSITORIES allowlist와 Dependency-Track의 제한된 package inventory",
        pass_criteria="Scorecard 결과를 검토하고 OpenSourceMalware가 명시적 malicious match를 반환하지 않아야 합니다.",
        required_sources=(
            RequiredSource("OpenSSF Scorecard", "api.securityscorecards.dev/projects/github.com/{owner}/{repo}"),
            RequiredSource("OpenSourceMalware", "api.opensourcemalware.com/functions/v1/check-malicious"),
        ),
    ),
    "SUP-E-04": ControlProfile(
        method="Dependency-Track·OpenSSF Scorecard·필수 OpenSourceMalware 공급망 검토",
        sample="구성된 Dependency-Track project와 SCORECARD_REPOSITORIES allowlist",
        pass_criteria="고위험 Dependency-Track finding과 명시적 OpenSourceMalware malicious match가 없고 Scorecard 결과를 검토해야 합니다.",
        required_sources=(
            RequiredSource("Dependency-Track", "/api/v1/finding/project/{uuid}"),
            RequiredSource("OpenSSF Scorecard", "api.securityscorecards.dev/projects/github.com/{owner}/{repo}"),
            RequiredSource("OpenSourceMalware", "api.opensourcemalware.com/functions/v1/check-malicious"),
        ),
    ),
}


def control_profile(control_key: str) -> ControlProfile | None:
    """Return the published profile when this control belongs to the live scope."""

    return CONTROL_PROFILES.get(control_key)


class ConnectorError(Exception):
    """A safe connector error that can be shown as an inconclusive result."""


class ConnectorHTTPError(ConnectorError):
    """A provider HTTP error whose status may have a documented meaning."""

    def __init__(self, status_code: int):
        self.status_code = status_code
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
        secret_values = _connector_secret_values()
        values = tuple(value or str(secret_values.get(name, "")).strip() for name, value in zip(names, values, strict=True))
    if not all(values):
        raise ConnectorError("연동 자격증명이 아직 구성되지 않았습니다.")
    return values


def _connector_secret_values() -> dict[str, Any]:
    """Load external-connector configuration with the runtime's own role.

    The target-account role is deliberately not used here: it can read only
    infrastructure posture, never GapZer0's connector secret.  Keeping this
    lookup separate also prevents recursive role-assumption while resolving
    the target role's ARN.
    """

    secret_id = os.environ.get("SECURITY_CONNECTOR_SECRET_ID", "").strip()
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
    configured = _connector_secret_values().get(name, "")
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


def _direct_aws_client(service: str):
    region = os.environ.get("AWS_REGION", "").strip()
    if not region:
        raise ConnectorError("AWS_REGION이 구성되지 않았습니다.")
    return boto3.client(service, region_name=region, config=AWS_CONFIG)


def _aws_client(service: str):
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
        return _direct_aws_client(service)
    if not role_arn.startswith("arn:") or ":role/" not in role_arn:
        raise ConnectorError("AWS 대상 읽기 Role ARN 형식이 올바르지 않습니다.")
    assume_args: dict[str, str] = {"RoleArn": role_arn, "RoleSessionName": "gapzero-live-read"}
    if external_id:
        assume_args["ExternalId"] = external_id
    try:
        credentials = _direct_aws_client("sts").assume_role(**assume_args)["Credentials"]
        return boto3.client(
            service,
            region_name=os.environ["AWS_REGION"].strip(),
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


def aws_s3_baseline() -> list[dict[str, str]]:
    try:
        client = _aws_client("s3")
        buckets = client.list_buckets().get("Buckets", [])
        results: list[dict[str, str]] = []
        for bucket in buckets:
            name = bucket["Name"]
            try:
                block = client.get_public_access_block(Bucket=name)["PublicAccessBlockConfiguration"]
                encrypted = True
                try:
                    client.get_bucket_encryption(Bucket=name)
                except ClientError as error:
                    if error.response.get("Error", {}).get("Code") != "ServerSideEncryptionConfigurationNotFoundError":
                        raise
                    encrypted = False
                blocked = all(
                    block.get(field, False)
                    for field in ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets")
                )
                result = "passed" if blocked and encrypted else "failed"
                detail = "공개 접근 차단과 기본 암호화가 적용되었습니다." if result == "passed" else "공개 접근 차단 또는 기본 암호화가 누락되었습니다."
                results.append(observation("AWS S3 API", name, f"s3://{name}", result, detail))
            except ClientError as error:
                results.append(observation("AWS S3 API", name, f"s3://{name}", "inconclusive", _aws_error(error).args[0]))
        return results or [observation("AWS S3 API", "AWS account", "s3:ListBuckets", "passed", "검사 대상 S3 버킷이 없습니다.")]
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
                if policy is None:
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
                if policy is None:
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


def _flow_log_observations(client: Any, baseline: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    try:
        active_vpc_logs: dict[str, set[str]] = {}
        paginator = client.get_paginator("describe_flow_logs")
        for page in paginator.paginate():
            for flow_log in page.get("FlowLogs", []):
                resource_id = flow_log.get("ResourceId")
                if flow_log.get("FlowLogStatus") == "ACTIVE" and isinstance(resource_id, str) and resource_id.startswith("vpc-"):
                    active_vpc_logs.setdefault(resource_id, set()).add(str(flow_log.get("TrafficType", "")))
        results = []
        for vpc_id, policy in baseline.items():
            if not policy["require_vpc_flow_logs"]:
                results.append(observation("AWS VPC Flow Logs", "VPC Flow Log", "ec2:DescribeFlowLogs", "passed", "이 VPC의 Flow Log 요구사항은 NetBox 기준선에서 명시적으로 면제되었습니다."))
            elif "ALL" in active_vpc_logs.get(vpc_id, set()):
                results.append(observation("AWS VPC Flow Logs", "VPC Flow Log", "ec2:DescribeFlowLogs", "passed", "NetBox 기준선이 요구하는 VPC 범위의 ALL Traffic Flow Log가 ACTIVE 상태입니다."))
            else:
                results.append(observation("AWS VPC Flow Logs", "VPC Flow Log", "ec2:DescribeFlowLogs", "failed", "NetBox 기준선이 요구하는 VPC 범위의 ACTIVE ALL Traffic Flow Log를 찾지 못했습니다."))
        return results
    except Exception as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return [observation("AWS VPC Flow Logs", "AWS account", "ec2:DescribeFlowLogs", "inconclusive", str(safe))]


def _flow_log_observation(client: Any) -> dict[str, str]:
    """Report a count without treating account-wide presence as compliance."""

    try:
        active = 0
        paginator = client.get_paginator("describe_flow_logs")
        for page in paginator.paginate():
            active += sum(1 for flow_log in page.get("FlowLogs", []) if flow_log.get("FlowLogStatus") == "ACTIVE")
        return observation(
            "AWS VPC Flow Logs",
            "AWS account",
            "ec2:DescribeFlowLogs",
            "inconclusive",
            f"활성 VPC Flow Logs {active}건을 읽었습니다. Flow Log 요구 VPC는 NetBox 승인 기준선으로 확정해야 합니다.",
        )
    except Exception as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return observation("AWS VPC Flow Logs", "AWS account", "ec2:DescribeFlowLogs", "inconclusive", str(safe))


def aws_iam_mfa() -> list[dict[str, str]]:
    try:
        client = _aws_client("iam")
        state = client.generate_credential_report().get("State")
        if state != "COMPLETE":
            return [observation("AWS IAM Credential Report", "AWS account", "iam:GenerateCredentialReport", "inconclusive", "IAM 자격증명 보고서 생성이 아직 완료되지 않았습니다. 잠시 후 다시 조회하세요.")]
        content = client.get_credential_report()["Content"].decode("utf-8")
        rows = list(csv.DictReader(io.StringIO(content)))
        results = []
        for row in rows:
            if row.get("password_enabled") != "true":
                continue
            passed = row.get("mfa_active") == "true"
            results.append(observation(
                "AWS IAM Credential Report",
                row.get("user", "unknown"),
                "iam:GetCredentialReport",
                "passed" if passed else "failed",
                "MFA가 활성화되었습니다." if passed else "콘솔 접근 가능한 IAM 사용자에 MFA가 없습니다.",
            ))
        return results or [observation("AWS IAM Credential Report", "AWS account", "iam:GetCredentialReport", "passed", "콘솔 접근 가능한 IAM 사용자가 없습니다.")]
    except Exception as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return [observation("AWS IAM Credential Report", "AWS account", "iam:GetCredentialReport", "inconclusive", str(safe))]


def aws_iam_identity_inventory() -> list[dict[str, str]]:
    """Read the IAM identity inventory without pretending it proves HR linkage.

    IAM-C-01 needs to join HR, Entra, AWS and GitHub identities.  The
    Credential Report provides one of those actual source sets, but an IAM
    username alone is not evidence that a person is linked to an employee
    record.  Therefore a successful source read is deliberately
    ``inconclusive`` until a cross-source evaluator is configured.
    """

    try:
        client = _aws_client("iam")
        state = client.generate_credential_report().get("State")
        if state != "COMPLETE":
            return [observation(
                "AWS IAM Credential Report",
                "AWS account",
                "iam:GenerateCredentialReport",
                "inconclusive",
                "IAM 자격증명 보고서 생성이 아직 완료되지 않았습니다. 잠시 후 다시 조회하세요.",
            )]
        content = client.get_credential_report()["Content"].decode("utf-8")
        identities = list(csv.DictReader(io.StringIO(content)))
        return [observation(
            "AWS IAM Credential Report",
            "AWS account",
            "iam:GetCredentialReport",
            "inconclusive",
            f"IAM 자격증명 보고서에서 ID {len(identities)}건을 읽었습니다. 직원 ID·서비스 계정 소유자 대조 규칙이 구성되어야 IAM-C-01을 판정할 수 있습니다.",
        )]
    except Exception as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return [observation("AWS IAM Credential Report", "AWS account", "iam:GetCredentialReport", "inconclusive", str(safe))]


def _json_request(url: str, *, headers: dict[str, str] | None = None, data: bytes | None = None, context: ssl.SSLContext | None = None) -> Any:
    request = Request(url, headers=headers or {}, data=data, method="POST" if data is not None else "GET")
    try:
        with urlopen(request, timeout=15, context=context) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise ConnectorHTTPError(error.code) from error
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
    bundle = os.environ.get("WAZUH_CA_BUNDLE", "").strip()
    return ssl.create_default_context(cafile=bundle or None)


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
    agents = data.get("data", {}).get("affected_items") if isinstance(data, dict) else None
    if not isinstance(agents, list) or any(not isinstance(agent, dict) for agent in agents):
        raise ConnectorError("Wazuh API가 agent 목록 응답을 반환하지 않았습니다.")
    return base_url, headers, context, agents


def wazuh_agents() -> list[dict[str, str]]:
    try:
        _, _, _, agents = _wazuh_agents()
        return [observation(
            "Wazuh API",
            str(agent.get("name") or agent.get("id") or "unknown"),
            f"wazuh:agent/{agent.get('id', 'unknown')}",
            "passed" if agent.get("status") == "active" else "failed",
            "Wazuh agent가 활성 상태입니다." if agent.get("status") == "active" else "Wazuh agent가 활성 상태가 아닙니다.",
        ) for agent in agents] or [observation("Wazuh API", "Wazuh manager", "/agents", "inconclusive", "조회된 Wazuh agent가 없습니다.")]
    except ConnectorError as error:
        return [observation("Wazuh API", "Wazuh manager", "/agents", "inconclusive", str(error))]


def wazuh_endpoint_collection() -> list[dict[str, str]]:
    """Read the package and FIM endpoints named by the published plan.

    A successful endpoint response does not establish that every package and
    file change is approved; that needs the workspace allowlist.  We retain
    the collection signal as inconclusive rather than declaring a pass.
    """

    try:
        base_url, headers, context, agents = _wazuh_agents()
        active_agents = [agent for agent in agents if agent.get("status") == "active" and isinstance(agent.get("id"), str)]
        if not active_agents:
            return [observation("Wazuh API", "Wazuh manager", "/agents", "inconclusive", "패키지·FIM 수집을 확인할 활성 Wazuh agent가 없습니다.")]
        results: list[dict[str, str]] = []
        for agent in active_agents:
            agent_id = agent["id"]
            target = str(agent.get("name") or agent_id)
            for source, path, description in (
                ("Wazuh Syscollector", f"/syscollector/{quote(agent_id)}/packages?limit=1", "패키지 수집 endpoint 응답을 읽었습니다. 승인된 패키지 허용 목록을 구성해야 최종 판정할 수 있습니다."),
                ("Wazuh Syscheck", f"/syscheck/{quote(agent_id)}/last_scan", "최근 파일 무결성 검사 endpoint 응답을 읽었습니다. 승인된 변경 기준을 구성해야 최종 판정할 수 있습니다."),
            ):
                try:
                    payload = _json_request(base_url + path, headers=headers, context=context)
                    if not isinstance(payload, dict):
                        raise ConnectorError("Wazuh API가 수집 endpoint 응답을 반환하지 않았습니다.")
                    results.append(observation(source, target, path, "inconclusive", description))
                except ConnectorError as error:
                    results.append(observation(source, target, path, "inconclusive", str(error)))
        return results
    except ConnectorError as error:
        return [observation("Wazuh API", "Wazuh manager", "/agents", "inconclusive", str(error))]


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


def graph_directory_users() -> list[dict[str, str]]:
    """Read the Entra fields needed for employee identity linkage.

    The Graph directory cannot by itself prove HR-to-account linkage.  Keep
    the source read visible, but require the Frappe HR join before a control
    verdict is recorded as passed or failed.
    """

    reference = "/users?$select=id,userPrincipalName,employeeId,accountEnabled"
    try:
        token, endpoint = _graph_token()
        users = _graph_items(endpoint + reference + "&$top=100", token)
        with_employee_id = sum(bool(user.get("employeeId")) for user in users)
        return [observation(
            "Microsoft Graph Users",
            "Entra tenant",
            reference,
            "inconclusive",
            f"Entra 사용자 {len(users)}건 중 직원 ID가 있는 계정은 {with_employee_id}건입니다. Frappe HR 원장과의 일대일 대조 규칙이 구성되어야 최종 판정할 수 있습니다.",
        )]
    except ConnectorError as error:
        return [observation("Microsoft Graph Users", "Entra tenant", reference, "inconclusive", str(error))]


def graph_mfa() -> list[dict[str, str]]:
    try:
        token, endpoint = _graph_token()
        users = _graph_items(
            endpoint + "/reports/authenticationMethods/userRegistrationDetails?$select=userPrincipalName,isMfaRegistered,isAdmin&$top=100",
            token,
        )
        results = []
        for user in users:
            if not user.get("isAdmin"):
                continue
            passed = user.get("isMfaRegistered") is True
            results.append(observation("Microsoft Graph", user.get("userPrincipalName", "unknown"), "/reports/authenticationMethods/userRegistrationDetails", "passed" if passed else "failed", "관리자 MFA가 등록되었습니다." if passed else "관리자 MFA가 등록되지 않았습니다."))
        return results or [observation("Microsoft Graph", "Entra tenant", "/reports/authenticationMethods/userRegistrationDetails", "inconclusive", "조회된 관리자 MFA 등록 정보가 없습니다.")]
    except ConnectorError as error:
        return [observation("Microsoft Graph", "Entra tenant", "/reports/authenticationMethods/userRegistrationDetails", "inconclusive", str(error))]


def graph_applications() -> list[dict[str, str]]:
    try:
        token, endpoint = _graph_token()
        applications = _graph_items(endpoint + "/applications?$select=id,displayName,web,passwordCredentials,keyCredentials&$top=100", token)
        current = datetime.now(timezone.utc)
        results = []
        for app in applications:
            redirect_uris = app.get("web", {}).get("redirectUris", [])
            credentials = [*app.get("passwordCredentials", []), *app.get("keyCredentials", [])]
            expired = any(datetime.fromisoformat(item["endDateTime"].replace("Z", "+00:00")) <= current for item in credentials if item.get("endDateTime"))
            unsafe_uri = any(uri.lower().startswith("http://") for uri in redirect_uris)
            passed = not unsafe_uri and not expired
            summary = "HTTPS redirect URI와 유효한 애플리케이션 자격증명이 확인되었습니다." if passed else "HTTP redirect URI 또는 만료된 애플리케이션 자격증명이 있습니다."
            results.append(observation("Microsoft Graph", app.get("displayName", app.get("id", "unknown")), f"/applications/{app.get('id', 'unknown')}", "passed" if passed else "failed", summary))
        return results or [observation("Microsoft Graph", "Entra tenant", "/applications", "passed", "검사할 Entra 애플리케이션이 없습니다.")]
    except (ConnectorError, ValueError) as error:
        return [observation("Microsoft Graph", "Entra tenant", "/applications", "inconclusive", str(error))]


def _conditional_access_covers_all_users(policy: dict[str, Any]) -> bool:
    """Accept only a single enabled MFA policy whose scope is demonstrably global."""

    if policy.get("state") != "enabled":
        return False
    controls = policy.get("grantControls")
    built_in = controls.get("builtInControls", []) if isinstance(controls, dict) else []
    if "mfa" not in built_in:
        return False
    conditions = policy.get("conditions")
    users = conditions.get("users") if isinstance(conditions, dict) else None
    applications = conditions.get("applications") if isinstance(conditions, dict) else None
    included_users = users.get("includeUsers", []) if isinstance(users, dict) else []
    excluded_users = users.get("excludeUsers", []) if isinstance(users, dict) else []
    included_apps = applications.get("includeApplications", []) if isinstance(applications, dict) else []
    return included_users == ["All"] and not excluded_users and included_apps == ["All"]


def graph_conditional_access() -> list[dict[str, str]]:
    """Check whether an enabled all-user/all-app Conditional Access MFA policy exists."""

    reference = "/identity/conditionalAccess/policies"
    try:
        token, endpoint = _graph_token()
        policies = _graph_items(
            endpoint + "/identity/conditionalAccess/policies?$select=id,displayName,state,conditions,grantControls&$top=100",
            token,
        )
        if any(_conditional_access_covers_all_users(policy) for policy in policies):
            return [observation("Microsoft Graph", "Entra tenant", reference, "passed", "모든 사용자·애플리케이션에 적용되는 활성 MFA Conditional Access 정책이 있습니다.")]
        return [observation("Microsoft Graph", "Entra tenant", reference, "inconclusive", "전역 MFA Conditional Access 적용 범위를 확인하지 못했습니다.")]
    except ConnectorError as error:
        return [observation("Microsoft Graph", "Entra tenant", reference, "inconclusive", str(error))]


def frappe_hr_employees() -> list[dict[str, str]]:
    """Read the Frappe HR employee registry used by IAM identity controls."""

    fields = ["name", "employee_name", "status", "user_id"]
    reference = "/api/resource/Employee?fields=name,employee_name,status,user_id"
    try:
        base_url, token = _configured("FRAPPE_HR_API_URL", "FRAPPE_HR_API_TOKEN")
        if not base_url.startswith("https://"):
            raise ConnectorError("Frappe HR API URL은 HTTPS여야 합니다.")
        url = f"{base_url.rstrip('/')}/api/resource/Employee?fields={quote(json.dumps(fields))}&limit_page_length=500"
        response = _json_request(url, headers={"Accept": "application/json", "Authorization": f"token {token}"})
        employees = response.get("data") if isinstance(response, dict) else None
        if not isinstance(employees, list) or any(not isinstance(employee, dict) for employee in employees):
            raise ConnectorError("Frappe HR가 직원 원장 목록 응답을 반환하지 않았습니다.")
        active = sum(employee.get("status") == "Active" for employee in employees)
        return [observation(
            "Frappe HR",
            "HR employee registry",
            reference,
            "inconclusive",
            f"Frappe HR 직원 원장 {len(employees)}건(Active {active}건)을 읽었습니다. Entra·AWS·GitHub 계정과의 직원 ID 대조 규칙이 구성되어야 최종 판정할 수 있습니다.",
        )]
    except ConnectorError as error:
        return [observation("Frappe HR", "HR employee registry", reference, "inconclusive", str(error))]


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
    return len(report["results"])


def _valid_sbom(report: Any) -> bool:
    if not isinstance(report, dict):
        return False
    if isinstance(report.get("spdxVersion"), str) and report["spdxVersion"].startswith("SPDX-"):
        return isinstance(report.get("packages"), list)
    return report.get("bomFormat") == "CycloneDX" and isinstance(report.get("components"), list)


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
        passed = latest.get("conclusion") == "success"
        results = [observation(
            "GitHub Actions",
            target,
            str(latest.get("html_url") or f"{base}/actions/runs/{latest['id']}"),
            "passed" if passed else "failed",
            "대상 브랜치 커밋의 워크플로가 성공했습니다." if passed else f"대상 브랜치 커밋의 워크플로 상태: {latest.get('conclusion') or 'unknown'}",
            **context,
        )]
    results.extend(_ci_security_artifact_observations(
        base=base, headers=headers, target=target, branch=branch, run=latest, commit_sha=commit_sha,
    ))
    return results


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
        try:
            protection = _json_request(f"{base}/branches/{quote(branch, safe='')}/protection", headers=headers)
        except ConnectorHTTPError as error:
            if error.status_code != 404:
                protection_observation = observation(
                    "GitHub REST API", f"{owner}/{repository}:{branch}", f"{base}/branches/{quote(branch, safe='')}/protection",
                    "inconclusive", "기본 브랜치 보호 상태를 조회하지 못했습니다.", branch=branch,
                )
            else:
                protection_observation = observation(
                    "GitHub REST API", f"{owner}/{repository}:{branch}", f"{base}/branches/{quote(branch, safe='')}/protection",
                    "failed", "기본 브랜치 보호가 설정되지 않았습니다.", branch=branch,
                )
        except ConnectorError:
            protection_observation = observation(
                "GitHub REST API", f"{owner}/{repository}:{branch}", f"{base}/branches/{quote(branch, safe='')}/protection",
                "inconclusive", "기본 브랜치 보호 상태를 조회하지 못했습니다.", branch=branch,
            )
        else:
            protected = bool(protection.get("required_status_checks") or protection.get("required_pull_request_reviews"))
            protection_observation = observation(
                "GitHub REST API", f"{owner}/{repository}:{branch}", f"{base}/branches/{quote(branch, safe='')}/protection",
                "passed" if protected else "failed",
                "기본 브랜치 보호가 적용되어 있습니다." if protected else "기본 브랜치 보호가 설정되지 않았습니다.",
                branch=branch,
            )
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
            client = _aws_client("s3")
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


def _nacl_first_match_allows(entries: list[dict[str, Any]], port: int) -> bool:
    """Evaluate ingress NACL rules in rule-number order, as AWS does, for internet traffic to one port."""

    for entry in sorted((item for item in entries if not item.get("Egress")), key=lambda item: item.get("RuleNumber", 32767)):
        if entry.get("CidrBlock") != "0.0.0.0/0" and entry.get("Ipv6CidrBlock") != "::/0":
            continue
        protocol = str(entry.get("Protocol"))
        if protocol == "-1":
            return entry.get("RuleAction") == "allow"
        port_range = entry.get("PortRange") or {}
        if protocol == "6" and port_range.get("From", 0) <= port <= port_range.get("To", -1):
            return entry.get("RuleAction") == "allow"
    return False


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
    logged = {
        item.get("ResourceId")
        for item in _paginate(client, "describe_flow_logs", "FlowLogs")
        if item.get("FlowLogStatus") == "ACTIVE"
    }
    for vpc in _paginate(client, "describe_vpcs", "Vpcs"):
        enabled = vpc["VpcId"] in logged
        results.append(observation(
            "AWS VPC Flow Logs",
            _tag_name(vpc) or vpc["VpcId"],
            f"ec2:vpc/{vpc['VpcId']}",
            "passed" if enabled else "failed",
            "VPC Flow Logs가 활성화되어 있습니다." if enabled else "VPC Flow Logs가 활성화되지 않았습니다.",
        ))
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
    except (BotoCoreError, ClientError) as error:
        results = [observation("AWS EC2 Network", "AWS account", "ec2:DescribeNetworkAcls", "inconclusive", _aws_error(error).args[0])]
    try:
        results += _netbox_register_observations(client)
    except (BotoCoreError, ClientError) as error:
        results.append(observation("AWS EC2 · NetBox", "Asset register", "ec2:DescribeInstances", "inconclusive", _aws_error(error).args[0]))
    except ConnectorError as error:
        results.append(observation("AWS EC2 · NetBox", "Asset register", "/api/virtualization/virtual-machines/", "inconclusive", str(error)))
    return results


def github_organization_members() -> list[dict[str, str]]:
    """Read organization membership for the IAM-C-01 identity join.

    GitHub usernames do not carry an employee ID in the REST member response,
    so the source is intentionally not treated as a lifecycle-control pass.
    """

    reference = "/orgs/{owner}/members"
    try:
        owner, _repository, token = _configured("GITHUB_OWNER", "GITHUB_REPOSITORY", "GITHUB_TOKEN")
        headers = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}", "X-GitHub-Api-Version": "2026-03-10"}
        url = f"https://api.github.com/orgs/{owner}/members?per_page=100"
        members = _json_request(url, headers=headers)
        if not isinstance(members, list) or any(not isinstance(member, dict) for member in members):
            raise ConnectorError("GitHub 조직 구성원 목록 응답이 올바르지 않습니다.")
        if len(members) >= 100:
            summary = "GitHub 조직 구성원 결과가 100건 이상이어서 전체 계정 대조 범위를 확인하지 못했습니다."
        else:
            summary = f"GitHub 조직 구성원 {len(members)}건을 읽었습니다. 직원 ID 연결과 서비스 계정 소유자 대조 규칙이 구성되어야 최종 판정할 수 있습니다."
        return [observation("GitHub Organization Members", owner, reference, "inconclusive", summary)]
    except ConnectorError as error:
        return [observation("GitHub Organization Members", "GitHub organization", reference, "inconclusive", str(error))]


COLLECTORS: dict[str, tuple[Callable[[], list[dict[str, Any]]], ...]] = {
    "SCF-C-01": (aws_s3_baseline,),
    "SCF-C-02": (wazuh_agents, wazuh_endpoint_collection),
    "SNS-C-01": (aws_network_baseline,),
    "IAM-C-01": (frappe_hr_employees, graph_directory_users, aws_iam_identity_inventory, github_organization_members),
    "IAM-C-02": (aws_iam_mfa, graph_mfa, graph_conditional_access),
    "IAM-E-01": (frappe_hr_employees, graph_directory_users),
    "IAM-E-02": (graph_applications,),
    "IAM-L-01": (wazuh_agents, wazuh_endpoint_collection),
    "APP-E-01": (github_release_gate,),
    "AST-C-06": (trivy_eol_scan,),
    "AST-E-01": (aws_network_config_check,),
    "CON-C-01": (continuity_physical.collect_con_c_01,),
    "CON-C-07": (continuity_physical.collect_con_c_07,),
    "INF-C-01": (information_event.collect_trivy_secret_report,),
    "IEM-C-01": (information_event.collect_graph_wazuh_correlation,),
    "IEM-C-05": (information_event.collect_graph_directory_activity,),
    "IEM-C-06": (information_event.collect_wazuh_endpoint_alerts,),
    "IEM-C-07": (information_event.collect_event_source_freshness,),
    "PHY-C-01": (continuity_physical.collect_phy_c_01,),
    "TVM-C-01": (partial(vulnerability_supplier.collect, "TVM-C-01"),),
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

    try:
        return google_sheets.document_presence_targets() | google_sheets.configured_targets()
    except google_sheets.SheetsError:
        return set()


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

    try:
        observations: list[dict[str, Any]] = []
        if google_sheets.has_document_presence_target(control_key, instance_id):
            observations.extend(google_sheets.collect_document_presence_for_instance(control_key, instance_id))
        if (
            (control_key, instance_id) in google_sheets.configured_targets()
            or control_key in google_sheets.all_active_instance_ledger_controls()
        ):
            observations.extend(google_sheets.collect_for_instance(control_key, instance_id))
        return observations
    except google_sheets.SheetsError:
        return []


def instance_collection_mode(control_key: str, instance_id: str) -> str | None:
    """Collection mode for the active instance-scoped Drive control, if any."""

    try:
        return google_sheets.instance_collection_mode(control_key, instance_id)
    except google_sheets.SheetsError:
        return None
