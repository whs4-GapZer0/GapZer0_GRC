import type { InstanceComplianceMetric, InstanceType } from "@/lib/api-types";

export const instanceTypeLabels: Record<InstanceType, string> = {
  legal_entity: "법인",
  business_unit: "사업부",
  system: "시스템",
  service: "서비스",
  data_domain: "데이터 영역",
  location: "사업장",
};

/** Instance registration is currently scoped to these three operational types. */
export const supportedInstanceTypes = ["legal_entity", "system", "service"] as const satisfies readonly InstanceType[];

/** Display-only percentage of a server-computed metric; the numerator and denominator are shown as returned. */
export function compliancePercent({ numerator, denominator }: InstanceComplianceMetric) {
  return denominator === 0 ? 0 : Math.round((numerator / denominator) * 100);
}
