"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { ArrowRight, Archive, Download, History, Link2, Search, ShieldCheck } from "lucide-react";

import { ReferenceLink } from "@/components/reference-link";
import { PageHeader } from "@/components/page-header";
import { NoticeBar, SampleDataBadge, problemNotice, type Notice } from "@/components/evidence/evidence-shared";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { EvidenceDetail, EvidenceLibraryItem, EvidenceVersionDetail } from "@/lib/api-types";
import { EVIDENCE_API_MODE, getEvidence, getEvidenceDownload, listEvidence } from "@/lib/api-evidence-service";
import { contentStatusLabel, formatBytes, formatDate, formatDateTime, shortDigest, sourceLabel, webLink } from "@/lib/evidence-display";
import { cn } from "@/lib/utils";
import { announceBuddySelection } from "@/lib/buddy-context";

/** Asset key prefix the verification worker gives to the snapshot it keeps for each automatic test run. */
const SNAPSHOT_PREFIX = "LIVE-VERIFICATION-";

export type EvidenceManagementPageProps = {
  initialItems: EvidenceLibraryItem[];
  initialDetail: EvidenceDetail | null;
  instances: Array<{ id: string; name: string }>;
  /** Live mode: shown when the first server-side load failed (e.g. not signed in, API down). */
  initialNotice?: Notice;
};

const SPLIT_LAYOUT_QUERY = "(min-width: 80rem)"; // Tailwind xl, where the list keeps ~36rem beside the sidebar
const DETAIL_PANEL_ID = "evidence-detail-panel";

/**
 * Evidence is collected automatically; nobody uploads or reviews it here. This page lets people find a
 * collected item, see its versions and original, and follow it to the controls it supports.
 */
export function EvidenceManagementPage({ initialItems, initialDetail, instances, initialNotice = null }: EvidenceManagementPageProps) {
  const searchParams = useSearchParams();
  const [items, setItems] = useState(initialItems);
  // Each automatic test run stores its own snapshot as evidence; hidden by default so documents are not buried under them.
  const [showSnapshots, setShowSnapshots] = useState(false);
  const snapshotCount = items.filter((item) => item.asset_key.startsWith(SNAPSHOT_PREFIX)).length;
  const visibleItems = showSnapshots ? items : items.filter((item) => !item.asset_key.startsWith(SNAPSHOT_PREFIX));
  const [instanceId, setInstanceId] = useState(searchParams.get("instance") ?? "all");
  const [query, setQuery] = useState("");
  const [detail, setDetail] = useState<EvidenceDetail | null>(initialDetail);
  const [notice, setNotice] = useState<Notice>(initialNotice);
  const requestedEvidence = searchParams.get("evidence");
  const detailId = detail?.id;
  const detailTitle = detail?.title;
  useEffect(() => {
    announceBuddySelection(detailId ? { evidence_id: detailId, title: detailTitle } : null);
  }, [detailId, detailTitle]);
  useEffect(() => {
    if (!requestedEvidence) return;
    let cancelled = false;
    getEvidence(requestedEvidence).then(next => {
      if (cancelled) return;
      setDetail(next ?? null);
      if (!next) setNotice({ kind: "error", message: "요청한 증적을 찾을 수 없습니다." });
    }).catch(error => { if (!cancelled) setNotice(problemNotice(error)); });
    return () => { cancelled = true; };
  }, [requestedEvidence]);

  // Filters are applied by the server (`GET /evidence`), not by filtering the page in the browser.
  useEffect(() => {
    let cancelled = false;
    listEvidence({ q: query, instance_id: instanceId === "all" ? undefined : instanceId, source_type: "connector" })
      .then((page) => { if (!cancelled) setItems(page.data); })
      .catch((error) => { if (!cancelled) setNotice(problemNotice(error)); });
    return () => { cancelled = true; };
  }, [instanceId, query]);

  const select = async (id: string) => {
    try {
      setDetail((await getEvidence(id)) ?? null);
    } catch (error) {
      setNotice(problemNotice(error));
      return;
    }
    // Below the split breakpoint the detail sits under the list; bring it into view.
    if (!window.matchMedia(SPLIT_LAYOUT_QUERY).matches) document.getElementById(DETAIL_PANEL_ID)?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const download = async (version: EvidenceVersionDetail) => {
    try {
      const link = await getEvidenceDownload(version.id);
      // The link answers with Content-Disposition: attachment, so the page stays put. The sample link is not real.
      if (EVIDENCE_API_MODE === "live") window.location.assign(link.url);
      setNotice({ kind: "ok", message: EVIDENCE_API_MODE === "live" ? `${link.file_name} 다운로드를 시작했습니다.` : `${link.file_name} 다운로드 링크를 발급했습니다 (5분 유효).` });
    } catch (error) {
      setNotice(problemNotice(error));
    }
  };

  return <>
    <PageHeader
      eyebrow="EVIDENCE"
      title="증적 관리"
      description="자동 수집된 증적의 버전과 원본을 확인하고, 그 증적이 근거가 되는 통제의 판정으로 이동합니다."
      actions={<a className={buttonVariants({ variant: "outline" })} href="/evidence/audit-package"><Archive aria-hidden="true" /> 감사 증적 묶음</a>}
    />

    <SampleDataBadge />
    <div className="mt-4"><NoticeBar notice={notice} /></div>

    <section aria-label="증적 조회 조건" className="mt-4 flex flex-col gap-3 rounded-lg border bg-card p-3 lg:flex-row">
      <Select value={instanceId} onValueChange={setInstanceId}>
        <SelectTrigger aria-label="조직 범위" className="lg:w-52"><SelectValue /></SelectTrigger>
        <SelectContent><SelectItem value="all">조직 범위 전체</SelectItem>{instances.map((instance) => <SelectItem key={instance.id} value={instance.id}>{instance.name}</SelectItem>)}</SelectContent>
      </Select>
      {snapshotCount > 0 ? <Button onClick={() => setShowSnapshots((shown) => !shown)} size="sm" type="button" variant="outline">{showSnapshots ? "판정 스냅샷 숨기기" : `판정 스냅샷 ${snapshotCount}건 보기`}</Button> : null}
      <div className="relative flex-1"><Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden="true" /><Input aria-label="증적명 검색" className="pl-9" onChange={(event) => setQuery(event.target.value)} placeholder="증적명 또는 증적 키 검색" value={query} /></div>
    </section>

    {/* 좌: 목록, 우: 상세. 상세는 화면에 고정(sticky)되어 목록이 길어져도 스크롤 없이 보인다. */}
    <section className="mt-4 grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_22rem] 2xl:grid-cols-[minmax(0,1fr)_26rem]">
      <div className="min-w-0 overflow-x-auto rounded-xl border bg-card shadow-xs">
        <Table stack="cards" className="min-w-[32rem] table-fixed">
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="w-[46%] px-4">증적명</TableHead>
              <TableHead className="w-[10%]">버전</TableHead>
              <TableHead className="w-[18%]">수집 방식</TableHead>
              <TableHead className="w-[16%]">최근 수집</TableHead>
              <TableHead className="w-[10%] px-4 text-right">사용처</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {visibleItems.map((item) => {
              const original = webLink(item.latest_version?.original_url);
              return <TableRow data-state={detail?.id === item.id ? "selected" : undefined} key={item.id}>
                <TableCell className="px-4 py-3">
                  <Button className="h-auto w-full min-w-0 justify-start overflow-hidden p-0 text-left text-foreground hover:no-underline" onClick={() => select(item.id)} type="button" variant="link">
                    <span className="min-w-0"><span className="block truncate font-semibold">{item.title}</span><span className="mt-1 block truncate font-mono text-xs text-muted-foreground">{item.asset_key} · {item.owner_instance?.name}</span></span>
                  </Button>
                  {original ? <a className={cn(buttonVariants({ size: "sm", variant: "outline" }), "mt-1.5 h-7 px-2 text-xs")} href={original} rel="noreferrer" target="_blank">Drive 원본 열기 <ArrowRight className="size-3" aria-hidden="true" /></a> : null}
                </TableCell>
                <TableCell className="text-sm font-semibold" data-label="버전">{item.latest_version ? `v${item.latest_version.version_no}` : "—"}</TableCell>
                <TableCell className="truncate text-sm" data-label="수집 방식" title={sourceLabel(item.source_type, item.connector)}>{sourceLabel(item.source_type, item.connector)}</TableCell>
                <TableCell className="text-sm" data-label="최근 수집">{formatDate(item.latest_version?.submitted_at)}</TableCell>
                <TableCell className="px-4 text-right text-sm font-semibold" data-label="사용처">{item.active_usage_count}곳</TableCell>
              </TableRow>;
            })}
            {visibleItems.length === 0 ? <TableRow><TableCell className="py-12 text-center text-muted-foreground" colSpan={5}>{items.length > 0 ? "판정 스냅샷만 있습니다. 위 버튼으로 펼쳐 보세요." : "수집된 증적이 없습니다."}</TableCell></TableRow> : null}
          </TableBody>
        </Table>
      </div>

      {detail ? <EvidenceDetailPanel detail={detail} onDownload={download} /> : <Card className="xl:sticky xl:top-4"><CardContent className="py-12 text-center text-sm text-muted-foreground">목록에서 증적을 선택하세요.</CardContent></Card>}
    </section>
  </>;
}

function EvidenceDetailPanel({ detail, onDownload }: { detail: EvidenceDetail; onDownload: (version: EvidenceVersionDetail) => void }) {
  const requestedVersion = useSearchParams().get("version");
  useEffect(() => {
    if (requestedVersion) document.getElementById("evidence-version-" + requestedVersion)?.scrollIntoView({ block: "center" });
  }, [requestedVersion, detail.id]);
  const latest = detail.versions[0];
  const sourceUrl = webLink(latest?.original_url);

  return <aside aria-label="선택한 증적 상세" className="min-w-0 scroll-mt-20 xl:sticky xl:top-4 xl:max-h-[calc(100dvh-2rem)] xl:overflow-y-auto xl:overscroll-contain xl:rounded-xl" id={DETAIL_PANEL_ID}>
    <Card>
      <CardHeader className="gap-2 border-b">
        <CardDescription className="font-mono text-xs">{detail.asset_key} · {detail.owner_instance?.name} · {sourceLabel(detail.source_type, detail.connector)}</CardDescription>
        <CardTitle className="text-lg">{detail.title}</CardTitle>
        <p className="text-sm text-muted-foreground">최신 <strong className="text-foreground">{latest ? `v${latest.version_no}` : "—"}</strong>{latest?.collected_at ? ` · 마지막 수집 ${formatDateTime(latest.collected_at)}` : ""}</p>
      </CardHeader>
      <CardContent className="space-y-5 pt-5">
        <div className="flex flex-wrap gap-2">
          {/* Collected evidence is judged in the control's test tab: the first thing offered is the way there. */}
          {detail.usages.slice(0, 3).map((usage) => <a className={buttonVariants({ size: "sm" })} href={`/control-items/${usage.instance_control_id}?tab=test`} key={usage.evidence_link_id}><ShieldCheck aria-hidden="true" /> 판정 보기 · {usage.common_control.control_key}</a>)}
          {detail.usages.length > 3 ? <a className={buttonVariants({ size: "sm", variant: "outline" })} href="#usage-title">외 {detail.usages.length - 3}개 통제</a> : null}
          {latest?.storage_state === "stored" ? <Button onClick={() => onDownload(latest)} size="sm" type="button" variant="outline"><Download aria-hidden="true" /> 다운로드 v{latest.version_no}</Button> : null}
          {sourceUrl ? <a className={buttonVariants({ size: "sm", variant: "outline" })} href={sourceUrl} rel="noreferrer" target="_blank"><ArrowRight aria-hidden="true" /> 원본 열기</a> : null}
        </div>

        <section aria-labelledby="version-history-title">
          <h2 className="flex items-center gap-1.5 text-sm font-semibold" id="version-history-title"><History className="size-4" aria-hidden="true" /> 버전 이력</h2>
          <ol className="mt-2 space-y-2">
            {detail.versions.map((version) => <li id={"evidence-version-" + version.id} className={cn("rounded-lg border p-3 text-sm", version.id === requestedVersion && "bg-primary/5 ring-2 ring-primary")} key={version.id}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong>v{version.version_no}</strong>
                {version.storage_state === "stored" ? <Button onClick={() => onDownload(version)} size="sm" type="button" variant="ghost"><Download aria-hidden="true" /> 다운로드</Button> : null}
              </div>
              <dl className="mt-2 grid grid-cols-[5.5rem_minmax(0,1fr)] gap-x-2 gap-y-1 text-xs">
                <dt className="text-muted-foreground">수집</dt><dd>{formatDateTime(version.collected_at ?? version.submitted_at)}</dd>
                {version.source_generated_at ? <><dt className="text-muted-foreground">원본 생성</dt><dd>{formatDateTime(version.source_generated_at)}</dd></> : null}
                {version.expires_at ? <><dt className="text-muted-foreground">유효기한</dt><dd>{formatDate(version.expires_at)}</dd></> : null}
                <dt className="text-muted-foreground">원본</dt><dd className="min-w-0">{version.storage_state === "stored" ? <span className="break-all">{version.file_name} · {formatBytes(version.size_bytes)} · <span className="font-mono">{shortDigest(version.digest)}</span> · {contentStatusLabel[version.content_status]}</span> : <span className="block space-y-1"><span className="block text-destructive">원본 미보관</span><ReferenceLink reference={version.original_url} /></span>}</dd>
              </dl>
            </li>)}
          </ol>
        </section>

        <section aria-labelledby="usage-title">
          <h2 className="flex items-center gap-1.5 text-sm font-semibold" id="usage-title"><Link2 className="size-4" aria-hidden="true" /> 연결된 통제 {detail.usages.length}곳</h2>
          <ul className="mt-2 divide-y rounded-lg border">
            {detail.usages.map((usage) => <li className="flex items-center justify-between gap-2 px-3 py-2 text-sm" key={usage.evidence_link_id}>
              <span className="min-w-0"><span className="block truncate font-medium">{usage.common_control.control_key} {usage.common_control.title}</span><span className="block text-xs text-muted-foreground">{usage.instance.name} · {formatDate(usage.linked_at)} 연결</span></span>
              <a className={buttonVariants({ size: "sm", variant: "outline" })} href={`/control-items/${usage.instance_control_id}?tab=test`}>판정 보기 <ArrowRight aria-hidden="true" /></a>
            </li>)}
            {detail.usages.length === 0 ? <li className="px-3 py-3 text-sm text-muted-foreground">연결된 통제가 없습니다.</li> : null}
          </ul>
        </section>
      </CardContent>
    </Card>
  </aside>;
}
