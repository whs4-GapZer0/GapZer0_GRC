"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "next/navigation";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useLocalWorkflow } from "@/hooks/use-local-workflow";
import { createIssue, exceptionReview, statusLabel, todayInSeoul, transition, type Command, type ControlOption, type Issue } from "@/lib/local-workflow";

const selectClass = "h-10 w-full rounded-md border bg-background px-3 text-sm";
function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className="grid min-w-0 gap-1.5 text-sm font-medium">{label}{children}</label>;
}
function Details({ issue, run, now }: { issue: Issue; run: (command: Command) => void; now: Date }) {
  const [note, setNote] = useState("");
  const [expiresOn, setExpiresOn] = useState("");
  const [approver, setApprover] = useState("");
  const [kind, setKind] = useState<"risk_acceptance" | "compensating_control">("risk_acceptance");
  const [remediation, setRemediation] = useState(issue.remediation);
  const [evidence, setEvidence] = useState(issue.evidence);
  const activeException = issue.exception && issue.exception.status !== "rejected";
  const review = exceptionReview(issue, now);
  return <aside className="min-w-0 space-y-4 rounded-lg border bg-card p-5" aria-label="선택한 과제 상세">
    <h2 className="font-semibold">{issue.controlTitle}</h2>
    <p className="text-sm">{issue.instanceName} · {statusLabel(issue, now)}</p>
    <dl className="grid grid-cols-2 gap-2 text-sm">
      <dt>담당자</dt><dd>{issue.owner}</dd><dt>기한</dt><dd>{issue.dueOn}</dd>
      <dt>출처</dt><dd>{issue.source === "failed" ? "실패 시험" : "Gap"}</dd>
      <dt>출처 근거</dt><dd className="break-words">{issue.sourceReference}</dd>
    </dl>
    <p className="text-sm whitespace-pre-wrap">{issue.rationale}</p>
    <a className="text-sm underline" href={`/control-items/${issue.controlId}`}>통제 상세 보기</a>
    {issue.exception && <div className="space-y-1 rounded border p-3 text-sm">
      <p>{issue.exception.kind === "risk_acceptance" ? "위험수용" : "보상통제"} · {issue.exception.status}</p>
      <p>승인자: {issue.exception.approver} · 만료일: {issue.exception.expiresOn}</p>
      <p className="whitespace-pre-wrap">{issue.exception.rationale}</p>
      {review && <p className="font-semibold text-amber-800">담당자 {issue.owner} / 승인자 {issue.exception.approver}: 재검토 후 재승인하거나 개선을 재개하세요.</p>}
    </div>}
    {issue.state !== "closed" && <>
      <Field label="결정·예외·재시험 근거"><Textarea value={note} onChange={event => setNote(event.target.value)} /></Field>
      {issue.state === "open" && !activeException && <>
        <Field label="조치 내용"><Textarea value={remediation} onChange={event => setRemediation(event.target.value)} /></Field>
        <Field label="조치 근거 (증적 버전 ID 또는 문서 참조)"><Input value={evidence} onChange={event => setEvidence(event.target.value)} /></Field>
        <Button onClick={() => run({ type: "request_retest", remediation, evidence })}>조치 저장 및 재시험 요청</Button>
        <hr />
        <Field label="예외 유형"><select className={selectClass} value={kind} onChange={event => setKind(event.target.value as typeof kind)}><option value="risk_acceptance">위험수용</option><option value="compensating_control">보상통제</option></select></Field>
        <Field label="예외 승인자"><Input value={approver} onChange={event => setApprover(event.target.value)} /></Field>
        <Field label="예외 만료일"><Input type="date" min={todayInSeoul(now)} value={expiresOn} onChange={event => setExpiresOn(event.target.value)} /></Field>
        <Button variant="outline" onClick={() => run({ type: "request_exception", kind, approver, expiresOn, rationale: note })}>예외 요청</Button>
      </>}
      {issue.exception?.status === "requested" && <div className="flex flex-wrap gap-2">
        <Button onClick={() => run({ type: "approve_exception", note })}>승인 (로컬 시뮬레이션)</Button>
        <Button variant="outline" onClick={() => run({ type: "reject_exception", note })}>반려</Button>
      </div>}
      {review && <>
        <Field label="재검토 후 새 만료일"><Input type="date" min={todayInSeoul(now)} value={expiresOn} onChange={event => setExpiresOn(event.target.value)} /></Field>
        <Button onClick={() => run({ type: "renew_exception", note, expiresOn })}>재검토 기록 및 재승인</Button>
      </>}
      {activeException && <Button variant="outline" onClick={() => run({ type: "resume", note })}>예외 종료 및 개선 재개</Button>}
      {issue.state === "retest_pending" && <div className="flex flex-wrap gap-2">
        <Button onClick={() => run({ type: "retest", result: "passed", reference: note })}>재시험 Pass 기록</Button>
        <Button variant="outline" onClick={() => run({ type: "retest", result: "failed", reference: note })}>재시험 Fail 기록</Button>
      </div>}
      {issue.state === "verified" && <Button onClick={() => run({ type: "close" })}>검증 완료 · 종결</Button>}
    </>}
    <h3 className="font-semibold">처리 이력</h3>
    <ol className="space-y-2 text-sm">{issue.history.map((event, index) => <li className="break-words border-l-2 pl-3" key={index}><time className="block text-xs text-muted-foreground">{new Date(event.at).toLocaleString("ko-KR", { timeZone: "Asia/Seoul" })}</time>{event.message}</li>)}</ol>
  </aside>;
}

export function ImprovementExceptionPage({ controls, initialControlId, initialNow }: { controls: ControlOption[]; initialControlId: string; initialNow: string }) {
  const searchParams = useSearchParams();
  const { records, ready, error, save } = useLocalWorkflow();
  const initialControl = controls.find(control => control.controlId === initialControlId) ?? controls.find(control => control.judgment === "failed") ?? controls[0];
  const [controlId, setControlId] = useState(initialControl?.controlId ?? "");
  const [source, setSource] = useState<"failed" | "gap">(initialControl?.judgment === "failed" ? "failed" : "gap");
  const [owner, setOwner] = useState(initialControl?.owner ?? "");
  const [dueOn, setDueOn] = useState("");
  const [rationale, setRationale] = useState("");
  const [reference, setReference] = useState("");
  const [selectedId, setSelectedId] = useState(searchParams.get("issue") ?? "");
  const [filter, setFilter] = useState(searchParams.get("filter") === "open" ? "open" : "all");
  const [instanceFilter, setInstanceFilter] = useState(searchParams.get("instance") ?? "all");
  const [notice, setNotice] = useState("");
  const [failure, setFailure] = useState("");
  const [now, setNow] = useState(new Date(initialNow));
  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 30000);
    return () => window.clearInterval(timer);
  }, []);
  const notifications = records.filter(record => exceptionReview(record, now));
  const visible = records.filter(record => (instanceFilter === "all" || record.instanceId === instanceFilter) &&
    (filter === "all" || (filter === "open" ? record.state !== "closed" : filter === "exceptions" ? !!record.exception && record.exception.status !== "rejected" : filter === "review" ? !!exceptionReview(record, now) : record.state === "closed")));
  const selected = visible.find(record => record.id === selectedId) ?? visible[0];
  const instanceOptions = Array.from(new Map(controls.map(control => [control.instanceId, control.instanceName])).entries());
  function attempt(action: () => void) {
    setFailure(""); setNotice("");
    try { action(); setNotice("이 브라우저에 저장했습니다."); }
    catch (cause) { setFailure(cause instanceof Error ? cause.message : "저장하지 못했습니다."); }
  }
  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    attempt(() => {
      const control = controls.find(item => item.controlId === controlId);
      if (!control) throw new Error("통제를 선택하세요.");
      let id = "";
      save(current => {
        const issue = createIssue(control, { source, owner, dueOn, rationale, sourceReference: reference }, current, new Date());
        id = issue.id;
        return [...current, issue];
      });
      setSelectedId(id); setFilter("all"); setInstanceFilter("all");
      setRationale(""); setReference("");
    });
  }
  function run(command: Command) {
    if (!selected) return;
    attempt(() => save(current => {
      const latest = current.find(record => record.id === selected.id);
      if (!latest) throw new Error("과제가 없습니다. 목록을 다시 확인하세요.");
      if (JSON.stringify(latest) !== JSON.stringify(selected)) throw new Error("다른 탭에서 변경되었습니다. 새로고침 후 다시 시도하세요.");
      return current.map(record => record.id === selected.id ? transition(record, command, new Date()) : record);
    }));
  }
  return <>
    <PageHeader eyebrow="REMEDIATION & EXCEPTIONS" title="개선과제·예외 관리" description="Instance 통제의 Fail/Gap을 개선과제로 등록하고 예외 재검토와 재시험을 관리합니다." />
    <p className="mb-4 rounded border bg-muted p-3 text-sm">로컬 데모 · 과제는 이 브라우저에 저장됩니다. 승인자 권한 검증, 실제 시험 실행, 서버 저장 및 이메일 발송은 연결되지 않았습니다. 날짜 기준은 한국 시간이며 만료일 당일까지 유효합니다.</p>
    {error && <p role="alert" className="mb-4 text-destructive">{error}</p>}
    {failure && <p role="alert" className="mb-4 text-destructive">{failure}</p>}
    {notice && <p role="status" className="mb-4">{notice}</p>}
    <section className="mb-4 rounded-lg border border-amber-300 bg-amber-50 p-4 text-amber-950" aria-label="예외 만료 알림">
      <h2 className="font-semibold">만료·7일 이내 재검토 대상 {notifications.length}건</h2>
      {notifications.length ? <ul className="mt-2 space-y-2">{notifications.map(record => <li key={record.id}>
        <button type="button" className="text-left underline" onClick={() => { setFilter("review"); setInstanceFilter("all"); setSelectedId(record.id); }}>{record.instanceName} · {record.controlTitle} · {record.exception?.expiresOn} · 담당자 {record.owner} / 승인자 {record.exception?.approver}</button>
      </li>)}</ul> : <p className="mt-1 text-sm">재검토 대상 예외가 없습니다.</p>}
    </section>
    <details className="mb-4 rounded-lg border bg-card p-4" open={records.length === 0 || undefined}>
      <summary className="cursor-pointer font-semibold">Fail/Gap에서 개선과제 생성</summary>
      <form onSubmit={create}><fieldset disabled={!ready || !!error} className="mt-4 grid min-w-0 gap-3 md:grid-cols-2">
        <Field label="Instance · Common Control"><select required className={selectClass} value={controlId} onChange={event => {
          setControlId(event.target.value);
          const control = controls.find(item => item.controlId === event.target.value);
          setOwner(control?.owner ?? ""); setSource(control?.judgment === "failed" ? "failed" : "gap");
        }}>{controls.map(control => <option key={control.controlId} value={control.controlId}>{control.instanceName} · {control.controlTitle} ({control.judgment})</option>)}</select></Field>
        <Field label="발견 경로"><select className={selectClass} value={source} onChange={event => setSource(event.target.value as typeof source)}><option value="failed" disabled={controls.find(control => control.controlId === controlId)?.judgment !== "failed"}>실패 시험 (Fail)</option><option value="gap">Gap</option></select></Field>
        <Field label="담당자"><Input required value={owner} onChange={event => setOwner(event.target.value)} /></Field>
        <Field label="개선 기한"><Input required type="date" min={todayInSeoul(now)} value={dueOn} onChange={event => setDueOn(event.target.value)} /></Field>
        <Field label="개선 사유"><Textarea required value={rationale} onChange={event => setRationale(event.target.value)} /></Field>
        <Field label="Gap/실패 시험 근거 (시험 ID·문서 참조)"><Textarea required value={reference} onChange={event => setReference(event.target.value)} /></Field>
        <Button disabled={!ready || !!error || !controls.length} type="submit">개선과제 생성</Button>
      </fieldset></form>
    </details>
    <div className="mb-4 flex flex-wrap gap-3">
      <Field label="Instance 필터"><select className={selectClass} value={instanceFilter} onChange={event => setInstanceFilter(event.target.value)}><option value="all">전체 Instance</option>{instanceOptions.map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select></Field>
      <Field label="과제 상태 필터"><select className={selectClass} value={filter} onChange={event => setFilter(event.target.value)}><option value="all">전체 과제</option><option value="open">미완료</option><option value="exceptions">예외</option><option value="review">재검토 필수</option><option value="closed">종결</option></select></Field>
    </div>
    <section className="grid min-w-0 grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1.3fr)_minmax(20rem,1fr)]">
      <div className="min-w-0 overflow-x-auto rounded-lg border bg-card">
        <table className="w-full text-left text-sm"><thead><tr className="border-b"><th className="p-3">Instance / 통제</th><th className="p-3">담당자 / 기한</th><th className="p-3">상태</th></tr></thead>
          <tbody>{visible.map(record => <tr className={selected?.id === record.id ? "border-b bg-muted" : "border-b"} key={record.id}><td className="p-3"><button type="button" aria-pressed={selected?.id === record.id} className="text-left underline" onClick={() => setSelectedId(record.id)}>{record.controlTitle}</button><p className="mt-1 text-xs">{record.instanceName}</p></td><td className="p-3">{record.owner}<p>{record.dueOn}</p></td><td className="p-3">{statusLabel(record, now)}</td></tr>)}
          {!visible.length && <tr><td colSpan={3} className="p-8 text-center">{ready ? "조건에 맞는 과제가 없습니다." : "로컬 과제를 불러오는 중입니다."}</td></tr>}</tbody>
        </table>
      </div>
      {selected && <Details key={selected.id + ":" + selected.history.length} issue={selected} run={run} now={now} />}
    </section>
  </>;
}
