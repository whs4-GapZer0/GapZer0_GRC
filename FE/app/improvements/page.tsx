import { AppShell } from "@/components/app-shell";
import { ImprovementExceptionPage } from "@/components/improvement-exception-page";
import { listInstances, listInstanceControls } from "@/lib/api-instance-service";
import type { ControlOption } from "@/lib/local-workflow";

export default async function ImprovementsPage({ searchParams }: { searchParams: Promise<{ control?: string }> }) {
  const { control = "" } = await searchParams;
  const instances = await listInstances();
  const registers = await Promise.all(instances.data.map(instance => listInstanceControls(instance.id)));
  const controls: ControlOption[] = instances.data.flatMap((instance, index) =>
    (registers[index]?.data ?? []).map(row => ({
      instanceId: instance.id, instanceName: instance.name,
      controlId: row.instance_control_id,
      controlTitle: row.common_control.control_key + " · " + row.common_control.title,
      owner: row.owner.display_name, judgment: row.latest_judgment, testedAt: row.latest_tested_at,
    })),
  );
  return <AppShell current="improvements" title="개선과제·예외"><ImprovementExceptionPage controls={controls} initialControlId={control} initialNow={new Date().toISOString()} /></AppShell>;
}
