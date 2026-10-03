"use client";

import { useEffect, useMemo, useState } from "react";
import { ArrowRight, FileCheck2, GitFork, Search, ShieldAlert } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { SampleDataBadge } from "@/components/evidence/evidence-shared";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";
import { classificationLabel, formatDate, formatDateTime, sourceLabel } from "@/lib/evidence-display";
import type { EvidenceControlJudgment, EvidenceControlMapItem, EvidenceControlMapSnapshot } from "@/lib/evidence-control-map";
import { getCollectedControlContent, type CollectedControlContent } from "@/lib/evidence-control-collection";

type ResultFilter = "all" | EvidenceControlJudgment;

const judgmentLabel: Record<EvidenceControlJudgment, string> = {
  passed: "통과",
  failed: "실패",
  untested: "미시험",
  blocked: "시험 불가",
  inconclusive: "판정 보류",
  unknown: "조회 불가",
};

export function InternalManagementPage({ initialData, initialError }: { initialData: EvidenceControlMapSnapshot; initialError?: string }) {
  const [query, setQuery] = useState("");
  const [scope, setScope] = useState("all");
  const [result, setResult] = useState<ResultFilter>("all");
  const [selectedEvidenceId, setSelectedEvidenceId] = useState(initialData.items[0]?.evidenceId ?? "");

  const scopes = useMemo(() => [...new Set(initialData.items.flatMap((item) => item.relations.map((relation) => relation.instanceName)))].sort(), [initialData.items]);
  const visibleItems = useMemo(() => initialData.items.filter((item) => {
    const keyword = query.trim().toLocaleLowerCase();
    const queryMatches = !keyword || [item.title, item.assetKey, ...item.relations.flatMap((relation) => [relation.controlKey, relation.controlTitle])]
      .some((value) => value.toLocaleLowerCase().includes(keyword));
    const scopeMatches = scope === "all" || item.relations.some((relation) => relation.instanceName === scope);
    const resultMatches = result === "all" || item.relations.some((relation) => relation.judgment === result);
    return queryMatches && scopeMatches && resultMatches;
  }), [initialData.items, query, result, scope]);
  const selected = visibleItems.find((item) => item.evidenceId === selectedEvidenceId) ?? visibleItems[0] ?? null;
  const metrics = useMemo(() => {
    const relations = initialData.items.flatMap((item) => item.relations);
    return {
      evidence: initialData.items.length,
      linkedControls: relations.length,
      passed: relations.filter((relation) => relation.judgment === "passed").length,
      failed: relations.filter((relation) => relation.judgment === "failed").length,
    };
  }, [initialData.items]);

  return <>
    <PageHeader
      eyebrow="EVIDENCE CONTROL MAP"
      title="증적 기반 사내 관리"
      description="하나의 증적이 재사용되는 모든 통제 항목을 확인하고, 각 항목의 최신 시험 결과를 증적 기준으로 살펴봅니다."
    />

    <div className="mb-4 flex flex-wrap items-center gap-2 text-xs text-muted-foreground"><SampleDataBadge /><span>기준 {formatDateTime(initialData.asOf)} (KST) · 증적 검토 상태와 통제 시험 결과는 별도입니다.</span></div>
    {initialError ? <div className="mb-4 flex items-center gap-2 rounded-lg border border-destructive/40 bg-destructive/5 px-4 py-3 text-sm text-destructive" role="alert"><ShieldAlert className="size-4 shrink-0" aria-hidden="true" />{initialError}</div> : null}

    <section aria-label="증적 기반 현황" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <MetricCard icon={FileCheck2} label="관리 증적" value={metrics.evidence} description="증적 자산" />
      <MetricCard icon={GitFork} label="연결 통제" value={metrics.linkedControls} description="증적 연결 수" />
      <MetricCard label="통과 항목" tone="ok" value={metrics.passed} description="최신 시험 통과" />
      <MetricCard label="실패 항목" tone="danger" value={metrics.failed} description="우선 조치 필요" />
    </section>

    <section aria-label="증적 관계 조회 조건" className="mt-4 grid gap-3 rounded-lg border bg-card p-3 lg:grid-cols-[minmax(0,1fr)_12rem_12rem]">
      <div className="relative"><Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden="true" /><Label className="sr-only" htmlFor="evidence-control-search">증적 또는 통제 검색</Label><Input id="evidence-control-search" className="pl-9" onChange={(event) => setQuery(event.target.value)} placeholder="증적명, EVD 번호 또는 통제 항목 검색" value={query} /></div>
      <Select value={scope} onValueChange={setScope}><SelectTrigger aria-label="조직 범위"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="all">조직 범위 전체</SelectItem>{scopes.map((item) => <SelectItem key={item} value={item}>{item}</SelectItem>)}</SelectContent></Select>
      <Select value={result} onValueChange={(value) => setResult(value as ResultFilter)}><SelectTrigger aria-label="최신 시험 결과"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="all">시험 결과 전체</SelectItem><SelectItem value="failed">실패 항목 있음</SelectItem><SelectItem value="passed">통과 항목 있음</SelectItem><SelectItem value="untested">미시험 항목 있음</SelectItem><SelectItem value="blocked">시험 불가 항목 있음</SelectItem><SelectItem value="inconclusive">판정 보류 항목 있음</SelectItem></SelectContent></Select>
    </section>

    <section aria-label="증적별 연결 통제 현황" className="mt-4 grid items-start gap-4 xl:grid-cols-[minmax(17rem,0.8fr)_minmax(0,1.6fr)]">
      <Card className="overflow-hidden">
        <CardHeader className="border-b pb-4"><CardTitle className="text-base">증적 {visibleItems.length}건</CardTitle><CardDescription>증적을 선택하면 연결 통제의 현재 시험 결과를 확인합니다.</CardDescription></CardHeader>
        <CardContent className="max-h-[39rem] space-y-1 overflow-y-auto p-2">
          {visibleItems.map((item) => <EvidenceSelector active={selected?.evidenceId === item.evidenceId} item={item} key={item.evidenceId} onSelect={() => setSelectedEvidenceId(item.evidenceId)} />)}
          {visibleItems.length === 0 ? <p className="px-3 py-10 text-center text-sm text-muted-foreground">조건에 맞는 증적이 없습니다.</p> : null}
        </CardContent>
      </Card>

      {selected ? <EvidenceImpactCard item={selected} /> : <EmptyImpactCard />}
    </section>
  </>;
}

function MetricCard({ icon: Icon, label, value, description, tone }: { icon?: typeof FileCheck2; label: string; value: number; description: string; tone?: "ok" | "danger" }) {
  return <Card><CardContent className="flex items-start justify-between gap-3 p-4"><div><p className="text-sm text-muted-foreground">{label}</p><p className={cn("mt-1 text-2xl font-bold tracking-tight", tone === "danger" && "text-destructive")}>{value}<span className="ml-1 text-sm font-medium text-muted-foreground">건</span></p><p className="mt-1 text-xs text-muted-foreground">{description}</p></div>{Icon ? <span className="rounded-lg bg-accent p-2 text-primary"><Icon className="size-5" aria-hidden="true" /></span> : null}</CardContent></Card>;
}

function EvidenceSelector({ active, item, onSelect }: { active: boolean; item: EvidenceControlMapItem; onSelect: () => void }) {
  const failedCount = item.relations.filter((relation) => relation.judgment === "failed").length;
  const allPassed = item.relations.length > 0 && item.relations.every((relation) => relation.judgment === "passed");
  return <Button aria-current={active ? "true" : undefined} className={cn("h-auto w-full justify-start px-3 py-3 text-left hover:bg-accent", active && "bg-accent ring-1 ring-primary/30")} onClick={onSelect} type="button" variant="ghost">
    <span className="min-w-0 flex-1"><span className="flex items-start justify-between gap-2"><span className="min-w-0"><span className="block truncate font-semibold text-foreground">{item.title}</span><span className="mt-1 block font-mono text-xs text-muted-foreground">{item.assetKey} · {item.ownerInstanceName}</span></span>{failedCount > 0 ? <Badge variant="destructive">실패 {failedCount}</Badge> : allPassed ? <Badge variant="secondary">통과</Badge> : <Badge variant="outline">결과 확인</Badge>}</span><span className="mt-2 flex items-center gap-1.5 text-xs text-muted-foreground"><GitFork className="size-3.5" aria-hidden="true" />연결 통제 {item.relations.length}건</span></span>
  </Button>;
}

function EvidenceImpactCard({ item }: { item: EvidenceControlMapItem }) {
  const failed = item.relations.filter((relation) => relation.judgment === "failed").length;
  const passed = item.relations.filter((relation) => relation.judgment === "passed").length;
  return <Card className="overflow-hidden"><CardHeader className="border-b bg-accent/40"><div className="flex flex-wrap items-start justify-between gap-4"><div className="min-w-0"><p className="font-mono text-xs text-muted-foreground">{item.assetKey}</p><CardTitle className="mt-1 text-2xl tracking-tight">{item.title}</CardTitle><CardDescription className="mt-2">{item.ownerInstanceName} 관리 · {sourceLabel(item.sourceType, item.connector)} · 연결 통제 {item.relations.length}건</CardDescription></div><Badge variant="outline">{classificationLabel[item.classification]}</Badge></div></CardHeader>
    <CardContent className="p-0"><CollectedEvidenceContent item={item} key={item.evidenceId} /><div className="grid border-b sm:grid-cols-3"><ImpactMetric label="연결 통제" value={item.relations.length} /><ImpactMetric label="통과" value={passed} tone="ok" /><ImpactMetric label="실패" value={failed} tone="danger" /></div><section aria-labelledby="linked-controls-title" className="p-4"><div className="mb-3 flex flex-wrap items-end justify-between gap-2"><div><h2 className="text-base font-semibold" id="linked-controls-title">이 증적을 사용하는 통제 항목</h2><p className="mt-1 text-sm text-muted-foreground">연결 방식과 최신 통제 시험 결과를 함께 확인합니다.</p></div></div><div className="overflow-x-auto rounded-lg border"><Table className="min-w-[42rem]"><TableHeader><TableRow className="hover:bg-transparent"><TableHead>통제 항목</TableHead><TableHead>조직 범위</TableHead><TableHead>연결 방식</TableHead><TableHead>최신 시험 결과</TableHead><TableHead>시험일</TableHead><TableHead className="w-14"><span className="sr-only">통제 상세</span></TableHead></TableRow></TableHeader><TableBody>{item.relations.map((relation) => <TableRow key={relation.instanceControlId}><TableCell><span className="block font-mono text-xs text-muted-foreground">{relation.controlKey}</span><span className="mt-0.5 block max-w-72 whitespace-normal font-medium">{relation.controlTitle}</span></TableCell><TableCell className="text-sm">{relation.instanceName}</TableCell><TableCell className="text-sm"><span className="block">{relation.linkMode === "rolling" ? "자동 추적 연결" : "버전 고정 연결"}</span><span className="mt-0.5 block text-xs text-muted-foreground">{formatDate(relation.linkedAt)} 연결</span></TableCell><TableCell><StatusBadge status={judgmentLabel[relation.judgment]} /></TableCell><TableCell className="text-sm text-muted-foreground">{relation.testedAt ? formatDate(relation.testedAt) : "—"}</TableCell><TableCell><a aria-label={`${relation.controlKey} 통제 항목 열기`} className="inline-flex size-8 items-center justify-center rounded-md text-muted-foreground hover:bg-accent hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring focus-visible:outline-offset-2" href={`/control-items/${relation.instanceControlId}?tab=evidence`}><ArrowRight className="size-4" aria-hidden="true" /></a></TableCell></TableRow>)}{item.relations.length === 0 ? <TableRow><TableCell className="py-10 text-center text-muted-foreground" colSpan={6}>현재 연결된 통제 항목이 없습니다.</TableCell></TableRow> : null}</TableBody></Table></div></section></CardContent>
  </Card>;
}

function CollectedEvidenceContent({ item }: { item: EvidenceControlMapItem }) {
  const [content, setContent] = useState<Record<string, CollectedControlContent | { error: string }>>({});
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    void Promise.all(item.relations.map(async (relation) => {
      try {
        return [relation.instanceControlId, await getCollectedControlContent(relation.instanceControlId, controller.signal)] as const;
      } catch {
        return [relation.instanceControlId, { error: "저장된 수집 결과를 불러오지 못했습니다." }] as const;
      }
    })).then((results) => {
      if (!controller.signal.aborted) {
        setContent(Object.fromEntries(results));
        setLoading(false);
      }
    });
    return () => controller.abort();
  }, [item.evidenceId, item.relations]);

  return <section aria-labelledby="collected-evidence-title" className="border-b p-4"><div><h2 className="text-base font-semibold" id="collected-evidence-title">연결 통제별 저장된 수집 관찰값</h2><p className="mt-1 text-sm text-muted-foreground">선택한 증적과 연결된 통제에서 가장 최근에 저장한 제공자 스냅샷입니다. 이 조회는 새 수집을 실행하지 않으며, 증적 버전과 같은 데이터라고 가정하지 않습니다.</p></div>{loading ? <p className="py-8 text-sm text-muted-foreground">저장된 수집 결과를 읽는 중입니다.</p> : <div className="mt-4 space-y-3">{item.relations.map((relation) => <CollectedControlRow content={content[relation.instanceControlId]} key={relation.instanceControlId} relation={relation} />)}</div>}</section>;
}

function CollectedControlRow({ relation, content }: { relation: EvidenceControlMapItem["relations"][number]; content: CollectedControlContent | { error: string } | undefined }) {
  const hasError = content && "error" in content;
  const observations = !hasError ? content?.observations ?? [] : [];
  const hasS3Observation = observations.some((observation) => observation.source === "AWS S3 API");
  return <article className="rounded-lg border bg-muted/20"><header className="flex flex-wrap items-center justify-between gap-2 border-b px-3 py-2.5"><div><p className="font-mono text-xs text-muted-foreground">{relation.controlKey}</p><h3 className="text-sm font-semibold">{relation.controlTitle}</h3></div><StatusBadge status={judgmentLabel[relation.judgment]} /></header><div className="divide-y">{hasError ? <p className="px-3 py-4 text-sm text-destructive">{content.error}</p> : observations.length ? observations.map((observation, index) => <article className="grid gap-3 px-3 py-3 md:grid-cols-[minmax(10rem,.8fr)_8rem_minmax(0,1.5fr)] md:items-center" key={`${observation.source}-${observation.target}-${index}`}><div className="min-w-0"><div className="flex flex-wrap items-center gap-1.5"><p className="font-medium">{observation.source}</p>{observation.simulated ? <Badge variant="outline">시뮬레이션</Badge> : null}{observation.simulated ? <SampleDataBadge /> : null}</div><p className="mt-1 truncate text-sm">대상: {observation.target}</p><p className="mt-1 truncate font-mono text-xs text-muted-foreground" title={observation.reference}>원본: {observation.reference}</p><p className="mt-1 text-xs text-muted-foreground">수집: {formatDateTime(observation.observed_at)} (KST)</p></div><StatusBadge status={judgmentLabel[observation.judgment]} /><p className="text-sm leading-6 text-muted-foreground">{observation.summary}</p></article>) : <p className="px-3 py-4 text-sm text-muted-foreground">{collectionStateMessage(content?.observationState)}</p>}{hasS3Observation ? <p className="border-t px-3 py-2 text-xs leading-5 text-muted-foreground">수집 범위: 이 결과는 버킷의 공개 접근 차단 4개 설정과 기본 암호화 구성만 확인합니다. 전체 S3 보안 상태를 의미하지 않습니다.</p> : null}</div></article>;
}

export function collectionStateMessage(state: CollectedControlContent["observationState"] | undefined): string {
  switch (state) {
    case "pending": return "수집 대기 중입니다. 아직 저장된 수집 관찰값이 없습니다.";
    case "unavailable": return "스냅샷 조회 불가 상태입니다. 수집 결과가 없음을 통과로 해석하지 않습니다.";
    case "not_applicable": return "이 통제는 자동 수집 대상이 아닙니다.";
    default: return "저장된 수집 관찰값이 아직 없습니다.";
  }
}

function ImpactMetric({ label, value, tone }: { label: string; value: number; tone?: "ok" | "danger" }) {
  return <div className="px-4 py-3"><p className="text-xs text-muted-foreground">{label}</p><p className={cn("mt-1 text-xl font-bold", tone === "danger" && "text-destructive", tone === "ok" && "text-primary")}>{value}<span className="ml-1 text-xs font-medium text-muted-foreground">건</span></p></div>;
}

function EmptyImpactCard() {
  return <Card><CardContent className="flex min-h-80 flex-col items-center justify-center p-8 text-center"><FileCheck2 className="size-8 text-muted-foreground" aria-hidden="true" /><h2 className="mt-3 text-base font-semibold">표시할 증적이 없습니다.</h2><p className="mt-1 max-w-sm text-sm text-muted-foreground">검색 또는 필터를 조정하면 증적의 연결 통제와 최신 시험 결과를 볼 수 있습니다.</p></CardContent></Card>;
}
