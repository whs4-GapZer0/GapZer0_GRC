import { z } from "zod";

const releaseId = z.string().regex(/^05\d{10}$/);
const controlId = z.string().regex(/^08\d{10}$/);
const releaseSummary = z.object({
  id: releaseId, version: z.string(), status: z.enum(["published", "superseded", "archived"]),
  source_published_at: z.string().nullable(), effective_at: z.string().nullable(),
});
const frameworkSchema = z.object({
  id: z.string(), framework_key: z.string(), title: z.string(),
  latest_release_id: releaseId.nullable(), releases: z.array(releaseSummary),
});
const pageSchema = z.object({ data: z.array(frameworkSchema), page: z.object({ next_cursor: z.string().nullable() }) });
const controlSchema = z.object({
  id: z.string(), control_key: z.string(), control_class: z.enum(["common", "enhancement", "local"]),
  title: z.string(), statement: z.string(), domain: z.string(), responsible_role: z.string(),
  mapped_isms_p_items: z.array(z.string()), mapped_csf_items: z.array(z.string()),
  instance_control_count: z.number().int().nonnegative(),
});
const catalogSchema = releaseSummary.extend({
  framework_id: z.string(), common_control_count: z.number().int().nonnegative(), common_controls: z.array(controlSchema),
  change_summary: z.string().optional(),
});
const controlDetailSchema = controlSchema.omit({ instance_control_count: true }).extend({
  id: controlId, framework_release_id: releaseId, version: z.string(),
  objective: z.string(), scope_statement: z.string().optional(), stakeholders: z.string().optional(),
  implementation_guidance: z.string().optional(), assessment_question: z.string(), evidence_requirements: z.string().optional(),
  isms_p_limitation: z.string().optional(), csf_coverage: z.string().optional(),
  status: z.enum(["draft", "approved", "published", "retired"]),
  instance_control_count: z.number().int().nonnegative().optional(),
});
export type Framework = z.infer<typeof frameworkSchema>;
export type FrameworkRelease = z.infer<typeof catalogSchema>;
export type CatalogControl = z.infer<typeof controlSchema>;
export type FrameworkControlDetail = z.infer<typeof controlDetailSchema>;

export class FrameworkApiError extends Error {
  status: number;
  constructor(status: number, message: string) { super(message); this.status = status; }
}
async function read<T>(path: string, schema: z.ZodType<T>, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api/v1${path}`, { credentials: "same-origin", cache: "no-store", signal, headers: { Accept: "application/json" } });
  if (!response.ok) {
    const message = response.status === 401 ? "로그인이 필요합니다." : response.status === 403 ? "프레임워크 조회 권한이 없습니다."
      : response.status === 404 ? "요청한 프레임워크 정보를 찾을 수 없습니다."
      : response.status === 503 ? "카탈로그 서비스 또는 DB 접근 설정을 확인해야 합니다." : "프레임워크 조회에 실패했습니다.";
    throw new FrameworkApiError(response.status, message);
  }
  const parsed = schema.safeParse(await response.json().catch(() => null));
  if (!parsed.success) throw new FrameworkApiError(502, "프레임워크 API 응답 형식이 올바르지 않습니다.");
  return parsed.data;
}
export async function listFrameworks(signal?: AbortSignal): Promise<Framework[]> {
  const all = new Map<string, Framework>();
  const seen = new Set<string>();
  let cursor: string | null = null;
  do {
    const query = new URLSearchParams({ limit: "100" });
    if (cursor !== null) query.set("cursor", cursor);
    const page = await read(`/frameworks?${query}`, pageSchema, signal);
    page.data.forEach(item => all.set(item.id, item));
    cursor = page.page.next_cursor;
    if (cursor !== null) {
      if (seen.has(cursor)) throw new FrameworkApiError(502, "프레임워크 목록 페이지가 반복됩니다.");
      seen.add(cursor);
    }
  } while (cursor !== null);
  return [...all.values()];
}
export async function getFrameworkRelease(id: string, signal?: AbortSignal): Promise<FrameworkRelease> {
  if (!releaseId.safeParse(id).success) throw new FrameworkApiError(400, "release ID 형식이 올바르지 않습니다.");
  const release = await read(`/framework-releases/${id}`, catalogSchema, signal);
  if (release.id !== id || release.common_control_count !== release.common_controls.length
    || new Set(release.common_controls.map(control => control.id)).size !== release.common_controls.length) {
    throw new FrameworkApiError(502, "카탈로그 식별자 또는 통제 건수가 일치하지 않습니다.");
  }
  return release;
}
export async function getFrameworkControl(release: string, control: string, signal?: AbortSignal): Promise<FrameworkControlDetail> {
  if (!releaseId.safeParse(release).success || !controlId.safeParse(control).success) {
    throw new FrameworkApiError(400, "release ID 또는 control ID 형식이 올바르지 않습니다.");
  }
  const detail = await read(`/framework-releases/${release}/${control}`, controlDetailSchema, signal);
  if (detail.id !== control || detail.framework_release_id !== release) {
    throw new FrameworkApiError(502, "통제 상세의 식별자 또는 release가 일치하지 않습니다.");
  }
  return detail;
}
export function defaultFramework(items: Framework[]): Framework | undefined {
  const gapzero = items.filter(item => ["gapzero", "gapzero-framework"].includes(item.framework_key.toLowerCase()));
  return gapzero.length === 1 ? gapzero[0] : items.length === 1 ? items[0] : undefined;
}
export function latestRelease(framework: Framework): string | null {
  // The backend owns latest selection; never infer it from version strings or array order.
  return framework.releases.some(item => item.id === framework.latest_release_id && item.status === "published") ? framework.latest_release_id : null;
}
export function releasePath(id: string, query = ""): string {
  const input = new URLSearchParams(query);
  const kept = new URLSearchParams();
  for (const key of ["class", "mapping", "control"]) { const value = input.get(key); if (value) kept.set(key, value); }
  return `/framework-releases/${encodeURIComponent(id)}${kept.size ? `?${kept}` : ""}`;
}
