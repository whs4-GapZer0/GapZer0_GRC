/* eslint-disable @next/next/no-html-link-for-pages */
import { ArrowLeft, Download, FileArchive, Plus } from "lucide-react";
import { notFound } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { getInstance, getInstanceControlSummary, getInstanceOverview, listInstanceControls } from "@/lib/api-instance-service";
import type { InstanceComplianceMetric, InstanceType, LatestJudgment, Timestamp } from "@/lib/api-types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

const instanceTypeLabels: Record<InstanceType, string> = {
  legal_entity: "법인",
  business_unit: "사업부",
  system: "시스템",
  service: "서비스",
  data_domain: "데이터 영역",
  location: "사업장",
};

const judgmentLabels: Record<LatestJudgment, string> = {
  passed: "통과",
  failed: "개선 필요",
  untested: "미시험",
  blocked: "시험 불가",
  inconclusive: "판정 보류",
};

/** Display-only percentage of a server-computed metric; the numerator and denominator are shown as returned. */
function compliancePercent({ numerator, denominator }: InstanceComplianceMetric) {
  return denominator === 0 ? 0 : Math.round((numerator / denominator) * 100);
}

function formatDate(timestamp: Timestamp) {
  return timestamp.slice(0, 10).replaceAll("-", ".");
}

function formatShortDate(timestamp: Timestamp | null) {
  return timestamp ? `${timestamp.slice(5, 7)}/${timestamp.slice(8, 10)}` : "—";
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
      <section className="mt-6 overflow-hidden rounded-lg border bg-card" aria-labelledby="control-table-title">
        <div className="flex flex-col gap-3 border-b p-4 sm:flex-row sm:items-center sm:justify-between"><div><h2 id="control-table-title" className="font-semibold">Common Control</h2><p className="mt-1 text-sm text-muted-foreground">행을 선택하면 통제 항목 상세의 검증·재시험 탭으로 이동합니다.</p></div><Button type="button" variant="outline"><Download aria-hidden="true" /> 최신 증적 내보내기</Button></div>
        <Table>
          <colgroup><col className="w-[31%]" /><col className="w-[16%]" /><col className="w-[18%]" /><col className="w-[13%]" /><col className="w-[7%]" /><col className="w-[15%]" /></colgroup>
          <TableHeader><TableRow className="hover:bg-transparent"><TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">Common Control</TableHead><TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">도메인</TableHead><TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">최신 판정</TableHead><TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">최근 시험일</TableHead><TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">증적</TableHead><TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">담당</TableHead></TableRow></TableHeader>
          <TableBody>
            {register.data.map((row) => <TableRow key={row.instance_control_id}><TableCell className="px-4 py-4 align-middle"><Button asChild variant="link" className="h-auto w-full min-w-0 justify-start p-0 text-left text-foreground hover:no-underline"><a className="block min-w-0" href={`/control-items/${row.instance_control_id}`}><span className="block font-mono text-xs text-muted-foreground">{row.common_control.control_key}</span><span className="mt-1 block font-semibold leading-5">{row.common_control.title}</span></a></Button></TableCell><TableCell className="px-4 py-4 align-middle text-sm leading-5">{row.common_control.domain}</TableCell><TableCell className="px-4 py-4 align-middle"><StatusBadge status={judgmentLabels[row.latest_judgment]} /></TableCell><TableCell className="px-4 py-4 align-middle text-sm">{formatShortDate(row.latest_tested_at)}</TableCell><TableCell className="px-4 py-4 text-center align-middle text-sm">{row.evidence_count}</TableCell><TableCell className="px-4 py-4 align-middle text-sm">{row.owner.display_name}</TableCell></TableRow>)}
          </TableBody>
        </Table>
      </section>
    </AppShell>
  );
}
