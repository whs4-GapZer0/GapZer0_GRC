"use client";
import { useState } from "react";
import { PageHeader } from "@/components/page-header";
import { ControlIssuesPanel } from "@/components/control-workflow-panels";
import { useApiList } from "@/hooks/use-api-list";
import type { Instance, InstanceControlRegisterRow } from "@/lib/api-types";

export function ApiImprovementsPage({ initialControl = "" }: { initialControl?: string }) {
  const [instanceId, setInstanceId] = useState("");
  const [controlId, setControlId] = useState(initialControl);
  const instances = useApiList<Instance>("/instances");
  const controls = useApiList<InstanceControlRegisterRow>(instanceId ? "/instances/" + instanceId + "/instance-controls" : null);
  return <>
    <PageHeader eyebrow="REMEDIATION & EXCEPTIONS" title="개선과제·예외 관리" description="Instance 통제의 검증 경고에서 과제와 예외를 등록하고 처리 이력을 조회합니다." />
    <div className="mb-4 grid gap-3 sm:grid-cols-2">
      <label>Instance 선택<select className="mt-1 h-10 w-full rounded border bg-background px-3" value={instanceId} onChange={event => { setInstanceId(event.target.value); setControlId(""); }}><option value="">전체 과제 보기</option>{instances.data.map(instance => <option key={instance.id} value={instance.id}>{instance.name}</option>)}</select></label>
      {instanceId && <label>통제 선택<select className="mt-1 h-10 w-full rounded border bg-background px-3" value={controlId} onChange={event => setControlId(event.target.value)}><option value="">통제를 선택하세요</option>{controls.data.map(row => <option key={row.instance_control_id} value={row.instance_control_id}>{row.common_control.control_key} · {row.common_control.title} ({row.latest_judgment})</option>)}</select></label>}
    </div>
    {(instances.error || controls.error) && <p role="alert">{instances.error || controls.error}</p>}
    {instanceId && !controlId ? <p className="rounded border p-4">해당 Instance의 통제를 선택하면 관련 과제와 경고를 조회합니다.</p> : <ControlIssuesPanel key={controlId || "all"} controlId={controlId || undefined} />}
  </>;
}
