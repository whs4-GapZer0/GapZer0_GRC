"use client";
import { useId, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { Label } from "@/components/ui/label";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { ControlIssuesPanel } from "@/components/control-workflow-panels";
import { useApiList } from "@/hooks/use-api-list";
import type { Instance, InstanceControlRegisterRow } from "@/lib/api-types";

export function ApiImprovementsPage({ initialControl = "" }: { initialControl?: string }) {
  const fieldId = useId();
  const [instanceId, setInstanceId] = useState("");
  const [controlId, setControlId] = useState(initialControl);
  const instances = useApiList<Instance>("/instances");
  const controls = useApiList<InstanceControlRegisterRow>(instanceId ? "/instances/" + instanceId + "/instance-controls" : null);
  return <>
    <PageHeader eyebrow="REMEDIATION & EXCEPTIONS" title="개선과제·예외 관리" description="Instance 통제의 검증 경고에서 과제와 예외를 등록하고 처리 이력을 조회합니다." />
    <div className="mb-4 grid min-w-0 gap-3 sm:grid-cols-2">
      <div className="grid min-w-0 gap-2"><Label htmlFor={`${fieldId}-instance`}>Instance 선택</Label><NativeSelect id={`${fieldId}-instance`} value={instanceId} disabled={instances.loading} onChange={event => { setInstanceId(event.target.value); setControlId(""); }}><NativeSelectOption value="">전체 과제 보기</NativeSelectOption>{instances.data.map(instance => <NativeSelectOption key={instance.id} value={instance.id}>{instance.name}</NativeSelectOption>)}</NativeSelect></div>
      {instanceId && <div className="grid min-w-0 gap-2"><Label htmlFor={`${fieldId}-control`}>통제 선택</Label><NativeSelect id={`${fieldId}-control`} value={controlId} disabled={controls.loading} onChange={event => setControlId(event.target.value)}><NativeSelectOption value="">통제를 선택하세요</NativeSelectOption>{controls.data.map(row => <NativeSelectOption key={row.instance_control_id} value={row.instance_control_id}>{row.common_control.control_key} · {row.common_control.title} ({row.latest_judgment})</NativeSelectOption>)}</NativeSelect></div>}
    </div>
    {(instances.error || controls.error) && <p role="alert">{instances.error || controls.error}</p>}
    {instanceId && !controlId ? <p className="rounded border p-4">해당 Instance의 통제를 선택하면 관련 과제와 경고를 조회합니다.</p> : <ControlIssuesPanel key={controlId || "all"} controlId={controlId || undefined} />}
  </>;
}
