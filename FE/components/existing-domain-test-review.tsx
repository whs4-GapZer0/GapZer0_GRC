"use client";

import type { ReactNode } from "react";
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
import { ManualEvidenceChecklist } from "@/components/live-test-review";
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
  const profile = getControlVerificationProfile(control.id, control.frequency);
  if (profile.mode === "manual") return [manualEvidenceRecord(control, "자동 일정 없음")];
  // A hybrid control's pending Evidence Versions belong in the checklist panel,
  // not in immutable result history. Only saved results may appear as result rows.
  if (profile.mode === "hybrid") return storedResultRecords(verification);
  if (LIVE_BOARD_CONTROL_IDS.has(control.id)) return storedResultRecords(verification);

  return storedResultRecords(verification);
}

export function ExistingDomainTestReview({ control, verification = null, verificationError = null, verificationLoading = false, onSaveManualResult, afterOverview }: {
  control: ControlVerificationInput;
  verification?: InstanceControlVerification | null;
  verificationError?: string | null;
  verificationLoading?: boolean;
  onSaveManualResult?: (input: { evidenceVersionId: string; checkedQuestionIds: string[] }) => Promise<void>;
  afterOverview?: ReactNode;
}) {
  const evidenceRecords = existingEvidenceRecordsForControl(control, verification);
  const live: LiveBoardData | undefined = LIVE_BOARD_CONTROL_IDS.has(control.id)
    ? {
      observations: verification?.live_observations ?? [],
      loading: verificationLoading,
      error: verificationError,
      snapshotState: verification?.live_observation_state,
    }
    : undefined;
  const manualChecklist = verification?.definition.manual_checklist ?? [];
  const manualEvidenceVersions = verification?.manual_evidence_versions ?? [];
  const isHybrid = verification?.definition.collection_mode === "hybrid_collection";

  return <>
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(19rem,.85fr)] xl:items-stretch">
      <DomainVerificationDashboard control={control} live={live} afterOverview={afterOverview} />
      <ControlVerificationCycle control={control} verification={verification} />
      {isHybrid ? <Card className="min-w-0 xl:col-span-2"><CardHeader className="border-b"><CardTitle>수동 증적 시험</CardTitle><CardDescription>자동 관측과 별도로, 발행된 체크리스트와 실제 Evidence Version을 선택해 불변 시험 결과를 기록합니다.</CardDescription></CardHeader><CardContent className="p-0">{verificationError ? <p className="border-b px-6 py-3 text-sm text-destructive">최근 수동 시험 저장 실패: {verificationError}</p> : null}<ManualEvidenceChecklist checklist={manualChecklist} evidenceVersions={manualEvidenceVersions} onSave={onSaveManualResult ?? (async () => undefined)} saving={verificationLoading} /></CardContent></Card> : null}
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
