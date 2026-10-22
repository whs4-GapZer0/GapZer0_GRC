"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { NyangMascot } from "@/components/buddy/nyang-mascot";
import { BuddyPanel, type ChatEntry } from "@/components/buddy/buddy-panel";
import { BuddyDraftDialog, type DraftState } from "@/components/buddy/buddy-draft-dialog";
import { useBuddyFeed } from "@/hooks/use-buddy-feed";
import { askBuddy, BuddyError, draftAction, type BuddyDraft, type BuddyScope } from "@/lib/buddy-api";
import { bubbleFor, HIDDEN_KEY, newItems, readSeen, resolveMood, writeSeen, type Bubble } from "@/lib/buddy-model";

const GREETED_KEY = "gapzero.buddy.greeted.v1";
const OPEN_EVENT = "biseo-nyang:open";

function storage(kind: "local" | "session"): Storage | null {
  try { return kind === "local" ? window.localStorage : window.sessionStorage; } catch { return null; }
}

/** Open the companion from anywhere, e.g. the dashboard's AI button. */
export function openBiseoNyang() {
  window.dispatchEvent(new Event(OPEN_EVENT));
}

/**
 * The resident companion: sits in the corner of every page, watches the feed,
 * speaks first when something new needs the signed-in person, and opens into
 * a docked panel with today's top three, guarded research, drafts and chat.
 */
export function BiseoNyang() {
  const [scope, setScope] = useState<BuddyScope>("mine");
  const { feed, loading, error, checkedAt, refresh } = useBuddyFeed(scope);
  const [open, setOpen] = useState(false);
  const [hidden, setHidden] = useState(false);
  const [bubble, setBubble] = useState<Bubble | null>(null);
  const [wiggle, setWiggle] = useState(0);
  const [petted, setPetted] = useState(false);
  const [hearts, setHearts] = useState(0);
  const [focusId, setFocusId] = useState<string | null>(null);
  const [chat, setChat] = useState<ChatEntry[]>([{ id: "hello", role: "nyang", text: "궁금한 통제 번호나 CVE 번호를 물어보세요. 오늘 할 일부터 정리해 드릴 수도 있어요." }]);
  const [asking, setAsking] = useState(false);
  const [draft, setDraft] = useState<DraftState | null>(null);
  const [now, setNow] = useState(() => new Date());
  const launcher = useRef<HTMLButtonElement>(null);
  const recall = useRef<HTMLButtonElement>(null);
  const draftTicket = useRef(0);
  const lastFingerprint = useRef<string | null>(null);

  useEffect(() => {
    try { setHidden(storage("local")?.getItem(HIDDEN_KEY) === "1"); } catch { /* per-viewer convenience */ }
    const timer = window.setInterval(() => setNow(new Date()), 60_000);
    const onOpen = () => { setHidden(false); setOpen(true); setBubble(null); };
    window.addEventListener(OPEN_EVENT, onOpen);
    return () => { window.clearInterval(timer); window.removeEventListener(OPEN_EVENT, onOpen); };
  }, []);

  // Speak first: greet once per browser session, then only when something new arrives.
  useEffect(() => {
    if (!feed || feed.fingerprint === lastFingerprint.current) return;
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
    }
    if (open || !seen) writeSeen(local, scope, feed);
  }, [feed, open, scope]);

  useEffect(() => {
    if (!bubble) return;
    const timer = window.setTimeout(() => setBubble(null), 15_000);
    return () => window.clearTimeout(timer);
  }, [bubble]);

  useEffect(() => { if (open && feed) writeSeen(storage("local"), scope, feed); }, [open, feed, scope]);

  const mood = resolveMood({ feed, loading, error: Boolean(error), petted, now });

  const close = useCallback(() => { setOpen(false); setFocusId(null); window.setTimeout(() => launcher.current?.focus(), 0); }, []);
  // Hiding removes the panel and the launcher, so focus moves to the button that brings the cat back.
  function hide() {
    setOpen(false); setBubble(null); setHidden(true);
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

  async function ask(question: string) {
    const pendingId = crypto.randomUUID();
    setChat(entries => [...entries, { id: crypto.randomUUID(), role: "me", text: question }, { id: pendingId, role: "nyang", text: "", pending: true }]);
    setAsking(true);
    try {
      const reply = await askBuddy(question);
      setChat(entries => entries.map(entry => entry.id === pendingId ? { id: pendingId, role: "nyang", text: reply.message, reply } : entry));
      if (reply.research?.status === "fresh") void refresh(true);
    } catch (cause) {
      setChat(entries => entries.map(entry => entry.id === pendingId ? { id: pendingId, role: "nyang", text: (cause as Error).message } : entry));
    } finally {
      setAsking(false);
    }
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

  return (
    <>
      <div className="buddy-dock">
        {!open && !hidden && bubble && (
          <div className="buddy-bubble" data-tone={bubble.tone} role="status" aria-live="polite">
            <p className="buddy-bubble-text pr-5">{bubble.text}</p>
            <Button variant="ghost" size="icon-xs" className="absolute top-1.5 right-1.5" aria-label="말풍선 닫기" onClick={() => setBubble(null)}><X aria-hidden="true" /></Button>
            <div className="mt-2 flex gap-1.5">
              <Button size="xs" onClick={() => { setFocusId(bubble.itemId); setOpen(true); setBubble(null); }}>지금 볼게요</Button>
              <Button size="xs" variant="ghost" onClick={() => setBubble(null)}>나중에</Button>
            </div>
          </div>
        )}
        {hidden ? (
          <Button ref={recall} variant="outline" size="sm" className="rounded-full shadow-sm" onClick={show} aria-label="비서냥 다시 부르기">
            <NyangMascot mood="sleepy" size={22} decorative />비서냥
          </Button>
        ) : !open && (
          <Button ref={launcher} variant="ghost" className="buddy-launcher" onClick={() => { setOpen(true); setBubble(null); }}
            aria-label={feed ? `비서냥 열기. 오늘 먼저 볼 일 ${count}건` : "비서냥 열기"}>
            <NyangMascot key={wiggle} mood={mood} size={76} decorative wiggle={wiggle > 0} />
            {count > 0 && <span className="buddy-badge" data-alert={alert} aria-hidden="true">{count}</span>}
          </Button>
        )}
      </div>
      {open && (
        <BuddyPanel
          feed={feed} error={error && error.status !== 401 ? error.message : null} loading={loading} checkedAt={checkedAt} mood={mood}
          scope={scope} onScope={value => { setScope(value); setFocusId(null); }} onRefresh={() => void refresh()}
          onClose={close} onHide={hide} onPet={pet} hearts={hearts} focusId={focusId}
          chat={chat} onAsk={question => void ask(question)} asking={asking} onDraft={(kind, target) => void startDraft(kind, target)}
        />
      )}
      <BuddyDraftDialog state={draft} onClose={closeDraft}
        onApproved={message => { closeDraft(); setChat(entries => [...entries, { id: crypto.randomUUID(), role: "nyang", text: message }]); void refresh(true); }} />
    </>
  );
}
