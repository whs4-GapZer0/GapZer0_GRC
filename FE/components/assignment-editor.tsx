"use client";
import { useState } from "react";
import { useAssignableActors, useAssignment, type Assignment, type ExecutionPermissions } from "@/lib/business-permissions";
import type { ActorReference } from "@/lib/api-types";
import { post } from "@/lib/grc-api";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

/**
 * `inline` is the standalone card used across the app. `stacked` fits a narrow
 * overview tile: the same content in a bordered section, with the selector and
 * button stacked so they do not overflow.
 */
export type AssignmentLayout = "inline" | "stacked";

export function AssignmentView({ permissions, actors, selected, onSelect, onAssign, busy, error, layout = "inline" }: {
  permissions: ExecutionPermissions | undefined;
  actors: ActorReference[];
  selected: string;
  onSelect: (id: string) => void;
  onAssign: () => void;
  busy: boolean;
  error: string;
  layout?: AssignmentLayout;
}) {
  const stacked = layout === "stacked";
  const current = actors.find(actor => actor.id === permissions?.assignee_id);
  const content = <>
    <p>담당자: {current?.display_name ?? permissions?.assignee_id ?? "확인 중"}</p>
    <p className="text-muted-foreground">모든 사용자가 조회할 수 있습니다. 실행과 담당자 변경은 현재 담당자만 가능합니다.</p>
    {permissions?.can_execute && <div className={stacked ? "flex min-w-0 flex-col gap-2" : "flex flex-wrap gap-2"}>
      <Select value={selected} onValueChange={onSelect}><SelectTrigger aria-label="새 담당자" className={stacked ? "w-full" : "w-56"}><SelectValue placeholder="새 담당자 선택" /></SelectTrigger><SelectContent>{actors.map(actor => <SelectItem key={actor.id} value={actor.id}>{actor.display_name}</SelectItem>)}</SelectContent></Select>
      <Button className={stacked ? "self-start" : undefined} disabled={busy || !selected || selected === permissions.assignee_id} onClick={onAssign} size="sm">담당자 변경</Button>
    </div>}
    {error && <p role="alert" className="text-destructive">{error}</p>}
  </>;
  if (stacked) return <section role="region" aria-label="업무 담당자" className="flex min-w-0 flex-col gap-2 rounded-lg border p-4 text-sm">{content}</section>;
  return <Card role="region" aria-label="업무 담당자">
    <CardContent className="space-y-2 text-sm">{content}</CardContent>
  </Card>;
}

export function AssignmentEditor({ path, onChanged, layout }: { path: string; onChanged?: () => void; layout?: AssignmentLayout }) {
  const assignment = useAssignment(path);
  const { actors, error: directoryError } = useAssignableActors(true, true);
  const [selected, setSelected] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function assign() {
    setBusy(true); setError("");
    try {
      await post<Assignment>(path + "/assignment", { assignee_id: selected }, crypto.randomUUID());
      setSelected(""); window.dispatchEvent(new Event("grc-assignment-changed")); onChanged?.();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "담당자 변경에 실패했습니다."); }
    finally { setBusy(false); }
  }
  return <AssignmentView permissions={assignment.data?.permissions} actors={actors} selected={selected} onSelect={setSelected}
    onAssign={assign} busy={busy} error={error || assignment.error || directoryError} layout={layout} />;
}
