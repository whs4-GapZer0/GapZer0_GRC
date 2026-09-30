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
from urllib.parse import quote, urlencode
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
            body = _aws_client("s3").get_object(Bucket=bucket, Key=key)["Body"].read()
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


def _netbox_virtual_machines(base_url: str, token: str) -> list[dict[str, Any]]:
    headers = {"Authorization": f"Token {token}", "Accept": "application/json"}
    url: str | None = f"{base_url}/api/virtualization/virtual-machines/?limit=1000"
    machines: list[dict[str, Any]] = []
    while url:
        page = _json_request(url, headers=headers)
        machines.extend(page.get("results", []))
        url = page.get("next")
        if url and not url.startswith(base_url + "/"):
            raise ConnectorError("NetBox가 다른 호스트의 다음 페이지 주소를 반환했습니다.")
    return machines


def _security_group_ids(value: Any) -> frozenset[str]:
    items = value if isinstance(value, list) else str(value or "").split(",")
    return frozenset(str(item).strip() for item in items if str(item).strip())


def _netbox_register_observations(client: Any) -> list[dict[str, str]]:
    """Compare each EC2 instance's VPC and security groups with the NetBox asset register.

    A NetBox virtual machine represents an EC2 instance through the custom
    fields ``aws_instance_id``, ``aws_vpc_id`` and ``aws_security_group_ids``.
    """

    base_url, token = _configured("NETBOX_API_URL", "NETBOX_API_TOKEN")
    base_url = _https_base(base_url, "NetBox")
    registered = {}
    for machine in _netbox_virtual_machines(base_url, token):
        fields = machine.get("custom_fields") or {}
        if fields.get("aws_instance_id"):
            registered[fields["aws_instance_id"]] = fields
    results = []
    running = set()
    for reservation in _paginate(client, "describe_instances", "Reservations"):
        for instance in reservation.get("Instances", []):
            if instance.get("State", {}).get("Name") == "terminated":
                continue
            instance_id = instance["InstanceId"]
            running.add(instance_id)
            target = _tag_name(instance) or instance_id
            reference = f"ec2:instance/{instance_id}"
            actual_groups = frozenset(group["GroupId"] for group in instance.get("SecurityGroups", []))
            actual = f"{instance.get('VpcId', '-')} · {', '.join(sorted(actual_groups)) or '-'}"
            record = registered.get(instance_id)
            if record is None:
                results.append(observation("AWS EC2 · NetBox", target, reference, "failed", f"자산대장(NetBox)에 등록되지 않은 인스턴스입니다. 실제 구성: {actual}"))
                continue
            expected_groups = _security_group_ids(record.get("aws_security_group_ids"))
            expected = f"{record.get('aws_vpc_id') or '-'} · {', '.join(sorted(expected_groups)) or '-'}"
            matches = record.get("aws_vpc_id") == instance.get("VpcId") and expected_groups == actual_groups
            results.append(observation(
                "AWS EC2 · NetBox",
                target,
                reference,
                "passed" if matches else "failed",
                f"자산대장과 실제 구성이 일치합니다: {actual}" if matches else f"자산대장 구성({expected})과 실제 구성({actual})이 다릅니다.",
            ))
    for instance_id in sorted(set(registered) - running):
        results.append(observation("AWS EC2 · NetBox", instance_id, f"ec2:instance/{instance_id}", "failed", "자산대장에는 있으나 AWS에서 찾을 수 없는 인스턴스입니다."))
    return results or [observation("AWS EC2 · NetBox", "AWS account", "ec2:DescribeInstances", "passed", "대조할 EC2 인스턴스와 자산대장 항목이 없습니다.")]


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


def frappe_hr_offboarding() -> list[dict[str, str]]:
    """HRS-C-01: every employee Frappe HR marks as Left must have no enabled Entra ID account."""

    try:
        base_url, api_key, api_secret = _configured("FRAPPE_HR_URL", "FRAPPE_HR_API_KEY", "FRAPPE_HR_API_SECRET")
        base_url = _https_base(base_url, "Frappe HR")
        query = urlencode({
            "filters": json.dumps([["status", "=", "Left"]]),
            "fields": json.dumps(["name", "employee_name", "user_id", "company_email", "relieving_date"]),
            "limit_page_length": "0",
        })
        employees = _json_request(
            f"{base_url}/api/resource/Employee?{query}",
            headers={"Authorization": f"token {api_key}:{api_secret}", "Accept": "application/json"},
        ).get("data", [])
        if not employees:
            return [observation("Frappe HR · Microsoft Graph", "Frappe HR", "/api/resource/Employee", "passed", "퇴직 처리된 직원이 없습니다.")]
        token, endpoint = _graph_token()
        results = []
        for employee in employees:
            target = employee.get("employee_name") or employee.get("name", "unknown")
            reference = f"frappe:Employee/{employee.get('name', 'unknown')}"
            principal = employee.get("user_id") or employee.get("company_email")
            if not principal:
                results.append(observation("Frappe HR · Microsoft Graph", target, reference, "inconclusive", "퇴직자에게 대조할 계정(이메일)이 기록되지 않았습니다."))
                continue
            try:
                user = _json_request(
                    f"{endpoint}/users/{quote(principal, safe='@')}?$select=userPrincipalName,accountEnabled",
                    headers={"Authorization": f"Bearer {token}"},
                )
            except ConnectorHTTPError as error:
                if error.status_code == 404:
                    results.append(observation("Frappe HR · Microsoft Graph", target, reference, "passed", "퇴직자의 Entra ID 계정이 삭제되었습니다."))
                else:
                    results.append(observation("Frappe HR · Microsoft Graph", target, reference, "inconclusive", str(error)))
                continue
            enabled = user.get("accountEnabled") is not False
            relieved = employee.get("relieving_date") or "퇴직일 미기재"
            results.append(observation(
                "Frappe HR · Microsoft Graph",
                target,
                reference,
                "failed" if enabled else "passed",
                f"퇴직({relieved}) 후에도 Entra ID 계정이 활성 상태입니다." if enabled else f"퇴직({relieved}) 후 Entra ID 계정이 비활성화되었습니다.",
            ))
        return results
    except ConnectorError as error:
        return [observation("Frappe HR · Microsoft Graph", "Frappe HR", "/api/resource/Employee", "inconclusive", str(error))]


def _moodle_call(base_url: str, token: str, function: str, **params: str) -> Any:
    # The token goes in the POST body so it never appears in a URL or access log.
    body = urlencode({"wstoken": token, "wsfunction": function, "moodlewsrestformat": "json", **params}).encode()
    response = _json_request(
        f"{base_url}/webservice/rest/server.php",
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        data=body,
    )
    if isinstance(response, dict) and response.get("exception"):
        raise ConnectorError(f"Moodle API가 {response.get('errorcode', 'error')} 오류를 반환했습니다.")
    return response


def moodle_completion_rate() -> list[dict[str, str]]:
    """HRS-C-02: completion status of the required security course for every enrolled user."""

    try:
        base_url, token, course_id = _configured("MOODLE_URL", "MOODLE_TOKEN", "MOODLE_COURSE_ID")
        base_url = _https_base(base_url, "Moodle")
        reference = f"moodle:course/{course_id}"
        users = _moodle_call(base_url, token, "core_enrol_get_enrolled_users", courseid=course_id)
        if not isinstance(users, list) or not users:
            return [observation("Moodle LMS", f"course {course_id}", reference, "inconclusive", "필수 교육 과정에 수강 등록된 사용자가 없습니다.")]
        results = []
        for user in users:
            target = user.get("fullname") or user.get("email") or str(user.get("id", "unknown"))
            try:
                status = _moodle_call(base_url, token, "core_completion_get_course_completion_status", courseid=course_id, userid=str(user.get("id", "")))
            except ConnectorError as error:
                results.append(observation("Moodle LMS", target, reference, "inconclusive", str(error)))
                continue
            completed = (status.get("completionstatus") or {}).get("completed") is True
            results.append(observation(
                "Moodle LMS",
                target,
                reference,
                "passed" if completed else "failed",
                "필수 보안교육을 이수했습니다." if completed else "필수 보안교육을 아직 이수하지 않았습니다.",
            ))
        return results
    except ConnectorError as error:
        return [observation("Moodle LMS", "Moodle", "/webservice/rest/server.php", "inconclusive", str(error))]


COLLECTORS: dict[str, tuple[Callable[[], list[dict[str, str]]], ...]] = {
    "SCF-C-01": (aws_s3_baseline,),
    "SCF-C-02": (wazuh_agents,),
    "SNS-C-01": (aws_network_baseline,),
    "IAM-C-02": (aws_iam_mfa, graph_mfa),
    "IAM-E-02": (graph_applications,),
    "APP-E-01": (github_release_gate,),
    "AST-C-06": (trivy_eol_scan,),
    "AST-E-01": (aws_network_config_check,),
    "HRS-C-01": (frappe_hr_offboarding,),
    "HRS-C-02": (moodle_completion_rate,),
}


def collect(control_key: str) -> list[dict[str, str]]:
    """Return only real provider observations for a mapped Test & Review control."""

    collectors = COLLECTORS.get(control_key, ())
    if not collectors:
        return []
    return [item for collector in collectors for item in collector()]
