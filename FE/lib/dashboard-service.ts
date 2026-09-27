import { listAllInstanceControls } from "@/lib/api-instance-service";
import { getEvidence, getEvidenceSummary, listEvidenceRequests, listInstanceControlEvidenceLinks } from "@/lib/api-evidence-service";
import type { DashboardSource } from "@/lib/dashboard-model";

// Read-only demo adapter. Replace this boundary with the aggregate API later.
export async function loadDashboard(instanceId: string): Promise<DashboardSource> {
  const register = await listAllInstanceControls(instanceId);
  if (!register) throw new Error("선택한 인스턴스의 통제 목록을 찾을 수 없습니다.");
  if (register.page.next_cursor) throw new Error("전체 통제 목록을 불러오지 못했습니다.");
  const [linkGroups, requestGroups, summary] = await Promise.all([
    Promise.all(register.data.map(row => listInstanceControlEvidenceLinks(row.instance_control_id))),
    Promise.all(register.data.map(row => listEvidenceRequests({ instance_control_id: row.instance_control_id }))),
    getEvidenceSummary(),
  ]);
  if (requestGroups.some(page => page.page.next_cursor)) throw new Error("전체 증적 요청을 불러오지 못했습니다.");
  const links = linkGroups.flat();
  const assets = await Promise.all([...new Set(links.map(link => link.evidence_asset.id))].map(getEvidence));
  if (assets.some(asset => !asset)) throw new Error("연결된 증적 정보를 찾을 수 없습니다.");
  return { instanceId, asOf: register.as_of, evidenceAsOf: summary.as_of, rows: register.data, links, assets: assets.filter(asset => asset !== undefined), requests: requestGroups.flatMap(page => page.data) };
}
