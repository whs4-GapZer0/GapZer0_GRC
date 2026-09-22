"use client";

import { useMemo, useState } from "react";
import { CheckCircle2, Download, FileUp, Search, Send } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { evidenceRecords, type EvidenceRecord } from "@/lib/grc-mock-data";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

type EvidenceStatusFilter = "전체" | "확인 대기" | "확인 완료" | "만료";

export function EvidenceManagementPage() {
  const [scope, setScope] = useState("전체");
  const [status, setStatus] = useState<EvidenceStatusFilter>("전체");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<EvidenceRecord>(evidenceRecords[0]);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [notice, setNotice] = useState("");
  const records = useMemo(() => evidenceRecords.filter((record) => (scope === "전체" || record.scope === scope) && (status === "전체" || record.status === status) && record.title.toLocaleLowerCase().includes(query.toLocaleLowerCase())), [query, scope, status]);

  return (
    <>
      <PageHeader eyebrow="EVIDENCE LIFECYCLE" title="증적 관리" description="조직 범위별 제출 증적을 조회하고 버전·검토 상태·감사용 내보내기를 관리합니다." actions={<div className="flex gap-2"><Button type="button" variant="outline" onClick={() => setNotice(`${selected.id}의 감사용 스냅샷을 준비했습니다.`)}><Download aria-hidden="true" /> 감사용 내보내기</Button><Button type="button" onClick={() => setUploadOpen(true)}><FileUp aria-hidden="true" /> 증적 업로드</Button></div>} />
      {notice ? <div className="mb-4 flex items-center gap-2 rounded-lg border bg-secondary px-4 py-3 text-sm text-secondary-foreground" role="status"><CheckCircle2 className="size-4" aria-hidden="true" />{notice}</div> : null}
      <section className="flex flex-col gap-3 rounded-lg border bg-card p-3 sm:flex-row" aria-label="증적 필터">
        <Select value={scope} onValueChange={setScope}><SelectTrigger aria-label="조직 범위 필터"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="전체">조직 범위 전체</SelectItem>{Array.from(new Set(evidenceRecords.map((record) => record.scope))).map((item) => <SelectItem key={item} value={item}>{item}</SelectItem>)}</SelectContent></Select>
        <Select value={status} onValueChange={(value) => setStatus(value as EvidenceStatusFilter)}><SelectTrigger aria-label="검토 상태 필터"><SelectValue /></SelectTrigger><SelectContent>{(["전체", "확인 대기", "확인 완료", "만료"] as EvidenceStatusFilter[]).map((item) => <SelectItem key={item} value={item}>{item === "전체" ? "검토 상태 전체" : item}</SelectItem>)}</SelectContent></Select>
        <div className="relative flex-1"><Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden="true" /><Input className="pl-9" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="증적명 검색" aria-label="증적명 검색" /></div>
      </section>
      <section className="mt-4 grid items-start gap-4 xl:grid-cols-[minmax(0,1.4fr)_minmax(20rem,.6fr)]">
        <div className="overflow-hidden rounded-xl border bg-card shadow-xs">
          <Table>
            <colgroup>
              <col className="w-[44%]" />
              <col className="w-[23%]" />
              <col className="w-[20%]" />
              <col className="w-[13%]" />
            </colgroup>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">증적</TableHead>
                <TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">조직 범위</TableHead>
                <TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">상태</TableHead>
                <TableHead className="h-14 px-4 text-xs font-semibold tracking-[0.08em] text-muted-foreground">제출자</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {records.map((record) => (
                <TableRow key={record.id} data-state={selected.id === record.id ? "selected" : undefined}>
                  <TableCell className="h-[76px] px-4 py-0 align-middle">
                    <Button type="button" variant="link" className="h-auto w-full min-w-0 justify-start p-0 text-left text-foreground hover:no-underline" onClick={() => setSelected(record)}>
                      <span className="min-w-0"><span className="block truncate font-semibold">{record.title}</span><span className="mt-1 block font-mono text-xs text-muted-foreground">{record.id} · {record.latestVersion} / 사용 {record.usableVersion}</span></span>
                    </Button>
                  </TableCell>
                  <TableCell className="h-[76px] px-4 py-0 align-middle text-sm leading-5">{record.scope}</TableCell>
                  <TableCell className="h-[76px] px-4 py-0 align-middle"><StatusBadge status={record.status} /></TableCell>
                  <TableCell className="h-[76px] px-4 py-0 align-middle text-sm">{record.submitter}</TableCell>
                </TableRow>
              ))}
              {records.length === 0 ? <TableRow><TableCell colSpan={4} className="py-12 text-center text-muted-foreground">조건에 맞는 증적이 없습니다.</TableCell></TableRow> : null}
            </TableBody>
          </Table>
        </div>
        <aside aria-label="선택한 증적 상세" className="xl:sticky xl:top-4"><Card><CardHeader><CardDescription>{selected.id} · {selected.scope}</CardDescription><CardTitle>{selected.title}</CardTitle></CardHeader><CardContent className="space-y-5"><div className="grid grid-cols-2 gap-3 text-sm"><div><p className="text-muted-foreground">제출자</p><p className="mt-1 font-medium">{selected.submitter}</p></div><div><p className="text-muted-foreground">검토자</p><p className="mt-1 font-medium">{selected.reviewer}</p></div><div><p className="text-muted-foreground">수집 방식</p><p className="mt-1 font-medium">{selected.source}</p></div><div><p className="text-muted-foreground">유효 기한</p><p className="mt-1 font-medium">{selected.validUntil}</p></div></div><div><h2 className="text-sm font-semibold">버전 이력</h2><div className="mt-2 space-y-2">{selected.versions.map((version) => <div key={version.version} className="rounded-md border p-3 text-sm"><div className="flex justify-between gap-2"><strong>{version.version}</strong><StatusBadge status={version.status} /></div><p className="mt-1 text-muted-foreground">{version.submittedAt} · {version.submitter}</p></div>)}</div></div><div><h2 className="text-sm font-semibold">연결 Control</h2><p className="mt-2 text-sm leading-6 text-muted-foreground">{selected.controls.join(" · ")}</p></div><Button type="button" className="w-full" onClick={() => setNotice(`${selected.title}의 검증 요청을 ${selected.reviewer}에게 보냈습니다.`)}><Send aria-hidden="true" /> 검증 요청</Button></CardContent></Card></aside>
      </section>
      <Dialog open={uploadOpen} onOpenChange={setUploadOpen}><DialogContent><DialogHeader><DialogTitle>증적 업로드</DialogTitle><DialogDescription>제출 범위와 증적명을 확인한 뒤 새 버전을 등록합니다.</DialogDescription></DialogHeader><div className="grid gap-3 py-2"><Input defaultValue={selected.scope} aria-label="제출 범위" /><Input placeholder="증적명" aria-label="증적명" /><Input type="file" aria-label="증적 파일" /></div><DialogFooter><Button type="button" variant="outline" onClick={() => setUploadOpen(false)}>취소</Button><Button type="button" onClick={() => { setUploadOpen(false); setNotice("증적 업로드 초안을 등록했습니다."); }}>업로드 초안 등록</Button></DialogFooter></DialogContent></Dialog>
    </>
  );
}
