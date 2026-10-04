"use client";
/* eslint-disable @next/next/no-html-link-for-pages -- Use native document navigation for Instance names so links work independently of the client router. */
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, post } from "@/lib/grc-api";
import type { Instance, InstanceControlSummary, InstanceType } from "@/lib/api-types";
import { compliancePercent, instanceTypeLabels, supportedInstanceTypes } from "@/lib/instance-display";
import { useApiList } from "@/hooks/use-api-list";

export function InstanceListPage() {
  const router = useRouter();
  const [revision, setRevision] = useState(0);
  // The API marks this directory response private and short-lived.  A local
  // mutation explicitly bypasses that cache so newly created scopes appear.
  const { data: instances, error: loadError, loading } = useApiList<Instance>(
    "/instances?include=instance_summary", revision, revision ? "reload" : "default",
  );
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");
  const [expanded, setExpanded] = useState<string | null>(null);
  const [summaries, setSummaries] = useState<Record<string, InstanceControlSummary>>({});
  const [name, setName] = useState("");
  const [type, setType] = useState<InstanceType>("service");
  const [busy, setBusy] = useState(false);
  const [nonce, setNonce] = useState("");
  const [notice, setNotice] = useState("");
  const filtered = instances.filter(instance => (!kind || instance.type === kind) && instance.name.toLowerCase().includes(query.trim().toLowerCase()));
  async function expand(id: string) {
    if (expanded === id) { setExpanded(null); return; }
    setExpanded(id); setError("");
    if (!summaries[id]) {
      try { const summary = await api<InstanceControlSummary>("/instances/" + id + "/control-summary"); setSummaries(current => ({ ...current, [id]: summary })); }
      catch (cause) { setError((cause as Error).message); setExpanded(null); }
    }
  }
  async function create(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    const key = nonce || crypto.randomUUID(); setNonce(key);
    try {
      // The server records the signed-in caller as the owner.
      const created = await post<Instance>("/instances", { name, type }, key);
      setName(""); setNonce(""); setNotice(created.name + " 생성 완료"); setRevision(value => value + 1);
    } catch (cause) { setError((cause as Error).message); }
    finally { setBusy(false); }
  }
  return <>
    <PageHeader eyebrow="INSTANCE DIRECTORY" title="Instance 목록" description="조직 범위별 통제와 최신 시험 결과를 조회합니다." />
    {(error || loadError) && <div role="alert" className="mb-4 rounded border p-3 text-destructive">{error || loadError}<Button variant="outline" className="ml-3" onClick={() => setRevision(value => value + 1)}>다시 조회</Button></div>}
    {notice && <p role="status" className="mb-4">{notice}</p>}
    <details className="mb-4 rounded-lg border bg-card p-4"><summary className="cursor-pointer font-semibold">새 Instance 생성</summary>
      <form onSubmit={create} className="mt-4"><fieldset disabled={busy} className="grid min-w-0 gap-3 sm:grid-cols-2">
        <label>Instance 이름<Input required maxLength={200} value={name} onChange={event => { setName(event.target.value); setNonce(""); }} /></label>
        <label>유형<select className="h-10 w-full rounded border bg-background px-3" value={type} onChange={event => { setType(event.target.value as InstanceType); setNonce(""); }}>{supportedInstanceTypes.map(key => <option key={key} value={key}>{instanceTypeLabels[key]}</option>)}</select></label>
        <p className="text-sm text-muted-foreground">담당자는 로그인한 사용자로 지정됩니다. published 상태의 Common Control마다 Instance Control을 함께 생성합니다.</p>
        <Button type="submit">{busy ? "생성 중…" : "Instance 생성"}</Button>
      </fieldset></form>
    </details>
    <div className="mb-4"><Input aria-label="Instance 검색" placeholder="Instance 이름 검색" value={query} onChange={event => setQuery(event.target.value)} /></div>
    <section className="overflow-x-auto rounded-lg border bg-card"><table className="w-full text-left text-sm">
      <thead><tr className="border-b"><th className="p-4">Instance</th><th className="p-4"><label className="sr-only" htmlFor="instance-type">유형 필터</label><select id="instance-type" className="rounded border bg-background p-2" value={kind} onChange={event => setKind(event.target.value)}><option value="">유형 전체</option>{supportedInstanceTypes.map(key => <option value={key} key={key}>{instanceTypeLabels[key]}</option>)}</select></th><th className="p-4">통제 수</th><th className="p-4">준수율</th></tr></thead>
      {filtered.map(instance => <tbody key={instance.id}>
        <tr className="cursor-pointer border-b hover:bg-muted/30" onClick={event => {
          // Preserve native link behavior and keep the summary button independent.
          if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
          if ((event.target as HTMLElement).closest("a, button, input, select, textarea")) return;
          if (window.getSelection()?.toString()) return;
          router.push("/instances/" + encodeURIComponent(instance.id));
        }}><td className="p-4"><button type="button" aria-label={instance.name + " 요약"} aria-expanded={expanded === instance.id} onClick={() => expand(instance.id)} className="mr-3">{expanded === instance.id ? "▾" : "▸"}</button><a className="font-semibold no-underline transition-colors hover:text-accent-foreground" href={"/instances/" + encodeURIComponent(instance.id)}>{instance.name}</a></td><td className="p-4">{instanceTypeLabels[instance.type]}</td><td className="p-4">{instance.instance_summary?.provisioned_instance_controls ?? 0}</td><td className="p-4">{instance.instance_summary ? compliancePercent(instance.instance_summary.compliance) : 0}%</td></tr>
        {expanded === instance.id && <tr><td colSpan={4} className="bg-muted/30 p-4">{summaries[instance.id] ? <div className="grid gap-6 xl:grid-cols-2">
          <div><h2 className="mb-3 font-semibold">도메인별 준수율</h2><div className="grid gap-3 sm:grid-cols-2">{summaries[instance.id].domains.map(domain => <div key={domain.domain} className="rounded border bg-card p-3"><p>{domain.domain}</p><strong>{compliancePercent(domain.compliance)}%</strong><p className="text-xs">{domain.compliance.numerator}/{domain.compliance.denominator}</p></div>)}</div></div>
          <div><div className="flex justify-between"><h2 className="font-semibold">최신 Fail 상위 5개</h2><Link className="no-underline transition-colors hover:text-accent-foreground" href={"/instances/" + instance.id}>전체 보기</Link></div><ul className="mt-3 space-y-2">{summaries[instance.id].top_failures.map(failure => <li key={failure.instance_control_id}><Link className="block rounded border bg-card p-3 no-underline transition-colors hover:text-accent-foreground" href={"/control-items/" + failure.instance_control_id}>{failure.common_control.control_key} · {failure.common_control.title}</Link></li>)}</ul>{!summaries[instance.id].top_failures.length && <p className="mt-3">Fail 항목이 없습니다.</p>}</div>
        </div> : <p>요약을 불러오는 중입니다.</p>}</td></tr>}
      </tbody>)}
      {!filtered.length && <tbody><tr><td colSpan={4} className="p-8 text-center">{loading ? "불러오는 중입니다." : "조건에 맞는 Instance가 없습니다."}</td></tr></tbody>}
    </table></section>
  </>;
}
