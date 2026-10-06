"use client";

import { useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ChevronDown, RotateCcw, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Input } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { FrameworkReleaseBadge, ReleaseHistory } from "@/components/framework-navigation";
import type { FrameworkRelease } from "@/lib/api-framework-service";
import { sortFrameworkControls } from "@/lib/framework-order";

const classes = { common: "Common", enhancement: "Enhancement", local: "Local" } as const;
const classDescriptions = {
  common: { title: "공통 통제", description: "ISMS-P와 NIST CSF의 요구사항이 충분히 겹치는 영역을 다루는 공통 통제입니다." },
  enhancement: { title: "보완 통제", description: "ISMS-P만으로 충분히 다루기 어려운 CSF 요구사항을 보완하는 통제입니다. 관련 ISMS-P 항목이 연결될 수도 있습니다." },
  local: { title: "국내 기준 통제", description: "CSF에 직접 매핑되지 않지만 국내 기준에서 유지하는 통제입니다." },
} as const;
const mappingOptions = [
  { value: "all", label: "전체 매핑" },
  { value: "isms", label: "ISMS-P 연결" },
  { value: "csf", label: "NIST CSF 연결" },
  { value: "both", label: "양쪽 모두 연결" },
] as const;
export function CommonControlListPage({ release }: { release: FrameworkRelease }) {
  const params = useSearchParams();
  const router = useRouter();
  const [selectedClass, setSelectedClass] = useState(params.get("class")?.toLowerCase() ?? "all");
  const [mapping, setMapping] = useState(params.get("mapping") ?? "all");
  const [advancedFiltersOpen, setAdvancedFiltersOpen] = useState(() => mappingOptions.some(option => option.value !== "all" && option.value === params.get("mapping")));
  const [domain, setDomain] = useState("all");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const requested = params.get("control");
  const controls = useMemo(() => sortFrameworkControls(release.common_controls), [release.common_controls]);
  const active = controls.find(control => control.id === (selected ?? requested) || control.control_key === (selected ?? requested));
  const validClass = Object.keys(classes).includes(selectedClass) ? selectedClass : "all";
  const activeMapping = mappingOptions.find(option => option.value !== "all" && option.value === mapping);
  const keyword = query.trim().toLowerCase();
  const visible = controls.filter(control => (validClass === "all" || control.control_class === validClass)
    && (domain === "all" || control.domain === domain)
    && (!keyword || [control.control_key, control.title, control.responsible_role, ...control.mapped_isms_p_items, ...control.mapped_csf_items].join(" ").toLowerCase().includes(keyword))
    && (mapping !== "isms" && mapping !== "both" || control.mapped_isms_p_items.length > 0)
    && (mapping !== "csf" && mapping !== "both" || control.mapped_csf_items.length > 0));
  const summary = [
    { id: "all", label: "전체", title: "전체 통제", description: "선택한 발행본에 포함된 모든 분류의 통제를 확인합니다.", count: controls.length },
    ...(Object.keys(classes) as (keyof typeof classes)[]).map(id => ({
      id, label: classes[id], title: `${classes[id]} · ${classDescriptions[id].title}`,
      description: classDescriptions[id].description, count: controls.filter(control => control.control_class === id).length,
    })),
  ];
  function closeDetail() {
    setSelected(null);
    if (requested) { const next = new URLSearchParams(params.toString()); next.delete("control"); router.replace(`/framework-releases/${release.id}${next.size ? `?${next}` : ""}`, { scroll: false }); }
  }
  return <div className="space-y-5">
    <section className="page-heading" aria-labelledby="common-controls-title">
      <div><p className="eyebrow">FRAMEWORK RELEASE · v{release.version}</p><h1 id="common-controls-title">Common Control 목록</h1><p>선택한 release의 Control ID와 운영 문장을 기준으로 통제를 탐색합니다.</p></div>
      <div className="flex shrink-0 flex-wrap items-center gap-2"><ReleaseHistory currentId={release.id} /></div>
    </section>
    <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground"><FrameworkReleaseBadge releaseId={release.id} frameworkId={release.framework_id} status={release.status} /><span>발행일 {release.source_published_at ?? "미등록"} · 시행일 {release.effective_at ?? "미등록"}</span></div>
    <div className="space-y-3">
      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Control Catalog 현황">{summary.map(item => <Button key={item.id} variant="outline" onClick={() => setSelectedClass(item.id)} aria-pressed={validClass === item.id} aria-label={`${item.label} ${item.count}개 통제 보기`} className="h-auto w-full flex-col items-start justify-start gap-2 rounded-xl p-4 text-left whitespace-normal aria-pressed:border-primary/50 aria-pressed:bg-primary/5"><span>{item.title}</span><strong className="text-2xl">{item.count}</strong><span className="text-sm leading-6 text-muted-foreground">{item.description}</span></Button>)}</section>
      <p className="text-sm leading-6 text-muted-foreground">분류는 통제의 구성 목적을 나타냅니다. 중요도나 적용 면제를 뜻하지 않으며, 적용 여부는 조직의 범위와 통제의 적용 조건으로 판단합니다.</p>
    </div>
    <Card className="@container overflow-hidden border shadow-xs [&_[data-slot=table-container]]:overflow-x-auto">
      <div className="space-y-4 border-b p-4 sm:p-5"><div><h2 className="font-semibold">Framework v{release.version} · Control Catalog</h2><p className="mt-1 text-sm text-muted-foreground">원본 Catalog {release.common_control_count}개 · 검색 결과 {visible.length}개</p></div>
        <div className="flex flex-col gap-3 @min-[64rem]:flex-row @min-[64rem]:items-center">
          <div className="flex flex-wrap gap-2" aria-label="Control Class 필터">{summary.map(item => <Button key={item.id} size="sm" variant={validClass === item.id ? "default" : "outline"} onClick={() => setSelectedClass(item.id)}>{item.label} {item.count}</Button>)}</div>
          <div className="flex min-w-0 flex-1 flex-col gap-2 @min-[36rem]:flex-row">
            <div className="relative min-w-0 flex-1"><Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden="true" /><Input className="pl-9" aria-label="Common Control 검색" placeholder="Control ID, 통제명, 담당 검색" value={query} onChange={event => setQuery(event.target.value)} /></div>
            <Select value={domain} onValueChange={setDomain}><SelectTrigger aria-label="Security Domain 필터" className="w-full @min-[36rem]:w-56"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="all">전체 도메인</SelectItem>{[...new Set(controls.map(control => control.domain))].filter(Boolean).map(value => <SelectItem key={value} value={value}>{value}</SelectItem>)}</SelectContent></Select>
            <Button size="sm" variant="ghost" onClick={() => { setSelectedClass("all"); setDomain("all"); setMapping("all"); setQuery(""); setAdvancedFiltersOpen(false); }}><RotateCcw aria-hidden="true" />초기화</Button>
          </div>
        </div>
        <Collapsible open={advancedFiltersOpen} onOpenChange={setAdvancedFiltersOpen}>
          <div className="flex flex-wrap items-center gap-2">
            <CollapsibleTrigger asChild><Button variant="ghost" size="sm" className="group -ml-2"><ChevronDown aria-hidden="true" className="transition-transform group-data-[state=open]:rotate-180" />상세 필터</Button></CollapsibleTrigger>
            {activeMapping && <Badge variant="secondary">매핑: {activeMapping.label}</Badge>}
          </div>
          <CollapsibleContent className="space-y-3 pt-3">
            <p className="text-sm leading-6 text-muted-foreground">통제 분류와 함께 ISMS-P·NIST CSF 연결 여부로 목록을 좁혀봅니다. 연결 여부는 기준 충족 판정과 다릅니다.</p>
            <Select value={activeMapping?.value ?? "all"} onValueChange={setMapping}><SelectTrigger aria-label="매핑 기준 필터" className="w-full sm:w-56"><SelectValue /></SelectTrigger><SelectContent>{mappingOptions.map(option => <SelectItem key={option.value} value={option.value}>{option.label}</SelectItem>)}</SelectContent></Select>
          </CollapsibleContent>
        </Collapsible>
      </div>
      <Table className="min-w-[40rem]"><colgroup><col className="w-[34%]" /><col className="w-[66%]" /></colgroup><TableHeader><TableRow><TableHead className="px-5">CONTROL</TableHead><TableHead className="px-5">CONTROL STATEMENT</TableHead></TableRow></TableHeader><TableBody>
        {visible.map(control => <TableRow key={control.id}><TableCell className="px-5 py-4"><Button variant="link" onClick={() => setSelected(control.id)} className="h-auto w-full min-w-0 flex-col items-start gap-1.5 p-0 text-left whitespace-normal"><span className="max-w-full font-mono text-xs tracking-wide wrap-anywhere text-muted-foreground">{control.control_key}</span><span className="w-full min-w-0 text-sm font-medium leading-6 wrap-anywhere text-accent-foreground underline-offset-4 hover:underline">{control.title}</span></Button></TableCell><TableCell className="px-5 py-4 text-sm leading-6 text-muted-foreground"><span className="block whitespace-pre-line wrap-anywhere">{control.statement}</span></TableCell></TableRow>)}
        {!visible.length && <TableRow><TableCell colSpan={2} className="h-32 text-center">{controls.length ? "조건에 맞는 Common Control이 없습니다." : "이 release에 등록된 통제가 없습니다."}</TableCell></TableRow>}
      </TableBody></Table>
    </Card>
    {requested && !active && <p role="status">선택한 통제는 이 release에 없습니다.</p>}
    <Sheet open={Boolean(active)} onOpenChange={open => { if (!open) closeDetail(); }}><SheetContent className="w-full overflow-y-auto sm:max-w-xl">
      <SheetHeader><SheetTitle>{active?.title ?? "통제 정보"}</SheetTitle><SheetDescription>v{release.version} 카탈로그에 포함된 통제 정보</SheetDescription></SheetHeader>
      {active && <div className="space-y-4 px-4 pb-6"><Badge variant="secondary">{classes[active.control_class]}</Badge><p className="font-mono text-sm">{active.control_key}</p><h2 className="font-semibold">Control Statement</h2><p className="whitespace-pre-line text-sm leading-6">{active.statement}</p>
        <dl className="space-y-3 text-sm">{[["도메인", active.domain], ["담당 역할", active.responsible_role], ["ISMS-P", active.mapped_isms_p_items.join(", ") || "매핑 없음"], ["NIST CSF", active.mapped_csf_items.join(", ") || "매핑 없음"], ["조회 권한이 있는 생성된 통제 항목 수", `${active.instance_control_count}개`]].map(([label, value]) => <div key={label}><dt className="text-muted-foreground">{label}</dt><dd className="mt-1 break-words">{value}</dd></div>)}</dl>
        <p className="text-xs text-muted-foreground">세부 운영·평가 기준과 생성된 통제 항목 목록은 상세 API 연동 후 제공됩니다.</p><Button variant="outline" onClick={closeDetail}>목록에서 계속 탐색</Button>
      </div>}
    </SheetContent></Sheet>
  </div>;
}
