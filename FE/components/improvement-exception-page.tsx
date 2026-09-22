"use client";

import { useMemo, useState } from "react";
import { ArrowRightLeft, CheckCircle2, ClipboardCheck, TriangleAlert } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { actionRecords, type ActionRecord } from "@/lib/grc-mock-data";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

type ActionKind = ActionRecord["kind"];

function ActionTable({ kind, onSelect, selectedId }: { kind: ActionKind; onSelect: (record: ActionRecord) => void; selectedId: string }) {
  const records = useMemo(() => actionRecords.filter((record) => record.kind === kind), [kind]);
  const isIssue = kind === "개선과제";
  return <Table><colgroup><col className="w-[11%]" /><col className="w-[23%]" /><col className="w-[17%]" /><col className="w-[16%]" /><col className="w-[15%]" /><col className="w-[18%]" /></colgroup><TableHeader><TableRow><TableHead>ID</TableHead><TableHead>통제</TableHead><TableHead>{isIssue ? "인스턴스" : "유형"}</TableHead><TableHead>{isIssue ? "출처" : "승인자"}</TableHead><TableHead>{isIssue ? "담당" : "만료일"}</TableHead><TableHead>{isIssue ? "기한" : "상태"}</TableHead></TableRow></TableHeader><TableBody>{records.map((record) => <TableRow key={record.id} data-state={selectedId === record.id ? "selected" : undefined}><TableCell><Button type="button" variant="link" className="h-auto p-0 font-mono" onClick={() => onSelect(record)}>{record.id}</Button></TableCell><TableCell>{record.control}</TableCell><TableCell>{isIssue ? record.instance : record.source}</TableCell><TableCell>{isIssue ? record.source : record.owner}</TableCell><TableCell>{isIssue ? record.owner : record.due}</TableCell><TableCell><StatusBadge status={record.status} /></TableCell></TableRow>)}</TableBody></Table>;
}

export function ImprovementExceptionPage() {
  const [selected, setSelected] = useState<ActionRecord>(actionRecords[0]);
  const [activeTab, setActiveTab] = useState("issues");
  const [actionNotice, setActionNotice] = useState("");
  return <>
    <PageHeader eyebrow="REMEDIATION & EXCEPTIONS" title="개선과제·예외 관리" description="시험 Fail 또는 Gap의 처리 방식을 개선과제와 예외로 구분해, 재시험 결과까지 연결합니다." />
    <section className="flex flex-col gap-4 rounded-xl border border-amber-200 bg-amber-50/60 p-5 sm:flex-row sm:items-center" role="alert" aria-labelledby="expiring-exceptions-title">
      <span className="grid size-10 shrink-0 place-items-center rounded-full bg-amber-100 text-amber-800"><TriangleAlert className="size-5" aria-hidden="true" /></span>
      <div className="min-w-0 flex-1">
        <h2 className="font-semibold" id="expiring-exceptions-title">만료 임박 예외 3건</h2>
        <p className="mt-1 text-sm leading-6 text-muted-foreground">7일 이내 재검토가 필요한 예외가 있습니다. 승인자·보상통제·만료일을 확인하세요.</p>
      </div>
      <Button type="button" variant="outline" className="shrink-0 border-amber-300 bg-card hover:bg-amber-100" onClick={() => { setActiveTab("exceptions"); setSelected(actionRecords.find((record) => record.id === "EXC-01") ?? actionRecords[0]); }}>확인하기</Button>
    </section>
    {actionNotice ? <div className="mt-4 rounded-lg border bg-secondary px-4 py-3 text-sm text-secondary-foreground" role="status">{actionNotice}</div> : null}
    <section className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,1.4fr)_minmax(20rem,.6fr)]">
      <Tabs value={activeTab} onValueChange={setActiveTab} className="rounded-lg border bg-card p-4"><TabsList aria-label="개선과제와 예외 선택"><TabsTrigger value="issues">개선과제</TabsTrigger><TabsTrigger value="exceptions">예외</TabsTrigger></TabsList><TabsContent value="issues" className="mt-4"><h2 className="mb-1 font-semibold">개선과제</h2><p className="mb-4 text-sm text-muted-foreground">열림 → 조치중 → 재시험 대기 → 종결. 재시험이 통과한 경우에만 종결할 수 있습니다.</p><ActionTable kind="개선과제" onSelect={setSelected} selectedId={selected.id} /></TabsContent><TabsContent value="exceptions" className="mt-4"><h2 className="mb-1 font-semibold">예외</h2><p className="mb-4 text-sm text-muted-foreground">신청 → 승인 → 만료 → 재검토. 반려된 예외는 개선과제로 복귀합니다.</p><ActionTable kind="예외" onSelect={setSelected} selectedId={selected.id} /></TabsContent></Tabs>
      <aside aria-label="선택한 개선과제 또는 예외 상세"><Card><CardHeader><CardDescription>{selected.kind} · {selected.id}</CardDescription><CardTitle>{selected.control}</CardTitle></CardHeader><CardContent className="space-y-5"><div className="grid grid-cols-2 gap-3 text-sm"><div><p className="text-muted-foreground">대상</p><p className="mt-1 font-medium">{selected.instance}</p></div><div><p className="text-muted-foreground">담당</p><p className="mt-1 font-medium">{selected.owner}</p></div><div><p className="text-muted-foreground">기한</p><p className="mt-1 font-medium">{selected.due}</p></div><div><p className="text-muted-foreground">현재 상태</p><div className="mt-1"><StatusBadge status={selected.status} /></div></div></div><div><h2 className="text-sm font-semibold">조치 근거</h2><p className="mt-2 text-sm leading-6 text-muted-foreground">{selected.rationale}</p></div><div><h2 className="text-sm font-semibold">이력</h2><p className="mt-2 text-sm leading-6 text-muted-foreground">{selected.history}</p></div><div className="grid gap-2"><Button type="button" onClick={() => setActionNotice(`${selected.id}의 재시험 요청을 등록했습니다.`)}><ClipboardCheck aria-hidden="true" /> 재시험 요청</Button><Button type="button" variant="outline" onClick={() => { setActiveTab(selected.kind === "개선과제" ? "exceptions" : "issues"); setActionNotice(`${selected.id}의 처리 흐름을 전환할 준비가 되었습니다.`); }}><ArrowRightLeft aria-hidden="true" /> {selected.kind === "개선과제" ? "예외 전환" : "개선 재개"}</Button><Button type="button" variant="outline" disabled={selected.status !== "재시험 대기"}><CheckCircle2 aria-hidden="true" /> 종결</Button></div></CardContent></Card></aside>
    </section>
  </>;
}
