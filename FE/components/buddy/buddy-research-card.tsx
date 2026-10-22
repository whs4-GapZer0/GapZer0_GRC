import { ExternalLink, ShieldCheck } from "lucide-react";
import type { BuddyResearch } from "@/lib/buddy-api";

const strippedLabels: Record<string, string> = {
  ip_address: "IP 주소", hostname: "호스트명", internal_domain: "사내 도메인", url: "URL", email: "이메일",
  aws_account: "계정 ID", arn: "클라우드 리소스 ARN", credential: "비밀값", org_term: "사내 이름",
};
const severityLabels: Record<string, string> = { CRITICAL: "매우 심각", HIGH: "심각", MEDIUM: "보통", LOW: "낮음" };

/** Remediation steps with their sources, plus what was sent out and what stayed inside. */
export function BuddyResearchCard({ research }: { research: BuddyResearch }) {
  const kept = research.stripped.map(item => strippedLabels[item] ?? item);
  const summary = research.summary ?? {};
  return (
    <div className="grid gap-2 rounded-xl border bg-card p-3 text-sm">
      {research.cve_id && research.steps && (
        <div className="flex flex-wrap items-center gap-1.5">
          <strong className="mr-1">{research.cve_id}</strong>
          {summary.severity && <span className="buddy-chip" data-tone={summary.severity === "CRITICAL" || summary.severity === "HIGH" ? "fail" : "pending"}>
            {severityLabels[summary.severity] ?? summary.severity}{typeof summary.score === "number" ? ` ${summary.score.toFixed(1)}` : ""}</span>}
          {summary.kev && <span className="buddy-chip" data-tone="fail">실제 악용(KEV)</span>}
          {research.source === "fixture" && <span className="buddy-chip" data-tone="pending">오프라인 예시 데이터</span>}
        </div>
      )}
      <p className="buddy-guard flex items-start gap-2">
        <ShieldCheck className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
        <span>
          {research.outbound ? `밖으로 보낸 것: ${research.outbound.sent} (NVD)` : research.status === "cached" ? "저장해 둔 공개 정보로 답했어요. 밖으로 보낸 것은 없어요." : "밖으로 보낸 것은 없어요."}
          {kept.length > 0 && ` · 안에 둔 것: ${kept.join(", ")}`}
        </span>
      </p>
      {research.steps && research.steps.length > 0 && (
        <ol className="grid gap-2">
          {research.steps.map(step => (
            <li key={step.order} className="flex gap-2">
              <span className="buddy-rank" aria-hidden="true">{step.order}</span>
              <span className="min-w-0">
                {step.text}
                {step.source && <a className="ml-1 inline-flex items-center gap-0.5 text-xs font-semibold text-accent-foreground underline underline-offset-2" href={step.source.url} target="_blank" rel="noopener noreferrer nofollow">
                  {step.source.label}<ExternalLink className="size-3" aria-hidden="true" /></a>}
              </span>
            </li>
          ))}
        </ol>
      )}
      {summary.description && (
        <details className="text-xs text-muted-foreground">
          <summary className="cursor-pointer">NVD 원문 보기 (영문, 참고용)</summary>
          <p className="mt-1 whitespace-pre-line">{summary.description}</p>
        </details>
      )}
    </div>
  );
}
