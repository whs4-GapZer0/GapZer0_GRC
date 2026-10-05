/** Presentation only: original references stay intact for audit and navigation. */
export type SourceReferenceContext = { source?: string; label?: string };

const namedReferences: Record<string, string> = {
  "evidence:prowler-import": "Prowler 보안 점검 보고서",
  "github-actions:app-e-01-evidence": "CI 보안 검사 산출물",
  "s3:ListBuckets": "S3 버킷 목록",
  "s3:GetObject": "S3 보관 파일",
  "iam:GenerateCredentialReport": "IAM 인증정보 보고서",
  "iam:GetCredentialReport": "IAM 인증정보 보고서",
  "iam:ListUserTags": "IAM 계정 소유자 정보",
  "iam:ListAccessKeys": "IAM 액세스 키 목록",
  "iam:ListServiceSpecificCredentials": "IAM 서비스 인증정보",
  "iam:ListSSHPublicKeys": "IAM SSH 공개 키",
  "iam:ListSigningCertificates": "IAM 서명 인증서",
  "ec2:DescribeSecurityGroups": "EC2 보안 그룹 설정",
  "ec2:DescribeNetworkAcls": "VPC 네트워크 접근 규칙",
  "ec2:DescribeRouteTables": "VPC 라우팅 설정",
  "ec2:DescribeFlowLogs": "VPC 트래픽 로그 설정",
  "backup:ListProtectedResources": "백업 보호 대상 목록",
  "cloudtrail:LookupEvents": "CloudTrail 감사 이벤트",
  "logs:StartQuery": "CloudWatch 로그 분석",
  "wazuh-alerts-*/_search": "Wazuh 보안 경고 기록",
  "Microsoft.RecoveryServices/vaults/backupProtectedItems": "Azure 백업 보호 대상",
};

const pathLabels: Array<[RegExp, string]> = [
  [/^\/users(?:\?|\/|$)/i, "사용자 계정 정보"],
  [/userRegistrationDetails/i, "MFA 등록 현황"],
  [/conditionalAccess\/policies/i, "조건부 접근 정책"],
  [/^\/applications(?:\?|\/|$)/i, "애플리케이션 등록 정보"],
  [/auditLogs\/signIns/i, "로그인·계정 변경 기록"],
  [/auditLogs\/directoryAudits/i, "계정 변경 감사 기록"],
  [/^\/directoryRoles/i, "관리자 역할 목록"],
  [/^\/agents(?:\?|\/|$)/i, "Wazuh 에이전트 정보"],
  [/^\/syscheck\//i, "파일 무결성 검사 기록"],
  [/^\/syscollector\/.+\/packages/i, "설치된 소프트웨어 목록"],
  [/\/extras\/config-contexts\//i, "NetBox 승인 기준선"],
  [/\/virtualization\/virtual-machines\//i, "NetBox 가상머신 정보"],
  [/\/dcim\/devices\//i, "NetBox 장비 정보"],
  [/\/plugins\/telemetry\//i, "장비 센서 측정 기록"],
  [/\/finding\/project\//i, "프로젝트 취약점 점검 결과"],
  [/^\/drive\/v3\/files/i, "Google Drive 파일 목록"],
  [/^\/orgs\/.+\/members/i, "GitHub 조직 구성원"],
  [/^\/repos\/.+\/pulls/i, "GitHub 변경 요청"],
  [/^\/repos\/.+\/actions\/runs/i, "GitHub CI 실행 기록"],
  [/^\/repos\//i, "GitHub 저장소 정보"],
  [/securityscorecards\.dev\/projects/i, "오픈소스 보안 평가"],
  [/opensourcemalware\.com\/functions/i, "오픈소스 악성 패키지 검사"],
];

const resourceLabels: Record<string, string> = {
  "netbox:config-context": "NetBox 승인 기준선",
  "netbox:virtual-machine": "NetBox 가상머신",
  "netbox:device": "NetBox 장비",
  "ec2:security-group": "EC2 보안 그룹",
  "ec2:network-acl": "VPC 네트워크 접근 규칙",
  "ec2:route-table": "VPC 라우팅 테이블",
  "tb:alarm": "ThingsBoard 알림",
  "wazuh:agent": "Wazuh 에이전트",
};

function decode(value: string) {
  try { return decodeURIComponent(value); } catch { return value; }
}

export function externalReferenceUrl(reference: string | null | undefined): string | null {
  if (!reference || /\s/.test(reference.trim())) return null;
  try {
    const url = new URL(reference.trim());
    return url.protocol === "https:" && !url.username && !url.password ? reference.trim() : null;
  } catch { return null; }
}

function webLabel(url: URL, source?: string) {
  const host = url.hostname;
  const parts = url.pathname.split("/").filter(Boolean).map(decode);
  const location = new URLSearchParams(url.hash.slice(1)).get("range");
  const suffix = location ? ` · ${location}` : "";
  if (host === "docs.google.com") {
    const kind = parts[0] === "spreadsheets" ? "Google Sheets 관리대장" : parts[0] === "document" ? "Google 문서" : "Google Drive 문서";
    return kind + suffix;
  }
  if (host === "drive.google.com") return (url.pathname.includes("/folders/") ? "Google Drive 폴더" : "Google Drive 파일") + suffix;
  if (host === "github.com" || host === "api.github.com") {
    const repoParts = host === "api.github.com" && parts[0] === "repos" ? parts.slice(1) : parts;
    const repository = repoParts.slice(0, 2).join(" / ");
    if (repoParts[2] === "actions" && repoParts[3] === "runs") return `GitHub CI 실행${repoParts[4] ? ` #${repoParts[4]}` : ""} · ${repository}`;
    if (["pull", "pulls", "issues"].includes(repoParts[2])) return `GitHub ${repoParts[2] === "issues" ? "이슈" : "변경 요청"}${repoParts[3] ? ` #${repoParts[3]}` : ""} · ${repository}`;
    return `GitHub · ${repository || "조직 정보"}`;
  }
  if (host === "graph.microsoft.com") {
    const path = url.pathname.replace(/^\/(v1\.0|beta)/, "");
    return pathLabels.find(([pattern]) => pattern.test(path))?.[1] ?? "Microsoft Entra ID 조회 기록";
  }
  const file = parts.at(-1);
  if (file && /\.[a-z\d]{2,8}$/i.test(file)) return `${file}${suffix} · ${host}`;
  return `${source || "웹 문서"} · ${host}${suffix}`;
}

export function describeSourceReference(reference: string | null | undefined, context: SourceReferenceContext = {}) {
  const original = reference?.trim() ?? "";
  const href = externalReferenceUrl(original);
  let label = "출처 정보 없음";
  if (original) {
    if (/^https?:\/\//i.test(original)) {
      try { label = webLabel(new URL(original), context.source); }
      catch { label = "원본 주소 확인 필요"; }
    } else if (/^s3:\/\//i.test(original)) {
      const [bucket, ...key] = original.slice(5).split("/");
      const file = decode(key.join("/").split(/[?#]/)[0].split("/").at(-1) || "");
      label = file ? `S3 보관 파일 · ${file} · ${bucket}` : `S3 버킷 · ${bucket}`;
    } else if (namedReferences[original]) {
      label = namedReferences[original];
    } else if (/PROWLER_REPORT|exports\/prowler/i.test(original)) {
      label = "Prowler 보안 점검 보고서";
    } else if (/TRIVY_SECRET_REPORT/i.test(original)) {
      label = "Trivy 비밀정보 탐지 보고서";
    } else if (/TRIVY_REPORT/i.test(original)) {
      label = "Trivy 취약점 점검 보고서";
    } else if (/GREENBONE_REPORT|exports\/greenbone/i.test(original)) {
      label = "Greenbone 취약점 점검 보고서";
    } else if (original.startsWith("tvm_checks:")) {
      label = `${context.source || "취약점 관리"} · 대장 대조 기록`;
    } else {
      const resources = Object.entries(resourceLabels).find(([prefix]) => original === prefix || original.startsWith(prefix + "/"));
      const path = pathLabels.find(([pattern]) => pattern.test(original));
      const multiple = original.split(/[,|]\s*/).map(value => namedReferences[value]);
      if (resources) label = resources[1] + (original.includes("/") ? ` · ${decode(original.split("/").at(-1)!)}` : "");
      else if (path) label = path[1];
      else if (multiple.length > 1 && multiple.every(Boolean)) label = [...new Set(multiple)].join(" · ");
      else if (/^arn:/.test(original)) label = `AWS 리소스 · ${decode(original.split(":").at(-1) || "리소스 정보")}`;
      else if (/^[\w.-]+:|^\/|^[\w.-]+\.(?:com|dev)\//.test(original)) label = `${context.source || "원천 시스템"} · 조회 기록`;
      else label = original;
    }
  }
  return { label: context.label?.trim() || label, href, original, hasDetails: Boolean(original && (context.label?.trim() || label) !== original) };
}
