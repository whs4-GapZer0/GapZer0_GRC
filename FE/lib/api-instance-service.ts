// Data access for the Instance screens.
// Each function currently resolves a mock from lib/grc-mock-data.ts. When the BE
// is ready, replace only the function bodies with `fetch` calls to
// `${API_BASE_URL}/instances/...`; the signatures already match the API contract.
// `undefined` stands for a 404 response.

import type { Id, Instance, InstanceControlRegister, InstanceControlSummary, InstanceId, InstanceOverview, InstancePage, InstanceType, LatestJudgment } from "@/lib/api-types";
import { apiInstances, getInstanceControlRegisterResponse, getInstanceControlSummaryResponse, getInstanceOverviewResponse, getInstanceResponse } from "@/lib/grc-mock-data";

export const API_BASE_URL = "/api/v1";

/** Query parameters of `GET /instances`. */
export type ListInstancesParams = {
  cursor?: string;
  limit?: number;
  q?: string;
  type?: InstanceType;
  owner_id?: Id;
  include?: "instance_summary";
};

/**
 * `GET /instances`
 * The mock applies `q`, `type`, `owner_id` and `include` like the server would; `cursor` and `limit` are ignored.
 */
export async function listInstances(params: ListInstancesParams = {}): Promise<InstancePage> {
  const query = params.q?.trim().toLowerCase();
  const data = apiInstances
    .filter((instance) =>
      (!params.type || instance.type === params.type)
      && (!params.owner_id || instance.owner_id === params.owner_id)
      && (!query || instance.name.toLowerCase().includes(query)),
    )
    .map(({ instance_summary, ...instance }) => (params.include === "instance_summary" ? { ...instance, instance_summary } : instance));
  return { data, page: { next_cursor: null, limit: params.limit ?? 50, total_estimate: data.length } };
}

/** Query parameters of `GET /instances/{instanceId}/instance-controls`. */
export type ListInstanceControlsParams = {
  cursor?: string;
  limit?: number;
  q?: string;
  domain?: string;
  latest_judgment?: LatestJudgment;
};

/** `GET /instances/{instanceId}` */
export async function getInstance(instanceId: InstanceId): Promise<Instance | undefined> {
  return getInstanceResponse(instanceId);
}

/** `GET /instances/{instanceId}/overview` */
export async function getInstanceOverview(instanceId: InstanceId): Promise<InstanceOverview | undefined> {
  return getInstanceOverviewResponse(instanceId);
}

/** `GET /instances/{instanceId}/control-summary` */
export async function getInstanceControlSummary(instanceId: InstanceId): Promise<InstanceControlSummary | undefined> {
  return getInstanceControlSummaryResponse(instanceId);
}

/**
 * `GET /instances/{instanceId}/instance-controls`
 * The mock applies `q`, `domain` and `latest_judgment` like the server would; `cursor` and `limit` are ignored.
 */
export async function listInstanceControls(instanceId: InstanceId, params: ListInstanceControlsParams = {}): Promise<InstanceControlRegister | undefined> {
  const register = getInstanceControlRegisterResponse(instanceId);
  if (!register) return undefined;

  const query = params.q?.trim().toLowerCase();
  const data = register.data.filter((row) =>
    (!params.domain || row.common_control.domain === params.domain)
    && (!params.latest_judgment || row.latest_judgment === params.latest_judgment)
    && (!query || row.common_control.control_key.toLowerCase().includes(query) || row.common_control.title.toLowerCase().includes(query)),
  );
  return { ...register, data, page: { ...register.page, total_estimate: data.length } };
}
