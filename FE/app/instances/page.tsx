import { AppShell } from "@/components/app-shell";
import { InstanceListPage } from "@/components/instance-list-page";
import { getInstanceControlSummary, listInstances } from "@/lib/api-instance-service";
import type { InstanceControlSummary } from "@/lib/api-types";

export default async function InstancesPage() {
  const { data: instances } = await listInstances({ include: "instance_summary" });
  const summaries = await Promise.all(instances.map((instance) => getInstanceControlSummary(instance.id)));
  const controlSummaries: Record<string, InstanceControlSummary> = Object.fromEntries(
    summaries.flatMap((summary) => (summary ? [[summary.instance_id, summary]] : [])),
  );

  return <AppShell current="instances" title="인스턴스 목록"><InstanceListPage instances={instances} controlSummaries={controlSummaries} /></AppShell>;
}
