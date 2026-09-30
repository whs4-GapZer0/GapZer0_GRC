"use client";

import { getInstanceControlVerification, materializeLiveVerificationSnapshot, recordManualVerificationResult, type ControlIdentity } from "@/lib/grc-api";
import type { InstanceControlVerification } from "@/lib/api-types";
import { ControlIssuesPanel, ControlHistoryPanel } from "@/components/control-workflow-panels";
import { ExistingDomainTestReview } from "@/components/existing-domain-test-review";
import { LiveTestReview } from "@/components/live-test-review";
import { ProwlerEvidenceImport } from "@/components/prowler-evidence-import";

import { useEffect, useId, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowLeft, ArrowRight, Bot } from "lucide-react";

import { LIVE_BOARD_CONTROL_IDS } from "@/components/control-verification-dashboard";
import { ControlEvidenceTab } from "@/components/evidence/control-evidence-tab";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { findCommonControl, findControlItem } from "@/lib/grc-mock-data";
import { getTestReviewDomainMode } from "@/lib/test-review-domain-mode";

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
  { key: "test", tone: "test", title: "검증", count: 0, detail: "실제 시험 결과를 조회 중입니다.", compactSummary: "실시간 API 조회 결과를 반영합니다." },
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

function TaskOverviewDonut({ activeTask, cards, onTaskChange, onTaskSelect, slices }: {
  activeTask: TaskKey | null;
  cards: TaskCard[];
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
        const card = cards.find((task) => task.key === slice.key)!;
        return <path aria-label={`${card.title}: ${card.compactSummary}`} className="task-donut-slice task-donut-top" d={donutTopPath(slice.startAngle, slice.endAngle)} data-active={activeTask === slice.key} data-muted={activeTask !== null && activeTask !== slice.key} fill={`url(#${gradientPrefix}-${slice.key})`} key={slice.key} onBlur={() => onTaskChange(null)} onClick={() => onTaskSelect(slice.key)} onFocus={() => onTaskChange(slice.key)} onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); onTaskSelect(slice.key); } }} onPointerEnter={() => onTaskChange(slice.key)} role="button" tabIndex={0} />;
      })}
      <path className="task-donut-inner-rim" d={donutInnerRimPath()} />
      {activeTask ? (() => {
        const slice = slices.find((item) => item.key === activeTask)!;
        const card = cards.find((item) => item.key === activeTask)!;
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

function TaskOverview({ controlCode, onTabChange, usesLiveTestReview, verification }: { controlCode: string; onTabChange: (tab: TaskKey) => void; usesLiveTestReview: boolean; verification: InstanceControlVerification | null }) {
  const baseCards = usesLiveTestReview ? taskCards : taskCards.map((card) => card.key === "test" ? {
    ...card,
    count: 3,
    detail: "EVD-2403 보완 필요 · 다음 2026-09-26",
    compactSummary: "실패 증적 1건 · 재시험 전 보완이 필요합니다.",
  } : card);
  const operationCards = baseCards.map((card) => {
    if (card.key !== "test") return card;
    if (!verification) return card;
    const attention = verification.cycle.failed_count + verification.cycle.inconclusive_count;
    return {
      ...card,
      count: attention,
      detail: `저장된 시험 ${verification.cycle.evidence_total}건 · 실패 ${verification.cycle.failed_count}건`,
      compactSummary: attention ? `실패·평가 불가 ${attention}건 · 실제 API 결과를 확인하세요.` : "실패·평가 불가 결과가 없습니다.",
    };
  });
  const visualTotal = operationCards.reduce((sum, card) => sum + Math.max(card.count, 1), 0);
  const donutSlices: DonutSlice[] = [];
  let cursor = 0;
  const sliceGap = 1.5;
  for (const card of operationCards) {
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
          <TaskOverviewDonut activeTask={activeTask} cards={operationCards} onTaskChange={setActiveTask} onTaskSelect={onTabChange} slices={donutSlices} />
        </div>
      </div>
    </section>
    <aside aria-label="세부 운영 작업" className="grid gap-2 lg:w-full lg:pt-4">
      {operationCards.map((card) => <TaskOperationRow active={activeTask === card.key} card={card} key={card.key} onActiveChange={setActiveTask} onTabChange={onTabChange} />)}
    </aside>
  </div>;
}

export function ControlItemDetailPage({ identity, neighbors }: { identity: ControlIdentity; neighbors: { previous: { id: string } | null; next: { id: string } | null } }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const instanceControlId = identity.id;
  const original = findControlItem(instanceControlId);
  const instance = { ...original.instance, id: identity.instance.id, name: identity.instance.name };
  const catalogControl = findCommonControl(identity.common_control.control_key);
  const control = { ...catalogControl, id: identity.common_control.control_key, title: identity.common_control.title, domain: identity.common_control.domain };
  const usesLiveTestReview = getTestReviewDomainMode(control.domain) === "live";
  // Connector-backed boards in the existing domains also read GET /verification.
  const fetchesVerification = usesLiveTestReview || LIVE_BOARD_CONTROL_IDS.has(control.id);
  const searchParamString = searchParams?.toString() ?? "";
  const [activeTab, setActiveTab] = useState(searchParams?.get("tab") ?? "overview");
  const [verification, setVerification] = useState<InstanceControlVerification | null>(null);
  const [verificationError, setVerificationError] = useState<string | null>(null);
  const [verificationLoading, setVerificationLoading] = useState(true);
  const [verificationRefresh, setVerificationRefresh] = useState(0);
  const materializeRetry = useRef<{ controlId: string; key: string } | null>(null);
  const manualResultRetry = useRef<{ controlId: string; evidenceVersionId: string; checkedQuestionIds: string[]; key: string } | null>(null);

  useEffect(() => {
    if (!fetchesVerification) return;
    const controller = new AbortController();
    getInstanceControlVerification(instanceControlId, controller.signal)
      .then((value) => {
        setVerification(value);
        setVerificationError(null);
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setVerificationError(error instanceof Error ? error.message : "실시간 검증 결과를 불러오지 못했습니다.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setVerificationLoading(false);
      });
    return () => controller.abort();
  }, [fetchesVerification, instanceControlId, verificationRefresh]);

  const refreshVerification = () => {
    setVerificationLoading(true);
    setVerificationError(null);
    setVerificationRefresh((value) => value + 1);
  };

  const materializeVerificationFailure = async () => {
    const prior = materializeRetry.current;
    const retry = prior?.controlId === instanceControlId ? prior : { controlId: instanceControlId, key: crypto.randomUUID() };
    materializeRetry.current = retry;
    setVerificationLoading(true);
    setVerificationError(null);
    try {
      const receipt = await materializeLiveVerificationSnapshot(instanceControlId, retry.key);
      materializeRetry.current = null;
      setVerificationRefresh((value) => value + 1);
      window.dispatchEvent(new Event("grc-workflow-changed"));
      if (receipt.judgment === "failed") setActiveTab("issue");
    } catch (error: unknown) {
      setVerificationLoading(false);
      setVerificationError(error instanceof Error ? error.message : "실패 결과를 저장하지 못했습니다.");
    }
  };

  const saveManualVerificationResult = async ({ evidenceVersionId, checkedQuestionIds }: { evidenceVersionId: string; checkedQuestionIds: string[] }) => {
    const prior = manualResultRetry.current;
    const retry = prior
      && prior.controlId === instanceControlId
      && prior.evidenceVersionId === evidenceVersionId
      && prior.checkedQuestionIds.join("\u0000") === checkedQuestionIds.join("\u0000")
      ? prior
      : { controlId: instanceControlId, evidenceVersionId, checkedQuestionIds, key: crypto.randomUUID() };
    manualResultRetry.current = retry;
    setVerificationLoading(true);
    setVerificationError(null);
    try {
      const receipt = await recordManualVerificationResult(instanceControlId, {
        evidence_version_id: evidenceVersionId,
        checked_question_ids: checkedQuestionIds,
      }, retry.key);
      manualResultRetry.current = null;
      setVerificationRefresh((value) => value + 1);
      window.dispatchEvent(new Event("grc-workflow-changed"));
      if (receipt.judgment === "failed") setActiveTab("issue");
    } catch (error: unknown) {
      setVerificationLoading(false);
      setVerificationError(error instanceof Error ? error.message : "수동 증적 시험 결과를 저장하지 못했습니다.");
    }
  };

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

    <Tabs className="gap-5" onValueChange={setActiveTab} value={activeTab}>
      <TabsList aria-label="통제 항목 운영 탭" variant="line" className="w-full justify-start gap-1 overflow-x-auto rounded-none border-b border-border px-1 scrollbar-none">
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="overview">개요</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="evidence">증적</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="test">검증·재시험</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="issue">개선·예외</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="history">이력</TabsTrigger>
      </TabsList>

      <TabsContent className="mt-0" value="overview"><TaskOverview controlCode={control.id} onTabChange={setActiveTab} usesLiveTestReview={usesLiveTestReview} verification={verification} /></TabsContent>

      <TabsContent className="mt-0" value="evidence"><ControlEvidenceTab instanceControlId={instanceControlId} instanceId={instance.id} ownerName={instance.owner} /></TabsContent>

      <TabsContent className="mt-0" value="test">{usesLiveTestReview
        ? <LiveTestReview afterOverview={<ProwlerEvidenceImport instanceControlId={instanceControlId} key={instanceControlId} onImported={refreshVerification} />} error={verificationError} loading={verificationLoading} onMaterializeFailure={materializeVerificationFailure} onOpenIssues={() => setActiveTab("issue")} onRefresh={refreshVerification} onSaveManualResult={saveManualVerificationResult} verification={verification} />
        : <ExistingDomainTestReview control={control} verification={verification} verificationError={verificationError} verificationLoading={fetchesVerification && verificationLoading} />}
      </TabsContent>

      <TabsContent className="mt-0" value="issue"><ControlIssuesPanel controlId={identity.id} /></TabsContent>

      <TabsContent className="mt-0" value="history"><ControlHistoryPanel controlId={identity.id} /></TabsContent>
    </Tabs>

  </div>;
}
