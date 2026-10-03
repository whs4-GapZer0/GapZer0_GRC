/* eslint-disable @next/next/no-html-link-for-pages -- Use document navigation for the return link so it works independently of the client router. */
import { AppShell } from "@/components/app-shell";
import { PageHeader } from "@/components/page-header";
import { AssignmentEditor } from "@/components/assignment-editor";
import { InstanceControlRegister } from "@/components/instance-control-register";
import { getInstance } from "@/lib/api-instance-service";
import { allPages } from "@/lib/grc-api";
import type { InstanceControlRegisterRow } from "@/lib/api-types";
import { compliancePercent, instanceTypeLabels } from "@/lib/instance-display";

export default async function InstancePage({ params }: { params: Promise<{ instanceId: string }> }) {
  const { instanceId } = await params;
  let result;
  try {
    result = await Promise.all([getInstance(instanceId), allPages<InstanceControlRegisterRow>("/instances/" + encodeURIComponent(instanceId) + "/instance-controls")]);
  } catch (cause) {
    return <AppShell current="instances" title="Instance 조회"><p role="alert">{(cause as Error).message}</p><a href="/instances">목록으로</a></AppShell>;
  }
  const [instance, rows] = result;
  return <AppShell current="instances" title={instance.name}>
    <PageHeader eyebrow="INSTANCE CONTROL MANAGEMENT" title={instance.name} description={instanceTypeLabels[instance.type]} actions={<a className="no-underline transition-colors hover:text-accent-foreground" href="/instances">목록으로</a>} />
    {instance.instance_summary && <p className="rounded border bg-card p-4">준수율 {compliancePercent(instance.instance_summary.compliance)}% · 통제 {instance.instance_summary.provisioned_instance_controls}개 · Fail {instance.instance_summary.compliance.failed}개</p>}
    <AssignmentEditor path={"/instances/" + instanceId} />
    <InstanceControlRegister rows={rows} />
  </AppShell>;
}
