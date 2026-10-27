import { z } from "zod";

/** 연동 설정 API client. Every response is validated before it reaches the screen; secrets are only ever sent, never received. */

export const systemIds = ["aws", "entra", "github", "wazuh", "google_drive", "netbox", "scanner_reports", "aws_backup", "dependency_track",
  "osm", "scorecard", "azure_backup", "thingsboard"] as const;
export type SystemId = (typeof systemIds)[number];
const systemId = z.enum(systemIds);
const httpsUrl = z.string().max(4000).regex(/^https:\/\/[^\s"'<>\\]+$/);
const when = z.string().max(40);

const statusSchema = z.object({
  code: z.enum(["connected", "partial", "missing"]), label: z.string().max(40),
  missing: z.array(z.string().max(80)).max(40), env_overrides: z.array(z.string().max(80)).max(80),
}).strict();
const eventSummary = z.object({ outcome: z.enum(["ok", "warn", "fail"]).nullable(), at: when.nullable(), actor: z.string().max(200) }).strict();

export const connectionCard = z.object({
  id: systemId, name: z.string().max(80), technical: z.string().max(120), summary: z.string().max(300), order: z.number().int(),
  needs: z.array(systemId).max(5), status: statusSchema, controls: z.array(z.string().max(20)).max(40), control_count: z.number().int().nonnegative(),
  last_test: eventSummary.nullable(), last_save: eventSummary.nullable(),
}).strict();

/** `writable`: false when this deployment has no settings writer role; then viewing and tests still work, saving does not.
 *  `available` has one entry per secret the server reads (BE `connections/store.py` NAMES): `lab` is false on deployments
 *  without LAB_CONNECTOR_SECRET_ID, whose lab keys then live in the shared secret. tests/connections.test.mjs keeps the two in step. */
export const storeNames = ["security", "wazuh", "lab"] as const;
const storeSchema = z.object({
  label: z.string().max(60), available: z.object({ security: z.boolean(), wazuh: z.boolean(), lab: z.boolean() }).strict(), writable: z.boolean(),
}).strict();

export const connectionList = z.object({
  can_manage: z.boolean(), store: storeSchema,
  summary: z.object({
    controls_total: z.number().int(), controls_ready: z.number().int(), connected: z.number().int(), partial: z.number().int(),
    missing: z.number().int(), total: z.number().int(), next: z.object({ system: systemId, gain: z.number().int() }).strict().nullable(),
  }).strict(),
  systems: z.array(connectionCard).max(20),
}).strict();

export const fieldKinds = ["text", "url", "secret", "number", "pem", "json", "list", "csv", "generated"] as const;
export const connectionField = z.object({
  key: z.string().regex(/^[A-Z][A-Z0-9_]{1,80}$/), label: z.string().max(80), help: z.string().max(300), kind: z.enum(fieldKinds),
  required: z.boolean(), advanced: z.boolean(), default: z.string().max(200), example: z.string().max(200), discover: z.string().max(40).nullable(),
  one_of: z.string().max(40).nullable(), deployment: z.boolean(), group: z.string().max(40), source: z.enum(["env", "secret", "default", "unset"]),
  configured: z.boolean(), editable: z.boolean(), value: z.string().max(64000).nullable(), hint: z.string().max(8),
}).strict();

const historyItem = z.object({
  id: z.string().max(20), action: z.enum(["save", "test"]), outcome: z.enum(["ok", "warn", "fail"]).nullable(), at: when.nullable(), actor: z.string().max(200),
  changed: z.array(z.string().max(80)).max(40), cleared: z.array(z.string().max(80)).max(40), secrets: z.array(z.string().max(80)).max(40),
  hints: z.record(z.string(), z.string().max(8)), targets: z.array(z.string().max(253)).max(10),
}).strict();

const awsSetup = z.object({
  role_name: z.string().max(64), stack_name: z.string().max(64), external_id: z.string().regex(/^gz-[0-9a-f]{32}$/).nullable(),
  trusted_principal: z.string().max(300).nullable(), ready: z.boolean(), quick_create_url: httpsUrl.nullable(), console_url: httpsUrl,
  template_file: z.string().max(80), cli_command: z.string().max(1000).nullable(),
}).strict();

export const connectionDetail = z.object({
  system: connectionCard, can_manage: z.boolean(), version: z.string().regex(/^[0-9a-f]{24}$/), fields: z.array(connectionField).max(40),
  prerequisites: z.array(z.string().max(400)).max(10), permissions: z.array(z.string().max(400)).max(10),
  docs: z.array(z.object({ title: z.string().max(120), url: httpsUrl }).strict()).max(5),
  needs: z.array(z.object({ id: systemId, name: z.string().max(80), status: statusSchema }).strict()).max(5),
  controls: z.array(z.object({ key: z.string().max(20), title: z.string().max(300) }).strict()).max(40),
  history: z.array(historyItem).max(20), store: storeSchema, aws: awsSetup.nullable(),
  google: z.object({ service_account_email: z.string().email().max(200) }).strict().nullable(),
}).strict();

export const testStep = z.object({
  id: z.string().max(120), label: z.string().max(120), status: z.enum(["ok", "warn", "fail", "skip"]), message: z.string().max(400),
  hint: z.string().max(400), field: z.string().max(80).nullable(),
}).strict();
export const connectionTest = z.object({
  system: systemId, outcome: z.enum(["ok", "warn", "fail"]), steps: z.array(testStep).max(30), tested_at: when, unsaved: z.boolean(),
}).strict();
export const discoverResult = z.object({
  system: systemId, list: z.string().max(40), options: z.array(z.object({ value: z.string().max(500), label: z.string().max(200) }).strict()).max(200),
}).strict();
export const saveResult = z.object({
  saved: z.object({
    system: systemId, changed: z.array(z.string()), cleared: z.array(z.string()), event_id: z.string().nullable(),
    changed_labels: z.array(z.string()), cleared_labels: z.array(z.string()), applies: z.string().max(300),
  }).strict(),
  connection: connectionDetail,
}).strict();

export type ConnectionList = z.infer<typeof connectionList>;
export type ConnectionCard = z.infer<typeof connectionCard>;
export type ConnectionDetail = z.infer<typeof connectionDetail>;
export type ConnectionField = z.infer<typeof connectionField>;
export type ConnectionTest = z.infer<typeof connectionTest>;
export type TestStep = z.infer<typeof testStep>;
export type DiscoverResult = z.infer<typeof discoverResult>;
export type SaveResult = z.infer<typeof saveResult>;
export type Draft = { values: Record<string, string>; secrets: Record<string, string>; clear: string[] };

export class ConnectionError extends Error {
  status: number;
  code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ConnectionError";
    this.status = status;
    this.code = code;
  }
}

const statusMessages: Record<number, string> = {
  401: "다시 로그인해 주세요.", 403: "연동 관리자만 할 수 있어요.", 404: "그런 연결은 없어요.",
  409: "그사이 값이 바뀌었어요. 새로 불러온 뒤 다시 해 주세요.", 503: "비밀 저장소나 운영 DB에 닿지 못했어요. 잠시 뒤 다시 해 주세요.",
};

async function readJson(response: Response): Promise<unknown> {
  try { return await response.json(); } catch { return null; }
}

async function call(path: string, init: RequestInit = {}, timeout = 30_000): Promise<unknown> {
  let response: Response;
  try {
    response = await fetch("/api/v1" + path, { credentials: "same-origin", cache: "no-store", ...init, signal: init.signal ?? AbortSignal.timeout(timeout) });
  } catch (cause) {
    if ((cause as Error)?.name === "AbortError" && init.signal?.aborted) throw cause;
    throw new ConnectionError(0, "NETWORK", "서버에 연결하지 못했어요. 잠시 뒤 다시 해 주세요.");
  }
  if (!response.ok) {
    const problem = await readJson(response) as { detail?: unknown; code?: unknown } | null;
    const detail = typeof problem?.detail === "string" && problem.detail.length <= 300 ? problem.detail : "";
    throw new ConnectionError(response.status, typeof problem?.code === "string" ? problem.code : "", detail || statusMessages[response.status] || "요청을 마치지 못했어요.");
  }
  return readJson(response);
}

function parse<T>(schema: z.ZodType<T>, payload: unknown): T {
  const parsed = schema.safeParse(payload);
  if (!parsed.success) throw new ConnectionError(502, "INVALID_RESPONSE", "받은 응답을 확인하지 못해 보여 드리지 않아요.");
  return parsed.data;
}

const jsonBody = (method: string, body: unknown, headers: Record<string, string> = {}): RequestInit =>
  ({ method, headers: { "Content-Type": "application/json", ...headers }, body: JSON.stringify(body) });

export async function listConnections(signal?: AbortSignal): Promise<ConnectionList> {
  return parse(connectionList, await call("/connections", { signal }));
}

export async function getConnection(id: SystemId, signal?: AbortSignal): Promise<ConnectionDetail> {
  return parse(connectionDetail, await call(`/connections/${id}`, { signal }));
}

/** Only what is on screen and differs from what is saved is sent; empty secret boxes are not sent at all. */
export async function testConnection(id: SystemId, draft: Pick<Draft, "values" | "secrets">): Promise<ConnectionTest> {
  return parse(connectionTest, await call(`/connections/${id}/test`, jsonBody("POST", { values: draft.values, secrets: draft.secrets }), 90_000));
}

export async function discoverOptions(id: SystemId, list: string, draft: Pick<Draft, "values" | "secrets">, param = ""): Promise<DiscoverResult> {
  const body: Record<string, unknown> = { list, values: draft.values, secrets: draft.secrets };
  if (param) body.param = param;
  return parse(discoverResult, await call(`/connections/${id}/discover`, jsonBody("POST", body), 60_000));
}

export async function saveConnection(id: SystemId, baseVersion: string, draft: Draft, idempotencyKey: string): Promise<SaveResult> {
  return parse(saveResult, await call(`/connections/${id}`, jsonBody("PUT", { base_version: baseVersion, ...draft }, { "Idempotency-Key": idempotencyKey })));
}

export const roleTemplateHref = "/api/v1/connections/aws/role-template";
