"use client";

import { useState } from "react";
import { Bot, Loader2, X } from "lucide-react";
import { AiBriefingContent } from "@/components/ai-assist";
import { Button } from "@/components/ui/button";
import { Sheet, SheetClose, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { useAiAssist } from "@/hooks/use-ai-assist";
import type { Instance } from "@/lib/api-types";

export function AiAssistantSheet({ instance }: { instance?: Pick<Instance, "id" | "name"> }) {
  const [open, setOpen] = useState(false);
  // Keep the session above the dismissible content. Closing the sheet must not
  // dispose a running request or lose its result; changing the target still does.
  const assist = useAiAssist("instance", instance?.id ?? "");

  return <Sheet open={open} onOpenChange={setOpen}>
    <SheetTrigger asChild>
      <Button variant="outline" className="h-10 gap-2 rounded-xl border-primary/30 bg-card px-4 text-primary hover:bg-primary/10" aria-label="AI Assistant">
        {assist.loading ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : <Bot className="size-4" aria-hidden="true" />}
        AI Assistant
        {assist.loading && <span className="text-xs" aria-hidden="true">생성 중</span>}
      </Button>
    </SheetTrigger>
    <SheetContent
      side="right"
      showCloseButton={false}
      overlayClassName="bg-black/20"
      className="inset-y-3 right-3 h-auto w-[calc(100%-1.5rem)] max-w-[30rem] gap-0 overflow-hidden rounded-2xl border sm:inset-y-6 sm:right-6 sm:max-w-[30rem]"
    >
      <SheetHeader className="shrink-0 gap-2 border-b p-5 pr-14 sm:p-6 sm:pr-14">
        <SheetTitle className="flex items-center gap-2 text-lg"><Bot className="size-5 text-primary" aria-hidden="true" />AI Assistant</SheetTitle>
        <SheetDescription>AI 운영 브리핑</SheetDescription>
        {instance && <p className="text-sm wrap-anywhere">조회 대상: <span className="font-medium">{instance.name}</span></p>}
      </SheetHeader>
      <SheetClose asChild>
        <Button variant="ghost" size="icon" className="absolute top-4 right-4 rounded-lg" aria-label="AI Assistant 닫기"><X className="size-4" aria-hidden="true" /></Button>
      </SheetClose>
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-5 sm:p-6">
        {instance ? <AiBriefingContent assist={assist} /> : <div className="space-y-4">
          <p role="status" className="text-sm leading-6 text-muted-foreground">먼저 대시보드에서 조회할 인스턴스를 선택해 주세요.</p>
          <Button variant="outline" disabled><Bot className="size-4" aria-hidden="true" />운영 브리핑 생성</Button>
          <p className="text-xs text-muted-foreground">패널을 여는 것만으로는 AI를 호출하지 않습니다.</p>
        </div>}
      </div>
    </SheetContent>
  </Sheet>;
}
