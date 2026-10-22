import type { BuddyDraft, BuddyFeed, BuddyItem } from "./buddy-api";

/** Pure view rules for 비서냥: mood, what to announce, and draft bodies. */

export type Mood = "happy" | "normal" | "worried" | "sweat" | "thinking" | "sleepy" | "love" | "confused";

export const moodLabels: Record<Mood, string> = {
  happy: "기분 좋은 표정", normal: "기본 표정", worried: "걱정하는 표정", sweat: "식은땀 흘리는 표정",
  thinking: "생각하는 표정", sleepy: "조는 표정", love: "골골거리는 표정", confused: "갸웃하는 표정",
};

export function seoulHour(now: Date): number {
  return Number(new Intl.DateTimeFormat("en-US", { hour: "numeric", hourCycle: "h23", timeZone: "Asia/Seoul" }).format(now));
}

/** What the cat looks like right now. Data beats time of day; a pet beats everything for a moment. */
export function resolveMood(input: { feed: BuddyFeed | null; loading: boolean; error: boolean; petted: boolean; now: Date }): Mood {
  if (input.petted) return "love";
  if (input.error && !input.feed) return "confused";
  if (input.loading && !input.feed) return "thinking";
  const mood = input.feed?.mood ?? "normal";
  const hour = seoulHour(input.now);
  if ((hour >= 22 || hour < 7) && (mood === "happy" || mood === "normal")) return "sleepy";
  return mood;
}

/** Items that were not in the feed the person last saw. */
export function newItems(feed: BuddyFeed, seen: ReadonlySet<string>): BuddyItem[] {
  return feed.items.filter(item => !seen.has(item.id));
}

export type Bubble = { text: string; tone: "alert" | "calm"; itemId: string | null };

/**
 * The one line the cat says unprompted. First visit: the headline. Later: only when
 * something new appeared, and the most important new thing is named.
 */
export function bubbleFor(feed: BuddyFeed, fresh: BuddyItem[], firstVisit: boolean): Bubble | null {
  if (firstVisit) {
    const top = feed.items[0];
    return { text: top ? `${feed.headline} ${top.say}` : feed.headline, tone: top && (feed.counts.overdue || feed.counts.failed) ? "alert" : "calm", itemId: top?.id ?? null };
  }
  if (!fresh.length) return null;
  const top = fresh[0];
  const rankText = top.rank <= 3 ? "오늘 할 일에 새로 들어온 게 있어요." : "새로 챙길 일이 생겼어요.";
  return { text: `${rankText} ${top.say}`, tone: top.rank <= 3 ? "alert" : "calm", itemId: top.id };
}

export type StatBar = { key: keyof BuddyFeed["counts"]; label: string; value: number; tone: "fail" | "pending" | "teal" | "neutral" };

export function statBars(counts: BuddyFeed["counts"]): StatBar[] {
  return [
    { key: "overdue", label: "기한 초과", value: counts.overdue, tone: "fail" },
    { key: "failed", label: "판정 기다리는 실패", value: counts.failed, tone: "pending" },
    { key: "retest", label: "재시험 대기", value: counts.retest, tone: "teal" },
    { key: "soon", label: "기한·만료 임박", value: counts.soon, tone: "neutral" },
  ];
}

/** Width of a stat bar: five or more fills it, zero shows an empty track. */
export function barWidth(value: number): number {
  return Math.min(100, Math.round((Math.min(value, 5) / 5) * 100));
}

export function dueLabel(iso: string | null, now = new Date()): string | null {
  if (!iso) return null;
  const due = new Date(iso);
  if (Number.isNaN(due.getTime())) return null;
  const date = new Intl.DateTimeFormat("ko-KR", { month: "long", day: "numeric", timeZone: "Asia/Seoul" }).format(due);
  return due < now ? `${date} 기한 지남` : `${date}까지`;
}

const seoulDate = /^\d{4}-\d{2}-\d{2}$/;

/** Apply the person's edits to a draft body. Dates are end of that Seoul day. */
export function draftBody(draft: BuddyDraft, values: Record<string, string>): Record<string, unknown> {
  const body: Record<string, unknown> = { ...draft.request.body };
  for (const field of draft.fields) {
    const value = values[field.name] ?? field.value;
    if (field.type === "date") {
      if (!seoulDate.test(value)) throw new Error(`${field.label}을 날짜로 입력해 주세요.`);
      body[field.name] = new Date(`${value}T23:59:59+09:00`).toISOString();
    } else if (field.type === "select") {
      if (!field.options?.some(option => option.value === value)) throw new Error(`${field.label}을 목록에서 골라 주세요.`);
      body[field.name] = value;
    } else {
      const text = value.trim();
      if (!text) throw new Error(`${field.label}을 비워 둘 수 없어요.`);
      if (field.max && text.length > field.max) throw new Error(`${field.label}은 ${field.max}자 이하로 적어 주세요.`);
      body[field.name] = text;
    }
  }
  return body;
}

export const draftLabels: Record<BuddyDraft["kind"], string> = {
  issue_from_alert: "개선과제 초안", issue_start: "조치 시작 초안", retest_request: "재시험 요청 초안", evidence_request: "증적 요청 초안",
};

/** 을/를 by the last syllable's final consonant: "개선과제를", "조치 시작을". */
export function objectParticle(word: string): string {
  const code = word.trim().charCodeAt(word.trim().length - 1) - 0xac00;
  if (code < 0 || code > 11171) return "을(를)";
  return code % 28 === 0 ? "를" : "을";
}

/** What the cat says after an approved draft was registered. */
export function approvedMessage(kind: BuddyDraft["kind"]): string {
  const name = draftLabels[kind].replace(" 초안", "");
  return `${name}${objectParticle(name)} 등록했어요. 다음 확인 때 목록에 반영할게요.`;
}

export const POLL_MS = 30_000;
export const SEEN_KEY = "gapzero.buddy.seen.v1";
export const HIDDEN_KEY = "gapzero.buddy.hidden.v1";

export function readSeen(storage: Pick<Storage, "getItem"> | null, scopeKey: string): Set<string> | null {
  try {
    const raw = storage?.getItem(`${SEEN_KEY}:${scopeKey}`);
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed) ? new Set(parsed.filter((value): value is string => typeof value === "string").slice(0, 50)) : null;
  } catch { return null; }
}

export function writeSeen(storage: Pick<Storage, "setItem"> | null, scopeKey: string, feed: BuddyFeed): void {
  try { storage?.setItem(`${SEEN_KEY}:${scopeKey}`, JSON.stringify(feed.items.map(item => item.id).slice(0, 50))); } catch { /* per-viewer convenience only */ }
}
