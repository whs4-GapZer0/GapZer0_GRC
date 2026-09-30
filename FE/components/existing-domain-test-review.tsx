"use client";

import { useState } from "react";

import {
  ControlVerificationCycle,
  DomainVerificationDashboard,
  getControlVerificationProfile,
  getManualEvidenceContract,
  LIVE_BOARD_CONTROL_IDS,
  type ControlVerificationInput,
  type LiveBoardData,
} from "@/components/control-verification-dashboard";
import type { InstanceControlVerification } from "@/lib/api-types";
import { StatusBadge } from "@/components/status-badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

type TestResultRecord = {
  id: string;
  title: string;
  uploader: string;
  submittedAt: string;
  result: string;
  retest: string;
  rationale: string;
};

const judgmentLabel: Record<string, string> = { passed: "통과", failed: "개선 필요", inconclusive: "평가 불가" };

/** Stored test results from GET /verification (never sample rows). */
function storedResultRecords(verification: InstanceControlVerification | null): TestResultRecord[] {
  return (verification?.evidence_results ?? []).map((result) => ({
    id: result.evidence_version_id,
    title: result.evidence_title,
    uploader: result.submitted_by.display_name,
    submittedAt: result.tested_at ? result.tested_at.slice(0, 10) : "—",
    result: judgmentLabel[result.judgment] ?? "평가 불가",
    retest: result.retest_due_at ? `재시험 기한 ${result.retest_due_at.slice(0, 10)}` : "—",
    rationale: result.finding_summary || "판정 사유가 기록되지 않았습니다.",
  }));
}

function manualEvidenceRecord(control: ControlVerificationInput, retest: string): TestResultRecord {
  const contract = getManualEvidenceContract(control);
  return {
    id: `MAN-${control.id}`,
    title: `${control.title} 검토 증적`,
    uploader: "—",
    submittedAt: "—",
    result: "미시험",
    retest,
    rationale: `${contract.sheetOrScope}의 필수 필드와 검토 기준을 업로드 후 실행합니다.`,
  };
}

function existingEvidenceRecordsForControl(control: ControlVerificationInput, verification: InstanceControlVerification | null): TestResultRecord[] {
  const profile = getControlVerificationProfile(control.id);
  if (profile.mode === "manual") return [manualEvidenceRecord(control, "자동 일정 없음")];
  if (profile.mode === "hybrid") return [...storedResultRecords(verification), manualEvidenceRecord(control, "자동 대조와 함께 검토")];
  if (LIVE_BOARD_CONTROL_IDS.has(control.id)) return storedResultRecords(verification);

  return [
    {
      id: "SCAN-TVM-2401",
      title: "취약점 Finding 수집",
      uploader: "자동 수집",
      submittedAt: "2026-09-18",
      result: "개선 필요",
      retest: "다음 CI·일일·주간 검사",
      rationale: "Finding ID·자산 ID·탐지 시각·상태 연결을 확인합니다.",
    },
    {
      id: "SCAN-TVM-2402",
      title: "취약점 우선순위 계산",
      uploader: "자동 수집",
      submittedAt: "2026-09-18",
      result: "통과",
      retest: "다음 스캔 후 재계산",
      rationale: "심각도와 자산 맥락을 바탕으로 우선순위를 재계산합니다.",
    },
  ];
}

export function ExistingDomainTestReview({ control, verification = null, verificationError = null, verificationLoading = false }: {
  control: ControlVerificationInput;
  verification?: InstanceControlVerification | null;
  verificationError?: string | null;
  verificationLoading?: boolean;
}) {
  const [notice, setNotice] = useState("");
  const evidenceRecords = existingEvidenceRecordsForControl(control, verification);
  const live: LiveBoardData | undefined = LIVE_BOARD_CONTROL_IDS.has(control.id)
    ? { observations: verification?.live_observations ?? [], loading: verificationLoading, error: verificationError }
    : undefined;

  return <>
    {notice ? <div className="operation-notice mb-5 flex items-center gap-2 rounded-lg border px-4 py-3 text-sm" role="status">{notice}</div> : null}
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(19rem,.85fr)] xl:items-stretch">
      <DomainVerificationDashboard control={control} live={live} onRecordTest={() => setNotice("시험 결과 기록 초안을 열었습니다.")} />
      <ControlVerificationCycle control={control} />
      <Card className="min-w-0 xl:col-span-2">
        <CardHeader className="border-b">
          <CardTitle>증적별 시험 결과</CardTitle>
          <CardDescription>실패 증적은 재시험으로 이어지고, 제출·검토 상태와 분리해 판정합니다.</CardDescription>
        </CardHeader>
        <CardContent className="divide-y p-0">
          {evidenceRecords.length ? null : <p className="px-6 py-8 text-sm text-muted-foreground">저장된 시험 결과가 아직 없습니다.</p>}
          {evidenceRecords.map((record) => <article className="grid gap-3 p-4 md:grid-cols-[minmax(0,1.1fr)_7rem_7rem_8rem_minmax(0,1fr)] md:items-center" key={record.id}>
            <div><p className="font-medium">{record.title}</p><p className="mt-1 text-xs text-muted-foreground">{record.id} · 제출자 {record.uploader}</p></div>
            <p className="text-sm">{record.submittedAt}</p>
            <StatusBadge status={record.result} />
            <p className="text-sm">{record.retest}</p>
            <p className="text-sm leading-6 text-muted-foreground">{record.rationale}</p>
          </article>)}
        </CardContent>
      </Card>
    </div>
  </>;
}
