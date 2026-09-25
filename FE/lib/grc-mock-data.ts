import type {
  ActorReference,
  Instance as ApiInstance,
  InstanceComplianceMetric,
  InstanceControlRegister,
  InstanceControlRegisterRow,
  InstanceControlSummary,
  InstanceOverview,
  InstanceType as ApiInstanceType,
  LatestJudgment,
} from "@/lib/api-types";

export type InstanceType = "법인" | "서비스" | "시스템";
export type ReviewStatus = "통과" | "개선 필요" | "미시험" | "확인 대기" | "확인 완료" | "만료";

export type DomainRate = {
  name: string;
  rate: number;
};

export type InstanceSummary = {
  id: string;
  name: string;
  type: InstanceType;
  owner: string;
  appliedControls: number;
  totalControls: number;
  compliantControls: number;
  openIssues: number;
  domainRates: DomainRate[];
  failControls: string[];
};

export type EvidenceRecord = {
  id: string;
  title: string;
  scope: string;
  latestVersion: string;
  usableVersion: string;
  source: "자동 수집 · AWS" | "자동 수집 · GitHub" | "파일 업로드";
  status: Extract<ReviewStatus, "확인 대기" | "확인 완료" | "만료">;
  validUntil: string;
  usedBy: number;
  submitter: string;
  reviewer: string;
  versions: Array<{ version: string; submittedAt: string; submitter: string; status: ReviewStatus }>;
  controls: string[];
};

export type ActionRecord = {
  id: string;
  kind: "개선과제" | "예외";
  control: string;
  instance: string;
  source: string;
  owner: string;
  due: string;
  status: string;
  rationale: string;
  history: string;
};

export type ControlClass = "Common" | "Enhancement" | "Local";

export type CommonControl = {
  id: string;
  title: string;
  summary: string;
  controlClass: ControlClass;
  domain: string;
  owner: string;
  ismsP: string;
  nistCsf: string;
  generatedInstances: number;
};

export const instances: InstanceSummary[] = [
  {
    id: "030001000001",
    name: "고객 서비스 A",
    type: "서비스",
    owner: "김대리",
    appliedControls: 112,
    totalControls: 120,
    compliantControls: 76,
    openIssues: 5,
    domainRates: [
      { name: "Governance", rate: 82 }, { name: "Asset management", rate: 75 }, { name: "IAM", rate: 60 }, { name: "Human resource security", rate: 54 },
      { name: "Information protection", rate: 47 }, { name: "Info. security assurance", rate: 68 }, { name: "Legal and compliance", rate: 71 }, { name: "Secure configuration", rate: 38 },
      { name: "Supplier relationships", rate: 22 }, { name: "Continuity", rate: 30 }, { name: "Application security", rate: 41 }, { name: "System & network security", rate: 44 },
      { name: "Physical security", rate: 12 }, { name: "Threat & vulnerability", rate: 26 }, { name: "Info. security event mgmt", rate: 18 },
    ],
    failControls: ["GZ-GOV-002", "GZ-GOV-006", "GZ-GOV-008", "GZ-GOV-012", "GZ-GOV-015"],
  },
  {
    id: "030001000002",
    name: "해외 법인 C",
    type: "법인",
    owner: "이과장",
    appliedControls: 98,
    totalControls: 120,
    compliantControls: 40,
    openIssues: 12,
    domainRates: [
      { name: "Governance", rate: 64 },
      { name: "IAM", rate: 38 },
      { name: "위협·취약점", rate: 29 },
      { name: "연속성", rate: 34 },
    ],
    failControls: ["GZ-GOV-002", "GZ-GOV-005", "GZ-GOV-008", "GZ-GOV-011", "GZ-GOV-015"],
  },
  {
    id: "030001000003",
    name: "본사 보안 플랫폼",
    type: "법인",
    owner: "육은서",
    appliedControls: 120,
    totalControls: 120,
    compliantControls: 112,
    openIssues: 2,
    domainRates: [
      { name: "Governance", rate: 94 },
      { name: "IAM", rate: 91 },
      { name: "정보보호", rate: 95 },
      { name: "운영 보안", rate: 90 },
    ],
    failControls: ["GZ-GOV-004", "GZ-GOV-010"],
  },
  {
    id: "030001000004",
    name: "AWS 운영 플랫폼",
    type: "시스템",
    owner: "재윤 이",
    appliedControls: 108,
    totalControls: 120,
    compliantControls: 102,
    openIssues: 1,
    domainRates: [
      { name: "Governance", rate: 96 },
      { name: "IAM", rate: 92 },
      { name: "정보보호", rate: 93 },
      { name: "운영 보안", rate: 95 },
    ],
    failControls: ["GZ-GOV-013"],
  },
];

export const evidenceRecords: EvidenceRecord[] = [
  {
    id: "EVD-401",
    title: "IAM 자격증명 보고서",
    scope: "고객 서비스 A",
    latestVersion: "v5",
    usableVersion: "v4",
    source: "자동 수집 · AWS",
    status: "확인 대기",
    validUntil: "36일 남음",
    usedBy: 3,
    submitter: "김대리",
    reviewer: "육은서",
    versions: [
      { version: "v5", submittedAt: "2026-09-22", submitter: "김대리", status: "확인 대기" },
      { version: "v4", submittedAt: "2026-08-17", submitter: "김대리", status: "확인 완료" },
    ],
    controls: ["PR.AA-05 권한 검토", "GZ-IAM-001 자격증명 수명주기 관리", "ID.AM-01 자산 인벤토리"],
  },
  {
    id: "EVD-402",
    title: "퇴사자 계정 회수 내역",
    scope: "고객 서비스 A",
    latestVersion: "v2",
    usableVersion: "v2",
    source: "파일 업로드",
    status: "확인 대기",
    validUntil: "미지정",
    usedBy: 1,
    submitter: "박과장",
    reviewer: "육은서",
    versions: [{ version: "v2", submittedAt: "2026-09-21", submitter: "박과장", status: "확인 대기" }],
    controls: ["PR.AA-05 권한 검토"],
  },
  {
    id: "EVD-403",
    title: "main 브랜치 보호 설정",
    scope: "AWS 운영 플랫폼",
    latestVersion: "v1",
    usableVersion: "—",
    source: "자동 수집 · GitHub",
    status: "만료",
    validUntil: "만료됨",
    usedBy: 2,
    submitter: "GitHub Connector",
    reviewer: "정세영",
    versions: [{ version: "v1", submittedAt: "2026-08-15", submitter: "GitHub Connector", status: "만료" }],
    controls: ["DE.CM-03 로그 모니터링", "PR.DS-01 암호화 설정"],
  },
];

export const actionRecords: ActionRecord[] = [
  { id: "ISS-12", kind: "개선과제", control: "접근권한 검토", instance: "고객 서비스 A", source: "시험 Fail", owner: "김대리", due: "D-3", status: "조치중", rationale: "퇴사자 계정 2건이 회수되지 않아 계정 회수 증적과 승인 기록의 보완이 필요합니다.", history: "2026-09-19 시험 Fail 기록 · 2026-09-20 담당자 배정" },
  { id: "ISS-09", kind: "개선과제", control: "백업 무결성", instance: "해외 법인 C", source: "Gap", owner: "이과장", due: "D+5", status: "열림", rationale: "최근 복구시험 결과가 연결되지 않아 증적 수집 또는 보상통제 검토가 필요합니다.", history: "2026-09-18 Gap 등록" },
  { id: "EXC-03", kind: "예외", control: "MFA 적용", instance: "고객 서비스 A", source: "보상통제", owner: "CISO", due: "D-5", status: "승인됨", rationale: "레거시 연동 계정은 MFA 적용이 불가해 월별 접근권한 검토와 특권계정 로그 점검으로 보상합니다.", history: "2026-09-15 CISO 승인 · 2026-09-27 재검토 예정" },
  { id: "EXC-01", kind: "예외", control: "공용계정 제거", instance: "해외 법인 C", source: "위험수용", owner: "CISO", due: "만료", status: "재검토 필요", rationale: "현장 장비 운영상 공용계정이 잔존해 연장 또는 개선 재개를 결정해야 합니다.", history: "2026-08-20 승인 · 2026-09-22 만료" },
];

// Framework_v0.1 시트의 Control ID·명칭·운영 문장에 맞춘 대표 레코드입니다.
// 카탈로그 통계(120/76/29/15)는 원본과 동일하고, 목록은 목업에서 즉시 탐색 가능한 표본입니다.
export const commonControls: CommonControl[] = [
  { id: "GZ-GOV-001", title: "전략 결과 검토·방향 조정", summary: "조직은 전략 결과를 검토·방향 조정하기 위한 관리체계 점검과 경영진 참여의 정책·절차·기술적 조치를 수립·이행한다.", controlClass: "Common", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.4.2, 1.1.1", nistCsf: "GV.OV-01", generatedInstances: 4 },
  { id: "GZ-GOV-002", title: "조직 맥락 기반 사이버보안 정책 수립·시행", summary: "조직은 맥락 기반 사이버보안 정책을 수립·전달·시행하고, 정책과 시행문서의 승인·전달·개정 이력을 관리한다.", controlClass: "Common", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.1.5, 2.1.1", nistCsf: "GV.PO-01", generatedInstances: 4 },
  { id: "GZ-GOV-003", title: "변화 반영 정책 검토·갱신·시행", summary: "조직은 대내외 환경 변화에 따라 정책과 시행문서를 정기 검토하고 필요한 제·개정과 이력관리를 수행한다.", controlClass: "Common", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "2.1.1", nistCsf: "GV.PO-02", generatedInstances: 4 },
  { id: "GZ-GOV-004", title: "위험관리 목표 수립·합의", summary: "조직은 위험관리 목표를 수립하고 경영진과 주요 이해관계자 간 합의·승인·변경 이력을 관리한다.", controlClass: "Common", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.2.3, 1.1.1", nistCsf: "GV.RM-01", generatedInstances: 4 },
  { id: "GZ-GOV-005", title: "위험선호도·위험허용치 관리", summary: "조직은 위험선호도와 위험허용치를 문서화하고 승인권자와 합의하여 정기적으로 재검토한다.", controlClass: "Common", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.2.3", nistCsf: "GV.RM-02", generatedInstances: 4 },
  { id: "GZ-GOV-006", title: "위험 대응 방향 수립·전달", summary: "조직은 식별·평가된 위험에 대해 수용·회피·전가·감소 등 대응방식을 선택하고 책임자·승인기준·이행계획을 정해 전달한다.", controlClass: "Common", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.2.4", nistCsf: "GV.RM-04", generatedInstances: 4 },
  { id: "GZ-GOV-007", title: "내·외부 위험정보 보고·공유체계 수립", summary: "조직은 내·외부 사이버보안 위험정보를 수집·평가하고 필요한 이해관계자에게 정해진 보고·공유체계로 전달한다.", controlClass: "Common", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.1.3, 1.3.2, 2.3.2", nistCsf: "GV.RM-05", generatedInstances: 4 },
  { id: "GZ-GOV-008", title: "위험 산정·기록·분류·우선순위 표준화", summary: "조직은 위험 산정·문서화·분류·우선순위화를 위한 표준 방법을 수립하고 위험관리 운영기록에 일관되게 적용한다.", controlClass: "Common", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.2.3", nistCsf: "GV.RM-06", generatedInstances: 4 },
  { id: "GZ-GOV-009", title: "경영진 책임성과 위험 인식 문화 조성", summary: "조직은 경영진의 정보보호 책임과 의사결정 역할을 문서화하고 인식제고·교육훈련의 운영성과를 검토한다.", controlClass: "Common", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.1.1, 1.1.2, 2.2.4", nistCsf: "GV.RR-01", generatedInstances: 4 },
  { id: "GZ-GOV-010", title: "위험관리 역할·책임·권한 관리", summary: "조직은 위험관리의 역할·책임·권한을 통제 책임 주체와 협업 부서별로 정의·전달·관리한다.", controlClass: "Common", domain: "Governance", owner: "정보보호 최고책임자(CISO) / 각 통제 책임부서장", ismsP: "1.1.3, 2.1.2, 1.1.2", nistCsf: "GV.RR-02", generatedInstances: 4 },
  { id: "GZ-GOV-011", title: "위험 전략에 상응하는 자원 할당", summary: "최고경영자와 경영진은 사이버보안 위험전략에 필요한 예산·인력·기술 자원을 승인·할당하고 운영성과를 정기 검토한다.", controlClass: "Common", domain: "Governance", owner: "최고경영자(CEO) / 경영진", ismsP: "1.1.6", nistCsf: "GV.RR-03", generatedInstances: 4 },
  { id: "GZ-GOV-012", title: "조직 미션-위험관리 방향 연계", summary: "조직은 미션을 위험관리 전략·우선순위에 반영하는 연계 절차를 정의하고 운영 결과를 검토해 개선계획과 Target Profile을 갱신한다.", controlClass: "Enhancement", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.1.4, 1.1.1, 1.2.3", nistCsf: "GV.OC-01", generatedInstances: 4 },
  { id: "GZ-GOV-013", title: "이해관계자 식별 및 요구사항 반영", summary: "조직은 내·외부 이해관계자를 식별하고 사이버보안 관련 요구사항과 기대를 위험관리 의사결정에 반영한다.", controlClass: "Enhancement", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.1.5, 1.4.1", nistCsf: "GV.OC-02", generatedInstances: 4 },
  { id: "GZ-GOV-014", title: "외부 이해관계자 기대 파악·소통", summary: "조직은 외부 이해관계자가 의존하는 핵심 목표·역량·서비스를 파악하고 승인된 절차에 따라 정기적으로 소통한다.", controlClass: "Enhancement", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.2.2, 1.1.4, 2.12.1", nistCsf: "GV.OC-04", generatedInstances: 4 },
  { id: "GZ-GOV-015", title: "위험 전략 검토 및 조정", summary: "조직은 조직·기술·법령 변화 또는 성과 검토 결과에 따라 위험관리 전략의 목표·우선순위·자원배분·대응 방향을 조정하고 기록한다.", controlClass: "Enhancement", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.4.2, 1.4.3", nistCsf: "GV.OV-02", generatedInstances: 4 },
  { id: "GZ-GOV-016", title: "사이버보안 위험관리 활동·결과의 ERM 통합", summary: "조직은 사이버보안 위험을 전사 위험등록부에 포함하고 평가·수용·경영진 보고·개선조치를 동일한 ERM 주기로 관리한다.", controlClass: "Enhancement", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.2.3", nistCsf: "GV.RM-03", generatedInstances: 4 },
];

export type ControlItemRoute = {
  id: string;
  scopeId: string;
  controlCode: string;
};

const controlItemRoutes: ControlItemRoute[] = instances.flatMap((instance, scopeIndex) =>
  commonControls.map((control, controlIndex) => ({
    id: `090001${String(scopeIndex * commonControls.length + controlIndex + 1).padStart(6, "0")}`,
    scopeId: instance.id,
    controlCode: control.id,
  })),
);

export function findInstance(id: string): InstanceSummary {
  return instances.find((instance) => instance.id === id) ?? instances[0];
}

export function findCommonControl(controlId: string): CommonControl {
  return commonControls.find((control) => control.id.toLowerCase() === controlId.toLowerCase()) ?? commonControls[0];
}

export function controlItemPath(scopeId: string, controlCode: string): string {
  const route = controlItemRoutes.find((item) => item.scopeId === scopeId && item.controlCode === controlCode);
  return route ? `/control-items/${route.id}` : `/instances/${scopeId}`;
}

export function controlItemsForCommonControl(controlCode: string) {
  return controlItemRoutes
    .filter((route) => route.controlCode === controlCode)
    .map((route) => ({
      ...route,
      scope: findInstance(route.scopeId),
    }));
}

export function findControlItem(itemId: string) {
  const route = controlItemRoutes.find((item) => item.id === itemId) ?? controlItemRoutes[0];
  return {
    instance: findInstance(route.scopeId),
    control: findCommonControl(route.controlCode),
  };
}

// ---------------------------------------------------------------------------
// API-shaped mock responses (lib/api-types.ts). The screens above still use the
// legacy shapes; these exports are for migrating them to the API contract.
// ---------------------------------------------------------------------------

const MOCK_AS_OF = "2026-09-25T00:00:00Z";
const MOCK_CALCULATION_VERSION = "compliance-v1";
const SYSTEM_ACTOR_ID = "010001000000";

const actors: Record<string, ActorReference> = {
  김대리: { id: "010001000001", display_name: "김대리" },
  이과장: { id: "010001000002", display_name: "이과장" },
  육은서: { id: "010001000003", display_name: "육은서" },
  "재윤 이": { id: "010001000004", display_name: "재윤 이" },
  박과장: { id: "010001000005", display_name: "박과장" },
};

const apiInstanceTypes: Record<InstanceType, ApiInstanceType> = {
  법인: "legal_entity",
  서비스: "service",
  시스템: "system",
};

type InstanceSeed = {
  compliance: Pick<InstanceComplianceMetric, "passed" | "failed" | "untested" | "approved_exceptions">;
  evidence: InstanceOverview["evidence"];
  retestDue: number;
  highCritical: number;
  evidenceLinked: number;
};

// Every Instance is provisioned from the same release, so passed + failed + untested
// always equals the shared Common Control total (120).
const instanceSeeds: Record<string, InstanceSeed> = {
  "030001000001": { compliance: { passed: 76, failed: 18, untested: 26, approved_exceptions: 1 }, evidence: { due: 9, overdue: 3, approved: 88 }, retestDue: 4, highCritical: 2, evidenceLinked: 94 },
  "030001000002": { compliance: { passed: 40, failed: 34, untested: 46, approved_exceptions: 0 }, evidence: { due: 15, overdue: 7, approved: 52 }, retestDue: 9, highCritical: 5, evidenceLinked: 74 },
  "030001000003": { compliance: { passed: 112, failed: 2, untested: 6, approved_exceptions: 0 }, evidence: { due: 3, overdue: 0, approved: 115 }, retestDue: 1, highCritical: 0, evidenceLinked: 118 },
  "030001000004": { compliance: { passed: 102, failed: 1, untested: 17, approved_exceptions: 0 }, evidence: { due: 4, overdue: 1, approved: 103 }, retestDue: 1, highCritical: 0, evidenceLinked: 106 },
};

function complianceMetric(seed: InstanceSeed): InstanceComplianceMetric {
  const { passed, failed, untested, approved_exceptions } = seed.compliance;
  return {
    as_of: MOCK_AS_OF,
    calculation_version: MOCK_CALCULATION_VERSION,
    numerator: passed,
    denominator: passed + failed + untested,
    passed,
    failed,
    untested,
    approved_exceptions,
  };
}

function toApiInstance(instance: InstanceSummary): ApiInstance {
  const seed = instanceSeeds[instance.id];
  const compliance = complianceMetric(seed);
  const owner = actors[instance.owner];
  return {
    id: instance.id,
    created_at: "2026-03-02T00:00:00Z",
    created_by: SYSTEM_ACTOR_ID,
    updated_at: MOCK_AS_OF,
    updated_by: SYSTEM_ACTOR_ID,
    record_version: 1,
    name: instance.name,
    type: apiInstanceTypes[instance.type],
    parent_id: null,
    owner_id: owner.id,
    owner,
    status: "active",
    instance_summary: {
      as_of: MOCK_AS_OF,
      total_common_controls: compliance.denominator,
      provisioned_instance_controls: compliance.denominator,
      compliance,
      open_issues: instance.openIssues,
    },
    initial_provisioning: {
      status: "completed",
      published_common_control_count: compliance.denominator,
      provisioned_instance_control_count: compliance.denominator,
      completed_at: "2026-03-02T00:00:00Z",
    },
  };
}

export const apiInstances: ApiInstance[] = instances.map(toApiInstance);

type RegisterOverride = { judgment: LatestJudgment; testedAt: string | null; evidence: number; owner?: string };

// Mirrors the six rows hard-coded on the Instance detail screen for 고객 서비스 A.
const registerOverrides: Record<string, Record<string, RegisterOverride>> = {
  "030001000001": {
    "GZ-GOV-001": { judgment: "passed", testedAt: "2026-09-23T00:00:00Z", evidence: 2, owner: "김대리" },
    "GZ-GOV-002": { judgment: "failed", testedAt: "2026-09-24T00:00:00Z", evidence: 1, owner: "박과장" },
    "GZ-GOV-003": { judgment: "untested", testedAt: null, evidence: 0 },
    "GZ-GOV-004": { judgment: "passed", testedAt: "2026-09-20T00:00:00Z", evidence: 3, owner: "김대리" },
    "GZ-GOV-005": { judgment: "inconclusive", testedAt: "2026-09-15T00:00:00Z", evidence: 1, owner: "이과장" },
    "GZ-GOV-006": { judgment: "failed", testedAt: "2026-09-10T00:00:00Z", evidence: 0, owner: "박과장" },
  },
};

function registerRow(route: ControlItemRoute, controlIndex: number): InstanceControlRegisterRow {
  const instance = findInstance(route.scopeId);
  const control = findCommonControl(route.controlCode);
  const override = registerOverrides[route.scopeId]?.[route.controlCode];
  const judgment: LatestJudgment = override?.judgment ?? (instance.failControls.includes(control.id) ? "failed" : controlIndex % 7 === 6 ? "untested" : "passed");
  const testedAt = override ? override.testedAt : judgment === "untested" ? null : `2026-09-${String(10 + (controlIndex % 15)).padStart(2, "0")}T00:00:00Z`;
  return {
    instance_control_id: route.id,
    common_control: {
      id: `080001${String(controlIndex + 1).padStart(6, "0")}`,
      control_key: control.id,
      title: control.title,
      domain: control.domain,
    },
    owner: actors[override?.owner ?? instance.owner],
    latest_judgment: judgment,
    latest_tested_at: testedAt,
    evidence_count: override?.evidence ?? (judgment === "untested" ? 0 : 1 + (controlIndex % 3)),
  };
}

/** Mock for `GET /instances/{instanceId}`. Returns undefined where the API would return 404. */
export function getInstanceResponse(instanceId: string): ApiInstance | undefined {
  return apiInstances.find((instance) => instance.id === instanceId);
}

/** Mock for `GET /instances/{instanceId}/overview`. Returns undefined where the API would return 404. */
export function getInstanceOverviewResponse(instanceId: string): InstanceOverview | undefined {
  const instance = getInstanceResponse(instanceId);
  if (!instance?.instance_summary) return undefined;
  const seed = instanceSeeds[instanceId];
  const { compliance, open_issues } = instance.instance_summary;
  const rows = getInstanceControlRegisterResponse(instanceId)?.data ?? [];
  return {
    instance,
    as_of: MOCK_AS_OF,
    linked_instance_controls: {
      total: compliance.denominator,
      healthy: compliance.passed,
      needs_attention: compliance.failed,
      testing: compliance.untested,
    },
    coverage: {
      as_of: MOCK_AS_OF,
      calculation_version: MOCK_CALCULATION_VERSION,
      metrics: [{ name: "evidence_linked", numerator: seed.evidenceLinked, denominator: compliance.denominator, excluded_count: 0, exclusions: [] }],
    },
    compliance,
    evidence: seed.evidence,
    tests: { passed: compliance.passed, failed: compliance.failed, pending: compliance.untested, retest_due: seed.retestDue },
    issues: { open: open_issues, high_critical: seed.highCritical, active_exceptions: compliance.approved_exceptions },
    next_review_window: {
      due_before: "2026-10-02T00:00:00Z",
      instance_control_ids: rows.filter((row) => row.latest_judgment === "failed").map((row) => row.instance_control_id),
    },
  };
}

/** Mock for `GET /instances/{instanceId}/instance-controls`. Returns undefined where the API would return 404. */
export function getInstanceControlRegisterResponse(instanceId: string): InstanceControlRegister | undefined {
  const instance = getInstanceResponse(instanceId);
  if (!instance?.instance_summary) return undefined;
  const data = controlItemRoutes
    .filter((route) => route.scopeId === instanceId)
    .map((route) => registerRow(route, commonControls.findIndex((control) => control.id === route.controlCode)));
  return {
    instance_id: instanceId,
    as_of: MOCK_AS_OF,
    compliance: instance.instance_summary.compliance,
    data,
    page: { next_cursor: null, limit: 50, total_estimate: data.length },
  };
}

// The 15 active security domains, in display order.
const securityDomains = instances[0].domainRates.map((domain) => domain.name);

/** Hands out `total` units one at a time to the slot with the highest weight per unit (D'Hondt), respecting capacities. */
function apportion(total: number, weights: number[], capacities: number[]): number[] {
  const result = capacities.map(() => 0);
  for (let remaining = total; remaining > 0; remaining -= 1) {
    let best = -1;
    weights.forEach((weight, index) => {
      if (result[index] < capacities[index] && (best < 0 || weight / (result[index] + 1) > weights[best] / (result[best] + 1))) best = index;
    });
    if (best < 0) break;
    result[best] += 1;
  }
  return result;
}

/** Mock for `GET /instances/{instanceId}/control-summary`. Returns undefined where the API would return 404. */
export function getInstanceControlSummaryResponse(instanceId: string): InstanceControlSummary | undefined {
  const instance = getInstanceResponse(instanceId);
  const legacy = instances.find((item) => item.id === instanceId);
  if (!instance?.instance_summary || !legacy) return undefined;

  const { compliance } = instance.instance_summary;
  const domainCount = securityDomains.length;
  const denominators = securityDomains.map((_, index) => Math.floor(compliance.denominator / domainCount) + (index < compliance.denominator % domainCount ? 1 : 0));
  // Domain rates from the legacy mock steer where passes land; unknown domains fall back to the overall rate.
  const overallRate = (compliance.passed / Math.max(compliance.denominator, 1)) * 100;
  const passWeights = securityDomains.map((name) => legacy.domainRates.find((domain) => domain.name === name)?.rate ?? overallRate);
  const passed = apportion(compliance.passed, passWeights, denominators);
  const failed = apportion(compliance.failed, passWeights.map((rate) => 100 - rate), denominators.map((total, index) => total - passed[index]));
  const exceptions = apportion(compliance.approved_exceptions, failed, failed);

  const failures = (getInstanceControlRegisterResponse(instanceId)?.data ?? []).filter((row) => row.latest_judgment === "failed").slice(0, 5);

  return {
    instance_id: instanceId,
    as_of: MOCK_AS_OF,
    compliance,
    domains: securityDomains.map((domain, index) => ({
      domain,
      display_order: index,
      compliance: {
        as_of: MOCK_AS_OF,
        calculation_version: MOCK_CALCULATION_VERSION,
        numerator: passed[index],
        denominator: denominators[index],
        passed: passed[index],
        failed: failed[index],
        untested: denominators[index] - passed[index] - failed[index],
        approved_exceptions: exceptions[index],
      },
    })),
    top_failures: failures.map((row, index) => ({
      instance_control_id: row.instance_control_id,
      common_control: row.common_control,
      latest_judgment: "failed",
      priority: index + 1,
    })),
  };
}
