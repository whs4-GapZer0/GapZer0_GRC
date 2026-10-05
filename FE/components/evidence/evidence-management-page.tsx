"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowRight, Archive, CheckCircle2, Download, FilePlus2, FileUp, History, Link2, RefreshCw, Search, Send, ShieldCheck, XCircle } from "lucide-react";

import { ReferenceLink } from "@/components/reference-link";
import { PageHeader } from "@/components/page-header";
import { currentUserName, useCurrentUser } from "@/components/current-user";
import { ClassificationSelect, ControlPicker, CreateRequestDialog, LinkControlsDialog, PeriodFields, useLinkableControls } from "@/components/evidence/evidence-forms";
import { EvidenceBadge, EvidenceSourceFields, NoticeBar, RejectDialog, SampleDataBadge, problemNotice, sourcePayload, type Notice, type SourceValue } from "@/components/evidence/evidence-shared";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { ActorReference, Classification, CollectionJob, EvidenceDetail, EvidenceLibraryItem, EvidenceRequest, EvidenceSourceType, EvidenceSummary, EvidenceVersionDetail } from "@/lib/api-types";
import {
  ApiProblem,
  EVIDENCE_API_MODE,
  archiveEvidence,
  setEvidenceVersionReviewer,
  createEvidenceRequest,
  createEvidenceVersion,
  getCollectionJob,
  getEvidence,
  getEvidenceDownload,
  getEvidenceSummary,
  listCollectionJobs,
  listEvidence,
  listEvidenceRequests,
  linkEvidence,
  reviewEvidenceVersion,
  startCollectionJob,
  uploadEvidence,
} from "@/lib/api-evidence-service";
import {
  collectionFailureLabel,
  collectionStatusLabel,
  contentStatusLabel,
  dueLabel,
  endOfLocalDay,
  startOfLocalDay,
  formatBytes,
  formatDate,
  formatDateTime,
  latestStatusLabel,
  requestStateLabel,
  requestStateTone,
  reviewStatusLabel,
  reviewStatusTone,
  shortDigest,
  sourceLabel,
  submitterName,
  validityLabel,
  validityTone,
  webLink,
} from "@/lib/evidence-display";
import { CURRENT_USER } from "@/lib/evidence-mock-data";
import { useAssignableActors } from "@/lib/business-permissions";
import { cn } from "@/lib/utils";

type StatusFilter = "all" | "pending_review" | "accepted" | "rejected" | "expiring" | "expired";
type View = "list" | "overdue";

const statusFilterLabel: Record<StatusFilter, string> = {
  all: "상태 전체",
  pending_review: "확인 대기",
  accepted: "확인 완료",
  rejected: "반려",
  expiring: "7일 이내 만료",
  expired: "만료",
};

/** Asset key prefix the verification worker gives to the snapshot it keeps for each automatic test run. */
const SNAPSHOT_PREFIX = "LIVE-VERIFICATION-";

const sourceFilterLabel: Record<"all" | EvidenceSourceType, string> = {
  all: "수집 방식 전체",
  manual_upload: "파일 업로드",
  link: "링크 등록",
  connector: "자동 수집",
};

export type EvidenceManagementPageProps = {
  initialItems: EvidenceLibraryItem[];
  initialSummary: EvidenceSummary;
  initialOverdue: EvidenceRequest[];
  initialDetail: EvidenceDetail | null;
  instances: Array<{ id: string; name: string }>;
  /** Live mode: shown when the first server-side load failed (e.g. not signed in, API down). */
  initialNotice?: Notice;
};

const SPLIT_LAYOUT_QUERY = "(min-width: 80rem)"; // Tailwind xl, where the list keeps ~36rem beside the sidebar
const DETAIL_PANEL_ID = "evidence-detail-panel";

function statusParams(filter: StatusFilter) {
  if (filter === "expiring" || filter === "expired") return { validity_status: filter } as const;
  if (filter === "all") return {};
  return { review_status: filter } as const;
}

export function EvidenceManagementPage({ initialItems, initialSummary, initialOverdue, initialDetail, instances, initialNotice = null }: EvidenceManagementPageProps) {
  const signedInUser = useCurrentUser();
  const router = useRouter();
  const searchParams = useSearchParams();
  const [items, setItems] = useState(initialItems);
  // Each automatic test run stores its own snapshot as evidence; hidden by default so documents are not buried under them.
  const [showSnapshots, setShowSnapshots] = useState(false);
  const snapshotCount = items.filter((item) => item.asset_key.startsWith(SNAPSHOT_PREFIX)).length;
  const [summary, setSummary] = useState(initialSummary);
  const [overdue, setOverdue] = useState(initialOverdue);
  const [view, setView] = useState<View>(searchParams?.get("view") === "overdue" ? "overdue" : "list");
  const [instanceId, setInstanceId] = useState(searchParams.get("instance") ?? "all");
  const [status, setStatus] = useState<StatusFilter>("all");
  // The collector adds a version per check, so the list opens on what people uploaded; the filter still shows the rest.
  const [source, setSource] = useState<"all" | EvidenceSourceType>("all");
  const [query, setQuery] = useState("");
  const [detail, setDetail] = useState<EvidenceDetail | null>(initialDetail);
  const [job, setJob] = useState<CollectionJob | undefined>();
  const [notice, setNotice] = useState<Notice>(initialNotice);
  const [registerOpen, setRegisterOpen] = useState(false);
  const [requestOpen, setRequestOpen] = useState(false);
  const [linkOpen, setLinkOpen] = useState(false);
  const [versionOpen, setVersionOpen] = useState(false);
  const [rejectTarget, setRejectTarget] = useState<EvidenceVersionDetail | null>(null);
  const requestedEvidence = searchParams.get("evidence");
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

  // Latest selection, so a refresh right after select() does not reopen the previous item.
  const selectedIdRef = useRef(detail?.id);
  useEffect(() => { selectedIdRef.current = detail?.id; }, [detail?.id]);
  const refresh = useCallback(async (selectedId = selectedIdRef.current) => {
    const [page, nextSummary, overduePage, nextDetail] = await Promise.all([
      listEvidence({ q: query, instance_id: instanceId === "all" ? undefined : instanceId, source_type: source === "all" ? undefined : source, ...statusParams(status) }),
      getEvidenceSummary(),
      listEvidenceRequests({ due_state: "overdue" }),
      selectedId ? getEvidence(selectedId) : Promise.resolve(undefined),
    ]);
    setItems(page.data);
    setSummary(nextSummary);
    setOverdue(overduePage.data);
    setDetail(nextDetail ?? null);
    setJob(selectedId ? (await listCollectionJobs(selectedId, { limit: 1 })).data[0] : undefined);
  }, [instanceId, query, source, status]);

  // Filters are applied by the server (`GET /evidence`), not by filtering the page in the browser.
  useEffect(() => {
    let cancelled = false;
    listEvidence({ q: query, instance_id: instanceId === "all" ? undefined : instanceId, source_type: source === "all" ? undefined : source, ...statusParams(status) })
      .then((page) => { if (!cancelled) setItems(page.data); })
      .catch((error) => { if (!cancelled) setNotice(problemNotice(error)); });
    return () => { cancelled = true; };
  }, [instanceId, query, source, status]);

  const select = async (id: string) => {
    selectedIdRef.current = id;
    try {
      setDetail((await getEvidence(id)) ?? null);
      setJob((await listCollectionJobs(id, { limit: 1 })).data[0]);
    } catch (error) {
      setNotice(problemNotice(error));
      return;
    }
    // Below the split breakpoint the detail sits under the list; bring it into view.
    if (!window.matchMedia(SPLIT_LAYOUT_QUERY).matches) document.getElementById(DETAIL_PANEL_ID)?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const run = async (action: () => Promise<string>) => {
    try {
      const message = await action();
      setNotice({ kind: "ok", message });
      await refresh();
    } catch (error) {
      setNotice(problemNotice(error));
    }
  };

  const showStatus = (filter: StatusFilter) => {
    setView("list");
    setStatus(filter);
    router.replace("/evidence", { scroll: false });
  };

  const showOverdue = () => {
    setView("overdue");
    router.replace("/evidence?view=overdue", { scroll: false });
  };

  return <>
    <PageHeader
      eyebrow="EVIDENCE LIFECYCLE"
      title="증적 관리"
      description="조직 범위별로 제출된 증적의 버전·확인 상태를 관리합니다. 하나의 증적을 여러 통제에 연결해 중복 제출 없이 재사용합니다."
      actions={<div className="flex flex-wrap gap-2">
        <a className={buttonVariants({ variant: "outline" })} href="/evidence/audit-package"><Archive aria-hidden="true" /> 감사 증적 묶음</a>
        <Button type="button" onClick={() => setRequestOpen(true)} variant="outline"><Send aria-hidden="true" /> 증적 요청</Button>
        <Button type="button" onClick={() => setRegisterOpen(true)}><FileUp aria-hidden="true" /> 증적 등록</Button>
      </div>}
    />

    <div className="mb-4 flex flex-wrap items-center gap-2 text-xs text-muted-foreground"><SampleDataBadge /><span>기준 {formatDateTime(summary.as_of)} (KST) · 로그인 사용자 {EVIDENCE_API_MODE === "live" ? currentUserName(signedInUser) : `${CURRENT_USER.display_name} · 확인자 권한`}</span></div>

    <section aria-label="증적 현황" className="grid gap-3 sm:grid-cols-3">
      <SummaryTile active={view === "list" && status === "pending_review"} description="최신 버전이 확인을 기다리는 증적" label="확인 대기" onClick={() => showStatus("pending_review")} tone="wait" unit="건" value={summary.pending_review} />
      <SummaryTile active={view === "list" && status === "expiring"} description="사용 가능한 버전이 7일 안에 만료" label="7일 이내 만료" onClick={() => showStatus("expiring")} tone="wait" unit="건" value={summary.expiring_within_7_days} />
      <SummaryTile active={view === "overdue"} description="미제출·반려 상태로 제출 기한 경과" label="요청 기한 초과" onClick={showOverdue} tone="danger" unit="건" value={summary.overdue_requests} />
    </section>

    <div className="mt-4"><NoticeBar notice={notice} /></div>

    {view === "overdue" ? <OverdueRequests requests={overdue} onBack={() => showStatus("all")} /> : <>
      <section aria-label="증적 조회 조건" className="mt-4 flex flex-col gap-3 rounded-lg border bg-card p-3 lg:flex-row">
        <Select value={instanceId} onValueChange={setInstanceId}>
          <SelectTrigger aria-label="조직 범위" className="lg:w-52"><SelectValue /></SelectTrigger>
          <SelectContent><SelectItem value="all">조직 범위 전체</SelectItem>{instances.map((instance) => <SelectItem key={instance.id} value={instance.id}>{instance.name}</SelectItem>)}</SelectContent>
        </Select>
        <Select value={status} onValueChange={(value) => setStatus(value as StatusFilter)}>
          <SelectTrigger aria-label="상태" className="lg:w-44"><SelectValue /></SelectTrigger>
          <SelectContent>{(Object.keys(statusFilterLabel) as StatusFilter[]).map((key) => <SelectItem key={key} value={key}>{statusFilterLabel[key]}</SelectItem>)}</SelectContent>
        </Select>
        <Select value={source} onValueChange={(value) => setSource(value as typeof source)}>
          <SelectTrigger aria-label="수집 방식" className="lg:w-44"><SelectValue /></SelectTrigger>
          <SelectContent>{(Object.keys(sourceFilterLabel) as Array<keyof typeof sourceFilterLabel>).map((key) => <SelectItem key={key} value={key}>{sourceFilterLabel[key]}</SelectItem>)}</SelectContent>
        </Select>
        {snapshotCount > 0 ? <Button onClick={() => setShowSnapshots((shown) => !shown)} size="sm" type="button" variant="outline">{showSnapshots ? "판정 스냅샷 숨기기" : `판정 스냅샷 ${snapshotCount}건 보기`}</Button> : null}
        <div className="relative flex-1"><Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden="true" /><Input aria-label="증적명 검색" className="pl-9" onChange={(event) => setQuery(event.target.value)} placeholder="증적명 또는 EVD 번호 검색" value={query} /></div>
      </section>

      {/* 좌: 목록, 우: 상세. 상세는 화면에 고정(sticky)되어 목록이 길어져도 스크롤 없이 보인다. */}
      <section className="mt-4 grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_22rem] 2xl:grid-cols-[minmax(0,1fr)_26rem]">
        <div className="min-w-0 overflow-x-auto rounded-xl border bg-card shadow-xs">
          <Table className="min-w-[32rem] table-fixed">
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead className="w-[38%] px-4">증적명</TableHead>
                <TableHead className="w-[14%]">버전</TableHead>
                <TableHead className="w-[13%] xl:hidden 2xl:table-cell">수집 방식</TableHead>
                <TableHead className="w-[18%]">최신 버전 상태</TableHead>
                <TableHead className="w-[18%]">유효기한</TableHead>
                <TableHead className="w-[12%] text-right">사용처</TableHead>
                <TableHead className="w-[13%] px-4 xl:hidden 2xl:table-cell">제출자</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {(showSnapshots ? items : items.filter((item) => !item.asset_key.startsWith(SNAPSHOT_PREFIX))).map((item) => {
                // Collected evidence is judged by its test run and nobody reviews it here, so "waiting for review" would be wrong.
                const latestStatus = item.source_type === "connector" && item.latest_version?.review_status === "pending_review"
                  ? { label: "자동 판정", tone: "neutral" as const }
                  : latestStatusLabel(item.latest_version, item.usable_version);
                const differs = item.latest_version && item.usable_version && item.latest_version.id !== item.usable_version.id;
                return <TableRow data-state={detail?.id === item.id ? "selected" : undefined} key={item.id}>
                  <TableCell className="px-4 py-3">
                    <Button className="h-auto w-full min-w-0 justify-start overflow-hidden p-0 text-left text-foreground hover:no-underline" onClick={() => select(item.id)} type="button" variant="link">
                      <span className="min-w-0"><span className="block truncate font-semibold">{item.title}</span><span className="mt-1 block truncate font-mono text-xs text-muted-foreground">{item.asset_key} · {item.owner_instance?.name}<span className="hidden xl:inline 2xl:hidden"> · {sourceLabel(item.source_type, item.connector)}</span></span></span>
                    </Button>
                    {webLink(item.latest_version?.original_url) ? <a className={cn(buttonVariants({ size: "sm", variant: "outline" }), "mt-1.5 h-7 px-2 text-xs")} href={webLink(item.latest_version?.original_url)!} rel="noreferrer" target="_blank">{item.source_type === "connector" ? "Drive 원본 열기" : "원본 링크 열기"} <ArrowRight className="size-3" aria-hidden="true" /></a> : null}
                  </TableCell>
                  <TableCell className="text-sm">
                    <span className="font-semibold">{item.latest_version ? `v${item.latest_version.version_no}` : "—"}</span>
                    {differs ? <span className="block text-xs text-muted-foreground">사용 가능 v{item.usable_version!.version_no}</span> : null}
                    {item.latest_version && !item.usable_version && item.source_type !== "connector" ? <span className="block truncate text-xs text-destructive">사용 가능 없음</span> : null}
                  </TableCell>
                  <TableCell className="truncate text-sm xl:hidden 2xl:table-cell" title={sourceLabel(item.source_type, item.connector)}>{sourceLabel(item.source_type, item.connector)}</TableCell>
                  <TableCell><EvidenceBadge {...latestStatus} /></TableCell>
                  <TableCell><EvidenceBadge label={validityLabel(item.usable_version?.validity_status, item.usable_version?.expires_at)} tone={item.usable_version ? validityTone(item.usable_version.validity_status) : "neutral"} /></TableCell>
                  <TableCell className="text-right text-sm font-semibold">{item.active_usage_count}곳</TableCell>
                  <TableCell className="truncate px-4 text-sm xl:hidden 2xl:table-cell">{submitterName(item.latest_version?.submitted_by)}</TableCell>
                </TableRow>;
              })}
              {items.length === 0 ? <TableRow><TableCell className="py-12 text-center text-muted-foreground" colSpan={7}>조건에 맞는 증적이 없습니다.</TableCell></TableRow> : null}
            </TableBody>
          </Table>
        </div>

        {detail ? <EvidenceDetailPanel
          detail={detail}
          job={job}
          onCollect={() => run(async () => {
            const started = await startCollectionJob(detail.id);
            setJob(started);
            const finished = await getCollectionJob(started.id);
            setJob(finished);
            if (finished?.status === "failed") throw new ApiProblem(502, (finished.failure_code ?? "collection_failed").toUpperCase(), `${collectionFailureLabel[finished.failure_code ?? "source_unavailable"]}: ${finished.failure_detail ?? "수집에 실패했습니다."}`);
            return `수집 완료: ${detail.title}. 새 버전은 확인 대기 상태로 등록됩니다.`;
          })}
          onDownload={(version) => run(async () => {
            const link = await getEvidenceDownload(version.id);
            // The link answers with Content-Disposition: attachment, so the page stays put. The sample link is not real.
            if (EVIDENCE_API_MODE === "live") window.location.assign(link.url);
            return EVIDENCE_API_MODE === "live" ? `${link.file_name} 다운로드를 시작했습니다.` : `${link.file_name} 다운로드 링크를 발급했습니다 (5분 유효, 권한 확인 후 발급).`;
          })}
          onNewVersion={() => setVersionOpen(true)}
          onLinkControls={() => setLinkOpen(true)}
          onAccept={(version) => run(async () => {
            await reviewEvidenceVersion(version.id, { decision: "accepted" });
            return `확인 완료: v${version.version_no}. 연결된 모든 통제의 사용 가능 버전에 반영했습니다.`;
          })}
          onReject={setRejectTarget}
          onArchive={() => run(async () => {
            await archiveEvidence(detail.id);
            return `보관 처리: ${detail.title}. 목록에서 내렸고 버전과 이력은 남아 있습니다.`;
          })}
          onReviewer={(version, reviewer) => run(async () => {
            await setEvidenceVersionReviewer(version.id, reviewer);
            return `확인자 변경: v${version.version_no} → ${reviewer.display_name}`;
          })}
        /> : <Card className="xl:sticky xl:top-4"><CardContent className="py-12 text-center text-sm text-muted-foreground">목록에서 증적을 선택하세요.</CardContent></Card>}
      </section>
    </>}

    {registerOpen ? <RegisterEvidenceDialog
      instances={instances}
      open={registerOpen}
      onOpenChange={setRegisterOpen}
      onSubmit={(input) => run(async () => {
        const created = await uploadEvidence(input);
        setRegisterOpen(false);
        await select(created.id);
        const count = 1 + (input.additional_instance_control_ids?.length ?? 0);
        return `등록 완료: ${created.title} v1을 ${count}개 통제에 연결했습니다. 지정한 확인자의 확인을 기다립니다.`;
      })}
    /> : null}
    {requestOpen ? <CreateRequestDialog
      chooseControl
      open={requestOpen}
      onOpenChange={setRequestOpen}
      onSubmit={(input) => run(async () => {
        if (!input.instance_control_id) throw new ApiProblem(422, "INSTANCE_CONTROL_REQUIRED", "요청할 통제 항목을 선택하세요.");
        const created = await createEvidenceRequest({ ...input, instance_control_id: input.instance_control_id });
        setRequestOpen(false);
        return `요청 완료: '${created.title}' · 담당 ${created.assignee?.display_name} · ${created.instance_control?.control_key ?? ""} 증적 탭에서 제출합니다.`;
      })}
    /> : null}
    {detail ? <LinkControlsDialog
      evidenceTitle={detail.title}
      linkedIds={detail.usages.map((usage) => usage.instance_control_id)}
      open={linkOpen}
      onOpenChange={setLinkOpen}
      onSubmit={(ids) => run(async () => {
        for (const controlId of ids) await linkEvidence(controlId, detail.id);
        setLinkOpen(false);
        return `연결 완료: ${detail.title}을(를) ${ids.length}개 통제에 추가로 연결했습니다. 파일은 다시 올리지 않았습니다.`;
      })}
    /> : null}
    {detail ? <NewVersionDialog
      detail={detail}
      open={versionOpen}
      onOpenChange={setVersionOpen}
      onSubmit={(input) => run(async () => {
        const created = await createEvidenceVersion(detail.id, input);
        setVersionOpen(false);
        return `등록 완료: v${created.version_no}. 확인 전까지 연결된 통제는 기존 사용 가능 버전을 계속 사용합니다.`;
      })}
    /> : null}
    <RejectDialog
      target={rejectTarget}
      onOpenChange={(open) => { if (!open) setRejectTarget(null); }}
      onSubmit={(comment) => run(async () => {
        if (!rejectTarget) return "";
        await reviewEvidenceVersion(rejectTarget.id, { decision: "rejected", comment });
        setRejectTarget(null);
        return `반려 완료: v${rejectTarget.version_no}. 제출자는 새 버전으로 재제출할 수 있습니다.`;
      })}
    />
  </>;
}

function SummaryTile({ active, description, label, onClick, tone, unit, value }: { active: boolean; description: string; label: string; onClick: () => void; tone: "wait" | "danger"; unit: string; value: number }) {
  return <Button aria-label={`${label} ${value}${unit} 목록 보기`} className="evidence-stat rounded-xl bg-card p-4 shadow-xs" data-active={active} data-tone={tone} onClick={onClick} type="button" variant="outline">
    <span className="flex w-full items-center justify-between gap-2 text-sm font-semibold text-foreground">{label}<ArrowRight className="size-4 text-muted-foreground" aria-hidden="true" /></span>
    <span><span className="evidence-stat-value">{value}</span><span className="ml-1 text-sm text-muted-foreground">{unit}</span></span>
    <span className="text-xs font-normal text-muted-foreground">{description}</span>
  </Button>;
}

function OverdueRequests({ requests, onBack }: { requests: EvidenceRequest[]; onBack: () => void }) {
  return <Card className="mt-4">
    <CardHeader className="border-b">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div><CardTitle>요청 기한 초과 {requests.length}건</CardTitle><CardDescription className="mt-1">여러 통제의 요청을 요약합니다. 항목을 선택하면 해당 통제의 증적 탭에서 제출·재제출을 처리합니다.</CardDescription></div>
        <Button onClick={onBack} size="sm" type="button" variant="outline">증적 목록으로</Button>
      </div>
    </CardHeader>
    <CardContent className="overflow-x-auto p-0">
      <Table className="min-w-[48rem]">
        <TableHeader><TableRow className="hover:bg-transparent"><TableHead className="px-4">요청 항목</TableHead><TableHead>통제 항목</TableHead><TableHead>담당자</TableHead><TableHead>제출 기한</TableHead><TableHead>상태</TableHead><TableHead className="px-4 text-right">이동</TableHead></TableRow></TableHeader>
        <TableBody>
          {requests.map((request) => {
            const state = request.display_state ?? "not_submitted";
            const lastRejection = request.submissions?.at(-1)?.review_comment;
            return <TableRow key={request.id}>
              <TableCell className="px-4 py-3"><p className="font-semibold">{request.title}</p><p className="mt-1 font-mono text-xs text-muted-foreground">REQ-{request.id.slice(-3)}</p></TableCell>
              <TableCell className="text-sm"><p className="font-medium">{request.instance_control?.control_key} {request.instance_control?.title}</p><p className="text-xs text-muted-foreground">{request.instance_control?.instance_name}</p></TableCell>
              <TableCell className="text-sm">{request.assignee?.display_name}</TableCell>
              <TableCell className="text-sm"><span className="font-semibold text-destructive">{dueLabel(request.due_at)}</span><span className="block text-xs text-muted-foreground">{formatDate(request.due_at)}</span></TableCell>
              <TableCell><EvidenceBadge label={state === "rejected" && lastRejection ? `반려 · ${lastRejection.slice(0, 14)}${lastRejection.length > 14 ? "…" : ""}` : requestStateLabel[state]} tone={requestStateTone[state]} /></TableCell>
              <TableCell className="px-4 text-right"><a className={buttonVariants({ size: "sm", variant: "outline" })} href={`/control-items/${request.instance_control_id}?tab=evidence`}>증적 탭 열기 <ArrowRight aria-hidden="true" /></a></TableCell>
            </TableRow>;
          })}
          {requests.length === 0 ? <TableRow><TableCell className="py-12 text-center text-muted-foreground" colSpan={6}>기한을 넘긴 요청이 없습니다.</TableCell></TableRow> : null}
        </TableBody>
      </Table>
    </CardContent>
  </Card>;
}

type PanelProps = {
  detail: EvidenceDetail;
  job: CollectionJob | undefined;
  onAccept: (version: EvidenceVersionDetail) => void;
  onReject: (version: EvidenceVersionDetail) => void;
  onNewVersion: () => void;
  onLinkControls: () => void;
  onDownload: (version: EvidenceVersionDetail) => void;
  onCollect: () => void;
  onArchive: () => void;
  onReviewer: (version: EvidenceVersionDetail, reviewer: ActorReference) => void;
};

function EvidenceDetailPanel({ detail, job, onAccept, onReject, onNewVersion, onLinkControls, onDownload, onCollect, onArchive, onReviewer }: PanelProps) {
  const { actors: reviewers } = useAssignableActors(true);
  const requestedVersion = useSearchParams().get("version");
  useEffect(() => {
    if (requestedVersion) document.getElementById("evidence-version-" + requestedVersion)?.scrollIntoView({ block: "center" });
  }, [requestedVersion, detail.id]);
  const latest = detail.versions[0];
  const usable = detail.versions.find((version) => version.id === detail.usable_version_id);
  const pending = detail.versions.find((version) => version.review_status === "pending_review");
  const downloadable = usable ?? latest;
  const automatic = detail.source_type === "connector";
  const sourceUrl = webLink(latest?.original_url);

  return <aside aria-label="선택한 증적 상세" className="min-w-0 scroll-mt-4 xl:sticky xl:top-4 xl:max-h-[calc(100dvh-2rem)] xl:overflow-y-auto xl:overscroll-contain xl:rounded-xl" id={DETAIL_PANEL_ID}>
    <Card>
      <CardHeader className="gap-2 border-b">
        <CardDescription className="font-mono text-xs">{detail.asset_key} · {detail.owner_instance?.name} · {sourceLabel(detail.source_type, detail.connector)}</CardDescription>
        <CardTitle className="text-lg">{detail.title}</CardTitle>
        <div className="evidence-version-callout mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border px-3 py-2 text-sm">
          <span>최신 <strong>{latest ? `v${latest.version_no}` : "—"}</strong></span>
          {automatic ? null : <><span aria-hidden="true" className="text-muted-foreground">·</span>
          <span>사용 가능 <strong>{usable ? `v${usable.version_no}` : "없음"}</strong></span></>}
          {usable ? <span className="text-xs text-muted-foreground">({validityLabel(usable.validity_status, usable.expires_at)})</span> : null}
        </div>
        {detail.usages.length > 1 ? <p className="evidence-reuse-note rounded-lg border px-3 py-2 text-xs leading-5"><Link2 className="mr-1 inline size-3.5" aria-hidden="true" />연결된 <strong>{detail.usages.length}개 통제</strong>에서 이 증적을 재사용합니다.{automatic ? "" : " 새 버전은 모든 통제에서 조회되고, 확인이 끝나야 사용 가능한 버전에 반영됩니다."}</p> : null}
      </CardHeader>
      <CardContent className="space-y-5 pt-5">
        <div className="flex flex-wrap gap-2">
          {/* Collected evidence is judged in the control's test tab: the first thing offered is the way there. */}
          {automatic ? detail.usages.slice(0, 3).map((usage) => <a className={buttonVariants({ size: "sm" })} href={`/control-items/${usage.instance_control_id}?tab=test`} key={usage.evidence_link_id}><ShieldCheck aria-hidden="true" /> 판정 보기 · {usage.common_control.control_key}</a>) : null}
          {automatic && detail.usages.length > 3 ? <a className={buttonVariants({ size: "sm", variant: "outline" })} href="#usage-title">외 {detail.usages.length - 3}개 통제</a> : null}
          {automatic ? null : <Button onClick={onNewVersion} size="sm" type="button"><FilePlus2 aria-hidden="true" /> 새 버전 등록</Button>}
          <Button onClick={onLinkControls} size="sm" type="button" variant="outline"><Link2 aria-hidden="true" /> 다른 통제에 연결</Button>
          {downloadable ? <Button onClick={() => onDownload(downloadable)} size="sm" type="button" variant="outline"><Download aria-hidden="true" /> 다운로드 v{downloadable.version_no}</Button> : null}
          {automatic && EVIDENCE_API_MODE !== "live" ? <Button disabled={job?.status === "running" || job?.status === "queued"} onClick={onCollect} size="sm" type="button" variant="outline"><RefreshCw aria-hidden="true" /> 지금 수집</Button> : null}
          {sourceUrl ? <a className={buttonVariants({ size: "sm", variant: "outline" })} href={sourceUrl} rel="noreferrer" target="_blank"><ArrowRight aria-hidden="true" /> 원본 열기</a> : null}
          {/* Only unused evidence can leave the library; a linked one must be unlinked first so no control loses it silently. */}
          {!automatic && detail.usages.length === 0 ? <Button onClick={() => { if (window.confirm(`'${detail.title}'을(를) 목록에서 내립니다. 버전과 이력은 남습니다.`)) onArchive(); }} size="sm" type="button" variant="outline"><Archive aria-hidden="true" /> 보관 처리</Button> : null}
        </div>
        {automatic && EVIDENCE_API_MODE === "live" ? <p className="rounded-lg border bg-muted/40 px-3 py-2 text-xs leading-5 text-muted-foreground">자동 수집 증적{latest?.collected_at ? ` 마지막 수집 ${formatDateTime(latest.collected_at)}.` : ""}</p> : null}

        {detail.source_type === "connector" && job ? <div className="rounded-lg border p-3 text-sm">
          <div className="flex items-center justify-between gap-2"><span className="font-medium">최근 수집 작업</span><EvidenceBadge label={collectionStatusLabel[job.status]} tone={job.status === "failed" ? "danger" : job.status === "succeeded" ? "ok" : "wait"} /></div>
          <p className="mt-1 text-xs text-muted-foreground">요청 {formatDateTime(job.requested_at)}{job.finished_at ? ` · 종료 ${formatDateTime(job.finished_at)}` : ""}</p>
          {job.failure_code ? <p className="mt-2 text-xs leading-5 text-destructive"><strong>{collectionFailureLabel[job.failure_code]}</strong> · {job.failure_detail}</p> : null}
        </div> : null}

        {pending && !automatic ? <section aria-label="확인 대기 버전" className="rounded-lg border p-3">
          <div className="flex items-center justify-between gap-2"><h2 className="text-sm font-semibold">v{pending.version_no} 증적 확인</h2><EvidenceBadge label="확인 대기" tone="wait" /></div>
          <p className="mt-1 text-xs leading-5 text-muted-foreground">요청한 대상·기간의 자료인지, 필수 항목과 서명이 있는지 확인합니다. 통제 준수 여부(Pass/Fail) 판정은 검증·재시험 탭에서 합니다.</p>
          {(EVIDENCE_API_MODE === "live" ? pending.permissions?.can_execute !== true : pending.reviewer?.id !== CURRENT_USER.id)
            ? <p className="mt-3 flex items-center gap-2 rounded-md bg-muted px-3 py-2 text-xs"><ShieldCheck className="size-4" aria-hidden="true" />지정된 확인자만 확인·반려할 수 있습니다. 확인자: {pending.reviewer?.display_name ?? "미지정"}</p>
            : <div className="mt-3 flex flex-wrap gap-2">
              <Button onClick={() => onAccept(pending)} size="sm" type="button"><CheckCircle2 aria-hidden="true" /> 확인 완료</Button>
              <Button onClick={() => onReject(pending)} size="sm" type="button" variant="outline"><XCircle aria-hidden="true" /> 반려</Button>
            </div>}
          {/* The submitter or the current reviewer can hand the check to someone else; the server decides who may. */}
          {automatic ? null : <div className="mt-3 grid gap-2 text-xs sm:flex sm:items-center"><span className="shrink-0 text-muted-foreground">확인자 변경</span><Select value={pending.reviewer?.id ?? ""} onValueChange={(id) => { const next = reviewers.find((actor) => actor.id === id); if (next && next.id !== pending.reviewer?.id) onReviewer(pending, next); }}><SelectTrigger aria-label="확인자 변경" className="h-8 w-full min-w-0 sm:w-48"><SelectValue placeholder="확인자 선택" /></SelectTrigger><SelectContent>{reviewers.map((actor) => <SelectItem key={actor.id} value={actor.id}>{actor.display_name}</SelectItem>)}</SelectContent></Select></div>}
        </section> : null}

        <section aria-labelledby="version-history-title">
          <h2 className="flex items-center gap-1.5 text-sm font-semibold" id="version-history-title"><History className="size-4" aria-hidden="true" /> 버전 이력</h2>
          <ol className="mt-2 space-y-2">
            {detail.versions.map((version) => <li id={"evidence-version-" + version.id} className={cn("rounded-lg border p-3 text-sm", version.id === detail.usable_version_id && "border-primary/50", version.id === requestedVersion && "bg-primary/5 ring-2 ring-primary")} key={version.id}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="flex items-center gap-2"><strong>v{version.version_no}</strong>{version.id === detail.usable_version_id ? <Badge variant="secondary">사용 가능</Badge> : null}</span>
                <EvidenceBadge label={automatic && version.review_status === "pending_review" ? "자동 판정" : version.review_status === "accepted" && version.validity_status === "expired" ? "만료" : reviewStatusLabel[version.review_status]} tone={automatic && version.review_status === "pending_review" ? "neutral" : version.review_status === "accepted" && version.validity_status === "expired" ? "danger" : reviewStatusTone[version.review_status]} />
              </div>
              <dl className="mt-2 grid grid-cols-[5.5rem_minmax(0,1fr)] gap-x-2 gap-y-1 text-xs">
                <dt className="text-muted-foreground">제출</dt><dd>{formatDateTime(version.submitted_at)} · {submitterName(version.submitted_by)}</dd>
                {version.source_generated_at ? <><dt className="text-muted-foreground">원본 생성</dt><dd>{formatDateTime(version.source_generated_at)} <span className="text-muted-foreground">(수집 {formatDateTime(version.collected_at)})</span></dd></> : null}
                <dt className="text-muted-foreground">확인</dt><dd>{automatic && !version.reviewed_by ? "자동 판정 (검증·재시험 탭)" : version.reviewed_by ? `${formatDateTime(version.reviewed_at)} · ${version.reviewed_by.display_name}` : `대기 · 확인자 ${version.reviewer?.display_name ?? "미지정"}`}</dd>
                {version.coverage ? <><dt className="text-muted-foreground">대상 기간</dt><dd>{formatDate(version.coverage.start)} ~ {formatDate(version.coverage.end)}</dd></> : null}
                <dt className="text-muted-foreground">유효기한</dt><dd>{version.expires_at ? `${formatDate(version.expires_at)} (${validityLabel(version.validity_status, version.expires_at)})` : "미지정"}</dd>
                <dt className="text-muted-foreground">원본</dt><dd className="min-w-0">{version.storage_state === "stored" ? <span className="break-all">{version.file_name} · {formatBytes(version.size_bytes)} · <span className="font-mono">{shortDigest(version.digest)}</span> · {contentStatusLabel[version.content_status]}</span> : <span className="block space-y-1"><span className="block text-destructive">원본 미보관</span><ReferenceLink reference={version.original_url} /></span>}</dd>
              </dl>
              {version.review_comment ? <p className={cn("mt-2 rounded-md px-2 py-1.5 text-xs", version.review_status === "rejected" ? "bg-destructive/5 text-destructive" : "bg-muted")}>{version.review_status === "rejected" ? "반려 사유: " : "확인 메모: "}{version.review_comment}</p> : null}
            </li>)}
          </ol>
        </section>

        <section aria-labelledby="usage-title">
          <h2 className="text-sm font-semibold" id="usage-title">연결된 통제 {detail.usages.length}곳</h2>
          <ul className="mt-2 divide-y rounded-lg border">
            {detail.usages.map((usage) => <li className="flex items-center justify-between gap-2 px-3 py-2 text-sm" key={usage.evidence_link_id}>
              <span className="min-w-0"><span className="block truncate font-medium">{usage.common_control.control_key} {usage.common_control.title}</span><span className="block text-xs text-muted-foreground">{usage.instance.name} · {usage.link_mode === "rolling" ? "최신 사용 가능 버전 사용" : "특정 버전 고정"} · {formatDate(usage.linked_at)} 연결</span></span>
              {/* Collected evidence is judged by its test run, so the useful destination is the test tab, not the evidence tab. */}
              {automatic
                ? <a className={buttonVariants({ size: "sm", variant: "outline" })} href={`/control-items/${usage.instance_control_id}?tab=test`}>판정 보기 <ArrowRight aria-hidden="true" /></a>
                : <a aria-label={`${usage.common_control.control_key} 증적 탭 열기`} className={buttonVariants({ size: "icon", variant: "ghost" })} href={`/control-items/${usage.instance_control_id}?tab=evidence`}><ArrowRight aria-hidden="true" /></a>}
            </li>)}
            {detail.usages.length === 0 ? <li className="px-3 py-3 text-sm text-muted-foreground">연결된 통제가 없습니다.</li> : null}
          </ul>
        </section>
      </CardContent>
    </Card>
  </aside>;
}

type RegisterInput = Parameters<typeof uploadEvidence>[0];

function RegisterEvidenceDialog({ instances, open, onOpenChange, onSubmit }: { instances: Array<{ id: string; name: string }>; open: boolean; onOpenChange: (open: boolean) => void; onSubmit: (input: RegisterInput) => void }) {
  const { controls, error } = useLinkableControls(open);
  const [title, setTitle] = useState("");
  const [controlIds, setControlIds] = useState<string[]>([]);
  const [ownerId, setOwnerId] = useState("");
  const [reviewerId, setReviewerId] = useState("");
  const [classification, setClassification] = useState<Classification>("internal");
  const [periodStart, setPeriodStart] = useState("");
  const [periodEnd, setPeriodEnd] = useState("");
  const [expires, setExpires] = useState("");
  const [sourceValue, setSourceValue] = useState<SourceValue>({ mode: "file", file: null });
  const { actors: reviewers } = useAssignableActors(open);
  const reviewer: ActorReference | undefined = reviewers.find((actor) => actor.id === reviewerId);
  // The managing scope defaults to the first linked control's Instance.
  const firstControl = controls.find((control) => control.id === controlIds[0]);
  const ownerOptions = [...new Map([...instances.map((instance) => [instance.id, instance.name] as const), ...controls.map((control) => [control.instance_id, control.instance_name] as const)]).entries()];
  const owner = ownerId || firstControl?.instance_id || "";
  const source = sourcePayload(sourceValue);
  // Without a control the evidence only enters the library, so a reviewer and a managing scope must be named.
  const ready = Boolean(title.trim() && (controlIds.length > 0 ? EVIDENCE_API_MODE === "live" || reviewer : reviewer && owner) && (source.file || source.original_url));

  return <Dialog open={open} onOpenChange={onOpenChange}>
    <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-2xl">
      <DialogHeader><DialogTitle>증적 등록</DialogTitle><DialogDescription>하나의 증적을 여러 통제 항목에 연결할 수 있습니다. 같은 파일을 통제마다 다시 올리지 마세요. 이미 등록된 파일이면 등록이 거부되고 기존 증적을 안내합니다.</DialogDescription></DialogHeader>
      <div className="grid gap-4 py-1">
        <div className="grid gap-1.5"><Label htmlFor="evidence-title">증적명 (필수)</Label><Input id="evidence-title" onChange={(event) => setTitle(event.target.value)} placeholder="예: 분기 권한 검토 결과" value={title} /></div>
        <ControlPicker controls={controls} error={error} label="연결할 통제 항목 (여러 개 선택 가능 · 비우면 확인자와 조직 범위 필수)" onChange={setControlIds} value={controlIds} />
        <EvidenceSourceFields value={sourceValue} onChange={setSourceValue} />
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="grid gap-1.5"><Label>관리 조직 범위</Label><Select value={owner} onValueChange={setOwnerId}><SelectTrigger aria-label="관리 조직 범위" className="w-full"><SelectValue placeholder="첫 통제 항목의 조직 범위" /></SelectTrigger><SelectContent>{ownerOptions.map(([id, name]) => <SelectItem key={id} value={id}>{name}</SelectItem>)}</SelectContent></Select></div>
          <div className="grid gap-1.5"><Label>확인자 {controlIds.length > 0 && EVIDENCE_API_MODE === "live" ? "(선택)" : "(필수)"}</Label><Select value={reviewerId} onValueChange={setReviewerId}><SelectTrigger aria-label="확인자" className="w-full"><SelectValue placeholder="확인자 선택" /></SelectTrigger><SelectContent>{reviewers.map((actor) => <SelectItem key={actor.id} value={actor.id}>{actor.display_name}</SelectItem>)}</SelectContent></Select></div>
        </div>
        {/* Rarely changed: kept one click away so the form shows only what is needed to register. */}
        <details className="rounded-lg border px-3 py-2">
          <summary className="cursor-pointer text-sm font-medium">추가 정보 (선택) · 보안 등급, 유효기한, 대상 기간</summary>
          <div className="mt-3 grid gap-4 sm:grid-cols-2">
            <ClassificationSelect onChange={setClassification} value={classification} />
            <div className="grid gap-1.5"><Label htmlFor="evidence-expires">유효기한 (선택)</Label><Input id="evidence-expires" onChange={(event) => setExpires(event.target.value)} type="date" value={expires} /></div>
            <PeriodFields end={periodEnd} idPrefix="evidence" onEnd={setPeriodEnd} onStart={setPeriodStart} start={periodStart} />
          </div>
          <p className="mt-3 text-xs text-muted-foreground">유효기한은 해당일 23:59:59 (KST)까지입니다. 대상 기간은 이 자료가 설명하는 기간(예: 3분기)입니다.</p>
        </details>
      </div>
      <DialogFooter><Button onClick={() => onOpenChange(false)} type="button" variant="outline">취소</Button><Button disabled={!ready} onClick={() => onSubmit({
        title,
        instance_control_id: controlIds[0],
        additional_instance_control_ids: controlIds.slice(1),
        owner_instance_id: owner || controlIds[0],
        reviewer: reviewer ?? null,
        classification,
        expires_at: expires ? endOfLocalDay(expires) : null,
        coverage_start: periodStart ? startOfLocalDay(periodStart) : null,
        coverage_end: periodEnd ? endOfLocalDay(periodEnd) : null,
        ...source,
      })} type="button"><FileUp aria-hidden="true" /> 등록</Button></DialogFooter>
    </DialogContent>
  </Dialog>;
}

function NewVersionDialog({ detail, open, onOpenChange, onSubmit }: { detail: EvidenceDetail; open: boolean; onOpenChange: (open: boolean) => void; onSubmit: (input: Parameters<typeof createEvidenceVersion>[1]) => void }) {
  const [expires, setExpires] = useState("");
  const [sourceValue, setSourceValue] = useState<SourceValue>({ mode: "file", file: null });
  const nextNo = (detail.versions[0]?.version_no ?? 0) + 1;
  const count = detail.usages.length;
  const message = useMemo(() => count > 0
    ? `연결된 ${count}개 통제에서 새 버전을 조회할 수 있습니다. 확인이 완료되면 사용 가능한 버전에 반영됩니다.`
    : "아직 연결된 통제가 없습니다. 확인이 완료되면 사용 가능한 버전에 반영됩니다.", [count]);

  return <Dialog open={open} onOpenChange={onOpenChange}>
    <DialogContent className="sm:max-w-lg">
      <DialogHeader><DialogTitle>{detail.title} · v{nextNo} 등록</DialogTitle><DialogDescription>기존 파일을 덮어쓰지 않고 새 버전을 만듭니다. 이전 버전과 확인 이력은 그대로 남습니다.</DialogDescription></DialogHeader>
      <p className="evidence-reuse-note rounded-lg border px-3 py-2 text-sm leading-6" role="note">{message}</p>
      <div className="grid gap-4 py-1">
        <EvidenceSourceFields value={sourceValue} onChange={setSourceValue} />
        <div className="grid gap-1.5"><Label htmlFor="version-expires">유효기한 (선택)</Label><Input id="version-expires" onChange={(event) => setExpires(event.target.value)} type="date" value={expires} /></div>
      </div>
      <DialogFooter><Button onClick={() => onOpenChange(false)} type="button" variant="outline">취소</Button><Button onClick={() => onSubmit({ expires_at: expires ? endOfLocalDay(expires) : null, ...sourcePayload(sourceValue) })} type="button"><FilePlus2 aria-hidden="true" /> v{nextNo} 등록</Button></DialogFooter>
    </DialogContent>
  </Dialog>;
}
