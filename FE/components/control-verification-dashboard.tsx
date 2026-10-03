"use client";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { InstanceControlVerification, LiveVerificationJudgment, LiveVerificationObservation, ManualVerificationChecklistItem } from "@/lib/api-types";
import { ManualEvidenceChecklist } from "@/components/live-test-review";
import { ReferenceLink, isExternalReference } from "@/components/reference-link";
import type { ReactNode } from "react";

type DomainKey = "governance" | "legal" | "hr" | "asset" | "continuity" | "protection" | "supplier" | "physical" | "iam" | "configuration" | "application" | "network" | "assurance" | "event" | "vulnerability";
type VerificationMode = "automatic" | "manual" | "hybrid";
type CycleCadence = "daily" | "weekly" | "monthly" | "quarterly" | "semiannual" | "annual" | "event" | "realtime" | "manual";

type ControlVerificationProfile = {
  mode: VerificationMode;
  schedule: string;
  sources: string;
  trigger?: string;
  cadence: CycleCadence;
};

// "운영 중"/"재시험 필요" describe a whole verification cycle; matrix cells use the other three.
type VerificationStatus = "통과" | "개선 필요" | "평가 불가" | "운영 중" | "재시험 필요";

const automaticControlProfiles: Record<string, Omit<ControlVerificationProfile, "mode">> = {
  "IAM-C-01": { schedule: "일일 대조", sources: "HRIS · Microsoft Entra ID · AWS IAM · GitHub", trigger: "퇴직·이동 발생 시 즉시 재검증", cadence: "daily" },
  "IAM-C-02": { schedule: "일일", sources: "Microsoft Entra ID · AWS IAM", trigger: "인증 정책 변경 시 즉시 재검증", cadence: "daily" },
  "IAM-E-01": { schedule: "일일", sources: "HRIS · Microsoft Entra ID", trigger: "입·이동·퇴직 발생 시 즉시 재검증", cadence: "daily" },
  "IAM-E-02": { schedule: "일일", sources: "Microsoft Graph Applications", cadence: "daily" },
  "SCF-C-01": { schedule: "일일", sources: "Prowler", trigger: "구성 변경 직후 재실행", cadence: "daily" },
  "SCF-C-02": { schedule: "일일", sources: "Wazuh", trigger: "패키지·파일 변경 시 재실행", cadence: "daily" },
  "APP-E-01": { schedule: "PR·빌드·릴리스마다 + 일일 경보 동기화", sources: "GitHub · Trivy · Semgrep · Syft · Dependency-Track", cadence: "event" },
  "SNS-C-01": { schedule: "일일", sources: "AWS Security Group · Azure NSG · Flow Logs", cadence: "daily" },
  "IEM-C-01": { schedule: "일 1회", sources: "Microsoft Graph · Wazuh", cadence: "daily" },
  "IEM-C-04": { schedule: "일일", sources: "CloudWatch Logs Insights · Azure Flow Logs", cadence: "daily" },
  "IEM-C-05": { schedule: "일일", sources: "Microsoft Graph Sign-ins · Directory Audits", cadence: "daily" },
  "IEM-C-06": { schedule: "일일", sources: "Wazuh API · Wazuh Indexer", cadence: "daily" },
  "IEM-C-07": { schedule: "일일", sources: "Microsoft Graph · Wazuh", cadence: "daily" },
  "TVM-C-01": { schedule: "CI/이미지 빌드마다 + Prowler 일일 + Greenbone 주간", sources: "Trivy · Prowler · Greenbone · Dependency-Track", cadence: "daily" },
  "HRS-C-01": { schedule: "월 1회 + 인사 이벤트 발생 시", sources: "HRIS · Microsoft Entra ID", cadence: "monthly" },
  "HRS-C-02": { schedule: "연 1회 + 신규 입사 시", sources: "학습관리시스템(LMS) · HRIS", cadence: "annual" },
  "CON-C-01": { schedule: "일 1회 + 월 1회 정책 준수 점검", sources: "AWS Backup · Azure Backup", cadence: "daily" },
  "INF-C-01": { schedule: "커밋·배포 시마다(CI 연동) + 주 1회 전체 스캔", sources: "Trivy secret report · Prowler import", cadence: "weekly" },
  "INF-E-01": { schedule: "일 1회", sources: "Prowler immutable evidence import", cadence: "daily" },
  "PHY-C-01": { schedule: "분기 + 인사 변경 시", sources: "NetBox · ThingsBoard 도어 시뮬레이터", cadence: "quarterly" },
  "SUP-C-06": { schedule: "월 1회", sources: "OpenSSF Scorecard · OpenSourceMalware", cadence: "monthly" },
  "AST-C-06": { schedule: "월 1회", sources: "취약점스캐너(Trivy)", trigger: "EOL 소프트웨어 발견 시 조치 확인", cadence: "monthly" },
  "AST-E-01": { schedule: "월 1회", sources: "AWS SG·NACL·Flow Logs · NetBox", trigger: "네트워크 구성 변경 시 즉시 재검증", cadence: "monthly" },
  // No collector exists yet for AST-C-01/AST-C-02: the matrix stays empty and only the manual review runs.
  "AST-C-01": { schedule: "자동 수집기 연동 전 · 분기 1회 수동 대조", sources: "자산 실사 기록 · (연동 전) 자동 탐지 소스 미정", cadence: "quarterly" },
  "AST-C-02": { schedule: "자동 수집기 연동 전 · 월 1회 수동 대조", sources: "소프트웨어 자산관리 기록 · (연동 전) 자동 탐지 소스 미정", cadence: "monthly" },
};

const hybridControlIds = new Set(["AST-C-01", "AST-C-02", "AST-C-06", "AST-E-01", "CON-C-01", "PHY-C-01"]);

export type ControlVerificationInput = {
  id: string;
  title: string;
  domain: string;
  frequency?: string;
  evidence?: string;
  assessmentQuestions?: string;
};

function resolveDomain(domain: string): DomainKey | null {
  const value = domain.toLowerCase();
  if (/(governance|거버넌스)/.test(value)) return "governance";
  if (/(legal|compliance|법률|컴플라이언스)/.test(value)) return "legal";
  if (/(human resource|인사)/.test(value)) return "hr";
  if (/(asset|자산)/.test(value)) return "asset";
  if (/(continuity|연속성)/.test(value)) return "continuity";
  if (/(information protection|정보보호(?! 보증)|데이터 보호)/.test(value)) return "protection";
  if (/(supplier|공급)/.test(value)) return "supplier";
  if (/(physical|물리)/.test(value)) return "physical";
  if (/(^iam$|identity|access|신원|접근)/.test(value)) return "iam";
  if (/(configuration|구성)/.test(value)) return "configuration";
  if (/(application|애플리케이션)/.test(value)) return "application";
  if (/(system|network|네트워크)/.test(value)) return "network";
  if (/(assurance|보증)/.test(value)) return "assurance";
  if (/(event|이벤트)/.test(value)) return "event";
  if (/(threat|vulnerability|위협|취약점)/.test(value)) return "vulnerability";
  return null;
}

const frequencySchedule: Record<string, string> = {
  daily: "일 1회",
  weekly: "주 1회",
  monthly: "월 1회",
  quarterly: "분기 1회",
  semiannual: "반기 1회",
  annual: "연 1회",
  event_driven: "이벤트 발생 시",
  ad_hoc: "수동 검토",
};

// Controls judged by the Google Sheets ledger rules have no hand-written profile:
// their mode comes from GET /verification's collection_mode, which the server
// resolves per instance control from the latest rule snapshot.
const ledgerRuleProfile: Omit<ControlVerificationProfile, "mode"> = { schedule: "일 1회 자동 판정", sources: "관리대장·문서 판정 규칙 (Google Sheets · Drive)", cadence: "daily" };

export function getControlVerificationProfile(controlId: string, frequency?: string, collectionMode?: CollectionMode): ControlVerificationProfile {
  const automatic = automaticControlProfiles[controlId];
  if (automatic) return { mode: hybridControlIds.has(controlId) || collectionMode === "hybrid_collection" ? "hybrid" : "automatic", ...automatic };
  if (collectionMode === "hybrid_collection") return { mode: "hybrid", ...ledgerRuleProfile };
  if (collectionMode === "automated_collection") return { mode: "automatic", ...ledgerRuleProfile };
  return { mode: "manual", schedule: frequencySchedule[frequency ?? ""] ?? "수동 · 담당자 필요 시", sources: "담당자 업로드", cadence: "manual" };
}

function VerificationBadge({ status }: { status: VerificationStatus }) {
  const variant = status === "개선 필요" || status === "재시험 필요" ? "destructive" : status === "통과" || status === "운영 중" ? "secondary" : "outline";
  return <Badge variant={variant}>{status}</Badge>;
}

// status is omitted for descriptive cells (e.g. which provider answered), which carry no judgment.
type MatrixCell = { value: string; source: string; status?: VerificationStatus; href?: string };
type CollectionMode = InstanceControlVerification["definition"]["collection_mode"];
type MatrixRow = { label: string; cells: MatrixCell[] };
type MatrixProblem = { rule: string; expected: string; source: string; target?: string; observed?: string };
type DetectedProblem = { target: string; values: Array<{ column: string; cell: MatrixCell }> };

function EvidenceMatrix({ columns, issuesFirst = true, problem, rows, title }: { columns: string[]; issuesFirst?: boolean; problem: MatrixProblem; rows: MatrixRow[]; title: string }) {
  const detectedProblems: DetectedProblem[] = rows.flatMap((row) => {
    const values = row.cells.flatMap((cell, index) => cell.status === "개선 필요" ? [{ column: columns[index], cell }] : []);
    return values.length > 0 ? [{ target: row.label, values }] : [];
  });

  const evidenceTable = <div className="w-full min-w-0 max-w-full overflow-x-auto rounded-lg border"><Table className="min-w-[46rem] table-fixed"><TableHeader className="bg-muted/50"><TableRow><TableHead className="w-40">대상</TableHead>{columns.map((column) => <TableHead key={column}>{column}</TableHead>)}</TableRow></TableHeader><TableBody>{rows.map((row) => <TableRow key={row.label}><TableCell className="whitespace-normal align-top font-medium [overflow-wrap:anywhere]">{row.label}</TableCell>{row.cells.map((cell, index) => <TableCell className="whitespace-normal align-top [overflow-wrap:anywhere]" key={`${row.label}-${columns[index]}`} title={`원본: ${cell.source}`}><p className="font-medium">{cell.value}</p><p className="mt-1 text-xs text-muted-foreground">원본: {cell.href ? <ReferenceLink reference={cell.href} /> : cell.source}</p>{cell.status ? <div className="mt-2"><VerificationBadge status={cell.status} /></div> : null}</TableCell>)}</TableRow>)}</TableBody></Table></div>;
  const detectedProblemTable = <div className="w-full min-w-0 max-w-full overflow-x-auto rounded-lg border"><div className="flex items-center justify-between border-b bg-muted/50 px-3 py-2"><p className="text-sm font-semibold">검출된 문제</p><Badge variant={detectedProblems.length > 0 ? "destructive" : "secondary"}>{detectedProblems.length}건</Badge></div>{detectedProblems.length > 0 ? <Table className="min-w-[46rem] table-fixed"><TableHeader><TableRow><TableHead className="w-40">대상</TableHead><TableHead>검출값</TableHead><TableHead>판정 기준</TableHead><TableHead>원본</TableHead></TableRow></TableHeader><TableBody>{detectedProblems.map((detected) => <TableRow key={detected.target}><TableCell className="whitespace-normal align-top font-medium [overflow-wrap:anywhere]">{detected.target}</TableCell><TableCell className="whitespace-normal align-top [overflow-wrap:anywhere]">{detected.values.map(({ column, cell }) => <p key={column}>{column}: {cell.value}</p>)}</TableCell><TableCell className="whitespace-normal align-top [overflow-wrap:anywhere]">{problem.rule}<br /><span className="text-muted-foreground">{problem.expected}</span></TableCell><TableCell className="whitespace-normal align-top [overflow-wrap:anywhere]">{detected.values.map(({ cell }) => cell.source).join(" · ")}</TableCell></TableRow>)}</TableBody></Table> : <p className="px-3 py-4 text-sm text-muted-foreground">현재 기준을 벗어난 대상이 없습니다.</p>}</div>;

  return <section className="min-w-0 max-w-full space-y-3"><div className="flex flex-wrap items-start justify-between gap-2"><div><p className="text-base font-semibold">{title}</p><p className="mt-1 text-sm text-muted-foreground">수집 원본과 판정값을 같은 행에서 대조합니다.</p></div><Badge variant="secondary">자동 수집</Badge></div>{issuesFirst ? <>{detectedProblemTable}{evidenceTable}</> : <>{evidenceTable}{detectedProblemTable}</>}</section>;
}

function IdentityVerificationBoard() {
  return <EvidenceMatrix columns={["HRIS 재직 상태", "Entra ID 계정", "AWS IAM 추가 인증", "GitHub 조직 소속"]} issuesFirst rows={[
    { label: "EMP-0142", cells: [{ value: "재직", source: "HRIS.employee_status", status: "통과" }, { value: "연결됨", source: "Entra.employeeId", status: "통과" }, { value: "등록됨", source: "IAM.mfa_active", status: "통과" }, { value: "소속", source: "GitHub.membership", status: "통과" }] },
    { label: "EMP-0189", cells: [{ value: "퇴직", source: "HRIS.employee_status", status: "통과" }, { value: "사용 중", source: "Entra.accountEnabled", status: "개선 필요" }, { value: "해당 없음", source: "IAM.user_name", status: "통과" }, { value: "소속", source: "GitHub.membership", status: "개선 필요" }] },
  ]} problem={{ rule: "퇴직자 계정 비활성화", target: "EMP-0189", observed: "Entra ID=사용 중 · GitHub=소속", expected: "퇴직 후 내부 SLA 내 비활성", source: "HRIS · Entra ID · GitHub" }} title="계정 연결 검증 매트릭스" />;
}

function MfaVerificationBoard() {
  return <EvidenceMatrix columns={["MFA 등록", "Conditional Access", "AWS IAM MFA"]} issuesFirst rows={[
    { label: "admin@demo.example", cells: [{ value: "등록됨", source: "Graph.isMfaRegistered", status: "통과" }, { value: "적용", source: "Graph.conditionalAccess.state", status: "통과" }, { value: "해당 없음", source: "IAM.user_name", status: "통과" }] },
    { label: "breakglass@demo.example", cells: [{ value: "미등록", source: "Graph.isMfaRegistered", status: "개선 필요" }, { value: "제외", source: "Graph.conditionalAccess.state", status: "개선 필요" }, { value: "해당 없음", source: "IAM.user_name", status: "통과" }] },
    { label: "aws-prod-admin", cells: [{ value: "해당 없음", source: "Graph.user", status: "통과" }, { value: "해당 없음", source: "Graph.policy", status: "통과" }, { value: "미등록", source: "CredentialReport.mfa_active", status: "개선 필요" }] },
  ]} problem={{ rule: "특권·원격 계정의 추가 인증", target: "breakglass@demo.example · aws-prod-admin", observed: "MFA 미등록", expected: "MFA 등록 및 활성 정책 적용", source: "Microsoft Graph · AWS IAM Credential Report" }} title="특권 계정 추가 인증 검증 매트릭스" />;
}

function IdentityBindingBoard() {
  return <EvidenceMatrix columns={["HRIS 직원 ID", "Entra employeeId", "Entra 계정 상태"]} rows={[
    { label: "EMP-0142", cells: [{ value: "EMP-0142", source: "HRIS.employee_id", status: "통과" }, { value: "EMP-0142", source: "Graph.employeeId", status: "통과" }, { value: "사용 중", source: "Graph.accountEnabled", status: "통과" }] },
    { label: "EMP-0211", cells: [{ value: "EMP-0211", source: "HRIS.employee_id", status: "통과" }, { value: "없음", source: "Graph.employeeId", status: "개선 필요" }, { value: "사용 중", source: "Graph.accountEnabled", status: "개선 필요" }] },
  ]} problem={{ rule: "직원 ID와 Entra 신원 일대일 연결", target: "EMP-0211", observed: "employeeId 없음", expected: "HRIS 직원 ID와 Entra employeeId 일치", source: "HRIS · Microsoft Graph Users" }} title="신원·자격증명 연결 검증 매트릭스" />;
}

function AssertionProtectionBoard() {
  return <EvidenceMatrix columns={["Redirect URI", "비밀키 만료", "인증서 만료"]} rows={[
    { label: "customer-portal", cells: [{ value: "HTTPS", source: "Graph.web.redirectUris", status: "통과" }, { value: "2027-04-12", source: "Graph.passwordCredentials.endDateTime", status: "통과" }, { value: "2027-06-30", source: "Graph.keyCredentials.endDateTime", status: "통과" }] },
    { label: "legacy-admin", cells: [{ value: "HTTP", source: "Graph.web.redirectUris", status: "개선 필요" }, { value: "만료", source: "Graph.passwordCredentials.endDateTime", status: "개선 필요" }, { value: "2026-12-10", source: "Graph.keyCredentials.endDateTime", status: "통과" }] },
  ]} problem={{ rule: "연합 인증 앱의 HTTPS·유효 자격증명", target: "legacy-admin", observed: "HTTP URI · 만료 비밀키", expected: "HTTPS URI 및 유효기간 내 자격증명", source: "Microsoft Graph Applications" }} title="연합 인증 앱 검증 매트릭스" />;
}

function BaselineVerificationBoard() {
  return <EvidenceMatrix columns={["공개 접근 차단", "저장 데이터 암호화", "허용 목록 외 패키지"]} rows={[
    { label: "prod-customer-export", cells: [{ value: "꺼짐", source: "Prowler.s3_public_access", status: "개선 필요" }, { value: "적용", source: "Prowler.s3_encryption", status: "통과" }, { value: "해당 없음", source: "Wazuh.inventory", status: "통과" }] },
    { label: "rds-customer-prod", cells: [{ value: "해당 없음", source: "Prowler.rds", status: "통과" }, { value: "KMS 적용", source: "Prowler.rds_encryption", status: "통과" }, { value: "해당 없음", source: "Wazuh.inventory", status: "통과" }] },
    { label: "app-01", cells: [{ value: "해당 없음", source: "Prowler.aws", status: "통과" }, { value: "해당 없음", source: "Prowler.aws", status: "통과" }, { value: "0개", source: "Wazuh.package_inventory", status: "통과" }] },
  ]} problem={{ rule: "S3 공개 접근 차단", target: "prod-customer-export", observed: "public_access_block=false", expected: "public_access_block=true", source: "Prowler 검사 ID aws_s3_public_access_block" }} title="자산별 보안 설정 검증 매트릭스" />;
}

function EndpointSoftwareBoard() {
  return <EvidenceMatrix columns={["Wazuh Agent", "설치 패키지", "파일 변경"]} rows={[
    { label: "app-01", cells: [{ value: "활성", source: "Wazuh.agents.status", status: "통과" }, { value: "허용 목록 일치", source: "Wazuh.syscollector.packages", status: "통과" }, { value: "승인된 변경", source: "Wazuh.syscheck", status: "통과" }] },
    { label: "dev-laptop-04", cells: [{ value: "활성", source: "Wazuh.agents.status", status: "통과" }, { value: "미승인 1개", source: "Wazuh.syscollector.packages", status: "개선 필요" }, { value: "변경 없음", source: "Wazuh.syscheck", status: "통과" }] },
  ]} problem={{ rule: "허용 목록 밖 소프트웨어 설치 차단", target: "dev-laptop-04", observed: "허용 목록 밖 패키지 1개", expected: "승인된 패키지 목록과 일치", source: "Wazuh Syscollector · Syscheck" }} title="단말 패키지·파일 변경 검증 매트릭스" />;
}

function ReleaseSecurityGateBoard() {
  return <EvidenceMatrix columns={["변경 승인", "코드·비밀정보", "구성요소 목록", "배포 전 검사"]} rows={[
    { label: "payment-service · v1.8.4", cells: [{ value: "승인 2명", source: "GitHub.pull_request", status: "통과" }, { value: "경고 2건", source: "Semgrep · Trivy", status: "통과" }, { value: "등록됨", source: "Syft · Dependency-Track", status: "통과" }, { value: "건너뜀 1건", source: "GitHub Actions.run", status: "개선 필요" }] },
  ]} problem={{ rule: "배포 전 이미지 검사", target: "payment-service · v1.8.4", observed: "run_status=skipped", expected: "run_status=success", source: "GitHub Actions run #38104" }} title="저장소·배포 검사 결과 매트릭스" />;
}

function NetworkPolicyBoard() {
  return <EvidenceMatrix columns={["승인 경로", "보안그룹·NSG", "실제 통신 기록"]} rows={[
    { label: "Internet → ALB : 443", cells: [{ value: "승인됨", source: "GapZer0.approval", status: "통과" }, { value: "허용", source: "AWS.security_group", status: "통과" }, { value: "4.2K 허용", source: "VPC Flow Logs", status: "통과" }] },
    { label: "Internet → App : 22", cells: [{ value: "금지", source: "GapZer0.approval", status: "통과" }, { value: "0.0.0.0/0 허용", source: "AWS.security_group", status: "개선 필요" }, { value: "198 차단", source: "VPC Flow Logs", status: "개선 필요" }] },
    { label: "App → DB : 3306", cells: [{ value: "승인됨", source: "GapZer0.approval", status: "통과" }, { value: "App CIDR만 허용", source: "AWS.security_group", status: "통과" }, { value: "1.3K 허용", source: "VPC Flow Logs", status: "통과" }] },
  ]} problem={{ rule: "인터넷에서 SSH 직접 접근 금지", target: "Internet → App : 22", observed: "source_cidr=0.0.0.0/0", expected: "inbound_rule 없음", source: "AWS Security Group sg-0a12" }} title="네트워크 경로 검증 매트릭스" />;
}

function AssuranceClosureBoard() {
  return <EvidenceMatrix columns={["조치 기한", "재시험 증적", "종결 상태"]} rows={[
    { label: "CAPA-2026-017", cells: [{ value: "26일 초과", source: "capa.due_at", status: "개선 필요" }, { value: "미제출", source: "retest.evidence_id", status: "개선 필요" }, { value: "진행 중", source: "capa.status", status: "개선 필요" }] },
    { label: "CAPA-2026-021", cells: [{ value: "16일 초과", source: "capa.due_at", status: "개선 필요" }, { value: "미제출", source: "retest.evidence_id", status: "개선 필요" }, { value: "진행 중", source: "capa.status", status: "개선 필요" }] },
    { label: "CAPA-2026-031", cells: [{ value: "기한 내", source: "capa.due_at", status: "통과" }, { value: "제출됨", source: "retest.evidence_id", status: "통과" }, { value: "종결", source: "capa.status", status: "통과" }] },
  ]} problem={{ rule: "조치 기한 초과", target: "CAPA-2026-017", observed: "due_at=2026-08-31 · status=in_progress", expected: "기한 내 종결 또는 승인된 예외", source: "GapZer0 개선조치 데이터" }} title="개선조치·재시험 상태 매트릭스" />;
}

function EventCorrelationBoard() {
  return <EvidenceMatrix columns={["Entra ID 로그인", "AWS 활동", "서버 변경", "사건 상태"]} rows={[
    { label: "INC-2026-041 · e.park", cells: [{ value: "13:21 · 프랑크푸르트", source: "Entra.signInLogs", status: "개선 필요" }, { value: "13:24 · MFA=No", source: "CloudTrail.ConsoleLogin", status: "개선 필요" }, { value: "13:26 · sudoers 변경", source: "Wazuh.FIM", status: "개선 필요" }, { value: "조사 중", source: "case.status", status: "개선 필요" }] },
  ]} problem={{ rule: "동일 계정의 위치 이상 로그인·AWS 접근·권한 변경", target: "e.park · app-01", observed: "3개 기록 · 5분 이내", expected: "상관 규칙 미일치", source: "Entra ID · CloudTrail · Wazuh" }} title="보안 사건·원본 기록 매트릭스" />;
}

function NetworkEventBoard() {
  return <EvidenceMatrix columns={["최신 Flow Log", "기준 초과 흐름", "경보 상태"]} rows={[
    { label: "vpc-prod", cells: [{ value: "5분 전", source: "CloudWatch.last_event_time", status: "통과" }, { value: "0건", source: "LogsInsights.query", status: "통과" }, { value: "없음", source: "GapZer0.alert", status: "통과" }] },
    { label: "vnet-customer", cells: [{ value: "48분 전", source: "AzureFlowLogs.last_event_time", status: "개선 필요" }, { value: "1건", source: "AzureFlowLogs.query", status: "개선 필요" }, { value: "미처리", source: "GapZer0.alert", status: "개선 필요" }] },
  ]} problem={{ rule: "Flow Log 수집 공백 및 기준 초과 통신", target: "vnet-customer", observed: "48분 수집 공백 · 미처리 경보 1건", expected: "최신 로그 수집 및 경보 처리", source: "CloudWatch Logs Insights · Azure Flow Logs" }} title="네트워크 이상 탐지 검증 매트릭스" />;
}

function IdentityEventBoard() {
  return <EvidenceMatrix columns={["로그 최신성", "이상 로그인 규칙", "권한 상승 규칙"]} rows={[
    { label: "Microsoft Entra ID", cells: [{ value: "3분 전", source: "Graph.signIns.createdDateTime", status: "통과" }, { value: "실행됨", source: "GapZer0.rule.IAM-ANOM-01", status: "통과" }, { value: "실행됨", source: "GapZer0.rule.IAM-ANOM-04", status: "통과" }] },
    { label: "e.park", cells: [{ value: "13:21", source: "Graph.signIns", status: "통과" }, { value: "위치 이상", source: "GapZer0.alert", status: "개선 필요" }, { value: "권한 변경", source: "Graph.directoryAudits", status: "개선 필요" }] },
  ]} problem={{ rule: "불가능한 이동·권한 상승·의심 로그인 탐지", target: "e.park", observed: "위치 이상 및 권한 변경 경보", expected: "규칙 실행 및 High 경보 검토", source: "Microsoft Graph Sign-ins · Directory Audits" }} title="사용자·권한 이상 탐지 검증 매트릭스" />;
}

function EndpointEventBoard() {
  return <EvidenceMatrix columns={["Agent 상태", "High 경보 수집", "마지막 FIM 검사"]} rows={[
    { label: "app-01", cells: [{ value: "활성", source: "Wazuh.agents.status", status: "통과" }, { value: "수집됨", source: "wazuh-alerts-*", status: "통과" }, { value: "10분 전", source: "Wazuh.syscheck.last_scan", status: "통과" }] },
    { label: "batch-02", cells: [{ value: "비활성", source: "Wazuh.agents.status", status: "개선 필요" }, { value: "수집 불가", source: "wazuh-alerts-*", status: "개선 필요" }, { value: "3일 전", source: "Wazuh.syscheck.last_scan", status: "개선 필요" }] },
  ]} problem={{ rule: "엔드포인트 Agent·High 경보 수집", target: "batch-02", observed: "Agent 비활성 · 최신 FIM 검사 없음", expected: "Agent 활성 및 High 경보 수집", source: "Wazuh API · Wazuh Indexer" }} title="엔드포인트 이상 탐지 검증 매트릭스" />;
}

function LogAvailabilityBoard() {
  return <EvidenceMatrix columns={["Entra ID 최신 기록", "CloudTrail 최신 기록", "Wazuh 최신 기록"]} rows={[
    { label: "필수 수집원", cells: [{ value: "3분 전", source: "Graph.event_time", status: "통과" }, { value: "5분 전", source: "CloudTrail.eventTime", status: "통과" }, { value: "4분 전", source: "Wazuh.timestamp", status: "통과" }] },
    { label: "수집 공백 기준", cells: [{ value: "기준 이내", source: "GapZer0.freshness_rule", status: "통과" }, { value: "기준 이내", source: "GapZer0.freshness_rule", status: "통과" }, { value: "35분 공백", source: "GapZer0.freshness_rule", status: "개선 필요" }] },
  ]} problem={{ rule: "필수 수집원 로그 최신성", target: "Wazuh", observed: "최신 이벤트 35분 전", expected: "조직이 정한 최신성 기준 이내", source: "Graph · CloudTrail · Wazuh Indexer" }} title="로그 생성·가용성 검증 매트릭스" />;
}

function RiskPrioritizationBoard() {
  return <EvidenceMatrix columns={["심각도", "외부 노출", "자산 중요도", "조치 기한"]} rows={[
    { label: "CVE-2026-1842 · payment-service", cells: [{ value: "매우 심각", source: "Trivy.severity", status: "개선 필요" }, { value: "인터넷 노출", source: "asset.exposure", status: "개선 필요" }, { value: "높음", source: "asset.criticality", status: "개선 필요" }, { value: "3일 남음", source: "finding.due_at", status: "개선 필요" }] },
    { label: "S3 공개 설정 · customer-export", cells: [{ value: "높은 위험", source: "Prowler.severity", status: "개선 필요" }, { value: "외부 노출", source: "asset.exposure", status: "개선 필요" }, { value: "높음", source: "asset.criticality", status: "개선 필요" }, { value: "6일 남음", source: "finding.due_at", status: "통과" }] },
  ]} problem={{ rule: "중요 자산의 매우 심각 취약점", target: "payment-service · CVE-2026-1842", observed: "severity=critical · exposure=internet", expected: "배포 전 조치 또는 승인된 위험 수용", source: "Trivy JSON · 자산 중요도 등록부" }} title="취약점 우선순위 매트릭스" />;
}

/** Live provider results for a connector-backed board; undefined when the page did not query them. */
export type LiveBoardData = {
  observations: LiveVerificationObservation[];
  loading: boolean;
  error: string | null;
  /** The latest saved snapshot is still pending or could not be read. */
  snapshotState?: "available" | "pending" | "unavailable" | "not_applicable";
  /** Distinguishes an unconfigured connector from a configured but unavailable one. */
  connectionState?: "connected" | "unconnected" | "unavailable";
  /** Published test definition from GET /verification (same fields LiveTestReview shows). */
  definition?: LiveDefinitionData;
};

export type LiveDefinitionData = {
  requiredSources: NonNullable<InstanceControlVerification["definition"]["required_sources"]>;
  method: string;
  sample: string;
  passCriteria: string;
};

// Controls in the existing (non-live) domains whose boards render live_observations.
export const LIVE_BOARD_CONTROL_IDS = new Set([
  "AST-C-01", "AST-C-02", "AST-C-06", "AST-E-01", "HRS-C-01", "HRS-C-02",
  "CON-C-01", "INF-C-01", "INF-E-01", "IEM-C-01", "IEM-C-05", "IEM-C-06", "IEM-C-07",
  "PHY-C-01", "TVM-C-01", "SUP-C-02", "SUP-C-06", "SUP-E-04",
]);

const judgmentStatus: Record<LiveVerificationJudgment, VerificationStatus> = { passed: "통과", failed: "개선 필요", inconclusive: "평가 불가" };

function formatObservedAt(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : new Intl.DateTimeFormat("ko-KR", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Seoul" }).format(date);
}

/** One matrix row per observation: the judged finding (with its original reference) and the provider that reported it. */
function observationRows(observations: LiveVerificationObservation[]): MatrixRow[] {
  const seen = new Map<string, number>();
  return observations.map((item) => {
    const count = (seen.get(item.target) ?? 0) + 1;
    seen.set(item.target, count);
    return {
      label: count > 1 ? `${item.target} (${count})` : item.target,
      cells: [
        { value: item.summary, source: `${item.reference}${item.finding_id ? ` · Finding ${item.finding_id}` : ""}`, status: judgmentStatus[item.judgment] ?? "평가 불가", href: isExternalReference(item.reference) ? item.reference : undefined },
        { value: `${item.source}${item.kind ? ` · ${item.kind}` : ""}${item.severity ? ` · ${item.severity}` : ""}${item.simulated ? " · 시뮬레이션" : ""}`, source: `수집 ${formatObservedAt(item.observed_at)}` },
      ],
    };
  });
}

function LiveObservationMatrix({ finding, live, problem, title }: { finding: string; live?: LiveBoardData; problem: MatrixProblem; title: string }) {
  const observations = live?.observations ?? [];
  if (!observations.length) {
    const message = live?.definition && !live.definition.requiredSources.length && !live.loading && !live.error
      ? "이 통제에는 발행된 실시간 제공자 원천이 없습니다."
      : live?.loading
      ? "실제 보안 제공자 결과를 조회하고 있습니다."
      : live?.error
        ? `실시간 검증 결과를 불러오지 못했습니다: ${live.error}`
        : live?.snapshotState === "pending"
          ? "첫 자동 수집 결과를 기다리고 있습니다. 화면을 열어도 외부 보안 제공자를 다시 호출하지 않으며, 수집 워커가 결과를 저장하면 여기에 표시됩니다."
          : live?.snapshotState === "unavailable"
            ? "최근 자동 수집 결과를 읽지 못했습니다. 증적 저장소 또는 수집 워커 상태를 확인하세요."
        : live?.connectionState === "unavailable"
          ? "연결된 제공자를 현재 사용할 수 없습니다. 인증·권한 또는 제공자 상태를 확인하세요."
          : live?.connectionState === "unconnected"
            ? "이 통제에는 아직 연결된 실시간 제공자가 없습니다."
            : live?.definition?.requiredSources.length
              ? "검증 원천은 정의되어 있지만, 구성된 제공자가 아직 수집 결과를 반환하지 않았습니다."
              : "이 통제에는 연결된 실시간 제공자가 없거나, 수집 결과가 아직 없습니다.";
    return <section className="space-y-3"><p className="text-base font-semibold">{title}</p><p className="rounded-lg border px-4 py-6 text-sm text-muted-foreground">{message}</p></section>;
  }
  return <EvidenceMatrix columns={[finding, "수집 원천"]} issuesFirst problem={problem} rows={observationRows(observations)} title={title} />;
}

function HrLifecycleBoard({ live }: { live?: LiveBoardData }) {
  return <LiveObservationMatrix finding="퇴직자 Entra ID 계정 상태" live={live} problem={{ rule: "퇴직자 계정·권한 회수", expected: "퇴직 처리된 직원의 Entra ID 계정 비활성화 또는 삭제", source: "Frappe HR · Microsoft Graph Users" }} title="퇴직자 계정 회수 대조" />;
}

function TrainingCompletionBoard({ live }: { live?: LiveBoardData }) {
  return <LiveObservationMatrix finding="필수 보안교육 이수 상태" live={live} problem={{ rule: "전 인력의 필수 보안교육 이수", expected: "수강 등록된 모든 사용자가 과정 이수 완료", source: "Moodle LMS 과정 이수현황" }} title="필수 보안교육 이수 현황" />;
}

function AssetEolScanBoard({ live }: { live?: LiveBoardData }) {
  return <LiveObservationMatrix finding="운영체제 지원 상태" live={live} problem={{ rule: "지원 종료(EOSL) 운영체제는 패치·교체 또는 승인된 예외가 있어야 함", expected: "Trivy 검사 대상 전체가 지원 중인 운영체제", source: "Trivy JSON 보고서" }} title="자산 EOL 스캔 검증 매트릭스" />;
}

function AssetNetworkConfigBoard({ live }: { live?: LiveBoardData }) {
  return <LiveObservationMatrix finding="구성 대조 결과" live={live} problem={{ rule: "자산대장 등록 구성과 실제 클라우드 구성이 일치하고 관리 포트가 인터넷에 열려 있지 않아야 함", expected: "NetBox 구성 = AWS 실제 구성 · NACL SSH/RDP 차단 · VPC Flow Logs 활성", source: "AWS EC2 · VPC Flow Logs · NetBox" }} title="자산 네트워크 구성 대조 매트릭스" />;
}

function DomainContent({ controlId, domain, live, collectionMode }: { controlId: string; domain: DomainKey; live?: LiveBoardData; collectionMode?: CollectionMode }) {
  if (LIVE_BOARD_CONTROL_IDS.has(controlId)) {
    const contracts: Record<string, MatrixProblem & { finding: string; title: string }> = {
      "AST-C-01": { finding: "하드웨어 자산 인벤토리 대조 결과", title: "하드웨어 자산 인벤토리 검증 매트릭스", rule: "자산대장 등록 자산과 실제 보유 자산의 일치", expected: "자산대장 = 실사/자동탐지 결과, 미등록·누락 자산 없음", source: "자산 실사 기록 · (연동 전) 자동 탐지 소스 미정" },
      "AST-C-02": { finding: "소프트웨어·서비스 인벤토리 대조 결과", title: "소프트웨어·서비스 인벤토리 검증 매트릭스", rule: "인벤토리 등록 소프트웨어·서비스와 실제 사용 현황의 일치", expected: "인벤토리 = 실사용 현황, 미승인 SaaS·서비스 없음", source: "소프트웨어 자산관리 기록 · (연동 전) 자동 탐지 소스 미정" },
      "CON-C-01": { finding: "백업·복구 관측 결과", title: "백업·복구 가능성 검증 매트릭스", rule: "백업 성공 및 RPO 충족", expected: "최근 백업 성공 및 정의된 RPO 이내", source: "AWS Backup · Azure Backup" },
      "INF-C-01": { finding: "비밀정보 노출 검사 결과", title: "비밀정보 보호 검증 매트릭스", rule: "Trivy secret finding과 허용 Prowler finding 검토", expected: "secret finding 없음 및 Prowler 실패 finding 처리", source: "Trivy secret scan · Prowler import" },
      "INF-E-01": { finding: "전송 구간 보호 검사 결과", title: "전송 구간 암호화 검증 매트릭스", rule: "외부 통신 구간의 TLS 최소 버전", expected: "TLS 1.2 이상", source: "Prowler TLS 검사 결과" },
      "PHY-C-01": { finding: "물리 접근 경보 결과", title: "물리 접근 이상 경보 검증 매트릭스", rule: "비인가·반복 실패 출입의 경보·조치", expected: "경보 생성 후 담당자 확인·해결 기록", source: "ThingsBoard · NetBox · 출입 이벤트 시뮬레이터" },
      "TVM-C-01": { finding: "취약점 우선순위 결과", title: "취약점 우선순위 매트릭스", rule: "중요 자산의 High·Critical 취약점", expected: "조치 또는 승인된 위험 수용", source: "Prowler import · Greenbone · Dependency-Track" },
      "SUP-C-02": { finding: "공급망 구성요소 검사 결과", title: "공급망 구성요소 검증 매트릭스", rule: "공급자 구성요소의 알려진 취약점 검토", expected: "확인된 위험의 조치 또는 승인된 예외", source: "Dependency-Track" },
      "SUP-C-06": { finding: "공급자 저장소 보안 검사 결과", title: "공급자 저장소 보안 검증 매트릭스", rule: "공개 공급자 저장소와 package 악성 징후 검토", expected: "Scorecard 검토 및 명시적 OSM 악성 match 없음", source: "OpenSSF Scorecard · OpenSourceMalware" },
      "SUP-E-04": { finding: "공급자 위험 관측 결과", title: "공급자 위험 검증 매트릭스", rule: "공급자 위험의 추적 및 조치", expected: "Dependency-Track·Scorecard 검토 및 명시적 OSM 악성 match 없음", source: "Dependency-Track · OpenSSF Scorecard · OpenSourceMalware" },
      "IEM-C-01": { finding: "보안 사건 상관 결과", title: "보안 사건·원본 기록 매트릭스", rule: "동일 식별자의 Graph sign-in·Wazuh alert 상관", expected: "상관 규칙 미일치 또는 검토 완료", source: "Microsoft Graph · Wazuh" },
      "IEM-C-05": { finding: "사용자·권한 이상 탐지 결과", title: "사용자·권한 이상 탐지 검증 매트릭스", rule: "불가능한 이동·권한 상승·의심 로그인 탐지", expected: "규칙 실행 및 High 경보 검토", source: "Microsoft Graph" },
      "IEM-C-06": { finding: "엔드포인트 이상 탐지 결과", title: "엔드포인트 이상 탐지 검증 매트릭스", rule: "엔드포인트 Agent·High 경보 수집", expected: "Agent 활성 및 High 경보 수집", source: "Wazuh" },
      "IEM-C-07": { finding: "로그 생성·가용성 결과", title: "로그 생성·가용성 검증 매트릭스", rule: "필수 수집원 로그 최신성", expected: "조직이 정한 최신성 기준 이내", source: "Microsoft Graph · CloudTrail · Wazuh" },
    };
    const contract = contracts[controlId];
    if (contract) return <LiveObservationMatrix finding={contract.finding} live={live} problem={contract} title={contract.title} />;
  }
  if (controlId === "AST-E-01") return <AssetNetworkConfigBoard live={live} />;
  if (controlId === "AST-C-06") return <AssetEolScanBoard live={live} />;
  if (collectionMode === "automated_collection" || collectionMode === "hybrid_collection") {
    return <LiveObservationMatrix finding="관리대장·문서 판정 결과" live={live} problem={{ rule: "판정 규칙(sheet_rules)의 Fail 조건", expected: "위반 행 0건", source: "Google Sheets 관리대장 · Drive 문서" }} title="관리대장 판정 매트릭스" />;
  }
  if (domain === "hr") return controlId === "HRS-C-02" ? <TrainingCompletionBoard live={live} /> : <HrLifecycleBoard live={live} />;
  if (domain === "iam") {
    if (controlId === "IAM-C-02") return <MfaVerificationBoard />;
    if (controlId === "IAM-E-01") return <IdentityBindingBoard />;
    if (controlId === "IAM-E-02") return <AssertionProtectionBoard />;
    return <IdentityVerificationBoard />;
  }
  if (domain === "configuration") return controlId === "SCF-C-02" ? <EndpointSoftwareBoard /> : <BaselineVerificationBoard />;
  if (domain === "application") return <ReleaseSecurityGateBoard />;
  if (domain === "network") return <NetworkPolicyBoard />;
  if (domain === "assurance") return <AssuranceClosureBoard />;
  if (domain === "event") {
    if (controlId === "IEM-C-04") return <NetworkEventBoard />;
    return <EventCorrelationBoard />;
  }
  return <RiskPrioritizationBoard />;
}

type ManualEvidenceKind = "ocr" | "comparison" | "register";

export type ManualEvidenceContract = {
  kind: ManualEvidenceKind;
  file: string;
  sheetOrScope: string;
  fields: string[];
  leftSource?: string;
  rightSource?: string;
  joinKey?: string;
  passFormula: string;
  failFormula: string;
  checklist?: string[];
};

export function getManualEvidenceContract(control: ControlVerificationInput): ManualEvidenceContract {
  const manualEvidenceOverrides: Record<string, ManualEvidenceContract> = {
    // ── Governance (17) ──
    "GOV-C-01": { kind: "register", file: "관리체계_점검결과_보고서.pdf, 경영진_회의록_승인이력.xlsx", sheetOrScope: "review_findings, approval_log", fields: ["참석자", "승인 일자", "후속조치 사항"], passFormula: "점검결과 보고서 제출 AND 승인일자·후속조치 기재", failFormula: "점검결과 미제출 OR 회의록에 결정 사항 누락", checklist: ["관리체계 점검결과 보고서가 제출되었는가?", "경영진 회의록에 참석자, 승인 일자, 후속조치 사항이 모두 기재되어 있는가?", "결정 사항이 누락된 회의록이 없는가?"] },
    "GOV-C-02": { kind: "ocr", file: "정보보호_정책서_승인본.pdf", sheetOrScope: "문서 OCR 추출", fields: ["승인자 서명", "서명 일자"], passFormula: "서명·일자 필드 검출됨", failFormula: "미승인본이거나 서명·일자 없음", checklist: ["정보보호 정책서 승인본에서 승인자 서명과 서명 일자가 OCR로 인식되는가?", "미승인본이 아닌 최종 승인본인지 확인했는가?", "서명 또는 일자가 인식되지 않는 경우 원본을 재확인했는가?"] },
    "GOV-C-03": { kind: "register", file: "정책_검토및개정_이력대장.xlsx", sheetOrScope: "review_log, revision_history", fields: ["검토일자", "버전", "개정사유", "승인자"], passFormula: "검토주기 내 검토일자 기재 AND 개정 시 변경이력 존재", failFormula: "검토일자 없음 OR 개정이력 누락", checklist: ["정책 검토주기 내 검토일자가 기재되어 있는가?", "개정이 있었던 경우 버전, 개정사유, 승인자가 이력에 남아있는가?", "검토일자나 개정이력이 누락된 정책이 없는가?"] },
    "GOV-C-04": { kind: "register", file: "위험관리_연간계획.xlsx", sheetOrScope: "goals, approval", fields: ["목표값", "기한", "담당자", "경영진 서명"], passFormula: "목표값·기한·담당자 명시 AND 서명란 확인", failFormula: "목표값 미기재 OR 승인서 없음", checklist: ["위험관리 연간계획에 목표값·기한·담당자가 모두 명시되어 있는가?", "경영진 서명(승인)이 확인되는가?", "목표값이 빠져있거나 승인서가 없는 계획이 없는가?"] },
    "GOV-C-05": { kind: "register", file: "위험선호도_허용치_정의서.xlsx", sheetOrScope: "risk_appetite, risk_tolerance, approval_log", fields: ["위험유형", "허용한계 수치", "승인일자"], passFormula: "위험유형별 허용한계 수치 명시 AND 승인일자 확인", failFormula: "수치 기준 부재 OR 승인 누락", checklist: ["위험유형별로 허용한계 수치가 구체적으로 명시되어 있는가?", "정의서에 승인일자가 기재되어 있는가?", "수치 기준이 없거나 승인이 누락된 위험유형이 없는가?"] },
    "GOV-C-06": { kind: "register", file: "위험대응_계획서.xlsx", sheetOrScope: "risk_register, response_plan, approval_log", fields: ["대응방식(수용/회피/전가/감소)", "담당자", "기한", "승인기록"], passFormula: "대응방식·담당자·기한 명시 AND 승인기록 확인", failFormula: "대응방식 미기재 위험 존재", checklist: ["위험별로 대응방식(수용/회피/전가/감소)·담당자·기한이 명시되어 있는가?", "승인기록이 확인되는가?", "대응방식이 기재되지 않은 위험이 없는가?"] },
    "GOV-C-07": { kind: "register", file: "위험보고_공유이력.xlsx", sheetOrScope: "procedure, communication_log", fields: ["중요도", "보고기한", "실제 전달일자"], passFormula: "실제 전달일자가 기한 내", failFormula: "기한 초과 전달 OR 이력 부재", checklist: ["위험 중요도별 보고기한이 정의되어 있는가?", "실제 전달일자가 보고기한 이내인가?", "전달 이력이 누락되거나 기한을 넘긴 건이 없는가?"] },
    "GOV-C-08": { kind: "register", file: "위험등록부.xlsx", sheetOrScope: "risk_register, methodology, assessment_log", fields: ["위험 등급", "산정근거", "평가일자"], passFormula: "전영역 위험이 등급·근거와 함께 기재 AND 연1회 평가일자 확인", failFormula: "평가범위 누락 OR 등급 근거 없음", checklist: ["전 영역의 위험이 위험등록부에 등급·산정근거와 함께 기재되어 있는가?", "연 1회 이상 평가일자가 확인되는가?", "평가 범위가 누락되거나 등급 근거가 없는 위험이 없는가?"] },
    "GOV-C-09": { kind: "register", file: "CISO_CPO_지정서.pdf, 경영진_회의록.xlsx", sheetOrScope: "attendance_log", fields: ["성명", "직위", "지정일", "참석 서명"], passFormula: "직위 필드 존재(OCR 검출) AND 회의록에 경영진 참석 서명 확인", failFormula: "지정서 미제출·직위 필드 공란 OR 참석기록 없음", checklist: ["CISO/CPO 지정서에 성명·직위·지정일이 모두 확인되는가?", "경영진 회의록에 참석 서명이 남아있는가?", "지정서가 미제출되었거나 참석기록이 없는 경우가 없는가?"] },
    "GOV-C-10": { kind: "register", file: "RACI_위험관리_역할표.xlsx", sheetOrScope: "raci_matrix, org_chart_snapshot", fields: ["활동", "책임자 성명", "승인자 성명"], passFormula: "책임자·승인자 성명 기재 AND 조직도상 성명·직위 일치", failFormula: "책임자 공란 OR 조직도 불일치", checklist: ["활동별로 책임자·승인자 성명이 RACI 표에 기재되어 있는가?", "표의 성명·직위가 조직도와 일치하는가?", "책임자가 공란이거나 조직도와 불일치하는 항목이 없는가?"] },
    "GOV-C-11": { kind: "register", file: "위험관리_자원산정_예산안.xlsx", sheetOrScope: "resource_estimate, budget_approval", fields: ["금액", "인력", "승인 금액"], passFormula: "자원 산정서 금액·인력과 예산 승인기록의 승인 금액 일치", failFormula: "승인 누락 OR 산정 대비 집행 불일치", checklist: ["자원 산정서의 금액·인력이 예산 승인기록의 승인 금액과 일치하는가?", "승인 누락 없이 모든 산정 항목이 승인되었는가?", "산정 대비 집행이 불일치하는 항목이 없는가?"] },
    "GOV-E-01": { kind: "register", file: "미션_위험관리_연계표.xlsx", sheetOrScope: "mission_alignment, approval_log", fields: ["사업목표", "위험 우선순위", "승인일자"], passFormula: "사업목표별 위험 우선순위 매핑 기재 AND 승인일자 확인", failFormula: "매핑 누락 항목 존재", checklist: ["사업목표별로 위험 우선순위가 매핑되어 있는가?", "연계표에 승인일자가 기재되어 있는가?", "매핑이 누락된 사업목표가 없는가?"] },
    "GOV-E-02": { kind: "register", file: "이해관계자_요구사항_대장.xlsx", sheetOrScope: "stakeholder_requirements, mapping_log", fields: ["요구사항", "반영 정책·통제"], passFormula: "요구사항별 반영 정책·통제 연결 기재", failFormula: "반영처 미기재 요구 존재", checklist: ["이해관계자 요구사항별로 반영된 정책·통제가 연결되어 있는가?", "요구사항 목록이 최신 상태로 관리되고 있는가?", "반영처가 기재되지 않은 요구사항이 없는가?"] },
    "GOV-E-03": { kind: "register", file: "외부이해관계자_소통이력.xlsx", sheetOrScope: "communication_log, dependency_map", fields: ["일자", "대상", "논의 내용"], passFormula: "반기 내 일자·대상·논의 내용 기재 확인", failFormula: "해당 기간 소통 이력 부재", checklist: ["반기 내 외부 이해관계자 소통 일자·대상·논의 내용이 기재되어 있는가?", "의존관계(dependency)가 최신으로 반영되어 있는가?", "해당 기간 소통 이력이 누락되지 않았는가?"] },
    "GOV-E-04": { kind: "ocr", file: "위험전략_검토보고서.pdf", sheetOrScope: "문서 OCR 추출", fields: ["요구사항·위험 포괄성 평가결과", "경영진 승인"], passFormula: "평가결과 AND 경영진 승인 기재", failFormula: "평가결과 또는 승인 기재 없음", checklist: ["위험전략 검토보고서에 요구사항·위험 포괄성 평가결과가 기재되어 있는가?", "경영진 승인이 문서에서 확인되는가?", "평가결과나 승인 중 하나라도 누락된 경우가 없는가?"] },
    "GOV-E-05": { kind: "comparison", file: "ERM_통합_위험등록부.xlsx", sheetOrScope: "cyber_risk_ids, erm_register_crossref", fields: ["위험 ID", "등재 여부", "경영진 보고 반영 여부"], leftSource: "사이버보안 위험 항목(개별 식별)", rightSource: "전사 통합(ERM) 위험등록부", joinKey: "risk_id", passFormula: "공통 식별자로 전사 등재 AND 경영진 보고자료 반영 확인", failFormula: "미등재 위험 존재", checklist: ["사이버보안 위험 항목이 공통 식별자(risk_id)로 전사 통합(ERM) 위험등록부에 등재되어 있는가?", "경영진 보고자료에 해당 위험이 반영되어 있는가?", "ERM 등록부에 등재되지 않은 사이버보안 위험이 없는가?"] },
    "GOV-E-06": { kind: "register", file: "전략적기회_논의기록.xlsx", sheetOrScope: "opportunity_list, discussion_log", fields: ["기회 항목", "검토결과(추진/보류)", "경영진 의견"], passFormula: "기회 항목별 검토결과와 경영진 의견 기재", failFormula: "논의기록 없음", checklist: ["전략적 기회 항목별로 검토결과(추진/보류)가 기재되어 있는가?", "경영진 의견이 논의기록에 남아있는가?", "논의기록이 없는 기회 항목이 없는가?"] },

    // ── Legal & compliance (9, LCM-L-04는 이미 정확함) ──
    "LCM-E-01": { kind: "register", file: "법규_계약_보안요구사항_등록부.xlsx", sheetOrScope: "requirement_register, contract_clause_map", fields: ["법적근거", "책임자", "준수상태", "계약 보안조항"], passFormula: "항목별 법적근거·책임자·준수상태 기재 AND 최근 계약에 보안조항 포함", failFormula: "등록부 누락 항목 OR 계약에 조항 미반영", checklist: ["법규·계약 요구사항 항목별로 법적근거·책임자·준수상태가 기재되어 있는가?", "최근 계약서에 보안조항이 포함되어 있는가?", "등록부에 누락된 항목이나 조항 미반영 계약이 없는가?"] },
    "LCM-L-01": { kind: "register", file: "동의화면_캡처.png, 개인정보_동의이력.xlsx", sheetOrScope: "consent_log, minor_guardian_consent", fields: ["수집목적", "수집항목", "보유기간", "법정대리인 동의(아동 대상 시)"], passFormula: "필수 고지사항 확인 AND 아동 대상 시 법정대리인 별도 존재", failFormula: "고지사항 누락 OR 법정대리인 확인 없음", checklist: ["동의화면에 수집목적·수집항목·보유기간이 모두 고지되어 있는가?", "아동 대상 서비스인 경우 법정대리인 동의가 별도로 확인되는가?", "필수 고지사항이 누락된 동의 건이 없는가?"] },
    "LCM-L-02": { kind: "register", file: "주민등록번호_처리목록.xlsx", sheetOrScope: "processing_list, legal_basis", fields: ["처리 항목", "구체적 법적근거", "대체수단(아이핀 등)"], passFormula: "항목별 법적근거 기재 AND 온라인 가입화면 대체수단 존재", failFormula: "근거 미기재 OR 대체수단 부재", checklist: ["주민등록번호 처리 항목별로 구체적 법적근거가 기재되어 있는가?", "온라인 가입화면에 아이핀 등 대체수단이 존재하는가?", "법적근거가 없거나 대체수단이 없는 처리 항목이 없는가?"] },
    "LCM-L-03": { kind: "register", file: "개인정보_간접수집_현황표.xlsx", sheetOrScope: "indirect_collection, notification_log", fields: ["출처", "법정근거", "통지일자"], passFormula: "출처·법정근거 기재 AND 법정 통지대상 건 통지일자 확인", failFormula: "통지대상 건 통지 누락", checklist: ["간접수집 건별로 출처와 법정근거가 기재되어 있는가?", "법정 통지대상 건에 통지일자가 확인되는가?", "통지가 누락된 대상 건이 없는가?"] },
    "LCM-L-05": { kind: "register", file: "목적외이용_제공_승인대장.xlsx", sheetOrScope: "approval_log, legal_basis", fields: ["처리 건", "법적근거 조문", "승인자", "승인일자"], passFormula: "건별 법적근거 조문과 승인자·일자 기재 확인", failFormula: "근거 없는 처리 건 존재", checklist: ["목적외이용·제공 처리 건별로 법적근거 조문이 기재되어 있는가?", "승인자와 승인일자가 확인되는가?", "법적근거가 없는 처리 건이 없는가?"] },
    "LCM-L-06": { kind: "register", file: "정보주체_권리요청_접수대장.xlsx", sheetOrScope: "request_log, processing_list, notification_log", fields: ["접수일자", "처리완료일자", "결과 통지기록"], passFormula: "처리완료일자가 법정기한(열람·정정 10일 등) 이내 AND 결과 통지기록 존재", failFormula: "기한 초과 처리 건 존재", checklist: ["정보주체 권리요청 접수일자와 처리완료일자가 모두 기록되어 있는가?", "처리완료일자가 법정기한(열람·정정 10일 등) 이내인가?", "결과 통지기록이 없거나 기한을 초과한 건이 없는가?"] },
    "LCM-L-07": { kind: "register", file: "정보주체_통지_발송기록.xlsx", sheetOrScope: "target_list, send_log", fields: ["대상자 목록 산출기준", "통지일자", "대상자 수"], passFormula: "대상자 목록 산출기준 확인 AND 연1회 이상 통지 실적 기록 존재", failFormula: "통지 누락 OR 미발송", checklist: ["정보주체 통지 대상자 목록의 산출기준이 확인되는가?", "연 1회 이상 통지 실적(통지일자·대상자 수)이 기록되어 있는가?", "통지가 누락되거나 미발송된 대상자 그룹이 없는가?"] },
    "LCM-L-08": { kind: "register", file: "개인정보_제3자제공_대장.xlsx", sheetOrScope: "provision_log, consent_log, transfer_security_log", fields: ["제공 근거(동의/법령)", "수령자", "제공 항목", "전송·접근통제 조치"], passFormula: "제공 건별 법적근거 또는 동의 확인 AND 전송·접근통제 조치 기록 존재", failFormula: "근거 없는 제공 건 존재 OR 보호조치 기록 누락", checklist: ["제3자 제공 건별로 제공 근거(동의/법령)와 수령자·제공 항목이 기재되어 있는가?", "전송·접근통제 보호조치 기록이 존재하는가?", "법적근거가 없거나 보호조치 기록이 누락된 제공 건이 없는가?"] },
    "LCM-L-09": { kind: "register", file: "개인정보_국외이전_현황.xlsx", sheetOrScope: "transfer_country_list, consent_log, contract_review", fields: ["이전국가", "수령자", "고지·동의 또는 적법요건", "보호조치 계약사항"], passFormula: "국외이전 건별 고지·동의 또는 적법요건 충족 확인 AND 보호조치 계약 존재", failFormula: "고지·동의 누락 OR 보호조치 계약 미비", checklist: ["국외이전 건별로 이전국가·수령자·고지·동의(또는 적법요건)가 기재되어 있는가?", "보호조치 계약사항이 확인되는가?", "고지·동의가 누락되거나 보호조치 계약이 미비한 이전 건이 없는가?"] },

    // ── Asset management (C-06/E-01은 수동 증적과 자동 대조를 모두 요구) ──
    "AST-C-02": { kind: "register", file: "소프트웨어_서비스_목록.xlsx", sheetOrScope: "approved_software, exception_log", fields: ["리소스 ID", "서비스명", "미승인 여부", "조치기록"], passFormula: "자동대조 결과 미승인 항목 0건 OR 발견 즉시 조치 기록 존재", failFormula: "미승인 SaaS·서비스 발견 후 미조치", checklist: ["소프트웨어·서비스 목록에 리소스 ID·서비스명·미승인 여부가 기재되어 있는가?", "미승인 SaaS·서비스가 발견된 경우 즉시 조치기록이 남아있는가?", "미조치 상태로 방치된 미승인 항목이 없는가?"] },
    "AST-C-03": { kind: "register", file: "공급자_목록_현황.xlsx", sheetOrScope: "supplier_list, contract_index", fields: ["공급자", "제공 서비스", "계약·SLA 첨부"], passFormula: "공급자 목록 건수·내용이 계약 현황과 일치 AND 계약·SLA 첨부 확인", failFormula: "미등록 공급자 OR 첨부 누락 발견", checklist: ["공급자 목록의 건수·내용이 계약 현황과 일치하는가?", "공급자별로 계약서·SLA가 첨부되어 있는가?", "목록에 없는 미등록 공급자나 첨부 누락 건이 없는가?"] },
    "AST-C-04": { kind: "register", file: "자산_중요도_평가표.xlsx", sheetOrScope: "criticality_rating, owner_approval", fields: ["자산", "중요도 등급", "접근권", "소유자"], passFormula: "자산별 중요도 등급·접근권·소유자 확인", failFormula: "미평가 자산 존재", checklist: ["자산별로 중요도 등급·접근권·소유자가 평가표에 기재되어 있는가?", "평가 기준이 최신 자산 목록과 일치하는가?", "중요도 평가가 누락된 자산이 없는가?"] },
    "AST-C-05": { kind: "register", file: "데이터_목록_개인정보현황표.xlsx", sheetOrScope: "data_inventory, pii_flow_map", fields: ["처리목적", "보유기간", "흐름"], passFormula: "데이터목록과 개인정보 현황표 항목이 문서 대조 결과 일치", failFormula: "불일치 발견 후 미조치", checklist: ["데이터 목록과 개인정보 현황표의 처리목적·보유기간·흐름이 서로 일치하는가?", "대조 결과 불일치 항목이 있다면 조치기록이 남아있는가?", "불일치가 발견됐는데 미조치 상태인 항목이 없는가?"] },
    "AST-C-06": { kind: "register", file: "소프트웨어_수명주기_패치기록.xlsx", sheetOrScope: "lifecycle_status, remediation_log", fields: ["패키지명", "EOL 상태", "CVE 조치 상태", "보완조치 기록"], passFormula: "EOL 소프트웨어 0건 OR 모든 EOL 항목에 보완조치 기록 존재", failFormula: "조치기록 없는 EOL 소프트웨어 존재", checklist: ["lifecycle_status에 패키지명·EOL 상태·CVE 조치 상태가 기록되어 있는가?", "EOL로 판정된 모든 소프트웨어에 remediation_log의 보완조치 기록이 연결되는가?", "Trivy 등 자동 수집 결과와 수동 기록의 미조치 EOL 항목이 없는가?"] },
    "AST-C-07": { kind: "register", file: "하드웨어_폐기대장.xlsx", sheetOrScope: "disposal_log", fields: ["담당자 서명", "확인자 서명", "처리방법(초기화/물리파쇄 등)"], passFormula: "담당자·확인자 서명 AND 처리방법 기재 확인", failFormula: "확인증 없는 폐기 건 존재", checklist: ["폐기 건별로 담당자 서명과 확인자 서명이 모두 있는가?", "처리방법(초기화/물리파쇄 등)이 기재되어 있는가?", "확인증(서명·처리방법 기록) 없이 폐기된 건이 없는가?"] },
    "AST-E-01": { kind: "register", file: "네트워크_구성도.pdf, 데이터흐름도.pdf", sheetOrScope: "승인된 네트워크 구성도와 데이터 흐름도", fields: ["승인된 연결", "데이터 흐름", "승인 버전", "검토 일자"], passFormula: "자동 대조 결과 미등록 연결 0건", failFormula: "승인되지 않은 연결 발견", checklist: ["승인된 네트워크 구성도와 데이터 흐름도가 최신 승인 버전으로 제출되었는가?", "AWS SG/NACL/VPC Flow Logs·NetBox의 실제 연결이 승인된 흐름과 모두 일치하는가?", "자동 대조에서 미등록 연결이 발견되지 않았는가?"] },
    "AST-E-02": { kind: "register", file: "통합자산_종료점검기록.xlsx", sheetOrScope: "decommission_checklist, residual_access_check", fields: ["종료 자산", "접근권한 잔존 확인", "데이터 잔존 확인"], passFormula: "종료 자산 목록에 대해 잔존점검 기록 업로드 AND 잔존 0건 확인", failFormula: "종료 후 접근권한·데이터 잔존 발견", checklist: ["종료된 자산 목록 전체에 대해 잔존점검 기록이 업로드되어 있는가?", "접근권한 잔존 확인 결과가 0건인가?", "데이터 잔존이 발견된 종료 자산이 없는가?"] },
  };
  if (manualEvidenceOverrides[control.id]) return manualEvidenceOverrides[control.id];
  if (control.id === "LCM-L-04") return { kind: "comparison", file: "마케팅_동의이력.xlsx", sheetOrScope: "consent_log · opt_out_log · send_log", fields: ["고객 ID", "동의 상태", "철회 시각", "발송 시각"], leftSource: "수신거부 처리 기록", rightSource: "발송대장", joinKey: "customer_id", passFormula: "antiJoin(철회일 이전 발송) = 0건", failFormula: "철회 후 발송 건수 > 0" };
  if (control.id.startsWith("AST-")) return { kind: "comparison", file: "자산수명주기_대조표.xlsx", sheetOrScope: "asset_inventory · owner_register · lifecycle_register", fields: ["자산 ID", "소유자", "분류", "상태", "최근 검토일"], leftSource: "운영 자산 목록", rightSource: "소유자·수명주기 대장", joinKey: "asset_id", passFormula: "leftOnly + rightOnly + ownerMissing + overdueReview = 0건", failFormula: "미등록·소유자/분류 누락·검토 기한 경과 자산 > 0" };
  if (control.id.startsWith("GOV-")) return { kind: "ocr", file: "경영진_정책_승인증적.pdf", sheetOrScope: "문서 OCR 추출", fields: ["승인자", "승인 일자", "시행일 또는 결정사항", "서명 또는 전자결재 참조"], passFormula: "requiredFieldCount = 4 AND confidence ≥ 0.85", failFormula: "필수 필드 누락 OR confidence < 0.85" };
  if (control.id.startsWith("LCM-")) return { kind: "ocr", file: "법규·계약_준수증적.pdf", sheetOrScope: "문서 OCR 추출", fields: ["법적 근거", "처리 목적 또는 보안조항", "책임자", "승인 또는 통지 일자"], passFormula: "requiredFieldCount = 4 AND approvalOrNoticeDate IS NOT NULL", failFormula: "법적 근거·책임자·일자 중 누락 > 0" };
  if (control.id === "HRS-C-03") return { kind: "register", file: "역할별_역량매트릭스.xlsx", sheetOrScope: "role_competency_matrix · completion_certificates_index", fields: ["역할", "요구 교육 또는 자격", "대상 직원 ID", "이수 또는 자격 증빙 참조"], passFormula: "requiredColumnsPresent AND missingEvidenceCount = 0", failFormula: "역할 미정의 OR 대상자 증빙 누락 > 0" };
  if (control.id.startsWith("IAM-")) return { kind: "comparison", file: "권한검토_계정대조표.xlsx", sheetOrScope: "directory_accounts · approved_role_matrix", fields: ["계정 ID", "직원 ID", "역할", "검토일", "예외 만료일"], leftSource: "활성 계정·권한 목록", rightSource: "승인 역할표", joinKey: "account_id / employee_id", passFormula: "unapprovedPrivilege + overdueReview + expiredException = 0건", failFormula: "근거 없는 특권 권한·기한 초과 검토·만료 예외 > 0" };
  if (control.id.startsWith("CON-")) return { kind: "register", file: "복구계획·훈련_검증대장.xlsx", sheetOrScope: "recovery_plan · drill_results · action_log", fields: ["서비스 또는 업무", "복구 목표", "책임자", "시험 또는 승인 일자"], passFormula: "requiredColumnsPresent AND overdueOrMissingCount = 0", failFormula: "복구 목표·책임자·증거 중 누락 > 0" };
  if (control.id.startsWith("INF-")) return { kind: "register", file: "개인정보_보호조치_검증대장.xlsx", sheetOrScope: "classification · retention · access_review", fields: ["데이터 또는 처리 대상", "보호 기준", "검토 일자", "조치 또는 파기 증거"], passFormula: "requiredColumnsPresent AND invalidRecordCount = 0", failFormula: "분류·보유기간·조치 증거 중 누락 > 0" };
  if (control.id.startsWith("ISA-")) return { kind: "register", file: "평가_개선조치_재시험대장.xlsx", sheetOrScope: "assessment_findings · capa · retest", fields: ["통제 ID", "심각도", "담당자", "기한", "재시험 결과"], passFormula: "requiredColumnsPresent AND openOverdueCount = 0", failFormula: "담당자·기한·재시험 중 누락 OR 기한 초과 > 0" };
  if (control.id.startsWith("IEM-")) return { kind: "register", file: "사고_조사·대응_기록.xlsx", sheetOrScope: "incident_log · evidence_chain · response_log", fields: ["사건 ID", "담당자", "조치 또는 판단 시각", "원본 증거 참조"], passFormula: "requiredColumnsPresent AND missingTraceabilityCount = 0", failFormula: "사건 ID·시각·담당자·원본 참조 중 누락 > 0" };
  if (control.id.startsWith("SUP-")) return { kind: "register", file: "공급자_보안관리_대장.xlsx", sheetOrScope: "supplier_register · contract_review · assessment_log", fields: ["공급자", "제공 서비스 또는 데이터 접근", "위험 등급", "계약 또는 평가 증거"], passFormula: "requiredColumnsPresent AND missingSupplierEvidence = 0", failFormula: "공급자 등록·등급·계약 또는 평가 증거 누락 > 0" };
  if (control.id.startsWith("TVM-")) return { kind: "register", file: "취약점_위험대응_대장.xlsx", sheetOrScope: "finding_register · risk_assessment · remediation", fields: ["Finding ID", "자산 ID", "담당자", "기한", "재시험 또는 위험수용"], passFormula: "requiredColumnsPresent AND unownedHighCriticalCount = 0", failFormula: "High/Critical의 담당자·기한·재시험 누락 > 0" };
  if (control.id.startsWith("PHY-")) return { kind: "register", file: "물리보안_운영대장.xlsx", sheetOrScope: "access_log · visitor_log · facility_inspection", fields: ["보호구역 또는 설비", "승인 또는 점검자", "일시", "조치 또는 확인 기록"], passFormula: "requiredColumnsPresent AND unapprovedOrOverdueCount = 0", failFormula: "승인·점검·조치 기록 누락 > 0" };
  return { kind: "register", file: `${control.id}_검증대장.xlsx`, sheetOrScope: "검증 대상", fields: ["통제 대상 ID", "담당자", "검토 일자", "승인 또는 증거 참조"], passFormula: "requiredColumnsPresent AND invalidRecordCount = 0", failFormula: "필수 열·필수값 누락 > 0" };
}

// The interactive checklist (numbered questions + pass/fail + save) now lives
// in a single place — ManualEvidenceChecklist, rendered from real DB data via
// ExistingDomainTestReview's showManualChecklist gate. ManualEvidenceBoard
// below only shows the static upload-format spec; it must not duplicate that
// checklist with hardcoded questions.
function ManualEvidenceBoard({ control }: { control: ControlVerificationInput }) {
  const contract = getManualEvidenceContract(control);
  const format = contract.kind === "ocr" ? "문서 OCR" : contract.kind === "comparison" ? "두 출처 대조" : "대장 완전성";
  const comparisonSource = `${contract.leftSource} ↔ ${contract.rightSource} · ${contract.joinKey}`;
  const processingRule = contract.kind === "ocr"
    ? "OCR 추출값 정규화·신뢰도 확인"
    : contract.kind === "comparison"
      ? "키 조인 후 좌·우 미일치 행 계산"
      : "필수 열·빈 값·기한 조건 검사";

  return (
    <section>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-base font-semibold">{format} 검증 구조</p>
          <p className="mt-0.5 text-xs text-muted-foreground">업로드된 구조화 데이터로만 판정하며, 업로드 전에는 평가 불가입니다.</p>
        </div>
        <Badge variant="secondary">수동 증적</Badge>
      </div>
      <div className="mt-3 rounded-lg border">
        <Table>
          <TableHeader className="bg-muted/50"><TableRow><TableHead>업로드 파일</TableHead><TableHead>범위</TableHead><TableHead>{contract.kind === "comparison" ? "대조 기준" : "필수 필드"}</TableHead><TableHead>처리 규칙</TableHead></TableRow></TableHeader>
          <TableBody><TableRow><TableCell className="font-medium">{contract.file}</TableCell><TableCell>{contract.sheetOrScope}</TableCell><TableCell>{contract.kind === "comparison" ? comparisonSource : contract.fields.join(" · ")}</TableCell><TableCell>{processingRule}</TableCell></TableRow></TableBody>
        </Table>
      </div>
    </section>
  );
}
/** Real DB-backed data for a manual-only control's combined checklist card (see below). */
export type ManualTestPanelData = {
  readOnly?: boolean;
  checklist: ManualVerificationChecklistItem[];
  evidenceVersions: NonNullable<InstanceControlVerification["manual_evidence_versions"]>;
  onSave: (input: { evidenceVersionId: string; checkedQuestionIds: string[] }) => Promise<void>;
  saving: boolean;
  error: string | null;
  method: string;
  sample: string;
  passCriteria: string;
};

export function DomainVerificationDashboard({ control, live, manual, onRecordTest, afterOverview, collectionMode }: { control: ControlVerificationInput; live?: LiveBoardData; manual?: ManualTestPanelData; onRecordTest?: () => void; afterOverview?: ReactNode; collectionMode?: CollectionMode }) {
  const resolvedDomain = resolveDomain(control.domain);
  if (!resolvedDomain) return <Card><CardHeader className="border-b"><div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"><div><CardTitle>검증 정의</CardTitle><CardDescription className="mt-1">이 통제에서 무엇을 어떤 기준으로 시험하는지 정의합니다.</CardDescription></div>{onRecordTest ? <Button onClick={onRecordTest}>시험 결과 기록</Button> : null}</div></CardHeader><CardContent><p className="text-sm leading-7 text-muted-foreground">제출된 증적의 적용 범위와 최신성, 승인자 권한, 위험·개선조치 연결을 검토합니다. 판정 기준을 충족하지 못한 증적은 재시험 대상으로 유지합니다.</p><div className="mt-5 grid gap-3 sm:grid-cols-3"><div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">시험 방법</p><p className="mt-1 font-medium">문서 검토 + 표본 대조</p></div><div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">표본</p><p className="mt-1 font-medium">제출 증적 3건 전체</p></div><div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">통과 기준</p><p className="mt-1 font-medium">최신성·승인·조치연결</p></div></div></CardContent></Card>;
  const profile = getControlVerificationProfile(control.id, control.frequency, collectionMode);
  if (profile.mode === "manual") {
    // Mirrors LiveTestReview's manual-test card exactly (same title/description,
    // same ManualEvidenceChecklist, same 시험방법/표본/통과기준 grid, one Card) so a
    // manual-only control looks identical whichever path renders it.
    return <Card className="min-w-0 h-full gap-0">
      <CardHeader className="!block min-w-0 border-b !px-6 !py-4">
        <div className="min-w-0"><CardTitle>수동 증적 시험</CardTitle><CardDescription className="mt-1">업로드된 증적을 발행된 평가 질문으로 확인합니다.</CardDescription></div>
      </CardHeader>
      <CardContent className="p-0">
        {manual?.error ? <p className="border-b px-6 py-3 text-sm text-destructive">최근 저장 실패: {manual.error}</p> : null}
        <ManualEvidenceChecklist readOnly={manual?.readOnly ?? true} checklist={manual?.checklist ?? []} evidenceVersions={manual?.evidenceVersions ?? []} onSave={manual?.onSave ?? (async () => undefined)} saving={manual?.saving ?? false} />
        <div className="grid gap-3 border-t p-6 sm:grid-cols-3">
          <div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">시험 방법</p><p className="mt-1 font-medium">{manual?.method ?? "—"}</p></div>
          <div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">표본</p><p className="mt-1 font-medium">{manual?.sample ?? "—"}</p></div>
          <div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">통과 기준</p><p className="mt-1 font-medium">{manual?.passCriteria ?? "—"}</p></div>
        </div>
      </CardContent>
    </Card>;
  }
  const isHybrid = profile.mode === "hybrid";
  const requiredSources = live?.definition?.requiredSources ?? [];
  return <Card className="min-w-0 h-full gap-0"><CardHeader className="!block min-w-0 border-b !px-6 !py-4"><div className="flex w-full min-w-0 flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"><div className="min-w-0"><CardTitle>{control.id} · {isHybrid ? "수동 증적 + 자동 대조" : "자동 검증 현황"}</CardTitle><CardDescription className="mt-1 flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1"><span className="min-w-0 truncate">{profile.sources}</span><span className="shrink-0 text-border">|</span><span className="shrink-0 text-muted-foreground">{profile.schedule}{profile.trigger ? ` · ${profile.trigger}` : ""}</span></CardDescription></div>{onRecordTest ? <Button className="self-start" onClick={onRecordTest}>시험 결과 기록</Button> : null}</div>{requiredSources.length ? <div aria-label="검증 원천" className="mt-3"><p className="text-xs font-medium text-muted-foreground">검증 원천 <span className="font-normal">· 수집 결과와 별도로, 이 통제에서 확인해야 하는 원천입니다.</span></p><div className="mt-2 flex flex-wrap gap-2">{requiredSources.map((item) => <span className="inline-flex max-w-full items-center gap-1 rounded-md border bg-muted/30 px-2 py-1 text-xs" key={`${item.source}:${item.reference}`} title={item.reference}><span className="font-medium">{item.source}</span><span className="truncate font-mono text-muted-foreground">원본: {item.reference}</span></span>)}</div></div> : null}</CardHeader><CardContent className="min-w-0 space-y-8 px-6 py-4"><DomainContent collectionMode={collectionMode} controlId={control.id} domain={resolvedDomain} live={live} />{afterOverview}{isHybrid ? <section className="border-t pt-6"><div className="mb-4"><p className="font-semibold">제출 증적 검토</p><p className="mt-1 text-sm text-muted-foreground">자동 대조 원천과 함께 승인된 수동 증적을 보관·검토합니다.</p></div><ManualEvidenceBoard control={control} /></section> : null}<div className="grid gap-3 border-t pt-6 sm:grid-cols-3"><div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">시험 방법</p><p className="mt-1 font-medium">{live?.definition?.method ?? "—"}</p></div><div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">표본</p><p className="mt-1 font-medium">{live?.definition?.sample ?? "—"}</p></div><div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">통과 기준</p><p className="mt-1 font-medium">{live?.definition?.passCriteria ?? "—"}</p></div></div></CardContent></Card>;
}

export function ControlVerificationCycle({ control, verification }: { control: ControlVerificationInput; verification?: InstanceControlVerification | null }) {
  const profile = getControlVerificationProfile(control.id, control.frequency, verification?.definition.collection_mode);
  const cycle = verification?.cycle;
  // Same mapping as LiveTestReview's CycleSummary: "operating" covers both "no results yet" and "all passed".
  const status: VerificationStatus = !cycle ? "평가 불가" : cycle.status === "retest_due" ? "재시험 필요" : cycle.status === "improvement_required" ? "개선 필요" : "운영 중";
  const current = !cycle ? "검증 사이클이 아직 구성되지 않았습니다." : cycle.evidence_total === 0 ? "저장된 시험 결과가 아직 없습니다." : cycle.failed_count > 0 ? `실패 증적 ${cycle.failed_count}건 조치 필요` : cycle.inconclusive_count > 0 ? `평가 불가 증적 ${cycle.inconclusive_count}건` : "저장된 증적이 모두 통과했습니다.";

  return <Card aria-label={`${control.id} 검증 사이클`} className="min-w-0 h-full"><CardHeader><div className="flex items-center justify-between gap-2"><div><CardTitle>검증 사이클</CardTitle><CardDescription className="mt-1">저장된 시험 결과 기준으로 표시합니다.</CardDescription></div><VerificationBadge status={status} /></div></CardHeader><CardContent><div className="test-cycle-donut mx-auto grid size-36 place-items-center rounded-full p-5"><div className="grid size-full place-items-center rounded-full bg-card text-center"><strong>{cycle ? `${cycle.passed_count} / ${cycle.evidence_total}` : "—"}</strong><span className="text-xs text-muted-foreground">통과 증적</span></div></div><div className="mt-4 space-y-2 text-sm"><div className="flex justify-between gap-3"><span className="text-muted-foreground">검증 주기</span><strong className="text-right">{profile.schedule}</strong></div><div className="flex justify-between gap-3"><span className="text-muted-foreground">현재 상황</span><strong className="text-right">{current}</strong></div><div className="flex justify-between gap-3"><span className="text-muted-foreground">최근 시험</span><strong className="text-right">{cycle?.latest_tested_at ? formatObservedAt(cycle.latest_tested_at) : "—"}</strong></div><div className="flex justify-between gap-3"><span className="text-muted-foreground">다음 시험 예정</span><strong className="text-right">{cycle?.next_test_at ? formatObservedAt(cycle.next_test_at) : "—"}</strong></div></div></CardContent></Card>;
}
