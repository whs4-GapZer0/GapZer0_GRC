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
import { frameworkCatalog, frameworkStats } from "@/lib/framework-catalog";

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
    totalControls: frameworkStats.total,
    compliantControls: 76,
    openIssues: 5,
    domainRates: [
      { name: "Governance", rate: 82 }, { name: "Asset management", rate: 75 }, { name: "Identity and access management", rate: 60 }, { name: "Human resource security", rate: 54 },
      { name: "Information protection", rate: 47 }, { name: "Information security assurance", rate: 68 }, { name: "Legal and compliance", rate: 71 }, { name: "Secure configuration", rate: 38 },
      { name: "Supplier relationships security", rate: 22 }, { name: "Continuity", rate: 30 }, { name: "Application security", rate: 41 }, { name: "System and network security", rate: 44 },
      { name: "Physical security", rate: 12 }, { name: "Threat and vulnerability management", rate: 26 }, { name: "Information security event management", rate: 18 },
    ],
    failControls: ["GOV-C-02", "GOV-C-06", "GOV-C-08", "GOV-E-01", "GOV-E-04"],
  },
  {
    id: "030001000002",
    name: "해외 법인 C",
    type: "법인",
    owner: "이과장",
    appliedControls: 98,
    totalControls: frameworkStats.total,
    compliantControls: 40,
    openIssues: 12,
    domainRates: [
      { name: "Governance", rate: 64 },
      { name: "Identity and access management", rate: 38 },
      { name: "Threat and vulnerability management", rate: 29 },
      { name: "Continuity", rate: 34 },
    ],
    failControls: ["GOV-C-02", "GOV-C-05", "GOV-C-08", "GOV-C-11", "GOV-E-04"],
  },
  {
    id: "030001000003",
    name: "본사 보안 플랫폼",
    type: "법인",
    owner: "육은서",
    appliedControls: 120,
    totalControls: frameworkStats.total,
    compliantControls: 112,
    openIssues: 2,
    domainRates: [
      { name: "Governance", rate: 94 },
      { name: "Identity and access management", rate: 91 },
      { name: "Information protection", rate: 95 },
      { name: "System and network security", rate: 90 },
    ],
    failControls: ["GOV-C-04", "GOV-C-10"],
  },
  {
    id: "030001000004",
    name: "AWS 운영 플랫폼",
    type: "시스템",
    owner: "재윤 이",
    appliedControls: 108,
    totalControls: frameworkStats.total,
    compliantControls: 102,
    openIssues: 1,
    domainRates: [
      { name: "Governance", rate: 96 },
      { name: "Identity and access management", rate: 92 },
      { name: "Information protection", rate: 93 },
      { name: "System and network security", rate: 95 },
    ],
    failControls: ["GOV-E-02"],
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
    controls: ["PR.AA-05 권한 검토", "IAM-C-01 신원(Identity) 및 자격증명 수명주기(Credential Lifecycle) 관리", "ID.AM-01 자산 인벤토리"],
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

// Catalog definitions come from the workbook; instance workflow values remain demo data.
export const commonControls: CommonControl[] = frameworkCatalog.map((control) => ({
  id: control.id,
  title: control.title,
  summary: control.statement,
  controlClass: control.controlClass,
  domain: control.domain,
  owner: control.owner,
  ismsP: control.ismsP,
  nistCsf: control.nistCsf,
  generatedInstances: instances.length,
}));

export type ControlItemRoute = {
  id: string;
  scopeId: string;
  controlCode: string;
};

// Keep the existing 64 numeric demo URLs stable when the catalog grows.
const originalControlCodes = [
  "GOV-C-01", "GOV-C-02", "GOV-C-03", "GOV-C-04", "GOV-C-05", "GOV-C-06",
  "GOV-C-07", "GOV-C-08", "GOV-C-09", "GOV-C-10", "GOV-C-11",
  "GOV-E-01", "GOV-E-02", "GOV-E-03", "GOV-E-04", "GOV-E-05",
];
const additionalControlCodes = commonControls
  .map((control) => control.id)
  .filter((code) => !originalControlCodes.includes(code));

export function normalizeControlCode(code: string): string {
  const normalized = code.toUpperCase();
  const legacy = /^GZ-GOV-(\d{3})$/.exec(normalized);
  return legacy ? originalControlCodes[Number(legacy[1]) - 1] ?? normalized : normalized;
}

function controlItemSequence(scopeIndex: number, code: string) {
  const originalIndex = originalControlCodes.indexOf(code);
  return originalIndex >= 0
    ? scopeIndex * originalControlCodes.length + originalIndex + 1
    : instances.length * originalControlCodes.length +
      scopeIndex * additionalControlCodes.length + additionalControlCodes.indexOf(code) + 1;
}

const controlItemRoutes: ControlItemRoute[] = instances.flatMap((instance, scopeIndex) =>
  commonControls.map((control) => ({
    id: `090001${String(controlItemSequence(scopeIndex, control.id)).padStart(6, "0")}`,
    scopeId: instance.id,
    controlCode: control.id,
  })),
);

export function findInstance(id: string): InstanceSummary {
  return instances.find((instance) => instance.id === id) ?? instances[0];
}

export function findCommonControl(controlId: string): CommonControl {
  return commonControls.find((control) => control.id === normalizeControlCode(controlId)) ?? commonControls[0];
}

export function controlItemPath(scopeId: string, controlCode: string): string {
  const route = controlItemRoutes.find((item) => item.scopeId === scopeId && item.controlCode === normalizeControlCode(controlCode));
  return route ? `/control-items/${route.id}` : `/instances/${scopeId}`;
}

export function controlItemsForCommonControl(controlCode: string) {
  return controlItemRoutes
    .filter((route) => route.controlCode === normalizeControlCode(controlCode))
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

export function getControlItemNeighbors(itemId: string) {
  const currentRoute = controlItemRoutes.find((item) => item.id === itemId) ?? controlItemRoutes[0];
  const routesInScope = controlItemRoutes.filter((route) => route.scopeId === currentRoute.scopeId);
  const currentIndex = routesInScope.findIndex((route) => route.id === currentRoute.id);

  return {
    previous: currentIndex > 0 ? routesInScope[currentIndex - 1] : null,
    next: currentIndex < routesInScope.length - 1 ? routesInScope[currentIndex + 1] : null,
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
  compliance: Pick<InstanceComplianceMetric, "passed" | "failed" | "approved_exceptions">;
  evidence: InstanceOverview["evidence"];
  retestDue: number;
  highCritical: number;
  evidenceLinked: number;
};

// Every Instance is provisioned from the same release, so the denominator is the catalog
// size (frameworkStats.total) and untested is whatever is neither passed nor failed.
const instanceSeeds: Record<string, InstanceSeed> = {
  "030001000001": { compliance: { passed: 76, failed: 18, approved_exceptions: 1 }, evidence: { due: 9, overdue: 3, approved: 88 }, retestDue: 4, highCritical: 2, evidenceLinked: 94 },
  "030001000002": { compliance: { passed: 40, failed: 34, approved_exceptions: 0 }, evidence: { due: 15, overdue: 7, approved: 52 }, retestDue: 9, highCritical: 5, evidenceLinked: 74 },
  "030001000003": { compliance: { passed: 112, failed: 2, approved_exceptions: 0 }, evidence: { due: 3, overdue: 0, approved: 115 }, retestDue: 1, highCritical: 0, evidenceLinked: 118 },
  "030001000004": { compliance: { passed: 102, failed: 1, approved_exceptions: 0 }, evidence: { due: 4, overdue: 1, approved: 103 }, retestDue: 1, highCritical: 0, evidenceLinked: 106 },
};

function complianceMetric(seed: InstanceSeed): InstanceComplianceMetric {
  const { passed, failed, approved_exceptions } = seed.compliance;
  const untested = frameworkStats.total - passed - failed;
  return {
    as_of: MOCK_AS_OF,
    calculation_version: MOCK_CALCULATION_VERSION,
    numerator: passed,
    denominator: frameworkStats.total,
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
    "GOV-C-01": { judgment: "passed", testedAt: "2026-09-23T00:00:00Z", evidence: 2, owner: "김대리" },
    "GOV-C-02": { judgment: "failed", testedAt: "2026-09-24T00:00:00Z", evidence: 1, owner: "박과장" },
    "GOV-C-03": { judgment: "untested", testedAt: null, evidence: 0 },
    "GOV-C-04": { judgment: "passed", testedAt: "2026-09-20T00:00:00Z", evidence: 3, owner: "김대리" },
    "GOV-C-05": { judgment: "inconclusive", testedAt: "2026-09-15T00:00:00Z", evidence: 1, owner: "이과장" },
    "GOV-C-06": { judgment: "failed", testedAt: "2026-09-10T00:00:00Z", evidence: 0, owner: "박과장" },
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

// The active security domains, in catalog order.
const securityDomains = frameworkStats.domains;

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
  const denominators = securityDomains.map((domain) => commonControls.filter((control) => control.domain === domain).length);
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
