"use client";

import { ChevronDown, ChevronRight, Plus, Search } from "lucide-react";
import { useMemo, useState } from "react";

import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { instances, type InstanceSummary, type InstanceType } from "@/lib/grc-mock-data";
import { Badge } from "@/components/ui/badge";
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
  return (
    <section className="border-t bg-muted/30 px-4 py-4 sm:px-6" aria-label={`${instance.name} 통제 준수 요약`}>
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="min-w-0">
          <h3 className="font-semibold">도메인별 준수율</h3>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {instance.domainRates.map((domain) => (
              <div key={domain.name} className="grid grid-cols-[minmax(7rem,1fr)_minmax(6rem,1fr)_auto] items-center gap-3 text-sm">
                <span>{domain.name}</span>
                <Progress value={domain.rate} aria-label={`${domain.name} 준수율 ${domain.rate}%`} />
                <strong>{domain.rate}%</strong>
              </div>
            ))}
          </div>
        </div>
        <div className="min-w-0">
          <h3 className="font-semibold">Fail 상위 5개</h3>
          <div className="mt-3 flex flex-wrap gap-2">
            {instance.failControls.map((control) => <Badge key={control} variant="outline" className="font-mono">{control}</Badge>)}
          </div>
          <Button asChild variant="link" className="mt-2 h-auto px-0">
            <a href={`/instances/${instance.slug}`}>전체 보기 <ChevronRight aria-hidden="true" /></a>
          </Button>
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
                <DialogDescription>생성하면 Common Control 120개가 기본값 ‘적용’으로 생성됩니다. 해당 없는 통제는 이후 ‘비적용’으로 변경할 수 있습니다.</DialogDescription>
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
        <div className="overflow-x-auto">
          <Table>
            <TableHeader><TableRow><TableHead>이름</TableHead><TableHead>유형</TableHead><TableHead>담당</TableHead><TableHead>적용 통제</TableHead><TableHead>준수율</TableHead><TableHead>미결 이슈</TableHead></TableRow></TableHeader>
              {filteredInstances.map((instance) => (
                <Collapsible key={instance.id} open={openRows[instance.id] ?? false} onOpenChange={(open) => setOpenRows((rows) => ({ ...rows, [instance.id]: open }))} asChild>
                  <TableBody>
                    <TableRow className="group">
                      <TableCell className="min-w-48">
                        <div className="flex items-center gap-1">
                          <CollapsibleTrigger asChild><Button type="button" variant="ghost" size="icon" aria-label={`${instance.name} 요약 ${openRows[instance.id] ? "접기" : "펼치기"}`}><ChevronDown className={`transition-transform ${openRows[instance.id] ? "rotate-180" : ""}`} aria-hidden="true" /></Button></CollapsibleTrigger>
                          <Button asChild variant="link" className="h-auto p-0 font-semibold text-foreground"><a href={`/instances/${instance.slug}`}>{instance.name}</a></Button>
                        </div>
                      </TableCell>
                      <TableCell>{instance.type}</TableCell><TableCell>{instance.owner}</TableCell>
                      <TableCell>{instance.appliedControls} / {instance.totalControls}</TableCell>
                      <TableCell><span className="font-semibold">{coverage(instance)}%</span><span className="ml-1 text-sm text-muted-foreground">({instance.compliantControls}/{instance.appliedControls})</span></TableCell>
                      <TableCell>{instance.openIssues > 0 ? <StatusBadge status={`${instance.openIssues}건 확인 필요`} /> : "0"}</TableCell>
                    </TableRow>
                    <CollapsibleContent asChild><TableRow><TableCell colSpan={6} className="p-0"><ExpandedInstanceSummary instance={instance} /></TableCell></TableRow></CollapsibleContent>
                  </TableBody>
                </Collapsible>
              ))}
              {filteredInstances.length === 0 ? <TableBody><TableRow><TableCell colSpan={6} className="py-12 text-center text-muted-foreground">조건에 맞는 인스턴스가 없습니다.</TableCell></TableRow></TableBody> : null}
          </Table>
        </div>
      </section>
      <Card className="mt-4"><CardHeader><CardTitle>운영 기준</CardTitle><CardDescription>Coverage는 적용 상태인 Control만 분모에 포함합니다. 비적용 Control은 준수율 계산에서 제외됩니다.</CardDescription></CardHeader><CardContent className="text-sm text-muted-foreground">행 이름을 선택하면 해당 조직 범위의 통제 관리 페이지로 이동합니다.</CardContent></Card>
    </>
  );
}
