"use client";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";

import { useState, type ReactNode } from "react";
import type { EvidenceVerificationResult, InstanceControlVerification, LiveVerificationJudgment, ManualVerificationChecklistItem } from "@/lib/api-types";

import { FormField } from "@/components/form-field";
import { Badge } from "@/components/ui/badge";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { RefreshCw } from "lucide-react";
import { ReferenceLink } from "@/components/reference-link";

/** Shown above a saved snapshot whose criteria changed after collection. */
export const OUTDATED_BASIS_NOTICE = "판정 기준이 이 결과를 수집한 뒤 바뀌었습니다. 아래 결과는 이전 기준의 판정입니다. 정기 수집 통제는 수집 워커가 현재 기준으로 다시 수집하면 갱신되고, 그 밖의 통제는 결과를 다시 저장해야 갱신됩니다.";

const judgmentLabel: Record<LiveVerificationJudgment, string> = {
  passed: "통과",
  failed: "실패",
  inconclusive: "평가 불가",
};

function formatTime(value: string | null) {
  if (!value) return "기록 없음";
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : new Intl.DateTimeFormat("ko-KR", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Seoul" }).format(date);
}

function EvidenceResult({ result }: { result: EvidenceVerificationResult }) {
  const judgment = result.judgment === "failed" || result.judgment === "passed" || result.judgment === "inconclusive" ? result.judgment : "inconclusive";
  const checklistCount = result.manual_checklist_checked_count;
  const checklistTotal = result.manual_checklist_total;
  const detail = checklistCount !== null && checklistCount !== undefined && checklistTotal !== null && checklistTotal !== undefined
    ? `체크리스트 ${checklistCount}/${checklistTotal}개 확인 · ${result.finding_summary || "판정 사유가 기록되지 않았습니다."}`
    : result.finding_summary || "판정 사유가 기록되지 않았습니다.";
  return <article className="grid gap-3 border-b p-4 last:border-b-0 md:grid-cols-[minmax(0,1fr)_8rem_8rem_minmax(0,1.2fr)] md:items-center">
    <div className="min-w-0"><p className="font-medium">{result.evidence_title}</p><p className="mt-1 truncate text-xs text-muted-foreground">{result.evidence_reference} · {result.submitted_by.display_name}</p></div>
    <p className="text-sm">{formatTime(result.tested_at)}</p>
    <StatusBadge status={judgmentLabel[judgment]} />
    <p className="text-sm leading-6 text-muted-foreground">{detail}</p>
  </article>;
}

function CycleSummary({ onOpenIssues, verification, verificationSchedule }: { onOpenIssues?: () => void; verification: InstanceControlVerification; verificationSchedule?: string }) {
  const { cycle } = verification;
  const total = Math.max(cycle.evidence_total, 1);
  const attention = cycle.failed_count + cycle.inconclusive_count;
  const status = cycle.status === "retest_due" ? "재시험 필요" : cycle.status === "improvement_required" ? "개선 필요" : "운영 중";
  const variant = cycle.status === "retest_due" || cycle.status === "improvement_required" ? "destructive" as const : "secondary" as const;
  const situation = attention ? `실패·평가 불가 ${attention}건 확인 필요` : "저장된 시험 결과에 조치 필요 항목이 없습니다.";

  return <Card aria-label="검증 사이클" className="min-w-0 h-full"><CardHeader><div className="flex items-center justify-between gap-2"><div><CardTitle>검증 사이클</CardTitle><CardDescription className="mt-1">저장된 시험 결과와 다음 시험 일정을 확인합니다.</CardDescription></div><Badge variant={variant}>{status}</Badge></div></CardHeader><CardContent><div className="test-cycle-donut mx-auto grid size-36 place-items-center rounded-full p-5"><div className="grid size-full place-items-center rounded-full bg-card text-center"><strong>{cycle.passed_count} / {total}</strong><span className="text-xs text-muted-foreground">통과 증적</span></div></div><div className="mt-4 space-y-2 text-sm">{verificationSchedule ? <div className="flex justify-between gap-3"><span className="text-muted-foreground">검증 주기</span><strong className="text-right">{verificationSchedule}</strong></div> : null}<div className="flex justify-between gap-3"><span className="text-muted-foreground">현재 상황</span><strong className="text-right">{situation}</strong></div><div className="flex justify-between gap-3"><span className="text-muted-foreground">최근 시험</span><strong className="text-right">{formatTime(cycle.latest_tested_at)}</strong></div><div className="flex justify-between gap-3"><span className="text-muted-foreground">다음 시험 예정</span><strong className="text-right">{formatTime(cycle.next_test_at)}</strong></div></div>{cycle.failed_count > 0 && onOpenIssues ? <Button className="mt-4 w-full" onClick={onOpenIssues} variant="outline">개선·예외에서 검증 경고 처리</Button> : null}</CardContent></Card>;
}

export function ManualEvidenceChecklist({ checklist, evidenceVersions, saving, onSave, readOnly = false }: {
  checklist: ManualVerificationChecklistItem[];
  evidenceVersions: NonNullable<InstanceControlVerification["manual_evidence_versions"]>;
  saving: boolean;
  readOnly?: boolean;
  onSave: (input: { evidenceVersionId: string; checkedQuestionIds: string[] }) => Promise<void>;
}) {
  const [checkedQuestionIds, setCheckedQuestionIds] = useState<Set<string>>(() => new Set());
  const [evidenceVersionId, setEvidenceVersionId] = useState("");

  if (!checklist.length) return <p className="px-6 py-8 text-sm text-muted-foreground">발행된 수동 시험 체크리스트가 아직 없습니다.</p>;

  return <section aria-label="수동 증적 시험 체크리스트">
    <div className="flex flex-wrap items-center justify-between gap-2 border-b bg-muted/30 px-6 py-3">
      <p className="text-sm font-medium">평가 질문 {checklist.length}개</p>
      <Badge variant="outline">수동 증적</Badge>
    </div>
    <ol className="divide-y">
      {checklist.map((item) => {
        const checked = checkedQuestionIds.has(item.question_id);
        return <li className="flex gap-3 px-6 py-4" key={item.question_id}>
          <Checkbox
            aria-label={`${item.question_id} 확인`}
            checked={checked}
            disabled={readOnly}
            className="mt-1"
            id={`manual-check-${item.question_id}`}
            onCheckedChange={(value) => setCheckedQuestionIds((current) => {
              const next = new Set(current);
              if (value) next.add(item.question_id);
              else next.delete(item.question_id);
              return next;
            })}
          />
          <label className="min-w-0 cursor-pointer" htmlFor={`manual-check-${item.question_id}`}>
            <div className="flex flex-wrap items-center gap-2"><Badge variant="secondary">{item.perspective}</Badge><span className="font-mono text-xs text-muted-foreground">{item.question_id}</span></div>
            <p className="mt-2 text-sm leading-6">{item.question}</p>
          </label>
        </li>;
      })}
    </ol>
    <div className="space-y-3 border-t px-6 py-4 text-sm text-muted-foreground">
      {readOnly && <p>체크리스트는 조회할 수 있으며, 결과 기록은 통제 담당자만 가능합니다.</p>}
      <p>{checkedQuestionIds.size} / {checklist.length}개 확인</p>
      {evidenceVersions.length ? <FormField label="시험할 저장 증적"><NativeSelect aria-label="시험할 저장 증적" disabled={readOnly || saving} onChange={(event) => setEvidenceVersionId(event.target.value)} value={evidenceVersionId}><NativeSelectOption value="">Evidence Version을 선택하세요</NativeSelectOption>{evidenceVersions.map((version) => <NativeSelectOption key={version.id} value={version.id}>{version.title} · v{version.version_no} · {version.evidence_reference}</NativeSelectOption>)}</NativeSelect></FormField> : <p>시험할 수동 증적이 없습니다. 증적 탭에서 Evidence Version을 업로드하거나 연결하세요.</p>}
      <div className="flex flex-wrap items-center justify-between gap-3"><p>저장하면 선택한 Evidence Version과 체크 수가 불변 시험 결과로 기록됩니다.</p><Button aria-label="수동 증적 시험 결과 저장" disabled={readOnly || !evidenceVersionId || saving} onClick={() => void onSave({ evidenceVersionId, checkedQuestionIds: checklist.filter((item) => checkedQuestionIds.has(item.question_id)).map((item) => item.question_id) })} size="sm">{saving ? "저장 중…" : `${checkedQuestionIds.size}/${checklist.length}개 확인 결과 저장`}</Button></div>
    </div>
  </section>;
}

export function LiveTestReview({ afterOverview, controlStatement, error, loading, onMaterializeFailure, onOpenIssues, onRefresh, onSaveManualResult, verification, verificationSchedule }: {
  afterOverview?: ReactNode;
  controlStatement: string;
  error: string | null;
  loading: boolean;
  onMaterializeFailure?: () => void;
  onOpenIssues?: () => void;
  onRefresh: () => void;
  onSaveManualResult?: (input: { evidenceVersionId: string; checkedQuestionIds: string[] }) => Promise<void>;
  verification: InstanceControlVerification | null;
  /** The "검증 주기" wording the detail page already shows elsewhere; the row is hidden without it. */
  verificationSchedule?: string;
}) {
  if (loading && !verification) return <Card><CardContent className="py-10 text-sm text-muted-foreground">실제 보안 제공자 결과를 조회하고 있습니다.</CardContent></Card>;
  if (error && !verification) return <Card><CardHeader><CardTitle>실시간 Test &amp; Review를 불러오지 못했습니다.</CardTitle><CardDescription>{error}</CardDescription></CardHeader><CardContent><Button onClick={onRefresh} size="sm" variant="outline"><RefreshCw /> 다시 시도</Button></CardContent></Card>;
  if (!verification) return null;

  const live = verification.live_observations ?? [];
  const manualChecklist = verification.definition.manual_checklist ?? [];
  const manualEvidenceVersions = verification.manual_evidence_versions ?? [];
  const requiredSources = verification.definition.required_sources ?? [];
  const isManualTest = verification.definition.collection_mode === "manual_upload";
  // Hybrid controls show the automated observations and the manual checklist; both must pass.
  const isHybridTest = verification.definition.collection_mode === "hybrid_collection";
  const hasLiveFailure = live.some((item) => item.judgment === "failed");
  return <div className="grid gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(19rem,.85fr)] xl:items-stretch">
    <Card className="min-w-0 h-full gap-0">
      <CardHeader className="!block min-w-0 border-b !px-6 !py-4"><div className="flex w-full min-w-0 flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"><div className="min-w-0"><CardTitle>{isManualTest ? "수동 증적 시험" : "실시간 제공자 조회"}</CardTitle><CardDescription className="mt-1 whitespace-pre-line break-words leading-6">{controlStatement}</CardDescription></div>{!isManualTest ? <div className="flex flex-wrap gap-2 self-start">{hasLiveFailure && onMaterializeFailure ? <Button aria-label="실패 결과 저장 및 검증 경고 반영" disabled={loading} onClick={onMaterializeFailure} size="sm">실패 결과 저장·경고 반영</Button> : null}<Button aria-label="실시간 제공자 결과 새로고침" disabled={loading} onClick={onRefresh} size="sm" variant="outline"><RefreshCw className={loading ? "animate-spin" : ""} /> 새로고침</Button></div> : null}</div>{!isManualTest && requiredSources.length ? <div aria-label="검증 원천" className="mt-3"><p className="text-xs font-medium text-muted-foreground">검증 원천 <span className="font-normal">· 수집 결과와 별도로, 이 통제에서 확인해야 하는 원천입니다.</span></p><div className="mt-2 flex flex-wrap gap-2">{requiredSources.map((item) => <span className="inline-flex max-w-full flex-wrap items-center gap-x-2 gap-y-1 rounded-md border bg-muted/30 px-2 py-1 text-xs" key={`${item.source}:${item.reference}`}><span className="font-medium">{item.source}</span><ReferenceLink reference={item.reference} source={item.source} className="text-muted-foreground" /></span>)}</div></div> : null}{!isManualTest && hasLiveFailure && onMaterializeFailure ? <CardDescription className="mt-3">저장하면 현재 실패 관측을 불변 시험 결과로 남기고, 개선·예외의 검증 경고로 연결합니다.</CardDescription> : null}</CardHeader>
      <CardContent className="p-0">
        {isManualTest ? <>{error ? <p className="border-b px-6 py-3 text-sm text-destructive">최근 저장 실패: {error}</p> : null}<ManualEvidenceChecklist readOnly={verification?.permissions?.can_execute !== true} checklist={manualChecklist} evidenceVersions={manualEvidenceVersions} key={manualChecklist.map((item) => item.question_id).join(":")} onSave={onSaveManualResult ?? (async () => undefined)} saving={loading} /></> : <>{error ? <p className="border-b px-6 py-3 text-sm text-destructive">최근 새로고침 실패: {error}</p> : null}
        {live.length && verification.live_observation_basis === "outdated" ? <p className="border-b border-judgment-pending-border bg-judgment-pending-background px-6 py-3 text-sm text-judgment-pending-foreground" role="status">{OUTDATED_BASIS_NOTICE}</p> : null}
        {live.length ? <div className="divide-y">{live.map((item, index) => <article className="grid gap-3 p-4 md:grid-cols-[minmax(10rem,.8fr)_minmax(10rem,.9fr)_8rem_minmax(0,1.4fr)] md:items-center" key={`${item.source}-${item.target}-${item.reference}-${index}`}>
          <div><p className="font-medium">{item.source}</p><p className="mt-1 text-xs text-muted-foreground">수집: {formatTime(item.observed_at)}</p></div>
          <div className="min-w-0"><p className="whitespace-normal break-words text-sm font-medium [overflow-wrap:anywhere]">{item.target}</p>{item.branch ? <p className="mt-1 truncate font-mono text-xs text-muted-foreground">브랜치: {item.branch}{item.commit_sha ? ` · ${item.commit_sha.slice(0, 12)}` : ""}{item.workflow_run_id ? ` · run ${item.workflow_run_id}` : ""}</p> : null}<p className="mt-1 text-xs text-muted-foreground">출처: <ReferenceLink reference={item.reference} source={item.source} /></p></div>
          <StatusBadge status={judgmentLabel[item.judgment]} />
          <p className="text-sm leading-6 text-muted-foreground">{item.summary}</p>
        </article>)}</div> : <p className="px-6 py-8 text-sm text-muted-foreground">{requiredSources.length ? "검증 원천은 정의되어 있지만, 구성된 제공자가 아직 수집 결과를 반환하지 않았습니다." : "이 통제에는 발행된 실시간 제공자 원천이 없습니다."}</p>}{isHybridTest ? <section aria-label="수동 증적 확인" className="border-t"><div className="px-6 pt-5"><p className="font-semibold">수동 증적 확인</p><p className="mt-1 text-sm text-muted-foreground">자동 판정과 함께 제출된 증적을 발행된 평가 질문으로 확인합니다. 두 검증이 모두 통과해야 합니다.</p></div><ManualEvidenceChecklist readOnly={verification?.permissions?.can_execute !== true} checklist={manualChecklist} evidenceVersions={manualEvidenceVersions} key={`hybrid:${manualChecklist.map((item) => item.question_id).join(":")}`} onSave={onSaveManualResult ?? (async () => undefined)} saving={loading} /></section> : null}</>}
      </CardContent>
    </Card>

    <CycleSummary onOpenIssues={onOpenIssues} verification={verification} verificationSchedule={verificationSchedule} />

    {!isManualTest && afterOverview ? <div className="min-w-0 xl:col-span-2">{afterOverview}</div> : null}

    <Card className="min-w-0 xl:col-span-2"><CardHeader className="border-b"><CardTitle>저장된 증적별 시험 결과</CardTitle><CardDescription>불변 이력으로 보관된 시험 결과입니다. 실패는 재시험 흐름에서 후속 조치합니다.</CardDescription></CardHeader><CardContent className="p-0">{verification.evidence_results.length ? verification.evidence_results.map((result) => <EvidenceResult key={`${result.evidence_version_id}-${result.tested_at}`} result={result} />) : <p className="px-6 py-8 text-sm text-muted-foreground">저장된 시험 증적이 아직 없습니다.</p>}</CardContent></Card>
  </div>;
}
