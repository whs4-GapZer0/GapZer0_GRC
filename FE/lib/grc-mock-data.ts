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
      { name: "Governance", rate: 82 }, { name: "Asset management", rate: 75 }, { name: "IAM", rate: 60 }, { name: "Human resource security", rate: 54 },
      { name: "Information protection", rate: 47 }, { name: "Info. security assurance", rate: 68 }, { name: "Legal and compliance", rate: 71 }, { name: "Secure configuration", rate: 38 },
      { name: "Supplier relationships", rate: 22 }, { name: "Continuity", rate: 30 }, { name: "Application security", rate: 41 }, { name: "System & network security", rate: 44 },
      { name: "Physical security", rate: 12 }, { name: "Threat & vulnerability", rate: 26 }, { name: "Info. security event mgmt", rate: 18 },
    ],
    failControls: ["GOV-C-02", "GOV-C-03", "GOV-C-05", "GOV-C-06", "GOV-E-01"],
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
      { name: "IAM", rate: 38 },
      { name: "위협·취약점", rate: 29 },
      { name: "연속성", rate: 34 },
    ],
    failControls: ["PR.AA-05", "ID.RA-02", "PR.DS-01", "DE.CM-03", "RC.RP-01"],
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
      { name: "IAM", rate: 91 },
      { name: "정보보호", rate: 95 },
      { name: "운영 보안", rate: 90 },
    ],
    failControls: ["PR.AA-05", "DE.CM-03"],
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
      { name: "IAM", rate: 92 },
      { name: "정보보호", rate: 93 },
      { name: "운영 보안", rate: 95 },
    ],
    failControls: ["ID.RA-02"],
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
