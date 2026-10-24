"use client";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/badge";
import { FormField as Field } from "@/components/form-field";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useApiList } from "@/hooks/use-api-list";
import { useAssignment } from "@/lib/business-permissions";
import { ReferenceLink } from "@/components/reference-link";
import { AssignmentEditor } from "@/components/assignment-editor";
import type { InstanceControlRegisterRow } from "@/lib/api-types";
import { ApiProblem } from "@/lib/api-problem";
import { CLOSURE_NOTE_MAX, closureErrorNotice, closureRequest, closureViewFor, retestAlreadyPassed } from "@/lib/issue-closure-model";
import { allPages, type ControlIdentity, api, post, postForm, runLiveRetest, transitionIssueStatus, type AutomatedRetestRequest, type ExceptionRecord, type IssueRecord, type RetestComponent, type RetestContext, type RetestRecord, type TimelineEvent, type VerificationAlert } from "@/lib/grc-api";

const statusLabels: Record<string, string> = { open: "등록", in_progress: "진행 중", pending_retest: "재시험 대기", closed: "종결", active: "승인된 예외", expired: "만료" };
type ActionTarget = { alert: VerificationAlert; kind: "issue" | "exception"; existingIssue?: IssueRecord };
function Registration({ target, onSaved, onCancel }: { target: ActionTarget; onSaved: () => void; onCancel: () => void }) {
  const [due, setDue] = useState("");
  const [ownerName, setOwnerName] = useState(target.existingIssue?.owner.display_name ?? "");
  const [ownerError, setOwnerError] = useState("");
  useEffect(() => {
    if (target.existingIssue) return;
    let cancelled = false;
    async function loadOwner() {
      try {
        const identity = await api<ControlIdentity>("/instance-controls/" + encodeURIComponent(target.alert.instance_control_id));
        const rows = await allPages<InstanceControlRegisterRow>("/instances/" + encodeURIComponent(identity.instance_id) + "/instance-controls");
        const row = rows.find(item => item.instance_control_id === target.alert.instance_control_id);
        if (!row) throw new Error("통제 담당자를 찾을 수 없습니다.");
        if (!cancelled) setOwnerName(row.owner.display_name);
      } catch (cause) { if (!cancelled) setOwnerError((cause as Error).message); }
    }
    void loadOwner();
    return () => { cancelled = true; };
  }, [target.alert.instance_control_id, target.existingIssue]);
  const [reason, setReason] = useState("");
  const [compensating, setCompensating] = useState("");
  const [expiry, setExpiry] = useState("");
  const [review, setReview] = useState("");
  const [exceptionType, setExceptionType] = useState("risk_acceptance");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const retry = useRef({ body: "", key: "" });
  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const body = {
        instance_control_id: target.alert.instance_control_id, alert_id: target.alert.id,
        ...(target.existingIssue ? { existing_issue_id: target.existingIssue.id } : {
          // The server resolves the current control owner when saving.
          due_at: new Date(due + "T23:59:59+09:00").toISOString(),
        }),
        ...(target.kind === "exception" ? {
          exception_type: exceptionType, risk_rationale: reason, compensating_controls: compensating,
          expiry_at: new Date(expiry + "T23:59:59+09:00").toISOString(),
          review_at: new Date(review + "T09:00:00+09:00").toISOString(),
        } : {}),
      };
      const fingerprint = JSON.stringify(body);
      if (retry.current.body !== fingerprint) retry.current = { body: fingerprint, key: crypto.randomUUID() };
      await post(target.kind === "issue" ? "/issues" : "/exceptions", body, retry.current.key);
      window.dispatchEvent(new Event("grc-workflow-changed"));
      onSaved();
    } catch (cause) { setError((cause as Error).message); }
    finally { setBusy(false); }
  }
  return <form onSubmit={submit} className="rounded-lg border bg-card p-4">
    <h3 className="mb-3 font-semibold">{target.kind === "issue" ? "개선과제 등록·전환" : "예외 검토 요청"} · {target.alert.title}</h3>
    <p className="mb-3 text-sm">선택한 검증 경고와 통제에 자동으로 연결됩니다. 실패 시험 ID 대신 통제와 시험 요약을 확인하세요.</p>
    <div className="mb-3 rounded-md border bg-muted/30 p-3 text-sm"><p className="font-medium">{target.alert.title}</p><p className="mt-1 text-muted-foreground">{target.alert.finding_summary}</p><Link className="mt-2 inline-block underline" href={`/control-items/${target.alert.instance_control_id}`}>통제 인스턴스 상세</Link></div>
    {error && <p role="alert" className="mb-3 text-destructive">{error}</p>}
    <fieldset disabled={busy} className="grid min-w-0 gap-3 sm:grid-cols-2">
      {!target.existingIssue && <>
        <Field label="개선 기한"><Input required type="date" value={due} onChange={event => setDue(event.target.value)} /></Field>

      </>}
      <Field label="담당자 (자동 지정)"><Input readOnly value={ownerName} placeholder={ownerError ? "담당자 조회 실패" : "담당자 조회 중…"} /></Field>
      {ownerError && <p role="alert" className="text-sm text-destructive">{ownerError} 새로 열어 다시 확인하세요.</p>}
      {target.kind === "exception" && <>
        <Field label="예외 유형"><NativeSelect value={exceptionType} onChange={event => setExceptionType(event.target.value)}><NativeSelectOption value="risk_acceptance">위험수용</NativeSelectOption><NativeSelectOption value="compensating_control">보상통제</NativeSelectOption></NativeSelect></Field>
        <Field label="재검토일"><Input required type="date" value={review} onChange={event => setReview(event.target.value)} /></Field>
        <Field label="예외 만료일"><Input required type="date" value={expiry} onChange={event => setExpiry(event.target.value)} /></Field>
        <Field label="위험수용 사유"><Textarea required maxLength={10000} value={reason} onChange={event => setReason(event.target.value)} /></Field>
        <Field label="보상통제 내용"><Textarea required={exceptionType === "compensating_control"} maxLength={10000} value={compensating} onChange={event => setCompensating(event.target.value)} /></Field>
        <p className="text-sm text-muted-foreground">예외는 승인 대기 상태로 등록됩니다. 재검토일은 현재 이후이며 예외 만료일과 같거나 이전일 수 있습니다. 위험수용에는 보상통제가 필수가 아닙니다.</p>
      </>}
      <div className="flex gap-2"><Button type="submit">{busy ? "저장 중…" : "저장"}</Button><Button variant="outline" type="button" onClick={onCancel}>취소</Button></div>
    </fieldset>
  </form>;
}

const retestOutcomeLabels: Record<RetestRecord["outcome"], string> = {
  passed: "Pass",
  failed: "Fail",
  inconclusive: "판정 불가",
};

function dateTimeLocalValue(date = new Date()) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 16);
}

function RetestEvidenceUploadDialog({ context, open, onOpenChange, onUploaded }: {
  context: RetestContext;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onUploaded: () => Promise<void>;
}) {
  const [title, setTitle] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setBusy(true);
    setError("");
    const form = new FormData();
    form.set("file", file);
    form.set("title", title.trim() || `재시험 증적 · ${context.control.title}`);
    form.set("classification", "internal");
    form.set("instance_control_id", context.control.id);
    form.set("retest_issue_id", context.issue_id);
    try {
      await postForm<{ id: string }>("/evidence-upload", form, crypto.randomUUID());
      await onUploaded();
      setTitle("");
      setFile(null);
      onOpenChange(false);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "증적을 업로드하지 못했습니다.");
    } finally {
      setBusy(false);
    }
  }

  return <Dialog open={open} onOpenChange={onOpenChange}>
    <DialogContent>
      <DialogHeader>
        <DialogTitle>재시험 증적 업로드</DialogTitle>
        <DialogDescription>{context.control.control_key} · {context.control.title}에 자동 연결합니다. 업로드한 파일은 확인 완료 후에 재시험 근거로 선택할 수 있습니다.</DialogDescription>
      </DialogHeader>
      <form onSubmit={submit} className="grid gap-4">
        <div className="grid gap-1.5">
          <Label htmlFor="retest-evidence-title">증적명</Label>
          <Input id="retest-evidence-title" placeholder={`재시험 증적 · ${context.control.title}`} value={title} onChange={event => setTitle(event.target.value)} />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="retest-evidence-file">파일</Label>
          <Input id="retest-evidence-file" required type="file" onChange={event => setFile(event.target.files?.[0] ?? null)} />
        </div>
        {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>취소</Button>
          <Button disabled={busy || !file} type="submit">{busy ? "업로드 중…" : "업로드"}</Button>
        </DialogFooter>
      </form>
    </DialogContent>
  </Dialog>;
}

/**
 * Which retest inputs the card offers on a pending_retest Issue. A control with a live
 * collector is retested by re-running its existing verification; a hand-recorded result
 * remains only for a control without one, or for the manual half of a hybrid control.
 */
export function retestInputsFor(
  context: Pick<RetestContext, "test_template" | "hybrid_progress" | "live_verification"> | null,
  manualFallback = false,
) {
  const mode = context?.test_template?.collection_mode;
  const hybrid = mode === "hybrid_collection" ? context?.hybrid_progress ?? null : null;
  if (context?.live_verification && !manualFallback) {
    return { allowsLiveRetest: !hybrid?.automated_passed, allowsManualResult: mode === "hybrid_collection" && !hybrid?.manual_passed };
  }
  return { allowsLiveRetest: false, allowsManualResult: mode !== "automated_collection" && !hybrid?.manual_passed };
}

/** Why the retest form is not offered. A passing retest already decided the Issue, so another one is refused. */
export function retestNotice(issue: Pick<IssueRecord, "status" | "closure_eligibility">, context: Pick<RetestContext, "permissions"> | null) {
  if (issue.status === "closed") return "종결된 개선과제에는 재시험을 기록할 수 없습니다.";
  if (issue.status === "pending_retest" && retestAlreadyPassed(issue)) {
    if (context && !context.permissions.can_execute) return "통과한 재시험이 있어요. 종결은 개선과제 담당자만 할 수 있습니다.";
    return issue.closure_eligibility.can_close ? "통과한 재시험이 있어요. 종결할 수 있습니다." : "통과한 재시험이 있어요. 종결 조건은 위 종결 안내에서 확인하세요.";
  }
  if (context && !context.permissions.can_execute) return "재시험 이력은 조회할 수 있으며, 실행은 개선과제 담당자만 가능합니다.";
  return "재시험 결과는 재시험 대기 상태에서만 기록할 수 있습니다.";
}

function RetestHistory({ issue, revision, onSaved }: { issue: IssueRecord; revision: number; onSaved: (notice: string) => Promise<void> }) {
  const history = useApiList<RetestRecord>("/issues/" + encodeURIComponent(issue.id) + "/retests", revision);
  const automatedRequests = useApiList<AutomatedRetestRequest>("/issues/" + encodeURIComponent(issue.id) + "/automated-retests", revision);
  const [contextState, setContextState] = useState<{ key: string; data: RetestContext | null; error: string }>({ key: "", data: null, error: "" });
  const [contextRevision, setContextRevision] = useState(0);
  const [outcome, setOutcome] = useState<RetestRecord["outcome"]>("passed");
  const [executedAt, setExecutedAt] = useState(() => dateTimeLocalValue());
  const [conclusion, setConclusion] = useState("");
  const [evidenceVersionIds, setEvidenceVersionIds] = useState<string[]>([]);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [liveBusy, setLiveBusy] = useState(false);
  // The server re-checks the collectors; when none is configured after all, fall back to recording by hand.
  const [manualFallback, setManualFallback] = useState(false);
  const retry = useRef({ body: "", key: "" });
  const liveRetry = useRef("");
  const contextKey = issue.id + ":" + revision + ":" + contextRevision;
  const context = contextState.key === contextKey ? contextState.data : null;
  const contextError = contextState.key === contextKey ? contextState.error : "";
  const contextLoading = contextState.key !== contextKey;
  const testTemplate = context?.test_template ?? null;
  const testDefinitionId = testTemplate?.id ?? "";
  const selectedEvidenceVersionIds = evidenceVersionIds.filter(id => context?.evidence_versions.some(item => item.id === id));
  const isAutomated = testTemplate?.collection_mode === "automated_collection";
  const isHybrid = testTemplate?.collection_mode === "hybrid_collection";
  // A hybrid retest completes only when both halves pass, so each half is offered until it has passed.
  const hybridProgress = isHybrid ? context?.hybrid_progress ?? null : null;
  const { allowsLiveRetest, allowsManualResult } = retestInputsFor(context, manualFallback);
  // An automated (or hybrid automated) half needs a collector to run.
  const liveUnavailable = !allowsLiveRetest && (isAutomated || (isHybrid && !hybridProgress?.automated_passed));

  useEffect(() => {
    let cancelled = false;
    api<RetestContext>("/issues/" + encodeURIComponent(issue.id) + "/retest-context")
      .then(data => { if (!cancelled) setContextState({ key: contextKey, data, error: "" }); })
      .catch(cause => { if (!cancelled) setContextState({ key: contextKey, data: null, error: cause instanceof Error ? cause.message : "재시험 입력 정보를 불러오지 못했습니다." }); });
    return () => { cancelled = true; };
  }, [contextKey, issue.id]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (!testDefinitionId) { setError("이 통제에 활성 시험 템플릿이 없습니다."); return; }
    const executed = new Date(executedAt);
    if (Number.isNaN(executed.valueOf())) { setError("실행 시각을 확인하세요."); return; }
    const body = { test_definition_id: testDefinitionId, outcome, executed_at: executed.toISOString(), conclusion: conclusion.trim(), evidence_version_ids: selectedEvidenceVersionIds };
    const fingerprint = JSON.stringify(body);
    if (retry.current.body !== fingerprint) retry.current = { body: fingerprint, key: crypto.randomUUID() };
    setBusy(true);
    try {
      const saved = await post<RetestRecord | RetestComponent>("/issues/" + encodeURIComponent(issue.id) + "/retests", body, retry.current.key);
      setConclusion(""); setEvidenceVersionIds([]); setExecutedAt(dateTimeLocalValue());
      setContextRevision(value => value + 1);
      await onSaved("component" in saved
        ? "수동 증적 검토 통과를 기록했습니다. 자동 검증도 통과해야 재시험이 완료됩니다."
        : "재시험 결과를 기록했습니다.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "재시험 결과를 기록하지 못했습니다.");
    } finally { setBusy(false); }
  }

  async function rerunVerification() {
    setError("");
    if (!liveRetry.current) liveRetry.current = crypto.randomUUID();
    setLiveBusy(true);
    try {
      const saved = await runLiveRetest(issue.id, liveRetry.current);
      // A finished run must not be replayed by the next click.
      liveRetry.current = "";
      setContextRevision(value => value + 1);
      await onSaved(retestResultNotice(saved));
    } catch (cause) {
      if (cause instanceof ApiProblem) liveRetry.current = "";
      if (cause instanceof ApiProblem && cause.code === "LIVE_PROVIDER_NOT_CONFIGURED") setManualFallback(true);
      setError(cause instanceof Error ? cause.message : "기존 검증을 다시 실행하지 못했습니다.");
    } finally { setLiveBusy(false); }
  }

  return <Card aria-label="재시험 결과">
    <CardHeader className="border-b">
      <CardTitle>재시험</CardTitle>
      <CardDescription>실행 이력을 확인하고, 재시험 대기 과제에서만 새 결과를 기록합니다.</CardDescription>
    </CardHeader>
    <CardContent className="space-y-3">
      {history.error && <p role="alert" className="text-sm text-destructive">{history.error}</p>}
      {contextError && <p role="alert" className="text-sm text-destructive">{contextError}</p>}
      {(history.loading || contextLoading) && <p className="text-sm text-muted-foreground">재시험 정보를 불러오는 중입니다.</p>}
      {!history.loading && !history.error && !history.data.length && <p className="text-sm text-muted-foreground">기록된 재시험 결과가 없습니다.</p>}
      {!!history.data.length && <ol className="space-y-2">{history.data.map(item => <li key={item.id}>
        <Card className="gap-3 py-4"><CardContent className="space-y-2"><div className="flex flex-wrap items-center justify-between gap-2"><StatusBadge status={retestOutcomeLabels[item.outcome]} /><time className="text-sm text-muted-foreground">{new Date(item.executed_at).toLocaleString("ko-KR")}</time></div><p className="whitespace-pre-wrap text-sm">{item.conclusion}</p><p className="text-xs text-muted-foreground">시험 정의 {item.test_definition_id} · 실행자 {item.executed_by} · 증적 {item.evidence_version_ids.length}건</p></CardContent></Card>
      </li>)}</ol>}
      {automatedRequests.error && <p role="alert" className="text-sm text-destructive">{automatedRequests.error}</p>}
      {!!automatedRequests.data.length && <section aria-label="자동 검증 대기" className="space-y-2"><p className="text-sm font-medium">자동 검증 대기</p><ol className="space-y-2">{automatedRequests.data.map(item => <li key={item.id}><Card className="gap-3 py-4"><CardContent className="space-y-2"><div className="flex flex-wrap items-center justify-between gap-2"><Badge variant={item.status === "failed" ? "destructive" : "secondary"}>{item.status === "failed" ? "자동 검증 요청 실패" : item.status === "dispatched" ? "자동 검증 진행 중" : "자동 검증 대기"}</Badge><time className="text-sm text-muted-foreground">{new Date(item.requested_at).toLocaleString("ko-KR")}</time></div><p className="text-sm">{item.test_definition_title}</p><p className="text-xs text-muted-foreground">외부 수집 연동 대기 · 요청자 {item.requested_by}</p></CardContent></Card></li>)}</ol></section>}
      {issue.status === "pending_retest" && !retestAlreadyPassed(issue) && context?.permissions.can_execute ? <form onSubmit={submit} className="grid min-w-0 gap-4 border-t pt-4 sm:grid-cols-2">
        {testTemplate || !allowsLiveRetest ? <div className="grid gap-1.5 sm:col-span-2"><Label>시험 템플릿</Label>{testTemplate ? <div className="rounded-md border bg-muted/30 px-3 py-2 text-sm"><div className="flex flex-wrap items-center gap-2"><p className="font-medium">{testTemplate.title} · rev.{testTemplate.revision_no}</p><Badge variant="outline">{isHybrid ? "수동 증적 + 자동 수집" : isAutomated ? "자동 수집" : "수동 업로드"}</Badge></div><p className="mt-1 text-xs text-muted-foreground">{testTemplate.method} · {testTemplate.pass_criteria}</p></div> : <p className="text-sm text-destructive">이 통제에 활성 시험 템플릿이 없습니다. 템플릿 설정을 먼저 완료하세요.</p>}</div> : null}
        {hybridProgress ? <div className="flex flex-wrap items-center gap-2 text-sm sm:col-span-2"><span className="text-muted-foreground">완료 조건: 두 검증 모두 통과</span><Badge variant={hybridProgress.manual_passed ? "secondary" : "outline"}>수동 증적 검토 {hybridProgress.manual_passed ? "통과" : "대기"}</Badge><Badge variant={hybridProgress.automated_passed ? "secondary" : "outline"}>자동 검증 {hybridProgress.automated_passed ? "통과" : "대기"}</Badge></div> : null}
        {allowsLiveRetest ? <div className="rounded-md border bg-muted/30 p-3 text-sm sm:col-span-2"><p className="font-medium">기존 검증을 다시 실행해 재시험합니다.</p><p className="mt-1 text-muted-foreground">{isHybrid ? "자동 검증 부분을 바로 다시 실행합니다. 수동 증적 검토는 아래에서 따로 기록하세요." : "통제 상세의 실시간 검증을 바로 한 번 더 실행하고, 그 판정을 재시험 결과로 기록합니다."}</p><Button className="mt-3" disabled={liveBusy} onClick={rerunVerification} type="button">{liveBusy ? "검증 실행 중…" : "재시험"}</Button></div> : null}
        {liveUnavailable ? <p className="text-sm text-muted-foreground sm:col-span-2">{isHybrid ? "자동 검증 부분은" : "이 통제는 자동 수집 방식이지만"} 다시 실행할 수집기가 연결되어 있지 않아 실행할 수 없습니다. 수집기를 연결한 뒤 다시 확인하세요.</p> : null}
        {testDefinitionId && allowsManualResult ? <><div className="grid gap-1.5"><Label htmlFor="retest-outcome">결과</Label><Select value={outcome} onValueChange={value => setOutcome(value as RetestRecord["outcome"])}><SelectTrigger id="retest-outcome" className="w-full"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="passed">Pass</SelectItem><SelectItem value="failed">Fail</SelectItem><SelectItem value="inconclusive">판정 불가</SelectItem></SelectContent></Select></div><div className="grid gap-1.5"><Label htmlFor="retest-executed-at">실행 시각</Label><Input id="retest-executed-at" required type="datetime-local" max={dateTimeLocalValue()} value={executedAt} onChange={event => setExecutedAt(event.target.value)} /></div></> : null}
        {allowsManualResult ? <div className="grid gap-2 sm:col-span-2"><div className="flex flex-wrap items-center justify-between gap-2"><Label>재시험 근거 증적</Label><Button type="button" variant="outline" size="sm" onClick={() => setUploadOpen(true)}>증적 업로드</Button></div>{context.evidence_versions.length ? <div className="max-h-44 space-y-2 overflow-y-auto rounded-md border p-3">{context.evidence_versions.map(version => { const id = "retest-evidence-" + version.id; return <div className="flex items-start gap-2" key={version.id}><Checkbox id={id} checked={evidenceVersionIds.includes(version.id)} onCheckedChange={checked => setEvidenceVersionIds(previous => checked ? [...new Set([...previous, version.id])] : previous.filter(item => item !== version.id))} /><div className="grid gap-1"><Label htmlFor={id}>{version.title} · v{version.version_no}</Label><p className="text-xs text-muted-foreground">{version.validity_status === "expiring" ? "7일 이내 만료" : version.validity_status === "no_expiry" ? "유효기한 없음" : "유효"} · {new Date(version.submitted_at).toLocaleDateString("ko-KR")}</p></div></div>; })}</div> : <p className="text-sm text-muted-foreground">확인 완료된 유효 증적이 없습니다. 파일을 업로드한 뒤 확인이 끝나면 여기에서 선택할 수 있습니다.</p>}</div> : null}
        {testDefinitionId && allowsManualResult ? <div className="sm:col-span-2 grid gap-1.5"><Label htmlFor="retest-conclusion">결론</Label><Textarea id="retest-conclusion" required maxLength={10000} value={conclusion} onChange={event => setConclusion(event.target.value)} /></div> : null}
        {error && <p role="alert" className="sm:col-span-2 text-sm text-destructive">{error}</p>}
        {allowsManualResult ? <div className="sm:col-span-2"><Button disabled={busy || !testDefinitionId || !selectedEvidenceVersionIds.length} type="submit">{busy ? "저장 중…" : "재시험 결과 기록"}</Button></div> : null}
      </form> : !contextLoading && <p className="border-t pt-3 text-sm text-muted-foreground">{retestNotice(issue, context)}</p>}
      {context ? <RetestEvidenceUploadDialog context={context} open={uploadOpen} onOpenChange={setUploadOpen} onUploaded={async () => { setContextRevision(value => value + 1); }} /> : null}
    </CardContent>
  </Card>;
}

type IssueTransition = "in_progress" | "pending_retest";

/** The forward transition the assignee may take next; closing is a separate contract. */
export function issueTransitionFor(issue: Pick<IssueRecord, "status" | "workstream" | "permissions">): IssueTransition | null {
  if (!issue.permissions?.can_execute || issue.workstream !== "remediation") return null;
  if (issue.status === "open") return "in_progress";
  if (issue.status === "in_progress") return "pending_retest";
  return null;
}

/** What re-running the control's existing verification decided, shown after a retest request. */
export function retestResultNotice(retest: RetestRecord | RetestComponent | null | undefined) {
  if (!retest) return "재시험을 요청했습니다. 이 통제는 다시 실행할 자동 검증이 없어서, 재시험 대기 상태에서 결과를 직접 기록하세요.";
  if ("component" in retest) return "기존 검증을 다시 실행해 통과했습니다. 수동 증적 검토도 통과해야 재시험이 끝납니다.";
  if (retest.outcome === "passed") return "기존 검증을 다시 실행해 통과했습니다. 이제 개선과제를 종결할 수 있습니다.";
  return `기존 검증을 다시 실행한 결과 ${retest.outcome === "failed" ? "실패" : "판정 불가"}입니다. 개선과제가 조치 진행 상태로 돌아갔습니다.`;
}

export function IssueTransitionActions({ issue, onTransitioned }: { issue: IssueRecord; onTransitioned: (notice: string) => Promise<void> }) {
  const transition = issueTransitionFor(issue);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const retry = useRef({ body: "", key: "" });
  if (!transition) return null;
  const target = transition;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    const body = { to_status: target };
    const fingerprint = JSON.stringify({ issue: issue.id, ...body });
    if (retry.current.body !== fingerprint) retry.current = { body: fingerprint, key: crypto.randomUUID() };
    setBusy(true);
    try {
      const result = await transitionIssueStatus(issue.id, body, retry.current.key);
      // A completed transition must not be replayed by a later request with the same body.
      retry.current = { body: "", key: "" };
      await onTransitioned(target === "in_progress" ? "개선 조치를 시작했습니다." : retestResultNotice(result.retest));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "개선과제 상태를 전환하지 못했습니다.");
    } finally { setBusy(false); }
  }

  return <form aria-label="개선과제 상태 전환" onSubmit={submit} className="grid min-w-0 gap-2 rounded-md border p-3">
    <fieldset disabled={busy} className="flex min-w-0 flex-wrap items-end gap-3">
      <Button type="submit">{busy ? (target === "in_progress" ? "처리 중…" : "검증 실행 중…") : target === "in_progress" ? "조치 시작" : "재시험 요청"}</Button>
    </fieldset>
    {target === "pending_retest" ? <p className="text-xs text-muted-foreground">누르면 이 통제의 기존 검증을 바로 한 번 더 실행하고, 그 판정을 재시험 결과로 기록합니다. 통과하면 종결할 수 있고, 실패하거나 판정할 수 없으면 조치 진행으로 돌아갑니다. 자동 검증이 없는 통제는 재시험 대기로 넘어가며 결과를 직접 기록합니다.</p> : null}
    {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
  </form>;
}

/** The irreversible last step before closing, shown inline instead of a browser dialog. */
export function IssueCloseConfirm({ issueId, note, onNoteChange, onCancel, busy }: { issueId: string; note: string; onNoteChange: (note: string) => void; onCancel: () => void; busy: boolean }) {
  return <fieldset disabled={busy} className="grid min-w-0 gap-3">
    <p role="note" className="rounded-md border border-judgment-pending-border bg-judgment-pending-background p-3 text-sm text-judgment-pending-foreground">종결하면 되돌릴 수 없고, 다시 열 수 없습니다. 후속 조치가 필요하면 새 개선과제를 만드세요.</p>
    <div className="grid gap-1.5">
      <Label htmlFor={"issue-close-note-" + issueId}>종결 메모 (선택)</Label>
      <Textarea id={"issue-close-note-" + issueId} maxLength={CLOSURE_NOTE_MAX} value={note} onChange={event => onNoteChange(event.target.value)} />
      <p className="text-xs text-muted-foreground">{note.length} / {CLOSURE_NOTE_MAX}자</p>
    </div>
    <div className="flex flex-wrap gap-2">
      <Button type="submit" variant="destructive">{busy ? "처리 중…" : "종결 확정"}</Button>
      <Button type="button" variant="outline" onClick={onCancel}>취소</Button>
    </div>
  </fieldset>;
}

/** Closing, for the assignee once closure_eligibility allows it; otherwise why it cannot close yet. */
export function IssueCloseAction({ issue, onTransitioned, onRefresh }: { issue: IssueRecord; onTransitioned: (notice: string) => Promise<void>; onRefresh: () => Promise<void> }) {
  const view = closureViewFor(issue);
  const [confirming, setConfirming] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const retry = useRef({ body: "", key: "" });

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    const request = closureRequest(issue, note);
    const fingerprint = JSON.stringify({ issue: issue.id, ...request.body, ...request.headers });
    if (retry.current.body !== fingerprint) retry.current = { body: fingerprint, key: crypto.randomUUID() };
    setBusy(true);
    try {
      await post<IssueRecord>(request.path, request.body, retry.current.key, request.headers);
      // A completed closure must not be replayed by a later request with the same body.
      retry.current = { body: "", key: "" };
      setConfirming(false); setNote("");
      await onTransitioned("개선과제를 종결했습니다.");
    } catch (cause) {
      const notice = closureErrorNotice(cause);
      setError(notice.message);
      if (notice.refresh) { setConfirming(false); await onRefresh(); }
    } finally { setBusy(false); }
  }

  const alert = error ? <p role="alert" className="text-sm text-destructive">{error}</p> : null;
  if (view.kind === "none") return alert;
  if (view.kind === "closed") return <section aria-label="개선과제 종결" className="grid gap-1 rounded-md border bg-muted/30 p-3 text-sm">
    <p className="font-medium">종결된 개선과제</p>
    <p className="text-muted-foreground">종결 시각 {view.closedAt ? <time dateTime={view.closedAt}>{new Date(view.closedAt).toLocaleString("ko-KR")}</time> : "기록 없음"} · 다시 열 수 없습니다.</p>
    {alert}
  </section>;
  if (view.kind === "blocked") return <section aria-label="개선과제 종결" className="grid gap-1 rounded-md border p-3 text-sm">
    <p className="font-medium">아직 종결할 수 없어요</p>
    <ul className="list-disc pl-5 text-muted-foreground">{view.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>
    {alert}
  </section>;
  return <form aria-label="개선과제 종결" onSubmit={submit} className="grid min-w-0 gap-2 rounded-md border p-3">
    {confirming
      ? <IssueCloseConfirm issueId={issue.id} note={note} onNoteChange={setNote} onCancel={() => { setConfirming(false); setError(""); }} busy={busy} />
      : <div className="flex flex-wrap items-center gap-3"><p className="text-sm">통과한 재시험이 있어 종결할 수 있습니다.</p><Button type="button" onClick={() => setConfirming(true)}>종결</Button></div>}
    {alert}
  </form>;
}

export function ControlIssuesPanel({ controlId }: { controlId?: string }) {
  const assignment = useAssignment(controlId ? "/instance-controls/" + encodeURIComponent(controlId) : null);
  const [revision, setRevision] = useState(0);
  const [tab, setTab] = useState("issues");
  const [target, setTarget] = useState<ActionTarget | null>(null);
  const [selected, setSelected] = useState<IssueRecord | null>(null);
  const detailRef = useRef<HTMLElement>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const suffix = controlId ? "?instance_control_id=" + encodeURIComponent(controlId) : "";
  const issues = useApiList<IssueRecord>("/issues" + suffix, revision);
  const exceptions = useApiList<ExceptionRecord>("/exceptions" + suffix, revision);
  const alerts = useApiList<VerificationAlert>(controlId ? "/instance-controls/" + encodeURIComponent(controlId) + "/verification-alerts" : null, revision);
  useEffect(() => {
    const timer = window.setInterval(() => setRevision(value => value + 1), 30000);
    return () => window.clearInterval(timer);
  }, []);
  async function selectIssue(id: string, reveal = false) {
    setError("");
    try { setSelected(await api<IssueRecord>("/issues/" + encodeURIComponent(id))); }
    catch (cause) { setError((cause as Error).message); return; }
    // The detail opens under the list; on a phone that is off screen, so bring it into view when picked from the list.
    if (reveal) window.setTimeout(() => detailRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }), 50);
  }
  async function convert(issue: IssueRecord, kind: "issue" | "exception") {
    setError("");
    try {
      const latest = await api<IssueRecord>("/issues/" + issue.id);
      if (!latest.alert_id) throw new Error("연결된 검증 경고가 없어 전환할 수 없습니다.");
      setTarget({ kind, existingIssue: latest, alert: {
        id: latest.alert_id, instance_control_id: latest.instance_control_id, title: latest.title,
        finding_summary: latest.description, source_reference: latest.alert_id, detected_at: latest.created_at,
        resolution_state: "resolved", resolution_id: latest.id,
      } });
    } catch (cause) { setError((cause as Error).message); }
  }
  async function refreshSelected(id: string, message: string) {
    setNotice(message);
    window.dispatchEvent(new Event("grc-workflow-changed"));
    setRevision(value => value + 1);
    await selectIssue(id);
  }
  // Closed counterparts remain in immutable history, but must not be offered
  // as current exceptions after a workstream conversion.
  const visibleExceptions = exceptions.data.filter(item => item.status !== "closed");
  const notifications = visibleExceptions.filter(item => item.expiry_state !== "active");
  const anyError = error || issues.error || exceptions.error || alerts.error;
  return <div className="space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="font-semibold">개선과제·예외</h2><Button variant="outline" onClick={() => setRevision(value => value + 1)}>새로고침</Button></div>
    {anyError && <p role="alert" className="rounded border p-3 text-destructive">{anyError}</p>}
    {notice && <p role="status" className="rounded border p-3">{notice}</p>}
    {notifications.length > 0 && <section className="rounded border border-judgment-pending-border bg-judgment-pending-background p-4 text-judgment-pending-foreground"><h3 className="font-semibold">예외 만료·재검토 대상 {notifications.length}건</h3><ul>{notifications.map(item => <li key={item.id}><Button variant="link" className="h-auto min-h-6 justify-start p-0 text-left whitespace-normal text-foreground underline" onClick={() => { setTab("exceptions"); if (item.issue_id) selectIssue(item.issue_id); }}>{item.instance_control.instance_name} · {item.instance_control.name} · {item.expiry_state === "expired" ? "만료" : "7일 이내 만료"} · {(item.expiry_at?.slice(0, 10) ?? "미지정")}</Button></li>)}</ul></section>}
    {controlId && <section className="rounded-lg border bg-card p-4"><h3 className="font-semibold">검증 경고</h3>
      {alerts.loading ? <p>경고를 불러오는 중입니다.</p> : !alerts.data.length ? <p className="mt-2 text-sm">등록된 검증 경고가 없습니다.</p> : <ul className="mt-3 space-y-3">{alerts.data.map(alert => <li className="rounded border p-3" key={alert.id}>
        <strong>{alert.title}</strong>
        <p className="my-2 text-sm">{alert.finding_summary}</p>
        <p className="text-xs text-muted-foreground">출처: <ReferenceLink reference={alert.source_reference} source="검증 결과" /></p>
        {alert.resolution_state === "open" && assignment.data?.permissions.can_execute ? <div className="mt-3 flex gap-2">
          <Button onClick={() => setTarget({ alert, kind: "issue" })}>개선과제 등록</Button>
          <Button variant="outline" onClick={() => setTarget({ alert, kind: "exception" })}>예외 처리</Button>
        </div> : <Button variant="link" onClick={() => alert.resolution_id && selectIssue(alert.resolution_id, true)}>등록된 과제 보기</Button>}
      </li>)}</ul>}
    </section>}
    {target && <Registration key={target.alert.id + target.kind + (target.existingIssue?.id ?? "")} target={target} onCancel={() => setTarget(null)} onSaved={() => { setTarget(null); setSelected(null); setNotice("DB에 저장했습니다."); setRevision(value => value + 1); }} />}
    <div className="flex gap-2"><Button variant={tab === "issues" ? "default" : "outline"} onClick={() => setTab("issues")}>개선과제 목록</Button><Button variant={tab === "exceptions" ? "default" : "outline"} onClick={() => setTab("exceptions")}>예외 목록</Button></div>
    <div className="min-w-0 overflow-hidden rounded-lg border bg-card">{tab === "exceptions" && <p className="border-b bg-muted/30 p-3 text-sm text-muted-foreground">승인된 예외는 해당 통제를 예외 처리로 표시하며 이행률 산정에서 제외됩니다. 만료 후에는 다시 검증 경고로 재검토·재생성 대상이 됩니다.</p>}<Table stack="cards" className="table-auto min-w-[36rem] w-full text-left text-sm"><TableHeader><TableRow className="border-b"><TableHead className="p-3">과제 / 통제</TableHead><TableHead className="p-3">{tab === "issues" ? "담당자 · 기한" : "재검토 · 만료"}</TableHead><TableHead className="p-3">상태</TableHead></TableRow></TableHeader><TableBody>
      {tab === "issues" ? issues.data.map(issue => <TableRow className="border-b" key={issue.id}><TableCell className="p-3"><Button variant="link" className="h-auto min-h-6 justify-start p-0 text-left whitespace-normal text-foreground underline" onClick={() => selectIssue(issue.id, true)}>{issue.title}</Button><p className="mt-1 text-xs">{issue.instance_control.common_control.control_key} · {issue.instance_control.common_control.title}</p><p className="text-xs text-muted-foreground">{issue.instance_control.instance_name}</p></TableCell><TableCell className="p-3" data-label="담당자 · 기한">{issue.owner.display_name}<p>{(issue.due_at?.slice(0, 10) ?? "미지정")}</p></TableCell><TableCell className="p-3" data-label="상태"><StatusBadge status={statusLabels[issue.status] ?? issue.status} /><p className="mt-1 text-xs text-muted-foreground">{issue.workstream === "exception_review" ? "예외 검토" : "개선"}</p></TableCell></TableRow>) : visibleExceptions.map(item => <TableRow className="border-b" key={item.id}><TableCell className="p-3"><Button variant="link" className="h-auto min-h-6 justify-start p-0 text-left whitespace-normal text-foreground underline" disabled={!item.issue_id} onClick={() => item.issue_id && selectIssue(item.issue_id, true)}>{item.instance_control.name}</Button><p className="text-xs">{item.instance_control.instance_name}</p><p>{item.exception_type === "risk_acceptance" ? "위험수용" : "보상통제"}</p></TableCell><TableCell className="p-3" data-label="재검토 · 만료">재검토 {(item.review_at?.slice(0, 10) ?? "미지정")}<p>만료 {(item.expiry_at?.slice(0, 10) ?? "미지정")}</p></TableCell><TableCell className="p-3" data-label="상태"><StatusBadge status={item.status === "active" ? "예외 적용 (이행률 제외)" : item.status === "open" ? "승인 대기" : statusLabels[item.status] ?? item.status} /></TableCell></TableRow>)}
      {(tab === "issues" ? !issues.data.length : !visibleExceptions.length) && <TableRow><TableCell className="p-8 text-center" colSpan={3}>{issues.loading || exceptions.loading ? "조회 중입니다." : "등록된 항목이 없습니다."}</TableCell></TableRow>}
    </TableBody></Table></div>
    {selected && <section aria-label="개선과제 상세" className="scroll-mt-20 space-y-3 rounded-lg border bg-card p-4" ref={detailRef}><h3 className="font-semibold">{selected.title}</h3><p>{selected.description}</p><div className="rounded-md border bg-muted/30 p-3 text-sm"><p className="font-medium">개선 대상 통제: {selected.instance_control.common_control.control_key} · {selected.instance_control.common_control.title}</p><p className="mt-1 text-muted-foreground">조직 범위: {selected.instance_control.instance_name}</p></div><p className="text-sm">{selected.owner.display_name} · {(selected.due_at?.slice(0, 10) ?? "미지정")}</p><div className="flex flex-wrap items-center gap-2 text-sm"><span className="text-muted-foreground">상태</span><StatusBadge status={statusLabels[selected.status] ?? selected.status} /></div><Link className="block underline" href={"/control-items/" + selected.instance_control_id}>통제 인스턴스 상세</Link>
      {selected.status === "open" && selected.alert_id && selected.permissions?.can_execute && <Button variant="outline" onClick={() => convert(selected, selected.workstream === "remediation" ? "exception" : "issue")}>{selected.workstream === "remediation" ? "예외로 전환" : "개선과제로 전환"}</Button>}
      <IssueTransitionActions key={selected.id} issue={selected} onTransitioned={message => refreshSelected(selected.id, message)} />
      <IssueCloseAction key={"close-" + selected.id} issue={selected} onTransitioned={message => refreshSelected(selected.id, message)} onRefresh={async () => { setRevision(value => value + 1); await selectIssue(selected.id); }} />
      <AssignmentEditor path={"/issues/" + selected.id} onChanged={() => { void selectIssue(selected.id); setRevision(value => value + 1); }} />
      <RetestHistory key={"retest-" + selected.id} issue={selected} revision={revision} onSaved={message => refreshSelected(selected.id, message)} />
      <p className="text-xs text-muted-foreground">예외 승인 전환은 별도 API 계약 후 제공합니다.</p>
    </section>}
  </div>;
}

export function ControlHistoryPanel({ controlId }: { controlId: string }) {
  const [revision, setRevision] = useState(0);
  const { data, error, loading } = useApiList<TimelineEvent>("/instance-controls/" + encodeURIComponent(controlId) + "/timeline", revision);
  useEffect(() => {
    const refresh = () => setRevision(value => value + 1);
    window.addEventListener("grc-workflow-changed", refresh);
    return () => window.removeEventListener("grc-workflow-changed", refresh);
  }, []);
  return <section className="rounded-lg border bg-card p-4"><div className="mb-4 flex justify-between"><h2 className="font-semibold">운영 변경 이력 · {data.length}건</h2><Button variant="outline" onClick={() => setRevision(value => value + 1)}>이력 새로고침</Button></div>
    {error && <p role="alert">{error}</p>}{loading && <p>이력을 불러오는 중입니다.</p>}
    {!loading && !error && !data.length && <p>등록된 이력이 없습니다.</p>}
    <ol className="space-y-4">{data.map(item => <li className="border-l-2 pl-4" key={item.id}><div className="flex flex-wrap items-center gap-2"><Badge variant="outline">{item.source === "business" ? "업무 감사" : "통제 이력"}</Badge><p className="font-medium">{item.summary}</p></div><p className="mt-1 text-xs text-muted-foreground">{new Date(item.occurred_at).toLocaleString("ko-KR")} · {item.actor?.display_name ?? "시스템"}</p>{item.transition && <p className="mt-1 text-sm">{item.transition.from} → {item.transition.to}</p>}<p className="mt-1 text-xs text-muted-foreground">{item.subject_name ?? ""}</p>{item.href && <a className="mt-2 inline-block text-sm text-primary underline" href={item.href}>관련 업무 보기</a>}</li>)}</ol>
  </section>;
}
