"use client";

import { useMemo, useState } from "react";
import { RotateCcw, Search } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Input } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle } from "@/components/ui/sheet";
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
import { commonControls, controlItemsForCommonControl, normalizeControlCode, type ControlClass } from "@/lib/grc-mock-data";
import { frameworkStats } from "@/lib/framework-catalog";
import { matchesMapping, type MappingFilter } from "@/lib/catalog-mapping";
import { frameworkControlDetails } from "@/lib/framework-control-details";
import { useRouter, useSearchParams } from "next/navigation";

const classSummary: Array<{ id: "전체" | ControlClass; label: string; count: number; description: string }> = [
  { id: "전체", label: "전체", count: frameworkStats.total, description: "Framework v0.1 Control Catalog" },
  { id: "Common", label: "Common", count: frameworkStats.classes.Common, description: "ISMS-P · CSF 공통 통제" },
  { id: "Enhancement", label: "Enhancement", count: frameworkStats.classes.Enhancement, description: "잔여 Gap 보완 통제" },
  { id: "Local", label: "Local", count: frameworkStats.classes.Local, description: "국내·개인정보 특화 통제" },
];

const domains = ["전체 도메인", ...Array.from(new Set(commonControls.map((control) => control.domain)))];

export function CommonControlListPage() {
  const searchParams = useSearchParams();
  const initialClass = searchParams.get("class");
  const [selectedClass, setSelectedClass] = useState<"전체" | ControlClass>(initialClass === "Common" || initialClass === "Enhancement" || initialClass === "Local" ? initialClass : "전체");
  const initialMapping = searchParams.get("mapping");
  const [mapping, setMapping] = useState<MappingFilter>(initialMapping === "isms" || initialMapping === "csf" || initialMapping === "both" ? initialMapping : "all");
  const [selectedDomain, setSelectedDomain] = useState("전체 도메인");
  const [query, setQuery] = useState("");
  const [selectedControl, setSelectedControl] = useState<(typeof commonControls)[number] | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);
  const router = useRouter();
  const requestedControl = useMemo(() => {
    const requestedControlId = searchParams.get("control");
    return requestedControlId ? commonControls.find((control) => control.id === normalizeControlCode(requestedControlId)) ?? null : null;
  }, [searchParams]);
  const activeControl = selectedControl ?? requestedControl;
  const activeControlDetail = activeControl ? frameworkControlDetails[activeControl.id] : undefined;
  const generatedControlItems = activeControl ? controlItemsForCommonControl(activeControl.id) : [];

  const visibleControls = useMemo(() => {
    const keyword = query.trim().toLowerCase();
    return commonControls.filter((control) => {
      const classMatches = selectedClass === "전체" || control.controlClass === selectedClass;
      const domainMatches = selectedDomain === "전체 도메인" || control.domain === selectedDomain;
      const queryMatches = !keyword || [control.id, control.title, control.owner, control.nistCsf, control.ismsP]
        .join(" ")
        .toLowerCase()
        .includes(keyword);
      return classMatches && domainMatches && queryMatches && matchesMapping(control, mapping);
    });
  }, [query, selectedClass, selectedDomain, mapping]);

  function resetFilters() {
    setSelectedClass("전체");
    setSelectedDomain("전체 도메인");
    setQuery("");
    setMapping("all");
  }

  function openControl(control: (typeof commonControls)[number]) {
    setSelectedControl(control);
    setDetailOpen(true);
  }

  return (
    <div className="space-y-5">
      <section className="page-heading" aria-labelledby="common-controls-title">
        <div>
          <p className="eyebrow">GAPZERO FRAMEWORK · FRAMEWORK v0.1</p>
          <h1 id="common-controls-title">Common Control 목록</h1>
          <p>Framework v0.1 Control Catalog의 Control ID와 운영 문장을 기준으로 통제를 탐색합니다.</p>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <Button type="button" variant="outline">추적성 보기</Button>
          <Button type="button" className="primary-button">변경 제안</Button>
        </div>
      </section>

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Control Catalog 현황">
        {classSummary.map((item) => (
          <Button
            className="flex h-auto flex-col items-start justify-start gap-0 rounded-xl border bg-card p-4 text-left whitespace-normal shadow-xs transition hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-sm focus-visible:outline-ring"
            key={item.id}
            onClick={() => setSelectedClass(item.id)}
            type="button"
            variant="outline"
          >
            <p className="text-xs font-semibold tracking-[0.12em] text-muted-foreground uppercase">{item.label === "전체" ? "Framework controls" : item.label}</p>
            <p className="mt-2 text-2xl font-semibold tracking-tight">{item.count}</p>
            <p className="mt-1 text-sm text-muted-foreground">{item.description}</p>
          </Button>
        ))}
      </section>

      <Card className="@container overflow-hidden border shadow-xs [&_[data-slot=table-container]]:overflow-x-auto">
        <div className="border-b p-4 sm:p-5">
          <div className="flex flex-col gap-3 xl:flex-row xl:items-end xl:justify-between">
            <div>
              <p className="text-sm font-semibold">Framework v0.1 · Control Catalog</p>
              <p className="mt-1 text-sm text-muted-foreground">분류는 위 필터에서 선택하고, 목록에서는 통제와 Control Statement만 빠르게 검토합니다.</p>
            </div>
            <p className="text-sm text-muted-foreground">원본 Catalog {frameworkStats.total}개 · 검색 결과 {visibleControls.length}개</p>
          </div>

          <div className="mt-4 flex flex-col gap-3 @min-[64rem]:flex-row @min-[64rem]:items-center">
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
            <div className="flex min-w-0 flex-1 flex-col gap-2 @min-[36rem]:flex-row @min-[64rem]:justify-end">
              <div className="relative min-w-0 flex-1 @min-[64rem]:max-w-xs">
                <Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden="true" />
                <Input aria-label="Common Control 검색" className="pl-9" onChange={(event) => setQuery(event.target.value)} placeholder="Control ID, 통제명, 담당 검색" value={query} />
              </div>
              <Select onValueChange={setSelectedDomain} value={selectedDomain}>
                <SelectTrigger aria-label="Security Domain 필터" className="w-full @min-[36rem]:w-56"><SelectValue /></SelectTrigger>
                <SelectContent>{domains.map((domain) => <SelectItem key={domain} value={domain}>{domain}</SelectItem>)}</SelectContent>
              </Select>
              <Button onClick={resetFilters} size="sm" type="button" variant="ghost"><RotateCcw aria-hidden="true" /> 초기화</Button>
            </div>
          </div>
        </div>

        <div className="px-4 sm:px-5"><label className="flex flex-wrap items-center gap-2 text-sm">매핑 기준<select aria-label="매핑 기준 필터" className="rounded-md border bg-background px-3 py-2" value={mapping} onChange={event => setMapping(event.target.value as MappingFilter)}><option value="all">전체 매핑</option><option value="isms">ISMS-P 연결</option><option value="csf">NIST CSF 연결</option><option value="both">양쪽 모두 연결</option></select></label></div>
        <Table className="min-w-[40rem]">
          <colgroup>
            <col className="w-[34%]" />
            <col className="w-[66%]" />
          </colgroup>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="h-12 px-5 text-xs font-semibold tracking-[0.08em] text-muted-foreground">CONTROL</TableHead>
              <TableHead className="h-12 px-5 text-xs font-semibold tracking-[0.08em] text-muted-foreground">CONTROL STATEMENT</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {visibleControls.map((control) => (
              <TableRow className="group" key={control.id}>
                <TableCell className="px-5 py-4 align-middle">
                  <Button className="h-auto w-full min-w-0 flex-col items-start justify-start gap-1 rounded-sm p-0 text-left font-semibold whitespace-normal leading-6 text-foreground hover:text-primary" onClick={() => openControl(control)} type="button" variant="link">
                    <span className="max-w-full font-mono text-xs wrap-anywhere text-muted-foreground">{control.id}</span>
                    <span className="w-full min-w-0 text-base wrap-anywhere">{control.title}</span>
                  </Button>
                </TableCell>
                <TableCell className="px-5 py-4 align-middle text-sm leading-6 text-muted-foreground">
                  <span className="block whitespace-pre-line wrap-anywhere transition-colors group-hover:text-foreground">{control.summary}</span>
                </TableCell>
              </TableRow>
            ))}
            {visibleControls.length === 0 && (
              <TableRow><TableCell className="h-32 text-center text-muted-foreground" colSpan={2}>조건에 맞는 Common Control이 없습니다.</TableCell></TableRow>
            )}
          </TableBody>
        </Table>
      </Card>

      <Sheet open={detailOpen || Boolean(requestedControl)} onOpenChange={(open) => { setDetailOpen(open); if (!open && requestedControl) router.replace("/controls"); }}>
        <SheetContent className="w-full gap-0 overflow-y-auto p-0 sm:max-w-xl" side="right">
          {activeControl && activeControlDetail ? <>
            <SheetHeader className="border-b px-6 py-6 pr-12">
              <SheetDescription className="font-mono text-xs">{activeControl.id}</SheetDescription>
              <SheetTitle className="mt-1 text-xl leading-7">{activeControl.title}</SheetTitle>
              <Badge className="mt-3 w-fit" variant="secondary">{activeControl.controlClass}</Badge>
            </SheetHeader>
            <div className="space-y-6 px-6 py-6">
              <section><h2 className="text-sm font-semibold">Control Objective</h2><p className="mt-2 whitespace-pre-line text-sm leading-6 text-muted-foreground">{activeControlDetail.objective}</p></section>
              <section><h2 className="text-sm font-semibold">Control Statement</h2><p className="mt-2 whitespace-pre-line text-sm leading-6 text-muted-foreground">{activeControl.summary}</p></section>
              <section aria-labelledby="control-application-title">
                <div className="flex items-baseline justify-between gap-3">
                  <h2 className="text-sm font-semibold" id="control-application-title">적용 및 책임</h2>
                  <span className="text-xs text-muted-foreground">Framework v0.1 기준</span>
                </div>
                <dl className="mt-3 grid gap-3 sm:grid-cols-2">
                  <div className="rounded-lg border bg-muted/30 p-3 sm:col-span-2">
                    <dt className="text-xs text-muted-foreground">적용 조건</dt>
                    <dd className="mt-1 text-sm leading-6">{activeControlDetail.applicability}</dd>
                  </div>
                  <div className="rounded-lg border p-3">
                    <dt className="text-xs text-muted-foreground">Control Owner</dt>
                    <dd className="mt-1 text-sm font-medium leading-6">{activeControlDetail.owner}</dd>
                  </div>
                  <div className="rounded-lg border p-3">
                    <dt className="text-xs text-muted-foreground">Stakeholders</dt>
                    <dd className="mt-1 text-sm leading-6">{activeControlDetail.stakeholders}</dd>
                  </div>
                  <div className="rounded-lg border p-3">
                    <dt className="text-xs text-muted-foreground">매핑된 ISMS-P 항목</dt>
                    <dd className="mt-1 font-mono text-sm">{activeControlDetail.ismsP || "매핑 없음"}</dd>
                  </div>
                  <div className="rounded-lg border p-3">
                    <dt className="text-xs text-muted-foreground">매핑된 CSF 항목</dt>
                    <dd className="mt-1 font-mono text-sm">{activeControlDetail.nistCsf || "매핑 없음"}</dd>
                  </div>
                </dl>
              </section>
              <section aria-labelledby="control-operation-title">
                <h2 className="text-sm font-semibold" id="control-operation-title">운영·평가 기준</h2>
                <Accordion className="mt-3 rounded-lg border px-3" defaultValue={["implementation-guide"]} type="multiple">
                  <AccordionItem value="implementation-guide">
                    <AccordionTrigger className="text-sm font-medium hover:no-underline">Implementation Guide</AccordionTrigger>
                    <AccordionContent className="whitespace-pre-line text-sm leading-6 text-muted-foreground">{activeControlDetail.implementationGuide}</AccordionContent>
                  </AccordionItem>
                  <AccordionItem value="assessment-questions">
                    <AccordionTrigger className="text-sm font-medium hover:no-underline">Assessment Questions</AccordionTrigger>
                    <AccordionContent className="whitespace-pre-line text-sm leading-6 text-muted-foreground">{activeControlDetail.assessmentQuestions}</AccordionContent>
                  </AccordionItem>
                  <AccordionItem value="evidence">
                    <AccordionTrigger className="text-sm font-medium hover:no-underline">Evidence</AccordionTrigger>
                    <AccordionContent className="whitespace-pre-line text-sm leading-6 text-muted-foreground">{activeControlDetail.evidence}</AccordionContent>
                  </AccordionItem>
                  {activeControlDetail.ismsPLimitation ? <AccordionItem value="isms-p-limitation">
                    <AccordionTrigger className="text-sm font-medium hover:no-underline">ISMS-P Limitation</AccordionTrigger>
                    <AccordionContent className="whitespace-pre-line text-sm leading-6 text-muted-foreground">{activeControlDetail.ismsPLimitation}</AccordionContent>
                  </AccordionItem> : null}
                  {activeControlDetail.csfCoverage ? <AccordionItem value="csf-coverage">
                    <AccordionTrigger className="text-sm font-medium hover:no-underline">CSF Coverage</AccordionTrigger>
                    <AccordionContent className="whitespace-pre-line text-sm leading-6 text-muted-foreground">{activeControlDetail.csfCoverage}</AccordionContent>
                  </AccordionItem> : null}
                </Accordion>
              </section>
              <section><div className="flex items-center justify-between gap-3"><h2 className="text-sm font-semibold">생성된 통제 항목</h2><span className="text-xs text-muted-foreground">{generatedControlItems.length}개 적용</span></div><div className="mt-3 space-y-2">{generatedControlItems.map((controlItem) => <a className="block rounded-lg border px-3 py-3 transition-colors hover:border-primary/50 hover:bg-accent" href={`/control-items/${controlItem.id}`} key={controlItem.id}><p className="text-sm font-medium">{controlItem.scope.name}</p><p className="mt-1 text-xs text-muted-foreground">{controlItem.id} · {controlItem.scope.type} · 담당 {controlItem.scope.owner}</p></a>)}</div></section>
            </div>
            <SheetFooter className="border-t bg-background px-6 py-4"><Button className="w-full" onClick={() => { setDetailOpen(false); if (requestedControl) router.replace("/controls"); }} type="button">목록에서 계속 탐색</Button></SheetFooter>
          </> : null}
        </SheetContent>
      </Sheet>
    </div>
  );
}
