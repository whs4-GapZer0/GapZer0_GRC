"use client";

import Link from "next/link";
import { Bot, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { useAiAssist } from "@/hooks/use-ai-assist";
import type { AiResult, AiSection } from "@/lib/api-ai-service";

type Assist = ReturnType<typeof useAiAssist>;
const sourceLabels: Record<string, string> = { evidence: "증적 연결", requests: "미완료 증적 요청", verification: "최신 시험 기록", issues: "미완료 개선과제", exceptions: "진행 중 예외", history: "변경 이력", audit: "감사 이력", priority_controls: "우선 통제 후보" };
export const aiStamp = (value: string) => new Intl.DateTimeFormat("ko-KR", { dateStyle: "short", timeStyle: "short", timeZone: "Asia/Seoul" }).format(new Date(value));

export function AiAssistToolbar({ assist, briefing = false }: { assist: Assist; briefing?: boolean }) {
  return <div className="space-y-2">
    <Button onClick={() => void assist.generate()} disabled={assist.loading} variant="outline" className="gap-2">
      {assist.loading ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <Bot className="size-4" aria-hidden="true" />}
      {assist.loading ? "AI 생성 중…" : briefing ? "운영 브리핑 생성" : "AI 요약 생성"}
    </Button>
    <p className="text-xs leading-5 text-muted-foreground">직접 생성할 때만 AI를 호출합니다. 서버 DB 기록을 사용하며 운영 판정을 바꾸지 않습니다.</p>
    <div aria-live="polite">
      {assist.loading && <p role="status" className="text-sm">한 요청으로 네 영역을 생성하고 있습니다.</p>}
      {assist.error && <p role="alert" className="text-sm text-destructive">{assist.error}</p>}
      {assist.result && <p className="text-xs text-muted-foreground">{assist.result.status === "insufficient_data" ? "자료 부족 · AI 호출 없음" : assist.result.status === "partial" ? "일부 자료로 생성" : "AI 생성 결과"} · 생성 {aiStamp(assist.result.generated_at)} · DB 기준 {aiStamp(assist.result.data_as_of)} (서울)</p>}
      {assist.stale && <p role="status" className="text-sm text-judgment-pending-foreground">생성 이후 기록이 변경되었습니다. 현재 요약은 이전 기록 기준입니다. 필요하면 다시 생성하세요.</p>}
      {!!assist.result?.unavailable_sources.length && <p className="text-xs text-judgment-pending-foreground">조회 불가: {assist.result.unavailable_sources.map(source => sourceLabels[source] ?? source).join(", ")}. 기록 없음과 구분됩니다.</p>}
    </div>
  </div>;
}

export function AiReferences({ result, section }: { result: AiResult; section: AiSection }) {
  const referenceIds = [...new Set([...section.reference_ids, ...(section.details ?? []).flatMap(detail => detail.reference_ids)])];
  return <ul className="mt-2 space-y-1 text-xs">{referenceIds.map(id => {
    const ref = result.references[id];
    const evidenceDemo = ["evidence", "requests"].includes(ref.record_type) && process.env.NEXT_PUBLIC_EVIDENCE_API !== "live";
    return <li key={id}><details className="rounded-md border px-2 py-1">
      <summary className="cursor-pointer text-muted-foreground">DB 근거: {ref.label}</summary>
      <div className="space-y-1 py-2"><p>저장 상태: {ref.state} · 통제 {ref.control_id}</p><p>기록 시각: {ref.recorded_at ? aiStamp(ref.recorded_at) : "미지정"}</p>{ref.due_at && <p>기한: {ref.due_at}</p>}
        {ref.usable !== undefined && <p>연결 버전: {ref.evidence_version_id ?? "없음"} · 검토 {ref.review_status ?? "미검토"} · 사용 가능 {ref.usable ? "예" : "아니오"}</p>}
        {evidenceDemo ? <p>증적 화면이 데모 설정이라 DB 근거 정보만 표시합니다.</p> : <Link className="underline underline-offset-2" href={ref.href}>해당 통제의 관련 작업 열기 →</Link>}
      </div>
    </details></li>;
  })}</ul>;
}
