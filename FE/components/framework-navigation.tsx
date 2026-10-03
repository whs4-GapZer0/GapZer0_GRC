"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogTrigger } from "@/components/ui/dialog";
import { FrameworkApiError, defaultFramework, latestRelease, listFrameworks, releasePath, type Framework } from "@/lib/api-framework-service";

export function FrameworkError({ error, retry }: { error: Error; retry: () => void }) {
  const pathname = usePathname();
  const params = useSearchParams();
  return <Card className="gap-3 p-5"><p role="alert">{error.message}</p><div className="flex flex-wrap gap-2">
    {error instanceof FrameworkApiError && error.status === 401 && <Button asChild><a href={`/api/auth/login?return_to=${encodeURIComponent(pathname + (params.toString() ? `?${params}` : ""))}`}>로그인</a></Button>}
    <Button variant="outline" onClick={retry}>다시 불러오기</Button>
  </div></Card>;
}
function useFrameworks() {
  const [items, setItems] = useState<Framework[] | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    listFrameworks(controller.signal).then(value => { if (!controller.signal.aborted) setItems(value); })
      .catch(cause => { if (!controller.signal.aborted) setError(cause instanceof Error ? cause : new Error("프레임워크를 불러오지 못했습니다.")); });
    return () => controller.abort();
  }, [attempt]);
  return { items, error, retry: () => { setError(null); setItems(null); setAttempt(value => value + 1); } };
}
export function FrameworkReleaseBadge({ releaseId, frameworkId, status }: { releaseId: string; frameworkId: string; status: "published" | "superseded" | "archived" }) {
  const { items } = useFrameworks();
  const framework = items?.find(item => item.id === frameworkId);
  const isLatest = framework && latestRelease(framework) === releaseId;
  return <Badge variant="secondary">{isLatest ? "최신" : status === "archived" ? "보관" : status === "superseded" ? "이전 버전" : "공개 버전"}</Badge>;
}

export function LatestFrameworkPage() {
  const { items, error, retry } = useFrameworks();
  const router = useRouter();
  const params = useSearchParams().toString();
  const selected = items ? defaultFramework(items) : undefined;
  const latest = selected ? latestRelease(selected) : null;
  useEffect(() => { if (latest) router.replace(releasePath(latest, params)); }, [latest, params, router]);
  if (error) return <FrameworkError error={error} retry={retry} />;
  if (!items || latest) return <p role="status">최신 프레임워크 release를 확인하고 있습니다.</p>;
  return <Card className="gap-4 p-5"><h1 className="text-xl font-semibold">프레임워크 항목</h1>
    {!items.length ? <p>조회 가능한 프레임워크가 없습니다.</p> : selected ? <p>{selected.title}에 현재 발행된 release가 없습니다.</p> : <><p>조회할 프레임워크를 선택하세요.</p>{items.map(item => {
      const id = latestRelease(item);
      return <div key={item.id}>{id ? <Button asChild variant="outline"><Link href={releasePath(id, params)}>{item.title}</Link></Button> : <p>{item.title} · 발행된 release 없음</p>}</div>;
    })}</>}
    <ReleaseHistory /><Button variant="outline" className="self-start" onClick={retry}>새로고침</Button>
  </Card>;
}
function ReleaseHistoryContents({ currentId, onSelect }: { currentId?: string; onSelect: () => void }) {
  const { items, error, retry } = useFrameworks();
  if (error) return <FrameworkError error={error} retry={retry} />;
  if (!items) return <p role="status">release 목록을 불러오는 중입니다.</p>;
  if (!items.length) return <p>조회 가능한 프레임워크가 없습니다.</p>;
  return <div className="space-y-5">{items.map(item => <section key={item.id} className="space-y-3">
    <h3 className="font-semibold">{item.title}</h3>
    {!item.releases.length && <p className="text-sm text-muted-foreground">조회 가능한 release가 없습니다.</p>}
    <ul className="space-y-2">{item.releases.map(release => <li key={release.id}>
      <Link href={releasePath(release.id)} onClick={onSelect} aria-current={currentId === release.id ? "page" : undefined} className="block space-y-2 rounded-lg border p-3 hover:bg-accent focus-visible:outline-ring">
        <span className="flex flex-wrap items-center gap-2"><strong>v{release.version}</strong><Badge variant="secondary">{latestRelease(item) === release.id ? "최신" : release.status === "archived" ? "보관" : "이전 버전"}</Badge>{currentId === release.id && <Badge variant="outline">현재 조회 중</Badge>}</span>
        <span className="block text-xs text-muted-foreground">발행일 {release.source_published_at ?? "미등록"} · 시행일 {release.effective_at ?? "미등록"}</span>
      </Link>
    </li>)}</ul>
  </section>)}</div>;
}
export function ReleaseHistory({ currentId }: { currentId?: string }) {
  const [open, setOpen] = useState(false);
  return <Dialog open={open} onOpenChange={setOpen}><DialogTrigger asChild><Button variant="outline">추적성 보기</Button></DialogTrigger>
    <DialogContent className="max-h-[85dvh] overflow-y-auto"><DialogHeader><DialogTitle>프레임워크 release 이력</DialogTitle><DialogDescription>조회 가능한 발행본을 선택해 해당 버전의 카탈로그를 확인하세요.</DialogDescription></DialogHeader>
      {open && <ReleaseHistoryContents currentId={currentId} onSelect={() => setOpen(false)} />}
    </DialogContent>
  </Dialog>;
}
