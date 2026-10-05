"use client";

import { ExternalLink, Info } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { describeSourceReference, externalReferenceUrl, type SourceReferenceContext } from "@/lib/source-reference-display";

/** Keep original HTTPS navigation while presenting a readable source label. */
export function isExternalReference(reference: string | null | undefined): reference is string {
  return externalReferenceUrl(reference) !== null;
}

export function ReferenceLink({ reference, source, label, className }: SourceReferenceContext & { reference: string | null | undefined; className?: string }) {
  const display = describeSourceReference(reference, { source, label });
  return <span className={["inline-flex min-w-0 max-w-full items-start gap-1 align-middle text-left", className].filter(Boolean).join(" ")}>
    {display.href ? <a className="min-w-0 whitespace-normal break-words underline underline-offset-2 hover:text-foreground [overflow-wrap:anywhere]" href={display.href} rel="noopener noreferrer" target="_blank">{display.label}<ExternalLink className="ml-1 inline size-3 align-baseline" aria-hidden="true" /></a> : <span className="min-w-0 whitespace-normal break-words [overflow-wrap:anywhere]">{display.label}</span>}
    {display.hasDetails && <Popover><PopoverTrigger asChild><Button aria-label={`${display.label} 출처 정보 보기`} className="-my-0.5 size-5 text-muted-foreground" size="icon-xs" title="원본 출처 정보 보기" type="button" variant="ghost"><Info className="size-3.5" aria-hidden="true" /></Button></PopoverTrigger><PopoverContent align="start" className="max-w-[calc(100vw-2rem)] space-y-2 text-xs">
      <p className="text-sm font-semibold">원본 출처 정보</p>
      {source && <p className="text-muted-foreground">수집 원천: {source}</p>}
      <p>{display.label}</p>
      <p className="text-muted-foreground">원본 주소·참조</p>
      <code className="block max-h-40 overflow-y-auto whitespace-pre-wrap break-all rounded bg-muted p-2 select-text">{display.original}</code>
      {display.href && <a className="inline-flex items-center gap-1 underline underline-offset-2" href={display.href} rel="noopener noreferrer" target="_blank">원본 열기<ExternalLink className="size-3" aria-hidden="true" /></a>}
    </PopoverContent></Popover>}
  </span>;
}
