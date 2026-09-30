"use client";

import type { ReactNode } from "react";
import type { EvidenceVerificationResult, InstanceControlVerification, LiveVerificationJudgment } from "@/lib/api-types";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { RefreshCw } from "lucide-react";

const judgmentLabel: Record<LiveVerificationJudgment, string> = {
  passed: "통과",
  failed: "실패",
  inconclusive: "평가 불가",
};

function judgmentVariant(judgment: LiveVerificationJudgment) {
  if (judgment === "failed") return "destructive" as const;
  if (judgment === "inconclusive") return "outline" as const;
  return "secondary" as const;
}

function formatTime(value: string | null) {
  if (!value) return "기록 없음";
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : new Intl.DateTimeFormat("ko-KR", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Seoul" }).format(date);
}

function EvidenceResult({ result }: { result: EvidenceVerificationResult }) {
  const judgment = result.judgment === "failed" || result.judgment === "passed" || result.judgment === "inconclusive" ? result.judgment : "inconclusive";
  return <article className="grid gap-3 border-b p-4 last:border-b-0 md:grid-cols-[minmax(0,1fr)_8rem_8rem_minmax(0,1.2fr)] md:items-center">
    <div className="min-w-0"><p className="font-medium">{result.evidence_title}</p><p className="mt-1 truncate text-xs text-muted-foreground">{result.evidence_reference} · {result.submitted_by.display_name}</p></div>
    <p className="text-sm">{formatTime(result.tested_at)}</p>
    <Badge variant={judgmentVariant(judgment)}>{judgmentLabel[judgment]}</Badge>
    <p className="text-sm leading-6 text-muted-foreground">{result.finding_summary || "판정 사유가 기록되지 않았습니다."}</p>
  </article>;
}

function CycleSummary({ verification }: { verification: InstanceControlVerification }) {
  const { cycle } = verification;
  const total = Math.max(cycle.evidence_total, 1);
  const attention = cycle.failed_count + cycle.inconclusive_count;
  const status = cycle.status === "retest_due" ? "재시험 필요" : cycle.status === "improvement_required" ? "개선 필요" : "운영 중";
  const variant = cycle.status === "retest_due" || cycle.status === "improvement_required" ? "destructive" as const : "secondary" as const;
  const situation = attention ? `실패·평가 불가 ${attention}건 확인 필요` : "저장된 시험 결과에 조치 필요 항목이 없습니다.";

  return <Card aria-label="검증 사이클" className="min-w-0 h-full"><CardHeader><div className="flex items-center justify-between gap-2"><div><CardTitle>검증 사이클</CardTitle><CardDescription className="mt-1">저장된 시험 결과와 다음 시험 일정을 확인합니다.</CardDescription></div><Badge variant={variant}>{status}</Badge></div></CardHeader><CardContent><div className="test-cycle-donut mx-auto grid size-36 place-items-center rounded-full p-5"><div className="grid size-full place-items-center rounded-full bg-card text-center"><strong>{cycle.passed_count} / {total}</strong><span className="text-xs text-muted-foreground">통과 증적</span></div></div><div className="mt-4 space-y-2 text-sm"><div className="flex justify-between gap-3"><span className="text-muted-foreground">현재 상황</span><strong className="text-right">{situation}</strong></div><div className="flex justify-between gap-3"><span className="text-muted-foreground">최근 시험</span><strong className="text-right">{formatTime(cycle.latest_tested_at)}</strong></div><div className="flex justify-between gap-3"><span className="text-muted-foreground">다음 시험 예정</span><strong className="text-right">{formatTime(cycle.next_test_at)}</strong></div></div></CardContent></Card>;
}

export function LiveTestReview({ afterOverview, error, loading, onRefresh, verification }: {
  afterOverview?: ReactNode;
  error: string | null;
  loading: boolean;
  onRefresh: () => void;
  verification: InstanceControlVerification | null;
}) {
  if (loading && !verification) return <Card><CardContent className="py-10 text-sm text-muted-foreground">실제 보안 제공자 결과를 조회하고 있습니다.</CardContent></Card>;
  if (error && !verification) return <Card><CardHeader><CardTitle>실시간 Test &amp; Review를 불러오지 못했습니다.</CardTitle><CardDescription>{error}</CardDescription></CardHeader><CardContent><Button onClick={onRefresh} size="sm" variant="outline"><RefreshCw /> 다시 시도</Button></CardContent></Card>;
  if (!verification) return null;

  const live = verification.live_observations ?? [];
  return <div className="grid gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(19rem,.85fr)] xl:items-stretch">
    <Card className="min-w-0 h-full gap-0">
      <CardHeader className="!block min-w-0 border-b !px-6 !py-4"><div className="flex w-full min-w-0 flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"><div className="min-w-0"><CardTitle>실시간 제공자 조회</CardTitle><CardDescription className="mt-1">{verification.definition.description}</CardDescription></div><Button aria-label="실시간 제공자 결과 새로고침" className="self-start" disabled={loading} onClick={onRefresh} size="sm" variant="outline"><RefreshCw className={loading ? "animate-spin" : ""} /> 새로고침</Button></div></CardHeader>
      <CardContent className="p-0">
        {error ? <p className="border-b px-6 py-3 text-sm text-destructive">최근 새로고침 실패: {error}</p> : null}
        {live.length ? <div className="divide-y">{live.map((item, index) => <article className="grid gap-3 p-4 md:grid-cols-[minmax(10rem,.8fr)_minmax(10rem,.9fr)_8rem_minmax(0,1.4fr)] md:items-center" key={`${item.source}-${item.target}-${item.reference}-${index}`}>
          <div><p className="font-medium">{item.source}</p><p className="mt-1 text-xs text-muted-foreground">수집: {formatTime(item.observed_at)}</p></div>
          <div className="min-w-0"><p className="truncate text-sm font-medium">{item.target}</p><p className="mt-1 truncate font-mono text-xs text-muted-foreground" title={item.reference}>원본: {item.reference}</p></div>
          <Badge variant={judgmentVariant(item.judgment)}>{judgmentLabel[item.judgment]}</Badge>
          <p className="text-sm leading-6 text-muted-foreground">{item.summary}</p>
        </article>)}</div> : <p className="px-6 py-8 text-sm text-muted-foreground">이 통제에는 연결된 실시간 제공자가 없거나, 수집 결과가 아직 없습니다.</p>}
        <div className="grid gap-3 border-t p-6 sm:grid-cols-3"><div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">시험 방법</p><p className="mt-1 font-medium">{verification.definition.method}</p></div><div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">표본</p><p className="mt-1 font-medium">{verification.definition.sample}</p></div><div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">통과 기준</p><p className="mt-1 font-medium">{verification.definition.pass_criteria}</p></div></div>
      </CardContent>
    </Card>

    <CycleSummary verification={verification} />

    {afterOverview ? <div className="min-w-0 xl:col-span-2">{afterOverview}</div> : null}

    <Card className="min-w-0 xl:col-span-2"><CardHeader className="border-b"><CardTitle>저장된 증적별 시험 결과</CardTitle><CardDescription>불변 이력으로 보관된 시험 결과입니다. 실패는 재시험 흐름에서 후속 조치합니다.</CardDescription></CardHeader><CardContent className="p-0">{verification.evidence_results.length ? verification.evidence_results.map((result) => <EvidenceResult key={`${result.evidence_version_id}-${result.tested_at}`} result={result} />) : <p className="px-6 py-8 text-sm text-muted-foreground">저장된 시험 증적이 아직 없습니다.</p>}</CardContent></Card>
  </div>;
}
