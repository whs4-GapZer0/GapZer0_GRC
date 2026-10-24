"use client";

import Link from "next/link";
import { BookOpen, Check, ChevronDown, ExternalLink, FilePen, ListChecks, Sparkles, TriangleAlert } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Bubble, BubbleContent } from "@/components/ui/bubble";
import { Button } from "@/components/ui/button";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Item, ItemActions, ItemContent, ItemDescription, ItemTitle } from "@/components/ui/item";
import { Message, MessageAvatar, MessageContent, MessageFooter } from "@/components/ui/message";
import { Spinner } from "@/components/ui/spinner";
import { NyangMascot } from "@/components/buddy/nyang-mascot";
import { AnswerText, TermList } from "@/components/buddy/buddy-ui";
import type { AgentRun, AgentSource, AgentStep, BuddyDraft } from "@/lib/buddy-api";
import { draftLabels } from "@/lib/buddy-model";
import { pageLabels } from "@/lib/buddy-context";

function SourceLink({ source }: { source: AgentSource }) {
  if ("url" in source) {
    return (
      <Badge asChild variant="outline" className="max-w-full font-normal">
        <a href={source.url} target="_blank" rel="noopener noreferrer nofollow">
          {source.url.includes("docs.whs4-gapzer0.kro.kr") ? <BookOpen aria-hidden="true" /> : <ExternalLink aria-hidden="true" />}
          <span className="truncate">{source.label}</span>
        </a>
      </Badge>
    );
  }
  return (
    <Badge asChild variant="outline" className="max-w-full font-normal">
      <Link href={source.href}><span className="truncate">{source.label}</span></Link>
    </Badge>
  );
}

function Step({ step, last, running }: { step: AgentStep; last: boolean; running: boolean }) {
  const pending = running && last;
  const Icon = step.kind === "plan" ? ListChecks : step.error ? TriangleAlert : Check;
  return (
    <li className="grid min-w-0 grid-cols-[minmax(0,1fr)] gap-1">
      <span className="flex items-start gap-2 text-xs">
        {pending ? <Spinner className="mt-0.5 size-3.5" aria-label="진행 중" /> : <Icon className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />}
        <span className={step.kind === "plan" ? "font-semibold" : "text-muted-foreground"}>{step.label}</span>
      </span>
      {step.sources.length > 0 && (
        <Collapsible>
          <CollapsibleTrigger asChild>
            <Button variant="ghost" size="xs" className="ml-5 h-auto px-1 py-0 text-[0.7rem] text-muted-foreground">
              살펴본 것 {step.sources.length}<ChevronDown aria-hidden="true" />
            </Button>
          </CollapsibleTrigger>
          <CollapsibleContent className="ml-5 mt-1 flex min-w-0 flex-wrap gap-1">
            {step.sources.map(source => <SourceLink key={"url" in source ? source.url + source.label : source.href} source={source} />)}
          </CollapsibleContent>
        </Collapsible>
      )}
    </li>
  );
}

/**
 * One request to the agent as the person sees it: their question, the plan and
 * each tool step (with what was looked at), then the answer with its sources,
 * drafts waiting for approval and follow-up questions.
 */
export function AgentRunView({ run, onAsk, onReview, busy }: {
  run: AgentRun; onAsk: (question: string) => void; onReview: (draft: BuddyDraft) => void; busy: boolean;
}) {
  const running = run.status === "running";
  const steps = run.steps.filter(step => step.kind !== "answer");
  const answer = run.answer;
  return (
    <div className="grid gap-3" data-run={run.run_id} data-status={run.status}>
      <Message align="end">
        <MessageContent>
          <Bubble variant="secondary" align="end"><BubbleContent className="whitespace-pre-line">{run.question}</BubbleContent></Bubble>
        </MessageContent>
      </Message>
      <Message>
        <MessageAvatar className="size-8 bg-transparent"><NyangMascot mood={running ? "thinking" : answer?.proposals.length ? "happy" : "normal"} size={28} decorative /></MessageAvatar>
        <MessageContent>
          <section aria-label="비서냥이 한 일" className="rounded-xl border bg-card p-3">
            <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold">
              <Sparkles className="size-3.5" aria-hidden="true" />
              {running ? "일하는 중" : "한 일"}
              {run.page !== "other" && <Badge variant="secondary" className="font-normal">{pageLabels[run.page as keyof typeof pageLabels] ?? "이 화면"} 기준</Badge>}
            </p>
            {steps.length === 0 && running
              ? <p className="flex items-center gap-2 text-xs text-muted-foreground"><Spinner className="size-3.5" aria-label="진행 중" />계획을 세우는 중이에요.</p>
              : <ol className="grid grid-cols-[minmax(0,1fr)] gap-1.5">{steps.map((step, index) => <Step key={step.ordinal} step={step} last={index === steps.length - 1} running={running} />)}</ol>}
          </section>
          {answer && (
            <>
              <Bubble variant="muted"><BubbleContent><AnswerText text={answer.text} /></BubbleContent></Bubble>
              <TermList terms={answer.terms ?? []} />
              {answer.citations.length > 0 && (
                <div className="flex flex-wrap gap-1" aria-label="근거">
                  {answer.citations.map(source => <SourceLink key={"url" in source ? source.url + source.label : source.href + source.label} source={source} />)}
                </div>
              )}
              {answer.proposals.map(draft => (
                <Item key={`${draft.kind}:${draft.generated_at}`} variant="outline" size="sm" className="bg-card">
                  <ItemContent>
                    <ItemTitle>{draft.control.key} {draftLabels[draft.kind]}</ItemTitle>
                    <ItemDescription>{draft.summary} 승인 전에는 아무것도 바뀌지 않아요.</ItemDescription>
                  </ItemContent>
                  <ItemActions>
                    <Button size="sm" onClick={() => onReview(draft)}><FilePen aria-hidden="true" />검토하고 승인</Button>
                  </ItemActions>
                </Item>
              ))}
              {answer.follow_ups.length > 0 && (
                <div className="flex flex-wrap gap-1.5" aria-label="이어서 물어보기">
                  {answer.follow_ups.map(question => (
                    <Button key={question} size="xs" variant="secondary" className="rounded-full" disabled={busy} onClick={() => onAsk(question)}>{question}</Button>
                  ))}
                </div>
              )}
            </>
          )}
          {!running && (
            <MessageFooter className="gap-2 px-0">
              <Badge variant="outline" className="font-normal">{run.answer?.mode === "llm" ? "AI가 계획" : "규칙으로 계획"}</Badge>
              {answer?.note && <span>{answer.note}</span>}
              {run.status === "failed" && <span className="text-destructive">요청을 마치지 못했어요.</span>}
            </MessageFooter>
          )}
        </MessageContent>
      </Message>
    </div>
  );
}
