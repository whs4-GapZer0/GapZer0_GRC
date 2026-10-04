import type { Id, Instance, InstanceControlRegister, InstanceControlSummary, InstanceId, InstanceOverview, InstancePage, InstanceType, LatestJudgment } from "@/lib/api-types";
import { api, allPages } from "@/lib/grc-api";
export const API_BASE_URL = "/api/v1";
export type ListInstancesParams = { cursor?: string; limit?: number; q?: string; type?: InstanceType; owner_id?: Id; include?: "instance_summary" };
export type ListInstanceControlsParams = { cursor?: string; limit?: number; q?: string; domain?: string; latest_judgment?: LatestJudgment };
function query(params: object) {
  return new URLSearchParams(Object.entries(params).filter(([, value]) => value !== undefined).map(([key, value]) => [key, String(value)])).toString();
}
export function listInstances(params: ListInstancesParams = {}): Promise<InstancePage> {
  return api("/instances?" + query(params));
}
export function allInstances(): Promise<Instance[]> {
  return allPages<Instance>("/instances?include=instance_summary");
}
export function getInstance(instanceId: InstanceId): Promise<Instance> {
  return api("/instances/" + encodeURIComponent(instanceId));
}
export function getInstanceOverview(instanceId: InstanceId): Promise<InstanceOverview> {
  return api("/instances/" + encodeURIComponent(instanceId) + "/overview");
}
export function getInstanceControlSummary(instanceId: InstanceId): Promise<InstanceControlSummary> {
  return api("/instances/" + encodeURIComponent(instanceId) + "/control-summary");
}
export function listInstanceControls(instanceId: InstanceId, params: ListInstanceControlsParams = {}): Promise<InstanceControlRegister> {
  return api("/instances/" + encodeURIComponent(instanceId) + "/instance-controls?" + query(params));
}

export async function listAllInstanceControls(instanceId: InstanceId): Promise<InstanceControlRegister> {
  const register = await listInstanceControls(instanceId, { limit: 100 });
  const seen = new Set<string>();
  let cursor = register.page.next_cursor;
  while (cursor) {
    if (seen.has(cursor)) throw new Error("Duplicate instance-control cursor");
    seen.add(cursor);
    const next = await listInstanceControls(instanceId, { limit: 100, cursor });
    register.data.push(...next.data);
    cursor = next.page.next_cursor;
  }
  return { ...register, page: { ...register.page, next_cursor: null } };
}
