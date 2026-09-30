"""Read-only, live security-provider checks for the Test & Review tab.

The module deliberately returns an inconclusive observation for an unavailable
provider. A missing credential, expired token, or denied permission must never
look like a passing control.
"""

from __future__ import annotations

import base64
import csv
import io
import json
import os
import ssl
from datetime import datetime, timezone
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError


AWS_CONFIG = Config(
    retries={"total_max_attempts": 2, "mode": "standard"},
    connect_timeout=5,
    read_timeout=15,
    user_agent_appid="gapzero-grc-connectors",
)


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


def observation(source: str, target: str, reference: str, judgment: str, summary: str) -> dict[str, str]:
    return {
        "source": source,
        "target": target,
        "reference": reference,
        "observed_at": now(),
        "judgment": judgment,
        "summary": summary,
    }


def _configured(*names: str) -> tuple[str, ...]:
    values = tuple(os.environ.get(name, "").strip() for name in names)
    if not all(values):
        secret_id = os.environ.get("SECURITY_CONNECTOR_SECRET_ID", "").strip()
        if secret_id:
            try:
                payload = _aws_client("secretsmanager").get_secret_value(SecretId=secret_id)
                secret_values = json.loads(payload.get("SecretString", "{}"))
                if not isinstance(secret_values, dict):
                    raise ValueError("connector secret must be a JSON object")
                values = tuple(value or str(secret_values.get(name, "")).strip() for name, value in zip(names, values, strict=True))
            except (BotoCoreError, ClientError) as error:
                raise _aws_error(error) from error
            except (TypeError, ValueError, json.JSONDecodeError) as error:
                raise ConnectorError("연동 자격증명 시크릿 형식이 올바르지 않습니다.") from error
    if not all(values):
        raise ConnectorError("연동 자격증명이 아직 구성되지 않았습니다.")
    return values


def _aws_client(service: str):
    region = os.environ.get("AWS_REGION", "").strip()
    if not region:
        raise ConnectorError("AWS_REGION이 구성되지 않았습니다.")
    return boto3.client(service, region_name=region, config=AWS_CONFIG)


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
        findings: list[dict[str, str]] = []
        paginator = client.get_paginator("describe_security_groups")
        for page in paginator.paginate():
            for group in page.get("SecurityGroups", []):
                for permission in group.get("IpPermissions", []):
                    from_port, to_port = permission.get("FromPort"), permission.get("ToPort")
                    # A range is an administrative exposure only when it contains
                    # SSH (22) or RDP (3389).  The former broad comparison
                    # accidentally classified ordinary web ports such as 80/443.
                    exposes_admin_port = (
                        from_port is not None
                        and to_port is not None
                        and (from_port <= 22 <= to_port or from_port <= 3389 <= to_port)
                    )
                    internet = [item.get("CidrIp") for item in permission.get("IpRanges", [])] + [item.get("CidrIpv6") for item in permission.get("Ipv6Ranges", [])]
                    if exposes_admin_port and any(cidr in {"0.0.0.0/0", "::/0"} for cidr in internet):
                        findings.append(observation(
                            "AWS EC2 Security Groups",
                            group.get("GroupName", group["GroupId"]),
                            f"ec2:security-group/{group['GroupId']}",
                            "failed",
                            f"인터넷 전체에 관리 포트 {from_port}-{to_port} 인바운드가 열려 있습니다.",
                        ))
        return findings or [observation("AWS EC2 Security Groups", "AWS account", "ec2:DescribeSecurityGroups", "passed", "인터넷 전체에 열린 SSH/RDP 인바운드 규칙을 찾지 못했습니다.")]
    except Exception as error:
        safe = error if isinstance(error, ConnectorError) else _aws_error(error)
        return [observation("AWS EC2 Security Groups", "AWS account", "ec2:DescribeSecurityGroups", "inconclusive", str(safe))]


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


def _json_request(url: str, *, headers: dict[str, str] | None = None, data: bytes | None = None, context: ssl.SSLContext | None = None) -> Any:
    request = Request(url, headers=headers or {}, data=data, method="POST" if data is not None else "GET")
    try:
        with urlopen(request, timeout=15, context=context) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise ConnectorHTTPError(error.code) from error
    except (URLError, TimeoutError, json.JSONDecodeError) as error:
        raise ConnectorError("외부 API에 연결하거나 응답을 읽지 못했습니다.") from error


def _wazuh_context() -> ssl.SSLContext:
    bundle = os.environ.get("WAZUH_CA_BUNDLE", "").strip()
    return ssl.create_default_context(cafile=bundle or None)


def wazuh_agents() -> list[dict[str, str]]:
    try:
        base_url, username, password = _configured("WAZUH_API_URL", "WAZUH_API_USERNAME", "WAZUH_API_PASSWORD")
        if not base_url.startswith("https://"):
            raise ConnectorError("Wazuh API URL은 HTTPS여야 합니다.")
        basic = base64.b64encode(f"{username}:{password}".encode()).decode()
        token_response = _json_request(
            base_url.rstrip("/") + "/security/user/authenticate",
            headers={"Authorization": f"Basic {basic}"},
            data=b"",
            context=_wazuh_context(),
        )
        token = token_response.get("data", {}).get("token")
        if not token:
            raise ConnectorError("Wazuh API가 인증 토큰을 반환하지 않았습니다.")
        data = _json_request(
            base_url.rstrip("/") + "/agents?select=id,name,status&limit=500",
            headers={"Authorization": f"Bearer {token}"},
            context=_wazuh_context(),
        )
        agents = data.get("data", {}).get("affected_items", [])
        return [observation(
            "Wazuh API",
            agent.get("name", agent.get("id", "unknown")),
            f"wazuh:agent/{agent.get('id', 'unknown')}",
            "passed" if agent.get("status") == "active" else "failed",
            "Wazuh agent가 활성 상태입니다." if agent.get("status") == "active" else "Wazuh agent가 활성 상태가 아닙니다.",
        ) for agent in agents] or [observation("Wazuh API", "Wazuh manager", "/agents", "inconclusive", "조회된 Wazuh agent가 없습니다.")]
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


def graph_mfa() -> list[dict[str, str]]:
    try:
        token, endpoint = _graph_token()
        data = _json_request(
            endpoint + "/reports/authenticationMethods/userRegistrationDetails?$select=userPrincipalName,isMfaRegistered,isAdmin&$top=100",
            headers={"Authorization": f"Bearer {token}"},
        )
        results = []
        for user in data.get("value", []):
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
        data = _json_request(endpoint + "/applications?$select=id,displayName,web,passwordCredentials,keyCredentials&$top=100", headers={"Authorization": f"Bearer {token}"})
        current = datetime.now(timezone.utc)
        results = []
        for app in data.get("value", []):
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


def github_release_gate() -> list[dict[str, str]]:
    try:
        owner, repository, token = _configured("GITHUB_OWNER", "GITHUB_REPOSITORY", "GITHUB_TOKEN")
        headers = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}", "X-GitHub-Api-Version": "2026-03-10"}
        base = f"https://api.github.com/repos/{owner}/{repository}"
        repo = _json_request(base, headers=headers)
        branch = repo.get("default_branch")
        if not branch:
            raise ConnectorError("GitHub 저장소의 기본 브랜치를 확인하지 못했습니다.")
        try:
            protection = _json_request(f"{base}/branches/{branch}/protection", headers=headers)
        except ConnectorHTTPError as error:
            if error.status_code != 404:
                protection_observation = observation(
                    "GitHub REST API",
                    f"{owner}/{repository}:{branch}",
                    f"{base}/branches/{branch}/protection",
                    "inconclusive",
                    "기본 브랜치 보호 상태를 조회하지 못했습니다.",
                )
            else:
                protection = None
                protection_observation = observation(
                    "GitHub REST API",
                    f"{owner}/{repository}:{branch}",
                    f"{base}/branches/{branch}/protection",
                    "failed",
                    "기본 브랜치 보호가 설정되지 않았습니다.",
                )
        except ConnectorError:
            protection = None
            protection_observation = observation(
                "GitHub REST API",
                f"{owner}/{repository}:{branch}",
                f"{base}/branches/{branch}/protection",
                "inconclusive",
                "기본 브랜치 보호 상태를 조회하지 못했습니다.",
            )
        else:
            protected = bool(protection.get("required_status_checks") or protection.get("required_pull_request_reviews"))
            protection_observation = observation(
                "GitHub REST API",
                f"{owner}/{repository}:{branch}",
                f"{base}/branches/{branch}/protection",
                "passed" if protected else "failed",
                "기본 브랜치 보호가 적용되어 있습니다." if protected else "기본 브랜치 보호가 설정되지 않았습니다.",
            )
        runs = _json_request(f"{base}/actions/runs?per_page=1", headers=headers).get("workflow_runs", [])
        latest = runs[0] if runs else None
        results = [protection_observation]
        if latest:
            completed = latest.get("status") == "completed"
            passed = completed and latest.get("conclusion") == "success"
            judgment = "passed" if passed else "failed" if completed else "inconclusive"
            summary = "최근 워크플로가 성공했습니다." if passed else "최근 워크플로가 아직 완료되지 않았습니다." if not completed else f"최근 워크플로 상태: {latest.get('conclusion') or 'unknown'}"
            results.append(observation("GitHub Actions", latest.get("name", "latest workflow"), latest.get("html_url", f"{base}/actions/runs/{latest.get('id', '')}"), judgment, summary))
        else:
            results.append(observation("GitHub Actions", f"{owner}/{repository}", f"{base}/actions/runs", "inconclusive", "최근 GitHub Actions 실행을 찾지 못했습니다."))
        return results
    except ConnectorError as error:
        return [observation("GitHub REST API", "GitHub repository", "/repos/{owner}/{repo}", "inconclusive", str(error))]


COLLECTORS: dict[str, tuple[Callable[[], list[dict[str, str]]], ...]] = {
    "SCF-C-01": (aws_s3_baseline,),
    "SCF-C-02": (wazuh_agents,),
    "SNS-C-01": (aws_network_baseline,),
    "IAM-C-02": (aws_iam_mfa, graph_mfa),
    "IAM-E-02": (graph_applications,),
    "APP-E-01": (github_release_gate,),
}


def collect(control_key: str) -> list[dict[str, str]]:
    """Return only real provider observations for a mapped Test & Review control."""

    collectors = COLLECTORS.get(control_key, ())
    if not collectors:
        return []
    return [item for collector in collectors for item in collector()]
