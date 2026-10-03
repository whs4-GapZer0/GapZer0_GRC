"use client";

import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { allPages } from "@/lib/grc-api";
import { getFrameworkRelease, latestRelease, listFrameworks } from "@/lib/api-framework-service";
import type { EvidenceLibraryItem, Instance } from "@/lib/api-types";

type Result = { href: string; title: string; detail: string };
type Group = { label: string; rows: Result[]; error?: string };

export function GlobalSearch() {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [groups, setGroups] = useState<Group[]>([]);
  const [loading, setLoading] = useState(false);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(30000)]);
    let active = true;
    const sources: { label: string; load: () => Promise<Result[]> }[] = [
      { label: "인스턴스", load: async () => (await allPages<Instance>("/instances", signal)).map(row => ({
        href: `/instances/${encodeURIComponent(row.id)}`, title: row.name,
        detail: `담당자: ${row.owner?.display_name ?? "미지정"} · ${row.id}`,
      })) },
      { label: "프레임워크 통제", load: async () => {
        const frameworks = await listFrameworks(signal);
        const rows: Result[] = [];
        for (const framework of frameworks) {
          const id = latestRelease(framework);
          if (!id) continue;
          const release = await getFrameworkRelease(id, signal);
          rows.push(...release.common_controls.map(row => ({
            href: `/framework-releases/${encodeURIComponent(id)}?control=${encodeURIComponent(row.id)}`,
            title: `${row.control_key} · ${row.title}`, detail: `${framework.title} · ${row.domain}`,
          })));
        }
        return rows;
      } },
      { label: "증적", load: async () => (await allPages<EvidenceLibraryItem>("/evidence", signal)).map(row => ({
        href: `/evidence?evidence=${encodeURIComponent(row.id)}`, title: row.title,
        detail: `${row.asset_key ?? row.id} · ${row.owner_instance?.name ?? "증적 관리"}`,
      })) },
    ];
    void Promise.all(sources.map(async source => {
      try { return { label: source.label, rows: await source.load() }; }
      catch { return { label: source.label, rows: [], error: `${source.label}을 불러오지 못했습니다. 로그인 상태와 조회 권한을 확인해 주세요.` }; }
    })).then(results => {
      if (active) { setGroups(results); setLoading(false); }
    });
    return () => { active = false; controller.abort(); };
  }, [open, retry]);
  const words = query.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  const visible = groups.map(group => ({ ...group, rows: words.length ? group.rows.filter(row => {
    const text = `${row.title} ${row.detail}`.toLocaleLowerCase();
    return words.every(word => text.includes(word));
  }) : [] }));
  const count = visible.reduce((total, group) => total + group.rows.length, 0);
  return <Dialog open={open} onOpenChange={value => { setOpen(value); if (value) { setLoading(true); setGroups([]); setQuery(""); } }}>
    <DialogTrigger asChild><Button type="button" variant="outline" size="sm" className="search-button" aria-label="전체 검색">
      <Search aria-hidden="true" /><span className="hidden sm:inline">인스턴스·통제·증적 검색</span>
    </Button></DialogTrigger>
    <DialogContent className="sm:max-w-2xl">
      <DialogHeader><DialogTitle>전체 검색</DialogTitle><DialogDescription>이름, 통제 코드, 증적 제목으로 검색하세요. 담당자 이름으로 담당 인스턴스도 찾을 수 있습니다.</DialogDescription></DialogHeader>
      <Input aria-label="검색어" placeholder="검색어를 입력하세요" value={query} onChange={event => setQuery(event.target.value)} />
      <div role="status" className="text-sm text-muted-foreground">{loading ? "검색 데이터를 불러오는 중입니다…" : !words.length ? "검색어를 입력해 주세요." : `검색 결과 ${count}건`}</div>
      <div className="max-h-[55vh] space-y-4 overflow-y-auto">
        {visible.map(group => <section key={group.label} aria-label={group.label}>
          {group.error ? <p role="alert" className="text-sm text-destructive">{group.error}</p> : group.rows.length > 0 ? <>
            <h2 className="mb-2 text-sm font-semibold">{group.label} ({group.rows.length})</h2>
            <ul className="space-y-1">{group.rows.slice(0, 50).map(row => <li key={row.href}><a href={row.href} className="block rounded-lg border p-3 hover:bg-muted focus-visible:outline focus-visible:outline-2">
              <p className="break-words font-medium">{row.title}</p><p className="break-words text-sm text-muted-foreground">{row.detail}</p>
            </a></li>)}</ul>
            {group.rows.length > 50 && <p className="mt-2 text-sm">상위 50건을 표시합니다. 검색어를 더 입력해 주세요.</p>}
          </> : null}
        </section>)}
        {!loading && words.length > 0 && count === 0 && <p>일치하는 항목이 없습니다.{groups.some(group => group.error) ? " 조회에 실패한 항목은 검색되지 않았습니다." : " 다른 검색어를 입력해 주세요."}</p>}
      </div>
      {!loading && groups.some(group => group.error) && <Button variant="outline" onClick={() => { setLoading(true); setGroups([]); setRetry(value => value + 1); }}>다시 조회</Button>}
    </DialogContent>
  </Dialog>;
}
