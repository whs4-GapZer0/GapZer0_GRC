"use client";

import type { ReactNode } from "react";
import {
  ControlVerificationCycle,
  DomainVerificationDashboard,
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

export function ExistingDomainTestReview({ control, verification = null, verificationError = null, verificationLoading = false, onSaveManualResult, afterOverview }: {
  control: ControlVerificationInput;
  verification?: InstanceControlVerification | null;
  verificationError?: string | null;
  verificationLoading?: boolean;
  onSaveManualResult?: (input: { evidenceVersionId: string; checkedQuestionIds: string[] }) => Promise<void>;
  afterOverview?: ReactNode;
}) {
  const collectionMode = verification?.definition.collection_mode;
  // Connector boards plus any control whose published collection_mode is
  // automated/hybrid (e.g. Google Sheets ledger rules) render live_observations.
  const live: LiveBoardData | undefined = LIVE_BOARD_CONTROL_IDS.has(control.id) || collectionMode === "automated_collection" || collectionMode === "hybrid_collection"
    ? {
      observations: verification?.live_observations ?? [],
      loading: verificationLoading,
      error: verificationError,
      snapshotState: verification?.live_observation_state,
      basisOutdated: verification?.live_observation_basis === "outdated",
      definition: verification ? {
        requiredSources: verification.definition.required_sources ?? [],
        method: verification.definition.method,
        sample: verification.definition.sample,
        passCriteria: verification.definition.pass_criteria,
      } : undefined,
    }
    : undefined;
  const manualChecklist = verification?.definition.manual_checklist ?? [];
  const manualEvidenceVersions = verification?.manual_evidence_versions ?? [];
  // A manual-only control's checklist renders inside
  // DomainVerificationDashboard's single combined card — the same layout
  // LiveTestReview uses for its own manual controls — instead of a second,
  // separate card here. Only hybrid controls (automated board + a manual
  // checklist alongside it) still need their own checklist card below.
  const showManualChecklist = collectionMode === "hybrid_collection";
  const manual = collectionMode === "manual_upload" ? {
    checklist: manualChecklist,
    evidenceVersions: manualEvidenceVersions,
    onSave: onSaveManualResult ?? (async () => undefined),
    saving: verificationLoading,
    readOnly: verification?.permissions?.can_execute !== true,
    error: verificationError,
    method: verification?.definition.method ?? "—",
    sample: verification?.definition.sample ?? "—",
    passCriteria: verification?.definition.pass_criteria ?? "—",
  } : undefined;
  // A manual-only control's result row is real stored evidence or nothing — never
  // a fabricated "not yet tested" placeholder. The pending Evidence Version for a
  // not-yet-saved manual/hybrid test belongs in the checklist panel above, not
  // here; this section is immutable saved-result history only, same as LiveTestReview,
  // which shows "저장된 시험 증적이 아직 없습니다." when empty.
  const evidenceRecords = storedResultRecords(verification);

  return <>
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(19rem,.85fr)] xl:items-stretch">
      <DomainVerificationDashboard afterOverview={afterOverview} collectionMode={collectionMode} control={control} live={live} manual={manual} />
      <ControlVerificationCycle control={control} verification={verification} />
      {showManualChecklist ? <Card className="min-w-0 xl:col-span-2"><CardHeader className="border-b"><CardTitle>수동 증적 시험</CardTitle><CardDescription>발행된 체크리스트와 실제 Evidence Version을 선택해 불변 시험 결과를 기록합니다.</CardDescription></CardHeader><CardContent className="p-0">{verificationError ? <p className="border-b px-6 py-3 text-sm text-destructive">최근 수동 시험 저장 실패: {verificationError}</p> : null}<ManualEvidenceChecklist readOnly={verification?.permissions?.can_execute !== true} checklist={manualChecklist} evidenceVersions={manualEvidenceVersions} onSave={onSaveManualResult ?? (async () => undefined)} saving={verificationLoading} /></CardContent></Card> : null}
      <Card className="min-w-0 xl:col-span-2">
        <CardHeader className="border-b">
          <CardTitle>저장된 증적별 시험 결과</CardTitle>
          <CardDescription>불변 이력으로 보관된 시험 결과입니다. 실패는 재시험 흐름에서 후속 조치합니다.</CardDescription>
        </CardHeader>
        <CardContent className="divide-y p-0">
          {evidenceRecords.length ? null : <p className="px-6 py-8 text-sm text-muted-foreground">저장된 시험 증적이 아직 없습니다.</p>}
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
