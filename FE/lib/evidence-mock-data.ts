// Seed rows for the Evidence screens, shaped like the RDS tables in
// docs/gapzero-grc-rds-table-view-design.md (evidence schema). The service in
// lib/api-evidence-service.ts derives every API response from these rows, the same
// way the BE will derive them from the tables and views.

import type {
  ActorReference,
  Classification,
  EvidenceAssetId,
  EvidenceConnector,
  EvidenceConnectorSource,
  EvidenceConnectorSourceUsage,
  EvidenceContentStatus,
  EvidenceLinkId,
  EvidenceLinkMode,
  EvidenceRequestId,
  EvidenceReviewStatus,
  EvidenceSourceType,
  EvidenceVersionId,
  Id,
  InstanceControlId,
  InstanceId,
  LiveVerificationObservation,
  Timestamp,
} from "@/lib/api-types";
import { controlItemPath, findCommonControl, findControlItem, findInstance } from "@/lib/grc-mock-data";

/** Fixed clock so server and client renders agree. 2026-09-26 12:00 KST. */
export const MOCK_NOW = "2026-09-26T03:00:00Z";
export const ORGANIZATION_TIME_ZONE = "Asia/Seoul";

export const evidenceActors = {
  kim: { id: "010001000001", display_name: "김대리" },
  lee: { id: "010001000002", display_name: "이과장" },
  yuk: { id: "010001000003", display_name: "육은서" },
  jaeyoon: { id: "010001000004", display_name: "재윤 이" },
  park: { id: "010001000005", display_name: "박과장" },
  awsConnector: { id: "010001000901", display_name: "AWS IAM 수집기" },
  githubConnector: { id: "010001000902", display_name: "GitHub 수집기" },
  mockConnector: { id: "010001000903", display_name: "Mock 수집기" },
  driveSync: { id: "010000000000", display_name: "Google Drive 동기화" },
} satisfies Record<string, ActorReference>;

/** The signed-in user for the mock. Reviewer role; cannot review own submissions. */
export const CURRENT_USER: ActorReference = evidenceActors.jaeyoon;

export const assignableActors: ActorReference[] = [evidenceActors.kim, evidenceActors.lee, evidenceActors.yuk, evidenceActors.jaeyoon, evidenceActors.park];

// --- evidence.evidence_assets -------------------------------------------------

export type AssetRow = {
  id: EvidenceAssetId;
  title: string;
  owner_instance_id: InstanceId;
  source_type: EvidenceSourceType;
  connector: EvidenceConnector | null;
  media_type: string;
  classification: Classification;
  default_reviewer: ActorReference | null;
  created_by: ActorReference;
  created_at: Timestamp;
  /** Set for synced sources; others get `EVD-<last 3 digits>`. Drive files use `GDRIVE-<instance>-<sha1(path)[:16]>` like the worker. */
  asset_key?: string;
};

// --- evidence.evidence_versions + latest evidence_version_reviews -------------

export type VersionRow = {
  id: EvidenceVersionId;
  evidence_asset_id: EvidenceAssetId;
  version_no: number;
  source_type: EvidenceSourceType;
  connector: EvidenceConnector | null;
  /** S3 object key. Never sent to the browser; downloads use a presigned URL. */
  storage_reference: string | null;
  original_url: string | null;
  file_name: string | null;
  size_bytes: number | null;
  sha256: string | null;
  content_status: EvidenceContentStatus;
  submitted_by: ActorReference;
  submitted_at: Timestamp;
  source_generated_at: Timestamp | null;
  collected_at: Timestamp | null;
  collection_job_id: Id | null;
  coverage_start: Timestamp | null;
  coverage_end: Timestamp | null;
  expires_at: Timestamp | null;
  reviewer: ActorReference | null;
  review_status: EvidenceReviewStatus;
  reviewed_by: ActorReference | null;
  reviewed_at: Timestamp | null;
  review_comment: string | null;
};

// --- evidence.control_evidence_links -----------------------------------------

export type LinkRow = {
  id: EvidenceLinkId;
  instance_control_id: InstanceControlId;
  evidence_asset_id: EvidenceAssetId;
  link_mode: EvidenceLinkMode;
  snapshot_version_id: EvidenceVersionId | null;
  linked_by: ActorReference;
  linked_at: Timestamp;
  unlinked_by: ActorReference | null;
  unlinked_at: Timestamp | null;
};

// --- evidence.evidence_requests + evidence_request_submissions ----------------

export type RequestRow = {
  id: EvidenceRequestId;
  instance_control_id: InstanceControlId;
  title: string;
  description: string;
  assignee: ActorReference;
  due_at: Timestamp;
  target_period_start: Timestamp | null;
  target_period_end: Timestamp | null;
  requested_by: ActorReference;
  created_at: Timestamp;
};

export type SubmissionRow = {
  id: Id;
  request_id: EvidenceRequestId;
  submission_no: number;
  evidence_version_id: EvidenceVersionId;
  submitted_by: ActorReference;
  submitted_at: Timestamp;
};

// --- ops collection jobs ------------------------------------------------------

export type CollectionJobRow = {
  id: Id;
  evidence_asset_id: EvidenceAssetId;
  connector: EvidenceConnector;
  status: "queued" | "running" | "succeeded" | "failed";
  failure_code: "permission_denied" | "source_unavailable" | "not_configured" | "storage_failed" | null;
  failure_detail: string | null;
  created_version_id: EvidenceVersionId | null;
  requested_at: Timestamp;
  finished_at: Timestamp | null;
};

/** Resolve the numeric Instance Control ID the other screens already route to. */
export function instanceControlIdFor(instanceId: InstanceId, controlCode: string): InstanceControlId {
  return controlItemPath(instanceId, controlCode).split("/").pop() ?? "";
}

export type InstanceControlRef = {
  id: InstanceControlId;
  instance_id: InstanceId;
  instance_name: string;
  control_key: string;
  title: string;
  owner: string;
};

function controlRef(instanceId: InstanceId, controlCode: string): InstanceControlRef {
  const control = findCommonControl(controlCode);
  const instance = findInstance(instanceId);
  return { id: instanceControlIdFor(instanceId, controlCode), instance_id: instance.id, instance_name: instance.name, control_key: control.id, title: control.title, owner: instance.owner };
}

const SERVICE_A = "030001000001";
const AWS_PLATFORM = "030001000004";

/** Instance Controls that appear in the evidence mock, keyed by code for readability. */
export const mockControls = {
  svcGov01: controlRef(SERVICE_A, "GOV-C-01"),
  svcGov02: controlRef(SERVICE_A, "GOV-C-02"),
  svcAst01: controlRef(SERVICE_A, "AST-C-01"),
  svcIam01: controlRef(SERVICE_A, "IAM-C-01"),
  svcIam03: controlRef(SERVICE_A, "IAM-C-03"),
  svcTvm01: controlRef(SERVICE_A, "TVM-C-01"),
  awsIam01: controlRef(AWS_PLATFORM, "IAM-C-01"),
  awsScf01: controlRef(AWS_PLATFORM, "SCF-C-01"),
  awsApp01: controlRef(AWS_PLATFORM, "APP-E-01"),
  awsCon01: controlRef(AWS_PLATFORM, "CON-C-01"),
  awsSns01: controlRef(AWS_PLATFORM, "SNS-C-01"),
};

function connectorUsage(control: InstanceControlRef, judgment: EvidenceConnectorSourceUsage["judgment"], collectedAt: string, versionId: string, connected = true): EvidenceConnectorSourceUsage {
  return {
    instance_control_id: control.id,
    instance: { id: control.instance_id, name: control.instance_name },
    common_control: { control_key: control.control_key, title: control.title },
    collected_at: collectedAt,
    judgment,
    observation_count: 1,
    connection_state: connected ? "connected" : "unconnected",
    snapshot_evidence_version_id: versionId,
  };
}

/** Connector sources whose results live only in Test & Review snapshots (`GET /evidence/connector-sources`). */
export const mockConnectorSources: EvidenceConnectorSource[] = [
  {
    source: "AWS S3 API",
    latest_collected_at: "2026-09-25T01:00:00Z",
    usages: [connectorUsage(mockControls.awsScf01, "passed", "2026-09-25T01:00:00Z", "120009000001")],
  },
  {
    source: "AWS IAM Credential Report",
    latest_collected_at: "2026-09-24T21:00:00Z",
    usages: [
      connectorUsage(mockControls.awsIam01, "failed", "2026-09-24T21:00:00Z", "120009000002"),
      connectorUsage(mockControls.svcIam03, "passed", "2026-09-24T21:00:00Z", "120009000003"),
    ],
  },
  {
    source: "Trivy secret scan",
    latest_collected_at: "2026-09-22T00:00:00Z",
    usages: [connectorUsage(mockControls.awsApp01, "inconclusive", "2026-09-22T00:00:00Z", "120009000004", false)],
  },
  {
    source: "AWS VPC Flow Logs",
    latest_collected_at: "2026-09-25T01:00:00Z",
    usages: [connectorUsage(mockControls.awsScf01, "passed", "2026-09-25T01:00:00Z", "120009000005")],
  },
  {
    source: "AWS CloudTrail + Wazuh",
    latest_collected_at: "2026-09-25T01:00:00Z",
    usages: [connectorUsage(mockControls.awsScf01, "passed", "2026-09-25T01:00:00Z", "120009000006")],
  },
  {
    source: "AWS Backup",
    latest_collected_at: "2026-09-25T00:30:00Z",
    usages: [connectorUsage(mockControls.awsCon01, "passed", "2026-09-25T00:30:00Z", "120009000017")],
  },
  {
    source: "AWS EC2 Security Groups",
    latest_collected_at: "2026-09-25T01:00:00Z",
    usages: [connectorUsage(mockControls.awsSns01, "failed", "2026-09-25T01:00:00Z", "120009000018")],
  },
  {
    source: "AWS VPC Network ACLs",
    latest_collected_at: "2026-09-25T01:00:00Z",
    usages: [connectorUsage(mockControls.awsSns01, "failed", "2026-09-25T01:00:00Z", "120009000018")],
  },
  {
    source: "AWS VPC Route Tables",
    latest_collected_at: "2026-09-25T01:00:00Z",
    usages: [connectorUsage(mockControls.awsSns01, "failed", "2026-09-25T01:00:00Z", "120009000018")],
  },
  {
    source: "Wazuh Syscheck",
    latest_collected_at: "2026-09-25T01:00:00Z",
    usages: [connectorUsage(mockControls.awsScf01, "passed", "2026-09-25T01:00:00Z", "120009000007"), connectorUsage(mockControls.svcAst01, "passed", "2026-09-25T01:00:00Z", "120009000008")],
  },
  {
    source: "Wazuh indexer alerts",
    latest_collected_at: "2026-09-10T01:00:00Z",
    usages: [connectorUsage(mockControls.svcGov02, "failed", "2026-09-10T01:00:00Z", "120009000009")],
  },
  {
    source: "Prowler OSS",
    latest_collected_at: "2026-09-24T03:00:00Z",
    usages: [connectorUsage(mockControls.svcTvm01, "passed", "2026-09-24T03:00:00Z", "120009000010"), connectorUsage(mockControls.awsScf01, "passed", "2026-09-24T03:00:00Z", "120009000011")],
  },
  {
    source: "Greenbone",
    latest_collected_at: "2026-09-23T03:00:00Z",
    usages: [connectorUsage(mockControls.svcTvm01, "inconclusive", "2026-09-23T03:00:00Z", "120009000012")],
  },
  {
    source: "GitHub REST API",
    latest_collected_at: "2026-09-25T02:00:00Z",
    usages: [connectorUsage(mockControls.awsApp01, "passed", "2026-09-25T02:00:00Z", "120009000013"), connectorUsage(mockControls.awsIam01, "failed", "2026-09-25T02:00:00Z", "120009000014")],
  },
  {
    source: "Microsoft Graph Users",
    latest_collected_at: "2026-09-25T02:00:00Z",
    usages: [connectorUsage(mockControls.awsIam01, "failed", "2026-09-25T02:00:00Z", "120009000015"), connectorUsage(mockControls.svcIam01, "passed", "2026-09-25T02:00:00Z", "120009000016")],
  },
];

function seen(source: string, target: string, judgment: LiveVerificationObservation["judgment"], summary: string, at = "2026-09-25T02:00:00Z", extra: Partial<LiveVerificationObservation> = {}): LiveVerificationObservation {
  return { source, target, reference: `mock:${source}`, observed_at: at, judgment, summary, simulated: true, ...extra };
}

const IAM = "AWS IAM Credential Report";

/** Latest Test & Review snapshot observations per control (`GET …/verification` → live_observations). */
export const mockLiveObservations: Record<InstanceControlId, LiveVerificationObservation[]> = {
  [mockControls.awsIam01.id]: [
    seen(IAM, "alice.kim", "passed", "Entra 활성 사용자와 일치합니다. 콘솔 MFA 활성."),
    seen(IAM, "bob.lee", "failed", "Entra에 없는 IAM 사용자인데 액세스 키 1개가 활성입니다(마지막 사용 41일 전)."),
    seen(IAM, "ci-deployer", "passed", "승인된 서비스 계정입니다. 콘솔 비밀번호 없음, 액세스 키 1개."),
    seen(IAM, "jaeyoon.park", "passed", "Entra 활성 사용자와 일치합니다. 콘솔 MFA 활성."),
    seen(IAM, "<root_account>", "passed", "루트 계정 MFA 활성, 액세스 키 없음."),
    seen("Microsoft Graph Users", "Entra tenant", "passed", "Entra 사용자 14명(활성 12명)을 대조 기준으로 읽었습니다."),
    seen("GitHub REST API", "whs4-GapZer0", "failed", "조직 멤버 1명(legacy-bot)이 대응하는 Entra 사용자가 없습니다."),
  ],
  [mockControls.svcIam01.id]: [
    seen(IAM, "alice.kim", "passed", "Entra 활성 사용자와 일치합니다. 콘솔 MFA 활성."),
    seen(IAM, "jaeyoon.park", "passed", "Entra 활성 사용자와 일치합니다. 콘솔 MFA 활성."),
    seen("Microsoft Graph Users", "Entra tenant", "passed", "Entra 사용자 14명(활성 12명)을 대조 기준으로 읽었습니다."),
  ],
  [mockControls.svcGov01.id]: [
    seen("Google Drive", "01_정보보호및개인정보보호_정책서.pdf · 개정 이력", "passed", "2026-09-02 개정본이 최신이며 정보보호최고책임자 승인 서명이 있습니다.", "2026-09-25T01:00:00Z"),
    seen("Google Drive", "01_정보보호및개인정보보호_정책서.pdf · 검토 주기", "passed", "연 1회 검토 주기 안에 있습니다(직전 검토 2026-09-02).", "2026-09-25T01:00:00Z"),
  ],
  [mockControls.svcGov01.id]: [
    seen("Google Drive", "01_정보보호및개인정보보호_정책서.pdf · 개정 이력", "passed", "2026-09-02 개정본이 최신이며 정보보호최고책임자 승인 서명이 있습니다.", "2026-09-25T01:00:00Z"),
    seen("Google Drive", "01_정보보호및개인정보보호_정책서.pdf · 검토 주기", "passed", "연 1회 검토 주기 안에 있습니다(직전 검토 2026-09-02).", "2026-09-25T01:00:00Z"),
  ],
  [mockControls.svcIam03.id]: [
    seen("Google Drive", "05_인원·권한_관리대장.xlsx · personnel", "passed", "퇴사자 3명, 부서 이동 2명이 기록돼 있고 처리일이 모두 채워져 있습니다.", "2026-09-24T21:00:00Z"),
    seen("Google Drive", "05_인원·권한_관리대장.xlsx · personnel", "passed", "퇴사자 3명, 부서 이동 2명이 기록돼 있고 처리일이 모두 채워져 있습니다.", "2026-09-24T21:00:00Z"),
    seen("Google Drive personnel · AWS IAM", "IAM 사람 계정", "passed", "퇴사자 3명 모두 유예일 안에 IAM 인증수단이 회수됐습니다.", "2026-09-24T21:00:00Z"),
    seen(IAM, "minsu.choi", "passed", "퇴사 처리된 계정입니다. 콘솔 비밀번호와 액세스 키가 모두 비활성.", "2026-09-24T21:00:00Z"),
  ],
  [mockControls.awsScf01.id]: [
    seen("AWS S3 API", "gapzero-audit-evidence-prod", "passed", "공개 접근 차단 4개 설정과 기본 암호화가 적용되었습니다.", "2026-09-25T01:00:00Z"),
    seen("AWS S3 API", "gapzero-exports", "passed", "공개 접근 차단 4개 설정과 기본 암호화가 적용되었습니다.", "2026-09-25T01:00:00Z"),
    seen("AWS VPC Flow Logs", "vpc-0a1b2c (prod)", "passed", "Flow Logs가 CloudWatch Logs로 전송 중입니다(ALL, 보존 365일).", "2026-09-25T01:00:00Z"),
    seen("AWS CloudTrail + Wazuh", "최근 24시간", "passed", "AWS 로그인 기록 38건(실패 2건)과 레벨 10 이상 Wazuh alert 0건을 읽었고 상관된 기록이 없습니다.", "2026-09-25T01:00:00Z"),
    seen("Wazuh Syscheck", "web-01", "passed", "무결성 감시 대상 214개 파일에 승인되지 않은 변경이 없습니다.", "2026-09-25T01:00:00Z"),
    seen("Prowler OSS", "s3_bucket_level_public_access_block", "passed", "버킷 6개 모두 통과.", "2026-09-24T03:00:00Z"),
  ],
  [mockControls.awsApp01.id]: [
    seen("Trivy secret scan", "Trivy report", "inconclusive", "TRIVY_SECRET_REPORT_URL 설정이 없습니다.", "2026-09-22T00:00:00Z", { connection_state: "unconnected" }),
    seen("GitHub REST API", "main", "passed", "필수 리뷰 1명, 상태 확인 2개, 강제 푸시 금지가 적용돼 있습니다."),
  ],
  [mockControls.awsCon01.id]: [
    seen("AWS Backup", "gapzero-daily (백업 계획)", "passed", "일일 백업 작업이 24시간 안에 성공했습니다. 보존 35일, 저장소 잠금 적용.", "2026-09-25T00:30:00Z"),
    seen("AWS Backup", "rds:gapzero-prod", "passed", "최근 복구 지점 2026-09-25 00:12, 암호화됨.", "2026-09-25T00:30:00Z"),
    seen("AWS Backup", "ebs:vol-0d4e (web-01)", "passed", "최근 복구 지점 2026-09-25 00:20, 암호화됨.", "2026-09-25T00:30:00Z"),
  ],
  [mockControls.awsSns01.id]: [
    seen("AWS EC2 Security Groups", "sg-0f31 (bastion)", "failed", "0.0.0.0/0에서 22번 포트 인바운드를 허용합니다. NetBox 승인 기준선에 없는 규칙입니다.", "2026-09-25T01:00:00Z"),
    seen("AWS EC2 Security Groups", "sg-0a17 (web)", "passed", "443·80 인바운드만 공개되어 승인 기준선과 일치합니다.", "2026-09-25T01:00:00Z"),
    seen("AWS VPC Network ACLs", "acl-0c22 (prod-private)", "passed", "승인 기준선과 규칙 12개가 일치합니다.", "2026-09-25T01:00:00Z"),
    seen("AWS VPC Route Tables", "rtb-09b1 (prod-private)", "passed", "0.0.0.0/0 경로가 NAT 게이트웨이로만 나갑니다.", "2026-09-25T01:00:00Z"),
  ],
  [mockControls.svcAst01.id]: [
    seen("Wazuh Syscheck", "hr-01", "passed", "무결성 감시 대상 96개 파일에 승인되지 않은 변경이 없습니다.", "2026-09-25T01:00:00Z"),
  ],
  [mockControls.svcGov02.id]: [
    seen("Google Drive", "03_위험관리_절차서.pdf · 위험 평가 기준", "inconclusive", "위험 수용 기준표가 2025년판입니다. 2026년 개정 여부를 확인해야 합니다.", "2026-09-25T01:00:00Z"),
    seen("Google Drive", "03_위험관리_절차서.pdf · 위험 평가 기준", "inconclusive", "위험 수용 기준표가 2025년판입니다. 2026년 개정 여부를 확인해야 합니다.", "2026-09-25T01:00:00Z"),
    seen("Wazuh indexer alerts", "rule 5710 (sshd 인증 실패 반복)", "failed", "레벨 10 alert 2건이 7일 넘게 처리되지 않았습니다.", "2026-09-10T01:00:00Z"),
  ],
  [mockControls.svcTvm01.id]: [
    seen("Prowler OSS", "iam_user_mfa_enabled_console_access", "passed", "콘솔 접근 사용자 4명 모두 MFA 활성.", "2026-09-24T03:00:00Z"),
    seen("Greenbone", "full and fast · 10.0.0.0/24", "inconclusive", "완료된 스캔 보고서가 7일 넘게 없습니다.", "2026-09-23T03:00:00Z"),
  ],
};

export function findMockControl(instanceControlId: InstanceControlId): InstanceControlRef | undefined {
  const known = Object.values(mockControls).find((control) => control.id === instanceControlId);
  if (known || !/^09\d{10}$/.test(instanceControlId)) return known;
  const { instance, control } = findControlItem(instanceControlId);
  return { id: instanceControlId, instance_id: instance.id, instance_name: instance.name, control_key: control.id, title: control.title, owner: instance.owner };
}

/** Controls that are in scope for the audit bundle of each Instance (DB: applicability decisions). */
export function applicableControls(instanceId: InstanceId): InstanceControlRef[] {
  return Object.values(mockControls).filter((control) => control.instance_id === instanceId);
}

const { kim, yuk, jaeyoon, park, awsConnector, githubConnector, mockConnector, driveSync } = evidenceActors;

function version(row: Partial<VersionRow> & Pick<VersionRow, "id" | "evidence_asset_id" | "version_no" | "submitted_by" | "submitted_at" | "review_status">): VersionRow {
  return {
    source_type: "manual_upload",
    connector: null,
    storage_reference: `evidence/0001/${row.evidence_asset_id}/${row.id}/${row.id.slice(-6)}-obj`,
    original_url: null,
    file_name: null,
    size_bytes: 180_000,
    sha256: `sha256:${row.id.padEnd(64, "a").slice(0, 64)}`,
    content_status: "available",
    source_generated_at: null,
    collected_at: null,
    collection_job_id: null,
    coverage_start: null,
    coverage_end: null,
    expires_at: null,
    reviewer: yuk,
    reviewed_by: null,
    reviewed_at: null,
    review_comment: null,
    ...row,
  };
}

export const seedAssets: AssetRow[] = [
  { id: "110001000001", title: "AWS IAM Credential Report", owner_instance_id: SERVICE_A, source_type: "connector", connector: "aws_iam", media_type: "text/csv", classification: "confidential", default_reviewer: yuk, created_by: awsConnector, created_at: "2026-05-17T01:00:00Z" },
  { id: "110001000002", title: "퇴사자 계정 회수 내역", owner_instance_id: SERVICE_A, source_type: "manual_upload", connector: null, media_type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", classification: "confidential", default_reviewer: jaeyoon, created_by: park, created_at: "2026-09-10T02:00:00Z" },
  { id: "110001000003", title: "main 브랜치 보호 설정", owner_instance_id: AWS_PLATFORM, source_type: "connector", connector: "github", media_type: "application/json", classification: "internal", default_reviewer: yuk, created_by: githubConnector, created_at: "2026-08-15T00:00:00Z" },
  { id: "110001000004", title: "정보보호 전략·정책", owner_instance_id: SERVICE_A, source_type: "manual_upload", connector: null, media_type: "application/pdf", classification: "internal", default_reviewer: yuk, created_by: kim, created_at: "2025-03-31T00:00:00Z" },
  { id: "110001000005", title: "경영진 보고·승인 기록", owner_instance_id: SERVICE_A, source_type: "manual_upload", connector: null, media_type: "application/pdf", classification: "internal", default_reviewer: yuk, created_by: park, created_at: "2026-07-02T00:00:00Z" },
  { id: "110001000006", title: "KPI/KRI 및 개선계획", owner_instance_id: SERVICE_A, source_type: "manual_upload", connector: null, media_type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", classification: "internal", default_reviewer: yuk, created_by: jaeyoon, created_at: "2026-09-12T00:00:00Z" },
  { id: "110001000007", title: "자산 목록", owner_instance_id: SERVICE_A, source_type: "manual_upload", connector: null, media_type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", classification: "internal", default_reviewer: yuk, created_by: kim, created_at: "2026-04-01T00:00:00Z" },
  { id: "110001000008", title: "취약점 점검 결과", owner_instance_id: SERVICE_A, source_type: "link", connector: null, media_type: "text/html", classification: "confidential", default_reviewer: yuk, created_by: kim, created_at: "2026-08-20T00:00:00Z" },
  { id: "110001000009", title: "보안 설정 점검 결과 (Mock)", owner_instance_id: AWS_PLATFORM, source_type: "connector", connector: "mock", media_type: "application/json", classification: "internal", default_reviewer: yuk, created_by: mockConnector, created_at: "2026-09-01T00:00:00Z" },
  { id: "110001000010", title: "위험등록부 검토본", owner_instance_id: SERVICE_A, source_type: "manual_upload", connector: null, media_type: "application/pdf", classification: "internal", default_reviewer: jaeyoon, created_by: park, created_at: "2026-09-19T00:00:00Z" },
  // Documents the worker syncs from the team's Google Drive folder (sheet_documents.py).
  { id: "110001000011", asset_key: "GDRIVE-030001000001-4f1c2a9be07d3c51", title: "01_정보보호및개인정보보호_정책서", owner_instance_id: SERVICE_A, source_type: "connector", connector: null, media_type: "application/pdf", classification: "internal", default_reviewer: yuk, created_by: driveSync, created_at: "2026-06-01T00:00:00Z" },
  { id: "110001000012", asset_key: "GDRIVE-030001000001-9a03e5d17c2b6f48", title: "05_인원·권한_관리대장", owner_instance_id: SERVICE_A, source_type: "connector", connector: null, media_type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", classification: "confidential", default_reviewer: jaeyoon, created_by: driveSync, created_at: "2026-06-01T00:00:00Z" },
  { id: "110001000013", asset_key: "GDRIVE-030001000001-c82d77e0a14f9b35", title: "03_위험관리_절차서", owner_instance_id: SERVICE_A, source_type: "connector", connector: null, media_type: "application/pdf", classification: "internal", default_reviewer: yuk, created_by: driveSync, created_at: "2026-06-01T00:00:00Z" },
];

export const seedVersions: VersionRow[] = [
  // AWS IAM Credential Report: v5 waits for review while v4 stays usable.
  version({ id: "120001000001", evidence_asset_id: "110001000001", version_no: 3, source_type: "connector", connector: "aws_iam", file_name: "credential-report-2026-06-16.csv", submitted_by: awsConnector, submitted_at: "2026-06-16T00:10:00Z", source_generated_at: "2026-06-15T22:41:00Z", collected_at: "2026-06-16T00:10:00Z", collection_job_id: "220001000001", expires_at: "2026-08-15T14:59:59Z", review_status: "accepted", reviewed_by: yuk, reviewed_at: "2026-06-17T01:00:00Z" }),
  version({ id: "120001000002", evidence_asset_id: "110001000001", version_no: 4, source_type: "connector", connector: "aws_iam", file_name: "credential-report-2026-08-17.csv", submitted_by: awsConnector, submitted_at: "2026-08-17T00:10:00Z", source_generated_at: "2026-08-16T21:05:00Z", collected_at: "2026-08-17T00:10:00Z", collection_job_id: "220001000002", expires_at: "2026-11-01T14:59:59Z", review_status: "accepted", reviewed_by: yuk, reviewed_at: "2026-08-18T02:00:00Z" }),
  version({ id: "120001000003", evidence_asset_id: "110001000001", version_no: 5, source_type: "connector", connector: "aws_iam", file_name: "credential-report-2026-09-22.csv", submitted_by: awsConnector, submitted_at: "2026-09-22T00:10:00Z", source_generated_at: "2026-09-21T23:30:00Z", collected_at: "2026-09-22T00:10:00Z", collection_job_id: "220001000003", expires_at: "2026-12-21T14:59:59Z", review_status: "pending_review" }),
  // 퇴사자 계정 회수 내역: v1 rejected for the wrong period, v2 resubmitted.
  version({ id: "120001000004", evidence_asset_id: "110001000002", version_no: 1, file_name: "leaver-accounts-2026-07.xlsx", submitted_by: park, submitted_at: "2026-09-10T02:00:00Z", coverage_start: "2026-06-30T15:00:00Z", coverage_end: "2026-07-31T14:59:59Z", reviewer: jaeyoon, review_status: "rejected", reviewed_by: jaeyoon, reviewed_at: "2026-09-11T05:00:00Z", review_comment: "요청한 8월 자료 대신 7월 자료가 제출되었습니다." }),
  version({ id: "120001000005", evidence_asset_id: "110001000002", version_no: 2, file_name: "leaver-accounts-2026-08.xlsx", submitted_by: park, submitted_at: "2026-09-21T06:00:00Z", coverage_start: "2026-07-31T15:00:00Z", coverage_end: "2026-08-31T14:59:59Z", reviewer: jaeyoon, review_status: "pending_review" }),
  // main 브랜치 보호 설정: the only accepted version has expired.
  version({ id: "120001000006", evidence_asset_id: "110001000003", version_no: 1, source_type: "connector", connector: "github", file_name: "branch-protection-main.json", size_bytes: 4_200, submitted_by: githubConnector, submitted_at: "2026-08-15T00:00:00Z", source_generated_at: "2026-08-15T00:00:00Z", collected_at: "2026-08-15T00:00:00Z", collection_job_id: "220001000004", expires_at: "2026-09-20T14:59:59Z", review_status: "accepted", reviewed_by: yuk, reviewed_at: "2026-08-16T00:00:00Z" }),
  // 정보보호 전략·정책
  version({ id: "120001000007", evidence_asset_id: "110001000004", version_no: 2, file_name: "security-strategy-policy-v2.pdf", submitted_by: kim, submitted_at: "2025-03-31T00:00:00Z", expires_at: "2026-03-31T14:59:59Z", review_status: "accepted", reviewed_by: yuk, reviewed_at: "2025-04-02T00:00:00Z" }),
  version({ id: "120001000008", evidence_asset_id: "110001000004", version_no: 3, file_name: "security-strategy-policy-v3.pdf", submitted_by: kim, submitted_at: "2026-03-30T00:00:00Z", expires_at: "2027-03-31T14:59:59Z", review_status: "accepted", reviewed_by: yuk, reviewed_at: "2026-04-01T00:00:00Z" }),
  // 경영진 보고·승인 기록: usable but expires within 7 days.
  version({ id: "120001000009", evidence_asset_id: "110001000005", version_no: 1, file_name: "security-committee-minutes-q2.pdf", submitted_by: park, submitted_at: "2026-07-02T00:00:00Z", expires_at: "2026-09-30T14:59:59Z", review_status: "accepted", reviewed_by: yuk, reviewed_at: "2026-07-03T00:00:00Z" }),
  // KPI/KRI: submitted by the current user, so the current user cannot review it.
  version({ id: "120001000010", evidence_asset_id: "110001000006", version_no: 1, file_name: "risk-kpi-kri-improvement-plan.xlsx", submitted_by: jaeyoon, submitted_at: "2026-09-12T00:00:00Z", review_status: "rejected", reviewed_by: yuk, reviewed_at: "2026-09-18T00:00:00Z", review_comment: "KRI 임계치 변경 승인자 서명이 누락되었습니다." }),
  version({ id: "120001000011", evidence_asset_id: "110001000006", version_no: 2, file_name: "risk-kpi-kri-improvement-plan-signed.xlsx", submitted_by: jaeyoon, submitted_at: "2026-09-23T00:00:00Z", review_status: "pending_review" }),
  // 자산 목록
  version({ id: "120001000012", evidence_asset_id: "110001000007", version_no: 1, file_name: "asset-inventory-2026-q1.xlsx", submitted_by: kim, submitted_at: "2026-04-01T00:00:00Z", expires_at: "2026-07-01T14:59:59Z", review_status: "accepted", reviewed_by: yuk, reviewed_at: "2026-04-02T00:00:00Z" }),
  version({ id: "120001000013", evidence_asset_id: "110001000007", version_no: 2, file_name: "asset-inventory-2026-q3.xlsx", submitted_by: kim, submitted_at: "2026-07-01T00:00:00Z", expires_at: "2026-12-31T14:59:59Z", review_status: "accepted", reviewed_by: yuk, reviewed_at: "2026-07-02T00:00:00Z" }),
  // 취약점 점검 결과: URL only, original not stored.
  version({ id: "120001000014", evidence_asset_id: "110001000008", version_no: 1, source_type: "link", storage_reference: null, sha256: null, size_bytes: null, original_url: "https://wiki.example.com/security/vuln-scan-2026-08", submitted_by: kim, submitted_at: "2026-08-20T00:00:00Z", expires_at: "2026-11-20T14:59:59Z", review_status: "accepted", reviewed_by: yuk, reviewed_at: "2026-08-21T00:00:00Z" }),
  // Mock connector sample
  version({ id: "120001000015", evidence_asset_id: "110001000009", version_no: 1, source_type: "connector", connector: "mock", file_name: "mock-config-check.json", size_bytes: 2_100, submitted_by: mockConnector, submitted_at: "2026-09-01T00:00:00Z", collected_at: "2026-09-01T00:00:00Z", source_generated_at: "2026-09-01T00:00:00Z", collection_job_id: "220001000005", expires_at: "2026-12-01T14:59:59Z", review_status: "accepted", reviewed_by: yuk, reviewed_at: "2026-09-02T00:00:00Z" }),
  // 위험등록부 검토본: rejected, no usable version.
  // Drive documents: a new version only when the file changes.
  version({ id: "120001000017", evidence_asset_id: "110001000011", version_no: 2, source_type: "connector", file_name: "01_정보보호및개인정보보호_정책서.pdf", size_bytes: 412_000, submitted_by: driveSync, submitted_at: "2026-09-03T01:00:00Z", source_generated_at: "2026-09-02T08:12:00Z", collected_at: "2026-09-03T01:00:00Z", review_status: "accepted", reviewed_by: yuk, reviewed_at: "2026-09-04T00:00:00Z" }),
  version({ id: "120001000018", evidence_asset_id: "110001000012", version_no: 4, source_type: "connector", file_name: "05_인원·권한_관리대장.xlsx", size_bytes: 96_000, submitted_by: driveSync, submitted_at: "2026-09-24T21:00:00Z", source_generated_at: "2026-09-24T09:40:00Z", collected_at: "2026-09-24T21:00:00Z", review_status: "accepted", reviewed_by: jaeyoon, reviewed_at: "2026-09-25T00:30:00Z" }),
  version({ id: "120001000019", evidence_asset_id: "110001000013", version_no: 1, source_type: "connector", file_name: "03_위험관리_절차서.pdf", size_bytes: 268_000, submitted_by: driveSync, submitted_at: "2026-06-01T00:00:00Z", source_generated_at: "2026-05-28T05:00:00Z", collected_at: "2026-06-01T00:00:00Z", review_status: "accepted", reviewed_by: yuk, reviewed_at: "2026-06-02T00:00:00Z" }),
  version({ id: "120001000016", evidence_asset_id: "110001000010", version_no: 1, file_name: "risk-register-review.pdf", submitted_by: park, submitted_at: "2026-09-19T00:00:00Z", reviewer: jaeyoon, review_status: "rejected", reviewed_by: jaeyoon, reviewed_at: "2026-09-20T00:00:00Z", review_comment: "검토 책임자 서명이 누락되었습니다." }),
];

function link(id: string, control: InstanceControlRef, assetId: EvidenceAssetId, linkedAt: Timestamp, extra: Partial<LinkRow> = {}): LinkRow {
  return { id, instance_control_id: control.id, evidence_asset_id: assetId, link_mode: "rolling", snapshot_version_id: null, linked_by: kim, linked_at: linkedAt, unlinked_by: null, unlinked_at: null, ...extra };
}

const c = mockControls;

export const seedLinks: LinkRow[] = [
  link("140001000001", c.svcIam01, "110001000001", "2026-05-17T01:00:00Z"),
  link("140001000002", c.svcIam03, "110001000001", "2026-05-17T01:00:00Z"),
  link("140001000003", c.awsIam01, "110001000001", "2026-06-20T01:00:00Z", { linked_by: jaeyoon }),
  link("140001000004", c.svcIam03, "110001000002", "2026-09-10T02:00:00Z", { linked_by: park }),
  link("140001000005", c.awsScf01, "110001000003", "2026-08-15T00:00:00Z", { linked_by: jaeyoon }),
  link("140001000006", c.awsApp01, "110001000003", "2026-08-15T00:00:00Z", { linked_by: jaeyoon }),
  link("140001000007", c.svcGov01, "110001000004", "2025-03-31T00:00:00Z"),
  link("140001000008", c.svcGov02, "110001000004", "2025-03-31T00:00:00Z"),
  link("140001000009", c.svcGov01, "110001000005", "2026-07-02T00:00:00Z", { linked_by: park }),
  link("140001000010", c.svcGov01, "110001000006", "2026-09-12T00:00:00Z", { linked_by: jaeyoon }),
  link("140001000011", c.svcAst01, "110001000007", "2026-04-01T00:00:00Z"),
  link("140001000012", c.svcTvm01, "110001000008", "2026-08-20T00:00:00Z"),
  link("140001000013", c.awsScf01, "110001000009", "2026-09-01T00:00:00Z", { linked_by: jaeyoon }),
  link("140001000014", c.svcGov01, "110001000010", "2026-09-19T00:00:00Z", { linked_by: park }),
  link("140001000031", c.svcGov01, "110001000011", "2026-06-01T00:00:00Z", { linked_by: evidenceActors.driveSync }),
  link("140001000032", c.svcGov02, "110001000011", "2026-06-01T00:00:00Z", { linked_by: evidenceActors.driveSync }),
  link("140001000033", c.awsScf01, "110001000011", "2026-06-01T00:00:00Z", { linked_by: evidenceActors.driveSync }),
  link("140001000034", c.svcIam03, "110001000012", "2026-06-01T00:00:00Z", { linked_by: evidenceActors.driveSync }),
  link("140001000035", c.svcIam01, "110001000012", "2026-06-01T00:00:00Z", { linked_by: evidenceActors.driveSync }),
  link("140001000036", c.svcGov02, "110001000013", "2026-06-01T00:00:00Z", { linked_by: evidenceActors.driveSync }),
  // Unlinked in September: still part of an audit bundle dated in August.
  link("140001000015", c.svcTvm01, "110001000007", "2026-04-01T00:00:00Z", { unlinked_by: kim, unlinked_at: "2026-09-05T00:00:00Z" }),
];

export const seedRequests: RequestRow[] = [
  { id: "130001000001", instance_control_id: c.svcGov01.id, title: "3분기 정보보호위원회 회의록", description: "3분기 위원회 회의록과 경영진 서명 페이지를 제출해 주세요.", assignee: kim, due_at: "2026-09-29T14:59:59Z", target_period_start: "2026-06-30T15:00:00Z", target_period_end: "2026-09-30T14:59:59Z", requested_by: yuk, created_at: "2026-09-15T00:00:00Z" },
  { id: "130001000002", instance_control_id: c.svcGov01.id, title: "KPI/KRI 변경 승인 근거", description: "KRI 임계치 변경에 대한 승인자 서명과 적용일이 포함된 자료.", assignee: jaeyoon, due_at: "2026-09-24T14:59:59Z", target_period_start: null, target_period_end: null, requested_by: yuk, created_at: "2026-09-08T00:00:00Z" },
  { id: "130001000003", instance_control_id: c.svcGov01.id, title: "위험등록부 검토 서명본", description: "분기 위험등록부 검토 결과와 검토 책임자 서명.", assignee: park, due_at: "2026-09-24T14:59:59Z", target_period_start: "2026-06-30T15:00:00Z", target_period_end: "2026-09-30T14:59:59Z", requested_by: jaeyoon, created_at: "2026-09-12T00:00:00Z" },
  { id: "130001000004", instance_control_id: c.svcGov01.id, title: "정보보호 전략·정책 연간 개정본", description: "2026년 개정 승인본.", assignee: kim, due_at: "2026-03-31T14:59:59Z", target_period_start: "2026-01-01T00:00:00Z", target_period_end: "2026-12-31T14:59:59Z", requested_by: yuk, created_at: "2026-03-01T00:00:00Z" },
  { id: "130001000005", instance_control_id: c.svcIam03.id, title: "8월 퇴사자 계정 회수 내역", description: "8월 퇴사자 전원의 계정 비활성화 일시와 처리자.", assignee: park, due_at: "2026-09-25T14:59:59Z", target_period_start: "2026-07-31T15:00:00Z", target_period_end: "2026-08-31T14:59:59Z", requested_by: jaeyoon, created_at: "2026-09-05T00:00:00Z" },
  { id: "130001000006", instance_control_id: c.svcIam03.id, title: "분기 권한 목록", description: "3분기 말 기준 시스템별 권한 보유자 목록.", assignee: kim, due_at: "2026-09-22T14:59:59Z", target_period_start: "2026-06-30T15:00:00Z", target_period_end: "2026-09-30T14:59:59Z", requested_by: jaeyoon, created_at: "2026-09-01T00:00:00Z" },
  { id: "130001000007", instance_control_id: c.awsScf01.id, title: "브랜치 보호 설정 갱신", description: "만료된 main 브랜치 보호 설정 수집본을 갱신해 주세요.", assignee: jaeyoon, due_at: "2026-09-20T14:59:59Z", target_period_start: null, target_period_end: null, requested_by: yuk, created_at: "2026-09-10T00:00:00Z" },
];

export const seedSubmissions: SubmissionRow[] = [
  { id: "230001000001", request_id: "130001000002", submission_no: 1, evidence_version_id: "120001000010", submitted_by: jaeyoon, submitted_at: "2026-09-12T00:00:00Z" },
  { id: "230001000002", request_id: "130001000002", submission_no: 2, evidence_version_id: "120001000011", submitted_by: jaeyoon, submitted_at: "2026-09-23T00:00:00Z" },
  { id: "230001000003", request_id: "130001000003", submission_no: 1, evidence_version_id: "120001000016", submitted_by: park, submitted_at: "2026-09-19T00:00:00Z" },
  { id: "230001000004", request_id: "130001000004", submission_no: 1, evidence_version_id: "120001000008", submitted_by: kim, submitted_at: "2026-03-30T00:00:00Z" },
  { id: "230001000005", request_id: "130001000005", submission_no: 1, evidence_version_id: "120001000004", submitted_by: park, submitted_at: "2026-09-10T02:00:00Z" },
  { id: "230001000006", request_id: "130001000005", submission_no: 2, evidence_version_id: "120001000005", submitted_by: park, submitted_at: "2026-09-21T06:00:00Z" },
];

export const seedCollectionJobs: CollectionJobRow[] = [
  { id: "220001000006", evidence_asset_id: "110001000009", connector: "mock", status: "failed", failure_code: "permission_denied", failure_detail: "수집 역할에 config:DescribeConfigRules 권한이 없어 조회하지 못했습니다. 설정이 없는 것으로 판단하지 않았습니다.", created_version_id: null, requested_at: "2026-09-25T01:00:00Z", finished_at: "2026-09-25T01:00:12Z" },
];
