import { z } from "zod";

export type AiTarget = "control" | "instance";
export const controlSectionKeys = ["evidence", "verification", "improvement", "history"] as const;
export const instanceSectionKeys = ["attention", "recent_changes", "upcoming_actions", "priority_controls"] as const;
const id = z.string().regex(/^\d{12}$/);
const stamp = z.string().datetime({ offset: true });
const referenceIds = z.array(z.string().regex(/^r\d+$/)).max(6);
const section = z.object({
  summary: z.string().max(400), reference_ids: referenceIds,
  details: z.array(z.object({ text: z.string().min(1).max(240), reference_ids: referenceIds.min(1) }).strict()).max(8).optional(),
  details_truncated: z.boolean().optional(),
}).strict();
const reference = z.object({
  record_type: z.enum(["evidence", "requests", "verification", "issues", "exceptions", "history", "audit", "priority_controls"]),
  record_id: z.string(), control_id: id, label: z.string(),
  href: z.string().regex(/^\/control-items\/\d{12}\?tab=(evidence|test|issue|history|overview)$/),
  recorded_at: stamp.nullable(), state: z.string(), due_at: z.string().nullable(),
  evidence_version_id: id.nullable().optional(), usable: z.boolean().optional(), review_status: z.string().nullable().optional(),
}).strict();
const schema = z.object({
  status: z.enum(["complete", "partial", "insufficient_data"]), target_id: id,
  generated_at: stamp, data_as_of: stamp,
  sections: z.union([
    z.object({ evidence: section, verification: section, improvement: section, history: section }).strict(),
    z.object({ attention: section, recent_changes: section, upcoming_actions: section, priority_controls: section }).strict(),
  ]), references: z.record(reference),
  facts: z.record(z.object({ count: z.number().int().nonnegative(), latest_at: stamp.nullable(), truncated: z.boolean(), upcoming_count: z.number().int().nonnegative().optional(), failed_count: z.number().int().nonnegative().optional(), attention_count: z.number().int().nonnegative().optional(), overdue_count: z.number().int().nonnegative().optional() }).strict()),
  unavailable_sources: z.array(z.string()),
  window: z.object({ recent_from: stamp, recent_until: stamp, upcoming_from: stamp, upcoming_until: stamp, timezone: z.literal("Asia/Seoul") }).strict(),
}).strict();
export type AiResult = z.infer<typeof schema>;
export type AiSection = z.infer<typeof section>;
export type AiReference = z.infer<typeof reference>;

const messages: Record<number, string> = {
  401: "다시 로그인한 뒤 생성해 주세요.", 403: "이 요청의 권한 또는 접속 경로를 확인해 주세요.",
  404: "조회 가능한 대상이 없습니다.", 409: "이미 처리된 요청입니다. 필요하면 새로 생성해 주세요.",
  422: "요약 요청 또는 입력 한도를 확인해 주세요.", 429: "생성이 진행 중이거나 일일 호출·예산 한도에 도달했습니다.",
  502: "AI 응답의 구조·근거 검증에 실패했습니다. 결과를 표시하지 않습니다.",
  503: "AI 기능이 비활성화되었거나 설정·데이터·제공자 연결이 준비되지 않았습니다.",
};
const codeMessages: Record<string, { status: number; message: string }> = {
  AI_DISABLED: { status: 503, message: "AI 기능이 아직 활성화되지 않았습니다. 담당자에게 사용 설정을 확인해 주세요." },
  AI_DATA_POLICY_NOT_APPROVED: { status: 503, message: "운영 데이터 전송 승인 후 AI를 사용할 수 있습니다." },
  AI_NOT_CONFIGURED: { status: 503, message: "AI 모델·키·예산 설정을 담당자에게 확인해 주세요." },
  AI_USAGE_UNAVAILABLE: { status: 503, message: "AI 사용량을 확인할 수 없어 생성을 중단했습니다. 담당자에게 연결 상태를 확인해 주세요." },
  AI_PROVIDER_UNAVAILABLE: { status: 503, message: "AI 응답을 받지 못했습니다. 자동 재시도는 하지 않습니다. 계속되면 담당자에게 연결 상태를 확인해 주세요." },
  AI_DAILY_LIMIT: { status: 429, message: "오늘의 AI 호출·토큰·예산 한도에 도달했습니다. 한국시간 자정 이후 다시 사용할 수 있습니다." },
  AI_BUSY: { status: 429, message: "사용자 또는 선택 대상의 AI 생성이 진행 중입니다. 완료 후 다시 시도해 주세요." },
};
export class AiRequestError extends Error {
  status: number;
  constructor(status: number, code?: string) {
    const known = code ? codeMessages[code] : undefined;
    super(known?.status === status ? known.message : messages[status] ?? "AI 요청을 완료하지 못했습니다.");
    this.name = "AiRequestError"; this.status = status;
  }
}

export async function generateAi(target: AiTarget, targetId: string, requestKey: string, signal?: AbortSignal): Promise<AiResult> {
  if (!id.safeParse(targetId).success || !z.string().uuid().safeParse(requestKey).success) throw new AiRequestError(422);
  const response = await fetch(`/api/v1/${target === "control" ? "instance-controls" : "instances"}/${targetId}/${target === "control" ? "ai-summary" : "ai-briefing"}`, {
    method: "POST", headers: { "Idempotency-Key": requestKey }, credentials: "same-origin", cache: "no-store",
    signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(60_000)]) : AbortSignal.timeout(60_000),
  });
  if (!response.ok) {
    let code: string | undefined;
    try {
      const problem: unknown = await response.json();
      if (problem && typeof problem === "object" && "code" in problem && typeof problem.code === "string") code = problem.code;
    } catch { /* Status-only fallback; never render upstream detail or body. */ }
    throw new AiRequestError(response.status, code);
  }
  let payload: unknown;
  try { payload = await response.json(); } catch { throw new AiRequestError(502); }
  const parsed = schema.safeParse(payload);
  if (!parsed.success || parsed.data.target_id !== targetId) throw new AiRequestError(502);
  const result = parsed.data;
  const keys = target === "control" ? controlSectionKeys : instanceSectionKeys;
  if (keys.some(key => !(key in result.sections))) throw new AiRequestError(502);
  for (const value of Object.values(result.sections)) {
    for (const refs of [value.reference_ids, ...(value.details ?? []).map(detail => detail.reference_ids)]) {
      if (new Set(refs).size !== refs.length || refs.some(ref => !result.references[ref])) throw new AiRequestError(502);
    }
  }
  for (const ref of Object.values(result.references)) {
    if (!ref.href.startsWith(`/control-items/${ref.control_id}?tab=`) || target === "control" && ref.control_id !== targetId) throw new AiRequestError(502);
  }
  return result;
}
