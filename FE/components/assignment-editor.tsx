"use client";
import { useState } from "react";
import { useAssignableActors, useAssignment, type Assignment } from "@/lib/business-permissions";
import { post } from "@/lib/grc-api";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

export function AssignmentEditor({ path, onChanged }: { path: string; onChanged?: () => void }) {
  const assignment = useAssignment(path);
  const { actors, error: directoryError } = useAssignableActors(true, true);
  const [selected, setSelected] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const permissions = assignment.data?.permissions;
  const current = actors.find(actor => actor.id === permissions?.assignee_id);
  async function assign() {
    setBusy(true); setError("");
    try {
      await post<Assignment>(path + "/assignment", { assignee_id: selected }, crypto.randomUUID());
      setSelected(""); window.dispatchEvent(new Event("grc-assignment-changed")); onChanged?.();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "담당자 변경에 실패했습니다."); }
    finally { setBusy(false); }
  }
  return <Card role="region" aria-label="업무 담당자">
    <CardContent className="space-y-2 text-sm">
      <p>담당자: {current?.display_name ?? permissions?.assignee_id ?? "확인 중"}</p>
      <p className="text-muted-foreground">모든 사용자가 조회할 수 있습니다. 실행과 담당자 변경은 현재 담당자만 가능합니다.</p>
      {permissions?.can_execute && <div className="flex flex-wrap gap-2">
        <Select value={selected} onValueChange={setSelected}><SelectTrigger aria-label="새 담당자" className="w-56"><SelectValue placeholder="새 담당자 선택" /></SelectTrigger><SelectContent>{actors.map(actor => <SelectItem key={actor.id} value={actor.id}>{actor.display_name}</SelectItem>)}</SelectContent></Select>
        <Button disabled={busy || !selected || selected === permissions.assignee_id} onClick={assign} size="sm">담당자 변경</Button>
      </div>}
      {(error || assignment.error || directoryError) && <p role="alert" className="text-destructive">{error || assignment.error || directoryError}</p>}
    </CardContent>
  </Card>;
}
