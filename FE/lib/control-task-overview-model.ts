import type { AiResult, AiSection } from "./api-ai-service";

export type TaskKey = "evidence" | "test" | "issue" | "history";
export type TaskCard = {
  key: TaskKey;
  tone: TaskKey;
  title: string;
  count: number | null;
  aiGenerated?: boolean;
  detail: string;
  compactSummary: string;
  recordDetails?: string[];
  detailsTruncated?: boolean;
};

const taskCards: TaskCard[] = [
  { key: "evidence", tone: "evidence", title: "증적", count: null, detail: "증적 탭에서 연결·검토 기록을 확인하세요.", compactSummary: "AI 요약을 생성하면 서버의 운영 기록을 설명합니다." },
  { key: "test", tone: "test", title: "검증", count: null, detail: "검증 탭에서 실제 시험 결과를 확인하세요.", compactSummary: "AI 요약을 생성하면 서버의 운영 기록을 설명합니다." },
  { key: "issue", tone: "issue", title: "개선", count: null, detail: "개선·예외 탭에서 진행 상태를 확인하세요.", compactSummary: "AI 요약을 생성하면 서버의 운영 기록을 설명합니다." },
  { key: "history", tone: "history", title: "이력", count: null, detail: "이력 탭에서 변경 기록을 확인하세요.", compactSummary: "AI 요약을 생성하면 서버의 운영 기록을 설명합니다." },
];

export const controlTaskSectionKeys = { evidence: "evidence", test: "verification", issue: "improvement", history: "history" } as const;
const cardSources = { evidence: ["evidence", "requests"], test: ["verification"], issue: ["issues", "exceptions"], history: ["history", "audit"] } as const;
const cardSourceLabels: Record<string, string> = { evidence: "증적 연결", requests: "미완료 요청", verification: "최신 완료 시험", issues: "미완료 과제", exceptions: "진행 중 예외", history: "변경 이력", audit: "감사 이력" };

// Card prose, counts and citations share the AI response's DB snapshot. A
// separately loaded verification cycle must never replace any of these values.
export function buildControlTaskCards(result: AiResult | null, formatStamp: (stamp: string) => string): TaskCard[] {
  return taskCards.map((card) => {
    const section = (result?.sections as Record<string, AiSection> | undefined)?.[controlTaskSectionKeys[card.key]];
    if (!result || !section) return { ...card };
    const sources = cardSources[card.key];
    const unavailable = sources.some(source => result.unavailable_sources.includes(source) || !result.facts[source]);
    const count = unavailable ? null : sources.reduce((sum, source) => sum + result.facts[source].count, 0);
    const latest = sources.flatMap(source => result.facts[source]?.latest_at ? [result.facts[source].latest_at!] : []).sort().at(-1);
    return { ...card, count, aiGenerated: result.status !== "insufficient_data", compactSummary: section.summary,
      recordDetails: section.details?.map(detail => detail.text), detailsTruncated: section.details_truncated,
      detail: sources.map(source => `${cardSourceLabels[source]} ${result.facts[source] ? `${result.facts[source].count}건` : "조회 불가"}`).join(" · ") + (latest ? ` · 최근 ${formatStamp(latest)}` : "") + (sources.some(source => result.facts[source]?.truncated) ? " · 일부 근거만 요약" : "") };
  });
}
