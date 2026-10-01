import type { AiResult, AiTarget, generateAi } from "./api-ai-service";

export type AiState = { loading: boolean; result: AiResult | null; error: string; stale: boolean };
const initial: AiState = { loading: false, result: null, error: "", stale: false };

/** Page-memory only. Construction, subscription and mutations never request a model. */
export class AiSession {
  private target: AiTarget;
  private targetId: string;
  private requester: typeof generateAi;
  private state: AiState = initial;
  private listeners = new Set<() => void>();
  private controller: AbortController | null = null;
  private revision = 0;
  private serial = 0;
  constructor(target: AiTarget, targetId: string, requester: typeof generateAi) { this.target = target; this.targetId = targetId; this.requester = requester; }
  snapshot = () => this.state;
  subscribe = (listener: () => void) => { this.listeners.add(listener); return () => { this.listeners.delete(listener); }; };
  private update(next: AiState) { this.state = next; this.listeners.forEach(listener => listener()); }
  markChanged = () => { this.revision++; if (this.state.result) this.update({ ...this.state, stale: true }); };
  dispose = () => { this.serial++; this.controller?.abort(); this.controller = null; this.state = initial; };
  generate = async () => {
    if (this.state.loading) return;
    const serial = ++this.serial;
    const revision = this.revision;
    const controller = new AbortController();
    this.controller = controller;
    // Clear an old result before a new manual generation, including on errors.
    this.update({ ...initial, loading: true });
    try {
      const result = await this.requester(this.target, this.targetId, crypto.randomUUID(), controller.signal);
      if (serial === this.serial) this.update({ loading: false, result, error: "", stale: revision !== this.revision });
    } catch (error) {
      if (serial === this.serial && !controller.signal.aborted) this.update({ ...initial, error: error instanceof Error && error.name === "AiRequestError" ? error.message : "AI 요청이 중단되거나 연결에 실패했습니다. 자동 재시도는 하지 않습니다." });
    } finally { if (serial === this.serial) this.controller = null; }
  };
}
