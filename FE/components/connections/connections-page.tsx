"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowRight, Link2, RefreshCw, Settings2 } from "lucide-react";

import { ConnectionSheet } from "@/components/connections/connection-sheet";
import { StatusPill } from "@/components/connections/status-pill";
import { PageHeader } from "@/components/page-header";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { ConnectionError, listConnections, systemIds, type ConnectionList, type SystemId } from "@/lib/connections-api";
import { formatWhen } from "@/lib/connections-model";

type Filter = "all" | "todo" | "connected";

function systemFromUrl(): SystemId | null {
  const value = new URLSearchParams(window.location.search).get("system");
  return (systemIds as readonly string[]).includes(value ?? "") ? value as SystemId : null;
}

export function ConnectionsPage() {
  const [data, setData] = useState<ConnectionList | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<SystemId | null>(null);
  const [filter, setFilter] = useState<Filter>("all");

  const refresh = useCallback(async () => {
    try {
      setData(await listConnections());
      setError("");
    } catch (cause) {
      setError(cause instanceof ConnectionError ? cause.message : "연결 목록을 불러오지 못했어요.");
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => { void refresh(); setOpen(systemFromUrl()); }, 0);
    return () => clearTimeout(timer);
  }, [refresh]);

  const choose = useCallback((id: SystemId | null) => {
    setOpen(id);
    const url = new URL(window.location.href);
    if (id) url.searchParams.set("system", id); else url.searchParams.delete("system");
    window.history.replaceState(null, "", url);
  }, []);

  const visible = useMemo(() => (data?.systems ?? []).filter((card) =>
    filter === "all" || (filter === "connected" ? card.status.code === "connected" : card.status.code !== "connected")), [data, filter]);
  const next = data?.summary.next ? data.systems.find((card) => card.id === data.summary.next?.system) : undefined;
  const ready = data ? Math.round((data.summary.controls_ready / Math.max(data.summary.controls_total, 1)) * 100) : 0;
  const storeDown = data && (!data.store.available.security || !data.store.available.wazuh);

  return (
    <div className="flex flex-col gap-6" data-buddy-page="connections">
      <PageHeader eyebrow="CONNECTOR SETTINGS" title="연동 설정"
        description="증적을 자동으로 모으는 시스템을 연결해요. 저장한 값은 수집기가 읽는 비밀 저장소에 들어가고 다음 수집부터 쓰여요."
        actions={<Button type="button" variant="outline" onClick={() => void refresh()}><RefreshCw aria-hidden="true" />새로 고침</Button>} />

      {error ? <Alert variant="destructive"><AlertTitle>불러오지 못했어요</AlertTitle><AlertDescription>{error}</AlertDescription></Alert> : null}
      {data && !data.can_manage ? (
        <Alert><AlertTitle>보기 전용이에요</AlertTitle><AlertDescription>연결 상태와 비어 있는 칸만 보여요. 값을 바꾸려면 연동 관리자에게 부탁해 주세요.</AlertDescription></Alert>
      ) : null}
      {storeDown ? (
        <Alert variant="destructive"><AlertTitle>저장할 곳이 없어요</AlertTitle>
          <AlertDescription>이 배포에 커넥터 비밀 저장소 설정이 빠져 있어 일부 값을 저장할 수 없어요. 운영 담당자에게 알려 주세요.</AlertDescription></Alert>
      ) : null}
      {data && data.can_manage && !data.store.writable ? (
        <Alert><AlertTitle>저장은 잠겨 있어요</AlertTitle>
          <AlertDescription>이 배포에는 설정 저장용 역할이 없어 값을 저장할 수 없어요. 보기와 연결 테스트는 돼요. 운영 담당자에게 알려 주세요.</AlertDescription></Alert>
      ) : null}

      {!data ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{Array.from({ length: 6 }, (_, index) => <Skeleton key={index} className="h-44 w-full" />)}</div>
      ) : (
        <>
          <Card aria-labelledby="connections-progress">
            <CardContent className="grid gap-6 md:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] md:items-center">
              <div className="flex flex-col gap-3">
                <span id="connections-progress" className="text-sm text-muted-foreground">스스로 확인되는 통제</span>
                <div className="flex items-baseline gap-2">
                  <strong className="text-4xl font-semibold tabular-nums">{data.summary.controls_ready}</strong>
                  <span className="text-lg text-muted-foreground tabular-nums">/ {data.summary.controls_total}</span>
                </div>
                <Progress value={ready} aria-label={`자동 확인 통제 ${data.summary.controls_ready}개 / ${data.summary.controls_total}개`} />
                <div className="flex flex-wrap gap-2 text-sm">
                  <StatusPill code="connected" label={`연결됨 ${data.summary.connected}`} />
                  <StatusPill code="partial" label={`일부만 ${data.summary.partial}`} />
                  <StatusPill code="missing" label={`연결 안 됨 ${data.summary.missing}`} />
                </div>
              </div>
              {next && data.summary.next ? (
                <div className="flex flex-col gap-3 rounded-xl border bg-accent/40 p-4">
                  <span className="text-sm text-muted-foreground">다음으로 연결하면 좋은 것</span>
                  <strong className="text-base font-semibold">{next.name}</strong>
                  <p className="text-sm">
                    {data.summary.next.gain > 0
                      ? `연결하면 통제 ${data.summary.next.gain}개가 사람 손 없이 확인돼요.`
                      : `통제 ${next.control_count}개에 필요한 정보를 읽어요.`}
                    {next.status.missing.length ? ` 비어 있는 칸: ${next.status.missing.slice(0, 3).join(", ")}${next.status.missing.length > 3 ? " 외" : ""}.` : ""}
                  </p>
                  <div><Button type="button" onClick={() => choose(next.id)}>{next.name.split("(")[0].trim()} 연결하기<ArrowRight aria-hidden="true" /></Button></div>
                </div>
              ) : (
                <div className="rounded-xl border bg-accent/40 p-4 text-sm">모든 연결이 채워졌어요. 연결 테스트로 가끔 확인해 주세요.</div>
              )}
            </CardContent>
          </Card>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <ToggleGroup type="single" variant="outline" value={filter} onValueChange={(value) => value && setFilter(value as Filter)} aria-label="연결 거르기">
              <ToggleGroupItem value="all">전체 {data.summary.total}</ToggleGroupItem>
              <ToggleGroupItem value="todo">손볼 것 {data.summary.partial + data.summary.missing}</ToggleGroupItem>
              <ToggleGroupItem value="connected">연결됨 {data.summary.connected}</ToggleGroupItem>
            </ToggleGroup>
            <span className="text-xs text-muted-foreground">값 저장 위치: {data.store.label}</span>
          </div>

          <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3" aria-label="연결 목록">
            {visible.map((card) => (
              <li key={card.id} className="flex min-w-0">
                <Card className="flex w-full flex-col" data-connection={card.id}>
                  <CardHeader className="gap-2">
                    <div className="flex items-start justify-between gap-3">
                      <CardTitle className="min-w-0 text-base leading-snug wrap-anywhere">{card.name}</CardTitle>
                      <StatusPill code={card.status.code} label={card.status.label} className="shrink-0" />
                    </div>
                    <CardDescription>{card.summary}</CardDescription>
                  </CardHeader>
                  <CardContent className="flex flex-1 flex-col gap-2 text-sm">
                    <div className="flex flex-wrap gap-1.5">
                      <Badge variant="secondary">통제 {card.control_count}개</Badge>
                      {card.needs.map((need) => {
                        const other = data.systems.find((item) => item.id === need);
                        return other && other.status.code !== "connected"
                          ? <Badge key={need} variant="outline" className="gap-1"><Link2 aria-hidden="true" />{other.name.split("(")[0].trim()} 먼저</Badge> : null;
                      })}
                      {card.status.env_overrides.length ? <Badge variant="outline">환경변수 {card.status.env_overrides.length}개</Badge> : null}
                    </div>
                    {card.status.missing.length ? (
                      <p className="text-muted-foreground">비어 있는 칸: {card.status.missing.slice(0, 3).join(", ")}{card.status.missing.length > 3 ? ` 외 ${card.status.missing.length - 3}개` : ""}</p>
                    ) : null}
                    {card.last_test ? (
                      <p className="text-xs text-muted-foreground">
                        마지막 테스트 {formatWhen(card.last_test.at)} · {card.last_test.outcome === "ok" ? "통과" : card.last_test.outcome === "warn" ? "살펴볼 것 있음" : "실패"}
                      </p>
                    ) : null}
                  </CardContent>
                  <CardFooter>
                    <Button type="button" variant={card.status.code === "connected" ? "outline" : "default"} className="w-full" onClick={() => choose(card.id)}>
                      <Settings2 aria-hidden="true" />{card.status.code === "connected" ? "설정 보기" : data.can_manage ? "연결하기" : "무엇이 필요한지 보기"}
                    </Button>
                  </CardFooter>
                </Card>
              </li>
            ))}
          </ul>
        </>
      )}

      <ConnectionSheet systemId={open} onClose={() => choose(null)} onSaved={() => void refresh()} onOpen={(id) => choose(id)} />
    </div>
  );
}
