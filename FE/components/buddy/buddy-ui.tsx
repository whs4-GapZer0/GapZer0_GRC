"use client";

import type { ComponentProps, ReactNode } from "react";
import { BookOpen, ChevronDown } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import type { BuddyTerm } from "@/lib/buddy-api";
import { cn } from "@/lib/utils";

/** Small pieces 비서냥 repeats, built only from the GRC shadcn kit and its judgment tokens. */

export type Tone = "fail" | "pending" | "pass" | "teal" | "neutral";

const toneClass: Record<Tone, string> = {
  fail: "border-judgment-fail-border bg-judgment-fail-background text-judgment-fail-foreground",
  pending: "border-judgment-pending-border bg-judgment-pending-background text-judgment-pending-foreground",
  pass: "border-judgment-pass-border bg-judgment-pass-background text-judgment-pass-foreground",
  teal: "",
  neutral: "",
};

export function ToneBadge({ tone = "neutral", className, ...props }: ComponentProps<typeof Badge> & { tone?: Tone }) {
  return <Badge variant={tone === "teal" ? "secondary" : "outline"} data-tone={tone} className={cn("font-medium", toneClass[tone], className)} {...props} />;
}

export function Code({ children, className }: { children: ReactNode; className?: string }) {
  return <code className={cn("rounded bg-muted px-1 py-px font-mono text-[0.7rem] wrap-anywhere", className)}>{children}</code>;
}

export function CodeBlock({ children, lang }: { children: ReactNode; lang?: string }) {
  return <pre lang={lang} className="max-h-64 overflow-auto rounded-md bg-muted p-2 font-mono text-[0.7rem] leading-relaxed whitespace-pre">{children}</pre>;
}

/** Reviewed text may quote a command or setting in backticks; show those as code. */
export function StepText({ text }: { text: string }) {
  const parts = text.split(/`([^`]{1,300})`/);
  return <>{parts.map((part, index) => index % 2 ? <Code key={index}>{part}</Code> : part)}</>;
}

/** A labelled fold: the label says what opens. */
export function Fold({ label, children, className }: { label: ReactNode; children: ReactNode; className?: string }) {
  return (
    <Collapsible className={className}>
      <CollapsibleTrigger asChild>
        <Button variant="ghost" size="xs" className="group -ml-2 text-muted-foreground">
          {label}<ChevronDown className="transition-transform group-data-[state=open]:rotate-180" aria-hidden="true" />
        </Button>
      </CollapsibleTrigger>
      <CollapsibleContent className="mt-1.5">{children}</CollapsibleContent>
    </Collapsible>
  );
}

/**
 * 용어 풀이: the technical words an answer or guide used, explained in plain Korean. The label already names the
 * words, so a reader who knows them can skip it and one who does not knows what opening it will give.
 */
export function TermList({ terms, className }: { terms: BuddyTerm[]; className?: string }) {
  if (!terms.length) return null;
  const names = terms.slice(0, 3).map(term => term.term.split("(")[0].trim()).join(" · ") + (terms.length > 3 ? ` 외 ${terms.length - 3}` : "");
  return (
    <Fold className={className} label={<><BookOpen aria-hidden="true" />용어 풀이: {names}</>}>
      <dl className="grid gap-2 rounded-lg border bg-card p-3 text-xs leading-relaxed" aria-label="용어 풀이">
        {terms.map(term => (
          <div key={term.id} className="grid gap-0.5">
            <dt className="font-semibold wrap-anywhere">{term.term}</dt>
            <dd className="text-muted-foreground">
              {term.plain}
              {term.url && <> <a className="underline underline-offset-2" href={term.url} target="_blank" rel="noopener noreferrer">가이드라인에서 보기</a></>}
            </dd>
          </div>
        ))}
      </dl>
    </Fold>
  );
}

/**
 * An answer written as plain lines: a summary, "- " points, a "할 일" line followed by numbered steps.
 * Rendered as paragraphs and lists so the shape survives without markdown.
 */
export function AnswerText({ text }: { text: string }) {
  const blocks: { kind: "p" | "ul" | "ol" | "h"; lines: string[] }[] = [];
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (!line) continue;
    const kind = line === "할 일" ? "h" : /^- /.test(line) ? "ul" : /^\d{1,2}\. /.test(line) ? "ol" : "p";
    const value = kind === "ul" ? line.slice(2) : kind === "ol" ? line.replace(/^\d{1,2}\. /, "") : line;
    const last = blocks[blocks.length - 1];
    if (last && last.kind === kind && (kind === "ul" || kind === "ol")) last.lines.push(value);
    else blocks.push({ kind, lines: [value] });
  }
  return (
    <div className="grid gap-1.5">
      {blocks.map((block, index) => block.kind === "h"
        ? <p key={index} className="mt-1 font-semibold">{block.lines[0]}</p>
        : block.kind === "ul"
          ? <ul key={index} className="grid list-disc gap-1 pl-4">{block.lines.map((line, item) => <li key={item} className="wrap-anywhere">{line}</li>)}</ul>
          : block.kind === "ol"
            ? <ol key={index} className="grid list-decimal gap-1 pl-4">{block.lines.map((line, item) => <li key={item} className="wrap-anywhere">{line}</li>)}</ol>
            : <p key={index} className="wrap-anywhere">{block.lines[0]}</p>)}
    </div>
  );
}
