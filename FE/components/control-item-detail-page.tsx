"use client";

import { useEffect, useId, useState } from "react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { AlertTriangle, ArrowLeft, ArrowRight, Bot, CheckCircle2, FilePlus2, ShieldAlert } from "lucide-react";

import { ControlEvidenceTab } from "@/components/evidence/control-evidence-tab";
import { ControlVerificationCycle, DomainVerificationDashboard, getControlVerificationProfile, getManualEvidenceContract } from "@/components/control-verification-dashboard";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { frameworkCatalog } from "@/lib/framework-catalog";
import { findCommonControl, findControlItem, getControlItemNeighbors } from "@/lib/grc-mock-data";

type TestResultRecord = { id: string; title: string; file: string; uploader: string; submittedAt: string; review: string; result: string; retest: string; rationale: string };

function evidenceRecordsForControl(control: { id: string; title: string; domain: string }): TestResultRecord[] {
  const domain = control.domain.toLowerCase();
  const isManagedDomain = /(^iam$|identity|access|신원|접근|configuration|구성|application|애플리케이션|system|network|네트워크|assurance|보증|event|이벤트|threat|vulnerability|위협|취약점|governance|거버넌스|legal|compliance|법률|human resource|인사|asset|자산|continuity|연속성|information protection|정보보호|supplier|공급|physical|물리)/.test(domain);
  if (!isManagedDomain) return [
    { id: "EVD-2401", title: "정보보호 전략·정책", file: "정보보호 전략·정책.pdf", uploader: "김대리", submittedAt: "2026-09-18", review: "확인 완료", result: "통과", retest: "—", rationale: "승인본과 최신 개정 이력이 확인되었습니다." },
    { id: "EVD-2402", title: "경영진 보고·승인 기록", file: "보안위원회 회의록.pdf", uploader: "박과장", submittedAt: "2026-09-17", review: "확인 완료", result: "통과", retest: "—", rationale: "보고·승인 주체와 의사결정 기록이 일치합니다." },
    { id: "EVD-2403", title: "KPI/KRI 및 개선계획", file: "위험지표·개선계획.xlsx", uploader: "김대리", submittedAt: "2026-09-12", review: "확인 대기", result: "개선 필요", retest: "2026-09-26", rationale: "KRI 임계치 변경 승인 근거가 첨부되지 않았습니다." },
  ];
  const profile = getControlVerificationProfile(control.id);
  if (profile.mode === "manual") {
    const contract = getManualEvidenceContract(control);
    return [{ id: `MAN-${control.id}`, title: `${control.title} 검토 증적`, file: contract.file, uploader: "—", submittedAt: "—", review: "업로드 대기", result: "미시험", retest: "자동 일정 없음", rationale: `${contract.sheetOrScope}의 필수 필드와 검토 기준을 업로드 후 실행합니다.` }];
  }
  if (control.id === "HRS-C-01") return [{ id: "SYNC-HRS-0101", title: "인사 이벤트·계정 회수 대조", file: "HRIS·Microsoft Graph Users", uploader: "자동 수집", submittedAt: "2026-09-27", review: "수집 완료", result: "개선 필요", retest: "인사 이벤트 발생 시 재검증", rationale: "퇴직자 1명의 Entra 계정이 아직 활성 상태입니다." }];
  if (control.id === "HRS-C-02") return [{ id: "SYNC-HRS-0201", title: "필수 보안교육 이수 현황", file: "학습관리시스템(LMS)·HRIS", uploader: "자동 수집", submittedAt: "2026-09-27", review: "수집 완료", result: "개선 필요", retest: "신규 입사 시 재검증", rationale: "신규 입사자 1명의 필수 교육 이수 기록이 없습니다." }];
  if (control.id === "CON-C-01") return [{ id: "SYNC-CON-0101", title: "백업·복구 작업 상태", file: "AWS Backup 작업 기록", uploader: "자동 수집", submittedAt: "2026-09-27", review: "수집 완료", result: "개선 필요", retest: "다음 일일 검증", rationale: "efs-export의 최근 백업이 실패해 RPO 공백이 기준을 초과했습니다." }];
  if (control.id === "INF-C-01") return [{ id: "SYNC-INF-0101", title: "저장 데이터 암호화·공개 접근 검사", file: "AWS S3·KMS·Prowler 결과", uploader: "자동 수집", submittedAt: "2026-09-27", review: "수집 완료", result: "개선 필요", retest: "다음 일일 검사", rationale: "s3-customer-export의 암호화와 공개 접근 차단이 적용되지 않았습니다." }];
  if (control.id === "INF-E-01") return [{ id: "SYNC-INF-0201", title: "전송 구간 TLS 검사", file: "Prowler TLS 검사 결과", uploader: "자동 수집", submittedAt: "2026-09-27", review: "수집 완료", result: "개선 필요", retest: "다음 일일 검사", rationale: "legacy.demo.example에서 TLS 1.0이 감지되었습니다." }];
  if (control.id === "PHY-C-01") return [{ id: "SYNC-PHY-0101", title: "물리 접근 이상 경보", file: "ThingsBoard CE 경보 기록", uploader: "자동 수집", submittedAt: "2026-09-27", review: "수집 완료", result: "개선 필요", retest: "월간 로그 검토", rationale: "반복 인증 실패 경보가 담당자 확인 없이 열려 있습니다." }];
  if (control.id === "IAM-C-02") return [
    { id: "SYNC-IAM-2201", title: "특권 계정 MFA 등록 상태", file: "Microsoft Graph MFA 등록 현황", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "개선 필요", retest: "다음 일일 검증", rationale: "특권·원격 계정의 추가 인증 등록 여부를 확인합니다." },
    { id: "SYNC-IAM-2202", title: "AWS IAM MFA 상태", file: "AWS IAM Credential Report", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "개선 필요", retest: "인증 정책 변경 시 재검증", rationale: "활성 IAM 사용자의 mfa_active 값을 확인합니다." },
  ];
  if (control.id === "IAM-E-01") return [
    { id: "SYNC-IAM-2101", title: "HRIS·Entra ID 신원 연결", file: "HRIS 원장·Microsoft Graph Users", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "개선 필요", retest: "입·이동·퇴직 시 재검증", rationale: "직원 ID와 Entra employeeId의 일대일 연결을 확인합니다." },
  ];
  if (control.id === "IAM-E-02") return [
    { id: "SYNC-IAM-2203", title: "연합 인증 앱 Redirect URI", file: "Microsoft Graph Applications", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "개선 필요", retest: "다음 일일 검증", rationale: "비HTTPS Redirect URI를 확인합니다." },
    { id: "SYNC-IAM-2204", title: "비밀키·인증서 유효기간", file: "Microsoft Graph Applications", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "개선 필요", retest: "다음 일일 검증", rationale: "passwordCredentials와 keyCredentials 만료일을 확인합니다." },
  ];
  if (control.id === "SCF-C-02") return [
    { id: "SCAN-SCF-2201", title: "관리 단말 설치 패키지", file: "Wazuh Syscollector", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "개선 필요", retest: "패키지 변경 시 재실행", rationale: "허용 목록 밖 패키지 설치 여부를 확인합니다." },
    { id: "SCAN-SCF-2202", title: "파일 무결성 변경", file: "Wazuh Syscheck", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "통과", retest: "다음 일일 검사", rationale: "승인되지 않은 실행 파일 변경 여부를 확인합니다." },
  ];
  if (control.id.startsWith("IEM-C-")) return [
    { id: `SYNC-${control.id}-01`, title: `${control.title} 자동 수집 결과`, file: "연결 시스템 원본 이벤트", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "개선 필요", retest: "다음 일일 검증", rationale: "이 통제의 수집 범위·규칙 실행·최신성 기준을 확인합니다." },
  ];
  if (/identity|access|신원|접근/.test(domain)) return [
    { id: "SYNC-IAM-2401", title: "HRIS·Entra ID 계정 대조", file: "Microsoft Graph Users", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "통과", retest: "다음 일일 대조", rationale: "직원 ID와 계정 상태를 대조했습니다." },
    { id: "SYNC-IAM-2402", title: "AWS IAM 자격증명 상태", file: "AWS IAM Credential Report", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "개선 필요", retest: "인사변동 시 재검증", rationale: "추가 인증 미등록 또는 퇴직자 잔존 여부를 확인합니다." },
  ];
  if (/configuration|구성/.test(domain)) return [
    { id: "SCAN-SCF-2401", title: "클라우드 구성 기준선 검사", file: "Prowler JSON-OCSF 결과", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "개선 필요", retest: "구성 변경 시 재실행", rationale: "High/Critical 구성 위반을 규칙으로 판정합니다." },
    { id: "SCAN-SCF-2402", title: "단말 패키지·파일 변경 검사", file: "Wazuh API 결과", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "통과", retest: "다음 일일 검사", rationale: "허용 목록 밖 패키지와 파일 변경을 비교합니다." },
  ];
  if (/application|애플리케이션/.test(domain)) return [
    { id: "CI-APP-2401", title: "변경 승인·필수 검사", file: "GitHub Pull Request·Actions", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "통과", retest: "다음 PR·빌드", rationale: "브랜치 보호와 필수 보안 검사 실행 여부를 확인합니다." },
    { id: "CI-APP-2402", title: "구성요소 목록·취약점 검사", file: "Syft SBOM·Trivy·Dependency-Track", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "개선 필요", retest: "다음 릴리스", rationale: "배포 전 검사 누락 또는 미해결 Critical을 판정합니다." },
  ];
  if (/system|network|네트워크/.test(domain)) return [
    { id: "SYNC-SNS-2401", title: "인바운드 규칙 기준선 대조", file: "AWS Security Group·Azure NSG", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "개선 필요", retest: "다음 일일 점검", rationale: "공개 SSH/RDP·DB 포트와 기준선 밖 규칙을 확인합니다." },
    { id: "SYNC-SNS-2402", title: "실제 네트워크 흐름 확인", file: "VPC Flow Logs·NSG Flow Logs", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "통과", retest: "다음 일일 점검", rationale: "승인된 경로와 실제 통신을 대조합니다." },
  ];
  if (/event|이벤트/.test(domain)) return [
    { id: "SYNC-IEM-2401", title: "로그 수집·상관 규칙 실행", file: "Entra·CloudTrail·Wazuh 정규화 이벤트", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "통과", retest: "다음 일일 검증", rationale: "필수 수집원과 상관 규칙 실행 여부를 확인합니다." },
    { id: "SYNC-IEM-2402", title: "보안 사건 원본 기록", file: "Entra Sign-in·CloudTrail·Wazuh 이벤트", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "개선 필요", retest: "다음 일일 검증", rationale: "수집 공백과 미처리 높은 위험 경보를 확인합니다." },
  ];
  return [
    { id: "SCAN-TVM-2401", title: "취약점 Finding 수집", file: "Trivy·Prowler·Dependency-Track", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "개선 필요", retest: "다음 CI·일일·주간 검사", rationale: "Finding ID·자산 ID·탐지 시각·상태 연결을 확인합니다." },
    { id: "SCAN-TVM-2402", title: "취약점 우선순위 계산", file: "자산 중요도·노출도 연계 결과", uploader: "자동 수집", submittedAt: "2026-09-18", review: "수집 완료", result: "통과", retest: "다음 스캔 후 재계산", rationale: "심각도와 자산 맥락을 바탕으로 우선순위를 재계산합니다." },
  ];
}

type TaskKey = "evidence" | "test" | "issue" | "history";
type TaskTone = "evidence" | "test" | "issue" | "history";

type TaskCard = {
  key: TaskKey;
  tone: TaskTone;
  title: string;
  count: number;
  detail: string;
  compactSummary: string;
};

const taskCards: TaskCard[] = [
  { key: "evidence", tone: "evidence", title: "증적", count: 3, detail: "마지막 업로드 2026-09-18", compactSummary: "증적 3건 · 5일 경과되어 동기화 또는 재업로드가 필요합니다." },
  { key: "test", tone: "test", title: "검증", count: 3, detail: "EVD-2403 보완 필요 · 다음 2026-09-26", compactSummary: "실패 증적 1건 · 재시험 전 보완이 필요합니다." },
  { key: "issue", tone: "issue", title: "개선", count: 1, detail: "WRN-3103 · 개선 요청 우선", compactSummary: "경고 1건 · 개선 요청 또는 예외 검토가 필요합니다." },
  { key: "history", tone: "history", title: "이력", count: 4, detail: "2026-09-18 증적 검토 승인", compactSummary: "변경 4건 · 최근 증적 교체와 시험 판정이 연결되었습니다." },
];

const donutColors: Record<TaskKey, { highlight: string; side: string; top: string }> = {
  evidence: { highlight: "var(--task-evidence-highlight)", side: "var(--task-evidence-side)", top: "var(--task-evidence)" },
  test: { highlight: "var(--task-test-highlight)", side: "var(--task-test-side)", top: "var(--task-test)" },
  issue: { highlight: "var(--task-issue-highlight)", side: "var(--task-issue-side)", top: "var(--task-issue)" },
  history: { highlight: "var(--task-history-highlight)", side: "var(--task-history-side)", top: "var(--task-history)" },
};

type DonutSlice = { endAngle: number; key: TaskKey; startAngle: number };

const DONUT_CENTER_X = 120;
const DONUT_CENTER_Y = 105;
const DONUT_DEPTH = 45;
const DONUT_INNER_RADIUS = 60;
const DONUT_OUTER_RADIUS = 104;
const DONUT_PITCH = 38;
const DONUT_YAW = -15;
const DONUT_ROLL = -8;
const DONUT_FRONT_START = 90 - DONUT_YAW;
const DONUT_FRONT_END = 270 - DONUT_YAW;

function toRadians(degrees: number) {
  return (degrees * Math.PI) / 180;
}

function donutPoint(angle: number, radius: number, depth = 0) {
  const radians = (angle * Math.PI) / 180;
  const yaw = toRadians(DONUT_YAW);
  const roll = toRadians(DONUT_ROLL);
  const pitch = toRadians(DONUT_PITCH);
  const worldX = Math.sin(radians) * radius;
  const worldY = -Math.cos(radians) * radius;
  const yawX = (worldX * Math.cos(yaw)) - (worldY * Math.sin(yaw));
  const yawY = (worldX * Math.sin(yaw)) + (worldY * Math.cos(yaw));
  const projectedY = (yawY * Math.sin(pitch)) + (depth * Math.cos(pitch));
  return {
    x: DONUT_CENTER_X + (yawX * Math.cos(roll)) - (projectedY * Math.sin(roll)),
    y: DONUT_CENTER_Y + (yawX * Math.sin(roll)) + (projectedY * Math.cos(roll)),
  };
}

function pointPath({ x, y }: { x: number; y: number }) {
  return `${x.toFixed(2)} ${y.toFixed(2)}`;
}

function isFrontFacing(angle: number) {
  return angle > DONUT_FRONT_START && angle < DONUT_FRONT_END;
}

function clippedArc(startAngle: number, endAngle: number, rangeStart: number, rangeEnd: number) {
  const start = Math.max(startAngle, rangeStart);
  const end = Math.min(endAngle, rangeEnd);
  return end > start ? { end, start } : null;
}

function donutArcPoints(startAngle: number, endAngle: number, radius: number, depth = 0) {
  const steps = Math.max(2, Math.ceil((endAngle - startAngle) / 2));
  return Array.from({ length: steps + 1 }, (_, index) => donutPoint(startAngle + ((endAngle - startAngle) * index) / steps, radius, depth));
}

function closedPath(points: { x: number; y: number }[]) {
  return `${points.map((point, index) => `${index === 0 ? "M" : "L"} ${pointPath(point)}`).join(" ")} Z`;
}

function openPath(points: { x: number; y: number }[]) {
  return points.map((point, index) => `${index === 0 ? "M" : "L"} ${pointPath(point)}`).join(" ");
}

function donutTopPath(startAngle: number, endAngle: number) {
  return closedPath([
    ...donutArcPoints(startAngle, endAngle, DONUT_OUTER_RADIUS),
    ...donutArcPoints(startAngle, endAngle, DONUT_INNER_RADIUS).reverse(),
  ]);
}

function outerWallPath(startAngle: number, endAngle: number) {
  const visibleArc = clippedArc(startAngle, endAngle, DONUT_FRONT_START, DONUT_FRONT_END);
  if (!visibleArc) return null;

  return closedPath([
    ...donutArcPoints(visibleArc.start, visibleArc.end, DONUT_OUTER_RADIUS),
    ...donutArcPoints(visibleArc.start, visibleArc.end, DONUT_OUTER_RADIUS, DONUT_DEPTH).reverse(),
  ]);
}

function innerWallPaths(startAngle: number, endAngle: number) {
  return [
    clippedArc(startAngle, endAngle, 0, DONUT_FRONT_START),
    clippedArc(startAngle, endAngle, DONUT_FRONT_END, 360),
  ].flatMap((visibleArc) => visibleArc ? [closedPath([
    ...donutArcPoints(visibleArc.start, visibleArc.end, DONUT_INNER_RADIUS),
    ...donutArcPoints(visibleArc.start, visibleArc.end, DONUT_INNER_RADIUS, DONUT_DEPTH).reverse(),
  ])] : []);
}

function radialWallPath(angle: number) {
  if (!isFrontFacing(angle)) return null;
  const outerTop = donutPoint(angle, DONUT_OUTER_RADIUS);
  const innerTop = donutPoint(angle, DONUT_INNER_RADIUS);
  const innerBottom = donutPoint(angle, DONUT_INNER_RADIUS, DONUT_DEPTH);
  const outerBottom = donutPoint(angle, DONUT_OUTER_RADIUS, DONUT_DEPTH);
  return `M ${pointPath(outerTop)} L ${pointPath(innerTop)} L ${pointPath(innerBottom)} L ${pointPath(outerBottom)} Z`;
}

function donutInnerRimPath() {
  return openPath(donutArcPoints(0, 360, DONUT_INNER_RADIUS));
}

function donutHoverLabel(slice: DonutSlice) {
  const midpoint = (slice.startAngle + slice.endAngle) / 2;
  if (slice.key === "issue") {
    const anchor = donutPoint(midpoint, DONUT_INNER_RADIUS + 1);
    const elbow = donutPoint(midpoint, DONUT_INNER_RADIUS - 18);
    const end = { x: elbow.x, y: Math.max(18, elbow.y - 14) };
    return { anchor, elbow, end, textAnchor: "middle" as const, textX: end.x };
  }

  const depth = isFrontFacing(midpoint) ? DONUT_DEPTH : 0;
  const anchor = donutPoint(midpoint, DONUT_OUTER_RADIUS + 3, depth);
  const outwardPoint = donutPoint(midpoint, DONUT_OUTER_RADIUS + 24, depth);
  const isRight = anchor.x >= DONUT_CENTER_X;
  const elbow = { x: outwardPoint.x, y: outwardPoint.y };
  const end = { x: isRight ? 252 : -12, y: elbow.y };
  const textAnchor: "end" | "start" = isRight ? "end" : "start";
  return { anchor, elbow, end, textAnchor, textX: end.x + (isRight ? -4 : 4) };
}

function TaskOverviewDonut({ activeTask, onTaskChange, onTaskSelect, slices }: {
  activeTask: TaskKey | null;
  onTaskChange: (task: TaskKey | null) => void;
  onTaskSelect: (task: TaskKey) => void;
  slices: DonutSlice[];
}) {
  const gradientPrefix = useId().replace(/:/g, "");

  return <svg aria-label="운영 작업 현황 도넛. 조각을 선택하면 해당 작업으로 이동합니다." className="task-donut-svg" onPointerLeave={() => onTaskChange(null)} role="group" viewBox="0 0 240 240">
    <defs>
      {slices.map((slice) => {
        const color = donutColors[slice.key];
        return <linearGradient id={`${gradientPrefix}-${slice.key}`} key={slice.key} x1="72" x2="164" y1="26" y2="184">
          <stop offset="0" stopColor={color.highlight} />
          <stop offset="0.55" stopColor={color.top} />
          <stop offset="1" stopColor={color.top} />
        </linearGradient>;
      })}
      {slices.map((slice) => {
        const color = donutColors[slice.key];
        return <linearGradient gradientUnits="userSpaceOnUse" id={`${gradientPrefix}-${slice.key}-side`} key={`${slice.key}-side`} x1={DONUT_CENTER_X} x2={DONUT_CENTER_X} y1={DONUT_CENTER_Y} y2={DONUT_CENTER_Y + DONUT_DEPTH}>
          <stop offset="0" stopColor={color.top} />
          <stop offset="0.42" stopColor={color.side} />
          <stop offset="1" stopColor={color.side} />
        </linearGradient>;
      })}
    </defs>
    <g className="task-donut-stage">
      {slices.map((slice) => {
        const wall = outerWallPath(slice.startAngle, slice.endAngle);
        const innerWalls = innerWallPaths(slice.startAngle, slice.endAngle);
        const color = donutColors[slice.key];
        return <g className="task-donut-slice task-donut-wall" data-active={activeTask === slice.key} data-muted={activeTask !== null && activeTask !== slice.key} key={slice.key}>
          {wall ? <path d={wall} fill={`url(#${gradientPrefix}-${slice.key}-side)`} /> : null}
          {innerWalls.map((innerWall, index) => <path className="task-donut-inner-wall" d={innerWall} fill={color.side} key={`${slice.key}-inner-${index}`} />)}
          {[slice.startAngle, slice.endAngle].map((angle) => {
            const cap = radialWallPath(angle);
            return cap ? <path d={cap} fill={`url(#${gradientPrefix}-${slice.key}-side)`} key={angle} /> : null;
          })}
        </g>;
      })}
      {slices.map((slice) => {
        const card = taskCards.find((task) => task.key === slice.key)!;
        return <path aria-label={`${card.title}: ${card.compactSummary}`} className="task-donut-slice task-donut-top" d={donutTopPath(slice.startAngle, slice.endAngle)} data-active={activeTask === slice.key} data-muted={activeTask !== null && activeTask !== slice.key} fill={`url(#${gradientPrefix}-${slice.key})`} key={slice.key} onBlur={() => onTaskChange(null)} onClick={() => onTaskSelect(slice.key)} onFocus={() => onTaskChange(slice.key)} onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); onTaskSelect(slice.key); } }} onPointerEnter={() => onTaskChange(slice.key)} role="button" tabIndex={0} />;
      })}
      <path className="task-donut-inner-rim" d={donutInnerRimPath()} />
      {activeTask ? (() => {
        const slice = slices.find((item) => item.key === activeTask)!;
        const card = taskCards.find((item) => item.key === activeTask)!;
        const label = donutHoverLabel(slice);
        const leaderPath = `M ${pointPath(label.anchor)} L ${pointPath(label.elbow)} L ${pointPath(label.end)}`;
        return <g className="task-donut-hover-label" pointerEvents="none">
          <path className="task-donut-hover-label-line" d={leaderPath} />
          <circle cx={label.anchor.x} cy={label.anchor.y} r="1.35" />
          <text textAnchor={label.textAnchor} x={label.textX} y={label.end.y - 2}>{card.count}건</text>
        </g>;
      })() : null}
    </g>
  </svg>;
}

function TaskOperationRow({ active, card, onActiveChange, onTabChange }: {
  active: boolean;
  card: TaskCard;
  onActiveChange: (task: TaskKey | null) => void;
  onTabChange: (task: TaskKey) => void;
}) {
  return <button aria-label={`${card.title} 작업 열기`} className="task-operation-row group w-full rounded-xl border bg-card px-3 py-3 text-left outline-none shadow-xs transition focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2" data-active={active} data-tone={card.tone} onBlur={() => onActiveChange(null)} onClick={() => onTabChange(card.key)} onFocus={() => onActiveChange(card.key)} onPointerEnter={() => onActiveChange(card.key)} onPointerLeave={() => onActiveChange(null)} type="button">
    <span className="flex items-start justify-between gap-3"><span className="flex min-w-0 items-center gap-2"><span className="task-operation-indicator size-2 shrink-0 rounded-full" /><span className="task-operation-title font-semibold">{card.title}</span></span><ArrowRight className="size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-focus-visible:translate-x-0.5" aria-hidden="true" /></span>
    <span className="mt-2 block text-xs leading-5 text-muted-foreground"><Bot className="task-operation-icon mr-1 inline size-3.5" aria-hidden="true" /><span className="font-semibold text-foreground">AI Copilot</span> · {card.compactSummary}</span>
    <span className="mt-1 block text-xs text-muted-foreground">{card.detail}</span>
  </button>;
}

function TaskOverview({ controlCode, onTabChange }: { controlCode: string; onTabChange: (tab: TaskKey) => void }) {
  const visualTotal = taskCards.reduce((sum, card) => sum + Math.max(card.count, 1), 0);
  const donutSlices: DonutSlice[] = [];
  let cursor = 0;
  const sliceGap = 1.5;
  for (const card of taskCards) {
    const span = (Math.max(card.count, 1) / visualTotal) * 360;
    donutSlices.push({ endAngle: cursor + span - (sliceGap / 2), key: card.key, startAngle: cursor + (sliceGap / 2) });
    cursor += span;
  }
  const displayCode = controlCode;
  const [activeTask, setActiveTask] = useState<TaskKey | null>(null);

  return <div className="task-overview-layout grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(18rem,2fr)] lg:gap-8 lg:items-start xl:gap-10">
    <section aria-label="운영 작업 현황 도넛" className="min-w-0">
      <h2 className="mb-2 text-center text-lg font-semibold tracking-[-0.02em]">{displayCode} 통제 현황</h2>
      <div className="task-overview-stage grid min-h-[22rem] place-items-center px-4 py-5 sm:min-h-[27rem]">
        <div className="task-overview-donut grid w-full max-w-[31rem] aspect-square place-items-center">
          <TaskOverviewDonut activeTask={activeTask} onTaskChange={setActiveTask} onTaskSelect={onTabChange} slices={donutSlices} />
        </div>
      </div>
    </section>
    <aside aria-label="세부 운영 작업" className="grid gap-2 lg:w-full lg:pt-4">
      {taskCards.map((card) => <TaskOperationRow active={activeTask === card.key} card={card} key={card.key} onActiveChange={setActiveTask} onTabChange={onTabChange} />)}
    </aside>
  </div>;
}

function EventEvidenceTimeline() {
  const events = [
    { time: "13:21", source: "Microsoft Entra ID", target: "e.park", observed: "로그인 위치 = Frankfurt", field: "signInLogs.location.city", status: "위치 이상" },
    { time: "13:24", source: "AWS CloudTrail", target: "e.park", observed: "관리 콘솔 로그인 · MFAUsed = No", field: "ConsoleLogin.additionalEventData.MFAUsed", status: "추가 인증 미사용" },
    { time: "13:26", source: "Wazuh 파일 변경 감시", target: "app-01", observed: "/etc/sudoers 변경", field: "syscheck.path · syscheck.event", status: "권한 설정 변경" },
    { time: "13:27", source: "GapZer0 상관 규칙", target: "INC-2026-041", observed: "IAM-ANOM-04 규칙 일치", field: "correlation.rule_id · case.status", status: "조사 중" },
  ];

  return <section className="bg-muted/20 px-4 py-5"><div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between"><div><p className="font-semibold">사건 판단에 사용한 자동 수집 기록</p><p className="mt-1 text-sm text-muted-foreground">사건에 연결된 원본 기록의 시간·대상·감지 값을 그대로 표시합니다.</p></div><Badge className="w-fit" variant="destructive">INC-2026-041 · 조사 중</Badge></div><ol className="mt-4 overflow-hidden rounded-xl border bg-card">{events.map((event, index) => <li className="grid gap-2 border-b p-3 last:border-b-0 md:grid-cols-[4.5rem_10rem_8rem_minmax(0,1fr)_minmax(10rem,.9fr)_7rem] md:items-center" key={`${event.time}-${event.source}`}><p className="text-sm font-semibold text-primary">{index + 1}. {event.time}</p><p className="text-sm font-medium">{event.source}</p><p className="text-sm">{event.target}</p><p className="text-sm">{event.observed}</p><p className="text-xs text-muted-foreground">원본: {event.field}</p><Badge className="w-fit" variant="destructive">{event.status}</Badge></li>)}</ol></section>;
}

export function ControlItemDetailPage() {
  const routeParams = useParams<{ itemId?: string }>();
  const router = useRouter();
  const searchParams = useSearchParams();
  const instanceControlId = routeParams?.itemId ?? "090001000001";
  const { instance, control } = findControlItem(instanceControlId);
  const neighbors = getControlItemNeighbors(instanceControlId);
  const searchParamString = searchParams?.toString() ?? "";
  const [activeTab, setActiveTab] = useState(searchParams?.get("tab") ?? "overview");
  const previewDomain = searchParams?.get("previewDomain");
  const previewControl = searchParams?.get("previewControl");
  const previewControlByDomain: Record<string, string> = { governance: "GOV-C-09", legal: "LCM-L-04", hr: "HRS-C-01", asset: "AST-C-01", continuity: "CON-C-01", protection: "INF-C-01", supplier: "SUP-C-01", physical: "PHY-C-01", iam: "IAM-C-01", configuration: "SCF-C-01", application: "APP-E-01", network: "SNS-C-01", assurance: "ISA-C-01", event: "IEM-C-01", vulnerability: "TVM-C-01" };
  const dashboardControl = process.env.NODE_ENV === "development" && (previewControl || previewDomain) ? findCommonControl(previewControl ?? previewControlByDomain[previewDomain ?? ""] ?? control.id) : control;
  const verificationControl = frameworkCatalog.find((catalogControl) => catalogControl.id === dashboardControl.id) ?? dashboardControl;
  const isEventDashboard = verificationControl.id === "IEM-C-01";
  const evidenceRecords = evidenceRecordsForControl(verificationControl);
  const [notice, setNotice] = useState("");
  const submitNotice = (message: string) => setNotice(message);

  useEffect(() => {
    const navigateTo = (itemId: string) => {
      const params = new URLSearchParams(searchParamString);
      params.set("tab", activeTab);
      params.delete("previewDomain");
      params.delete("previewControl");
      router.push(`/control-items/${itemId}?${params.toString()}`);
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      const target = event.target instanceof HTMLElement ? event.target : null;
      const isEditing = target?.closest("input, textarea, select, button, a, [contenteditable='true'], [role='dialog']");
      if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || isEditing) return;
      if (event.key === "ArrowLeft" && neighbors.previous) {
        event.preventDefault();
        navigateTo(neighbors.previous.id);
      }
      if (event.key === "ArrowRight" && neighbors.next) {
        event.preventDefault();
        navigateTo(neighbors.next.id);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [activeTab, neighbors.next, neighbors.previous, router, searchParamString]);

  return <div className="space-y-5">
    <section className="operation-detail-header rounded-xl border bg-card shadow-xs">
      <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0"><p className="eyebrow">통제 항목 상세</p><h1 className="operation-detail-title">{control.id} · {control.title}</h1><p className="operation-detail-description">{control.summary}</p></div>
        <div className="flex shrink-0 flex-wrap items-center gap-2"><Badge className="max-w-full whitespace-normal text-left" variant="secondary">{instance.id} · {instance.name}</Badge><Button asChild variant="outline"><a href={`/instances/${instance.id}`}><ArrowLeft aria-hidden="true" /> 조직 범위 관리</a></Button></div>
      </div>
    </section>

    {notice ? <div className="operation-notice flex items-center gap-2 rounded-lg border px-4 py-3 text-sm" role="status"><CheckCircle2 className="size-4 text-primary" aria-hidden="true" />{notice}</div> : null}

    <Tabs className="gap-5" onValueChange={setActiveTab} value={activeTab}>
      <TabsList aria-label="통제 항목 운영 탭" variant="line" className="w-full justify-start gap-1 overflow-x-auto rounded-none border-b border-border px-1 scrollbar-none">
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="overview">개요</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="evidence">증적</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="test">검증·재시험</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="issue">개선·예외</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="history">이력</TabsTrigger>
      </TabsList>

      <TabsContent className="mt-0" value="overview"><TaskOverview controlCode={control.id} onTabChange={setActiveTab} /></TabsContent>

      <TabsContent className="mt-0" value="evidence"><ControlEvidenceTab instanceControlId={instanceControlId} instanceId={instance.id} ownerName={instance.owner} /></TabsContent>

      <TabsContent className="mt-0" value="test"><div className="grid gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(19rem,.85fr)] xl:items-stretch">
        <DomainVerificationDashboard control={verificationControl} onRecordTest={() => submitNotice("시험 결과 기록 초안을 열었습니다.")} />
        <ControlVerificationCycle control={verificationControl} />
        <Card className="min-w-0 xl:col-span-2"><CardHeader className="border-b"><CardTitle>증적별 시험 결과</CardTitle><CardDescription>실패 증적은 재시험으로 이어지고, 제출·검토 상태와 분리해 판정합니다.</CardDescription></CardHeader><CardContent className="divide-y p-0">{evidenceRecords.map((record) => <article className="grid gap-3 p-4 md:grid-cols-[minmax(0,1.1fr)_7rem_7rem_8rem_minmax(0,1fr)] md:items-center" key={record.id}><div><p className="font-medium">{record.title}</p><p className="mt-1 text-xs text-muted-foreground">{record.id} · 제출자 {record.uploader}</p></div><p className="text-sm">{record.submittedAt}</p><StatusBadge status={record.result} /><p className="text-sm">{record.retest}</p><p className="text-sm leading-6 text-muted-foreground">{record.rationale}</p></article>)}{isEventDashboard ? <EventEvidenceTimeline /> : null}</CardContent></Card>
      </div></TabsContent>

      <TabsContent className="mt-0" value="issue"><Card><CardHeader className="border-b"><div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"><div><CardTitle>검증 경고</CardTitle><CardDescription className="mt-1">실패한 증적 검증을 개선과제 또는 예외로 처리합니다. Fail이 개선과제를 자동 생성하지는 않습니다.</CardDescription></div><Badge className="w-fit" variant="destructive">검증 실패 1건</Badge></div></CardHeader><CardContent className="p-4"><article className="remediation-warning flex flex-col gap-4 rounded-xl border p-4 lg:flex-row lg:items-center lg:justify-between"><div className="flex gap-3"><span className="remediation-warning-icon grid size-10 shrink-0 place-items-center rounded-full"><AlertTriangle className="size-5" aria-hidden="true" /></span><div><p className="font-semibold">KRI 임계치 변경 승인 근거 누락</p><p className="mt-1 text-sm leading-6 text-muted-foreground">EVD-2403에 변경 승인자와 적용일이 확인되지 않았습니다. 위험 수준과 보상통제 존재 여부를 검토해 처리 방식을 선택하세요.</p><p className="mt-2 text-xs text-muted-foreground">발견 2026-09-18 · 제출자 김대리 · 재시험 2026-09-26</p></div></div><div className="flex shrink-0 flex-wrap gap-2"><Button onClick={() => submitNotice("예외 검토 초안을 등록했습니다.")} variant="outline"><ShieldAlert aria-hidden="true" /> 예외 처리</Button><Button onClick={() => submitNotice("김대리에게 개선과제를 등록했습니다.")}><FilePlus2 aria-hidden="true" /> 개선과제 등록</Button></div></article></CardContent></Card></TabsContent>

      <TabsContent className="mt-0" value="history"><Card><CardHeader className="border-b"><div className="flex items-start justify-between gap-3"><div><CardTitle>운영 변경 이력</CardTitle><CardDescription className="mt-1">증적·검증·적용성·기준선 연결을 감사 가능한 커밋형 이력으로 확인합니다.</CardDescription></div><Badge variant="secondary">4개 기록</Badge></div></CardHeader><CardContent className="p-6"><div className="ml-1 border-l-2 border-primary/25 pl-5">{[
        ["7ea40f2", "검증 판정 변경", "EVD-2403을 개선 필요로 판정하고 재시험 일정을 등록했습니다.", "2026-09-18 · 육은서"],
        ["b92dc47", "증적 추가 및 제출", "risk-kpi-kri-improvement-plan.xlsx를 김대리가 제출했습니다.", "2026-09-12 · 김대리"],
        ["f3ad91b", "통제 적용성 재확인", "본사 보안 플랫폼 범위에서 적용 상태와 담당자를 확인했습니다.", "2026-09-12 · 육은서"],
        ["c019ab4", "Framework v0.1 기준선 연결", `${control.id}의 ISMS-P 및 CSF 매핑 기준선을 연결했습니다.`, "2026-09-01 · 시스템"],
      ].map(([hash, title, copy, meta], index) => <article className={index === 0 ? "relative" : "relative mt-5"} key={hash}><span className="absolute -left-[1.56rem] top-1.5 size-2.5 rounded-full bg-primary ring-4 ring-card" /><div className="flex flex-wrap items-center gap-2"><code className="rounded bg-muted px-1.5 py-0.5 text-xs">{hash}</code><strong>{title}</strong></div><p className="mt-2 text-sm text-muted-foreground">{copy}</p><p className="mt-1 text-xs text-muted-foreground">{meta}</p></article>)}</div></CardContent></Card></TabsContent>
    </Tabs>

  </div>;
}
