import { ExternalLink, ShieldCheck } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Item, ItemContent } from "@/components/ui/item";
import { CodeBlock, Fold, ToneBadge } from "@/components/buddy/buddy-ui";
import type { BuddyReference } from "@/lib/buddy-api";

const hostLabels: Record<string, string> = {
  "services.nvd.nist.gov": "NVD", "api.osv.dev": "OSV", "cwe-api.mitre.org": "MITRE CWE", "hub.prowler.com": "Prowler Hub",
};

function linkLabel(url: string): string {
  try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return "링크"; }
}

/**
 * One public identifier looked up outside: what was sent (host and path only),
 * the fixed fields that came back, and where they came from. English source text
 * is shown as it is, labelled, rather than machine-translated.
 */
export function BuddyReferenceCard({ result }: { result: BuddyReference }) {
  const found = ["fresh", "cached", "fixture"].includes(result.status);
  const steps = (result.steps ?? []).map(step => typeof step === "string" ? step : step.text);
  const summary = typeof result.summary === "string" ? result.summary : "";
  return (
    <Item variant="outline" size="sm" className="bg-card">
      <ItemContent className="gap-2">
        <Alert className="px-3 py-2" role="note">
          <ShieldCheck aria-hidden="true" />
          <AlertDescription className="text-xs">
            {result.outbound ? `밖으로 보낸 것: ${result.outbound.sent} (${hostLabels[result.outbound.host] ?? result.outbound.host})`
              : result.status === "cached" ? "저장해 둔 공개 정보로 답했어요. 밖으로 보낸 것은 없어요." : "밖으로 보낸 것은 없어요."}
          </AlertDescription>
        </Alert>
        {!found && <p className="text-sm text-muted-foreground">{result.message ?? "지금은 찾아볼 수 없어요."}</p>}
        {found && <>
          <div className="flex flex-wrap items-center gap-1.5">
            {(result.title ?? result.id) && <strong className="mr-1 text-sm wrap-anywhere">{result.title ?? result.id}</strong>}
            {result.severity && <ToneBadge tone={/critical|high/.test(result.severity) ? "fail" : "pending"}>{result.severity}</ToneBadge>}
            {result.isms_p_mapped && <ToneBadge tone="teal">ISMS-P 매핑 있음</ToneBadge>}
            {result.source === "fixture" && <ToneBadge tone="pending">오프라인 예시 데이터</ToneBadge>}
          </div>
          {summary && <p className="text-xs leading-relaxed text-muted-foreground" lang="en">{summary}</p>}
          {steps.length > 0 && (
            <ol className="grid list-decimal gap-1 pl-5 text-xs leading-relaxed" lang="en">
              {steps.map(step => <li key={step}>{step}</li>)}
            </ol>
          )}
          {result.cli && (
            <div className="grid gap-1">
              <p className="text-xs font-semibold">CLI 예시</p>
              <CodeBlock lang="en"><code>{result.cli}</code></CodeBlock>
            </div>
          )}
          {result.iac && (
            <Fold label="인프라 코드 예시 보기">
              <CodeBlock lang="en"><code>{result.iac}</code></CodeBlock>
            </Fold>
          )}
          {(result.page || result.links?.length) && (
            <p className="flex flex-wrap gap-1.5">
              {[result.page, ...(result.links ?? [])].filter((url): url is string => Boolean(url)).slice(0, 4).map(url => (
                <Badge key={url} asChild variant="outline" className="font-normal">
                  <a href={url} target="_blank" rel="noopener noreferrer nofollow">{linkLabel(url)}<ExternalLink aria-hidden="true" /></a>
                </Badge>
              ))}
            </p>
          )}
          <p className="text-[0.68rem] text-muted-foreground">
            출처: {result.attribution ?? result.source_label ?? "공개 정보"} · 영문 원문 그대로예요. 우리 환경의 이름이나 주소는 보내지 않았어요.
          </p>
        </>}
      </ItemContent>
    </Item>
  );
}
