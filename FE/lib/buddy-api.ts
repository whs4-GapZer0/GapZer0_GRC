import { z } from "zod";

/** 비서냥 API client. Every response is validated before it reaches the screen. */

const id = z.string().regex(/^\d{12}$/);
const localHref = z.string().regex(/^\/(?!\/)[^\s\\]{0,299}$/);
const cveId = z.string().regex(/^CVE-\d{4}-\d{4,7}$/);
/** Outside links are only ever https; the server upgrades them, the client refuses anything else. */
const httpsUrl = z.string().max(500).url().regex(/^https:\/\/[^\s"'<>\\]+$/);

const action = z.discriminatedUnion("type", [
  z.object({ type: z.literal("open") }).strict(),
  z.object({ type: z.literal("research"), cve_id: cveId }).strict(),
  z.object({ type: z.literal("draft"), draft: z.enum(["issue_from_alert", "issue_start", "retest_request", "evidence_request"]), target_id: id }).strict(),
]);

export const buddyItem = z.object({
  id: z.string().max(80), rank: z.number().int().positive(), kind: z.string().max(40), kind_label: z.string().max(40),
  score: z.number(), reasons: z.array(z.string().max(40)).max(5), say: z.string().max(200),
  subject_type: z.string().max(20), subject_id: z.string().max(40), title: z.string().max(200),
  status: z.string().nullable(), severity: z.enum(["critical", "high", "medium", "low"]).nullable(),
  control: z.object({ id: id.nullable(), key: z.string().max(20), title: z.string().max(300), instance_id: id.nullable(), instance_name: z.string().max(300) }).strict(),
  due_at: z.string().nullable(), since_at: z.string().nullable(),
  assigned_to_me: z.boolean(), can_execute: z.boolean(), record_version: z.number().int().nullable(),
  cve_ids: z.array(cveId).max(5), href: localHref, actions: z.array(action).max(4),
}).strict();

const counts = z.object({
  overdue: z.number().int().nonnegative(), failed: z.number().int().nonnegative(), retest: z.number().int().nonnegative(),
  soon: z.number().int().nonnegative(), review: z.number().int().nonnegative(), pending: z.number().int().nonnegative(),
  total: z.number().int().nonnegative(),
}).strict();

export const buddyFeed = z.object({
  scope: z.enum(["mine", "all"]), data_as_of: z.string(), display_name: z.string(),
  mood: z.enum(["happy", "normal", "worried", "sweat"]), headline: z.string(), top_line: z.string(),
  counts, items: z.array(buddyItem).max(10),
  effect: z.object({
    fail_to_pass_days: z.number().nullable(), fail_to_pass_closed: z.number().int(), still_failing: z.number().int(),
    overdue: z.number().int(), blocked_outbound: z.number().int(), redacted_inbound: z.number().int(), window_days: z.number().int(),
  }).strict(),
  unavailable_sources: z.array(z.string()), fingerprint: z.string().regex(/^[0-9a-f]{32}$/),
}).strict();

const step = z.object({ order: z.number().int(), text: z.string().max(400), source: z.object({ url: httpsUrl, label: z.string().max(40) }).strict().nullable() }).strict();
export const buddyResearch = z.object({
  status: z.enum(["fresh", "cached", "fixture", "disabled", "rate_limited", "unavailable", "not_found", "blocked", "no_identifier"]),
  cve_id: cveId.nullable(), source: z.enum(["nvd", "fixture"]).optional(), fetched_at: z.string().optional(),
  stripped: z.array(z.string()), message: z.string().optional(),
  outbound: z.object({ host: z.literal("services.nvd.nist.gov"), sent: z.string().regex(/^cveId=CVE-\d{4}-\d{4,7}$/) }).strict().nullable().optional(),
  inbound_redactions: z.array(z.string()).optional(), published: z.string().nullable().optional(),
  summary: z.object({
    description: z.string().max(1300).optional(), score: z.number().nullable().optional(), severity: z.string().nullable().optional(),
    vector: z.string().nullable().optional(), cwe: z.array(z.string()).optional(),
    kev: z.object({ added: z.string(), due: z.string().nullable(), action: z.string(), name: z.string() }).strict().nullable().optional(),
  }).strict().optional(),
  affected: z.array(z.object({ product: z.string(), versions: z.array(z.string()), ranges: z.array(z.string()), fixed: z.array(z.string()) }).strict()).optional(),
  references: z.array(z.object({ url: httpsUrl, host: z.string(), tags: z.array(z.string()) }).strict()).optional(),
  steps: z.array(step).optional(),
}).strict();

const draftField = z.object({
  name: z.string().regex(/^[a-z_]{1,40}$/), label: z.string().max(40), type: z.enum(["text", "textarea", "date", "select"]),
  value: z.string().max(10000), max: z.number().int().optional(),
  options: z.array(z.object({ value: z.string(), label: z.string() }).strict()).optional(),
}).strict();
export const buddyDraft = z.object({
  kind: z.enum(["issue_from_alert", "issue_start", "retest_request", "evidence_request"]),
  title: z.string(), summary: z.string(), requires_approval: z.literal(true), can_execute: z.boolean(),
  assignee: z.object({ id: id.nullable(), display_name: z.string() }).strict(),
  control: z.object({ id, key: z.string(), title: z.string(), instance_id: id, instance_name: z.string() }).strict(),
  request: z.object({
    method: z.literal("POST"),
    path: z.string().regex(/^\/(issues|evidence-requests)(\/\d{12}\/status-transitions)?$/),
    body: z.record(z.unknown()),
  }).strict(),
  fields: z.array(draftField).max(8), basis: z.array(z.string()).max(6), generated_at: z.string(),
}).strict();

const controlAnswer = z.object({
  id, key: z.string(), title: z.string(), instance_name: z.string(), latest_status: z.string().nullable(), latest_label: z.string(),
  completed_at: z.string().nullable(), open_issues: z.number().int(), open_alerts: z.number().int(), guidance: z.string(), href: localHref,
}).strict();
export const buddyReply = z.object({
  intent: z.enum(["research", "control", "why", "due", "today", "thanks", "help"]), message: z.string(),
  kept_inside: z.array(z.string()), chips: z.array(z.string()),
  items: z.array(buddyItem).optional(), research: buddyResearch.optional(), controls: z.array(controlAnswer).optional(),
  narration: z.object({ source: z.enum(["ai", "rules"]), items: z.array(z.object({ id: z.string(), why: z.string().max(120) }).strict()) }).strict().optional(),
}).strict();

export type BuddyFeed = z.infer<typeof buddyFeed>;
export type BuddyItem = z.infer<typeof buddyItem>;
export type BuddyResearch = z.infer<typeof buddyResearch>;
export type BuddyDraft = z.infer<typeof buddyDraft>;
export type BuddyReply = z.infer<typeof buddyReply>;
export type BuddyScope = BuddyFeed["scope"];

export class BuddyError extends Error {
  status: number;
  constructor(status: number, message: string) { super(message); this.name = "BuddyError"; this.status = status; }
}

const statusMessages: Record<number, string> = {
  401: "다시 로그인하면 이어서 챙길게요.", 403: "이 화면에서는 요청할 수 없어요.", 404: "대상을 찾지 못했어요.",
  409: "그사이 상태가 바뀌었어요. 새로고침해 볼게요.", 422: "요청 형식을 확인해 주세요.", 503: "운영 DB를 읽지 못했어요. 잠시 뒤 다시 볼게요.",
};

async function readJson(response: Response) {
  try { return await response.json(); } catch { return null; }
}

async function call(path: string, init: RequestInit = {}, timeout = 20_000): Promise<unknown> {
  let response: Response;
  try {
    response = await fetch("/api/v1" + path, { credentials: "same-origin", cache: "no-store", ...init, signal: init.signal ?? AbortSignal.timeout(timeout) });
  } catch {
    throw new BuddyError(0, "서버에 연결하지 못했어요. 잠시 뒤 다시 볼게요.");
  }
  if (!response.ok) {
    const problem = await readJson(response) as { detail?: unknown } | null;
    const detail = typeof problem?.detail === "string" && problem.detail.length < 160 ? problem.detail : "";
    throw new BuddyError(response.status, detail || statusMessages[response.status] || "요청을 마치지 못했어요.");
  }
  return readJson(response);
}

function parse<T>(schema: z.ZodType<T>, payload: unknown): T {
  const parsed = schema.safeParse(payload);
  if (!parsed.success) throw new BuddyError(502, "받은 응답을 확인하지 못해 보여 드리지 않아요.");
  return parsed.data;
}

export type FeedResult = { changed: false } | { changed: true; feed: BuddyFeed; etag: string | null };

/** Conditional GET: an unchanged feed costs the server one 304 without a body. */
export async function fetchBuddyFeed(scope: BuddyScope, etag: string | null, signal?: AbortSignal): Promise<FeedResult> {
  let response: Response;
  try {
    response = await fetch(`/api/v1/buddy/feed?scope=${scope}`, {
      credentials: "same-origin", cache: "no-store", headers: etag ? { "If-None-Match": etag } : {},
      signal: signal ?? AbortSignal.timeout(15_000),
    });
  } catch (cause) {
    if ((cause as Error)?.name === "AbortError" && signal?.aborted) throw cause;
    throw new BuddyError(0, "서버에 연결하지 못했어요. 잠시 뒤 다시 볼게요.");
  }
  if (response.status === 304) return { changed: false };
  if (!response.ok) {
    const problem = await readJson(response) as { detail?: unknown } | null;
    throw new BuddyError(response.status, typeof problem?.detail === "string" ? problem.detail : statusMessages[response.status] ?? "피드를 불러오지 못했어요.");
  }
  return { changed: true, feed: parse(buddyFeed, await readJson(response)), etag: response.headers.get("ETag") };
}

const jsonPost = (body: unknown): RequestInit => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export async function askBuddy(question: string): Promise<BuddyReply> {
  const text = question.trim();
  if (!text || text.length > 500) throw new BuddyError(422, "질문은 500자 안으로 적어 주세요.");
  return parse(buddyReply, await call("/buddy/ask", jsonPost({ question: text })));
}

export async function researchCve(query: string): Promise<BuddyResearch> {
  return parse(buddyResearch, await call("/buddy/research", jsonPost({ query })));
}

export async function draftAction(kind: BuddyDraft["kind"], targetId: string): Promise<BuddyDraft> {
  if (!/^\d{12}$/.test(targetId)) throw new BuddyError(404, "초안을 만들 대상을 찾지 못했어요.");
  return parse(buddyDraft, await call("/buddy/drafts", jsonPost({ kind, target_id: targetId })));
}
