"use client";

import { useLayoutEffect, useState, type CSSProperties } from "react";
import { useParams } from "next/navigation";
import { AlertTriangle, ArrowLeft, ArrowRight, Bot, CheckCircle2, ClipboardCheck, FilePlus2, FileUp, FlaskConical, Send, ShieldAlert, Upload } from "lucide-react";

import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { findCommonControl, findInstance } from "@/lib/grc-mock-data";

const evidenceRecords = [
  { id: "EVD-2401", title: "정보보호 전략·정책", file: "security-strategy-policy-v3.pdf", uploader: "김대리", submittedAt: "2026-09-18", review: "확인 완료", result: "통과", retest: "—", rationale: "승인본과 최신 개정 이력이 확인되었습니다." },
  { id: "EVD-2402", title: "경영진 보고·승인 기록", file: "security-committee-minutes-q3.pdf", uploader: "박과장", submittedAt: "2026-09-17", review: "확인 완료", result: "통과", retest: "—", rationale: "보고·승인 주체와 의사결정 기록이 일치합니다." },
  { id: "EVD-2403", title: "KPI/KRI 및 개선계획", file: "risk-kpi-kri-improvement-plan.xlsx", uploader: "김대리", submittedAt: "2026-09-12", review: "확인 대기", result: "개선 필요", retest: "2026-09-26", rationale: "KRI 임계치 변경 승인 근거가 첨부되지 않았습니다." },
];

type TaskKey = "evidence" | "test" | "issue" | "history";
type TaskTone = "evidence" | "test" | "issue" | "history";

type TaskCard = {
  key: TaskKey;
  tone: TaskTone;
  title: string;
  count: number;
  badge: string;
  detail: string;
  compactSummary: string;
};

const taskCards: TaskCard[] = [
  { key: "evidence", tone: "evidence", title: "증적", count: 3, badge: "동기화 권고", detail: "마지막 업로드 2026-09-18", compactSummary: "증적 3건 · 5일 경과되어 동기화 또는 재업로드가 필요합니다." },
  { key: "test", tone: "test", title: "검증", count: 3, badge: "보완 요청", detail: "EVD-2403 보완 필요 · 다음 2026-09-26", compactSummary: "실패 증적 1건 · 재시험 전 보완이 필요합니다." },
  { key: "issue", tone: "issue", title: "개선", count: 1, badge: "개선 우선", detail: "WRN-3103 · 개선 요청 우선", compactSummary: "경고 1건 · 개선 요청 또는 예외 검토가 필요합니다." },
  { key: "history", tone: "history", title: "이력", count: 4, badge: "기록됨", detail: "2026-09-18 증적 검토 승인", compactSummary: "변경 4건 · 최근 증적 교체와 시험 판정이 연결되었습니다." },
];

function TaskSummaryCard({ card, side }: { card: TaskCard; side: "left" | "right" }) {
  return <Card className="task-summary-card gap-0 py-0" data-side={side} data-task-summary={card.key} data-tone={card.tone}>
    <CardContent className="p-3">
      <h3 className="text-sm font-semibold">{card.title}</h3>
      <p className="mt-1.5 text-xs leading-5 text-muted-foreground"><Bot className="task-tone-icon mr-1 inline size-3.5" aria-hidden="true" /><span className="font-semibold text-foreground">AI Copilot</span> · {card.compactSummary}</p>
    </CardContent>
  </Card>;
}

type TaskConnector = { key: TaskKey; path: string; x: number; y: number };
type TaskConnectorLayout = { connectors: TaskConnector[]; height: number; width: number };

const connectorAngles: Record<TaskKey, number> = {
  evidence: 52,
  test: 142,
  issue: 222,
  history: 314,
};

function TaskConnectorLayer({ mapElement }: { mapElement: HTMLDivElement | null }) {
  const [layout, setLayout] = useState<TaskConnectorLayout>({ connectors: [], height: 1, width: 1 });

  useLayoutEffect(() => {
    if (!mapElement) return;

    const updateConnectors = () => {
      const mapRect = mapElement.getBoundingClientRect();
      const donut = mapElement.querySelector<HTMLElement>(".task-overview-donut");
      if (!donut || !mapRect.width || !mapRect.height) return;

      const donutRect = donut.getBoundingClientRect();
      const centerX = donutRect.left - mapRect.left + donutRect.width / 2;
      const centerY = donutRect.top - mapRect.top + donutRect.height / 2;
      const radius = donutRect.width / 2;
      const nextConnectors = Array.from(mapElement.querySelectorAll<HTMLElement>("[data-task-summary]")).flatMap((summary) => {
        const key = summary.dataset.taskSummary as TaskKey | undefined;
        const side = summary.dataset.side;
        if (!key || (side !== "left" && side !== "right")) return [];

        const summaryRect = summary.getBoundingClientRect();
        const angle = (connectorAngles[key] * Math.PI) / 180;
        const x = centerX + Math.sin(angle) * (radius + 4);
        const y = centerY - Math.cos(angle) * (radius + 4);
        const targetX = side === "left" ? summaryRect.right - mapRect.left : summaryRect.left - mapRect.left;
        const targetY = summaryRect.top - mapRect.top + summaryRect.height / 2;
        const bendX = side === "left" ? Math.min(x - 28, targetX + 28) : Math.max(x + 28, targetX - 28);
        return [{ key, x, y, path: `M ${x} ${y} H ${bendX} V ${targetY} H ${targetX}` }];
      });
      setLayout({ connectors: nextConnectors, height: mapRect.height, width: mapRect.width });
    };

    const observer = new ResizeObserver(updateConnectors);
    observer.observe(mapElement);
    mapElement.querySelectorAll<HTMLElement>(".task-overview-donut, [data-task-summary]").forEach((element) => observer.observe(element));
    const frame = requestAnimationFrame(updateConnectors);
    return () => { cancelAnimationFrame(frame); observer.disconnect(); };
  }, [mapElement]);

  return <svg aria-hidden="true" className="task-connector-layer hidden xl:block" height="100%" preserveAspectRatio="none" viewBox={`0 0 ${layout.width} ${layout.height}`} width="100%">
    {layout.connectors.map((connector) => <g data-tone={connector.key} key={connector.key}><path className="task-connector-path" d={connector.path} /><circle className="task-connector-dot" cx={connector.x} cy={connector.y} r="5" /></g>)}
  </svg>;
}

function TaskOverview({ controlId, onTabChange }: { controlId: string; onTabChange: (tab: TaskKey) => void }) {
  const visualTotal = taskCards.reduce((sum, card) => sum + Math.max(card.count, 1), 0);
  const [evidence, test, issue, history] = taskCards.map((card) => (Math.max(card.count, 1) / visualTotal) * 100);
  const donutStyle = {
    "--task-evidence-end": `${evidence.toFixed(2)}%`,
    "--task-test-end": `${(evidence + test).toFixed(2)}%`,
    "--task-issue-end": `${(evidence + test + issue).toFixed(2)}%`,
    "--task-history-end": `${(evidence + test + issue + history).toFixed(2)}%`,
  } as CSSProperties & Record<string, string>;
  const displayCode = controlId.replace(/^GZ-/, "");
  const leftSummaries = [taskCards.find((card) => card.key === "history")!, taskCards.find((card) => card.key === "issue")!];
  const rightSummaries = taskCards.filter((card) => card.key === "evidence" || card.key === "test");
  const [mapElement, setMapElement] = useState<HTMLDivElement | null>(null);

  return <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_auto] xl:items-start">
    <section aria-label="운영 작업 현황 도넛" className="min-w-0 pt-1">
      <h2 className="mb-5 text-center text-base font-semibold tracking-[-0.015em]">Task overview</h2>
      <div className="task-overview-map grid items-center gap-4 xl:grid-cols-[minmax(8rem,1fr)_auto_minmax(8rem,1fr)] xl:gap-12" ref={setMapElement}>
        <TaskConnectorLayer mapElement={mapElement} />
        <div className="order-2 grid gap-4 xl:order-1 xl:h-60 xl:content-between">
          {leftSummaries.map((card) => <TaskSummaryCard card={card} key={card.key} side="left" />)}
        </div>
        <div className="task-overview-donut order-1 mx-auto grid size-56 shrink-0 place-items-center rounded-full p-6 shadow-sm xl:order-2" style={donutStyle}>
          <div className="grid size-full place-items-center rounded-full bg-background text-center">
            <div><p className="font-mono text-2xl font-semibold tracking-tight">{displayCode}</p><p className="mt-1 text-xs font-medium tracking-[0.12em] text-muted-foreground uppercase">통제 인스턴스</p></div>
          </div>
        </div>
        <div className="order-3 grid gap-4 xl:h-60 xl:content-between">
          {rightSummaries.map((card) => <TaskSummaryCard card={card} key={card.key} side="right" />)}
        </div>
      </div>
    </section>
    <aside aria-label="운영 작업" className="xl:w-80">
      <Card className="gap-0 py-0">
        <CardHeader className="px-3 pt-3 pb-2"><CardTitle className="text-sm">운영 작업</CardTitle><CardDescription className="text-xs">항목을 선택해 상세 작업으로 이동합니다.</CardDescription></CardHeader>
        <CardContent className="grid gap-1 px-2 pb-2">
          {taskCards.map((card) => {
        const badgeVariant = card.key === "evidence" ? "secondary" : card.key === "issue" ? "destructive" : "outline";
            return <button aria-label={`${card.title} 작업 열기`} className="group grid w-full grid-cols-[minmax(0,1fr)_auto] items-start gap-3 rounded-lg px-3 py-2.5 text-left outline-none transition-colors hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2" key={card.key} onClick={() => onTabChange(card.key)} type="button">
              <span className="min-w-0"><span className="block text-sm font-semibold">{card.title}</span><span className="mt-0.5 block text-xs leading-5 text-muted-foreground">{card.detail}</span></span>
              <span className="flex items-center gap-1.5"><Badge variant={badgeVariant}>{card.badge}</Badge><ArrowRight className="size-4 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-focus-visible:translate-x-0.5" aria-hidden="true" /></span>
            </button>;
          })}
        </CardContent>
      </Card>
    </aside>
  </div>;
}

export function ControlInstanceDetailPage() {
  const routeParams = useParams<{ instanceId?: string; controlId?: string }>();
  const instance = findInstance(routeParams?.instanceId ?? "customer-service-a");
  const control = findCommonControl(routeParams?.controlId ?? "GZ-GOV-001");
  const [activeTab, setActiveTab] = useState("overview");
  const [requestOpen, setRequestOpen] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [notice, setNotice] = useState("");
  const submitNotice = (message: string) => setNotice(message);

  return <div className="space-y-5">
    <section className="operation-detail-header rounded-xl border bg-card shadow-xs">
      <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0"><p className="eyebrow">통제 인스턴스 상세</p><h1 className="operation-detail-title">{control.id} · {control.title}</h1><p className="operation-detail-description">{control.statement}</p></div>
        <div className="flex shrink-0 flex-wrap items-center gap-2"><Badge className="max-w-full whitespace-normal text-left" variant="secondary">{instance.id} · {instance.name}</Badge><Button asChild variant="outline"><a href={`/instances/${instance.slug}`}><ArrowLeft aria-hidden="true" /> 인스턴스 관리</a></Button></div>
      </div>
    </section>

    {notice ? <div className="operation-notice flex items-center gap-2 rounded-lg border px-4 py-3 text-sm" role="status"><CheckCircle2 className="size-4 text-primary" aria-hidden="true" />{notice}</div> : null}

    <Tabs className="gap-5" onValueChange={setActiveTab} value={activeTab}>
      <TabsList aria-label="통제 인스턴스 운영 탭" variant="line" className="w-full justify-start gap-1 overflow-x-auto rounded-none border-b border-border px-1 scrollbar-none">
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="overview">개요</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="evidence">증적</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="test">검증·재시험</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="issue">개선·예외</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="history">이력</TabsTrigger>
      </TabsList>

      <TabsContent className="mt-0" value="overview"><TaskOverview controlId={control.id} onTabChange={setActiveTab} /></TabsContent>

      <TabsContent className="mt-0" value="evidence"><div className="grid gap-5 xl:grid-cols-[minmax(0,1.35fr)_minmax(19rem,.65fr)]">
        <Card><CardHeader className="gap-3 border-b"><div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"><div><CardTitle>증적·검토</CardTitle><CardDescription className="mt-1">제출자, 파일, 검토 상태를 이 통제 인스턴스 기준으로 관리합니다.</CardDescription></div><div className="flex gap-2"><Button onClick={() => setRequestOpen(true)} size="sm" variant="outline"><Send aria-hidden="true" /> 증적 요청</Button><Button onClick={() => setUploadOpen(true)} size="sm"><FileUp aria-hidden="true" /> 증적 업로드</Button></div></div></CardHeader><CardContent className="divide-y p-0">
          {evidenceRecords.map((record) => <article className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between" key={record.id}><div className="min-w-0"><p className="font-medium">{record.title}</p><p className="mt-1 truncate font-mono text-xs text-muted-foreground">{record.file}</p><p className="mt-2 text-sm text-muted-foreground">{record.id} · 제출자 {record.uploader} · {record.submittedAt}</p></div><div className="flex shrink-0 items-center gap-2"><StatusBadge status={record.review} /><Button onClick={() => submitNotice(`${record.id}의 검증 요청을 담당 검토자에게 보냈습니다.`)} size="sm" variant="outline"><ClipboardCheck aria-hidden="true" /> 검증 요청</Button></div></article>)}
        </CardContent></Card>
        <Card><CardHeader><CardTitle>증적 변경 이력</CardTitle><CardDescription>추가·교체·검토 요청 순서를 커밋 단위로 보존합니다.</CardDescription></CardHeader><CardContent className="space-y-3">{evidenceRecords.map((record, index) => <article className="rounded-lg border p-3" key={record.id}><div className="flex items-center gap-2"><code className="rounded bg-muted px-1.5 py-0.5 text-xs">{["f3ad91b", "b92dc47", "7ea40f2"][index]}</code><strong className="text-sm">{["증적 추가 및 제출", "증적 교체 후 검증 대기", "검토 기록 추가"][index]}</strong></div><p className="mt-2 text-sm text-muted-foreground">{record.file}</p><p className="mt-2 text-xs text-muted-foreground">{record.submittedAt} · {record.uploader} · {record.id}</p></article>)}</CardContent></Card>
      </div></TabsContent>

      <TabsContent className="mt-0" value="test"><div className="grid gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(19rem,.85fr)]">
        <Card><CardHeader className="border-b"><div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"><div><CardTitle>검증 정의</CardTitle><CardDescription className="mt-1">이 통제에서 무엇을 어떤 기준으로 시험하는지 정의합니다.</CardDescription></div><Button onClick={() => submitNotice("시험 결과 기록 초안을 열었습니다.")}><FlaskConical aria-hidden="true" /> 시험 결과 기록</Button></div></CardHeader><CardContent><p className="text-sm leading-7 text-muted-foreground">제출된 증적의 적용 범위와 최신성, 승인자 권한, 위험·개선조치 연결을 검토합니다. 판정 기준을 충족하지 못한 증적은 재시험 대상으로 유지합니다.</p><div className="mt-5 grid gap-3 sm:grid-cols-3"><div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">시험 방법</p><p className="mt-1 font-medium">문서 검토 + 표본 대조</p></div><div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">표본</p><p className="mt-1 font-medium">제출 증적 3건 전체</p></div><div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">통과 기준</p><p className="mt-1 font-medium">최신성·승인·조치연결</p></div></div></CardContent></Card>
        <Card><CardHeader><div className="flex items-center justify-between gap-2"><div><CardTitle>검증 사이클</CardTitle><CardDescription className="mt-1">현재 상태와 다음 시험 일정을 확인합니다.</CardDescription></div><StatusBadge status="개선 필요" /></div></CardHeader><CardContent><div className="test-cycle-donut mx-auto grid size-40 place-items-center rounded-full p-5"><div className="grid size-full place-items-center rounded-full bg-card text-center"><strong>2 / 3</strong><span className="text-xs text-muted-foreground">통과 증적</span></div></div><div className="mt-5 space-y-2 text-sm"><div className="flex justify-between gap-3"><span className="text-muted-foreground">현재 상황</span><strong>실패 증적 1건 조치 필요</strong></div><div className="flex justify-between gap-3"><span className="text-muted-foreground">최근 시험</span><strong>2026-09-18</strong></div><div className="flex justify-between gap-3"><span className="text-muted-foreground">다음 시험 예정</span><strong>2026-09-26</strong></div></div></CardContent></Card>
        <Card className="xl:col-span-2"><CardHeader className="border-b"><CardTitle>증적별 시험 결과</CardTitle><CardDescription>실패 증적은 재시험으로 이어지고, 제출·검토 상태와 분리해 판정합니다.</CardDescription></CardHeader><CardContent className="divide-y p-0">{evidenceRecords.map((record) => <article className="grid gap-3 p-4 md:grid-cols-[minmax(0,1.1fr)_7rem_7rem_8rem_minmax(0,1fr)] md:items-center" key={record.id}><div><p className="font-medium">{record.title}</p><p className="mt-1 text-xs text-muted-foreground">{record.id} · 제출자 {record.uploader}</p></div><p className="text-sm">2026-09-18</p><StatusBadge status={record.result} /><p className="text-sm">{record.retest}</p><p className="text-sm leading-6 text-muted-foreground">{record.rationale}</p></article>)}</CardContent></Card>
      </div></TabsContent>

      <TabsContent className="mt-0" value="issue"><Card><CardHeader className="border-b"><div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"><div><CardTitle>검증 경고</CardTitle><CardDescription className="mt-1">실패한 증적 검증을 개선과제 또는 예외로 처리합니다. Fail이 개선과제를 자동 생성하지는 않습니다.</CardDescription></div><Badge className="w-fit" variant="destructive">검증 실패 1건</Badge></div></CardHeader><CardContent className="p-4"><article className="remediation-warning flex flex-col gap-4 rounded-xl border p-4 lg:flex-row lg:items-center lg:justify-between"><div className="flex gap-3"><span className="remediation-warning-icon grid size-10 shrink-0 place-items-center rounded-full"><AlertTriangle className="size-5" aria-hidden="true" /></span><div><p className="font-semibold">KRI 임계치 변경 승인 근거 누락</p><p className="mt-1 text-sm leading-6 text-muted-foreground">EVD-2403에 변경 승인자와 적용일이 확인되지 않았습니다. 위험 수준과 보상통제 존재 여부를 검토해 처리 방식을 선택하세요.</p><p className="mt-2 text-xs text-muted-foreground">발견 2026-09-18 · 제출자 김대리 · 재시험 2026-09-26</p></div></div><div className="flex shrink-0 flex-wrap gap-2"><Button onClick={() => submitNotice("예외 검토 초안을 등록했습니다.")} variant="outline"><ShieldAlert aria-hidden="true" /> 예외 처리</Button><Button onClick={() => submitNotice("김대리에게 개선과제를 등록했습니다.")}><FilePlus2 aria-hidden="true" /> 개선과제 등록</Button></div></article></CardContent></Card></TabsContent>

      <TabsContent className="mt-0" value="history"><Card><CardHeader className="border-b"><div className="flex items-start justify-between gap-3"><div><CardTitle>운영 변경 이력</CardTitle><CardDescription className="mt-1">증적·검증·적용성·기준선 연결을 감사 가능한 커밋형 이력으로 확인합니다.</CardDescription></div><Badge variant="secondary">4개 기록</Badge></div></CardHeader><CardContent className="p-6"><div className="ml-1 border-l-2 border-primary/25 pl-5">{[
        ["7ea40f2", "검증 판정 변경", "EVD-2403을 개선 필요로 판정하고 재시험 일정을 등록했습니다.", "2026-09-18 · 육은서"],
        ["b92dc47", "증적 추가 및 제출", "risk-kpi-kri-improvement-plan.xlsx를 김대리가 제출했습니다.", "2026-09-12 · 김대리"],
        ["f3ad91b", "통제 적용성 재확인", "본사 보안 플랫폼 범위에서 적용 상태와 담당자를 확인했습니다.", "2026-09-12 · 육은서"],
        ["c019ab4", "Framework v0.1 기준선 연결", "GZ-GOV-001의 ISMS-P 및 CSF 매핑 기준선을 연결했습니다.", "2026-09-01 · 시스템"],
      ].map(([hash, title, copy, meta], index) => <article className={index === 0 ? "relative" : "relative mt-5"} key={hash}><span className="absolute -left-[1.56rem] top-1.5 size-2.5 rounded-full bg-primary ring-4 ring-card" /><div className="flex flex-wrap items-center gap-2"><code className="rounded bg-muted px-1.5 py-0.5 text-xs">{hash}</code><strong>{title}</strong></div><p className="mt-2 text-sm text-muted-foreground">{copy}</p><p className="mt-1 text-xs text-muted-foreground">{meta}</p></article>)}</div></CardContent></Card></TabsContent>
    </Tabs>

    <Dialog open={requestOpen} onOpenChange={setRequestOpen}><DialogContent><DialogHeader><DialogTitle>증적 요청</DialogTitle><DialogDescription>이 인스턴스에 소속된 담당자에게 필요한 증적과 기한을 지정합니다.</DialogDescription></DialogHeader><div className="grid gap-3 py-2"><Input aria-label="요청 증적" defaultValue="KPI/KRI 변경 승인 근거" /><Select defaultValue={instance.owner}><SelectTrigger aria-label="증적 담당자 지정" className="w-full"><SelectValue /></SelectTrigger><SelectContent><SelectItem value={instance.owner}>{instance.owner} · 인스턴스 담당</SelectItem><SelectItem value="박과장">박과장 · 운영 담당</SelectItem><SelectItem value="육은서">육은서 · 검토 담당</SelectItem></SelectContent></Select><Input aria-label="요청 기한" defaultValue="2026-09-24" type="date" /></div><DialogFooter><Button onClick={() => setRequestOpen(false)} variant="outline">취소</Button><Button onClick={() => { setRequestOpen(false); submitNotice(`${instance.owner}에게 증적 요청을 보냈습니다.`); }}><Send aria-hidden="true" /> 요청 보내기</Button></DialogFooter></DialogContent></Dialog>
    <Dialog open={uploadOpen} onOpenChange={setUploadOpen}><DialogContent><DialogHeader><DialogTitle>증적 업로드</DialogTitle><DialogDescription>파일과 함께 사람이 확인한 세부 체크리스트를 남깁니다.</DialogDescription></DialogHeader><div className="grid gap-4 py-2"><Input aria-label="증적 파일" type="file" /><div className="rounded-lg border p-3"><p className="text-sm font-medium">제출 전 체크리스트</p><Label className="mt-3"><Checkbox id="latest-evidence" /> 최신 승인본 또는 최신 운영기록입니다.</Label><Label className="mt-2"><Checkbox id="scope-evidence" /> 적용 범위와 담당자가 식별됩니다.</Label><Label className="mt-2"><Checkbox id="linkage-evidence" /> 변경·예외·개선조치 연결 여부를 확인했습니다.</Label></div></div><DialogFooter><Button onClick={() => setUploadOpen(false)} variant="outline">취소</Button><Button onClick={() => { setUploadOpen(false); submitNotice("증적 업로드 초안을 등록했습니다."); }}><Upload aria-hidden="true" /> 업로드 초안 등록</Button></DialogFooter></DialogContent></Dialog>
  </div>;
}
