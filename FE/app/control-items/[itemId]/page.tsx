import { listAllInstanceControls } from "@/lib/api-instance-service";
import { AppShell } from "@/components/app-shell";
import { ControlItemDetailPage } from "@/components/control-item-detail-page";
import { api, type ControlIdentity } from "@/lib/grc-api";
export default async function ControlItemDetailRoute({ params }: { params: Promise<{ itemId: string }> }) {
  const { itemId } = await params;
  let identity: ControlIdentity;
  try { identity = await api<ControlIdentity>("/instance-controls/" + encodeURIComponent(itemId)); }
  catch (cause) { return <AppShell current="instances" title="통제 조회"><p role="alert">{(cause as Error).message}</p></AppShell>; }
  let neighbors: { previous: { id: string } | null; next: { id: string } | null } = { previous: null, next: null };
  try {
    const register = await listAllInstanceControls(identity.instance_id);
    const index = register.data.findIndex(row => row.instance_control_id === identity.id);
    if (index >= 0) neighbors = {
      previous: index > 0 ? { id: register.data[index - 1].instance_control_id } : null,
      next: index + 1 < register.data.length ? { id: register.data[index + 1].instance_control_id } : null,
    };
  } catch { /* Detail remains usable when sibling controls cannot be loaded. */ }
  return <AppShell current="instances" title="통제 인스턴스 상세"><ControlItemDetailPage identity={identity} neighbors={neighbors} /></AppShell>;
}
