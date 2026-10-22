"use client";

import type { ComponentProps, ReactNode } from "react";
import { ChevronDown } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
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
