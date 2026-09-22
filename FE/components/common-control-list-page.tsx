"use client";

import { useMemo, useState } from "react";
import { ArrowUpRight, RotateCcw, Search } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { commonControls, type ControlClass } from "@/lib/grc-mock-data";

const classSummary: Array<{ id: "전체" | ControlClass; label: string; count: number; description: string }> = [
  { id: "전체", label: "전체", count: 120, description: "Framework_기초안 Control Catalog" },
  { id: "Common", label: "Common", count: 76, description: "ISMS-P · CSF 공통 통제" },
  { id: "Enhancement", label: "Enhancement", count: 29, description: "잔여 Gap 보완 통제" },
  { id: "Local", label: "Local", count: 15, description: "국내·개인정보 특화 통제" },
];

const domains = ["전체 도메인", ...Array.from(new Set(commonControls.map((control) => control.domain)))];

function classBadgeStyle(controlClass: ControlClass) {
  if (controlClass === "Common") return "border-teal-200 bg-teal-50 text-teal-800";
  if (controlClass === "Enhancement") return "border-amber-200 bg-amber-50 text-amber-800";
  return "border-violet-200 bg-violet-50 text-violet-800";
}

export function CommonControlListPage() {
  const [selectedClass, setSelectedClass] = useState<"전체" | ControlClass>("전체");
  const [selectedDomain, setSelectedDomain] = useState("전체 도메인");
  const [query, setQuery] = useState("");

  const visibleControls = useMemo(() => {
    const keyword = query.trim().toLowerCase();
    return commonControls.filter((control) => {
      const classMatches = selectedClass === "전체" || control.controlClass === selectedClass;
      const domainMatches = selectedDomain === "전체 도메인" || control.domain === selectedDomain;
      const queryMatches = !keyword || [control.id, control.title, control.owner, control.nistCsf, control.ismsP]
        .join(" ")
        .toLowerCase()
        .includes(keyword);
      return classMatches && domainMatches && queryMatches;
    });
  }, [query, selectedClass, selectedDomain]);

  function resetFilters() {
    setSelectedClass("전체");
    setSelectedDomain("전체 도메인");
    setQuery("");
  }

  return (
    <div className="space-y-5">
      <section className="page-heading" aria-labelledby="common-controls-title">
        <div>
          <p className="eyebrow">GAPZERO FRAMEWORK · FRAMEWORK_기초안</p>
          <h1 id="common-controls-title">Common Control 목록</h1>
          <p>Framework_기초안 Control Catalog를 기준으로 공통 통제와 생성된 인스턴스를 관리합니다.</p>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <Button type="button" variant="outline">추적성 보기</Button>
          <Button type="button" className="primary-button">변경 제안</Button>
        </div>
      </section>

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Control Catalog 현황">
        {classSummary.map((item) => (
          <button
            className="rounded-xl border bg-card p-4 text-left shadow-xs transition hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-sm focus-visible:outline-ring"
            key={item.id}
            onClick={() => setSelectedClass(item.id)}
            type="button"
          >
            <p className="text-xs font-semibold tracking-[0.12em] text-muted-foreground uppercase">{item.label === "전체" ? "Framework controls" : item.label}</p>
            <p className="mt-2 text-2xl font-semibold tracking-tight">{item.count}</p>
            <p className="mt-1 text-sm text-muted-foreground">{item.description}</p>
          </button>
        ))}
      </section>

      <Card className="overflow-hidden border shadow-xs">
        <div className="border-b p-4 sm:p-5">
          <div className="flex flex-col gap-3 xl:flex-row xl:items-end xl:justify-between">
            <div>
              <p className="text-sm font-semibold">Framework_기초안 · Control Catalog</p>
              <p className="mt-1 text-sm text-muted-foreground">Control Class, Security Domain, Owner, ISMS-P와 NIST CSF 매핑을 기준으로 관리합니다.</p>
            </div>
            <p className="text-sm text-muted-foreground">원본 Catalog 120개 · 대표 레코드 {commonControls.length}개</p>
          </div>

          <div className="mt-4 flex flex-col gap-3 lg:flex-row lg:items-center">
            <div className="flex flex-wrap gap-2" aria-label="Control Class 필터">
              {classSummary.map((item) => (
                <Button
                  className="h-8"
                  key={item.id}
                  onClick={() => setSelectedClass(item.id)}
                  size="sm"
                  type="button"
                  variant={selectedClass === item.id ? "default" : "outline"}
                >
                  {item.label} {item.count}
                </Button>
              ))}
            </div>
            <div className="flex flex-1 flex-col gap-2 sm:flex-row lg:justify-end">
              <div className="relative min-w-0 flex-1 lg:max-w-xs">
                <Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden="true" />
                <Input aria-label="Common Control 검색" className="pl-9" onChange={(event) => setQuery(event.target.value)} placeholder="Control ID, 통제명, 담당 검색" value={query} />
              </div>
              <Select onValueChange={setSelectedDomain} value={selectedDomain}>
                <SelectTrigger aria-label="Security Domain 필터" className="w-full sm:w-56"><SelectValue /></SelectTrigger>
                <SelectContent>{domains.map((domain) => <SelectItem key={domain} value={domain}>{domain}</SelectItem>)}</SelectContent>
              </Select>
              <Button onClick={resetFilters} size="sm" type="button" variant="ghost"><RotateCcw aria-hidden="true" /> 초기화</Button>
            </div>
          </div>
        </div>

        <Table className="min-w-[70rem]">
          <TableHeader>
            <TableRow>
              <TableHead className="w-[30%]">CONTROL</TableHead>
              <TableHead>CLASS</TableHead>
              <TableHead>SECURITY DOMAIN</TableHead>
              <TableHead>CONTROL OWNER</TableHead>
              <TableHead>ISMS-P</TableHead>
              <TableHead>NIST CSF</TableHead>
              <TableHead>GENERATED INSTANCES</TableHead>
              <TableHead><span className="sr-only">상세</span></TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {visibleControls.map((control) => (
              <TableRow key={control.id}>
                <TableCell className="align-top py-4">
                  <p className="font-semibold">{control.id} · {control.title}</p>
                  <p className="mt-1 line-clamp-2 text-xs leading-5 text-muted-foreground">{control.summary}</p>
                </TableCell>
                <TableCell className="align-top py-4"><Badge className={classBadgeStyle(control.controlClass)} variant="outline">{control.controlClass}</Badge></TableCell>
                <TableCell className="align-top py-4 text-sm">{control.domain}</TableCell>
                <TableCell className="align-top py-4 text-sm">{control.owner}</TableCell>
                <TableCell className="align-top py-4 font-mono text-xs">{control.ismsP}</TableCell>
                <TableCell className="align-top py-4 font-mono text-xs">{control.nistCsf}</TableCell>
                <TableCell className="align-top py-4"><Badge variant="secondary">{control.generatedInstances}개 인스턴스</Badge></TableCell>
                <TableCell className="align-top py-4"><Button asChild size="sm" variant="ghost"><a href={`/controls/${control.id}`}>상세 보기 <ArrowUpRight aria-hidden="true" /></a></Button></TableCell>
              </TableRow>
            ))}
            {visibleControls.length === 0 && (
              <TableRow><TableCell className="h-32 text-center text-muted-foreground" colSpan={8}>조건에 맞는 Common Control이 없습니다.</TableCell></TableRow>
            )}
          </TableBody>
        </Table>
      </Card>
    </div>
  );
}
