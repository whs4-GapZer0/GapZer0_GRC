"""연동 목록: 사람이 연결하는 시스템 단위로 커넥터 설정을 묶는다.

수집기는 지금처럼 환경변수와 Secrets Manager JSON(`gapzero/security-connectors`,
`gapzero/wazuh-connector`)에서 키를 읽는다. 이 목록은 그 키 80여 개를 카드 13개로 묶고,
각 키를 사람 말로 설명하고, 비밀인지·필수인지·기본값·형식·자동 발견 방법을 적는다.
여는 통제는 `live.CONTROL_PROFILES`의 선언 원천에서 계산하므로 손으로 세지 않는다.

`deployment=True` 키는 배포 환경에서만 정해진다(화면에서 바꾸지 않는다).
`WAZUH_` 로 시작하는 키는 Wazuh 비밀에, 나머지는 보안 커넥터 비밀에 저장된다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from gapzero.verification.connectors.runtime_settings import store_for

ROLE_NAME = "GapZer0Collector"
ROLE_ARN = re.compile(r"^arn:aws[a-z-]*:iam::(\d{12}):role/[\w+=,.@/-]{1,128}$")
UUID = r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
HTTPS = r"^https://[^\s\"'<>]{3,500}$"
S3_URI = r"^s3://[a-z0-9][a-z0-9.\-]{1,61}[a-z0-9]/\S{1,900}$"
S3_PREFIX = r"^[\w\-./]{1,512}/$"


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    help: str
    kind: str = "text"  # text | url | secret | number | pem | json | list | csv | generated
    required: bool = False
    advanced: bool = False
    default: str = ""
    example: str = ""
    pattern: str | None = None
    discover: str | None = None
    one_of: str | None = None
    deployment: bool = False
    group: str = ""

    @property
    def secret(self) -> bool:
        return self.kind == "secret"

    @property
    def store(self) -> str:
        """The secret this key belongs to; ``State.store_for`` falls back to ``security`` when that one is absent."""
        return store_for(self.key)


@dataclass(frozen=True)
class System:
    id: str
    name: str
    technical: str
    summary: str
    sources: tuple[str, ...]
    fields: tuple[Field, ...]
    prerequisites: tuple[str, ...] = ()
    permissions: tuple[str, ...] = ()
    docs: tuple[tuple[str, str], ...] = ()
    needs: tuple[str, ...] = ()
    order: int = 99
    extra: dict[str, Any] = field(default_factory=dict)

    def field(self, key: str) -> Field | None:
        return next((item for item in self.fields if item.key == key), None)

    @property
    def editable(self) -> tuple[Field, ...]:
        return tuple(item for item in self.fields if not item.deployment and item.kind != "generated")


def _f(key: str, label: str, help: str, **kwargs: Any) -> Field:  # noqa: A002 - mirrors the dataclass field
    return Field(key=key, label=label, help=help, **kwargs)


SYSTEMS: tuple[System, ...] = (
    System(
        id="aws", name="AWS 클라우드", technical="AWS (IAM·EC2·VPC·S3·CloudTrail·CloudWatch)", order=1,
        summary="서버 방화벽 규칙, 네트워크 출입 규칙, 계정·접속 키, 파일 저장소 공개 여부, 활동 기록을 읽어요.",
        sources=("AWS S3 API", "AWS EC2 Security Groups", "AWS VPC Network ACLs", "AWS VPC Route Tables", "AWS VPC Flow Logs",
                 "AWS EC2 Network ACL", "AWS EC2 · NetBox", "AWS IAM Credential Report", "AWS IAM Credentials", "AWS IAM User Tags",
                 "AWS CloudTrail", "CloudWatch Logs Insights"),
        prerequisites=("읽을 AWS 계정에서 '클릭 한 번 역할 만들기'를 눌러 읽기 전용 역할을 만들어요. 만든 뒤 계정 ID만 넣으면 돼요.",
                       "역할 없이 비워 두면 GapZer0 실행 역할의 좁은 권한으로 GapZer0가 돌아가는 계정의 일부만 읽어요."),
        permissions=("arn:aws:iam::aws:policy/SecurityAudit (AWS 관리형 읽기 전용 정책)",
                     "logs:StartQuery, logs:GetQueryResults (네트워크 통신 기록 조회)",
                     "iam:GenerateCredentialReport, iam:GetCredentialReport (계정 보고서)"),
        docs=(("외부 ID로 역할을 안전하게 빌려 주기", "https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_common-scenarios_third-party.html"),),
        fields=(
            _f("AWS_TARGET_ROLE_ARN", "다른 계정 읽기 역할(ARN)", "클릭 한 번으로 만든 역할(GapZer0Collector)이면 12자리 계정 ID만 넣어요. GapZer0는 이 이름의 역할만 빌릴 수 있어요(배포에서 따로 허용한 역할 제외). 비우면 GapZer0 실행 역할로 읽어요.",
               pattern=ROLE_ARN.pattern, example="arn:aws:iam::123456789012:role/GapZer0Collector"),
            _f("AWS_TARGET_ROLE_EXTERNAL_ID", "역할 확인값(External ID)", "GapZer0가 만들어 둔 값이에요. 역할을 만들 때 자동으로 들어가요.",
               kind="generated"),
            _f("AWS_ASSET_SCOPE", "자산 범위 태그 값", "자산 대장 대조(AST-E-01)가 볼 서버를 gapzero:asset-scope 태그 값으로 좁혀요.", advanced=True),
            _f("IEM_C01_CONSOLE_LOGIN_REGIONS", "콘솔 로그인 기록을 볼 리전", "목록에서 고르면 돼요. 비우면 기본 리전만 봐요.", kind="list",
               advanced=True, discover="aws_regions"),
            _f("IEM_C01_IDENTITY_CENTER_REGIONS", "IAM Identity Center 리전", "Identity Center가 있는 리전이에요.", kind="list", advanced=True,
               discover="aws_regions"),
            _f("IEM_C01_MIN_ALERT_LEVEL", "최소 경보 수준", "이 수준 이상의 경보만 활동 기록과 맞춰 봐요.", kind="number", advanced=True),
            _f("IEM_C04_AWS_FLOW_LOG_GROUPS", "네트워크 통신 기록 로그 그룹", "VPC Flow Logs가 쌓이는 CloudWatch 로그 그룹이에요. 목록에서 고르면 돼요.",
               kind="list", advanced=True, discover="aws_log_groups"),
            _f("IEM_C04_MAX_LOG_AGE_MINUTES", "로그 허용 지연(분)", "로그가 이보다 늦으면 제때 들어오지 않은 것으로 봐요.", kind="number", advanced=True),
            _f("IEM_C04_REJECT_FLOW_THRESHOLD", "차단 통신 기준", "차단된 통신이 이보다 많으면 살펴볼 대상으로 봐요.", kind="number", advanced=True),
            _f("AWS_REGION", "기본 리전", "배포할 때 정해져요.", deployment=True),
        ),
    ),
    System(
        id="entra", name="직원 계정(Microsoft Entra ID)", technical="Microsoft Entra ID · Microsoft Graph", order=2,
        summary="직원 계정 목록, 로그인 수단(다중 인증), 관리 작업과 로그인 기록을 읽어요.",
        sources=("Microsoft Graph", "Microsoft Graph Users", "Microsoft Graph Applications"),
        prerequisites=("Entra 관리 센터에서 GapZer0용 앱을 등록하고 읽기 권한에 관리자 동의를 해요. 아래 명령 한 줄이면 앱 ID·비밀값·테넌트가 JSON으로 나와요.",
                       "나온 JSON을 그대로 붙여 넣으면 칸이 채워져요."),
        permissions=("Microsoft Graph 응용 프로그램 권한: User.Read.All, Directory.Read.All, AuditLog.Read.All, Policy.Read.All, "
                     "UserAuthenticationMethod.Read.All, Application.Read.All (모두 읽기 전용)",
                     "az ad sp create-for-rbac --name gapzero-collector --years 1   # 출력 JSON을 붙여 넣으세요"),
        docs=(("앱 등록과 관리자 동의", "https://learn.microsoft.com/entra/identity-platform/v2-admin-consent"),),
        fields=(
            _f("ENTRA_TENANT_ID", "조직(테넌트) ID", "회사 도메인을 넣고 '도메인으로 찾기'를 누르면 채워져요.", required=True, pattern=UUID),
            _f("ENTRA_CLIENT_ID", "앱 ID", "등록한 앱의 '애플리케이션(클라이언트) ID'예요.", required=True, pattern=UUID),
            _f("ENTRA_CLIENT_SECRET", "앱 비밀값", "비밀값의 'ID'가 아니라 '값'을 넣어요. 저장하면 다시 보이지 않아요.", kind="secret", required=True),
            _f("GRAPH_API_URL", "Microsoft Graph 주소", "보통 바꾸지 않아요. 바꾼다면 끝의 /v1.0까지 넣어요.", kind="url", advanced=True,
               default="https://graph.microsoft.com/v1.0", pattern=HTTPS),
            _f("IAM_C02_CA_APPROVED_EXCLUSIONS", "조건부 액세스 승인 예외", "다중 인증에서 빼도 된다고 승인한 계정·그룹 ID 목록이에요.", kind="list",
               advanced=True),
            _f("IEM_C05_APPROVED_ACTORS", "승인된 관리 작업자", "중요한 디렉터리 변경을 해도 되는 계정 목록이에요.", kind="list", advanced=True),
            _f("IEM_C07_MAX_EVENT_AGE_HOURS", "로그 허용 지연(시간)", "로그인 기록이 이보다 늦으면 제때 들어오지 않은 것으로 봐요.", kind="number",
               advanced=True, default="24"),
        ),
    ),
    System(
        id="github", name="코드 저장소(GitHub)", technical="GitHub REST API", order=3,
        summary="기본 브랜치 보호, 코드 검토, 자동 검사 결과, 조직 구성원을 읽어요.",
        sources=("GitHub REST API", "GitHub Pull Requests", "GitHub Actions", "GitHub Organization Members", "CI security artifacts"),
        prerequisites=("GitHub에서 읽기 전용 토큰(fine-grained)을 만들어요. 토큰을 넣으면 조직과 저장소는 목록에서 고르면 돼요.",),
        permissions=("Repository: Metadata, Contents, Administration, Actions, Pull requests, Code scanning alerts, Secret scanning alerts, "
                     "Dependabot alerts — 모두 Read-only",
                     "Organization: Members — Read-only"),
        docs=(("fine-grained 토큰 만들기", "https://docs.github.com/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens"),),
        fields=(
            _f("GITHUB_TOKEN", "읽기 전용 토큰", "저장하면 다시 보이지 않아요.", kind="secret", required=True),
            _f("GITHUB_OWNER", "조직", "토큰을 넣은 뒤 목록에서 골라요.", required=True, discover="github_owners", pattern=r"^[A-Za-z0-9-]{1,39}$"),
            _f("GITHUB_REPOSITORY", "저장소", "조직을 고른 뒤 목록에서 골라요.", required=True, discover="github_repos", pattern=r"^[A-Za-z0-9_.-]{1,100}$"),
        ),
    ),
    System(
        id="wazuh", name="서버 보안 감시(Wazuh)", technical="Wazuh Manager API · Wazuh Indexer", order=4,
        summary="서버에 설치된 프로그램·열린 포트, 중요 파일 변경, 보안 경보를 읽어요.",
        sources=("Wazuh", "Wazuh Agents", "Wazuh Syscheck", "Wazuh Syscollector", "Wazuh Indexer"),
        prerequisites=("GapZer0가 함께 배포한 Wazuh라면 노드가 이 값을 이미 채워 둬요. '연결됨'이면 할 일이 없어요.",
                       "직접 운영하는 Wazuh라면 읽기 전용 API 계정과 Indexer 계정을 만들어요."),
        permissions=("Wazuh API: readonly 역할", "Wazuh Indexer: wazuh-alerts-* 읽기"),
        fields=(
            _f("WAZUH_API_URL", "관리 서버 주소", "https로 시작하고 보통 :55000 포트예요.", kind="url", required=True, pattern=HTTPS,
               example="https://wazuh.example.internal:55000"),
            _f("WAZUH_API_USERNAME", "관리 서버 계정", "", required=True),
            _f("WAZUH_API_PASSWORD", "관리 서버 비밀번호", "저장하면 다시 보이지 않아요.", kind="secret", required=True),
            _f("WAZUH_INDEXER_URL", "경보 저장소 주소", "https로 시작하고 보통 :9200 포트예요.", kind="url", required=True, pattern=HTTPS,
               example="https://wazuh.example.internal:9200"),
            _f("WAZUH_INDEXER_USERNAME", "경보 저장소 계정", "", required=True),
            _f("WAZUH_INDEXER_PASSWORD", "경보 저장소 비밀번호", "저장하면 다시 보이지 않아요.", kind="secret", required=True),
            _f("WAZUH_CA_BUNDLE", "관리 서버 인증서 묶음", "사내 인증서를 쓰면 PEM을 붙여 넣어요. 연결 테스트에서 인증서 오류가 날 때만 필요해요.",
               kind="pem", advanced=True),
            _f("WAZUH_INDEXER_CA_BUNDLE", "경보 저장소 인증서 묶음", "사내 인증서를 쓰면 PEM을 붙여 넣어요.", kind="pem", advanced=True),
            _f("WAZUH_SCF_C_02_POLICY_JSON", "보안 설정 승인 기준선(SCF-C-02)", "허용 프로그램과 파일 변경 검사 기준이에요.", kind="json", advanced=True),
            _f("IEM_C06_MIN_RULE_LEVEL", "최소 경보 수준", "이 수준 이상의 경보만 살펴봐요.", kind="number", advanced=True, default="12"),
        ),
    ),
    System(
        id="google_drive", name="증적 문서함(Google Drive)", technical="Google Drive · Google Sheets", order=5,
        summary="인원 대장, 변경·예외 대장, 백업 시험 같은 관리대장과 증적 문서를 읽어요.",
        sources=("Google Drive", "Google Drive Files", "Google Drive personnel", "Google Drive 변경·예외 대장",
                 "Google Drive 도입·공급자·HW 검사 기록", "CI 서명/해시·SBOM 검증 보고서", "GitHub·ECR 배포 증적", "GitHub·운영 시스템 실행 증적",
                 "CTI·NetBox·취약점 증적", "Wazuh·분석 기록", "승인 규칙·개선 검토 기록"),
        prerequisites=("아래 서비스 계정 이메일에 증적 폴더를 '뷰어'로 공유해요.", "폴더 주소를 붙여 넣으면 폴더 ID가 채워지고, 대장 파일을 찾아 보여 줘요."),
        permissions=("Google Drive 폴더 공유: 뷰어",),
        extra={"service_account_hint": True},
        fields=(
            _f("GOOGLE_DRIVE_EVIDENCE_FOLDER_ID", "증적 폴더", "폴더 주소(https://drive.google.com/drive/folders/…)를 붙여 넣어도 돼요.", required=True,
               pattern=r"^[A-Za-z0-9_-]{10,200}$"),
            _f("GOOGLE_SHEETS_TARGETS_JSON", "읽을 대장 목록", "비우면 GapZer0 기본 목록을 써요.", kind="json", advanced=True),
            _f("S3_EXPORT_MAX_AGE_HOURS", "내보낸 대장 허용 시간", "대장 사본이 이보다 오래되면 판정에 쓰지 않아요.", kind="number", advanced=True,
               default="48"),
            _f("GOOGLE_APPLICATION_CREDENTIALS", "Google 연결 설정 파일", "배포 이미지에 들어 있어요(비밀 키 없음).", deployment=True),
        ),
    ),
    System(
        id="netbox", name="네트워크 자산 대장(NetBox)", technical="NetBox REST API", order=6,
        summary="승인된 네트워크 구성(기준선)과 서버 목록, 출입문 등록 정보를 읽어요.",
        sources=("NetBox Config Context", "AWS EC2 · NetBox", "NetBox"),
        prerequisites=("NetBox에서 쓰기 권한을 끈 읽기 전용 토큰을 만들어요.", "주소와 토큰을 넣으면 기준선과 테넌트는 목록에서 고르면 돼요."),
        permissions=("NetBox API 토큰: Write enabled 끔(읽기 전용)",),
        fields=(
            _f("NETBOX_API_URL", "NetBox 주소", "https로 시작하는 NetBox 주소예요.", kind="url", required=True, pattern=HTTPS,
               example="https://netbox.example.internal"),
            _f("NETBOX_API_TOKEN", "읽기 전용 토큰", "저장하면 다시 보이지 않아요.", kind="secret", required=True),
            _f("NETBOX_NETWORK_BASELINE_CONTEXT_ID", "네트워크 기준선", "승인된 네트워크 구성을 적어 둔 Config Context를 목록에서 골라요.", required=True,
               discover="netbox_contexts", pattern=r"^[1-9][0-9]{0,9}$"),
            _f("NETBOX_VM_TENANT_SLUG", "서버 테넌트", "자산 대장 대조에 쓸 테넌트를 목록에서 골라요.", discover="netbox_tenants",
               pattern=r"^[a-z0-9_-]{1,100}$"),
            _f("NETBOX_CA_BUNDLE", "인증서 묶음", "사내 인증서를 쓰면 PEM을 붙여 넣어요. 연결 테스트에서 인증서 오류가 날 때만 필요해요.", kind="pem",
               advanced=True),
        ),
    ),
    System(
        id="scanner_reports", name="취약점 점검 보고서", technical="Prowler · Greenbone · Trivy 보고서(S3)", order=7,
        summary="정기 점검 도구가 남긴 보고서를 증적 버킷에서 읽어요.",
        sources=("Prowler OSS", "Greenbone", "Trivy", "Trivy image scan", "Trivy secret scan"),
        prerequisites=("점검 도구가 보고서를 GapZer0 증적 버킷에 올리도록 해요. 기본 폴더를 쓰면 입력할 것이 없어요.",),
        permissions=("GapZer0 실행 역할: 증적 버킷의 보고서 폴더 읽기(이미 있음)",),
        fields=(
            _f("PROWLER_REPORT_S3_PREFIX", "Prowler 보고서 폴더", "비우면 기본 폴더를 써요.", group="Prowler", default="exports/prowler/chibbo/",
               pattern=S3_PREFIX),
            _f("PROWLER_REPORT_S3_URI", "Prowler 보고서 파일", "폴더 대신 파일 하나를 지정할 때만 넣어요.", group="Prowler", advanced=True, pattern=S3_URI),
            _f("PROWLER_REPORT_MAX_AGE_HOURS", "Prowler 허용 시간", "보고서가 이보다 오래되면 판정에 쓰지 않아요.", kind="number", group="Prowler",
               advanced=True, default="48"),
            _f("GREENBONE_REPORT_MANIFEST_S3_URI", "Greenbone 보고서 목록 파일", "s3://버킷/경로 형식이에요.", group="Greenbone", required=True,
               pattern=S3_URI),
            _f("GREENBONE_REPORT_MAX_AGE_DAYS", "Greenbone 허용 일수", "", kind="number", group="Greenbone", advanced=True, default="30"),
            _f("TRIVY_REPORT_S3_URI", "운영체제 지원 기간 보고서", "Trivy 이미지 보고서(s3://…)예요.", group="Trivy", required=True, pattern=S3_URI),
            _f("TVM_C01_TRIVY_REPORT_S3_URI", "배포 이미지 취약점 보고서", "", group="Trivy", required=True, pattern=S3_URI),
            _f("TVM_C01_TRIVY_EXPECTED_REPOSITORY", "보고서가 나와야 할 저장소", "", group="Trivy", advanced=True),
            _f("TVM_C01_TRIVY_MAX_AGE_HOURS", "이미지 보고서 허용 시간", "", kind="number", group="Trivy", advanced=True, default="48"),
            _f("TRIVY_SECRET_REPORT_S3_URI", "비밀값 검사 보고서(S3)", "S3 위치나 https 주소 중 하나만 넣어요.", group="Trivy", one_of="trivy_secret",
               pattern=S3_URI),
            _f("TRIVY_SECRET_REPORT_URL", "비밀값 검사 보고서(https)", "", kind="url", group="Trivy", one_of="trivy_secret", advanced=True,
               pattern=HTTPS),
            _f("TRIVY_SECRET_REPORT_MAX_AGE_HOURS", "비밀값 보고서 허용 시간", "", kind="number", group="Trivy", advanced=True, default="192"),
            _f("EVIDENCE_BUCKET", "증적 버킷", "배포할 때 정해져요.", deployment=True),
        ),
    ),
    System(
        id="aws_backup", name="AWS 백업", technical="AWS Backup", order=8,
        summary="백업돼야 할 자원이 정해진 시간 안에 백업됐는지 읽어요.",
        sources=("AWS Backup",), needs=("aws",),
        prerequisites=("AWS 클라우드 연결을 먼저 해요. 같은 역할로 읽어요.",),
        permissions=("backup:ListProtectedResources, backup:ListBackupJobs (SecurityAudit에 포함)",),
        fields=(
            _f("CONTINUITY_EXPECTED_ASSETS", "백업돼야 할 자원", "목록에서 골라요.", kind="list", required=True, discover="aws_backup_resources"),
            _f("CONTINUITY_RPO_HOURS", "허용 손실 시간(시간)", "사고 때 잃어도 되는 데이터의 최대 시간이에요(예: 24).", kind="number", required=True),
        ),
    ),
    System(
        id="azure_backup", name="Azure 백업", technical="Azure Backup (Recovery Services)", order=12,
        summary="Azure 백업 보관소의 보호 자원과 마지막 백업 시각을 읽어요.",
        sources=("Azure Backup",),
        prerequisites=("Azure에서 앱을 등록하고 백업 보관소에 'Backup Reader' 역할을 줘요. 명령 결과 JSON을 붙여 넣으면 칸이 채워져요.",),
        permissions=("Azure RBAC: Backup Reader (보관소 범위)",
                     "az ad sp create-for-rbac --name gapzero-backup-reader --role \"Backup Reader\" --scopes <보관소 리소스 ID>"),
        fields=(
            _f("AZURE_BACKUP_TENANT_ID", "조직(테넌트) ID", "회사 도메인으로 찾을 수 있어요.", required=True, pattern=UUID),
            _f("AZURE_BACKUP_CLIENT_ID", "앱 ID", "", required=True, pattern=UUID),
            _f("AZURE_BACKUP_CLIENT_SECRET", "앱 비밀값", "저장하면 다시 보이지 않아요.", kind="secret", required=True),
            _f("AZURE_BACKUP_VAULT_RESOURCE_ID", "백업 보관소", "앱 정보를 넣은 뒤 목록에서 골라요.", required=True, discover="azure_vaults",
               pattern=r"^/subscriptions/[^/]+/resourceGroups/[^/]+/providers/Microsoft\.RecoveryServices/vaults/[^/]+$"),
            _f("CONTINUITY_EXPECTED_AZURE_ASSETS", "백업돼야 할 Azure 자원", "자원 ID 목록이에요.", kind="list", advanced=True),
            _f("CONTINUITY_RPO_HOURS", "허용 손실 시간(시간)", "AWS 백업과 같은 값을 써요.", kind="number", required=True),
        ),
    ),
    System(
        id="dependency_track", name="외부 부품 취약점 관리(Dependency-Track)", technical="OWASP Dependency-Track", order=9,
        summary="우리 소프트웨어가 쓰는 외부 부품 목록과 그 취약점, 분석 시점을 읽어요.",
        sources=("Dependency-Track",),
        prerequisites=("Dependency-Track에서 VIEW_PORTFOLIO·VIEW_VULNERABILITY 권한만 가진 팀의 API 키를 만들어요.",),
        permissions=("Dependency-Track 팀 권한: VIEW_PORTFOLIO, VIEW_VULNERABILITY", "부품 목록 업로드 키(선택): BOM_UPLOAD"),
        fields=(
            _f("DEPENDENCY_TRACK_URL", "Dependency-Track 주소", "", kind="url", required=True, pattern=HTTPS),
            _f("DEPENDENCY_TRACK_API_KEY", "API 키", "저장하면 다시 보이지 않아요.", kind="secret", required=True),
            _f("DEPENDENCY_TRACK_PROJECT_UUID", "프로젝트", "키를 넣은 뒤 목록에서 골라요.", required=True, discover="dtrack_projects", pattern=UUID),
            _f("DEPENDENCY_TRACK_CA_BUNDLE", "인증서 묶음", "사내 인증서를 쓸 때만 PEM을 붙여 넣어요.", kind="pem", advanced=True),
            _f("DEPENDENCY_TRACK_MIN_COVERAGE", "최소 분석 비율", "0.5~1.0", kind="number", advanced=True, default="0.95"),
            _f("DEPENDENCY_TRACK_MAX_BOM_AGE_DAYS", "부품 목록 허용 일수", "", kind="number", advanced=True, default="30"),
            _f("DEPENDENCY_TRACK_MAX_ANALYSIS_AGE_DAYS", "분석 허용 일수", "", kind="number", advanced=True, default="7"),
            _f("DEPENDENCY_TRACK_BOM_UPLOAD_API_KEY", "부품 목록 업로드 키", "작업자가 부품 목록을 올릴 때만 써요.", kind="secret", advanced=True),
            _f("DEPENDENCY_TRACK_SBOM_S3_URI", "부품 목록 위치", "s3://… 형식이에요.", advanced=True, pattern=S3_URI),
            _f("DEPENDENCY_TRACK_COMPONENT_LIMIT", "한 번에 읽을 부품 수", "배포할 때 정해져요.", deployment=True),
            _f("DEPENDENCY_TRACK_FINDING_LIMIT", "한 번에 읽을 취약점 수", "배포할 때 정해져요.", deployment=True),
        ),
    ),
    System(
        id="osm", name="악성 패키지 확인(OpenSourceMalware)", technical="OpenSourceMalware API", order=10,
        summary="외부 부품 중 악성으로 알려진 패키지가 있는지 확인해요.",
        sources=("OpenSourceMalware",), needs=("dependency_track",),
        prerequisites=("Dependency-Track 연결을 먼저 해요. 부품 목록을 거기서 가져와요.", "OpenSourceMalware에서 API 키를 발급받아요."),
        fields=(
            _f("OSM_API_KEY", "API 키", "저장하면 다시 보이지 않아요.", kind="secret", required=True),
            _f("OSM_PACKAGE_LIMIT", "한 번에 확인할 패키지 수", "배포할 때 정해져요.", deployment=True),
        ),
    ),
    System(
        id="scorecard", name="오픈소스 보안 점수(OpenSSF Scorecard)", technical="OpenSSF Scorecard API", order=11,
        summary="우리가 쓰는 공개 저장소들의 보안 관리 점수를 읽어요. 키가 필요 없어요.",
        sources=("OpenSSF Scorecard",),
        prerequisites=("확인할 공개 저장소를 고르면 돼요. GitHub를 연결해 두면 목록에서 고를 수 있어요.",),
        fields=(
            _f("SCORECARD_REPOSITORIES", "확인할 저장소", "owner/repo 형식이에요.", kind="csv", required=True, discover="github_repo_names"),
            _f("SCORECARD_MIN_SCORE", "최소 점수", "이 점수보다 낮으면 실패로 봐요.", kind="number", advanced=True, default="5.0"),
        ),
    ),
    System(
        id="thingsboard", name="출입문 신호(ThingsBoard)", technical="ThingsBoard API", order=13,
        summary="출입문 장치의 열림·잠김 신호와 NetBox 출입문 등록 정보를 맞춰 봐요.",
        sources=("ThingsBoard simulator",), needs=("netbox",),
        prerequisites=("NetBox 연결을 먼저 해요. 출입문 등록 정보를 거기서 읽어요.", "ThingsBoard에서 읽기용 API 키를 만들어요."),
        fields=(
            _f("THINGSBOARD_API_URL", "ThingsBoard 주소", "", kind="url", required=True, pattern=HTTPS),
            _f("THINGSBOARD_API_KEY", "API 키", "저장하면 다시 보이지 않아요.", kind="secret", one_of="thingsboard_auth"),
            _f("THINGSBOARD_API_TOKEN", "로그인 토큰(JWT)", "API 키를 쓸 수 없을 때만 넣어요.", kind="secret", one_of="thingsboard_auth", advanced=True),
            _f("PHYSICAL_DOOR_BINDINGS_JSON", "출입문과 장치 짝", "NetBox 출입문과 ThingsBoard 장치를 짝지은 목록이에요.", kind="json", required=True),
            _f("PHYSICAL_DOOR_TELEMETRY_MAX_AGE_MINUTES", "신호 허용 시간(분)", "", kind="number", advanced=True, default="15"),
            _f("THINGSBOARD_CA_BUNDLE", "인증서 묶음", "사내 인증서를 쓸 때만 PEM을 붙여 넣어요.", kind="pem", advanced=True),
        ),
    ),
)


@lru_cache(maxsize=1)
def by_id() -> dict[str, System]:
    return {system.id: system for system in SYSTEMS}


def get(system_id: str) -> System | None:
    return by_id().get(system_id)


def all_keys() -> set[str]:
    return {item.key for system in SYSTEMS for item in system.fields}


@lru_cache(maxsize=1)
def control_map() -> dict[str, tuple[str, ...]]:
    """Controls each connection automates, from the published verification plan's declared sources."""

    from gapzero.verification import live

    out: dict[str, set[str]] = {system.id: set() for system in SYSTEMS}
    for control_key, profile in live.CONTROL_PROFILES.items():
        declared = {source.source for source in profile.required_sources}
        for system in SYSTEMS:
            if declared & set(system.sources):
                out[system.id].add(control_key)
    return {key: tuple(sorted(value)) for key, value in out.items()}


def all_controls() -> tuple[str, ...]:
    from gapzero.verification import live

    return tuple(sorted(live.CONTROL_PROFILES))


def role_arn_for(account_or_arn: str) -> str | None:
    """A 12-digit account ID becomes the fixed GapZer0 role's ARN; a full role ARN is kept."""

    value = (account_or_arn or "").strip()
    if re.fullmatch(r"\d{12}", value):
        return f"arn:aws:iam::{value}:role/{ROLE_NAME}"
    return value if ROLE_ARN.match(value) else None


@lru_cache(maxsize=1)
def control_systems() -> dict[str, tuple[str, ...]]:
    """For each control, the connections it needs (all of them must be connected for it to run on its own)."""

    out: dict[str, set[str]] = {}
    for system_id, controls in control_map().items():
        for control in controls:
            out.setdefault(control, set()).add(system_id)
    order = {system.id: system.order for system in SYSTEMS}
    return {key: tuple(sorted(value, key=order.get)) for key, value in sorted(out.items())}
