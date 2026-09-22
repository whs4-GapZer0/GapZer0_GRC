/* eslint-disable @next/next/no-html-link-for-pages */

import { ArrowLeft, ArrowUpRight, Boxes, FileCheck2, Network } from "lucide-react";

import { AppShell } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { findCommonControl, instances } from "@/lib/grc-mock-data";

export default async function CommonControlDetailPage({ params }: { params: Promise<{ controlId: string }> }) {
  const { controlId } = await params;
  const control = findCommonControl(controlId);

  return (
    <AppShell current="common-controls" title="Common Control 마스터 상세">
      <div className="space-y-5">
        <Button asChild className="-ml-3" size="sm" variant="ghost"><a href="/controls"><ArrowLeft aria-hidden="true" /> 목록으로</a></Button>
        <section className="rounded-xl border bg-card p-5 shadow-xs sm:p-7">
          <p className="eyebrow">COMMON CONTROL MASTER</p>
          <div className="mt-2 flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
            <div><h1 className="text-3xl font-semibold tracking-tight">{control.id} · {control.title}</h1><p className="mt-3 max-w-3xl text-muted-foreground">{control.summary}</p></div>
            <Badge className="w-fit" variant="secondary">{control.controlClass}</Badge>
          </div>
          <div className="mt-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Card className="p-4 shadow-none"><p className="text-xs text-muted-foreground">Security Domain</p><p className="mt-1 font-medium">{control.domain}</p></Card>
            <Card className="p-4 shadow-none"><p className="text-xs text-muted-foreground">Control Owner</p><p className="mt-1 font-medium">{control.owner}</p></Card>
            <Card className="p-4 shadow-none"><p className="text-xs text-muted-foreground">ISMS-P</p><p className="mt-1 font-mono text-sm">{control.ismsP}</p></Card>
            <Card className="p-4 shadow-none"><p className="text-xs text-muted-foreground">NIST CSF</p><p className="mt-1 font-mono text-sm">{control.nistCsf}</p></Card>
          </div>
        </section>
        <Card className="overflow-hidden shadow-xs">
          <div className="flex flex-col gap-3 border-b p-5 sm:flex-row sm:items-center sm:justify-between"><div><p className="font-semibold">생성된 인스턴스</p><p className="mt-1 text-sm text-muted-foreground">조직 범위에 이 Common Control을 적용하면 통제 인스턴스가 생성됩니다.</p></div><Badge variant="secondary">{control.generatedInstances}개 적용</Badge></div>
          <div className="divide-y">{instances.slice(0, control.generatedInstances).map((instance) => <div className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between" key={instance.id}><div className="flex items-center gap-3"><span className="grid size-9 place-items-center rounded-lg bg-muted"><Boxes className="size-4" aria-hidden="true" /></span><div><p className="font-medium">{instance.name}</p><p className="text-sm text-muted-foreground">{instance.id} · {instance.type} · 담당 {instance.owner}</p></div></div><div className="flex gap-2"><Button asChild size="sm" variant="outline"><a href={`/instances/${instance.slug}`}><Network aria-hidden="true" /> 인스턴스 보기</a></Button><Button asChild size="sm"><a href={`/instances/${instance.slug}/controls/${control.id}`}><FileCheck2 aria-hidden="true" /> 통제 상세 <ArrowUpRight aria-hidden="true" /></a></Button></div></div>)}</div>
        </Card>
      </div>
    </AppShell>
  );
}
