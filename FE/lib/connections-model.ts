import type { ConnectionField, Draft } from "./connections-api";

/** Pure helpers for 연동 설정: what changed, pasted app JSON, list values and grouping. */

export type Edits = Record<string, string>;

/** Only fields whose on-screen value differs from the saved one; secrets only when something was typed. */
export function buildDraft(fields: readonly ConnectionField[], edits: Edits, secretEdits: Edits, clear: ReadonlySet<string>): Draft {
  const values: Record<string, string> = {};
  const secrets: Record<string, string> = {};
  for (const field of fields) {
    if (!field.editable || clear.has(field.key)) continue;
    if (field.kind === "secret") {
      const typed = (secretEdits[field.key] ?? "").trim();
      if (typed) secrets[field.key] = typed;
    } else if (field.key in edits && edits[field.key].trim() !== (field.value ?? "").trim()) {
      values[field.key] = edits[field.key];
    }
  }
  return { values, secrets, clear: fields.filter((field) => field.editable && clear.has(field.key) && field.configured).map((field) => field.key) };
}

export function hasChanges(draft: Draft): boolean {
  return Object.keys(draft.values).length + Object.keys(draft.secrets).length + draft.clear.length > 0;
}

export type AppCredentials = { tenant?: string; clientId?: string; secret?: string };

/** `az ad sp create-for-rbac` prints {appId, password, tenant}; portal exports use clientId/clientSecret/tenantId. */
export function parseAppJson(text: string): AppCredentials | null {
  let parsed: unknown;
  try { parsed = JSON.parse(text.trim()); } catch { return null; }
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return null;
  const record = parsed as Record<string, unknown>;
  const pick = (...names: string[]) => names.map((name) => record[name]).find((value): value is string => typeof value === "string" && value.trim() !== "")?.trim();
  const result: AppCredentials = { tenant: pick("tenant", "tenantId", "tenant_id"), clientId: pick("appId", "clientId", "client_id"),
    secret: pick("password", "clientSecret", "client_secret") };
  return result.tenant || result.clientId || result.secret ? result : null;
}

/** A list field is stored as a JSON array, a csv field as "a,b"; on screen both are one item per line. */
export function listItems(value: string): string[] {
  const text = value.trim();
  if (!text) return [];
  if (text.startsWith("[")) {
    try {
      const parsed: unknown = JSON.parse(text);
      if (Array.isArray(parsed)) return parsed.filter((item): item is string => typeof item === "string");
    } catch { /* fall through to lines */ }
  }
  return [...new Set(text.split(/[\n,]/).map((item) => item.trim()).filter(Boolean))];
}

export function listText(value: string): string {
  return listItems(value).join("\n");
}

export function toggleItem(value: string, item: string): string {
  const items = listItems(value);
  return (items.includes(item) ? items.filter((existing) => existing !== item) : [...items, item]).join("\n");
}

export type FieldSection = { group: string; fields: ConnectionField[] };

/** Basic fields first (by group), then advanced ones, then the deployment-only ones shown for reference. */
export function sections(fields: readonly ConnectionField[]): { basic: FieldSection[]; advanced: ConnectionField[]; deployment: ConnectionField[] } {
  const basic: FieldSection[] = [];
  for (const field of fields) {
    if (field.deployment || field.advanced || field.kind === "generated") continue;
    const section = basic.find((item) => item.group === field.group);
    if (section) section.fields.push(field);
    else basic.push({ group: field.group, fields: [field] });
  }
  return {
    basic,
    advanced: fields.filter((field) => field.advanced && !field.deployment && field.kind !== "generated"),
    deployment: fields.filter((field) => field.deployment),
  };
}

export const statusTone = { connected: "pass", partial: "pending", missing: "neutral" } as const;
export const stepTone = { ok: "pass", warn: "pending", fail: "fail", skip: "neutral" } as const;

export function formatWhen(iso: string | null | undefined): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Seoul" }).format(date);
}

/** Which required boxes are still empty on screen (one-of groups count once). */
export function emptyRequired(fields: readonly ConnectionField[], edits: Edits, secretEdits: Edits, clear: ReadonlySet<string>): string[] {
  const filled = (field: ConnectionField) => {
    if (clear.has(field.key)) return false;
    if (field.kind === "secret") return field.configured || Boolean((secretEdits[field.key] ?? "").trim());
    const value = field.key in edits ? edits[field.key] : field.value ?? "";
    return Boolean(value.trim()) || (field.source === "env");
  };
  const missing: string[] = [];
  const groups = new Map<string, ConnectionField[]>();
  for (const field of fields) {
    if (field.deployment || field.kind === "generated") continue;
    if (field.one_of) groups.set(field.one_of, [...(groups.get(field.one_of) ?? []), field]);
    else if (field.required && !filled(field)) missing.push(field.label);
  }
  for (const members of groups.values()) if (!members.some(filled)) missing.push(members[0].label);
  return missing;
}

export function newIdempotencyKey(): string {
  return globalThis.crypto.randomUUID();
}
