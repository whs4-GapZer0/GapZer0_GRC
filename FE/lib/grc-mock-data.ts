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

export function findInstance(slug: string): InstanceSummary {
  return instances.find((instance) => instance.slug === slug) ?? instances[0];
}
