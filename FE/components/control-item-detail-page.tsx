"use client";

import { useId, useState } from "react";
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
import { findControlItem } from "@/lib/grc-mock-data";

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
  const displayCode = controlCode.replace(/^GZ-/, "");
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

export function ControlItemDetailPage() {
  const routeParams = useParams<{ itemId?: string }>();
  const { instance, control } = findControlItem(routeParams?.itemId ?? "090001000001");
  const [activeTab, setActiveTab] = useState("overview");
  const [requestOpen, setRequestOpen] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [notice, setNotice] = useState("");
  const submitNotice = (message: string) => setNotice(message);

  return <div className="space-y-5">
    <section className="operation-detail-header rounded-xl border bg-card shadow-xs">
      <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0"><p className="eyebrow">통제 항목 상세</p><h1 className="operation-detail-title">{control.id} · {control.title}</h1><p className="operation-detail-description">{control.statement}</p></div>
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

      <TabsContent className="mt-0" value="evidence"><div className="grid gap-5 xl:grid-cols-[minmax(0,1.35fr)_minmax(19rem,.65fr)]">
        <Card><CardHeader className="gap-3 border-b"><div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between"><div><CardTitle>증적·검토</CardTitle><CardDescription className="mt-1">제출자, 파일, 검토 상태를 이 통제 항목 기준으로 관리합니다.</CardDescription></div><div className="flex gap-2"><Button onClick={() => setRequestOpen(true)} size="sm" variant="outline"><Send aria-hidden="true" /> 증적 요청</Button><Button onClick={() => setUploadOpen(true)} size="sm"><FileUp aria-hidden="true" /> 증적 업로드</Button></div></div></CardHeader><CardContent className="divide-y p-0">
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

    <Dialog open={requestOpen} onOpenChange={setRequestOpen}><DialogContent><DialogHeader><DialogTitle>증적 요청</DialogTitle><DialogDescription>이 조직 범위의 담당자에게 필요한 증적과 기한을 지정합니다.</DialogDescription></DialogHeader><div className="grid gap-3 py-2"><Input aria-label="요청 증적" defaultValue="KPI/KRI 변경 승인 근거" /><Select defaultValue={instance.owner}><SelectTrigger aria-label="증적 담당자 지정" className="w-full"><SelectValue /></SelectTrigger><SelectContent><SelectItem value={instance.owner}>{instance.owner} · 조직 범위 담당</SelectItem><SelectItem value="박과장">박과장 · 운영 담당</SelectItem><SelectItem value="육은서">육은서 · 검토 담당</SelectItem></SelectContent></Select><Input aria-label="요청 기한" defaultValue="2026-09-24" type="date" /></div><DialogFooter><Button onClick={() => setRequestOpen(false)} variant="outline">취소</Button><Button onClick={() => { setRequestOpen(false); submitNotice(`${instance.owner}에게 증적 요청을 보냈습니다.`); }}><Send aria-hidden="true" /> 요청 보내기</Button></DialogFooter></DialogContent></Dialog>
    <Dialog open={uploadOpen} onOpenChange={setUploadOpen}><DialogContent><DialogHeader><DialogTitle>증적 업로드</DialogTitle><DialogDescription>파일과 함께 사람이 확인한 세부 체크리스트를 남깁니다.</DialogDescription></DialogHeader><div className="grid gap-4 py-2"><Input aria-label="증적 파일" type="file" /><div className="rounded-lg border p-3"><p className="text-sm font-medium">제출 전 체크리스트</p><Label className="mt-3"><Checkbox id="latest-evidence" /> 최신 승인본 또는 최신 운영기록입니다.</Label><Label className="mt-2"><Checkbox id="scope-evidence" /> 적용 범위와 담당자가 식별됩니다.</Label><Label className="mt-2"><Checkbox id="linkage-evidence" /> 변경·예외·개선조치 연결 여부를 확인했습니다.</Label></div></div><DialogFooter><Button onClick={() => setUploadOpen(false)} variant="outline">취소</Button><Button onClick={() => { setUploadOpen(false); submitNotice("증적 업로드 초안을 등록했습니다."); }}><Upload aria-hidden="true" /> 업로드 초안 등록</Button></DialogFooter></DialogContent></Dialog>
  </div>;
}
