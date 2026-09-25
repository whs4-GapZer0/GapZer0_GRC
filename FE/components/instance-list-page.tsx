"use client";

import { ChevronDown, ChevronRight, Plus, Search } from "lucide-react";
import { useMemo, useState } from "react";

import { PageHeader } from "@/components/page-header";
import { frameworkStats } from "@/lib/framework-catalog";
import { commonControls, controlItemPath, instances, type InstanceSummary, type InstanceType } from "@/lib/grc-mock-data";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

type InstanceFilter = InstanceType | "전체";

const typeFilters: InstanceFilter[] = ["전체", "법인", "서비스", "시스템"];
const ownerFilters = ["전체", ...Array.from(new Set(instances.map((instance) => instance.owner)))];

function coverage(instance: InstanceSummary) {
  return Math.round((instance.compliantControls / instance.appliedControls) * 100);
}

function ExpandedInstanceSummary({ instance }: { instance: InstanceSummary }) {
  const lowRate = [...instance.domainRates].sort((left, right) => left.rate - right.rate)[0];
  const failedControls = instance.failControls.map((id) => ({
    id,
    title: commonControls.find((control) => control.id === id)?.title ?? "검토가 필요한 통제",
  }));

  return (
    <section className="border-t bg-muted/20 px-4 py-5 sm:px-6" aria-label={`${instance.name} 통제 준수 요약`}>
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.6fr)_minmax(18rem,.7fr)]">
        <div className="min-w-0">
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1"><h3 className="font-semibold">도메인별 준수율</h3><p className="text-xs text-muted-foreground">Security Domain 15개 · 최저 {lowRate.name} {lowRate.rate}%</p></div>
          <div className="mt-3 grid gap-2 sm:grid-cols-2 2xl:grid-cols-3">
            {instance.domainRates.map((domain) => (
              <div key={domain.name} className="rounded-md border border-border/70 bg-background/70 px-3 py-2.5">
                <div className="flex items-start justify-between gap-2 text-xs"><span className="min-w-0 leading-4 text-muted-foreground">{domain.name}</span><strong className="shrink-0 text-foreground">{domain.rate}%</strong></div>
                <Progress className="mt-2 h-1.5" value={domain.rate} aria-label={`${domain.name} 준수율 ${domain.rate}%`} />
              </div>
            ))}
          </div>
        </div>
        <div className="min-w-0">
          <div className="flex items-center justify-between gap-3">
            <h3 className="font-semibold">Fail 상위 5개</h3>
            <Button asChild className="h-auto shrink-0 px-0" variant="link">
              <a href={`/instances/${instance.id}`}>전체 보기 <ChevronRight aria-hidden="true" /></a>
            </Button>
          </div>
          <div className="mt-3 space-y-2">
            {failedControls.map((control) => <a className="block rounded-md border bg-background px-3 py-2 transition-colors hover:border-primary/50 hover:bg-accent" href={controlItemPath(instance.id, control.id)} key={control.id}><span className="block font-mono text-xs text-muted-foreground">{control.id}</span><span className="mt-0.5 block truncate text-sm font-medium">{control.title}</span></a>)}
          </div>
        </div>
      </div>
    </section>
  );
}

export function InstanceListPage() {
  const [typeFilter, setTypeFilter] = useState<InstanceFilter>("전체");
  const [ownerFilter, setOwnerFilter] = useState("전체");
  const [query, setQuery] = useState("");
  const [openRows, setOpenRows] = useState<Record<string, boolean>>({});

  const filteredInstances = useMemo(() => instances.filter((instance) => {
    const typeMatches = typeFilter === "전체" || instance.type === typeFilter;
    const ownerMatches = ownerFilter === "전체" || instance.owner === ownerFilter;
    const queryMatches = instance.name.toLocaleLowerCase().includes(query.toLocaleLowerCase());
    return typeMatches && ownerMatches && queryMatches;
  }), [ownerFilter, query, typeFilter]);

  return (
    <>
      <PageHeader
        eyebrow="INSTANCE DIRECTORY"
        title="인스턴스 목록"
        description="법인·서비스·시스템 같은 조직 범위를 만들고 적용 통제의 준수 상태를 관리합니다."
        actions={
          <Dialog>
            <DialogTrigger asChild><Button><Plus aria-hidden="true" /> 새 인스턴스</Button></DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>새 인스턴스 생성</DialogTitle>
                <DialogDescription>생성하면 프레임워크 통제 {frameworkStats.total}개가 기본값 ‘적용’으로 생성됩니다. 해당 없는 통제는 이후 ‘비적용’으로 변경할 수 있습니다.</DialogDescription>
              </DialogHeader>
              <div className="grid gap-3 py-2">
                <Input aria-label="인스턴스 이름" placeholder="예: 신규 고객 서비스" />
                <Select defaultValue="서비스"><SelectTrigger className="w-full"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="법인">법인</SelectItem><SelectItem value="서비스">서비스</SelectItem><SelectItem value="시스템">시스템</SelectItem></SelectContent></Select>
              </div>
              <DialogFooter><Button type="button">초안 생성</Button></DialogFooter>
            </DialogContent>
          </Dialog>
        }
      />
      <section className="flex flex-col gap-3 rounded-lg border bg-card p-3 sm:flex-row" aria-label="인스턴스 필터">
        <Select value={typeFilter} onValueChange={(value) => setTypeFilter(value as InstanceFilter)}>
          <SelectTrigger aria-label="유형 필터"><SelectValue placeholder="유형" /></SelectTrigger>
          <SelectContent>{typeFilters.map((filter) => <SelectItem key={filter} value={filter}>{filter === "전체" ? "유형 전체" : filter}</SelectItem>)}</SelectContent>
        </Select>
        <Select value={ownerFilter} onValueChange={setOwnerFilter}>
          <SelectTrigger aria-label="담당자 필터"><SelectValue placeholder="담당자" /></SelectTrigger>
          <SelectContent>{ownerFilters.map((owner) => <SelectItem key={owner} value={owner}>{owner === "전체" ? "담당자 전체" : owner}</SelectItem>)}</SelectContent>
        </Select>
        <div className="relative flex-1"><Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden="true" /><Input value={query} onChange={(event) => setQuery(event.target.value)} className="pl-9" placeholder="인스턴스 검색" aria-label="인스턴스 검색" /></div>
      </section>
      <section className="mt-4 overflow-hidden rounded-lg border bg-card" aria-labelledby="instance-table-title">
        <div className="sr-only" id="instance-table-title">조직 범위 인스턴스 목록</div>
        <Table>
            <TableHeader><TableRow><TableHead className="w-[34%]">이름</TableHead><TableHead className="w-[12%]">유형</TableHead><TableHead className="w-[14%]">담당</TableHead><TableHead className="w-[16%]">적용 통제</TableHead><TableHead className="w-[24%]">준수율</TableHead></TableRow></TableHeader>
              {filteredInstances.map((instance) => (
                <Collapsible key={instance.id} open={openRows[instance.id] ?? false} onOpenChange={(open) => setOpenRows((rows) => ({ ...rows, [instance.id]: open }))} asChild>
                  <TableBody>
                    <TableRow className="group">
                      <TableCell className="min-w-48">
                        <div className="flex items-center gap-1">
                          <CollapsibleTrigger asChild><Button type="button" variant="ghost" size="icon" aria-label={`${instance.name} 요약 ${openRows[instance.id] ? "접기" : "펼치기"}`}><ChevronDown className={`transition-transform ${openRows[instance.id] ? "rotate-180" : ""}`} aria-hidden="true" /></Button></CollapsibleTrigger>
                          <Button asChild variant="link" className="h-auto p-0 font-semibold text-foreground"><a href={`/instances/${instance.id}`}>{instance.name}</a></Button>
                        </div>
                      </TableCell>
                      <TableCell>{instance.type}</TableCell><TableCell>{instance.owner}</TableCell>
                      <TableCell>{instance.appliedControls} / {instance.totalControls}</TableCell>
                      <TableCell><span className="font-semibold">{coverage(instance)}%</span><span className="ml-1 text-sm text-muted-foreground">({instance.compliantControls}/{instance.appliedControls})</span></TableCell>
                    </TableRow>
                    <CollapsibleContent asChild><TableRow><TableCell colSpan={5} className="p-0"><ExpandedInstanceSummary instance={instance} /></TableCell></TableRow></CollapsibleContent>
                  </TableBody>
                </Collapsible>
              ))}
              {filteredInstances.length === 0 ? <TableBody><TableRow><TableCell colSpan={5} className="py-12 text-center text-muted-foreground">조건에 맞는 인스턴스가 없습니다.</TableCell></TableRow></TableBody> : null}
          </Table>
      </section>
      <Card className="mt-4"><CardHeader><CardTitle>운영 기준</CardTitle><CardDescription>Coverage는 적용 상태인 Control만 분모에 포함합니다. 비적용 Control은 준수율 계산에서 제외됩니다.</CardDescription></CardHeader><CardContent className="text-sm text-muted-foreground">행 이름을 선택하면 해당 조직 범위의 통제 관리 페이지로 이동합니다.</CardContent></Card>
    </>
  );
}
