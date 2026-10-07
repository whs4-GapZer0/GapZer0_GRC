"use client";

import { AlertTriangle, CheckCircle2, CircleCheck, CircleDot, CircleX, Clock3 } from "lucide-react";

import { ApiProblem, EVIDENCE_API_MODE } from "@/lib/api-evidence-service";
import type { StatusTone } from "@/lib/evidence-display";
import { Badge } from "@/components/ui/badge";

const toneIcon = { ok: CircleCheck, wait: Clock3, danger: CircleX, neutral: CircleDot } satisfies Record<StatusTone, unknown>;

/** Status chip for evidence states. Colour is never the only signal: icon + label. */
export function EvidenceBadge({ label, tone }: { label: string; tone: StatusTone }) {
  const Icon = toneIcon[tone];
  return <Badge className="evidence-tone" data-tone={tone} variant="outline"><Icon aria-hidden="true" />{label}</Badge>;
}

export function SampleDataBadge() {
  if (EVIDENCE_API_MODE === "live") return null;
  return <Badge variant="outline" className="font-mono text-[0.65rem] tracking-[0.08em]">SAMPLE DATA</Badge>;
}

export type Notice = { kind: "ok" | "error"; message: string } | null;

export function NoticeBar({ notice }: { notice: Notice }) {
  if (!notice) return null;
  const Icon = notice.kind === "ok" ? CheckCircle2 : AlertTriangle;
  return <div className={notice.kind === "ok" ? "operation-notice flex items-center gap-2 rounded-lg border px-4 py-3 text-sm" : "flex items-center gap-2 rounded-lg border border-destructive/40 bg-destructive/5 px-4 py-3 text-sm text-destructive"} role={notice.kind === "ok" ? "status" : "alert"}>
    <Icon className="size-4 shrink-0" aria-hidden="true" />{notice.message}
  </div>;
}

/** Turn any thrown value into a notice; ApiProblem messages come from the server contract. */
export function problemNotice(error: unknown): Notice {
  if (error instanceof ApiProblem) return { kind: "error", message: `${error.message} (${error.status} ${error.code})` };
  return { kind: "error", message: "요청을 처리하지 못했습니다. 잠시 후 다시 시도하세요." };
}
