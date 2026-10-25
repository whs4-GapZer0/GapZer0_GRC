"""연결 테스트와 자동 발견: 입력 중인 값으로 실제 시스템에 읽기 요청을 보내 본다.

테스트는 단계로 나뉜다(주소 → 연결 → 인증서 → 인증 → 권한 → 시스템별 확인). 단계마다
결과를 사람 말로 쓰고, 고칠 칸(field)과 할 일(hint)을 붙인다. 앞 단계가 실패하면 뒤
단계는 '건너뜀'이다. 아무것도 저장하지 않고, 읽기 요청만 보낸다.

자동 발견은 연결이 된 뒤 사람이 타이핑하지 않고 고를 수 있게 목록을 돌려준다
(리전, 로그 그룹, 백업 자원, NetBox 기준선·테넌트, GitHub 조직·저장소, Dependency-Track
프로젝트, Azure 백업 보관소, 도메인으로 찾은 테넌트 ID).

비밀값은 단계 메시지에도 오류에도 넣지 않는다.
"""
from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Mapping
from urllib.parse import quote, urlencode

from gapzero.errors import ApiProblem

from .catalog import ROLE_NAME
from .http import Client, ProbeError

GITHUB = "https://api.github.com"
GRAPH_DEFAULT = "https://graph.microsoft.com"
LOGIN = "https://login.microsoftonline.com"
ARM = "https://management.azure.com"
OSM_URL = "https://api.opensourcemalware.com/functions/v1/check-malicious"
SCORECARD = "https://api.securityscorecards.dev/projects/github.com/"
MAX_OPTIONS = 200


@dataclass
class Step:
    id: str
    label: str
    status: str
    message: str
    hint: str = ""
    field: str | None = None

    def view(self) -> dict[str, Any]:
        return {"id": self.id, "label": self.label, "status": self.status, "message": self.message, "hint": self.hint, "field": self.field}


@dataclass
class Steps:
    items: list[Step] = field(default_factory=list)

    def add(self, id: str, label: str, status: str, message: str, hint: str = "", field: str | None = None) -> Step:  # noqa: A002
        step = Step(id, label, status, message, hint, field)
        self.items.append(step)
        return step

    def ok(self, id: str, label: str, message: str) -> None:  # noqa: A002
        self.add(id, label, "ok", message)

    def skip(self, *labels: tuple[str, str]) -> None:
        for step_id, label in labels:
            self.add(step_id, label, "skip", "앞 단계가 실패해서 건너뛰었어요.")

    @property
    def outcome(self) -> str:
        statuses = {item.status for item in self.items}
        return "fail" if "fail" in statuses else "warn" if "warn" in statuses else "ok"


class Stop(Exception):
    """A step failed; later steps are skipped."""


@dataclass
class Context:
    values: Mapping[str, str]
    http: Client
    environ: Mapping[str, str]
    aws_factory: Callable[..., Any] | None = None
    google_token: Callable[[], str] | None = None
    now: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    withheld: frozenset[str] = frozenset()  # saved keys not sent because an address on screen changed

    def get(self, key: str) -> str:
        return str(self.values.get(key, "") or "").strip()


# -- shared translation ---------------------------------------------------------------------------------------
def _translate(error: ProbeError, *, url_field: str | None, secret_field: str | None, ca_field: str | None,
               permission: str = "", not_found: str = "찾는 대상이 없어요.") -> tuple[str, str, str | None]:
    """(message, hint, field) for a failed HTTP step, in plain words."""
    if error.kind == "invalid_url":
        return error.detail, "주소를 https://로 시작하게 고쳐요.", url_field
    if error.kind == "blocked":
        return error.detail, "회사 서비스의 실제 주소를 넣어요.", url_field
    if error.kind == "dns":
        return "주소의 이름을 찾지 못했어요.", "주소 철자와 사내 DNS에서 이 이름이 풀리는지 확인해요.", url_field
    if error.kind in {"connect", "timeout"}:
        return ("그 서버에 연결이 닿지 않아요." if error.kind == "connect" else "응답을 기다리다 시간이 지났어요."), \
            "방화벽이나 보안 그룹에서 GapZer0 서버가 그 주소와 포트로 들어갈 수 있는지 확인해요.", url_field
    if error.kind == "header":
        return "값에 쓸 수 없는 글자(줄바꿈 등)가 들어 있어요.", "값을 다시 복사해 넣어요.", secret_field
    if error.kind == "tls":
        return "서버 인증서를 믿을 수 없어요.", "사내 인증서를 쓰면 고급의 '인증서 묶음'에 PEM을 붙여 넣어요.", ca_field
    if error.kind == "http" and error.status == 401:
        return "열쇠(토큰·비밀번호)가 맞지 않아요.", "값을 다시 복사해 넣어요. 만료됐을 수도 있어요.", secret_field
    if error.kind == "http" and error.status == 403:
        return "접속은 됐지만 읽을 권한이 모자라요.", permission or "연동 계정에 읽기 권한을 더해요.", secret_field
    if error.kind == "http" and error.status == 404:
        return not_found, "값이 맞는지 확인해요.", None
    if error.kind == "http" and (error.status or 0) >= 500:
        return "그 서버가 오류를 냈어요.", "잠시 뒤 다시 테스트해요.", None
    return "응답을 읽지 못했어요.", "주소가 그 서비스의 주소가 맞는지 확인해요.", url_field


def _http(steps: Steps, step_id: str, label: str, call: Callable[[], Any], *, ok: Callable[[Any], str] | str,
          url_field: str | None = None, secret_field: str | None = None, ca_field: str | None = None, permission: str = "",
          not_found: str = "찾는 대상이 없어요.", soft: bool = False) -> Any:
    try:
        result = call()
    except ProbeError as error:
        message, hint, target = _translate(error, url_field=url_field, secret_field=secret_field, ca_field=ca_field,
                                           permission=permission, not_found=not_found)
        steps.add(step_id, label, "warn" if soft else "fail", message, hint, target)
        if soft:
            return None
        raise Stop from None
    steps.ok(step_id, label, ok(result) if callable(ok) else ok)
    return result


def _entra_registration_report_requires_premium(error: ProbeError) -> bool:
    """Whether Graph refused the registration report because this is an Entra Free tenant."""

    body = error.body
    graph_error = body.get("error") if isinstance(body, Mapping) else None
    return (
        error.kind == "http"
        and error.status == 403
        and isinstance(graph_error, Mapping)
        and graph_error.get("code") == "Authentication_RequestFromNonPremiumTenantOrB2CTenant"
    )


def _require(steps: Steps, ctx: Context, keys: list[tuple[str, str]]) -> None:
    missing = [(key, label) for key, label in keys if not ctx.get(key)]
    if missing:
        withheld = [key for key, _ in missing if key in ctx.withheld]
        hint = ("주소를 바꾸면 저장된 열쇠를 새 주소로 보내지 않아요. 열쇠를 다시 넣고 테스트해요." if withheld
                else "빈 칸을 채운 뒤 다시 테스트해요.")
        steps.add("input", "입력 확인", "fail", "필요한 값이 비어 있어요: " + ", ".join(label for _, label in missing),
                  hint, (withheld or [missing[0][0]])[0])
        raise Stop


def _run(test: Callable[[Context, Steps], None], ctx: Context) -> Steps:
    steps = Steps()
    try:
        test(ctx, steps)
    except Stop:
        pass
    return steps


# -- AWS ------------------------------------------------------------------------------------------------------
def _aws_code(error: Exception) -> str:
    response = getattr(error, "response", None)
    return str((response or {}).get("Error", {}).get("Code", "")) if isinstance(response, dict) else ""


def _aws_message(error: Exception, permission: str) -> tuple[str, str]:
    code = _aws_code(error)
    name = type(error).__name__
    if code in {"AccessDenied", "AccessDeniedException", "UnauthorizedOperation", "UnauthorizedAccess"}:
        return "읽을 권한이 모자라요.", permission
    if name in {"NoCredentialsError", "PartialCredentialsError"}:
        return "이 서버에 AWS 실행 역할이 없어요.", "GapZer0가 AWS에서 실행 중인지, 인스턴스 역할이 붙어 있는지 확인해요."
    if name in {"EndpointConnectionError", "ConnectTimeoutError", "ReadTimeoutError"}:
        return "AWS에 연결이 닿지 않아요.", "서버의 바깥 연결(NAT, 프록시)을 확인해요."
    return "AWS 요청이 실패했어요.", "잠시 뒤 다시 테스트해요."


def _runtime_factory(service: str, region: str, **credentials: str) -> Any:
    import boto3
    from gapzero.verification.connectors.runtime_settings import AWS_CONFIG

    return boto3.client(service, region_name=region, config=AWS_CONFIG, **credentials)


def aws_clients(ctx: Context, steps: Steps | None = None) -> Callable[[str, str | None], Any]:
    """Client factory with the same rule as the collectors: the runtime role, or the target role when an ARN is set."""

    factory = ctx.aws_factory or _runtime_factory
    region = str(ctx.environ.get("AWS_REGION", "") or "").strip()
    if not region:
        if steps is not None:
            steps.add("region", "기본 리전", "fail", "배포 설정에 기본 리전(AWS_REGION)이 없어요.", "운영 담당자에게 배포 설정을 확인해 달라고 해요.")
        raise Stop
    role, external_id = ctx.get("AWS_TARGET_ROLE_ARN"), ctx.get("AWS_TARGET_ROLE_EXTERNAL_ID")
    credentials: dict[str, str] = {}
    if role:
        args = {"RoleArn": role, "RoleSessionName": "gapzero-connection-test"}
        if external_id:
            args["ExternalId"] = external_id
        try:
            issued = factory("sts", region).assume_role(**args)["Credentials"]
        except Exception as error:  # noqa: BLE001 - botocore errors are translated below
            if steps is not None:
                message = "다른 계정의 역할을 빌리지 못했어요."
                if _aws_code(error) != "AccessDenied":
                    hint = _aws_message(error, "")[1]
                elif not role.endswith(f":role/{ROLE_NAME}"):
                    hint = (f"GapZer0 실행 역할은 {ROLE_NAME} 이름의 역할만 빌릴 수 있어요(배포에서 따로 허용한 역할 제외). "
                            "클릭 한 번 역할 만들기로 만들고 계정 ID만 넣어요.")
                else:
                    hint = "역할의 신뢰 정책에 GapZer0 실행 역할과 이 External ID가 들어 있는지 확인해요. 클릭 한 번 역할 만들기로 만들면 자동으로 맞춰져요."
                steps.add("assume", "다른 계정 역할 빌리기", "fail", message, hint, "AWS_TARGET_ROLE_ARN")
            raise Stop from None
        credentials = {"aws_access_key_id": issued["AccessKeyId"], "aws_secret_access_key": issued["SecretAccessKey"],
                       "aws_session_token": issued["SessionToken"]}
        if steps is not None:
            account = role.split(":")[4]
            steps.ok("assume", "다른 계정 역할 빌리기", f"계정 {account}의 읽기 역할을 빌렸어요.")

    def client(service: str, region_name: str | None = None) -> Any:
        return factory(service, region_name or region, **credentials)

    return client


def _aws_checks(steps: Steps, client: Callable[..., Any], checks: list[tuple[str, str, Callable[[Any], Any], str]]) -> None:
    denied = []
    for step_id, label, call, service in checks:
        try:
            call(client(service))
            steps.ok(step_id, label, "읽을 수 있어요.")
        except Exception as error:  # noqa: BLE001
            message, hint = _aws_message(error, "역할에 AWS 관리형 SecurityAudit 정책이 붙어 있는지 확인해요.")
            steps.add(step_id, label, "warn", message, hint)
            denied.append(label)
    if denied and len(denied) == len(checks):
        steps.items[-1].status = "fail"


def test_aws(ctx: Context, steps: Steps) -> None:
    region = str(ctx.environ.get("AWS_REGION", "") or "").strip()
    if region:
        try:
            identity = (ctx.aws_factory or _runtime_factory)("sts", region).get_caller_identity()
            steps.ok("runtime", "GapZer0 실행 역할", f"계정 {identity.get('Account', '')}에서 실행 중이에요.")
        except Exception as error:  # noqa: BLE001
            message, hint = _aws_message(error, "")
            steps.add("runtime", "GapZer0 실행 역할", "fail", message, hint)
            raise Stop from None
    client = aws_clients(ctx, steps)
    _aws_checks(steps, client, [
        ("ec2", "서버 방화벽 규칙(보안 그룹)", lambda c: c.describe_security_groups(MaxResults=5), "ec2"),
        ("s3", "파일 저장소(S3)", lambda c: c.list_buckets(), "s3"),
        ("iam", "계정·권한(IAM)", lambda c: c.get_account_summary(), "iam"),
        ("cloudtrail", "활동 기록(CloudTrail)", lambda c: c.describe_trails(), "cloudtrail"),
        ("logs", "로그(CloudWatch)", lambda c: c.describe_log_groups(limit=1), "logs"),
    ])


def _runtime(ctx: Context, steps: Steps, service: str) -> Any:
    """A client with GapZer0's own runtime role, as the backup and report collectors use."""
    region = str(ctx.environ.get("AWS_REGION", "") or "").strip()
    if not region:
        steps.add("region", "기본 리전", "fail", "배포 설정에 기본 리전(AWS_REGION)이 없어요.", "운영 담당자에게 배포 설정을 확인해 달라고 해요.")
        raise Stop
    return (ctx.aws_factory or _runtime_factory)(service, region)


def test_aws_backup(ctx: Context, steps: Steps) -> None:
    backup = _runtime(ctx, steps, "backup")
    _aws_checks(steps, lambda _service: backup, [
        ("protected", "보호 중인 자원", lambda c: c.list_protected_resources(MaxResults=1), "backup"),
        ("jobs", "백업 작업 기록", lambda c: c.list_backup_jobs(MaxResults=1), "backup"),
    ])
    expected = ctx.get("CONTINUITY_EXPECTED_ASSETS")
    if not expected or not ctx.get("CONTINUITY_RPO_HOURS"):
        steps.add("scope", "백업 대상", "warn", "백업돼야 할 자원이나 허용 손실 시간이 비어 있어요.", "목록에서 자원을 고르고 시간을 넣어요.",
                  "CONTINUITY_EXPECTED_ASSETS" if not expected else "CONTINUITY_RPO_HOURS")
    else:
        try:
            count = len(json.loads(expected))
        except ValueError:
            count = 0
        steps.ok("scope", "백업 대상", f"자원 {count}개의 백업을 확인해요.")


def _s3_parts(uri: str) -> tuple[str, str]:
    bucket, _, key = uri[5:].partition("/")
    return bucket, key


def test_scanner_reports(ctx: Context, steps: Steps) -> None:
    s3 = _runtime(ctx, steps, "s3")
    bucket = str(ctx.environ.get("EVIDENCE_BUCKET", "") or "").strip()
    checks: list[tuple[str, str, str, str, float]] = []  # step id, label, uri or prefix, field, max age hours
    if ctx.get("PROWLER_REPORT_S3_URI"):
        checks.append(("prowler", "Prowler 보고서", ctx.get("PROWLER_REPORT_S3_URI"), "PROWLER_REPORT_S3_URI",
                       float(ctx.get("PROWLER_REPORT_MAX_AGE_HOURS") or 48)))
    elif bucket:
        checks.append(("prowler", "Prowler 보고서", f"s3://{bucket}/{ctx.get('PROWLER_REPORT_S3_PREFIX') or 'exports/prowler/chibbo/'}",
                       "PROWLER_REPORT_S3_PREFIX", float(ctx.get("PROWLER_REPORT_MAX_AGE_HOURS") or 48)))
    for key, step_id, label, age_key, default in (
        ("GREENBONE_REPORT_MANIFEST_S3_URI", "greenbone", "Greenbone 보고서 목록", "GREENBONE_REPORT_MAX_AGE_DAYS", 30 * 24),
        ("TRIVY_REPORT_S3_URI", "trivy_eol", "운영체제 지원 기간 보고서", "", 48),
        ("TVM_C01_TRIVY_REPORT_S3_URI", "trivy_image", "배포 이미지 취약점 보고서", "TVM_C01_TRIVY_MAX_AGE_HOURS", 48),
        ("TRIVY_SECRET_REPORT_S3_URI", "trivy_secret", "비밀값 검사 보고서", "TRIVY_SECRET_REPORT_MAX_AGE_HOURS", 192),
    ):
        if ctx.get(key):
            hours = float(ctx.get(age_key) or default) * (24 if age_key.endswith("_DAYS") and ctx.get(age_key) else 1)
            checks.append((step_id, label, ctx.get(key), key, hours))
        else:
            steps.add(step_id, label, "warn", "위치가 비어 있어요.", "보고서 위치(s3://…)를 넣어요.", key)
    for step_id, label, location, field_key, max_hours in checks:
        target_bucket, key = _s3_parts(location)
        try:
            if location.endswith("/"):
                listed = s3.list_objects_v2(Bucket=target_bucket, Prefix=key, MaxKeys=200).get("Contents") or []
                if not listed:
                    steps.add(step_id, label, "warn", "폴더에 보고서가 아직 없어요.", "점검 도구가 이 폴더에 보고서를 올리는지 확인해요.", field_key)
                    continue
                newest = max(item["LastModified"] for item in listed)
            else:
                newest = s3.head_object(Bucket=target_bucket, Key=key)["LastModified"]
        except Exception as error:  # noqa: BLE001
            code = _aws_code(error)
            if code in {"404", "NoSuchKey", "NotFound"}:
                steps.add(step_id, label, "warn", "그 위치에 보고서가 없어요.", "위치가 맞는지, 점검 도구가 올리고 있는지 확인해요.", field_key)
            else:
                message, hint = _aws_message(error, "GapZer0 실행 역할이 이 버킷을 읽을 수 있는지 확인해요.")
                steps.add(step_id, label, "warn", message, hint, field_key)
            continue
        hours = (ctx.now - newest).total_seconds() / 3600
        if hours > max_hours:
            steps.add(step_id, label, "warn", f"가장 최근 보고서가 {int(hours)}시간 전이에요. 허용 시간({int(max_hours)}시간)보다 오래됐어요.",
                      "점검 도구의 정기 실행이 도는지 확인해요.", field_key)
        else:
            steps.ok(step_id, label, f"가장 최근 보고서가 {max(int(hours), 0)}시간 전이에요.")


# -- Microsoft --------------------------------------------------------------------------------------------------
def _ms_token(ctx: Context, steps: Steps, tenant_key: str, client_key: str, secret_key: str, scope: str, label: str) -> str:
    tenant, client_id, secret = ctx.get(tenant_key), ctx.get(client_key), ctx.get(secret_key)
    body = urlencode({"client_id": client_id, "client_secret": secret, "scope": scope, "grant_type": "client_credentials"}).encode()
    try:
        response = ctx.http.send("POST", f"{LOGIN}/{quote(tenant, safe='')}/oauth2/v2.0/token",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"}, body=body, check=False)
    except ProbeError as error:
        message, hint, _ = _translate(error, url_field=None, secret_field=None, ca_field=None)
        steps.add("token", label, "fail", message, hint)
        raise Stop from None
    payload = response.json() or {}
    if response.status == 200 and isinstance(payload.get("access_token"), str):
        steps.ok("token", label, "앱으로 로그인했어요.")
        return payload["access_token"]
    codes = " ".join(str(code) for code in payload.get("error_codes") or []) + " " + str(payload.get("error", ""))
    if "7000215" in codes or "invalid_client" in codes:
        steps.add("token", label, "fail", "앱 비밀값이 맞지 않아요.", "비밀값의 'ID'가 아니라 만든 직후 보이는 '값'을 넣었는지 확인해요. 만료됐을 수도 있어요.", secret_key)
    elif "700016" in codes:
        steps.add("token", label, "fail", "이 조직에서 그 앱을 찾지 못했어요.", "앱 ID와 조직(테넌트) ID가 같은 조직의 것인지 확인해요.", client_key)
    elif "90002" in codes or "900023" in codes:
        steps.add("token", label, "fail", "조직(테넌트) ID를 찾지 못했어요.", "회사 도메인으로 다시 찾아 넣어요.", tenant_key)
    else:
        steps.add("token", label, "fail", "앱으로 로그인하지 못했어요.", "앱 ID, 비밀값, 조직 ID를 다시 확인해요.", secret_key)
    raise Stop


def test_entra(ctx: Context, steps: Steps) -> None:
    _require(steps, ctx, [("ENTRA_TENANT_ID", "조직(테넌트) ID"), ("ENTRA_CLIENT_ID", "앱 ID"), ("ENTRA_CLIENT_SECRET", "앱 비밀값")])
    # Used exactly as the collectors use it (information_event.py: default …/v1.0, no version added).
    api = (ctx.get("GRAPH_API_URL") or f"{GRAPH_DEFAULT}/v1.0").rstrip("/")
    origin = re.match(r"^https://[^/]+", api)
    token = _ms_token(ctx, steps, "ENTRA_TENANT_ID", "ENTRA_CLIENT_ID", "ENTRA_CLIENT_SECRET",
                      f"{origin.group(0) if origin else GRAPH_DEFAULT}/.default", "앱 로그인")
    headers = {"Authorization": f"Bearer {token}"}
    users = _http(steps, "users", "직원 계정 목록", lambda: ctx.http.json("GET", f"{api}/users?$top=1&$select=id", headers=headers),
                  ok="읽을 수 있어요.", permission="앱에 User.Read.All 응용 프로그램 권한을 주고 관리자 동의를 해요.",
                  url_field="GRAPH_API_URL", not_found="Graph 주소가 맞지 않아요. 보통은 비워 두면 돼요.")
    methods_url = f"{api}/reports/authenticationMethods/userRegistrationDetails?$top=1"
    try:
        ctx.http.json("GET", methods_url, headers=headers)
    except ProbeError as error:
        if not _entra_registration_report_requires_premium(error):
            message, hint, target = _translate(
                error, url_field=None, secret_field=None, ca_field=None,
                permission="AuditLog.Read.All 또는 UserAuthenticationMethod.Read.All 권한에 관리자 동의를 해요.",
            )
            steps.add("methods", "로그인 수단(다중 인증)", "warn", message, hint, target)
        else:
            # The collector has the same Entra Free fallback: it reads active
            # directory roles and then each administrator's method objects.
            _http(steps, "roles", "관리자 역할 목록",
                  # Match the collector's documented Directory Roles request.
                  # ``$top`` is not accepted consistently by Entra Free
                  # tenants, so a probe must not invent a URL failure here.
                  lambda: ctx.http.json("GET", f"{api}/directoryRoles?$select=id,displayName", headers=headers),
                  ok="Entra ID Free 테넌트라 관리자 역할 목록을 읽어 대체 확인해요.",
                  permission="RoleManagement.Read.Directory 권한에 관리자 동의를 해요.", soft=True)
            rows = users.get("value") if isinstance(users, Mapping) else None
            first_user = next((row.get("id") for row in rows or [] if isinstance(row, Mapping) and isinstance(row.get("id"), str)), None)
            if first_user:
                _http(steps, "methods", "로그인 수단(다중 인증)",
                      lambda: ctx.http.json("GET", f"{api}/users/{quote(first_user, safe='')}/authentication/methods", headers=headers),
                      ok="Entra ID Free 테넌트라 사용자 인증 수단으로 읽기 권한을 확인했어요.",
                      permission="UserAuthenticationMethod.Read.All 권한에 관리자 동의를 해요.", soft=True)
            else:
                steps.add("methods", "로그인 수단(다중 인증)", "warn", "사용자 계정이 없어 Entra Free 대체 조회를 시험하지 못했어요.")
    else:
        steps.ok("methods", "로그인 수단(다중 인증)", "읽을 수 있어요.")
    _http(steps, "audit", "관리 작업 기록", lambda: ctx.http.json("GET", f"{api}/auditLogs/directoryAudits?$top=1", headers=headers),
          ok="읽을 수 있어요.", permission="AuditLog.Read.All 권한에 관리자 동의를 해요.", soft=True)


def test_azure_backup(ctx: Context, steps: Steps) -> None:
    _require(steps, ctx, [("AZURE_BACKUP_TENANT_ID", "조직(테넌트) ID"), ("AZURE_BACKUP_CLIENT_ID", "앱 ID"),
                          ("AZURE_BACKUP_CLIENT_SECRET", "앱 비밀값")])
    token = _ms_token(ctx, steps, "AZURE_BACKUP_TENANT_ID", "AZURE_BACKUP_CLIENT_ID", "AZURE_BACKUP_CLIENT_SECRET",
                      f"{ARM}/.default", "앱 로그인")
    vault = ctx.get("AZURE_BACKUP_VAULT_RESOURCE_ID")
    if not vault:
        steps.add("vault", "백업 보관소", "warn", "보관소를 아직 고르지 않았어요.", "'목록에서 고르기'로 보관소를 골라요.", "AZURE_BACKUP_VAULT_RESOURCE_ID")
        return
    _http(steps, "vault", "백업 보관소",
          lambda: ctx.http.json("GET", f"{ARM}{vault}?api-version=2023-04-01", headers={"Authorization": f"Bearer {token}"}, check=False),
          ok="보관소를 읽을 수 있어요.", permission="보관소에 'Backup Reader' 역할을 줘요.", not_found="그 보관소를 찾지 못했어요.")


def tenant_from_domain(ctx: Context, domain: str) -> list[dict[str, str]]:
    name = domain.strip().lower().split("@")[-1]
    if not re.fullmatch(r"[a-z0-9.-]{3,253}", name) or "." not in name:
        raise ApiProblem(422, "CONNECTION_INVALID_VALUE", "회사 도메인(예: example.com)을 넣어 주세요.")
    try:
        payload = ctx.http.json("GET", f"{LOGIN}/{name}/v2.0/.well-known/openid-configuration", check=False)
    except ProbeError:
        raise ApiProblem(404, "CONNECTION_TENANT_NOT_FOUND", "이 도메인으로 Microsoft 조직을 찾지 못했어요.") from None
    match = re.search(r"/([0-9a-fA-F-]{36})/", str(payload.get("issuer", "")) if isinstance(payload, dict) else "")
    if not match:
        raise ApiProblem(404, "CONNECTION_TENANT_NOT_FOUND", "이 도메인으로 Microsoft 조직을 찾지 못했어요.")
    return [{"value": match.group(1), "label": f"{name}의 조직 ID"}]


# -- GitHub ---------------------------------------------------------------------------------------------------
def _github_headers(ctx: Context) -> dict[str, str]:
    return {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {ctx.get('GITHUB_TOKEN')}", "X-GitHub-Api-Version": "2022-11-28"}


def github_plan_limited(body: Any) -> bool:
    """Whether GitHub refused a branch-protection/ruleset read because the plan lacks the feature.

    Private repositories on GitHub Free answer 403 "Upgrade to GitHub Pro or make this
    repository public to enable this feature." whatever the token can do; that is not a
    missing token permission and a new token cannot fix it.
    """

    message = body.get("message") if isinstance(body, Mapping) else None
    return isinstance(message, str) and ("Upgrade to GitHub Pro" in message or "make this repository public" in message)


def _github_protection_step(ctx: Context, steps: Steps, owner: str, repo: str, info: Any) -> None:
    """Read the default branch's protection the same way the APP-E-01 collector does."""

    branch = info.get("default_branch") if isinstance(info, Mapping) else None
    branch = branch if isinstance(branch, str) and branch else "main"
    url = f"{GITHUB}/repos/{quote(owner)}/{quote(repo)}/branches/{quote(branch, safe='')}/protection"
    try:
        ctx.http.json("GET", url, headers=_github_headers(ctx), check=False)
    except ProbeError as error:
        if error.kind == "http" and error.status == 404:
            steps.ok("protection", "브랜치 보호 규칙", f"읽을 수 있어요. {branch} 브랜치에는 아직 보호 규칙이 없어요.")
            return
        if error.kind == "http" and error.status == 403 and github_plan_limited(error.body):
            steps.add("protection", "브랜치 보호 규칙", "warn",
                      "토큰 권한은 문제가 아니에요. 비공개 저장소라 GitHub 무료 요금제에서는 브랜치 보호·룰셋을 쓸 수 없어요.",
                      "저장소를 공개로 바꾸거나 GitHub Team 이상 요금제를 쓰면 보호 규칙을 걸고 확인할 수 있어요.")
            return
        message, hint, target = _translate(error, url_field=None, secret_field="GITHUB_TOKEN", ca_field=None,
                                           permission="토큰에 Administration: Read-only 권한을 더해요.")
        steps.add("protection", "브랜치 보호 규칙", "warn", message, hint, target)
        return
    steps.ok("protection", "브랜치 보호 규칙", f"{branch} 브랜치의 보호 규칙을 읽을 수 있어요.")


def test_github(ctx: Context, steps: Steps) -> None:
    _require(steps, ctx, [("GITHUB_TOKEN", "읽기 전용 토큰")])
    user = _http(steps, "auth", "토큰 확인", lambda: ctx.http.json("GET", f"{GITHUB}/user", headers=_github_headers(ctx), check=False),
                 ok=lambda body: f"{body.get('login', '')} 계정의 토큰이에요." if isinstance(body, dict) else "토큰이 맞아요.",
                 secret_field="GITHUB_TOKEN")
    del user
    owner, repo = ctx.get("GITHUB_OWNER"), ctx.get("GITHUB_REPOSITORY")
    if not owner or not repo:
        steps.add("repo", "저장소", "warn", "조직이나 저장소를 아직 고르지 않았어요.", "'목록에서 고르기'로 골라요.", "GITHUB_OWNER" if not owner else "GITHUB_REPOSITORY")
        return
    info = _http(steps, "repo", "저장소", lambda: ctx.http.json("GET", f"{GITHUB}/repos/{quote(owner)}/{quote(repo)}", headers=_github_headers(ctx), check=False),
                 ok=f"{owner}/{repo}를 읽을 수 있어요.", secret_field="GITHUB_TOKEN", not_found="그 저장소가 없거나 토큰이 볼 수 없어요.",
                 permission="토큰의 저장소 접근에 이 저장소를 넣어요.")
    _github_protection_step(ctx, steps, owner, repo, info)
    _http(steps, "members", "조직 구성원", lambda: ctx.http.json("GET", f"{GITHUB}/orgs/{quote(owner)}/members?per_page=1", headers=_github_headers(ctx), check=False),
          ok="읽을 수 있어요.", permission="토큰에 Organization Members: Read-only 권한을 더해요.", not_found="개인 계정이라 조직 구성원이 없어요.", soft=True)


def _github_repos(ctx: Context) -> list[dict[str, Any]]:
    repos: list[dict[str, Any]] = []
    for page in range(1, 4):
        batch = ctx.http.json("GET", f"{GITHUB}/user/repos?per_page=100&page={page}&sort=full_name", headers=_github_headers(ctx), check=False)
        if not isinstance(batch, list):
            break
        repos += [item for item in batch if isinstance(item, dict)]
        if len(batch) < 100:
            break
    return repos


# -- self-hosted APIs ------------------------------------------------------------------------------------------
def _netbox_headers(token: str) -> dict[str, str]:
    return {"Accept": "application/json", "Authorization": f"{'Bearer' if token.startswith('nbt_') else 'Token'} {token}"}


def test_netbox(ctx: Context, steps: Steps) -> None:
    _require(steps, ctx, [("NETBOX_API_URL", "NetBox 주소"), ("NETBOX_API_TOKEN", "읽기 전용 토큰")])
    base, ca = ctx.get("NETBOX_API_URL").rstrip("/"), ctx.get("NETBOX_CA_BUNDLE")
    headers = _netbox_headers(ctx.get("NETBOX_API_TOKEN"))
    _http(steps, "status", "연결과 인증", lambda: ctx.http.json("GET", f"{base}/api/status/", headers=headers, ca_bundle=ca),
          ok=lambda body: f"NetBox {body.get('netbox-version', '')}에 연결했어요.".replace("  ", " ") if isinstance(body, dict) else "연결했어요.",
          url_field="NETBOX_API_URL", secret_field="NETBOX_API_TOKEN", ca_field="NETBOX_CA_BUNDLE")
    context_id = ctx.get("NETBOX_NETWORK_BASELINE_CONTEXT_ID")
    if context_id:
        body = _http(steps, "baseline", "네트워크 기준선",
                     lambda: ctx.http.json("GET", f"{base}/api/extras/config-contexts/{quote(context_id)}/", headers=headers, ca_bundle=ca),
                     ok="기준선을 읽을 수 있어요.", not_found="그 번호의 기준선이 없어요.", permission="토큰 사용자에게 extras 읽기 권한을 줘요.")
        if isinstance(body, dict) and body.get("is_active") is not True:
            steps.items[-1].status, steps.items[-1].message = "warn", "기준선이 비활성 상태예요. NetBox에서 활성으로 바꿔요."
    else:
        steps.add("baseline", "네트워크 기준선", "warn", "기준선을 아직 고르지 않았어요.", "'목록에서 고르기'로 골라요.", "NETBOX_NETWORK_BASELINE_CONTEXT_ID")


def test_wazuh(ctx: Context, steps: Steps) -> None:
    _require(steps, ctx, [("WAZUH_API_URL", "관리 서버 주소"), ("WAZUH_API_USERNAME", "관리 서버 계정"), ("WAZUH_API_PASSWORD", "관리 서버 비밀번호")])
    api = ctx.get("WAZUH_API_URL").rstrip("/")
    basic = base64.b64encode(f"{ctx.get('WAZUH_API_USERNAME')}:{ctx.get('WAZUH_API_PASSWORD')}".encode()).decode()
    body = _http(steps, "api", "관리 서버 로그인",
                 lambda: ctx.http.json("POST", f"{api}/security/user/authenticate", headers={"Authorization": f"Basic {basic}"}, body=b"",
                                       ca_bundle=ctx.get("WAZUH_CA_BUNDLE")),
                 ok="로그인했어요.", url_field="WAZUH_API_URL", secret_field="WAZUH_API_PASSWORD", ca_field="WAZUH_CA_BUNDLE")
    token = (body.get("data") or {}).get("token") if isinstance(body, dict) else None
    if token:
        _http(steps, "agents", "서버 목록", lambda: ctx.http.json("GET", f"{api}/agents?limit=1&select=id", headers={"Authorization": f"Bearer {token}"},
                                                                  ca_bundle=ctx.get("WAZUH_CA_BUNDLE")),
              ok="읽을 수 있어요.", permission="API 계정에 readonly 역할을 줘요.", soft=True)
    if not ctx.get("WAZUH_INDEXER_URL"):
        steps.add("indexer", "경보 저장소", "warn", "경보 저장소 주소가 비어 있어요.", "주소와 계정을 넣어요.", "WAZUH_INDEXER_URL")
        return
    indexer = ctx.get("WAZUH_INDEXER_URL").rstrip("/")
    basic = base64.b64encode(f"{ctx.get('WAZUH_INDEXER_USERNAME')}:{ctx.get('WAZUH_INDEXER_PASSWORD')}".encode()).decode()
    _http(steps, "indexer", "경보 저장소", lambda: ctx.http.json(
              "POST", f"{indexer}/wazuh-alerts-*/_search",
              headers={"Authorization": f"Basic {basic}", "Content-Type": "application/json"}, body=b'{"size":0}',
              ca_bundle=ctx.get("WAZUH_INDEXER_CA_BUNDLE")),
          ok="경보 인덱스를 읽을 수 있어요.", url_field="WAZUH_INDEXER_URL", secret_field="WAZUH_INDEXER_PASSWORD",
          ca_field="WAZUH_INDEXER_CA_BUNDLE", permission="Indexer 계정에 wazuh-alerts-* 읽기 권한을 줘요.")


def test_dependency_track(ctx: Context, steps: Steps) -> None:
    _require(steps, ctx, [("DEPENDENCY_TRACK_URL", "주소"), ("DEPENDENCY_TRACK_API_KEY", "API 키")])
    base, ca = ctx.get("DEPENDENCY_TRACK_URL").rstrip("/"), ctx.get("DEPENDENCY_TRACK_CA_BUNDLE")
    headers = {"X-Api-Key": ctx.get("DEPENDENCY_TRACK_API_KEY"), "Accept": "application/json"}
    _http(steps, "version", "연결", lambda: ctx.http.json("GET", f"{base}/api/version", ca_bundle=ca),
          ok=lambda body: f"Dependency-Track {body.get('version', '')}에 연결했어요." if isinstance(body, dict) else "연결했어요.",
          url_field="DEPENDENCY_TRACK_URL", ca_field="DEPENDENCY_TRACK_CA_BUNDLE")
    _http(steps, "auth", "API 키", lambda: ctx.http.json("GET", f"{base}/api/v1/project?pageSize=1", headers=headers, ca_bundle=ca),
          ok="프로젝트를 읽을 수 있어요.", secret_field="DEPENDENCY_TRACK_API_KEY", permission="키를 가진 팀에 VIEW_PORTFOLIO 권한을 줘요.")
    project = ctx.get("DEPENDENCY_TRACK_PROJECT_UUID")
    if project:
        _http(steps, "project", "프로젝트", lambda: ctx.http.json("GET", f"{base}/api/v1/project/{quote(project)}", headers=headers, ca_bundle=ca),
              ok="프로젝트를 찾았어요.", not_found="그 프로젝트가 없어요.")
    else:
        steps.add("project", "프로젝트", "warn", "프로젝트를 아직 고르지 않았어요.", "'목록에서 고르기'로 골라요.", "DEPENDENCY_TRACK_PROJECT_UUID")


def test_osm(ctx: Context, steps: Steps) -> None:
    _require(steps, ctx, [("OSM_API_KEY", "API 키")])
    query = urlencode({"report_type": "package", "resource_identifier": "left-pad", "ecosystem": "npm", "version": "1.3.0"})
    _http(steps, "auth", "API 키", lambda: ctx.http.json("GET", f"{OSM_URL}?{query}", headers={"Authorization": f"Bearer {ctx.get('OSM_API_KEY')}"},
                                                         check=False),
          ok="키로 조회할 수 있어요.", secret_field="OSM_API_KEY")
    if not ctx.get("DEPENDENCY_TRACK_URL"):
        steps.add("components", "부품 목록", "warn", "Dependency-Track이 연결되지 않아 확인할 부품 목록이 없어요.", "Dependency-Track을 먼저 연결해요.")


def test_scorecard(ctx: Context, steps: Steps) -> None:
    repos = [item.strip() for item in ctx.get("SCORECARD_REPOSITORIES").split(",") if item.strip()]
    if not repos:
        steps.add("repos", "확인할 저장소", "fail", "저장소가 비어 있어요.", "owner/repo 형식으로 넣거나 목록에서 골라요.", "SCORECARD_REPOSITORIES")
        raise Stop
    for repo in repos[:5]:
        _http(steps, f"repo:{repo}", repo, lambda repo=repo: ctx.http.json("GET", SCORECARD + quote(repo, safe="/"), check=False),
              ok=lambda body: f"점수 {body.get('score')}" if isinstance(body, dict) and body.get("score") is not None else "점수가 있어요.",
              not_found="공개 점수가 없는 저장소예요(공개 저장소만 점수가 있어요).", soft=True)


def test_thingsboard(ctx: Context, steps: Steps) -> None:
    _require(steps, ctx, [("THINGSBOARD_API_URL", "ThingsBoard 주소")])
    key, token = ctx.get("THINGSBOARD_API_KEY"), ctx.get("THINGSBOARD_API_TOKEN")
    if not key and not token:
        steps.add("input", "입력 확인", "fail", "API 키가 비어 있어요.", "API 키를 넣어요.", "THINGSBOARD_API_KEY")
        raise Stop
    headers = {"X-Authorization": f"ApiKey {key}" if key else f"Bearer {token}"}
    base = ctx.get("THINGSBOARD_API_URL").rstrip("/")
    try:
        bindings = json.loads(ctx.get("PHYSICAL_DOOR_BINDINGS_JSON") or "null")
    except ValueError:
        bindings = None
    device = next((str(item.get("thingsboard_device_id") or "") for item in bindings or [] if isinstance(item, dict)), "") \
        if isinstance(bindings, list) else ""
    # Read what PHY-C-01 reads: a bound door's telemetry. A proxy may expose only that path.
    # Without a binding yet, fall back to the signed-in user.
    path = (f"/api/plugins/telemetry/DEVICE/{quote(device, safe='')}/values/timeseries?keys=doorState" if device else "/api/auth/user")
    _http(steps, "auth", "연결과 인증", lambda: ctx.http.json("GET", base + path, headers=headers, ca_bundle=ctx.get("THINGSBOARD_CA_BUNDLE")),
          ok="출입문 신호를 읽을 수 있어요." if device else "로그인했어요.", url_field="THINGSBOARD_API_URL", secret_field="THINGSBOARD_API_KEY",
          ca_field="THINGSBOARD_CA_BUNDLE", not_found="그 장치가 없거나 이 키로 볼 수 없어요." if device else "찾는 대상이 없어요.")
    if isinstance(bindings, list) and bindings:
        steps.ok("bindings", "출입문과 장치 짝", f"{len(bindings)}개를 확인해요.")
    else:
        steps.add("bindings", "출입문과 장치 짝", "warn", "짝 목록이 비어 있어요.", "NetBox 출입문과 ThingsBoard 장치를 짝지어 넣어요.", "PHYSICAL_DOOR_BINDINGS_JSON")
    if not ctx.get("NETBOX_API_URL"):
        steps.add("netbox", "NetBox", "warn", "NetBox가 연결되지 않아 출입문 등록 정보를 읽을 수 없어요.", "NetBox를 먼저 연결해요.")


def _drive_names(ctx: Context, token: str, folder: str) -> list[str]:
    query = urlencode({"q": f"'{folder}' in parents and trashed=false", "fields": "files(id,name,mimeType)", "pageSize": "1000",
                       "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"})
    body = ctx.http.json("GET", f"https://www.googleapis.com/drive/v3/files?{query}", headers={"Authorization": f"Bearer {token}"}, check=False)
    return [str(item.get("name", "")) for item in (body.get("files") or []) if isinstance(item, dict)] if isinstance(body, dict) else []


def test_google_drive(ctx: Context, steps: Steps) -> None:
    _require(steps, ctx, [("GOOGLE_DRIVE_EVIDENCE_FOLDER_ID", "증적 폴더")])
    try:
        token = ctx.google_token() if ctx.google_token else _google_token()
    except Exception:  # noqa: BLE001 - provider errors are not shown
        steps.add("identity", "Google 연결", "fail", "이 서버에서 Google에 로그인하지 못했어요.",
                  "Google 연결 설정 파일은 배포 환경에만 있어요. 배포된 GapZer0에서 다시 테스트해요.")
        raise Stop from None
    steps.ok("identity", "Google 연결", "서비스 계정으로 로그인했어요.")
    share = "서비스 계정 이메일에 폴더를 '뷰어'로 공유해요."
    names = _http(steps, "folder", "증적 폴더", lambda: _drive_names(ctx, token, ctx.get("GOOGLE_DRIVE_EVIDENCE_FOLDER_ID")),
                  ok=lambda found: f"폴더를 읽었어요. 파일 {len(found)}개가 보여요." if found else "폴더를 읽었어요.",
                  not_found="폴더를 찾지 못했어요. " + share, permission=share, secret_field="GOOGLE_DRIVE_EVIDENCE_FOLDER_ID")
    if not names:
        steps.items[-1].status, steps.items[-1].message = "warn", "폴더가 비어 있거나 공유되지 않았어요."
        steps.items[-1].hint = share
    ledgers = expected_ledgers(ctx.get("GOOGLE_SHEETS_TARGETS_JSON"))
    folders = sorted({folder for _, _, folder in ledgers if folder})
    if not folders:
        return
    found: set[str] = set()
    for folder in folders:
        try:
            listed = set(names) if folder == ctx.get("GOOGLE_DRIVE_EVIDENCE_FOLDER_ID") else set(_drive_names(ctx, token, folder))
        except ProbeError:
            listed = set()
        found |= {name for name, local, where in ledgers if where == folder and local in listed}
    expected = [name for name, _, folder in ledgers if folder]
    missing = [name for name in expected if name not in found]
    if not found:
        steps.add("ledgers", "관리대장", "warn", f"관리대장 {len(expected)}개를 하나도 찾지 못했어요.",
                  "대장이 있는 폴더도 서비스 계정에 공유해요. 폴더가 다르면 고급의 '읽을 대장 목록'에서 바꿔요.", "GOOGLE_SHEETS_TARGETS_JSON")
    elif missing:
        steps.add("ledgers", "관리대장", "warn", f"관리대장 {len(expected)}개 중 {len(found)}개를 찾았어요. 없는 것: {', '.join(missing[:4])}"
                  + (" 외" if len(missing) > 4 else ""), "파일 이름이 정확히 같은지 확인해요.")
    else:
        steps.ok("ledgers", "관리대장", f"관리대장 {len(found)}개를 모두 찾았어요.")


def _google_token() -> str:
    from gapzero.verification.connectors import google_identity

    return google_identity.access_token(["https://www.googleapis.com/auth/drive.metadata.readonly"])[0]


def expected_ledgers(override: str = "") -> list[tuple[str, str, str]]:
    """(name, file name, folder id) of the ledgers the Drive collector reads."""
    from gapzero.verification.connectors import google_sheets

    try:
        data = json.loads(override) if override else json.loads(google_sheets.TARGETS_FILE.read_text(encoding="utf-8"))
        files = data.get("files", {}) if isinstance(data, dict) else {}
        return [(name, str(item.get("local_file") or ""), str(item.get("drive_folder_id") or "")) for name, item in files.items()
                if not name.startswith("_") and isinstance(item, dict)]
    except (OSError, ValueError, AttributeError):
        return []


TESTS: dict[str, Callable[[Context, Steps], None]] = {
    "aws": test_aws, "aws_backup": test_aws_backup, "scanner_reports": test_scanner_reports, "entra": test_entra,
    "azure_backup": test_azure_backup, "github": test_github, "netbox": test_netbox, "wazuh": test_wazuh,
    "dependency_track": test_dependency_track, "osm": test_osm, "scorecard": test_scorecard, "thingsboard": test_thingsboard,
    "google_drive": test_google_drive,
}


def run_test(system_id: str, ctx: Context) -> Steps:
    return _run(TESTS[system_id], ctx)


# -- discovery ------------------------------------------------------------------------------------------------
def _options(items: list[dict[str, str]]) -> list[dict[str, str]]:
    seen, out = set(), []
    for item in items:
        if item["value"] and item["value"] not in seen:
            seen.add(item["value"])
            out.append({"value": item["value"][:500], "label": (item.get("label") or item["value"])[:200]})
    return out[:MAX_OPTIONS]


def _probe_problem(error: ProbeError) -> ApiProblem:
    message, hint, _field = _translate(error, url_field=None, secret_field=None, ca_field=None)
    return ApiProblem(422, "CONNECTION_DISCOVER_FAILED", f"{message} {hint}".strip())


def _regions_offline() -> list[str]:
    try:
        import boto3

        return sorted(boto3.session.Session().get_available_regions("ec2"))
    except Exception:  # noqa: BLE001
        return []


def _discover_aws(what: str, ctx: Context) -> list[dict[str, str]]:
    region = str(ctx.environ.get("AWS_REGION", "") or "").strip()
    try:
        if what == "aws_backup_resources":
            if not region:
                raise Stop
            client = lambda service: (ctx.aws_factory or _runtime_factory)(service, region)  # noqa: E731
        else:
            client = aws_clients(ctx)
    except Stop:
        if what == "aws_regions":
            return _options([{"value": name, "label": name} for name in _regions_offline()])
        raise ApiProblem(422, "CONNECTION_DISCOVER_FAILED", "AWS에 연결하지 못했어요. 먼저 연결 테스트를 해 보세요.") from None
    try:
        if what == "aws_regions":
            try:
                names = [item["RegionName"] for item in client("ec2").describe_regions().get("Regions") or []]
            except Exception:  # noqa: BLE001 - the region list is public; fall back to the SDK's list
                names = _regions_offline()
            return _options([{"value": name, "label": name} for name in sorted(names)])
        if what == "aws_log_groups":
            groups = client("logs").describe_log_groups(limit=50).get("logGroups") or []
            groups.sort(key=lambda item: ("flow" not in item.get("logGroupName", "").lower(), item.get("logGroupName", "")))
            return _options([{"value": item["logGroupName"], "label": item["logGroupName"]} for item in groups])
        if what == "aws_backup_resources":
            resources = client("backup").list_protected_resources(MaxResults=200).get("Results") or []
            return _options([{"value": item["ResourceArn"], "label": f"{item.get('ResourceType', '')} · {item['ResourceArn'].split(':')[-1]}"}
                             for item in resources])
    except Exception as error:  # noqa: BLE001
        message, hint = _aws_message(error, "역할에 SecurityAudit 정책이 붙어 있는지 확인해요.")
        raise ApiProblem(422, "CONNECTION_DISCOVER_FAILED", f"{message} {hint}") from None
    raise ApiProblem(404, "CONNECTION_DISCOVER_UNKNOWN", "알 수 없는 목록이에요.")


def discover(what: str, ctx: Context, *, param: str = "") -> list[dict[str, str]]:
    if what.startswith("aws_"):
        return _discover_aws(what, ctx)
    try:
        if what == "tenant_from_domain":
            return tenant_from_domain(ctx, param)
        if what == "netbox_contexts":
            base, headers = ctx.get("NETBOX_API_URL").rstrip("/"), _netbox_headers(ctx.get("NETBOX_API_TOKEN"))
            body = ctx.http.json("GET", f"{base}/api/extras/config-contexts/?limit=200", headers=headers, ca_bundle=ctx.get("NETBOX_CA_BUNDLE"))
            return _options([{"value": str(item.get("id", "")), "label": f"{item.get('name', '')} (#{item.get('id')})"
                              + ("" if item.get("is_active", True) else " · 비활성")} for item in (body.get("results") or [])])
        if what == "netbox_tenants":
            base, headers = ctx.get("NETBOX_API_URL").rstrip("/"), _netbox_headers(ctx.get("NETBOX_API_TOKEN"))
            body = ctx.http.json("GET", f"{base}/api/tenancy/tenants/?limit=200", headers=headers, ca_bundle=ctx.get("NETBOX_CA_BUNDLE"))
            return _options([{"value": str(item.get("slug", "")), "label": str(item.get("name", ""))} for item in (body.get("results") or [])])
        if what == "github_owners":
            user = ctx.http.json("GET", f"{GITHUB}/user", headers=_github_headers(ctx), check=False)
            orgs = ctx.http.json("GET", f"{GITHUB}/user/orgs?per_page=100", headers=_github_headers(ctx), check=False)
            owners = [{"value": str(org.get("login", "")), "label": f"{org.get('login', '')} (조직)"} for org in orgs if isinstance(org, dict)]
            return _options(owners + [{"value": str(user.get("login", "")), "label": f"{user.get('login', '')} (내 계정)"}])
        if what in {"github_repos", "github_repo_names"}:
            owner = ctx.get("GITHUB_OWNER").lower()
            repos = _github_repos(ctx)
            if what == "github_repos":
                return _options([{"value": str(repo.get("name", "")), "label": str(repo.get("full_name", ""))} for repo in repos
                                 if not owner or str((repo.get("owner") or {}).get("login", "")).lower() == owner])
            return _options([{"value": str(repo.get("full_name", "")), "label": str(repo.get("full_name", ""))} for repo in repos
                             if not repo.get("private")])
        if what == "dtrack_projects":
            base = ctx.get("DEPENDENCY_TRACK_URL").rstrip("/")
            body = ctx.http.json("GET", f"{base}/api/v1/project?pageSize=100", headers={"X-Api-Key": ctx.get("DEPENDENCY_TRACK_API_KEY")},
                                 ca_bundle=ctx.get("DEPENDENCY_TRACK_CA_BUNDLE"))
            return _options([{"value": str(item.get("uuid", "")), "label": f"{item.get('name', '')} {item.get('version') or ''}".strip()}
                             for item in body if isinstance(item, dict)] if isinstance(body, list) else [])
        if what == "azure_vaults":
            steps = Steps()
            try:
                token = _ms_token(ctx, steps, "AZURE_BACKUP_TENANT_ID", "AZURE_BACKUP_CLIENT_ID", "AZURE_BACKUP_CLIENT_SECRET", f"{ARM}/.default", "앱 로그인")
            except Stop:
                raise ApiProblem(422, "CONNECTION_DISCOVER_FAILED", f"{steps.items[-1].message} {steps.items[-1].hint}") from None
            headers = {"Authorization": f"Bearer {token}"}
            subscriptions = ctx.http.json("GET", f"{ARM}/subscriptions?api-version=2022-12-01", headers=headers, check=False).get("value") or []
            vaults: list[dict[str, str]] = []
            for subscription in subscriptions[:10]:
                listed = ctx.http.json("GET", f"{ARM}/subscriptions/{subscription.get('subscriptionId')}/providers/Microsoft.RecoveryServices/vaults"
                                              "?api-version=2023-04-01", headers=headers, check=False).get("value") or []
                vaults += [{"value": str(item.get("id", "")), "label": f"{item.get('name', '')} · {subscription.get('displayName', '')}"} for item in listed]
            return _options(vaults)
    except ProbeError as error:
        raise _probe_problem(error) from None
    except (AttributeError, TypeError):
        raise ApiProblem(422, "CONNECTION_DISCOVER_FAILED", "목록 응답을 읽지 못했어요. 먼저 연결 테스트를 해 보세요.") from None
    raise ApiProblem(404, "CONNECTION_DISCOVER_UNKNOWN", "알 수 없는 목록이에요.")
