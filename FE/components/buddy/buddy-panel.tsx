"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { ChevronDown, EyeOff, FilePen, RefreshCw, Search, Send, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NyangMascot } from "@/components/buddy/nyang-mascot";
import { BuddyResearchCard } from "@/components/buddy/buddy-research-card";
import type { BuddyFeed, BuddyItem, BuddyReply, BuddyScope } from "@/lib/buddy-api";
import { barWidth, dueLabel, statBars, type Mood } from "@/lib/buddy-model";

export type ChatEntry = { id: string; role: "me" | "nyang"; text: string; reply?: BuddyReply; pending?: boolean };

function chipTone(reason: string): "fail" | "pending" | "teal" | undefined {
  if (/초과|KEV|매우 높음|지남/.test(reason)) return "fail";
  if (/D-|오늘|실패|보류|높음|만료/.test(reason)) return "pending";
  if (/ISMS-P/.test(reason)) return "teal";
  return undefined;
}

function checkedText(checkedAt: Date | null, now: Date): string {
  if (!checkedAt) return "확인 중";
  const minutes = Math.floor((now.getTime() - checkedAt.getTime()) / 60000);
  return minutes < 1 ? "방금 확인했어요" : `${minutes}분 전에 확인했어요`;
}

function ItemCard({ item, top, focused, busy, onResearch, onDraft }: {
  item: BuddyItem; top: boolean; focused: boolean; busy: boolean;
  onResearch: (cve: string) => void; onDraft: (kind: Extract<BuddyItem["actions"][number], { type: "draft" }>["draft"], targetId: string) => void;
}) {
  const due = dueLabel(item.due_at);
  const ref = useRef<HTMLLIElement>(null);
  useEffect(() => { if (focused) ref.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, [focused]);
  return (
    <li ref={ref} className="buddy-item grid gap-2 rounded-2xl border bg-card p-3" data-top={top} data-focus={focused}>
      <div className="flex items-start gap-2.5">
        <span className="buddy-rank" aria-label={`${item.rank}순위`}>{item.rank}</span>
        <div className="min-w-0 flex-1">
          <p className="flex flex-wrap items-center gap-x-2 text-xs text-muted-foreground">
            {item.control.key && <span className="font-semibold text-foreground">{item.control.key}</span>}
            <span>{item.kind_label}</span>
            {due && <span>{due}</span>}
          </p>
          <p className="mt-0.5 text-sm font-semibold leading-snug wrap-anywhere">{item.title}</p>
          <p className="mt-1 text-sm leading-relaxed">{item.say}</p>
        </div>
      </div>
      {item.reasons.length > 0 && (
        <ul className="flex flex-wrap gap-1.5 pl-9" aria-label="먼저인 이유">
          {item.reasons.map(reason => <li key={reason} className="buddy-chip" data-tone={chipTone(reason)}>{reason}</li>)}
        </ul>
      )}
      <div className="flex flex-wrap gap-1.5 pl-9">
        <Button asChild size="xs" variant="outline"><Link href={item.href}>열기</Link></Button>
        {item.actions.map(action => action.type === "research"
          ? <Button key={action.type} size="xs" variant="outline" disabled={busy} onClick={() => onResearch(action.cve_id)}><Search aria-hidden="true" />방법 찾기</Button>
          : action.type === "draft"
            ? <Button key={action.type} size="xs" variant="secondary" onClick={() => onDraft(action.draft, action.target_id)}><FilePen aria-hidden="true" />초안 만들기</Button>
            : null)}
      </div>
    </li>
  );
}

function Reply({ reply, busy, onResearch, onDraft }: { reply: BuddyReply; busy: boolean; onResearch: (cve: string) => void; onDraft: Parameters<typeof ItemCard>[0]["onDraft"] }) {
  const why = new Map((reply.narration?.items ?? []).map(entry => [entry.id, entry.why]));
  return (
    <div className="grid gap-2">
      {reply.kept_inside.length > 0 && reply.intent !== "research" && <p className="buddy-guard">질문 속 {reply.kept_inside.join(", ")}는 밖으로 보내지 않았어요.</p>}
      {reply.research && <BuddyResearchCard research={reply.research} />}
      {reply.controls?.map(control => (
        <div key={control.id} className="grid gap-1 rounded-xl border bg-card p-3 text-sm">
          <p><strong>{control.key}</strong> {control.title}</p>
          <p className="text-xs text-muted-foreground">{control.instance_name} · 최근 판정 {control.latest_label} · 열린 개선과제 {control.open_issues}건</p>
          {control.guidance && <p className="text-xs leading-relaxed">이행 가이드: {control.guidance}</p>}
          <Button asChild size="xs" variant="outline" className="justify-self-start"><Link href={control.href}>통제 열기</Link></Button>
        </div>
      ))}
      {reply.items && reply.items.length > 0 && (
        <ul className="grid gap-2">
          {reply.items.map(item => (
            <li key={item.id} className="rounded-xl border bg-card p-2.5 text-sm">
              <p className="font-semibold">{item.control.key} {item.title}</p>
              <p className="text-xs text-muted-foreground">{why.get(item.id) ?? item.say}</p>
              <div className="mt-1.5 flex gap-1.5">
                <Button asChild size="xs" variant="outline"><Link href={item.href}>열기</Link></Button>
                {item.actions.map(action => action.type === "research"
                  ? <Button key="r" size="xs" variant="ghost" disabled={busy} onClick={() => onResearch(action.cve_id)}>방법 찾기</Button>
                  : action.type === "draft" ? <Button key="d" size="xs" variant="ghost" onClick={() => onDraft(action.draft, action.target_id)}>초안 만들기</Button> : null)}
              </div>
            </li>
          ))}
        </ul>
      )}
      {reply.narration && <p className="text-[0.7rem] text-muted-foreground">{reply.narration.source === "ai" ? "AI 한마디: 이름·숫자 없이 규칙 신호만 보고 썼어요." : "규칙이 고른 이유를 그대로 보여 드려요."}</p>}
    </div>
  );
}

export function BuddyPanel(props: {
  feed: BuddyFeed | null; error: string | null; loading: boolean; checkedAt: Date | null; mood: Mood;
  scope: BuddyScope; onScope: (scope: BuddyScope) => void; onRefresh: () => void; onClose: () => void; onHide: () => void;
  onPet: () => void; hearts: number; focusId: string | null;
  chat: ChatEntry[]; onAsk: (question: string) => void; asking: boolean;
  onDraft: Parameters<typeof ItemCard>[0]["onDraft"];
}) {
  const { feed, scope } = props;
  const [showAll, setShowAll] = useState(false);
  const [question, setQuestion] = useState("");
  const [now, setNow] = useState(() => new Date());
  const heading = useRef<HTMLHeadingElement>(null);
  const chatEnd = useRef<HTMLDivElement>(null);
  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => { const timer = window.setInterval(() => setNow(new Date()), 30_000); return () => window.clearInterval(timer); }, []);
  // Follow the conversation only after the person talks; opening the panel starts at today's list.
  const lastEntry = props.chat[props.chat.length - 1];
  const chatKey = `${props.chat.length}:${lastEntry?.id}:${lastEntry?.pending ? 1 : 0}`;
  const firstChatKey = useRef(chatKey);
  useEffect(() => {
    if (chatKey === firstChatKey.current) return;
    chatEnd.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [chatKey]);
  const items = feed?.items ?? [];
  // A bubble about an item below the top three opens the full list.
  const expanded = showAll || (props.focusId !== null && items.findIndex(item => item.id === props.focusId) >= 3);
  const visible = expanded ? items : items.slice(0, 3);
  const research = (cve: string) => { if (!props.asking) props.onAsk(`${cve} 어떻게 고쳐?`); };
  // One polite live region: it reads the cat's newest line, not every line on screen.
  const lastSay = [...props.chat].reverse().find(entry => entry.role === "nyang");
  const announcement = lastSay?.pending ? "찾아보는 중이에요." : lastSay && lastSay.id !== "hello" ? lastSay.text : "";
  function submit(event: FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (!text || props.asking) return;
    props.onAsk(text);
    setQuestion("");
  }
  return (
    <aside className="buddy-panel" aria-labelledby="buddy-panel-title" onKeyDown={event => { if (event.key === "Escape") props.onClose(); }}>
      <div className="buddy-card">
        <div className="flex items-start gap-3">
          <Button variant="ghost" className="buddy-pet relative" aria-label="비서냥 쓰다듬기" onClick={props.onPet}>
            <NyangMascot mood={props.mood} size={76} decorative />
            {Array.from({ length: props.hearts }, (_, index) => <span key={index} className="buddy-heart" aria-hidden="true">♥</span>)}
          </Button>
          <div className="min-w-0 flex-1">
            <h2 id="buddy-panel-title" ref={heading} tabIndex={-1} className="text-lg font-bold tracking-tight outline-none">비서냥</h2>
            <p className="buddy-intro text-xs leading-relaxed text-muted-foreground">GapZer0 안에 사는 보안 비서예요. 매일 쌓이는 판정과 기한을 지켜보다가 먼저 볼 일을 골라 드려요. 판정은 바꾸지 않아요.</p>
            <div className="mt-2 inline-flex rounded-full border bg-card p-0.5" role="group" aria-label="보는 범위">
              {(["mine", "all"] as const).map(value => (
                <Button key={value} size="xs" variant={scope === value ? "default" : "ghost"} className="rounded-full" aria-pressed={scope === value} onClick={() => props.onScope(value)}>
                  {value === "mine" ? "내 담당" : "전체"}
                </Button>
              ))}
            </div>
          </div>
          <div className="flex flex-col gap-1">
            <Button variant="ghost" size="icon-sm" aria-label="비서냥 패널 닫기" onClick={props.onClose}><X aria-hidden="true" /></Button>
            <Button variant="ghost" size="icon-sm" aria-label="비서냥 잠깐 숨기기" title="잠깐 숨기기" onClick={props.onHide}><EyeOff aria-hidden="true" /></Button>
          </div>
        </div>
        {feed && (
          <dl className="mt-3 grid gap-1.5" aria-label="오늘 상태">
            {statBars(feed.counts).map(bar => (
              <div key={bar.key} className="grid grid-cols-[7.5rem_1fr_1.75rem] items-center gap-2 text-xs">
                <dt className="text-muted-foreground">{bar.label}</dt>
                <dd className="buddy-stat-track" aria-hidden="true"><div className="buddy-stat-fill" data-tone={bar.tone} style={{ width: `${barWidth(bar.value)}%` }} /></dd>
                <dd className="text-right font-bold tabular-nums">{bar.value}</dd>
              </div>
            ))}
          </dl>
        )}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 py-3">
        <div className="mb-2 flex items-center justify-between gap-2">
          <h3 className="text-sm font-bold">{feed && feed.items.length ? `오늘 할 일 ${Math.min(3, feed.items.length)}건` : "오늘 할 일"}</h3>
          <span className="flex items-center gap-1 text-[0.7rem] text-muted-foreground">
            {checkedText(props.checkedAt, now)}
            <Button variant="ghost" size="icon-xs" aria-label="지금 다시 확인" onClick={props.onRefresh} disabled={props.loading}><RefreshCw className={props.loading ? "animate-spin" : undefined} aria-hidden="true" /></Button>
          </span>
        </div>
        {props.error && <p role="alert" className="mb-2 text-sm text-destructive">{props.error}</p>}
        {feed?.unavailable_sources.length ? <p className="mb-2 text-xs text-judgment-pending-foreground">일부 기록을 읽지 못했어요({feed.unavailable_sources.join(", ")}). 없는 것과 달라요.</p> : null}
        {!feed && !props.error && <p role="status" className="text-sm text-muted-foreground">기록을 읽는 중이에요.</p>}
        {feed && items.length === 0 && <p className="buddy-say">{feed.headline}</p>}
        <ol className="grid gap-2">
          {visible.map((item, index) => <ItemCard key={item.id} item={item} top={index < 3} focused={item.id === props.focusId} busy={props.asking} onResearch={research} onDraft={props.onDraft} />)}
        </ol>
        {items.length > 3 && (
          <Button variant="ghost" size="sm" className="mt-1 w-full" aria-expanded={expanded} onClick={() => setShowAll(!expanded)}>
            <ChevronDown className={expanded ? "rotate-180" : undefined} aria-hidden="true" />{expanded ? "접기" : `나머지 ${items.length - 3}건 더 보기`}
          </Button>
        )}
        {feed && (
          <section className="mt-4" aria-label="비서냥이 바꾼 것">
            <div className="buddy-effect">
              <div><strong>{feed.effect.fail_to_pass_days === null ? "기록 없음" : `${feed.effect.fail_to_pass_days}일`}</strong><span>실패에서 통과까지 평균({feed.effect.window_days}일)</span></div>
              <div><strong>{feed.effect.overdue}건</strong><span>지금 기한 초과</span></div>
              <div><strong>{feed.effect.blocked_outbound}건</strong><span>밖으로 못 나가게 막은 사내 정보(30일)</span></div>
            </div>
            <p className="mt-2 text-[0.7rem] leading-relaxed text-muted-foreground">순위는 규칙이 정해요. 비서냥은 읽기만 하고, 판정과 등록은 담당자가 해요.</p>
          </section>
        )}
        <section className="mt-5 grid gap-2" aria-label="비서냥과 대화">
          {props.chat.map(entry => entry.role === "me"
            ? <p key={entry.id} className="buddy-me">{entry.text}</p>
            : <div key={entry.id} className="grid gap-2">
                <p className="buddy-say">{entry.pending ? "찾아보는 중이에요…" : entry.text}</p>
                {entry.reply && <Reply reply={entry.reply} busy={props.asking} onResearch={research} onDraft={props.onDraft} />}
              </div>)}
          <div ref={chatEnd} />
        </section>
        <p className="sr-only" aria-live="polite" aria-atomic="true">{announcement}</p>
      </div>
      <form onSubmit={submit} className="grid gap-2 border-t bg-card px-4 py-3">
        <div className="flex gap-1.5 overflow-x-auto scrollbar-none" aria-label="빠른 질문">
          {["오늘 뭐부터 할까?", "왜 이게 먼저야?", "이번 주 기한 알려줘"].map(chip => (
            <Button key={chip} type="button" size="xs" variant="secondary" className="rounded-full" disabled={props.asking} onClick={() => props.onAsk(chip)}>{chip}</Button>
          ))}
        </div>
        <div className="flex gap-2">
          <Input aria-label="비서냥에게 묻기" placeholder="통제 번호나 CVE 번호로 물어보세요" maxLength={500} value={question} onChange={event => setQuestion(event.target.value)} />
          <Button type="submit" size="icon" aria-label="보내기" disabled={props.asking || !question.trim()}><Send aria-hidden="true" /></Button>
        </div>
        <p className="text-[0.68rem] text-muted-foreground">질문은 GapZer0 안에서만 읽어요. 밖에서 찾을 때는 CVE 번호만 보내요.</p>
      </form>
    </aside>
  );
}
