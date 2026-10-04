"use client";

import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ArrowRight, CheckCircle2, ClipboardList, FilePlus2, FileUp, Link2, Search, Send, Unlink, XCircle } from "lucide-react";

import { ClassificationSelect, ControlPicker, CreateRequestDialog, PeriodFields, useLinkableControls } from "@/components/evidence/evidence-forms";
import { EvidenceBadge, EvidenceSourceFields, NoticeBar, RejectDialog, problemNotice, sourcePayload, type Notice, type SourceValue } from "@/components/evidence/evidence-shared";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { ActorReference, Classification, EvidenceLibraryItem, EvidenceRequest, InstanceControlEvidenceLinkItem, InstanceControlId, InstanceId } from "@/lib/api-types";
import {
  EVIDENCE_API_MODE,
  cancelEvidenceRequest,
  createEvidenceRequest,
  linkEvidence,
  listEvidenceRequests,
  listInstanceControlEvidenceLinks,
  reviewEvidenceVersion,
  searchLinkableEvidence,
  submitEvidenceRequest,
  unlinkEvidence,
  uploadEvidence,
} from "@/lib/api-evidence-service";
import {
  dueLabel,
  endOfLocalDay,
  formatDate,
  latestStatusLabel,
  requestStateLabel,
  requestStateTone,
  sourceLabel,
  submitterName,
  startOfLocalDay,
  validityLabel,
  validityTone,
} from "@/lib/evidence-display";
import { CURRENT_USER } from "@/lib/evidence-mock-data";
import { AssignmentEditor } from "@/components/assignment-editor";
import { useAssignableActors, useAssignment } from "@/lib/business-permissions";

type ControlEvidenceTabProps = {
  /** Automatic collectors own the evidence lifecycle; this tab remains read-only for its versions. */
  automatedCollection?: boolean;
  instanceControlId: InstanceControlId;
  instanceId: InstanceId;
  /** `ControlInstance.owner_id` equivalent: default assignee for new requests. */
  ownerName: string;
};

/**
 * Evidence tab of an Instance Control: what must be submitted (requests) and what is already
 * linked. Reuse of an existing asset is a first-class action so no file is uploaded twice.
 */
export function ControlEvidenceTab({ automatedCollection = false, instanceControlId, instanceId, ownerName }: ControlEvidenceTabProps) {
  const requestedNotification = useSearchParams().get("request");
  const assignment = useAssignment("/instance-controls/" + instanceControlId);
  const canExecute = EVIDENCE_API_MODE === "live" ? assignment.data?.permissions.can_execute === true : true;
  const [requests, setRequests] = useState<EvidenceRequest[]>([]);
  const [links, setLinks] = useState<InstanceControlEvidenceLinkItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<Notice>(null);
  const [assignmentTarget, setAssignmentTarget] = useState<EvidenceRequest | null>(null);
  const [requestOpen, setRequestOpen] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [linkOpen, setLinkOpen] = useState(false);
  const [submitTarget, setSubmitTarget] = useState<EvidenceRequest | null>(null);
  const [rejectTarget, setRejectTarget] = useState<{ id: string; version_no: number } | null>(null);

  const load = useCallback(async () => {
    const [requestPage, linkItems] = await Promise.all([listEvidenceRequests({ instance_control_id: instanceControlId }), listInstanceControlEvidenceLinks(instanceControlId)]);
    setRequests(requestPage.data);
    setLinks(linkItems);
    setLoading(false);
  }, [instanceControlId]);

  useEffect(() => {
    let cancelled = false;
    Promise.all([listEvidenceRequests({ instance_control_id: instanceControlId }), listInstanceControlEvidenceLinks(instanceControlId)]).then(([requestPage, linkItems]) => {
      if (cancelled) return;
      setRequests(requestPage.data);
      setLinks(linkItems);
      setLoading(false);
    }).catch((error) => {
      if (cancelled) return;
      setNotice(problemNotice(error));
      setLoading(false);
    });
    return () => { cancelled = true; };
  }, [instanceControlId]);

  const run = async (action: () => Promise<string>) => {
    try {
      setNotice({ kind: "ok", message: await action() });
      if (EVIDENCE_API_MODE === "live") window.dispatchEvent(new Event("grc-evidence-changed"));
      await load();
    } catch (error) {
      setNotice(problemNotice(error));
    }
  };

  const reviewLatest = async (item: InstanceControlEvidenceLinkItem, decision: "accepted") => run(async () => {
    const latest = item.latest_version!;
    await reviewEvidenceVersion(latest.id, { decision });
    return `확인 완료: ${item.evidence_asset.title} v${latest.version_no}`;
  });

  useEffect(() => {
    if (!loading && requestedNotification) document.getElementById("evidence-request-" + requestedNotification)?.scrollIntoView({ block: "center" });
  }, [loading, requestedNotification]);

  const openRequests = requests.filter((request) => request.display_state !== "completed");
  const doneRequests = requests.filter((request) => request.display_state === "completed");

  return <div className="space-y-5">
    <NoticeBar notice={notice} />

    <Card>
      <CardHeader className="gap-3 border-b">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div><CardTitle className="flex items-center gap-2"><ClipboardList className="size-4" aria-hidden="true" /> 필요 증적</CardTitle><CardDescription className="mt-1">이 통제 항목에 제출이 필요한 자료입니다. 반려 후 재제출해도 이전 제출과 반려 사유는 남습니다.</CardDescription></div>
          {!automatedCollection ? <Button disabled={!canExecute} onClick={() => setRequestOpen(true)} size="sm" type="button" variant="outline"><Send aria-hidden="true" /> 증적 요청</Button> : null}
        </div>
      </CardHeader>
      <CardContent className="overflow-x-auto p-0">
        <Table className="min-w-[44rem]">
          <TableHeader><TableRow className="hover:bg-transparent"><TableHead className="px-4">요청 항목</TableHead><TableHead>담당자</TableHead><TableHead>제출 기한</TableHead><TableHead>상태</TableHead><TableHead className="px-4 text-right">동작</TableHead></TableRow></TableHeader>
          <TableBody>
            {[...openRequests, ...doneRequests].map((request) => {
              const state = request.display_state ?? "not_submitted";
              const history = request.submissions ?? [];
              const lastRejected = state === "rejected" ? history.at(-1)?.review_comment : null;
              const overdue = request.due_state === "overdue";
              return <TableRow key={request.id} className={requestedNotification === request.id ? "bg-primary/10 ring-1 ring-inset ring-primary" : undefined} id={"evidence-request-" + request.id}>
                <TableCell className="px-4 py-3 align-top">
                  <p className="font-semibold">{request.title}</p>
                  {request.target_period_start || request.target_period_end ? <p className="mt-1 text-xs text-muted-foreground">대상 기간 {formatDate(request.target_period_start)} ~ {formatDate(request.target_period_end)}</p> : null}
                  {history.length > 0 ? <ol className="mt-2 space-y-1 text-xs text-muted-foreground">{history.map((submission) => <li key={submission.id}>{submission.submission_no}회차 · v{submission.version_no} · {formatDate(submission.submitted_at)} {submission.submitted_by.display_name}{submission.review_status === "rejected" ? <span className="text-destructive"> · 반려: {submission.review_comment}</span> : submission.review_status === "accepted" ? " · 확인 완료" : " · 확인 대기"}</li>)}</ol> : null}
                </TableCell>
                <TableCell className="align-top text-sm">{request.assignee?.display_name}{EVIDENCE_API_MODE === "live" && <Button variant="ghost" size="sm" onClick={() => setAssignmentTarget(request)}>담당자 관리</Button>}</TableCell>
                <TableCell className="align-top text-sm"><span className={overdue ? "font-semibold text-destructive" : state === "completed" ? "text-muted-foreground" : "font-medium"}>{state === "completed" ? "완료" : dueLabel(request.due_at)}</span><span className="block text-xs text-muted-foreground">{formatDate(request.due_at)}</span></TableCell>
                <TableCell className="align-top"><EvidenceBadge label={lastRejected ? `반려 · ${lastRejected.length > 12 ? `${lastRejected.slice(0, 12)}…` : lastRejected}` : requestStateLabel[state]} tone={requestStateTone[state]} /></TableCell>
                <TableCell className="px-4 text-right align-top">
                  {!automatedCollection && state === "not_submitted" && (EVIDENCE_API_MODE !== "live" || request.permissions?.can_execute) ? <Button onClick={() => setSubmitTarget(request)} size="sm" type="button"><FileUp aria-hidden="true" /> 제출</Button> : null}
                  {!automatedCollection && state === "rejected" && (EVIDENCE_API_MODE !== "live" || request.permissions?.can_execute) ? <Button onClick={() => setSubmitTarget(request)} size="sm" type="button"><FilePlus2 aria-hidden="true" /> 재제출</Button> : null}
                  {!automatedCollection && state === "submitted" ? <span className="text-xs text-muted-foreground">확인자 확인 중</span> : null}
                  {!automatedCollection && (state === "not_submitted" || state === "rejected") && canExecute ? <Button className="ml-2" onClick={() => { if (window.confirm(`'${request.title}' 요청을 취소합니다.`)) void run(async () => { await cancelEvidenceRequest(request.id); return `요청 취소: ${request.title}`; }); }} size="sm" type="button" variant="ghost">취소</Button> : null}
                </TableCell>
              </TableRow>;
            })}
            {!loading && requests.length === 0 ? <TableRow><TableCell className="py-10 text-center text-muted-foreground" colSpan={5}>요청된 증적이 없습니다. 필요한 자료가 있으면 증적 요청을 만드세요.</TableCell></TableRow> : null}
            {loading ? <TableRow><TableCell className="py-10 text-center text-muted-foreground" colSpan={5}>불러오는 중…</TableCell></TableRow> : null}
          </TableBody>
        </Table>
      </CardContent>
    </Card>

    <Card>
      <CardHeader className="gap-3 border-b">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div><CardTitle className="flex items-center gap-2"><Link2 className="size-4" aria-hidden="true" /> 연결된 증적 {links.length}건</CardTitle><CardDescription className="mt-1">{automatedCollection ? "자동 수집된 Evidence Version과 원본 정보를 확인합니다." : "다른 통제에서 이미 제출된 증적은 파일을 다시 올리지 않고 연결합니다. 새 버전은 연결된 모든 통제에 함께 반영됩니다."}</CardDescription></div>
          {!automatedCollection ? <div className="flex flex-wrap gap-2"><Button disabled={!canExecute} onClick={() => setLinkOpen(true)} size="sm" type="button"><Link2 aria-hidden="true" /> 기존 증적 연결</Button><Button disabled={!canExecute} onClick={() => setUploadOpen(true)} size="sm" type="button" variant="outline"><FileUp aria-hidden="true" /> 새 증적 업로드</Button></div> : null}
        </div>
      </CardHeader>
      <CardContent className="divide-y p-0">
        {links.map((item) => {
          const latest = item.latest_version;
          const usable = item.usable_version;
          const status = latestStatusLabel(latest, usable);
          const canReview = latest?.review_status === "pending_review" && (EVIDENCE_API_MODE === "live" ? latest.permissions?.can_execute === true : latest.reviewer?.id === CURRENT_USER.id);
          const collected = item.evidence_asset.source_type === "connector";
          return <article className="grid gap-3 p-4 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center" key={item.evidence_link.id}>
            <div className="min-w-0">
              {/* Collected evidence is judged by its test run: no review state, no usable-version wording. */}
              <div className="flex flex-wrap items-center gap-2"><p className="font-semibold">{item.evidence_asset.title}</p>{collected && latest?.review_status === "pending_review" ? <EvidenceBadge label="자동 판정" tone="neutral" /> : <EvidenceBadge {...status} />}</div>
              <p className="mt-1 text-sm text-muted-foreground">
                최신 <strong className="text-foreground">{latest ? `v${latest.version_no}` : "—"}</strong>
                {collected ? null : <> · 사용 가능 <strong className="text-foreground">{usable ? `v${usable.version_no}` : "없음"}</strong>
                {" · "}유효기한 <span className={validityTone(usable?.validity_status) === "danger" ? "text-destructive" : undefined}>{validityLabel(usable?.validity_status, usable?.expires_at)}</span></>}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">{item.evidence_asset.asset_key} · {sourceLabel(item.evidence_asset.source_type, item.evidence_asset.connector)} · {submitterName(item.evidence_link.linked_by)} {formatDate(item.evidence_link.linked_at)} 연결{item.evidence_asset.active_usage_count > 1 ? <span className="font-medium text-foreground"> · {item.evidence_asset.active_usage_count}개 통제에서 재사용 중</span> : null}</p>
            </div>
            <div className="flex flex-wrap gap-2 lg:justify-end">
              {!automatedCollection && canReview ? <><Button onClick={() => reviewLatest(item, "accepted")} size="sm" type="button"><CheckCircle2 aria-hidden="true" /> v{latest.version_no} 확인</Button><Button onClick={() => setRejectTarget({ id: latest.id, version_no: latest.version_no })} size="sm" type="button" variant="outline"><XCircle aria-hidden="true" /> 반려</Button></> : null}
              <a className={buttonVariants({ size: "sm", variant: "ghost" })} href={`/evidence?evidence=${encodeURIComponent(item.evidence_asset.id)}&instance=${encodeURIComponent(instanceId)}`}>Evidence Version 보기 <ArrowRight aria-hidden="true" /></a>
              {!automatedCollection && !collected ? <Button disabled={!canExecute} aria-label={`${item.evidence_asset.title} 연결 해제`} onClick={() => run(async () => { await unlinkEvidence(item.evidence_link.id); return `연결 해제: ${item.evidence_asset.title}. 과거 감사 기준 시점의 연결 이력은 유지됩니다.`; })} size="sm" type="button" variant="ghost"><Unlink aria-hidden="true" /> 해제</Button> : null}
            </div>
          </article>;
        })}
        {!loading && links.length === 0 ? <p className="p-6 text-center text-sm text-muted-foreground">연결된 증적이 없습니다.</p> : null}
      </CardContent>
    </Card>

    <Dialog open={assignmentTarget !== null} onOpenChange={open => { if (!open) setAssignmentTarget(null); }}><DialogContent><DialogHeader><DialogTitle>증적 요청 담당자</DialogTitle><DialogDescription>요청 자료를 제출할 담당자를 지정합니다.</DialogDescription></DialogHeader>{assignmentTarget && <AssignmentEditor path={"/evidence-requests/" + assignmentTarget.id} onChanged={() => { setAssignmentTarget(null); void load().catch(error => setNotice(problemNotice(error))); }} />}</DialogContent></Dialog>
    {!automatedCollection && requestOpen ? <CreateRequestDialog defaultAssignee={ownerName} open={requestOpen} onOpenChange={setRequestOpen} onSubmit={(input) => run(async () => {
      const created = await createEvidenceRequest({ ...input, instance_control_id: instanceControlId });
      setRequestOpen(false);
      return `제출 요청 완료: '${created.title}' · 담당 ${created.assignee?.display_name}`;
    })} /> : null}
    {!automatedCollection && uploadOpen ? <UploadToControlDialog instanceControlId={instanceControlId} open={uploadOpen} onOpenChange={setUploadOpen} onSubmit={(input) => run(async () => {
      const created = await uploadEvidence({ ...input, instance_control_id: instanceControlId, owner_instance_id: instanceId });
      setUploadOpen(false);
      const others = input.additional_instance_control_ids?.length ?? 0;
      return `업로드 완료: ${created.title} v1. 이 통제${others > 0 ? `와 다른 ${others}개 통제` : ""}에 연결했습니다.${input.reviewer ? ` 확인자: ${input.reviewer.display_name}` : ""}`;
    })} /> : null}
    {!automatedCollection ? <LinkExistingDialog instanceControlId={instanceControlId} open={linkOpen} onOpenChange={setLinkOpen} onSubmit={(asset) => run(async () => {
      await linkEvidence(instanceControlId, asset.id);
      setLinkOpen(false);
      return `연결 완료: ${asset.title}. 파일은 다시 업로드하지 않았고, 이제 ${asset.active_usage_count + 1}개 통제에서 사용합니다.`;
    })} /> : null}
    {!automatedCollection ? <SubmitRequestDialog instanceControlId={instanceControlId} request={submitTarget} onOpenChange={(open) => { if (!open) setSubmitTarget(null); }} onSubmit={(input) => run(async () => {
      if (!submitTarget) return "";
      await submitEvidenceRequest(submitTarget.id, input);
      setSubmitTarget(null);
      return `제출 완료: '${submitTarget.title}'. 확인자 확인 후 요청이 완료됩니다.`;
    })} /> : null}
    {!automatedCollection ? <RejectDialog target={rejectTarget} onOpenChange={(open) => { if (!open) setRejectTarget(null); }} onSubmit={(comment) => run(async () => {
      if (!rejectTarget) return "";
      await reviewEvidenceVersion(rejectTarget.id, { decision: "rejected", comment });
      setRejectTarget(null);
      return `반려 완료: v${rejectTarget.version_no}. 연결된 요청은 반려 상태가 되어 재제출할 수 있습니다.`;
    })} /> : null}
  </div>;
}

type UploadInput = {
  title: string;
  expires_at: string | null;
  coverage_start: string | null;
  coverage_end: string | null;
  classification: Classification;
  reviewer: ActorReference | null;
  additional_instance_control_ids: InstanceControlId[];
  file?: { name: string; size: number; type: string };
  original_url?: string;
};

function UploadToControlDialog({ instanceControlId, open, onOpenChange, onSubmit }: { instanceControlId: InstanceControlId; open: boolean; onOpenChange: (open: boolean) => void; onSubmit: (input: UploadInput) => void }) {
  const { controls, error } = useLinkableControls(open);
  const [title, setTitle] = useState("");
  const [expires, setExpires] = useState("");
  const [periodStart, setPeriodStart] = useState("");
  const [periodEnd, setPeriodEnd] = useState("");
  const [classification, setClassification] = useState<Classification>("internal");
  const [reviewerId, setReviewerId] = useState("default");
  const [otherControls, setOtherControls] = useState<InstanceControlId[]>([]);
  const [sourceValue, setSourceValue] = useState<SourceValue>({ mode: "file", file: null });
  const { actors: reviewers } = useAssignableActors(open);
  const source = sourcePayload(sourceValue);
  return <Dialog open={open} onOpenChange={onOpenChange}>
    <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-2xl">
      <DialogHeader><DialogTitle>새 증적 업로드</DialogTitle><DialogDescription>새 증적과 v1을 만들고 이 통제 항목에 연결합니다. 같은 자료가 다른 통제에도 필요하면 아래에서 함께 선택하세요. 이미 있는 자료라면 &apos;기존 증적 연결&apos;을 사용하세요.</DialogDescription></DialogHeader>
      <div className="grid gap-4 py-1">
        <div className="grid gap-1.5"><Label htmlFor="upload-title">증적명 (필수)</Label><Input id="upload-title" onChange={(event) => setTitle(event.target.value)} value={title} /></div>
        <EvidenceSourceFields value={sourceValue} onChange={setSourceValue} />
        <div className="grid gap-4 sm:grid-cols-2">
          <ClassificationSelect onChange={setClassification} value={classification} />
          <div className="grid gap-1.5"><Label>확인자</Label><Select value={reviewerId} onValueChange={setReviewerId}><SelectTrigger aria-label="확인자" className="w-full"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="default">제출자 본인</SelectItem>{reviewers.map((actor) => <SelectItem key={actor.id} value={actor.id}>{actor.display_name}</SelectItem>)}</SelectContent></Select></div>
          <PeriodFields end={periodEnd} idPrefix="upload" onEnd={setPeriodEnd} onStart={setPeriodStart} start={periodStart} />
          <div className="grid gap-1.5"><Label htmlFor="upload-expires">유효기한 (선택)</Label><Input id="upload-expires" onChange={(event) => setExpires(event.target.value)} type="date" value={expires} /></div>
        </div>
        <ControlPicker controls={controls} error={error} excludeIds={[instanceControlId]} label="함께 연결할 다른 통제 항목 (선택)" onChange={setOtherControls} value={otherControls} />
      </div>
      <DialogFooter><Button onClick={() => onOpenChange(false)} type="button" variant="outline">취소</Button><Button disabled={!title.trim() || !(source.file || source.original_url)} onClick={() => onSubmit({
        title,
        expires_at: expires ? endOfLocalDay(expires) : null,
        coverage_start: periodStart ? startOfLocalDay(periodStart) : null,
        coverage_end: periodEnd ? endOfLocalDay(periodEnd) : null,
        classification,
        reviewer: reviewers.find((actor) => actor.id === reviewerId) ?? null,
        additional_instance_control_ids: otherControls,
        ...source,
      })} type="button"><FileUp aria-hidden="true" /> 업로드</Button></DialogFooter>
    </DialogContent>
  </Dialog>;
}

function EvidencePicker({ instanceControlId, open, selectedId, onSelect, usableOnly }: { instanceControlId: InstanceControlId; open: boolean; selectedId: string; onSelect: (item: EvidenceLibraryItem) => void; usableOnly?: boolean }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<EvidenceLibraryItem[]>([]);
  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    searchLinkableEvidence(usableOnly ? "" : instanceControlId, query).then((items) => { if (!cancelled) setResults(items); });
    return () => { cancelled = true; };
  }, [instanceControlId, open, query, usableOnly]);

  return <div className="grid gap-2">
    <div className="relative"><Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden="true" /><Input aria-label="접근 가능한 증적 검색" className="pl-9" onChange={(event) => setQuery(event.target.value)} placeholder="증적명 검색" value={query} /></div>
    <ul className="max-h-72 divide-y overflow-y-auto rounded-lg border">
      {results.map((item) => {
        const disabled = usableOnly && !item.usable_version;
        return <li key={item.id}>
          <Button aria-pressed={selectedId === item.id} className="h-auto w-full justify-between gap-3 rounded-none px-3 py-2.5 text-left whitespace-normal data-[pressed=true]:bg-accent" data-pressed={selectedId === item.id} disabled={disabled} onClick={() => onSelect(item)} type="button" variant="ghost">
            <span className="min-w-0"><span className="block font-medium">{item.title}</span><span className="block text-xs font-normal text-muted-foreground">{item.owner_instance?.name} · {sourceLabel(item.source_type, item.connector)} · {item.active_usage_count}곳 사용</span></span>
            <span className="shrink-0 text-right text-xs font-normal">{item.usable_version ? <>사용 가능 v{item.usable_version.version_no}<span className="block text-muted-foreground">{validityLabel(item.usable_version.validity_status, item.usable_version.expires_at)}</span></> : <span className="text-destructive">사용 가능 버전 없음</span>}</span>
          </Button>
        </li>;
      })}
      {results.length === 0 ? <li className="px-3 py-6 text-center text-sm text-muted-foreground">연결할 수 있는 증적이 없습니다.</li> : null}
    </ul>
  </div>;
}

function LinkExistingDialog({ instanceControlId, open, onOpenChange, onSubmit }: { instanceControlId: InstanceControlId; open: boolean; onOpenChange: (open: boolean) => void; onSubmit: (item: EvidenceLibraryItem) => void }) {
  const [selected, setSelected] = useState<EvidenceLibraryItem | null>(null);
  return <Dialog open={open} onOpenChange={(next) => { if (!next) setSelected(null); onOpenChange(next); }}>
    <DialogContent className="sm:max-w-xl">
      <DialogHeader><DialogTitle>기존 증적 연결</DialogTitle><DialogDescription>접근 권한이 있는 증적만 표시됩니다. 연결해도 파일은 복사되지 않으며, 증적의 새 버전이 이 통제에도 반영됩니다.</DialogDescription></DialogHeader>
      <EvidencePicker instanceControlId={instanceControlId} onSelect={setSelected} open={open} selectedId={selected?.id ?? ""} />
      <DialogFooter><Button onClick={() => onOpenChange(false)} type="button" variant="outline">취소</Button><Button disabled={!selected} onClick={() => selected && onSubmit(selected)} type="button"><Link2 aria-hidden="true" /> 연결</Button></DialogFooter>
    </DialogContent>
  </Dialog>;
}

function SubmitRequestDialog({ instanceControlId, request, onOpenChange, onSubmit }: { instanceControlId: InstanceControlId; request: EvidenceRequest | null; onOpenChange: (open: boolean) => void; onSubmit: (input: Parameters<typeof submitEvidenceRequest>[1]) => void }) {
  const [mode, setMode] = useState<"new" | "existing">("new");
  const [title, setTitle] = useState("");
  const [expires, setExpires] = useState("");
  const [sourceValue, setSourceValue] = useState<SourceValue>({ mode: "file", file: null });
  const [selected, setSelected] = useState<EvidenceLibraryItem | null>(null);
  const history = request?.submissions ?? [];
  const lastRejection = request?.display_state === "rejected" ? history.at(-1) : undefined;

  return <Dialog open={request !== null} onOpenChange={(open) => { if (!open) { setSelected(null); setMode("new"); } onOpenChange(open); }}>
    <DialogContent className="sm:max-w-xl">
      <DialogHeader><DialogTitle>{lastRejection ? "재제출" : "제출"} · {request?.title}</DialogTitle><DialogDescription>제출하면 증적 버전 생성, 통제 연결, 요청의 제출 기록이 한 번에 처리됩니다.</DialogDescription></DialogHeader>
      {lastRejection ? <p className="rounded-lg border border-destructive/40 bg-destructive/5 px-3 py-2 text-sm text-destructive">{lastRejection.submission_no}회차 반려 사유: {lastRejection.review_comment}<span className="block text-xs text-muted-foreground">새 파일은 {lastRejection.evidence_title}의 새 버전으로 등록되고, 이전 제출은 이력에 남습니다.</span></p> : null}
      <Tabs value={mode} onValueChange={(value) => setMode(value as "new" | "existing")}>
        <TabsList aria-label="제출 자료"><TabsTrigger value="new"><FileUp aria-hidden="true" /> 새 자료</TabsTrigger><TabsTrigger value="existing"><Link2 aria-hidden="true" /> 기존 증적 선택</TabsTrigger></TabsList>
      </Tabs>
      {mode === "new" ? <div className="grid gap-4">
        {!lastRejection ? <div className="grid gap-1.5"><Label htmlFor="submit-title">증적명</Label><Input id="submit-title" onChange={(event) => setTitle(event.target.value)} placeholder={request?.title} value={title} /></div> : null}
        <EvidenceSourceFields value={sourceValue} onChange={setSourceValue} />
        <div className="grid gap-1.5"><Label htmlFor="submit-expires">유효기한 (선택)</Label><Input id="submit-expires" onChange={(event) => setExpires(event.target.value)} type="date" value={expires} /></div>
      </div> : <div className="grid gap-2">
        <p className="text-xs text-muted-foreground">요청 대상·기간에 맞고, 확인 완료된 유효 버전이 있는 증적만 제출할 수 있습니다.</p>
        <EvidencePicker instanceControlId={instanceControlId} onSelect={setSelected} open={request !== null} selectedId={selected?.id ?? ""} usableOnly />
      </div>}
      <DialogFooter><Button onClick={() => onOpenChange(false)} type="button" variant="outline">취소</Button><Button disabled={mode === "existing" && !selected} onClick={() => onSubmit(mode === "existing" ? { mode: "existing", evidence_asset_id: selected!.id } : { mode: "new", title, expires_at: expires ? endOfLocalDay(expires) : null, ...sourcePayload(sourceValue) })} type="button"><Send aria-hidden="true" /> {lastRejection ? "재제출" : "제출"}</Button></DialogFooter>
    </DialogContent>
  </Dialog>;
}
