"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { NyangMascot, nyangBox, type NyangPose } from "@/components/buddy/nyang-mascot";
import { BuddyPanel, type PanelTab } from "@/components/buddy/buddy-panel";
import { BuddyDraftDialog, type DraftState } from "@/components/buddy/buddy-draft-dialog";
import { useBuddyAgent } from "@/hooks/use-buddy-agent";
import { useBuddyFeed } from "@/hooks/use-buddy-feed";
import {
  BuddyError, draftAction, orderQueue, readPageContext, type BuddyDraft, type BuddyItem, type BuddyScope, type PageBrief, type PageContext, type QueueOrder,
} from "@/lib/buddy-api";
import { usePageContext } from "@/lib/buddy-context";
import {
  bubbleFor, buddyTargetFor, FISH_KEY, HIDDEN_KEY, MOTION_KEY, newItems, readPreference, readSeen, resolveMood, writePreference, writeSeen, type Bubble,
} from "@/lib/buddy-model";

const GREETED_KEY = "gapzero.buddy.greeted.v1";
const OPEN_EVENT = "biseo-nyang:open";
const GUIDE_EVENT = "biseo-nyang:guide";
const DOCK_SIZE = 26;
const SLOT_ID = "buddy-launcher-slot";
const PERCH_SIZE = 58;
const PERCH_MS = 7000;
const HOP_MS = 640;

function storage(kind: "local" | "session"): Storage | null {
  try { return kind === "local" ? window.localStorage : window.sessionStorage; } catch { return null; }
}

// 비서냥 hydrates after the page (it sits in its own Suspense boundary), so a quick tap on a page button can come
// before it listens. The last such request waits here and is played once it starts listening.
let listening = false;
let pending: { guide: string | null } | null = null;

/** Open the companion from anywhere, e.g. the dashboard's AI button. */
export function openBiseoNyang() {
  if (!listening) pending = { guide: null };
  window.dispatchEvent(new Event(OPEN_EVENT));
}

/** Open the companion straight at one control's 길잡이. */
export function openBiseoNyangGuide(instanceControlId: string) {
  if (!listening) pending = { guide: instanceControlId };
  window.dispatchEvent(new CustomEvent(GUIDE_EVENT, { detail: instanceControlId }));
}

function targetElement(target: string | null): HTMLElement | null {
  if (!target || !/^control:\d{12}$/.test(target)) return null;
  return document.querySelector<HTMLElement>(`[data-buddy-target="${target}"]`);
}

type Perch = { itemId: string; target: string; x: number; y: number; pose: NyangPose; phase: "out" | "there" | "back" };

/**
 * The resident companion. It sits in the top bar next to search and the
 * notifications, so it is on every screen without covering any of the page,
 * and it never wanders on its own. When something new becomes the top item it
 * hops once and says so in a bubble under it; only if the person asks
 * "어디예요?" does it hop to that card's corner, wait a moment and come back.
 * With motion off (or reduced motion) the card's outline pulses instead.
 * Everything else happens in the panel, which opens under the top bar.
 */
export function BiseoNyang() {
  const [scope, setScope] = useState<BuddyScope>("mine");
  const { feed, loading, error, checkedAt, refresh } = useBuddyFeed(scope);
  const [open, setOpen] = useState(false);
  const [hidden, setHidden] = useState(false);
  const [bubble, setBubble] = useState<Bubble | null>(null);
  const [wiggle, setWiggle] = useState(0);
  const [hop, setHop] = useState(0);
  const [petted, setPetted] = useState(false);
  const [hearts, setHearts] = useState(0);
  const [focusId, setFocusId] = useState<string | null>(null);
  const [guideFor, setGuideFor] = useState<string | null>(null);
  const [motion, setMotion] = useState(true);
  const [fish, setFish] = useState(false);
  const [perch, setPerch] = useState<Perch | null>(null);
  const [tab, setTab] = useState<PanelTab>("chat");
  const [notice, setNotice] = useState<string | null>(null);
  const [brief, setBrief] = useState<{ key: string; value: PageBrief | null } | null>(null);
  const [orderMode, setOrderMode] = useState<"ai" | "rules">("ai");
  const [order, setOrder] = useState<{ key: string; value: QueueOrder | null } | null>(null);
  const agent = useBuddyAgent(open);
  const context = usePageContext();
  const contextKey = JSON.stringify(context);
  const [draft, setDraft] = useState<DraftState | null>(null);
  const [now, setNow] = useState(() => new Date());
  const launcher = useRef<HTMLButtonElement>(null);
  const recall = useRef<HTMLButtonElement>(null);
  const draftTicket = useRef(0);
  const perchTimers = useRef<number[]>([]);
  const lastFingerprint = useRef<string | null>(null);
  // The launcher is drawn into the top bar's slot (AppShell); without one it stays with the bubble.
  // undefined until looked up after the first paint, so the cat never flashes in the dock before moving to the bar.
  const [slot, setSlot] = useState<HTMLElement | null | undefined>(undefined);

  useEffect(() => {
    // Per-viewer preferences live in this browser only; read them after the first paint so server and client agree.
    const restore = window.setTimeout(() => {
      setSlot(document.getElementById(SLOT_ID));
      const local = storage("local");
      try { setHidden(local?.getItem(HIDDEN_KEY) === "1"); } catch { /* per-viewer convenience */ }
      const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
      setMotion(readPreference(local, MOTION_KEY, !reduced));
      setFish(readPreference(local, FISH_KEY, false));
      const queued = pending;
      pending = null;
      if (queued?.guide) onGuide(new CustomEvent(GUIDE_EVENT, { detail: queued.guide }));
      else if (queued) onOpen();
    }, 0);
    const timer = window.setInterval(() => setNow(new Date()), 60_000);
    const onOpen = () => { setHidden(false); setOpen(true); setBubble(null); };
    const onGuide = (event: Event) => {
      const id = (event as CustomEvent<unknown>).detail;
      if (typeof id !== "string" || !/^\d{12}$/.test(id)) return;
      setHidden(false); setGuideFor(id); setOpen(true); setBubble(null);
    };
    window.addEventListener(OPEN_EVENT, onOpen);
    window.addEventListener(GUIDE_EVENT, onGuide);
    listening = true;
    return () => { listening = false; window.clearTimeout(restore); window.clearInterval(timer); window.removeEventListener(OPEN_EVENT, onOpen); window.removeEventListener(GUIDE_EVENT, onGuide); };
  }, []);

  // What this screen shows, computed by the server from the page name and record ids; re-read when the data changes.
  const fingerprint = feed?.fingerprint ?? null;
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    readPageContext(JSON.parse(contextKey) as PageContext, controller.signal)
      .then(value => setBrief({ key: contextKey, value }))
      .catch(() => { if (!controller.signal.aborted) setBrief({ key: contextKey, value: null }); });
    return () => controller.abort();
  }, [open, contextKey, fingerprint]);

  // 비서냥 순서: asked only while the queue tab is showing, once per feed version (the server caches it too).
  const orderKey = `${scope}:${fingerprint ?? ""}`;
  const canOrder = open && !guideFor && tab === "queue" && orderMode === "ai" && (feed?.items.length ?? 0) >= 2;
  useEffect(() => {
    if (!canOrder) return;
    let live = true;
    orderQueue(scope)
      .then(value => { if (live) setOrder({ key: orderKey, value }); })
      .catch(() => { if (live) setOrder({ key: orderKey, value: null }); });
    return () => { live = false; };
  }, [canOrder, orderKey, scope]);

  // A finished run may have refreshed public data (KEV) or prepared drafts; re-read the queue cheaply.
  const lastStatus = agent.runs[agent.runs.length - 1]?.status;
  useEffect(() => { if (lastStatus === "done") void refresh(); }, [lastStatus, refresh]);

  const clearPerchTimers = useCallback(() => { perchTimers.current.forEach(id => window.clearTimeout(id)); perchTimers.current = []; }, []);
  useEffect(() => clearPerchTimers, [clearPerchTimers]);

  // Speak first: greet once per browser session, then only when something new arrives.
  useEffect(() => {
    if (!feed || feed.fingerprint === lastFingerprint.current) return;
    const speak = window.setTimeout(() => {
      lastFingerprint.current = feed.fingerprint;
      const local = storage("local");
      const session = storage("session");
      const seen = readSeen(local, scope);
      const greeted = (() => { try { return session?.getItem(GREETED_KEY) === "1"; } catch { return false; } })();
      const fresh = seen ? newItems(feed, seen) : [];
      const next = open ? null : bubbleFor(feed, fresh, !greeted);
      if (!greeted) { try { session?.setItem(GREETED_KEY, "1"); } catch { /* ignore */ } }
      if (next) {
        setBubble(next);
        if (fresh.length || !greeted) setWiggle(value => value + 1);
        // A new top item earns one hop in place; nothing else moves on its own.
        if (fresh[0]?.rank === 1) setHop(value => value + 1);
      }
      if (open || !seen) writeSeen(local, scope, feed);
    }, 0);
    return () => window.clearTimeout(speak);
  }, [feed, open, scope]);

  useEffect(() => {
    if (!bubble) return;
    const timer = window.setTimeout(() => setBubble(null), 15_000);
    return () => window.clearTimeout(timer);
  }, [bubble]);

  useEffect(() => { if (open && feed) writeSeen(storage("local"), scope, feed); }, [open, feed, scope]);

  // While perched, stay on the card's corner as the page scrolls or resizes.
  useEffect(() => {
    if (!perch || perch.phase !== "there") return;
    const follow = () => {
      const element = targetElement(perch.target);
      if (!element) return;
      const rect = element.getBoundingClientRect();
      setPerch(current => current && current.phase === "there" ? { ...current, x: rect.right - 34, y: rect.top + 1 } : current);
    };
    window.addEventListener("scroll", follow, { passive: true, capture: true });
    window.addEventListener("resize", follow);
    return () => { window.removeEventListener("scroll", follow, { capture: true }); window.removeEventListener("resize", follow); };
  }, [perch]);

  const goHome = useCallback(() => {
    clearPerchTimers();
    const home = launcher.current?.getBoundingClientRect();
    setPerch(current => current && home ? { ...current, x: home.left + home.width / 2, y: home.bottom - 4, pose: "hop", phase: "back" } : null);
    perchTimers.current.push(window.setTimeout(() => setPerch(null), HOP_MS));
  }, [clearPerchTimers]);

  useEffect(() => {
    if (!perch) return;
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") goHome(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [perch, goHome]);

  /** "어디예요?": point at the card on this page, by hopping there or by an outline pulse. */
  function showWhere(item: Pick<BuddyItem, "id" | "control">) {
    const target = buddyTargetFor(item);
    const element = targetElement(target);
    setBubble(null);
    if (!element || !target) { setFocusId(item.id); setTab("queue"); setOpen(true); return; }
    element.scrollIntoView({ block: "center", behavior: motion ? "smooth" : "auto" });
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
    if (!motion || reduced) {
      element.dataset.buddyPulse = "true";
      window.setTimeout(() => { delete element.dataset.buddyPulse; }, 4300);
      return;
    }
    clearPerchTimers();
    const home = launcher.current?.getBoundingClientRect();
    if (!home) return;
    setPerch({ itemId: item.id, target, x: home.left + home.width / 2, y: home.bottom - 4, pose: "hop", phase: "out" });
    // Let the page settle after scrolling, then one hop to the card's top-right corner.
    perchTimers.current.push(window.setTimeout(() => {
      const rect = element.getBoundingClientRect();
      setPerch(current => current ? { ...current, x: rect.right - 34, y: rect.top + 1 } : current);
      perchTimers.current.push(window.setTimeout(() => {
        setPerch(current => current ? { ...current, pose: "perch", phase: "there" } : current);
        perchTimers.current.push(window.setTimeout(goHome, PERCH_MS));
      }, HOP_MS));
    }, 380));
  }

  const mood = resolveMood({ feed, loading, error: Boolean(error), petted, now });

  const close = useCallback(() => { setOpen(false); setFocusId(null); window.setTimeout(() => launcher.current?.focus(), 0); }, []);
  const toggle = () => { if (open) close(); else { setOpen(true); setBubble(null); } };
  // Hiding removes the panel and the launcher, so focus moves to the button that brings the cat back.
  function hide() {
    setOpen(false); setBubble(null); setHidden(true); goHome();
    try { storage("local")?.setItem(HIDDEN_KEY, "1"); } catch { /* ignore */ }
    window.setTimeout(() => recall.current?.focus(), 0);
  }
  function show() {
    setHidden(false);
    try { storage("local")?.removeItem(HIDDEN_KEY); } catch { /* ignore */ }
    window.setTimeout(() => launcher.current?.focus(), 0);
  }
  function pet() {
    setPetted(true); setHearts(count => Math.min(count + 1, 3));
    window.setTimeout(() => { setPetted(false); setHearts(0); }, 2200);
  }
  function changeMotion(value: boolean) { setMotion(value); writePreference(storage("local"), MOTION_KEY, value); if (!value) goHome(); }
  function changeFish(value: boolean) { setFish(value); writePreference(storage("local"), FISH_KEY, value); }

  function ask(question: string, withContext: boolean) {
    setNotice(null);
    void agent.ask(question, withContext ? context : null);
  }

  // Only the latest request may fill the dialog; a closed dialog stays closed when a late answer lands.
  async function startDraft(kind: BuddyDraft["kind"], targetId: string) {
    const ticket = ++draftTicket.current;
    setDraft({ status: "loading" });
    try {
      const next = await draftAction(kind, targetId);
      if (draftTicket.current === ticket) setDraft({ status: "ready", draft: next });
    } catch (cause) {
      if (draftTicket.current !== ticket) return;
      setDraft({ status: "error", message: (cause as Error).message });
      // The record moved on (409) or is gone (404): reload so the list stops offering it.
      if (cause instanceof BuddyError && (cause.status === 409 || cause.status === 404)) void refresh(true);
    }
  }
  function closeDraft() {
    draftTicket.current += 1;
    setDraft(null);
  }

  if (error?.status === 401) return null;
  const count = feed ? Math.min(feed.items.length, 3) : 0;
  const alert = Boolean(feed && (feed.counts.overdue || feed.counts.failed));
  const bubbleItem = bubble?.itemId ? feed?.items.find(item => item.id === bubble.itemId) ?? null : null;
  const canPoint = Boolean(bubbleItem && targetElement(buddyTargetFor(bubbleItem)));
  const perchItem = perch ? feed?.items.find(item => item.id === perch.itemId) ?? null : null;
  const perchBox = perch ? nyangBox(perch.pose, PERCH_SIZE) : null;
  const launcherNode = hidden ? (
    <Button ref={recall} variant="outline" size="sm" className="buddy-launcher gap-1.5 text-muted-foreground" onClick={show} aria-label="비서냥 다시 부르기">
      <NyangMascot mood="sleepy" size={DOCK_SIZE - 4} decorative />
    </Button>
  ) : (
    <Button ref={launcher} variant="outline" size="sm" className="buddy-launcher gap-1.5" data-open={open || undefined}
      data-hop={hop > 0 || undefined} key={`hop-${hop}`} onClick={toggle} aria-expanded={open}
      aria-label={open ? "비서냥 닫기" : feed ? `비서냥 열기. 오늘 먼저 볼 일 ${count}건` : "비서냥 열기"}>
      {/* While the cat is out pointing at a card, its seat in the top bar stays but looks empty. */}
      <span className="buddy-launcher-cat" style={perch ? { visibility: "hidden" } : undefined}>
        <NyangMascot key={wiggle} mood={mood} size={DOCK_SIZE} decorative wiggle={wiggle > 0} />
      </span>
      {count > 0 && <span className="buddy-badge" data-alert={alert} aria-hidden="true">{count}</span>}
    </Button>
  );

  return (
    <>
      {slot ? createPortal(launcherNode, slot) : null}
      <div className="buddy-dock">
        {!open && !hidden && bubble && !perch && (
          <div className="buddy-bubble" data-tone={bubble.tone} role="status" aria-live="polite">
            <p className="buddy-bubble-text pr-5">{bubble.text}</p>
            <Button variant="ghost" size="icon-xs" className="absolute top-1.5 right-1.5" aria-label="말풍선 닫기" onClick={() => setBubble(null)}><X aria-hidden="true" /></Button>
            <div className="mt-2 flex gap-1.5">
              {canPoint && bubbleItem
                ? <Button size="xs" onClick={() => showWhere(bubbleItem)}>어디예요?</Button>
                : <Button size="xs" onClick={() => { setFocusId(bubble.itemId); setTab("queue"); setOpen(true); setBubble(null); }}>지금 볼게요</Button>}
              <Button size="xs" variant="ghost" onClick={() => setBubble(null)}>나중에</Button>
            </div>
          </div>
        )}
        {slot === null ? launcherNode : null}
      </div>
      {perch && perchBox && (
        <>
          <div className="buddy-perch" data-phase={perch.phase === "there" ? "there" : "hop"} key={`${perch.phase}-${perch.pose}`}
            style={{ left: 0, top: 0, transform: `translate(${(perch.x - perchBox.width / 2).toFixed(1)}px, ${(perch.y - perchBox.ground).toFixed(1)}px)` }}>
            <NyangMascot mood={perch.phase === "there" ? "happy" : mood} pose={perch.pose} size={PERCH_SIZE} decorative />
          </div>
          {perch.phase === "there" && (
            <div className="buddy-bubble buddy-perch-bubble" role="status" aria-live="polite"
              style={{ left: Math.max(8, perch.x - perchBox.width / 2 - 296), top: Math.max(72, perch.y - perchBox.ground + 6) }}>
              <p className="buddy-bubble-text">여기예요. {perchItem?.say ?? ""}</p>
              <div className="mt-2 flex gap-1.5">
                {perchItem?.control.id && <Button size="xs" onClick={() => { const id = perchItem.control.id; goHome(); if (id) { setGuideFor(id); setOpen(true); } }}>길잡이 열기</Button>}
                <Button size="xs" variant="ghost" onClick={goHome}>돌아가</Button>
              </div>
            </div>
          )}
        </>
      )}
      {open && (
        <BuddyPanel
          feed={feed} error={error && error.status !== 401 ? error.message : null} loading={loading} checkedAt={checkedAt} mood={mood}
          scope={scope} onScope={value => { setScope(value); setFocusId(null); setGuideFor(null); }} onRefresh={() => void refresh()}
          onClose={close} onHide={hide} onPet={pet} hearts={hearts} focusId={focusId}
          tab={tab} onTab={setTab} runs={agent.runs} agentBusy={agent.busy} agentError={agent.error} onAsk={ask}
          onNewThread={() => { setNotice(null); void agent.reset(); }} notice={notice}
          context={context} brief={brief?.key === contextKey ? brief.value : null} briefLoading={brief?.key !== contextKey}
          order={order?.key === orderKey ? order.value : null} orderLoading={canOrder && order?.key !== orderKey}
          orderMode={orderMode} onOrderMode={setOrderMode}
          onDraft={(kind, target) => void startDraft(kind, target)} onReview={next => { draftTicket.current += 1; setDraft({ status: "ready", draft: next }); }}
          guideFor={guideFor} onGuide={setGuideFor} motion={motion} onMotion={changeMotion} fish={fish} onFish={changeFish}
        />
      )}
      <BuddyDraftDialog state={draft} onClose={closeDraft}
        onApproved={message => { closeDraft(); setNotice(message); void refresh(true); }} />
    </>
  );
}
