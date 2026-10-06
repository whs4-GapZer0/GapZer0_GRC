/* eslint-disable @next/next/no-html-link-for-pages -- Use document navigation for the return link so it works independently of the client router. */
import { AppShell } from "@/components/app-shell";
import { PageHeader } from "@/components/page-header";
import { AssignmentEditor } from "@/components/assignment-editor";
import { InstanceControlRegister } from "@/components/instance-control-register";
import { InstanceOverviewCard, InstanceSummaryLine } from "@/components/instance-overview-card";
import { getInstance, getInstanceOverview } from "@/lib/api-instance-service";
import { allPages } from "@/lib/grc-api";
import type { InstanceControlRegisterRow } from "@/lib/api-types";
import { instanceTypeLabels } from "@/lib/instance-display";
import { overviewFallsBack } from "@/lib/instance-overview-model";

export default async function InstancePage({ params }: { params: Promise<{ instanceId: string }> }) {
  const { instanceId } = await params;
  let result;
  try {
    result = await Promise.all([
      getInstance(instanceId),
      allPages<InstanceControlRegisterRow>("/instances/" + encodeURIComponent(instanceId) + "/instance-controls"),
      // 501 (SQLite demo) and 503 keep the previous summary line instead of failing the page.
      getInstanceOverview(instanceId).catch((cause: unknown) => { if (overviewFallsBack(cause)) return null; throw cause; }),
    ]);
  } catch (cause) {
    return <AppShell current="instances" title="Instance 조회"><p role="alert">{(cause as Error).message}</p><a href="/instances">목록으로</a></AppShell>;
  }
  const [instance, rows, overview] = result;
  return <AppShell current="instances" title={instance.name}>
    <PageHeader eyebrow="INSTANCE CONTROL MANAGEMENT" title={instance.name} description={instanceTypeLabels[instance.type]} actions={<a className="no-underline transition-colors hover:text-accent-foreground" href="/instances">목록으로</a>} />
    <div className="space-y-4">
      {/* The overview carries the assignee tile; without it (501/503 fallback) the standalone card stays. */}
      {overview ? <InstanceOverviewCard overview={overview} assignmentPath={"/instances/" + instanceId} /> : <>
        {instance.instance_summary && <InstanceSummaryLine summary={instance.instance_summary} />}
        <AssignmentEditor path={"/instances/" + instanceId} />
      </>}
    </div>
    <InstanceControlRegister rows={rows} />
  </AppShell>;
}
