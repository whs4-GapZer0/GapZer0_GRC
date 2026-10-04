"use client";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight, BookOpenCheck, CheckCircle2, FileCheck2, ListTodo } from "lucide-react";
import { FormField } from "@/components/form-field";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { useLocalWorkflow } from "@/hooks/use-local-workflow";
import { allInstances } from "@/lib/api-instance-service";
import type { Instance } from "@/lib/api-types";
import { loadDashboard } from "@/lib/dashboard-service";
import { buildDashboard, daysAway, filterTasks, seoulDay, type DashboardSource, type DashboardTask, type TaskFilter } from "@/lib/dashboard-model";
import { frameworkCatalog, frameworkStats } from "@/lib/framework-catalog";
import { matchesMapping } from "@/lib/catalog-mapping";
import { AiAssistantSheet } from "@/components/ai-assistant-sheet";

const selectionKey = "gapzero.dashboard.instance.v1";
const percent = (count: number, total: number) => total ? `${Math.round(count / total * 100)}%` : "—";
const stamp = (value: string) => new Intl.DateTimeFormat("ko-KR", { dateStyle: "short", timeStyle: "short", timeZone: "Asia/Seoul" }).format(new Date(value));
const panel = "gap-4 p-5 sm:p-6 min-w-0";

function TaskStatus({ task, today }: { task: DashboardTask; today: string }) {
  const days = task.due ? daysAway(task.due, today) : null;
  return <span className={days !== null && days < 0 ? "text-judgment-fail-foreground" : days !== null && days <= 7 ? "text-judgment-pending-foreground" : "text-muted-foreground"}>
    {task.status}{days !== null && days < 0 ? " · 기한 초과" : days === 0 ? " · 오늘 기한" : ""}
  </span>;
}

function CatalogSummary() {
  return <Card className={panel}>
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><p className="eyebrow">FRAMEWORK CATALOG</p><h2 className="mt-1 text-lg font-semibold">프레임워크 구성·매핑</h2></div>
      <Badge variant="secondary">v0.1 · 카탈로그 기준</Badge>
    </div>
    <p className="text-sm text-muted-foreground">GapZer0 Framework · {frameworkStats.total}개 통제 · {frameworkStats.domains.length}개 도메인. 선택한 인스턴스의 운영 실적과 별개입니다.</p>
    <div className="grid gap-3 sm:grid-cols-3">
      {(["Common", "Enhancement", "Local"] as const).map(label => <Link key={label} href={`/controls?class=${label}`} className="dashboard-summary-link">
        <span>{label}</span><strong>{frameworkStats.classes[label]}<span className="ml-1 text-sm font-normal">개</span></strong><span className="text-xs text-muted-foreground">통제 목록 보기 →</span>
      </Link>)}
    </div>
    <div className="grid gap-3 sm:grid-cols-3">
      {([{ key: "isms", label: "ISMS-P 연결" }, { key: "csf", label: "NIST CSF 연결" }, { key: "both", label: "양쪽 모두 연결" }] as const).map(item => <Link key={item.key} className="dashboard-summary-link" href={`/controls?mapping=${item.key}`}>
        <span>{item.label}</span><strong>{frameworkCatalog.filter(control => matchesMapping(control, item.key)).length}<span className="ml-1 text-sm font-normal">개 통제</span></strong><span className="text-xs text-muted-foreground">매핑된 통제 탐색 →</span>
      </Link>)}
    </div>
    <p className="text-xs leading-5 text-muted-foreground">요구사항 연결이 있는 통제를 각각 1개로 집계합니다. 양쪽 연결은 두 기준에 중복 포함되므로 합산하지 않습니다. 매핑은 요구사항 충족 판정이 아닙니다.</p>
    <Button asChild variant="outline" className="self-start"><Link href="/controls">전체 카탈로그 <ArrowUpRight aria-hidden="true" /></Link></Button>
  </Card>;
}

function InstanceDashboard({ instance }: { instance: Instance }) {
  const workflow = useLocalWorkflow();
  const [source, setSource] = useState<DashboardSource | null>(null);
  const [error, setError] = useState("");
  const [today, setToday] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [filter, setFilter] = useState<TaskFilter>("all");
  const [kind, setKind] = useState("all");
  const [coverageOpen, setCoverageOpen] = useState(false);
  useEffect(() => {
    let current = true;
    loadDashboard(instance.id).then(data => { if (current) { setSource(data); setToday(seoulDay(new Date().toISOString())); setError(""); } }).catch(cause => { if (current) setError(cause instanceof Error ? cause.message : "운영 현황을 불러오지 못했습니다."); });
    const updateDay = () => setToday(seoulDay(new Date().toISOString()));
    const timer = window.setInterval(updateDay, 60000);
    return () => { current = false; window.clearInterval(timer); };
  }, [instance.id, attempt]);
  if (error) return <Card className={panel}><p role="alert">{error}</p><Button onClick={() => { setError(""); setSource(null); setAttempt(value => value + 1); }} className="self-start">다시 불러오기</Button></Card>;
  if (!source || !workflow.ready || !today) return <Card className={panel}><p role="status">선택한 인스턴스의 운영 현황을 불러오는 중입니다.</p></Card>;
  const model = buildDashboard(source, workflow.error ? [] : workflow.records, today);
  const tasks = filterTasks(model.tasks, filter, today).filter(task => kind === "all" || task.kind === kind);
  const registerPath = `/instances/${instance.id}`;
  const metrics = [
    { title: "적용 통제", value: `${model.total}개`, detail: "조회된 통제 상세 목록 기준", icon: BookOpenCheck, href: `${registerPath}#control-table-title` },
    { title: "시험 통과율", value: percent(model.passed, model.total), detail: `${model.passed} / ${model.total}개 통제 · 최신 시험 결과`, icon: CheckCircle2, href: `${registerPath}?judgment=passed#control-table-title` },
    { title: "유효 증적 확보율", value: percent(model.covered, model.total), detail: `${model.covered} / ${model.total}개 통제 · 사용 가능 증적 연결`, icon: FileCheck2, href: "#dashboard-coverage" },
    { title: "미완료 개선과제", value: workflow.error ? "—" : `${model.openIssues}건`, detail: "이 브라우저에 등록된 과제 · 승인된 예외 포함", icon: ListTodo, href: `/improvements?instance=${instance.id}&filter=open` },
  ];
  return <>
    <section aria-labelledby="dashboard-metrics-title" className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2"><h2 id="dashboard-metrics-title" className="text-lg font-semibold">{instance.name} 운영 요약</h2><Link className="text-sm underline" href={registerPath}>인스턴스 상세 →</Link></div>
      <p className="text-xs leading-5 text-muted-foreground">통제 기준: {stamp(source.asOf)} · 증적 기준: {stamp(source.evidenceAsOf)} (서울). 기한 분류: {today}. 운영 통계는 데모 상세 목록 기준이며, 개선과제는 브라우저 저장 데이터입니다.</p>
      {workflow.error && <p role="alert" className="rounded-lg border border-judgment-pending-border bg-judgment-pending-background p-3 text-sm">{workflow.error} 개선과제 집계 및 작업 목록은 불완전합니다.</p>}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{metrics.map(metric => <Link href={metric.href} key={metric.title} className="dashboard-summary-link" onClick={metric.title === "유효 증적 확보율" ? () => setCoverageOpen(true) : undefined}>
        <span className="flex items-center gap-2"><metric.icon className="size-4 text-primary" aria-hidden="true" />{metric.title}</span><strong>{metric.value}</strong><span className="text-xs leading-5 text-muted-foreground">{metric.detail}</span>
      </Link>)}</div>
      <p className="text-xs text-muted-foreground">시험 통과율은 법적 준수 판정이 아닙니다. 증적 확보율은 검토 승인·보관·유효기간을 만족하는 연결 버전 기준입니다.</p>
      {!model.total && <p className="rounded-lg border p-4 text-sm">적용된 통제가 없습니다. 통제를 등록한 뒤 운영 현황을 확인하세요.</p>}
    </section>
    <div className="grid items-stretch gap-5 xl:grid-cols-2">
      <Card className={panel}>
        <div><p className="eyebrow">NEEDS ATTENTION</p><h2 className="mt-1 text-lg font-semibold">우선 확인 항목</h2></div>
        <p className="text-sm text-muted-foreground">기한 초과 → 7일 이내 → 실패 검토 → 그 외 순서. 전체 {model.tasks.length}건 중 최대 5건을 표시합니다.</p>
        <ul className="min-w-0 flex-1 divide-y">{model.tasks.slice(0, 5).map(task => <li key={task.id}><a href={task.href} className="block space-y-1 rounded-md py-3 focus-visible:outline-ring hover:text-primary"><span className="text-xs text-muted-foreground">{task.kind} · {task.owner}</span><strong className="block text-sm wrap-anywhere">{task.title}</strong><span className="block text-xs"><TaskStatus task={task} today={today} /> · {task.due ?? "기한 미지정"}</span></a></li>)}</ul>
        {!model.tasks.length && <p className="text-sm text-muted-foreground">현재 확인할 작업이 없습니다.</p>}
        <p className="text-xs text-muted-foreground">실패 결과 검토와 등록된 개선과제는 별도 작업입니다. 실패로 개선과제가 자동 생성되지는 않습니다.</p>
        <Button asChild variant="outline" className="mt-auto self-start"><a href="#dashboard-tasks" onClick={() => { setFilter("all"); setKind("all"); }}>전체 작업 보기</a></Button>
      </Card>
      <Card className={panel}>
        <div><p className="eyebrow">DOMAIN STATUS</p><h2 className="mt-1 text-lg font-semibold">도메인별 운영 현황</h2></div>
        <p className="text-sm text-muted-foreground">적용 통제가 있는 {model.domains.length}개 도메인 / 카탈로그 {frameworkStats.domains.length}개. 막대는 최신 시험 통과 비율입니다.</p>
        <ul className="space-y-4">{model.domains.map(domain => <li key={domain.name}>
          <Link className="flex items-start justify-between gap-3 text-sm font-medium hover:underline" href={`${registerPath}?domain=${encodeURIComponent(domain.name)}#control-table-title`}><span className="min-w-0 wrap-anywhere">{domain.name}</span><span className="shrink-0">{domain.total}개 · {percent(domain.passed, domain.total)}</span></Link>
          <Progress className="my-2 h-2" value={domain.passed / domain.total * 100} aria-label={`${domain.name} 시험 통과율`} />
          <p className="text-xs text-muted-foreground">통과 {domain.passed} · 실패 {domain.failed} · 미시험 {domain.untested} · 보류/불가 {domain.pending}</p>
        </li>)}</ul>
        {!model.domains.length && <p className="text-sm text-muted-foreground">표시할 도메인이 없습니다.</p>}
      </Card>
    </div>
    <Card className={`${panel} scroll-mt-20`} id="dashboard-tasks">
      <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="eyebrow">WORK QUEUE</p><h2 className="mt-1 text-lg font-semibold">작업 목록 · {tasks.length} / {model.tasks.length}건</h2></div>
        <div className="grid w-full gap-2 sm:w-auto sm:grid-cols-2"><FormField label="기한" labelClassName="text-xs"><NativeSelect aria-label="작업 기한 필터" value={filter} onChange={event => setFilter(event.target.value as TaskFilter)}><NativeSelectOption value="all">전체</NativeSelectOption><NativeSelectOption value="overdue">기한 초과</NativeSelectOption><NativeSelectOption value="week">7일 이내 (오늘 포함)</NativeSelectOption></NativeSelect></FormField>
        <FormField label="유형" labelClassName="text-xs"><NativeSelect aria-label="작업 유형 필터" value={kind} onChange={event => setKind(event.target.value)}><NativeSelectOption value="all">전체 유형</NativeSelectOption>{[...new Set(model.tasks.map(task => task.kind))].map(value => <NativeSelectOption key={value}>{value}</NativeSelectOption>)}</NativeSelect></FormField></div>
      </div>
      <div className="overflow-x-auto rounded-lg border"><Table className="table-auto w-full min-w-[620px] text-left text-sm"><TableHeader className="bg-muted/50"><TableRow>{["작업 / 대상", "담당자", "기한", "상태"].map(title => <TableHead className="p-3 font-medium" key={title}>{title}</TableHead>)}</TableRow></TableHeader><TableBody>{tasks.map(task => <TableRow className="border-t" key={task.id}><TableCell className="max-w-80 p-3"><span className="block text-xs text-muted-foreground">{task.kind}</span><a className="font-medium underline underline-offset-4 wrap-anywhere" href={task.href}>{task.title}</a></TableCell><TableCell className="p-3">{task.owner}</TableCell><TableCell className="whitespace-nowrap p-3">{task.due ?? "미지정"}</TableCell><TableCell className="p-3"><TaskStatus task={task} today={today} /></TableCell></TableRow>)}</TableBody></Table></div>
      {!tasks.length && <p role="status" className="py-4 text-center text-sm text-muted-foreground">조건에 해당하는 작업이 없습니다.</p>}
      <details id="dashboard-coverage" className="scroll-mt-20 text-sm" open={coverageOpen} onToggle={event => setCoverageOpen(event.currentTarget.open)}><summary className="cursor-pointer">유효 증적 확보 상세 · {model.covered} / {model.total}개 통제</summary><ul className="mt-3 grid max-h-64 gap-2 overflow-y-auto sm:grid-cols-2">{source.rows.map(row => <li key={row.instance_control_id}><span className="mr-2 text-xs text-muted-foreground">{model.coveredIds.has(row.instance_control_id) ? "확보" : "미확보"}</span><Link className="underline" href={`/control-items/${row.instance_control_id}`}>{row.common_control.control_key} · {row.common_control.title}</Link></li>)}</ul><p className="mt-2 text-xs text-muted-foreground">통제 상세의 증적 탭에서 연결 버전과 검토 상태를 확인하세요.</p></details>
    </Card>
  </>;
}

export function OperationsDashboard() {
  const [instances, setInstances] = useState<Instance[] | null>(null);
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let current = true;
    allInstances().then(data => {
      const page = { data, page: { next_cursor: null } };
      if (!current) return;
      if (page.page.next_cursor) throw new Error("인스턴스 목록을 모두 불러오지 못했습니다.");
      setInstances(page.data); setError("");
      try { const saved = localStorage.getItem(selectionKey); if (saved && page.data.some(instance => instance.id === saved)) setSelected(saved); }
      catch { setNotice("브라우저 저장소를 사용할 수 없어 선택한 인스턴스를 기억하지 못합니다."); }
    }).catch(() => { if (current) setError("인스턴스 목록을 불러오지 못했습니다."); });
    return () => { current = false; };
  }, [attempt]);
  const instance = instances?.find(item => item.id === selected);
  function selectInstance(value: string) {
    setSelected(value);
    try { localStorage.setItem(selectionKey, value); } catch { setNotice("선택은 적용했지만 브라우저에 저장하지 못했습니다."); }
  }
  return <div className="space-y-6">
    <section className="space-y-4" aria-labelledby="dashboard-title">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div><p className="eyebrow">GRC OPERATIONS</p><h1 id="dashboard-title" className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">운영 개요</h1><p className="mt-2 text-sm text-muted-foreground">인스턴스의 운영 상태를 확인하고, 필요한 조치로 이어가세요.</p></div>
        <AiAssistantSheet instance={instance} />
      </div>
      <div className="flex flex-wrap items-end justify-between gap-4 rounded-xl border bg-card p-4">
        <FormField label="조회 인스턴스" className="w-full max-w-md"><NativeSelect aria-label="조회 인스턴스" value={selected} disabled={!instances} onChange={event => selectInstance(event.target.value)}><NativeSelectOption value="">인스턴스를 선택하세요</NativeSelectOption>{instances?.map(item => <NativeSelectOption key={item.id} value={item.id}>{item.name}</NativeSelectOption>)}</NativeSelect></FormField>
      </div>
      <p className="text-xs text-muted-foreground">조회할 인스턴스를 선택하세요. 마지막으로 선택한 인스턴스를 이 브라우저에 기억합니다.</p>
      {notice && <p role="status" className="text-sm text-judgment-pending-foreground">{notice}</p>}
    </section>
    {error ? <Card className={panel}><p role="alert">{error}</p><Button className="self-start" onClick={() => { setError(""); setAttempt(value => value + 1); }}>다시 불러오기</Button></Card>
      : !instances ? <p role="status">인스턴스 목록을 불러오는 중입니다.</p>
      : instance ? <InstanceDashboard key={instance.id} instance={instance} />
      : <Card className={panel}><h2 className="font-semibold">{instances.length ? "조회할 인스턴스를 선택하세요" : "등록된 인스턴스가 없습니다"}</h2><p className="text-sm text-muted-foreground">선택한 인스턴스의 운영 요약, 우선 확인 항목, 도메인 현황과 작업 목록이 표시됩니다.</p><Link className="text-sm underline" href="/instances">인스턴스 목록 보기 →</Link></Card>}
    <CatalogSummary />
  </div>;
}
