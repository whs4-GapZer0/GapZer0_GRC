"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowRight, Check, Compass, EyeOff, FilePen, Fish, MessageSquarePlus, RefreshCw, Send, Sparkles, X } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty";
import { Input } from "@/components/ui/input";
import { Item, ItemActions, ItemContent, ItemDescription, ItemFooter, ItemHeader, ItemTitle } from "@/components/ui/item";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Spinner } from "@/components/ui/spinner";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { NyangMascot } from "@/components/buddy/nyang-mascot";
import { BuddyGuide } from "@/components/buddy/buddy-guide";
import { AgentRunView } from "@/components/buddy/agent-run";
import { Fold } from "@/components/buddy/buddy-ui";
import type { AgentRun, BuddyDraft, BuddyFeed, BuddyItem, BuddyScope, PageBrief, PageContext, QueueOrder } from "@/lib/buddy-api";
import { barWidth, draftActionLabels, dueLabel, statBars, type Mood } from "@/lib/buddy-model";
import { pageLabels } from "@/lib/buddy-context";

type OnDraft = (kind: BuddyDraft["kind"], targetId: string) => void;
export type PanelTab = "chat" | "queue";

const toneClass: Record<string, string> = {
  fail: "[&_[data-slot=progress-indicator]]:bg-destructive", pending: "[&_[data-slot=progress-indicator]]:bg-chart-3",
  teal: "[&_[data-slot=progress-indicator]]:bg-primary", neutral: "[&_[data-slot=progress-indicator]]:bg-chart-5",
};

function reasonVariant(reason: string): "destructive" | "secondary" | "outline" {
  if (/초과|KEV|매우 높음|지남/.test(reason)) return "destructive";
  if (/D-|오늘|실패|보류|높음|만료|ISMS-P/.test(reason)) return "secondary";
  return "outline";
}

function checkedText(checkedAt: Date | null, now: Date): string {
  if (!checkedAt) return "확인 중";
  const minutes = Math.floor((now.getTime() - checkedAt.getTime()) / 60000);
  return minutes < 1 ? "방금 확인했어요" : `${minutes}분 전에 확인했어요`;
}

function QueueItem({ item, position, why, focused, showInstance, onGuide, onDraft }: {
  item: BuddyItem; position: number; why: string | null; focused: boolean; showInstance: boolean; onGuide: (id: string) => void; onDraft: OnDraft;
}) {
  const due = dueLabel(item.due_at);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => { if (focused) ref.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, [focused]);
  return (
    <Item ref={ref} variant="outline" size="sm" className="bg-card data-[focus=true]:border-ring data-[focus=true]:ring-[3px] data-[focus=true]:ring-ring/40" data-focus={focused} data-top={position <= 3} role="listitem">
      <ItemHeader className="items-start gap-2">
        <Badge variant={position <= 3 ? "default" : "outline"} className="tabular-nums" aria-label={`${position}순위`}>{position}</Badge>
        <ItemContent className="gap-0.5">
          <ItemDescription className="flex flex-wrap items-center gap-x-2 text-xs">
            {item.control.key && <span className="font-semibold text-foreground">{item.control.key}</span>}
            <span>{item.kind_label}</span>{due && <span>{due}</span>}
            {position !== item.rank && <Badge variant="outline" className="h-5 px-1.5 text-[0.65rem] font-normal">규칙 {item.rank}위</Badge>}
          </ItemDescription>
          <ItemTitle className="wrap-anywhere leading-snug">{item.title}</ItemTitle>
          {/* The same control in two instances would otherwise look like the same item twice. */}
          {showInstance && item.control.instance_name && <p className="text-xs text-muted-foreground">{item.control.instance_name}</p>}
          <p className="text-sm leading-relaxed">{why ?? item.say}</p>
        </ItemContent>
      </ItemHeader>
      {item.reasons.length > 0 && (
        <ul className="flex w-full flex-wrap gap-1.5 pl-8" aria-label="먼저인 이유">
          {item.reasons.map(reason => <li key={reason}><Badge variant={reasonVariant(reason)} className="font-normal">{reason}</Badge></li>)}
        </ul>
      )}
      <ItemFooter className="justify-start gap-1.5 pl-8">
        {item.actions.map(action => action.type === "guide"
          ? <Button key="guide" size="xs" onClick={() => onGuide(action.target_id)}><Compass aria-hidden="true" />길잡이</Button>
          : action.type === "draft"
            ? <Button key="draft" size="xs" variant="secondary" onClick={() => onDraft(action.draft, action.target_id)}><FilePen aria-hidden="true" />{draftActionLabels[action.draft]}</Button>
            : null)}
        <Button asChild size="xs" variant="outline"><Link href={item.href}>열기</Link></Button>
      </ItemFooter>
    </Item>
  );
}

function PageCard({ brief, loading, onAsk, busy, compact }: { brief: PageBrief | null; loading: boolean; onAsk: (q: string) => void; busy: boolean; compact: boolean }) {
  if (!brief) {
    return loading ? <p className="flex items-center gap-2 text-xs text-muted-foreground"><Spinner className="size-3.5" aria-label="읽는 중" />이 화면을 읽는 중이에요.</p> : null;
  }
  const facts = (
    <ul className="grid gap-1 text-xs leading-relaxed">
      {brief.facts.map(fact => (
        <li key={fact.text} className="flex gap-2">
          <span aria-hidden="true" className={`mt-1.5 size-1.5 shrink-0 rounded-full ${fact.tone === "fail" ? "bg-destructive" : fact.tone === "pending" ? "bg-chart-3" : "bg-muted-foreground/50"}`} />
          {fact.href ? <Link className="underline-offset-2 hover:underline" href={fact.href}>{fact.text}</Link> : <span>{fact.text}</span>}
        </li>
      ))}
    </ul>
  );
  // Once the conversation has started, the screen's facts fold away so the answers have room.
  return (
    <Card className="gap-2 py-3 shadow-none" aria-label="이 화면">
      <CardHeader className="px-3">
        <p className="flex items-center gap-1.5 text-xs font-semibold"><Sparkles className="size-3.5" aria-hidden="true" />이 화면 · {brief.title || pageLabels[brief.page as keyof typeof pageLabels] || "현재 화면"}</p>
      </CardHeader>
      <CardContent className="grid gap-2 px-3">
        {brief.facts.length > 0 && (compact ? <Fold label={`이 화면에서 본 것 ${brief.facts.length}`}>{facts}</Fold> : facts)}
        <div className="flex flex-wrap gap-1.5" aria-label="이 화면에서 물어보기">
          {brief.suggestions.slice(0, compact ? 2 : 4).map(question => (
            <Button key={question} size="xs" variant="secondary" className="rounded-full" disabled={busy} onClick={() => onAsk(question)}>{question}</Button>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

export function BuddyPanel(props: {
  feed: BuddyFeed | null; error: string | null; loading: boolean; checkedAt: Date | null; mood: Mood;
  scope: BuddyScope; onScope: (scope: BuddyScope) => void; onRefresh: () => void; onClose: () => void; onHide: () => void;
  onPet: () => void; hearts: number; focusId: string | null; tab: PanelTab; onTab: (tab: PanelTab) => void;
  runs: AgentRun[]; agentBusy: boolean; agentError: string | null; onAsk: (question: string, withContext: boolean) => void; onNewThread: () => void;
  notice: string | null;
  context: PageContext; brief: PageBrief | null; briefLoading: boolean;
  order: QueueOrder | null; orderLoading: boolean; orderMode: "ai" | "rules"; onOrderMode: (mode: "ai" | "rules") => void;
  onDraft: OnDraft; onReview: (draft: BuddyDraft) => void; guideFor: string | null; onGuide: (instanceControlId: string | null) => void;
  motion: boolean; onMotion: (value: boolean) => void; fish: boolean; onFish: (value: boolean) => void;
}) {
  const { feed, scope } = props;
  const [question, setQuestion] = useState("");
  const [withContext, setWithContext] = useState(true);
  const [now, setNow] = useState(() => new Date());
  const heading = useRef<HTMLHeadingElement>(null);
  const end = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => { const timer = window.setInterval(() => setNow(new Date()), 30_000); return () => window.clearInterval(timer); }, []);
  const lastRun = props.runs[props.runs.length - 1];
  const runKey = `${props.runs.length}:${lastRun?.run_id}:${lastRun?.steps.length}:${lastRun?.status}`;
  const firstRunKey = useRef(runKey);
  useEffect(() => {
    if (runKey === firstRunKey.current) return;
    end.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [runKey]);

  const items = feed?.items ?? [];
  const showInstance = new Set(items.map(item => item.control.instance_id)).size > 1;
  const byId = new Map(items.map(item => [item.id, item]));
  const reordered = props.orderMode === "ai" && props.order?.source === "ai"
    ? props.order.order.map(entry => byId.get(entry.id)).filter((item): item is BuddyItem => Boolean(item))
    : [];
  // Anything the order did not mention keeps its rule place at the end, so nothing disappears.
  const ordered = reordered.length ? [...reordered, ...items.filter(item => !reordered.includes(item))] : items;
  const why = new Map(props.orderMode === "ai" ? (props.order?.order ?? []).map(entry => [entry.id, entry.why]) : []);
  const first = props.orderMode === "ai" && props.order?.first ? props.order.first : null;
  const firstItem = first ? byId.get(first.id) : null;
  // The chip names what is selected on this screen, or the record the page shows when that differs from the page name.
  const chipDetail = props.context.title
    ?? (props.brief?.title && props.brief.title !== pageLabels[props.context.page] && props.context.page !== "overview" ? props.brief.title : "");
  const announcement = lastRun?.status === "running" ? "비서냥이 일하는 중이에요." : lastRun?.answer?.text ?? "";

  function ask(text: string) {
    const value = text.trim();
    if (!value || props.agentBusy) return;
    props.onAsk(value, withContext);
    props.onTab("chat");
  }
  function submit(event: FormEvent) {
    event.preventDefault();
    ask(question);
    setQuestion("");
  }
  function runFirst() {
    if (!first || !firstItem) return;
    if (first.action === "guide" && firstItem.control.id) props.onGuide(firstItem.control.id);
    else if (first.action.startsWith("draft:")) {
      const action = firstItem.actions.find(entry => entry.type === "draft" && `draft:${entry.draft}` === first.action);
      if (action && action.type === "draft") props.onDraft(action.draft, action.target_id);
    } else window.location.assign(firstItem.href);
  }

  return (
    <Card role="complementary" aria-labelledby="buddy-panel-title" className="buddy-panel gap-0 overflow-hidden p-0"
      onKeyDown={event => { if (event.key === "Escape") props.onClose(); }}>
      <CardHeader className="buddy-head gap-0 border-b bg-muted/40 px-4 pt-3 pb-3 [.border-b]:pb-3">
        <div className="flex items-start gap-3">
          <Button variant="ghost" className="relative h-auto rounded-2xl p-0.5" aria-label="비서냥 쓰다듬기" onClick={props.onPet}>
            <NyangMascot mood={props.mood} size={64} decorative />
            {Array.from({ length: props.hearts }, (_, index) => <span key={index} className="buddy-heart" aria-hidden="true">♥</span>)}
          </Button>
          <div className="min-w-0 flex-1">
            <h2 id="buddy-panel-title" ref={heading} tabIndex={-1} className="text-lg font-bold tracking-tight outline-none">비서냥</h2>
            <p className="buddy-intro text-xs leading-relaxed text-muted-foreground">지금 화면과 내 일을 읽고 계획해서 도와드려요. 바꾸는 일은 초안으로 드리고, 판정은 바꾸지 않아요.</p>
            <ToggleGroup type="single" variant="outline" size="sm" className="mt-2" value={scope} aria-label="보는 범위"
              onValueChange={value => { if (value === "mine" || value === "all") props.onScope(value); }}>
              <ToggleGroupItem value="mine" className="px-3 text-xs">내 담당</ToggleGroupItem>
              <ToggleGroupItem value="all" className="px-3 text-xs">전체</ToggleGroupItem>
            </ToggleGroup>
          </div>
          <div className="flex flex-col gap-1">
            <Button variant="ghost" size="icon-sm" aria-label="비서냥 패널 닫기" onClick={props.onClose}><X aria-hidden="true" /></Button>
            <Button variant="ghost" size="icon-sm" aria-label="비서냥 잠깐 숨기기" title="잠깐 숨기기" onClick={props.onHide}><EyeOff aria-hidden="true" /></Button>
          </div>
        </div>
      </CardHeader>

      {props.guideFor ? (
        <CardContent className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 py-3">
          <BuddyGuide key={props.guideFor} instanceControlId={props.guideFor} onDraft={props.onDraft} onBack={() => props.onGuide(null)} />
        </CardContent>
      ) : (
        <Tabs value={props.tab} onValueChange={value => props.onTab(value as PanelTab)} className="min-h-0 flex-1 gap-0">
          <TabsList className="mx-4 mt-3 grid w-auto grid-cols-2">
            <TabsTrigger value="chat">대화</TabsTrigger>
            <TabsTrigger value="queue">오늘 할 일{feed && feed.items.length ? ` ${Math.min(3, feed.items.length)}` : ""}</TabsTrigger>
          </TabsList>

          <TabsContent value="chat" className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 py-3">
            <div className="grid gap-4">
              <PageCard brief={props.brief} loading={props.briefLoading} onAsk={ask} busy={props.agentBusy} compact={props.runs.length > 0} />
              {props.runs.length > 0 && (
                <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
                  <span>이 대화를 기억해요 · 요청 {props.runs.length}개</span>
                  <Button variant="ghost" size="xs" disabled={props.agentBusy} onClick={() => { props.onNewThread(); input.current?.focus(); }}><MessageSquarePlus aria-hidden="true" />새 대화</Button>
                </div>
              )}
              {props.runs.length === 0 && (
                <Empty className="border-0 p-2">
                  <EmptyHeader>
                    <EmptyTitle className="text-sm">무엇을 도와드릴까요?</EmptyTitle>
                    <EmptyDescription className="text-xs">통제 번호, CVE, &quot;이 화면&quot;, 기한, 가이드라인 내용을 물어보세요. 필요한 기록을 찾아 읽고, 바꿀 일은 초안으로 준비해요.</EmptyDescription>
                  </EmptyHeader>
                </Empty>
              )}
              <section aria-label="비서냥과 대화" className="grid gap-5">
                {props.runs.map(run => <AgentRunView key={run.run_id} run={run} busy={props.agentBusy} onAsk={text => ask(text)} onReview={props.onReview} />)}
              </section>
              {props.agentError && <Alert variant="destructive"><AlertDescription>{props.agentError}</AlertDescription></Alert>}
              <div ref={end} />
            </div>
          </TabsContent>

          <TabsContent value="queue" className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 py-3">
            {feed && (
              <dl className="mb-3 grid gap-1.5" aria-label="오늘 상태">
                {statBars(feed.counts).map(bar => (
                  <div key={bar.key} className="grid grid-cols-[7.5rem_1fr_1.75rem] items-center gap-2 text-xs">
                    <dt className="text-muted-foreground">{bar.label}</dt>
                    <dd aria-hidden="true"><Progress value={barWidth(bar.value)} className={`h-1.5 bg-muted ${toneClass[bar.tone]}`} /></dd>
                    <dd className="text-right font-bold tabular-nums">{bar.value}</dd>
                  </div>
                ))}
              </dl>
            )}
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <ToggleGroup type="single" variant="outline" size="sm" value={props.orderMode} aria-label="순서 기준"
                onValueChange={value => { if (value === "ai" || value === "rules") props.onOrderMode(value); }}>
                <ToggleGroupItem value="ai" className="px-2.5 text-xs">비서냥 순서</ToggleGroupItem>
                <ToggleGroupItem value="rules" className="px-2.5 text-xs">규칙 순서</ToggleGroupItem>
              </ToggleGroup>
              <span className="flex items-center gap-1 text-[0.7rem] text-muted-foreground">
                {checkedText(props.checkedAt, now)}
                <Button variant="ghost" size="icon-xs" aria-label="지금 다시 확인" onClick={props.onRefresh} disabled={props.loading}><RefreshCw className={props.loading ? "animate-spin" : undefined} aria-hidden="true" /></Button>
              </span>
            </div>
            {props.error && <Alert variant="destructive" className="mb-2"><AlertDescription>{props.error}</AlertDescription></Alert>}
            {feed?.unavailable_sources.length ? <Alert className="mb-2"><AlertDescription className="text-xs">일부 기록을 읽지 못했어요({feed.unavailable_sources.join(", ")}). 없는 것과 달라요.</AlertDescription></Alert> : null}
            {props.orderMode === "ai" && props.orderLoading && <p className="mb-2 flex items-center gap-2 text-xs text-muted-foreground"><Spinner className="size-3.5" aria-label="정렬 중" />비서냥이 순서를 다시 보고 있어요.</p>}
            {props.orderMode === "ai" && props.order?.message && <p className="mb-2 text-xs text-muted-foreground">{props.order.message}</p>}
            {first && firstItem && (
              <Item variant="muted" size="sm" className="mb-3 border-primary/30" aria-label="먼저 이것부터">
                <ItemContent>
                  <ItemTitle className="text-xs text-muted-foreground">먼저 이것부터</ItemTitle>
                  <ItemDescription className="text-sm text-foreground">{firstItem.control.key} {firstItem.title}
                    {showInstance && firstItem.control.instance_name ? <span className="text-muted-foreground"> · {firstItem.control.instance_name}</span> : null}</ItemDescription>
                  <p className="text-xs text-muted-foreground">{first.why}</p>
                </ItemContent>
                <ItemActions>
                  <Button size="sm" onClick={runFirst}>
                    {first.action === "guide" ? "길잡이 열기" : first.action.startsWith("draft:") ? draftActionLabels[first.action.slice(6) as BuddyDraft["kind"]] ?? "초안 만들기" : "열기"}
                    <ArrowRight aria-hidden="true" />
                  </Button>
                </ItemActions>
              </Item>
            )}
            {!feed && !props.error && <p role="status" className="text-sm text-muted-foreground">기록을 읽는 중이에요.</p>}
            {feed && items.length === 0 && <Empty className="border-0 p-2"><EmptyHeader><EmptyDescription>{feed.headline}</EmptyDescription></EmptyHeader></Empty>}
            <div role="list" className="grid gap-2">
              {ordered.map((item, index) => (
                <QueueItem key={item.id} item={item} position={index + 1} why={why.get(item.id) ?? null} focused={item.id === props.focusId}
                  showInstance={showInstance} onGuide={props.onGuide} onDraft={props.onDraft} />
              ))}
            </div>
            {feed && (
              <Collapsible className="mt-4">
                <CollapsibleTrigger asChild><Button variant="ghost" size="sm" className="w-full justify-between">효과와 설정<ArrowRight aria-hidden="true" /></Button></CollapsibleTrigger>
                <CollapsibleContent className="grid gap-3 pt-2">
                  <dl className="grid grid-cols-3 gap-2 text-xs">
                    <div className="rounded-lg border p-2"><dd className="text-base font-bold tabular-nums">{feed.effect.fail_to_pass_days === null ? "기록 없음" : `${feed.effect.fail_to_pass_days}일`}</dd><dt className="text-muted-foreground">실패→통과 평균({feed.effect.window_days}일)</dt></div>
                    <div className="rounded-lg border p-2"><dd className="text-base font-bold tabular-nums">{feed.effect.overdue}건</dd><dt className="text-muted-foreground">지금 기한 초과</dt></div>
                    <div className="rounded-lg border p-2"><dd className="text-base font-bold tabular-nums">{feed.effect.blocked_outbound}건</dd><dt className="text-muted-foreground">밖으로 못 나가게 막은 사내 정보</dt></div>
                  </dl>
                  {props.fish && (
                    <p className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="buddy-fish" aria-hidden="true">{Array.from({ length: Math.min(feed.effect.verified_today, 5) }, (_, index) => <Fish key={index} className="size-3.5" />)}</span>
                      {feed.effect.verified_today ? `오늘 재시험 통과로 닫힌 실패 ${feed.effect.verified_today}건, 물고기 ${feed.effect.verified_today}마리 받았어요.` : "오늘은 아직 재시험 통과로 닫힌 실패가 없어요."}
                    </p>
                  )}
                  <div className="grid gap-1.5 text-xs">
                    <div className="flex items-center gap-1.5"><Switch id="buddy-motion" size="sm" checked={props.motion} onCheckedChange={props.onMotion} /><Label htmlFor="buddy-motion" className="text-xs font-normal">위치 알려 줄 때 움직이기</Label></div>
                    <div className="flex items-center gap-1.5"><Switch id="buddy-fish" size="sm" checked={props.fish} onCheckedChange={props.onFish} /><Label htmlFor="buddy-fish" className="text-xs font-normal">물고기 모으기(재시험 통과만)</Label></div>
                  </div>
                  <p className="text-[0.7rem] leading-relaxed text-muted-foreground">규칙 점수가 기준이에요. 비서냥 순서는 AI가 이유를 붙여 바꾼 것이고, 규칙 순위를 함께 보여 드려요.</p>
                </CollapsibleContent>
              </Collapsible>
            )}
          </TabsContent>
        </Tabs>
      )}

      <p className="sr-only" aria-live="polite" aria-atomic="true">{announcement}</p>
      <form onSubmit={submit} className="grid gap-2 border-t bg-card px-4 py-3">
        {props.notice && <Alert role="status" className="py-2"><Check aria-hidden="true" /><AlertDescription className="text-xs">{props.notice}</AlertDescription></Alert>}
        {props.context.page !== "other" && (
          <div className="flex items-center gap-1.5 text-xs">
            {withContext
              ? <Badge variant="secondary" className="gap-1 font-normal">이 화면: {pageLabels[props.context.page]}{chipDetail ? ` · ${chipDetail.slice(0, 24)}` : ""}
                  <Button type="button" variant="ghost" size="icon-xs" className="-mr-1 size-4" aria-label="이 화면 정보 빼고 묻기" onClick={() => { setWithContext(false); input.current?.focus(); }}><X aria-hidden="true" /></Button>
                </Badge>
              : <Button type="button" variant="ghost" size="xs" onClick={() => { setWithContext(true); input.current?.focus(); }}>이 화면 정보 함께 보내기</Button>}
          </div>
        )}
        <div className="flex gap-2">
          <Input ref={input} aria-label="비서냥에게 묻기" placeholder="무엇이든 물어보세요. 예: 이 화면에서 뭐부터 해?" maxLength={500} value={question} onChange={event => setQuestion(event.target.value)} />
          <Button type="submit" size="icon" aria-label="보내기" disabled={props.agentBusy || !question.trim()}>{props.agentBusy ? <Spinner aria-label="일하는 중" /> : <Send aria-hidden="true" />}</Button>
        </div>
        <p className="text-[0.68rem] text-muted-foreground">서버 이름·IP·계정·사람 이름은 가려서 AI에 보내요. 밖에서 찾을 때는 공개 식별자만 보내요.</p>
      </form>
    </Card>
  );
}
