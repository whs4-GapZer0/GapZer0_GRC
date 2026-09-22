"use client";

/* eslint-disable @next/next/no-html-link-for-pages */
import { ArrowLeft, Download, FileArchive, Plus } from "lucide-react";
import { useParams } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { findInstance } from "@/lib/grc-mock-data";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

type DomainRate = { name: string; rate: number };
type ControlRow = { id: string; name: string; domain: string; result: string; testedAt: string; evidence: number; owner: string };

const domainRates: DomainRate[] = [
  { name: "Governance", rate: 82 }, { name: "Asset management", rate: 75 }, { name: "IAM", rate: 60 }, { name: "Human resource security", rate: 54 }, { name: "Information protection", rate: 47 },
  { name: "Info. security assurance", rate: 68 }, { name: "Legal and compliance", rate: 71 }, { name: "Secure configuration", rate: 38 }, { name: "Supplier relationships", rate: 22 }, { name: "Continuity", rate: 30 },
  { name: "Application security", rate: 41 }, { name: "System & network security", rate: 44 }, { name: "Physical security", rate: 12 }, { name: "Threat & vulnerability", rate: 26 }, { name: "Info. security event mgmt", rate: 18 },
];

const controls: ControlRow[] = [
  { id: "GZ-GOV-001", name: "전략 결과 검토·방향 조정", domain: "Governance", result: "통과", testedAt: "09/28", evidence: 2, owner: "김대리" },
  { id: "GZ-GOV-002", name: "조직 맥락 기반 사이버보안 정책 수립·시행", domain: "Governance", result: "개선 필요", testedAt: "09/29", evidence: 1, owner: "박과장" },
  { id: "GZ-GOV-003", name: "변화 반영 정책 검토·갱신·시행", domain: "Governance", result: "미시험", testedAt: "—", evidence: 0, owner: "—" },
  { id: "GZ-GOV-004", name: "위험관리 목표 수립·합의", domain: "Governance", result: "통과", testedAt: "09/20", evidence: 3, owner: "김대리" },
  { id: "GZ-GOV-005", name: "위험선호도·위험허용치 관리", domain: "Governance", result: "확인 대기", testedAt: "09/15", evidence: 1, owner: "이과장" },
  { id: "GZ-GOV-006", name: "위험 대응 방향 수립·전달", domain: "Governance", result: "개선 필요", testedAt: "09/10", evidence: 0, owner: "박과장" },
];

export default function InstanceManagementPage() {
  const routeParams = useParams<{ instanceId?: string }>();
  const instance = findInstance(routeParams?.instanceId ?? "customer-service-a");
  const coverage = Math.round((instance.compliantControls / instance.appliedControls) * 100);

  return (
    <AppShell current="instances" title={`${instance.name} 통제 관리`}>
      <PageHeader
        eyebrow="INSTANCE CONTROL MANAGEMENT"
        title={instance.name}
        description={`${instance.type} · 담당 ${instance.owner} · 생성일 2026.03.02`}
        actions={<div className="flex flex-wrap gap-2"><Button asChild variant="outline"><a href="/instances"><ArrowLeft aria-hidden="true" /> 목록으로</a></Button><Button type="button" variant="outline"><FileArchive aria-hidden="true" /> 감사 패키지 생성</Button><Button type="button"><Plus aria-hidden="true" /> 통제 적용</Button></div>}
      />
      <section className="grid gap-4 md:grid-cols-3" aria-label="인스턴스 준수 요약">
        <Card className="gap-2 py-5"><CardHeader className="gap-1 px-5 pb-0"><CardDescription>Coverage</CardDescription><CardTitle className="text-3xl">{coverage}% <span className="text-base font-medium text-muted-foreground">({instance.compliantControls}/{instance.appliedControls})</span></CardTitle></CardHeader><CardContent className="px-5 pt-0 text-sm text-muted-foreground">적용 Control만 분모에 포함</CardContent></Card>
        <Card className="gap-2 py-5"><CardHeader className="gap-1 px-5 pb-0"><CardDescription>Overdue</CardDescription><CardTitle className="text-3xl">{instance.openIssues}건</CardTitle></CardHeader><CardContent className="px-5 pt-0 text-sm text-muted-foreground">확인 또는 조치 기한 경과</CardContent></Card>
        <Card className="gap-2 py-5"><CardHeader className="gap-1 px-5 pb-0"><CardDescription>Fail</CardDescription><CardTitle className="text-3xl">{instance.failControls.length + 3}건</CardTitle></CardHeader><CardContent className="px-5 pt-0 text-sm text-muted-foreground">개선 또는 예외 검토가 필요한 시험</CardContent></Card>
      </section>
      <section className="mt-6 rounded-lg border bg-card p-5" aria-labelledby="domain-coverage-title">
        <div className="flex items-start justify-between gap-3"><div><h2 id="domain-coverage-title" className="font-semibold">도메인별 준수율</h2><p className="mt-1 text-sm text-muted-foreground">Security Domain 15개 · 적용 Control 기준</p></div><Badge variant="secondary">FRAMEWORK v0.1</Badge></div>
        <div className="mt-5 grid gap-x-10 gap-y-3 lg:grid-cols-2">
          {domainRates.map((domain) => <div key={domain.name} className="grid grid-cols-[minmax(8rem,1fr)_minmax(7rem,1.3fr)_auto] items-center gap-3 text-sm"><span>{domain.name}</span><Progress value={domain.rate} aria-label={`${domain.name} 준수율 ${domain.rate}%`} /><strong>{domain.rate}%</strong></div>)}
        </div>
      </section>
      <section className="mt-6 overflow-hidden rounded-lg border bg-card" aria-labelledby="control-table-title">
        <div className="flex flex-col gap-3 border-b p-4 sm:flex-row sm:items-center sm:justify-between"><div><h2 id="control-table-title" className="font-semibold">Common Control</h2><p className="mt-1 text-sm text-muted-foreground">행을 선택하면 통제 인스턴스 상세의 검증·재시험 탭으로 이동합니다.</p></div><Button type="button" variant="outline"><Download aria-hidden="true" /> 최신 증적 내보내기</Button></div>
        <Table>
          <colgroup><col className="w-[31%]" /><col className="w-[16%]" /><col className="w-[18%]" /><col className="w-[13%]" /><col className="w-[7%]" /><col className="w-[15%]" /></colgroup>
          <TableHeader><TableRow className="hover:bg-transparent"><TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">Common Control</TableHead><TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">도메인</TableHead><TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">최신 판정</TableHead><TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">최근 시험일</TableHead><TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">증적</TableHead><TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">담당</TableHead></TableRow></TableHeader>
          <TableBody>
            {controls.map((control) => <TableRow key={control.id}><TableCell className="px-4 py-4 align-middle"><Button asChild variant="link" className="h-auto w-full min-w-0 justify-start p-0 text-left text-foreground hover:no-underline"><a className="block min-w-0" href={`/instances/${instance.slug}/controls/${control.id.toLocaleLowerCase()}`}><span className="block font-mono text-xs text-muted-foreground">{control.id}</span><span className="mt-1 block font-semibold leading-5">{control.name}</span></a></Button></TableCell><TableCell className="px-4 py-4 align-middle text-sm leading-5">{control.domain}</TableCell><TableCell className="px-4 py-4 align-middle"><StatusBadge status={control.result} /></TableCell><TableCell className="px-4 py-4 align-middle text-sm">{control.testedAt}</TableCell><TableCell className="px-4 py-4 text-center align-middle text-sm">{control.evidence}</TableCell><TableCell className="px-4 py-4 align-middle text-sm">{control.owner}</TableCell></TableRow>)}
          </TableBody>
        </Table>
      </section>
    </AppShell>
  );
}
