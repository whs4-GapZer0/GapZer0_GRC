"use client";
import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useApiList } from "@/hooks/use-api-list";
import { api, post, type ExceptionRecord, type IssueRecord, type TimelineEvent, type VerificationAlert } from "@/lib/grc-api";

const statusLabels: Record<string, string> = { open: "등록", in_progress: "진행 중", pending_retest: "재시험 대기", closed: "종결", active: "승인된 예외", expired: "만료" };
type ActionTarget = { alert: VerificationAlert; kind: "issue" | "exception"; existingIssue?: IssueRecord };
function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className="grid min-w-0 gap-1.5 text-sm">{label}{children}</label>;
}
function Registration({ target, onSaved, onCancel }: { target: ActionTarget; onSaved: () => void; onCancel: () => void }) {
  const [due, setDue] = useState("");
  const [owner, setOwner] = useState("");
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
          ...(owner ? { owner_id: owner } : {}),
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
    <p className="mb-3 text-sm">선택한 경고와 통제에 자동으로 연결됩니다. 출처: {target.alert.source_reference}</p>
    {error && <p role="alert" className="mb-3 text-destructive">{error}</p>}
    <fieldset disabled={busy} className="grid min-w-0 gap-3 sm:grid-cols-2">
      {!target.existingIssue && <>
        <Field label="개선 기한"><Input required type="date" value={due} onChange={event => setDue(event.target.value)} /></Field>
        <Field label="담당자 ID (비우면 통제 담당자)"><Input pattern="[0-9]{12}" value={owner} onChange={event => setOwner(event.target.value)} /></Field>
      </>}
      {target.kind === "exception" && <>
        <Field label="예외 유형"><select className="h-10 rounded border bg-background px-3" value={exceptionType} onChange={event => setExceptionType(event.target.value)}><option value="risk_acceptance">위험수용</option><option value="compensating_control">보상통제</option></select></Field>
        <Field label="예외 만료일"><Input required type="date" value={expiry} onChange={event => setExpiry(event.target.value)} /></Field>
        <Field label="재검토일"><Input required type="date" value={review} onChange={event => setReview(event.target.value)} /></Field>
        <Field label="위험수용 사유"><Textarea required maxLength={10000} value={reason} onChange={event => setReason(event.target.value)} /></Field>
        <Field label="보상통제 내용"><Textarea required maxLength={10000} value={compensating} onChange={event => setCompensating(event.target.value)} /></Field>
        <p className="text-sm text-muted-foreground">예외는 승인 대기 상태로 등록됩니다. 재검토일은 현재 이후, 만료일 이전이어야 합니다.</p>
      </>}
      <div className="flex gap-2"><Button type="submit">{busy ? "저장 중…" : "저장"}</Button><Button variant="outline" type="button" onClick={onCancel}>취소</Button></div>
    </fieldset>
  </form>;
}

export function ControlIssuesPanel({ controlId }: { controlId?: string }) {
  const [revision, setRevision] = useState(0);
  const [tab, setTab] = useState("issues");
  const [target, setTarget] = useState<ActionTarget | null>(null);
  const [selected, setSelected] = useState<IssueRecord | null>(null);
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
  async function selectIssue(id: string) {
    setError("");
    try { setSelected(await api<IssueRecord>("/issues/" + encodeURIComponent(id))); }
    catch (cause) { setError((cause as Error).message); }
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
  const notifications = exceptions.data.filter(item => item.status !== "closed" && item.expiry_state !== "active");
  const anyError = error || issues.error || exceptions.error || alerts.error;
  return <div className="space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="font-semibold">개선과제·예외</h2><Button variant="outline" onClick={() => setRevision(value => value + 1)}>새로고침</Button></div>
    {anyError && <p role="alert" className="rounded border p-3 text-destructive">{anyError}</p>}
    {notice && <p role="status" className="rounded border p-3">{notice}</p>}
    {notifications.length > 0 && <section className="rounded border border-amber-300 bg-amber-50 p-4 text-amber-950"><h3 className="font-semibold">예외 만료·재검토 대상 {notifications.length}건</h3><ul>{notifications.map(item => <li key={item.id}><button className="text-left underline" onClick={() => { setTab("exceptions"); if (item.issue_id) selectIssue(item.issue_id); }}>{item.instance_control.instance_name} · {item.instance_control.name} · {item.expiry_state === "expired" ? "만료" : "7일 이내 만료"} · {(item.expiry_at?.slice(0, 10) ?? "미지정")}</button></li>)}</ul></section>}
    {controlId && <section className="rounded-lg border bg-card p-4"><h3 className="font-semibold">검증 경고</h3>
      {alerts.loading ? <p>경고를 불러오는 중입니다.</p> : !alerts.data.length ? <p className="mt-2 text-sm">등록된 검증 경고가 없습니다.</p> : <ul className="mt-3 space-y-3">{alerts.data.map(alert => <li className="rounded border p-3" key={alert.id}><strong>{alert.title}</strong><p className="my-2 text-sm">{alert.finding_summary}</p><p className="text-xs">{alert.source_reference}</p>{alert.resolution_state === "open" ? <div className="mt-3 flex gap-2"><Button onClick={() => setTarget({ alert, kind: "issue" })}>개선과제 등록</Button><Button variant="outline" onClick={() => setTarget({ alert, kind: "exception" })}>예외 처리</Button></div> : <Button variant="link" onClick={() => alert.resolution_id && selectIssue(alert.resolution_id)}>등록된 과제 보기</Button>}</li>)}</ul>}
    </section>}
    {target && <Registration key={target.alert.id + target.kind + (target.existingIssue?.id ?? "")} target={target} onCancel={() => setTarget(null)} onSaved={() => { setTarget(null); setSelected(null); setNotice("DB에 저장했습니다."); setRevision(value => value + 1); }} />}
    <div className="flex gap-2"><Button variant={tab === "issues" ? "default" : "outline"} onClick={() => setTab("issues")}>개선과제 목록</Button><Button variant={tab === "exceptions" ? "default" : "outline"} onClick={() => setTab("exceptions")}>예외 목록</Button></div>
    <div className="overflow-x-auto rounded-lg border bg-card"><table className="w-full text-left text-sm"><thead><tr className="border-b"><th className="p-3">과제 / 통제</th><th className="p-3">{tab === "issues" ? "담당자 · 기한" : "만료 · 재검토"}</th><th className="p-3">상태</th></tr></thead><tbody>
      {tab === "issues" ? issues.data.map(issue => <tr className="border-b" key={issue.id}><td className="p-3"><button className="text-left underline" onClick={() => selectIssue(issue.id)}>{issue.title}</button><p className="text-xs">{issue.instance_control.instance_name}</p></td><td className="p-3">{issue.owner.display_name}<p>{(issue.due_at?.slice(0, 10) ?? "미지정")}</p></td><td className="p-3">{statusLabels[issue.status] ?? issue.status} · {issue.workstream === "exception_review" ? "예외 검토" : "개선"}</td></tr>) : exceptions.data.map(item => <tr className="border-b" key={item.id}><td className="p-3"><button className="text-left underline" onClick={() => item.issue_id && selectIssue(item.issue_id)}>{item.instance_control.name}</button><p className="text-xs">{item.instance_control.instance_name}</p><p>{item.exception_type === "risk_acceptance" ? "위험수용" : "보상통제"}</p></td><td className="p-3">{(item.expiry_at?.slice(0, 10) ?? "미지정")}<p>재검토 {(item.review_at?.slice(0, 10) ?? "미지정")}</p></td><td className="p-3">{item.status === "open" ? "승인 대기" : statusLabels[item.status] ?? item.status}</td></tr>)}
      {(tab === "issues" ? !issues.data.length : !exceptions.data.length) && <tr><td className="p-8 text-center" colSpan={3}>{issues.loading || exceptions.loading ? "조회 중입니다." : "등록된 항목이 없습니다."}</td></tr>}
    </tbody></table></div>
    {selected && <section aria-label="개선과제 상세" className="space-y-3 rounded-lg border bg-card p-4"><h3 className="font-semibold">{selected.title}</h3><p>{selected.description}</p><p className="text-sm">{selected.owner.display_name} · {(selected.due_at?.slice(0, 10) ?? "미지정")}</p><p className="text-sm">종결 가능 여부: {selected.closure_eligibility.can_close ? "가능" : "검증 필요"}</p><Link className="block underline" href={"/control-items/" + selected.instance_control_id}>통제 인스턴스 상세</Link>
      {selected.status === "open" && selected.alert_id && <Button variant="outline" onClick={() => convert(selected, selected.workstream === "remediation" ? "exception" : "issue")}>{selected.workstream === "remediation" ? "예외로 전환" : "개선과제로 전환"}</Button>}
      <p className="text-xs text-muted-foreground">재시험·종결 및 예외 승인 기능은 담당 API 연결 후 제공됩니다.</p>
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
    <ol className="space-y-4">{data.map(item => <li className="border-l-2 pl-4" key={item.id}><p className="font-medium">{item.summary}</p><p className="mt-1 text-xs text-muted-foreground">{new Date(item.occurred_at).toLocaleString("ko-KR")} · {item.actor?.display_name ?? "시스템"}</p><p className="text-xs">{item.subject_type} · {item.subject_id}</p></li>)}</ol>
  </section>;
}
