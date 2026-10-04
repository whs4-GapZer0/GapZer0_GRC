"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Bell } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { api } from "@/lib/grc-api";

type Notification = { id: string; kind: string; title: string; instance_name: string; control_name: string; href: string; created_at: string; read_at: string | null };
type Page = { data: Notification[]; unread_count: number; through_id: string; next_cursor: string | null };

export function NotificationMenu() {
  const [open, setOpen] = useState(false);
  const [filter, setFilter] = useState<"all" | "unread">("all");
  const [page, setPage] = useState<Page | null>(null);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const generation = useRef(0);
  const mounted = useRef(true);
  const mutating = useRef(false);
  const abort = useRef<AbortController | null>(null);
  const load = useCallback(async (before?: string) => {
    if (mutating.current) return;
    const request = ++generation.current;
    abort.current?.abort();
    const controller = new AbortController();
    abort.current = controller;
    setLoading(true);
    try {
      const next = await api<Page>(`/notifications?filter=${filter}&limit=20${before ? `&before=${encodeURIComponent(before)}` : ""}`, { signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]) });
      if (!mounted.current || request !== generation.current || controller.signal.aborted) return;
      setPage(previous => before && previous ? { ...next, data: [...previous.data, ...next.data.filter(item => !previous.data.some(old => old.id === item.id))] } : next);
      setError("");
    } catch {
      if (mounted.current && request === generation.current && !controller.signal.aborted) setError("알림을 불러오지 못했습니다. 다시 시도해 주세요.");
    } finally {
      if (mounted.current && request === generation.current && !controller.signal.aborted) setLoading(false);
    }
  }, [filter]);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; abort.current?.abort(); };
  }, []);
  useEffect(() => {
    const initial = window.setTimeout(() => { void load(); }, 0);
    const refresh = () => { if (!document.hidden) void load(); };
    // Preserve pagination while the inbox is open; refresh when reopened.
    const timer = window.setInterval(() => { if (!open) refresh(); }, 60000);
    window.addEventListener("focus", refresh);
    return () => { window.clearTimeout(initial); window.clearInterval(timer); window.removeEventListener("focus", refresh); abort.current?.abort(); };
  }, [load, open]);
  async function markRead(item?: Notification) {
    if (mutating.current || (!item && (!page || page.through_id === "0"))) return;
    mutating.current = true; setBusy(true); setError("");
    generation.current++; abort.current?.abort(); setLoading(false);
    try {
      await api(item ? `/notifications/${encodeURIComponent(item.id)}/read` : "/notifications/read-all", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(item ? {} : { through_id: page!.through_id }),
      });
      if (!mounted.current) return;
      if (item) { window.location.assign(item.href); return; }
      mutating.current = false;
      await load();
    } catch {
      if (mounted.current) setError("읽음 상태를 저장하지 못했습니다. 다시 시도해 주세요.");
    } finally { mutating.current = false; if (mounted.current) setBusy(false); }
  }
  const count = page?.unread_count ?? 0;
  return <Popover open={open} onOpenChange={setOpen}>
    <PopoverTrigger asChild><Button variant="outline" size="sm" className="relative gap-1.5" aria-label={`알림${page ? `, 읽지 않은 알림 ${count}개` : ""}`}>
      <Bell aria-hidden="true" className="size-5" />
      {count > 0 && <span aria-hidden="true" className="rounded-full bg-destructive px-1.5 text-xs font-semibold text-white">{count > 99 ? "99+" : count}</span>}
      {error && !page && <span aria-hidden="true">!</span>}
    </Button></PopoverTrigger>
    <PopoverContent align="end" className="w-[min(24rem,calc(100vw-2rem))] p-0" aria-label="알림 목록">
      <div className="flex items-center justify-between border-b p-4"><h2 className="font-semibold">알림</h2><Button variant="ghost" size="sm" disabled={!count || busy || loading} onClick={() => void markRead()}>모두 읽음</Button></div>
      <div className="flex gap-2 px-4 pt-3" aria-label="알림 필터">{(["all", "unread"] as const).map(value => <Button key={value} size="sm" variant={filter === value ? "default" : "outline"} aria-pressed={filter === value} disabled={busy} onClick={() => { if (value !== filter) { setPage(null); setFilter(value); } }}>{value === "all" ? "전체" : "읽지 않음"}</Button>)}</div>
      <p className="px-4 py-2 text-xs text-muted-foreground">읽음 처리는 업무 완료 상태를 변경하지 않습니다.</p>
      {error && <div className="px-4 pb-3"><p role="alert" className="text-sm text-destructive">{error}</p><Button variant="outline" size="sm" disabled={busy || loading} onClick={() => void load()}>다시 조회</Button></div>}
      <div className="max-h-[min(28rem,60vh)] overflow-y-auto" aria-busy={loading}>
        {!loading && !error && page?.data.length === 0 && <p className="p-6 text-center text-sm">{filter === "unread" ? "읽지 않은 알림이 없습니다." : "아직 알림이 없습니다."}</p>}
        <ul className="divide-y">{page?.data.map(item => <li key={item.id} className={item.read_at ? "" : "bg-primary/5"}>
          <a href={item.href} aria-disabled={busy} onClick={event => { event.preventDefault(); if (!busy) void markRead(item); }} className="block space-y-1 p-4 hover:bg-muted focus-visible:outline focus-visible:outline-2">
            <div className="flex items-start gap-2">{!item.read_at && <><span aria-hidden="true" className="mt-1.5 size-2 shrink-0 rounded-full bg-primary" /><span className="sr-only">읽지 않음: </span></>}<p className="break-words text-sm font-medium">{item.title}</p></div>
            <p className="break-words text-xs text-muted-foreground">{item.instance_name || "인스턴스 미지정"} · {item.control_name || "연결된 통제 없음"}</p>
            <time dateTime={item.created_at} className="block text-xs text-muted-foreground">{new Date(item.created_at).toLocaleString("ko-KR", { timeZone: "Asia/Seoul" })}</time>
          </a>
        </li>)}</ul>
        {loading && <p role="status" className="p-4 text-center text-sm">알림을 불러오는 중입니다…</p>}
        {page?.next_cursor && <div className="p-3"><Button variant="outline" className="w-full" disabled={loading || busy} onClick={() => void load(page.next_cursor!)}>더 보기</Button></div>}
      </div>
    </PopoverContent>
  </Popover>;
}
