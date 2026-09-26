/* eslint-disable @next/next/no-html-link-for-pages */
import { ArrowLeft, FileArchive, Plus } from "lucide-react";
import { notFound } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { PageHeader } from "@/components/page-header";
import { InstanceControlRegister } from "@/components/instance-control-register";
import { getInstance, getInstanceControlSummary, getInstanceOverview, listInstanceControls } from "@/lib/api-instance-service";
import type { Timestamp } from "@/lib/api-types";
import { compliancePercent, instanceTypeLabels } from "@/lib/instance-display";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";


function formatDate(timestamp: Timestamp) {
  return timestamp.slice(0, 10).replaceAll("-", ".");
}


export default async function InstanceManagementPage({ params }: { params: Promise<{ instanceId: string }> }) {
  const { instanceId } = await params;
  const [instance, overview, register, controlSummary] = await Promise.all([
    getInstance(instanceId),
    getInstanceOverview(instanceId),
    listInstanceControls(instanceId),
    getInstanceControlSummary(instanceId),
  ]);
  if (!instance || !overview || !register || !controlSummary) notFound();

  const { compliance } = overview;
  const domains = [...controlSummary.domains].sort((a, b) => a.display_order - b.display_order);

  return (
    <AppShell current="instances" title={`${instance.name} 통제 관리`}>
      <PageHeader
        eyebrow="INSTANCE CONTROL MANAGEMENT"
        title={instance.name}
        description={`${instanceTypeLabels[instance.type]} · 담당 ${instance.owner?.display_name ?? "—"} · 생성일 ${formatDate(instance.created_at)}`}
        actions={<div className="flex flex-wrap gap-2"><Button asChild variant="outline"><a href="/instances"><ArrowLeft aria-hidden="true" /> 목록으로</a></Button><Button type="button" variant="outline"><FileArchive aria-hidden="true" /> 감사 패키지 생성</Button><Button type="button"><Plus aria-hidden="true" /> 통제 적용</Button></div>}
      />
      <section className="grid gap-4 md:grid-cols-3" aria-label="인스턴스 준수 요약">
        <Card className="gap-2 py-5"><CardHeader className="gap-1 px-5 pb-0"><CardDescription>Coverage</CardDescription><CardTitle className="text-3xl">{compliancePercent(compliance)}% <span className="text-base font-medium text-muted-foreground">({compliance.numerator}/{compliance.denominator})</span></CardTitle></CardHeader><CardContent className="px-5 pt-0 text-sm text-muted-foreground">전체 통제 항목 기준 · {formatDate(compliance.as_of)} 집계</CardContent></Card>
        <Card className="gap-2 py-5"><CardHeader className="gap-1 px-5 pb-0"><CardDescription>Overdue</CardDescription><CardTitle className="text-3xl">{overview.evidence.overdue}건</CardTitle></CardHeader><CardContent className="px-5 pt-0 text-sm text-muted-foreground">증적 제출 기한 경과</CardContent></Card>
        <Card className="gap-2 py-5"><CardHeader className="gap-1 px-5 pb-0"><CardDescription>Fail</CardDescription><CardTitle className="text-3xl">{compliance.failed}건</CardTitle></CardHeader><CardContent className="px-5 pt-0 text-sm text-muted-foreground">개선 또는 예외 검토가 필요한 시험</CardContent></Card>
      </section>
      <section className="mt-6 rounded-lg border bg-card p-5" aria-labelledby="domain-coverage-title">
        <div className="flex items-start justify-between gap-3"><div><h2 id="domain-coverage-title" className="font-semibold">도메인별 준수율</h2><p className="mt-1 text-sm text-muted-foreground">Security Domain {domains.length}개 · 전체 통제 항목 기준</p></div><Badge variant="secondary">FRAMEWORK v0.1</Badge></div>
        <div className="mt-5 grid gap-x-10 gap-y-3 lg:grid-cols-2">
          {domains.map(({ domain, compliance: domainCompliance }) => {
            const rate = compliancePercent(domainCompliance);
            return <div key={domain} className="grid grid-cols-[minmax(8rem,1fr)_minmax(7rem,1.3fr)_auto] items-center gap-3 text-sm"><span>{domain}</span><Progress value={rate} aria-label={`${domain} 준수율 ${rate}% (${domainCompliance.numerator}/${domainCompliance.denominator})`} /><strong>{rate}%</strong></div>;
          })}
        </div>
      </section>
      <InstanceControlRegister rows={register.data} />
    </AppShell>
  );
}
