"use client";

import { getInstanceControlVerification, materializeLiveVerificationSnapshot, recordManualVerificationResult, type ControlIdentity } from "@/lib/grc-api";
import type { InstanceControlVerification } from "@/lib/api-types";
import { ControlIssuesPanel, ControlHistoryPanel } from "@/components/control-workflow-panels";
import { ExistingDomainTestReview } from "@/components/existing-domain-test-review";
import { LiveTestReview } from "@/components/live-test-review";
import { AssignmentEditor } from "@/components/assignment-editor";
import { useAssignment } from "@/lib/business-permissions";
import { IamComparisonRules } from "@/components/iam-comparison-rules";
import { AiAssistToolbar, AiReferences, aiStamp } from "@/components/ai-assist";
import { useAiAssist } from "@/hooks/use-ai-assist";
import type { AiSection } from "@/lib/api-ai-service";

import { useEffect, useId, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowLeft, ArrowRight, Bot } from "lucide-react";

import { getControlVerificationProfile, LIVE_BOARD_CONTROL_IDS } from "@/components/control-verification-dashboard";
import { ControlEvidenceTab } from "@/components/evidence/control-evidence-tab";
import { NetBoxNetworkBaselineSummary } from "@/components/netbox-network-baseline-summary";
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
  count: number | null;
  aiGenerated?: boolean;
  detail: string;
  compactSummary: string;
};

const taskCards: TaskCard[] = [
  { key: "evidence", tone: "evidence", title: "증적", count: null, detail: "증적 탭에서 연결·검토 기록을 확인하세요.", compactSummary: "AI 요약을 생성하면 서버의 운영 기록을 설명합니다." },
  { key: "test", tone: "test", title: "검증", count: null, detail: "검증 탭에서 실제 시험 결과를 확인하세요.", compactSummary: "AI 요약을 생성하면 서버의 운영 기록을 설명합니다." },
  { key: "issue", tone: "issue", title: "개선", count: null, detail: "개선·예외 탭에서 진행 상태를 확인하세요.", compactSummary: "AI 요약을 생성하면 서버의 운영 기록을 설명합니다." },
  { key: "history", tone: "history", title: "이력", count: null, detail: "이력 탭에서 변경 기록을 확인하세요.", compactSummary: "AI 요약을 생성하면 서버의 운영 기록을 설명합니다." },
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
          <text textAnchor={label.textAnchor} x={label.textX} y={label.end.y - 2}>{card.count === null ? "미조회" : `${card.count}건`}</text>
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
  return <Button variant="ghost" aria-label={`${card.title} 작업 열기`} className="task-operation-row group h-auto w-full flex-col items-stretch gap-0 rounded-xl border bg-card px-3 py-3 text-left whitespace-normal shadow-xs" data-active={active} data-tone={card.tone} onBlur={() => onActiveChange(null)} onClick={() => onTabChange(card.key)} onFocus={() => onActiveChange(card.key)} onPointerEnter={() => onActiveChange(card.key)} onPointerLeave={() => onActiveChange(null)} type="button">
    <span className="flex items-start justify-between gap-3"><span className="flex min-w-0 items-center gap-2"><span className="task-operation-indicator size-2 shrink-0 rounded-full" /><span className="task-operation-title font-semibold">{card.title}</span></span><ArrowRight className="size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-focus-visible:translate-x-0.5" aria-hidden="true" /></span>
    <span className="mt-2 block text-xs leading-5 text-muted-foreground"><Bot className="task-operation-icon mr-1 inline size-3.5" aria-hidden="true" /><span className="font-semibold text-foreground">{card.aiGenerated ? "AI 요약" : "운영 기록"}</span> · {card.compactSummary}</span>
    <span className="mt-1 block text-xs text-muted-foreground">{card.detail}</span>
  </Button>;
}

const aiKeys = { evidence: "evidence", test: "verification", issue: "improvement", history: "history" } as const;
const cardSources = { evidence: ["evidence", "requests"], test: ["verification"], issue: ["issues", "exceptions"], history: ["history", "audit"] } as const;
const cardSourceLabels: Record<string, string> = { evidence: "증적 연결", requests: "미완료 요청", verification: "최신 시험", issues: "미완료 과제", exceptions: "진행 중 예외", history: "변경 이력", audit: "감사 이력" };

function TaskOverview({ controlCode, onTabChange, verification, assist }: { controlCode: string; onTabChange: (tab: TaskKey) => void; verification: InstanceControlVerification | null; assist: ReturnType<typeof useAiAssist> }) {
  const result = assist.result;
  const sections = result?.sections;
  const sectionFor = (key: TaskKey): AiSection | null => sections && aiKeys[key] in sections ? (sections as Record<string, AiSection>)[aiKeys[key]] : null;
  const aiCards = taskCards.map((card) => {
    const section = sectionFor(card.key);
    if (result && section) {
      const sources = cardSources[card.key];
      const unavailable = sources.some(source => result.unavailable_sources.includes(source));
      const count = unavailable ? null : sources.reduce((sum, source) => sum + (result.facts[source]?.count ?? 0), 0);
      const latest = sources.flatMap(source => result.facts[source]?.latest_at ? [result.facts[source].latest_at!] : []).sort().at(-1);
      return { ...card, count, aiGenerated: result.status !== "insufficient_data", compactSummary: section.summary,
        detail: sources.map(source => `${cardSourceLabels[source]} ${result.facts[source] ? `${result.facts[source].count}건` : "조회 불가"}`).join(" · ") + (latest ? ` · 최근 ${aiStamp(latest)}` : "") + (sources.some(source => result.facts[source]?.truncated) ? " · 일부 근거만 요약" : "") };
    }
    return card;
  });
  const operationCards = aiCards.map((card) => {
    if (card.key !== "test") return card;
    if (!verification) return card;
    const attention = verification.cycle.failed_count + verification.cycle.inconclusive_count;
    return {
      ...card,
      count: attention,
      detail: `저장된 시험 ${verification.cycle.evidence_total}건 · 실패 ${verification.cycle.failed_count}건`,
      compactSummary: attention ? `실패·평가 불가 ${attention}건 · 실제 API 결과를 확인하세요.` : "실패·평가 불가 결과가 없습니다.",
    };
  }).map((card) => {
    if (!verification) return card;
    if (card.key === "evidence") return {
      ...card,
      count: verification.cycle.evidence_total,
      detail: `저장된 시험 증적 ${verification.cycle.evidence_total}건`,
      compactSummary: "실제 Evidence Version 기반 시험 결과입니다.",
    };
    if (card.key === "issue") return {
      ...card,
      count: verification.cycle.failed_count,
      detail: verification.cycle.failed_count ? `실패 시험 ${verification.cycle.failed_count}건` : "저장된 실패 시험이 없습니다.",
      compactSummary: verification.cycle.failed_count ? "실패 결과를 개선·예외에서 검토하세요." : "개선 요청으로 연결된 실패 시험이 없습니다.",
    };
    if (card.key === "history") return {
      ...card,
      count: verification.evidence_results.length,
      detail: `불변 시험 이력 ${verification.evidence_results.length}건`,
      compactSummary: "저장된 시험 결과 기준으로 표시합니다.",
    };
    return card;
  });
  const visualTotal = operationCards.reduce((sum, card) => sum + Math.max(card.count ?? 0, 1), 0);
  const donutSlices: DonutSlice[] = [];
  let cursor = 0;
  const sliceGap = 1.5;
  for (const card of operationCards) {
    const span = (Math.max(card.count ?? 0, 1) / visualTotal) * 360;
    donutSlices.push({ endAngle: cursor + span - (sliceGap / 2), key: card.key, startAngle: cursor + (sliceGap / 2) });
    cursor += span;
  }
  const displayCode = controlCode;
  const [activeTask, setActiveTask] = useState<TaskKey | null>(null);

  return <div className="task-overview-layout grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(18rem,2fr)] lg:gap-8 lg:items-start xl:gap-10">
    <section aria-label="운영 작업 현황 도넛" className="min-w-0">
      <h2 className="mb-2 text-center text-lg font-semibold tracking-[-0.02em]">{displayCode} 통제 현황</h2>
      <p className="text-center text-xs text-muted-foreground">업무 영역별 기록 탐색입니다. 조각 크기는 준수율·진행률을 뜻하지 않습니다.</p>
      <div className="task-overview-stage grid min-h-[22rem] place-items-center px-4 py-5 sm:min-h-[27rem]">
        <div className="task-overview-donut grid w-full max-w-[31rem] aspect-square place-items-center">
          <TaskOverviewDonut activeTask={activeTask} cards={operationCards} onTaskChange={setActiveTask} onTaskSelect={onTabChange} slices={donutSlices} />
        </div>
      </div>
    </section>
    <aside aria-label="세부 운영 작업" className="grid gap-2 lg:w-full lg:pt-4">
      <AiAssistToolbar assist={assist} />
      {operationCards.map((card) => <div key={card.key}><TaskOperationRow active={activeTask === card.key} card={card} onActiveChange={setActiveTask} onTabChange={onTabChange} />{result && sectionFor(card.key) && <AiReferences result={result} section={sectionFor(card.key)!} />}</div>)}
    </aside>
  </div>;
}

export function ControlItemDetailPage({ identity, neighbors }: { identity: ControlIdentity; neighbors: { previous: { id: string } | null; next: { id: string } | null } }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const instanceControlId = identity.id;
  const assignment = useAssignment("/instance-controls/" + identity.id);
  const canExecute = assignment.data?.permissions.can_execute === true;
  const assist = useAiAssist("control", instanceControlId);
  const original = findControlItem(instanceControlId);
  const instance = { ...original.instance, id: identity.instance.id, name: identity.instance.name };
  const catalogControl = findCommonControl(identity.common_control.control_key);
  const control = { ...catalogControl, id: identity.common_control.control_key, title: identity.common_control.title, domain: identity.common_control.domain, frequency: identity.frequency };
  const usesLiveTestReview = getTestReviewDomainMode(control.domain) === "live";
  // Connector-backed boards in the existing domains also read GET /verification.
  // Manual-only controls (collection_mode is decided server-side) must read it too,
  // otherwise their checklist card never gets real data or a save action — see
  // ExistingDomainTestReview's showManualChecklist gate below.
  const searchParamString = searchParams?.toString() ?? "";
  const [activeTab, setActiveTab] = useState(searchParams?.get("tab") ?? "overview");
  const tabListRef = useRef<HTMLDivElement>(null);
  const [verification, setVerification] = useState<InstanceControlVerification | null>(null);
  const [verificationError, setVerificationError] = useState<string | null>(null);
  const [verificationLoading, setVerificationLoading] = useState(true);
  const [verificationRefresh, setVerificationRefresh] = useState(0);
  const verificationProfile = getControlVerificationProfile(control.id, control.frequency, verification?.definition.collection_mode);
  const fetchesVerification = usesLiveTestReview || LIVE_BOARD_CONTROL_IDS.has(control.id) || verificationProfile.mode === "manual";
  const materializeRetry = useRef<{ controlId: string; key: string } | null>(null);
  const manualResultRetry = useRef<{ controlId: string; evidenceVersionId: string; checkedQuestionIds: string[]; key: string } | null>(null);

  useEffect(() => {
    const revealActiveTab = () => {
      const list = tabListRef.current;
      const active = list?.querySelector<HTMLElement>('[data-state="active"]');
      if (!list || !active) return;
      const listBounds = list.getBoundingClientRect();
      const activeBounds = active.getBoundingClientRect();
      if (activeBounds.left < listBounds.left) list.scrollLeft += activeBounds.left - listBounds.left;
      else if (activeBounds.right > listBounds.right) list.scrollLeft += activeBounds.right - listBounds.right;
    };
    revealActiveTab();
    window.addEventListener("resize", revealActiveTab);
    return () => window.removeEventListener("resize", revealActiveTab);
  }, [activeTab]);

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

  // Prowler results are read by the scheduled collector straight from the
  // scanner's private S3 exports, so no control shows a manual import form.
  const testTabConfiguration = control.id === "IAM-C-01"
    ? <IamComparisonRules instanceControlId={instanceControlId} onApplied={refreshVerification} />
    : control.id === "SNS-C-01"
      ? <NetBoxNetworkBaselineSummary observations={verification?.live_observations ?? []} />
    : undefined;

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
      <TabsList ref={tabListRef} aria-label="통제 항목 운영 탭" variant="line" className="w-full justify-start gap-1 overflow-x-auto rounded-none border-b border-border px-1 scrollbar-none">
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="overview">개요</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="evidence">증적</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="test">검증·재시험</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="issue">개선·예외</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="history">이력</TabsTrigger>
        <TabsTrigger className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary" value="settings">설정</TabsTrigger>
      </TabsList>

      <TabsContent className="mt-0" value="overview"><TaskOverview controlCode={control.id} onTabChange={setActiveTab} verification={verification} assist={assist} /></TabsContent>

      <TabsContent className="mt-0" value="evidence"><ControlEvidenceTab automatedCollection={verificationProfile.mode === "automatic"} instanceControlId={instanceControlId} instanceId={instance.id} ownerName={instance.owner} /></TabsContent>

      <TabsContent className="mt-0" value="test">{usesLiveTestReview
        ? <LiveTestReview afterOverview={testTabConfiguration} controlStatement={control.summary} error={verificationError} loading={verificationLoading} onMaterializeFailure={canExecute ? materializeVerificationFailure : undefined} onOpenIssues={() => setActiveTab("issue")} onRefresh={refreshVerification} onSaveManualResult={saveManualVerificationResult} verification={verification} />
        : <ExistingDomainTestReview control={control} onSaveManualResult={saveManualVerificationResult} verification={verification} verificationError={verificationError} verificationLoading={fetchesVerification && verificationLoading} />}
      </TabsContent>

      <TabsContent className="mt-0" value="issue"><ControlIssuesPanel controlId={identity.id} /></TabsContent>

      <TabsContent className="mt-0" value="history"><ControlHistoryPanel controlId={identity.id} /></TabsContent>

      <TabsContent className="mt-0 min-w-0" value="settings">
        <section aria-labelledby="control-settings-title" className="max-w-3xl space-y-4">
          <div className="space-y-1">
            <h2 className="text-lg font-semibold" id="control-settings-title">담당자 및 권한</h2>
            <p className="text-sm text-muted-foreground">이 통제의 담당자를 확인하고 변경합니다.</p>
          </div>
          <AssignmentEditor path={"/instance-controls/" + instanceControlId} onChanged={refreshVerification} />
        </section>
      </TabsContent>
    </Tabs>

  </div>;
}
