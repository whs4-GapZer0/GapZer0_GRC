"use client";

import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Download, FileArchive, FileSpreadsheet, FileWarning, Eye, Lock } from "lucide-react";

import { ReferenceLink } from "@/components/reference-link";
import { PageHeader } from "@/components/page-header";
import { EvidenceBadge, NoticeBar, SampleDataBadge, problemNotice, type Notice } from "@/components/evidence/evidence-shared";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { AuditPackagePreview, AuditPackageSummary } from "@/lib/api-types";
import { EVIDENCE_API_MODE, exportAuditPackage, createAuditPackage, getAuditPackage, listAuditPackages } from "@/lib/api-evidence-service";

const testLabel = { passed: "Pass", failed: "Fail", blocked: "차단", inconclusive: "판정 불가" } as const;
import { formatDate, formatDateTime, missingReasonLabel } from "@/lib/evidence-display";

const bundleLayout = [
  { icon: FileArchive, name: "files/", detail: "선정된 증적 원본. 같은 버전은 여러 통제에서 써도 한 번만 포함" },
  { icon: FileSpreadsheet, name: "manifest.csv", detail: "조직 범위, 통제, 증적 ID, 버전 ID, 파일 경로, SHA-256, 확인자, 확인일, 유효기한" },
  { icon: FileSpreadsheet, name: "tests.csv", detail: "통제별 기준 시점의 최근 시험 결과(Pass/Fail), 완료일, 요약" },
  { icon: FileWarning, name: "missing.csv", detail: "누락 통제, 관련 요청, 누락 사유, 원본 미보관 링크" },
  { icon: Lock, name: "bundle.json", detail: "기준 시점, 시간대, 생성 시각, 선정된 버전 목록" },
];

export function AuditPackagePage({ instances }: { instances: Array<{ id: string; name: string }> }) {
  const [instanceId, setInstanceId] = useState(instances[0]?.id ?? "");
  const [date, setDate] = useState(() => EVIDENCE_API_MODE === "live" ? new Date(Date.now() + 9 * 3_600_000).toISOString().slice(0, 10) : "2026-09-01");
  const [time, setTime] = useState(() => EVIDENCE_API_MODE === "live" ? new Date(Date.now() + 9 * 3_600_000).toISOString().slice(11, 16) : "00:00");
  const [preview, setPreview] = useState<AuditPackagePreview | null>(null);
  const [notice, setNotice] = useState<Notice>(null);

  const [history, setHistory] = useState<AuditPackageSummary[]>([]);
  const loadHistory = useCallback(() => listAuditPackages(instanceId || undefined).then(setHistory).catch(() => setHistory([])), [instanceId]);
  useEffect(() => { void loadHistory(); }, [loadHistory]);

  const reopen = async (packageId: string) => {
    try {
      setPreview(await getAuditPackage(packageId));
      setNotice(null);
    } catch (error) {
      setNotice(problemNotice(error));
    }
  };

  const runPreview = async () => {
    try {
      setPreview(await createAuditPackage(instanceId, new Date(`${date}T${time}:00+09:00`).toISOString()));
      setNotice(null);
      void loadHistory();
    } catch (error) {
      setPreview(null);
      setNotice(problemNotice(error));
    }
  };

  const download = async () => {
    if (!preview) return;
    let link;
    try {
      link = await exportAuditPackage(preview.id);
    } catch (error) {
      setNotice(problemNotice(error));
      return;
    }
    if (EVIDENCE_API_MODE === "live") window.location.assign(link.url);
    void loadHistory();
    setNotice({ kind: "ok", message: `ZIP 생성 완료: ${link.file_name}. 미리보기에서 고정한 ${preview.included_version_count}개 버전이 그대로 담기며, 다운로드 링크는 5분간 유효합니다.` });
  };

  return <>
    <PageHeader
      eyebrow="AUDIT EVIDENCE BUNDLE"
      title="감사 증적 묶음"
      description="선택한 조직 범위와 기준 시점에 연결·확인·유효했던 증적을 골라 ZIP으로 내보냅니다. 현재 연결 상태가 아니라 당시의 연결 이력으로 판단합니다."
      actions={<a className={buttonVariants({ variant: "outline" })} href="/evidence"><ArrowLeft aria-hidden="true" /> 증적 관리</a>}
    />
    <div className="mb-4 flex items-center gap-2 text-xs text-muted-foreground"><SampleDataBadge /><span>기준 일시는 조직 시간대(KST)로 입력하고 UTC로 저장합니다.</span></div>

    <section aria-label="묶음 조건" className="grid gap-3 rounded-lg border bg-card p-4 md:grid-cols-[minmax(0,1fr)_10rem_9rem_auto] md:items-end">
      <div className="grid gap-1.5"><Label>조직 범위</Label><Select value={instanceId} onValueChange={(value) => { setInstanceId(value); setPreview(null); }}><SelectTrigger aria-label="조직 범위" className="w-full"><SelectValue /></SelectTrigger><SelectContent>{instances.map((instance) => <SelectItem key={instance.id} value={instance.id}>{instance.name}</SelectItem>)}</SelectContent></Select></div>
      <div className="grid gap-1.5"><Label htmlFor="as-of-date">기준 날짜</Label><Input id="as-of-date" onChange={(event) => { setDate(event.target.value); setPreview(null); }} type="date" value={date} /></div>
      <div className="grid gap-1.5"><Label htmlFor="as-of-time">시각</Label><Input id="as-of-time" onChange={(event) => { setTime(event.target.value); setPreview(null); }} type="time" value={time} /></div>
      <Button disabled={!instanceId || !date} onClick={runPreview} type="button"><Eye aria-hidden="true" /> 미리보기</Button>
    </section>

    <div className="mt-4"><NoticeBar notice={notice} /></div>

    {preview ? <section className="mt-4 grid items-start gap-4 xl:grid-cols-[minmax(0,1.5fr)_minmax(18rem,.5fr)]">
      <Card>
        <CardHeader className="gap-3 border-b">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div>
              <CardTitle>{preview.instance.name} · {formatDateTime(preview.as_of_at)} 기준</CardTitle>
              <CardDescription className="mt-1">포함 증적 <strong className="text-foreground">{preview.included_version_count}개 버전</strong> · 누락 통제 <strong className="text-destructive">{preview.missing_control_count}개 통제</strong> · 누락 항목을 먼저 표시합니다.</CardDescription>
            </div>
            <Button onClick={download} type="button"><Download aria-hidden="true" /> ZIP 다운로드</Button>
          </div>
          <p className="text-xs text-muted-foreground">미리보기 {preview.id}에 선정 버전을 고정했습니다. 다운로드 결과는 이 목록과 같습니다. 연결 이력은 {formatDate(preview.reproducible_since)}부터 재현할 수 있습니다.</p>
        </CardHeader>
        <CardContent className="overflow-x-auto p-0">
          <Table stack="cards" className="min-w-[44rem]">
            <TableHeader><TableRow className="hover:bg-transparent"><TableHead className="px-4">통제</TableHead><TableHead>증적</TableHead><TableHead>버전</TableHead><TableHead>시험 결과</TableHead><TableHead className="px-4">결과</TableHead></TableRow></TableHeader>
            <TableBody>
              {preview.rows.map((row, index) => <TableRow key={`${row.instance_control_id}-${row.evidence_asset_id ?? "none"}-${index}`}>
                <TableCell className="px-4 py-3"><p className="font-medium">{row.control_key}</p><p className="text-xs text-muted-foreground">{row.control_title}</p></TableCell>
                <TableCell className="text-sm" data-label="증적">{row.evidence_title ?? "—"}{row.original_url ? <span className="mt-1 block text-xs text-muted-foreground"><ReferenceLink reference={row.original_url} /></span> : null}</TableCell>
                <TableCell className="text-sm font-semibold" data-label="버전">{row.version_no ? `v${row.version_no}` : "—"}</TableCell>
                <TableCell className="text-sm" data-label="시험 결과">{row.test_status ? <>{testLabel[row.test_status]}<span className="block text-xs text-muted-foreground">{formatDate(row.tested_at ?? null)}</span></> : <span className="text-muted-foreground">시험 없음</span>}</TableCell>
                <TableCell className="px-4" data-label="결과">{row.result === "included" ? <EvidenceBadge label="포함" tone="ok" /> : <EvidenceBadge label={`누락 · ${missingReasonLabel[row.missing_reason!]}`} tone="danger" />}</TableCell>
              </TableRow>)}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>ZIP 구성</CardTitle><CardDescription>ZIP은 요청할 때 만들고 임시 보관 후 정리합니다. 선정 버전과 생성 이력은 남깁니다.</CardDescription></CardHeader>
        <CardContent className="space-y-3">
          {bundleLayout.map(({ icon: Icon, name, detail }) => <div className="flex gap-3" key={name}><Icon className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden="true" /><div><p className="font-mono text-sm font-semibold">{name}</p><p className="text-xs leading-5 text-muted-foreground">{detail}</p></div></div>)}
        </CardContent>
      </Card>
    </section> : <Card className="mt-4"><CardContent className="py-12 text-center text-sm text-muted-foreground">조직 범위와 기준 일시를 고른 뒤 미리보기를 실행하세요. 예: 2026-09-01 00:00과 현재 시각을 비교하면 해제된 연결과 이후 확인된 버전이 다르게 선정됩니다.</CardContent></Card>}

    {history.length > 0 ? <Card className="mt-4">
      <CardHeader><CardTitle>이전에 만든 묶음</CardTitle><CardDescription>만들 때 고정한 선정 결과를 그대로 다시 엽니다. 최근 20개.</CardDescription></CardHeader>
      <CardContent className="overflow-x-auto p-0">
        <Table stack="cards">
          <TableBody>
            {history.map((item) => <TableRow key={item.id}>
              <TableCell className="px-4 font-mono text-xs">{item.id}</TableCell>
              <TableCell className="text-sm">{item.instance.name}</TableCell>
              <TableCell className="text-sm">{formatDateTime(item.as_of_at)} 기준</TableCell>
              <TableCell><EvidenceBadge label={item.status === "sealed" ? "내보냄" : "미리보기"} tone={item.status === "sealed" ? "ok" : "wait"} /></TableCell>
              <TableCell className="px-4 text-right"><Button onClick={() => void reopen(item.id)} size="sm" type="button" variant="outline">열기</Button></TableCell>
            </TableRow>)}
          </TableBody>
        </Table>
      </CardContent>
    </Card> : null}

    <Card className="mt-4">
      <CardHeader><CardTitle>선정 기준</CardTitle></CardHeader>
      <CardContent>
        <ol className="grid gap-2 text-sm leading-6 text-muted-foreground md:grid-cols-2">
          <li>1. 기준 시점에 조직 범위의 적용 대상이던 통제</li>
          <li>2. 기준 시점에 그 통제와 연결되어 있던 증적 (연결·해제 시각 기준)</li>
          <li>3. 기준 시점까지 수집된 버전 (이후 수집된 버전 제외)</li>
          <li>4. 기준 시점에 유효기간이 지나지 않은 버전</li>
          <li>5. 원본이 저장소에 보관된 버전 (URL만 있으면 누락 처리)</li>
          <li>6. 조건을 만족하는 버전이 여럿이면 가장 높은 버전</li>
        </ol>
      </CardContent>
    </Card>
  </>;
}
