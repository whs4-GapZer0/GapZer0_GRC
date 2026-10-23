import { z } from "zod";

/** 비서냥 API client. Every response is validated before it reaches the screen. */

const id = z.string().regex(/^\d{12}$/);
const localHref = z.string().regex(/^\/(?!\/)[^\s\\]{0,299}$/);
const cveId = z.string().regex(/^CVE-\d{4}-\d{4,7}$/);
/** Outside links are only ever https; the server upgrades them, the client refuses anything else. */
const httpsUrl = z.string().max(500).url().regex(/^https:\/\/[^\s"'<>\\]+$/);

export const draftKinds = ["issue_from_alert", "exception_from_alert", "issue_start", "retest_request", "evidence_request"] as const;
const draftKind = z.enum(draftKinds);

const action = z.discriminatedUnion("type", [
  z.object({ type: z.literal("open") }).strict(),
  z.object({ type: z.literal("guide"), target_id: id }).strict(),
  z.object({ type: z.literal("research"), cve_id: cveId }).strict(),
  z.object({ type: z.literal("draft"), draft: draftKind, target_id: id }).strict(),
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
    verified_today: z.number().int().nonnegative(),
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
  hint: z.string().max(200).optional(), optional: z.boolean().optional(),
  required_when: z.object({ field: z.string().regex(/^[a-z_]{1,40}$/), value: z.string().max(40) }).strict().optional(),
}).strict();
export const buddyDraft = z.object({
  kind: draftKind,
  title: z.string(), summary: z.string(), requires_approval: z.literal(true), can_execute: z.boolean(),
  assignee: z.object({ id: id.nullable(), display_name: z.string() }).strict(),
  control: z.object({ id, key: z.string(), title: z.string(), instance_id: id, instance_name: z.string() }).strict(),
  request: z.object({
    method: z.literal("POST"),
    path: z.string().regex(/^\/(issues|exceptions|evidence-requests)(\/\d{12}\/status-transitions)?$/),
    body: z.record(z.unknown()),
  }).strict(),
  fields: z.array(draftField).max(8), basis: z.array(z.string()).max(6), generated_at: z.string(),
}).strict();

const controlAnswer = z.object({
  id, key: z.string(), title: z.string(), instance_name: z.string(), latest_status: z.string().nullable(), latest_label: z.string(),
  completed_at: z.string().nullable(), open_issues: z.number().int(), open_alerts: z.number().int(), guidance: z.string(), href: localHref,
}).strict();
const guideSummary = z.object({
  instance_control_id: id, headline: z.string().max(300), state: z.string().max(20), label: z.string().max(20),
  first_steps: z.array(z.string().max(300)).max(3), verify: z.string().max(300),
}).strict();
export const buddyReply = z.object({
  intent: z.enum(["research", "control", "why", "due", "today", "thanks", "help"]), message: z.string(),
  kept_inside: z.array(z.string()), chips: z.array(z.string()),
  items: z.array(buddyItem).optional(), research: buddyResearch.optional(), controls: z.array(controlAnswer).optional(),
  guide: guideSummary.optional(),
  narration: z.object({ source: z.enum(["ai", "rules"]), items: z.array(z.object({ id: z.string(), why: z.string().max(120) }).strict()) }).strict().optional(),
}).strict();


/* ── 길잡이 ─────────────────────────────────────────────────────────────── */

const text = (max: number) => z.string().max(max);
const findingRow = z.object({
  source: text(200).nullable().optional(), target: text(300).nullable().optional(), summary: text(2000).nullable().optional(),
  reference: text(500).nullable().optional(), judgment: text(20).nullable().optional(), severity: text(20).nullable().optional(),
  rule_id: text(40).nullable().optional(), setup_keys: z.array(text(80)).max(12).optional(),
});
const problem = z.object({
  cause: text(30), label: text(60), explain: text(400), count: z.number().int().nonnegative(), rows: z.array(findingRow).max(8),
  sources: z.array(text(200)).max(20), setup_keys: z.array(text(80)).max(24), permissions: z.array(text(120)).max(12), rule_ids: z.array(text(40)).max(12),
});
const guideStep = z.object({ order: z.number().int(), text: text(600), origin: text(160), cause: text(30), location_key: text(90).nullable() });
const pointer = z.object({
  type: z.enum(["repo", "drive", "external", "grc_setting"]),
  path: text(200).optional(), class: text(80).optional(), construct: text(120).optional(), property: text(80).optional(),
  file: text(120).optional(), tab: text(80).optional(), columns: z.array(text(80)).max(12).optional(),
  system: text(60).optional(), screen: text(160).optional(), item: text(160).optional(),
  store: text(60).optional(), keys: z.array(text(80)).max(12).optional(),
});
export const fixKinds = ["iac", "app_ci", "repo_governance", "ledger", "external", "grc_setting", "procedure"] as const;
const fixLocation = z.object({
  location_key: text(90), control_key: text(20), kind: z.enum(fixKinds), kind_label: text(40), title: text(80), change: text(240),
  pointer, match: z.object({ source: text(200).optional(), cause: text(30).optional(), rule_id: text(200).optional() }).optional(),
  route: text(160).nullable().optional(), asset: text(8).nullable().optional(), note: text(240).nullable().optional(),
  confidence: text(20).nullable().optional(), origin: z.enum(["default", "instance"]), version: z.number().int().nonnegative(),
  repo: z.object({ name: text(80), url: httpsUrl, commit: z.string().regex(/^[0-9a-f]{7,40}$/) }).nullable().optional(),
  updated_by: text(120).nullable().optional(), updated_at: z.string().nullable().optional(),
});
const reference = z.discriminatedUnion("type", [
  z.object({ type: z.literal("isms_p"), id: text(12), title: text(120) }),
  z.object({ type: z.literal("public_id"), kind: z.enum(["cve", "ghsa", "cwe", "prowler"]), id: text(140), lookup: z.boolean() }),
  z.object({ type: z.literal("link"), label: text(120), url: httpsUrl }),
]);
const guideAction = z.object({ type: z.literal("draft"), draft: draftKind, target_id: id });
/** 용어 풀이: from the curated glossary, the reviewed cause texts or the GapZer0 Guideline terms page; never written by a model. */
const term = z.object({ id: text(120), term: text(160), plain: text(500), url: httpsUrl.optional() }).strict();

export const buddyGuide = z.object({
  instance_control_id: id,
  control: z.object({ id, key: text(20), title: text(300), domain: text(120), instance_id: id, instance_name: text(300) }),
  status: z.object({
    state: text(20), label: text(20), operational_state: text(40).nullable().optional(), judged_at: z.string().nullable(),
    collection_mode: text(40).nullable().optional(), assignee: z.object({ id: id.nullable(), display_name: text(120) }),
    can_execute: z.boolean(), findings_indexed: z.boolean().nullable(), omitted_count: z.number().int().nonnegative(),
  }),
  headline: text(400), terms: z.array(term).max(8).optional(), problems: z.array(problem).max(17), steps: z.array(guideStep).max(12),
  verify: z.object({ text: text(400), how: z.enum(["collection", "reupload", "checklist", "retest", "evidence"]), next_collection_at: z.string().nullable() }),
  fix_locations: z.array(fixLocation).max(40),
  criteria: z.array(z.object({ text: text(2000), origin: text(30), rule_id: text(80).nullable(), violated: z.boolean() })).max(40),
  why_it_matters: text(2000), common_reasons: z.array(text(400)).max(12), impact: text(600).nullable().optional(),
  prerequisites: z.array(text(400)).max(12), never: z.array(text(400)).max(12),
  references: z.array(reference).max(30), actions: z.array(guideAction).max(4), change_note: text(4000),
  guideline: z.object({
    url: httpsUrl, name: text(200), objective: text(700), when: text(500), owner: text(300),
    implementation: z.array(z.object({ title: text(160), text: text(1000) })).max(12), evidence: z.array(text(400)).max(14),
    laws: z.array(z.object({ text: text(400), links: z.array(z.object({ label: text(200), url: httpsUrl })).max(3) })).max(8),
    commit: text(40),
  }).nullable().optional(),
  freshness: z.object({ generated_at: z.string(), playbook_version: text(80), seed_commit: text(40).nullable().optional(), unavailable_sources: z.array(text(40)) }),
});

export const buddyReference = z.object({
  kind: z.enum(["cve", "ghsa", "cwe", "prowler"]).nullable(), id: text(140).nullable(),
  status: z.enum(["fresh", "cached", "fixture", "disabled", "rate_limited", "unavailable", "not_found", "blocked", "no_identifier"]),
  message: text(300).optional(), source_label: text(40).optional(), source: text(20).optional(), fetched_at: z.string().optional(),
  outbound: z.object({ host: z.enum(["services.nvd.nist.gov", "api.osv.dev", "cwe-api.mitre.org", "hub.prowler.com"]), sent: text(200) }).nullable().optional(),
  title: text(400).optional(), summary: z.union([text(1300), z.record(z.unknown())]).optional(), severity: text(20).nullable().optional(),
  steps: z.array(z.union([text(400), step])).max(12).optional(), recommendation: text(900).optional(), cli: text(300).optional(), iac: text(1600).optional(),
  links: z.array(httpsUrl).max(6).optional(), page: httpsUrl.optional(), attribution: text(60).optional(), isms_p_mapped: z.boolean().optional(),
  aliases: z.array(cveId).max(3).optional(), references: z.array(z.object({ url: httpsUrl, host: z.string(), tags: z.array(z.string()) })).optional(),
});

export const buddyPolish = z.object({
  instance_control_id: id, source: z.enum(["ai", "rules"]), message: text(200).optional(),
  steps: z.array(z.object({ order: z.number().int(), text: text(600), original: text(600), polished: z.boolean(), origin: text(160) })).max(12),
});

export type BuddyGuide = z.infer<typeof buddyGuide>;
export type BuddyFixLocation = z.infer<typeof fixLocation>;
export type BuddyGuideReference = z.infer<typeof reference>;
export type BuddyReference = z.infer<typeof buddyReference>;
export type BuddyPolish = z.infer<typeof buddyPolish>;
export type FixLocationInput = {
  location_key?: string; base_version: number; status?: "active" | "retired"; kind?: BuddyFixLocation["kind"];
  title?: string; change?: string; route?: string; asset?: string; note?: string;
  pointer?: Record<string, string | string[]>; match?: { source?: string; cause?: string; rule_id?: string };
};

/* ── 에이전트 ───────────────────────────────────────────────────────────── */

const source = z.union([
  z.object({ label: text(200), url: httpsUrl }).strict(),
  z.object({ label: text(200), href: localHref }).strict(),
]);
const agentStep = z.object({
  ordinal: z.number().int().nonnegative(), kind: z.enum(["plan", "tool", "answer", "note"]), label: text(300),
  tool: z.string().regex(/^[a-z_]{2,40}$/).nullable(), sources: z.array(source).max(10), error: z.boolean(), plan: z.array(text(80)).max(6),
});
const agentAnswer = z.object({
  text: text(2000), citations: z.array(source).max(8), proposals: z.array(buddyDraft).max(3), follow_ups: z.array(text(80)).max(4),
  mode: z.enum(["llm", "rules"]), note: text(200), focus: z.array(text(20)).max(8), terms: z.array(term).max(6).optional(),
});
export const agentRun = z.object({
  run_id: z.string().regex(/^run_[0-9a-f]{20}$/), thread_id: z.string().regex(/^thr_[0-9a-f]{20}$/), question: text(600),
  status: z.enum(["running", "done", "failed"]), mode: z.enum(["llm", "rules"]), page: text(30), steps: z.array(agentStep).max(41),
  answer: agentAnswer.nullable(), created_at: z.string(), finished_at: z.string().nullable(),
});
export const agentThread = z.object({ thread_id: z.string().regex(/^thr_[0-9a-f]{20}$/), runs: z.array(agentRun).max(12) });
export const pageBrief = z.object({
  page: text(30), title: text(200), context: z.record(z.unknown()),
  facts: z.array(z.object({ text: text(220), tone: z.enum(["neutral", "fail", "pending"]), href: localHref.nullable() })).max(8),
  records: z.record(z.unknown()), suggestions: z.array(text(80)).max(6), sources: z.array(z.object({ label: text(200), url: httpsUrl })).max(6),
});
export const queueOrder = z.object({
  source: z.enum(["ai", "rules"]), order: z.array(z.object({ id: text(80), why: text(160), rule_rank: z.number().int().positive() })).max(10),
  first: z.object({ id: text(80), action: z.string().regex(/^(guide|open|draft:[a-z_]{3,40})$/), why: text(200) }).nullable(),
  fingerprint: z.string().nullable(), message: text(200),
});

export type AgentRun = z.infer<typeof agentRun>;
export type BuddyTerm = z.infer<typeof term>;
export type AgentStep = z.infer<typeof agentStep>;
export type AgentSource = z.infer<typeof source>;
export type AgentThread = z.infer<typeof agentThread>;
export type PageBrief = z.infer<typeof pageBrief>;
export type QueueOrder = z.infer<typeof queueOrder>;
export type PageContext = {
  page: "overview" | "control" | "instance" | "instances" | "evidence" | "audit_package" | "internal_management" | "improvements" | "catalog" | "catalog_control" | "other";
  instance_control_id?: string; instance_id?: string; evidence_id?: string; issue_id?: string; release_id?: string; control_key?: string; tab?: string; title?: string;
};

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

const controlPath = (instanceControlId: string) => {
  if (!/^\d{12}$/.test(instanceControlId)) throw new BuddyError(404, "통제 항목을 찾지 못했어요.");
  return `/buddy/guide/${instanceControlId}`;
};

export async function fetchGuide(instanceControlId: string, signal?: AbortSignal): Promise<BuddyGuide> {
  return parse(buddyGuide, await call(controlPath(instanceControlId), { signal }));
}

/** 쉬운 말로 보기: reviewed standard steps reworded; the rules text when AI is off or unsure. */
export async function polishGuide(instanceControlId: string): Promise<BuddyPolish> {
  return parse(buddyPolish, await call(`${controlPath(instanceControlId)}/polish`, jsonPost({}), 30_000));
}

export async function lookupReference(kind: NonNullable<BuddyReference["kind"]>, identifier: string): Promise<BuddyReference> {
  return parse(buddyReference, await call("/buddy/references", jsonPost({ id: `${kind}:${identifier}` })));
}

export async function saveFixLocation(instanceControlId: string, body: FixLocationInput, idempotencyKey: string): Promise<{ location_key: string; version: number; status: string }> {
  const init = jsonPost(body);
  init.headers = { ...(init.headers as Record<string, string>), "Idempotency-Key": idempotencyKey };
  const saved = await call(`${controlPath(instanceControlId)}/fix-locations`, init);
  return parse(z.object({ instance_control_id: id, location_key: text(90), version: z.number().int(), status: z.enum(["active", "retired"]) }).strict(), saved);
}

export async function startAgentRun(question: string, context: PageContext | null, threadId: string | null): Promise<{ run_id: string; thread_id: string }> {
  const text = question.trim();
  if (!text || text.length > 500) throw new BuddyError(422, "질문은 500자 안으로 적어 주세요.");
  const body: Record<string, unknown> = { question: text, context: context ?? { page: "other" } };
  if (threadId) body.thread_id = threadId;
  const started = await call("/buddy/agent/runs", jsonPost(body));
  return parse(z.object({ run_id: z.string().regex(/^run_[0-9a-f]{20}$/), thread_id: z.string().regex(/^thr_[0-9a-f]{20}$/), status: z.literal("running") }).strict(), started);
}

export async function getAgentRun(runId: string, signal?: AbortSignal): Promise<AgentRun> {
  if (!/^run_[0-9a-f]{20}$/.test(runId)) throw new BuddyError(404, "요청을 찾지 못했어요.");
  return parse(agentRun, await call(`/buddy/agent/runs/${runId}`, { signal }));
}

export async function getAgentThread(): Promise<AgentThread> {
  return parse(agentThread, await call("/buddy/agent/thread"));
}

export async function newAgentThread(): Promise<AgentThread> {
  return parse(agentThread, await call("/buddy/agent/thread", jsonPost({})));
}

export async function readPageContext(context: PageContext, signal?: AbortSignal): Promise<PageBrief> {
  return parse(pageBrief, await call("/buddy/page-context", { ...jsonPost({ context }), signal }));
}

export async function orderQueue(scope: BuddyScope): Promise<QueueOrder> {
  return parse(queueOrder, await call("/buddy/queue/order", jsonPost({ scope }), 30_000));
}
