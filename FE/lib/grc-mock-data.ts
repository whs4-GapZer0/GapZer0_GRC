export type InstanceType = "법인" | "서비스" | "시스템";
export type ReviewStatus = "통과" | "개선 필요" | "미시험" | "확인 대기" | "확인 완료" | "만료";

export type DomainRate = {
  name: string;
  rate: number;
};

export type InstanceSummary = {
  id: string;
  slug: string;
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
    id: "INS-CS-01",
    slug: "customer-service-a",
    name: "고객 서비스 A",
    type: "서비스",
    owner: "김대리",
    appliedControls: 112,
    totalControls: 120,
    compliantControls: 76,
    openIssues: 5,
    domainRates: [
      { name: "Governance", rate: 80 },
      { name: "IAM", rate: 60 },
      { name: "정보보호", rate: 52 },
      { name: "운영 보안", rate: 41 },
    ],
    failControls: ["GV.OC-01", "PR.AA-05", "ID.RA-02", "DE.CM-03", "RC.RP-01"],
  },
  {
    id: "INS-OC-01",
    slug: "overseas-corporation-c",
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
    failControls: ["PR.AA-05", "ID.RA-02", "PR.DS-01", "DE.CM-03", "RC.RP-01"],
  },
  {
    id: "INS-HS-01",
    slug: "hq-security-platform",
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
    failControls: ["PR.AA-05", "DE.CM-03"],
  },
  {
    id: "INS-AW-01",
    slug: "aws-production-platform",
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

// Sentinel의 Framework_기초안 Control Catalog에서 화면에 노출하는 대표 레코드입니다.
// 카탈로그 통계(120/76/29/15)는 원본과 동일하고, 목록은 목업에서 즉시 탐색 가능한 표본입니다.
export const commonControls: CommonControl[] = [
  { id: "FRM-005", title: "전략 결과 검토·방향 조정", summary: "위험관리 전략의 결과가 검토되어 방향 조정에 활용됨.", controlClass: "Common", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.4.2, 1.1.1", nistCsf: "GV.OV-01", generatedInstances: 4 },
  { id: "FRM-016", title: "조직 미션-위험관리 방향 연계", summary: "조직의 미션이 이해되고 사이버보안 위험관리의 방향을 제시함.", controlClass: "Enhancement", domain: "Governance", owner: "경영진 / 정보보호 최고책임자(CISO)", ismsP: "1.1.4, 1.1.1, 1.2.3", nistCsf: "GV.OC-01", generatedInstances: 3 },
  { id: "FRM-022", title: "하드웨어 자산 인벤토리 유지", summary: "하드웨어 자산 인벤토리가 유지됨.", controlClass: "Common", domain: "Asset management", owner: "정보자산 관리책임자 / IT 운영부서", ismsP: "1.2.1, 2.1.3", nistCsf: "ID.AM-01", generatedInstances: 4 },
  { id: "FRM-029", title: "승인된 네트워크 통신·데이터 흐름 표현 유지", summary: "조직의 네트워크 통신과 내·외부 데이터 흐름이 표현·관리됨.", controlClass: "Enhancement", domain: "Asset management", owner: "정보자산 관리책임자 / IT 운영부서", ismsP: "1.2.2, 2.6.1", nistCsf: "ID.AM-03", generatedInstances: 3 },
  { id: "FRM-031", title: "신뢰할 수 있는 백업 확보와 데이터 복구 가능성 보장", summary: "백업을 보호하고 유지관리하며 복구 테스트를 수행함.", controlClass: "Common", domain: "Continuity", owner: "업무연속성·재해복구 책임자", ismsP: "2.9.3", nistCsf: "PR.DS-11", generatedInstances: 4 },
  { id: "FRM-039", title: "복구 진행상황의 지속적 전달", summary: "복구 활동과 운영 역량의 복원 진행 상황을 이해관계자에게 전달함.", controlClass: "Enhancement", domain: "Continuity", owner: "업무연속성·재해복구 책임자", ismsP: "2.11.1, 2.11.5, 2.12.1", nistCsf: "RC.CO-03", generatedInstances: 2 },
  { id: "FRM-045", title: "Identity 및 Credential Lifecycle의 적절한 관리", summary: "사용자·서비스·장비의 Identity와 Credential을 조직적으로 관리함.", controlClass: "Common", domain: "Identity and access management", owner: "IAM / IT 운영 책임자", ismsP: "2.5.1, 2.5.2, 2.5.4, 2.5.5, 2.7.2", nistCsf: "PR.AA-01", generatedInstances: 4 },
  { id: "FRM-057", title: "위험관리 성과 평가·검토", summary: "조직의 사이버보안 성과가 측정·평가됨.", controlClass: "Common", domain: "Information security assurance", owner: "정보보호 관리체계 책임자 / 내부감사", ismsP: "1.4.2, 1.3.3", nistCsf: "GV.OV-03", generatedInstances: 4 },
  { id: "FRM-080", title: "이벤트 분석 접근방식", summary: "잠재적으로 부정적인 이벤트를 분석해 보안상 의미를 파악함.", controlClass: "Enhancement", domain: "Information security event management", owner: "보안관제·사고대응 책임자", ismsP: "2.11.3, 2.9.5, 2.11.5", nistCsf: "DE.AE-02", generatedInstances: 3 },
  { id: "FRM-088", title: "마케팅 목적의 개인정보 수집·이용", summary: "마케팅 목적 개인정보 이용의 별도 동의와 철회권을 보장함.", controlClass: "Local", domain: "Legal and compliance", owner: "개인정보보호책임자(CPO) / 개인정보보호 담당부서", ismsP: "3.1.7", nistCsf: "N/A", generatedInstances: 2 },
  { id: "FRM-104", title: "공급자·제3자 관계 체결 전 계획·실사 수행", summary: "공급자·파트너 선정 전 계획과 실사를 수행함.", controlClass: "Common", domain: "Supplier relationships security", owner: "구매·계약 / 공급자 위험관리 책임자", ismsP: "2.3.2", nistCsf: "GV.SC-06", generatedInstances: 3 },
  { id: "FRM-111", title: "Critical Suppliers 정의", summary: "핵심 공급자를 조달 전에 평가함.", controlClass: "Enhancement", domain: "Supplier relationships security", owner: "구매·계약 / 공급자 위험관리 책임자", ismsP: "2.3.1, 2.3.2", nistCsf: "ID.RA-10", generatedInstances: 2 },
  { id: "FRM-116", title: "자산 취약점 식별·검증·기록", summary: "자산의 취약점을 식별·검증·기록함.", controlClass: "Common", domain: "Threat and vulnerability management", owner: "취약점·위협정보 관리 책임자", ismsP: "2.8.2, 2.11.2", nistCsf: "ID.RA-01", generatedInstances: 4 },
  { id: "FRM-122", title: "CTI 수집·관리 및 이벤트 분석 통합", summary: "위협 인텔리전스를 수집하고 이벤트 분석에 관련 맥락을 통합함.", controlClass: "Enhancement", domain: "Threat and vulnerability management", owner: "취약점·위협정보 관리 책임자", ismsP: "2.11.1, 2.11.2, 2.11.3", nistCsf: "ID.RA-02, DE.AE-07", generatedInstances: 3 },
];

export function findInstance(slug: string): InstanceSummary {
  return instances.find((instance) => instance.slug === slug) ?? instances[0];
}

export function findCommonControl(controlId: string): CommonControl {
  return commonControls.find((control) => control.id === controlId) ?? commonControls[0];
}
