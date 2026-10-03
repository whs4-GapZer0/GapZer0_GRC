import { EVIDENCE_API_MODE, getEvidence, listEvidence } from "@/lib/api-evidence-service";
import { listAllInstanceControls } from "@/lib/api-instance-service";
import { getInstanceControlRegisterResponse } from "@/lib/grc-mock-data";
import type { EvidenceSourceType, LatestJudgment } from "@/lib/api-types";

export type EvidenceControlJudgment = LatestJudgment | "unknown";

export type EvidenceControlRelation = {
  instanceControlId: string;
  instanceId: string;
  instanceName: string;
  controlKey: string;
  controlTitle: string;
  linkedAt: string;
  linkMode: "rolling" | "snapshot";
  judgment: EvidenceControlJudgment;
  testedAt: string | null;
};

export type EvidenceControlMapItem = {
  evidenceId: string;
  assetKey: string;
  title: string;
  ownerInstanceName: string;
  sourceType: EvidenceSourceType;
  connector: "mock" | "aws_iam" | "github" | null | undefined;
  classification: "public" | "internal" | "confidential" | "restricted";
  relations: EvidenceControlRelation[];
};

export type EvidenceControlMapSnapshot = {
  asOf: string;
  items: EvidenceControlMapItem[];
};

type ControlStatus = {
  judgment: EvidenceControlJudgment;
  testedAt: string | null;
};

/**
 * Builds a read model for the evidence-first operations screen. Evidence remains the
 * source for its review/validity state; the Instance Control register remains the
 * source for the latest test judgment. Keeping those paths separate avoids treating
 * an accepted file as a passing control.
 */
export async function loadEvidenceControlMap(): Promise<EvidenceControlMapSnapshot> {
  const evidencePage = await listEvidence({ limit: 100 });
  const detailResults = await Promise.allSettled(evidencePage.data.map((item) => getEvidence(item.id)));
  const details = detailResults.flatMap((result) => result.status === "fulfilled" && result.value ? [result.value] : []);

  if (evidencePage.data.length > 0 && details.length === 0) {
    const firstFailure = detailResults.find((result): result is PromiseRejectedResult => result.status === "rejected");
    throw firstFailure?.reason ?? new Error("증적 연결 정보를 불러오지 못했습니다.");
  }

  const instanceIds = [...new Set(details.flatMap((detail) => detail.usages.map((usage) => usage.instance.id)))];
  const controlStatuses = await loadControlStatuses(instanceIds);

  return {
    asOf: new Date().toISOString(),
    items: details.map((detail) => ({
      evidenceId: detail.id,
      assetKey: detail.asset_key,
      title: detail.title,
      ownerInstanceName: detail.owner_instance?.name ?? "관리 범위 미지정",
      sourceType: detail.source_type,
      connector: detail.connector,
      classification: detail.classification,
      relations: detail.usages.map((usage) => {
        const status = controlStatuses.get(usage.instance_control_id) ?? { judgment: "unknown", testedAt: null };
        return {
          instanceControlId: usage.instance_control_id,
          instanceId: usage.instance.id,
          instanceName: usage.instance.name,
          controlKey: usage.common_control.control_key,
          controlTitle: usage.common_control.title,
          linkedAt: usage.linked_at,
          linkMode: usage.link_mode,
          ...status,
        };
      }),
    })),
  };
}

async function loadControlStatuses(instanceIds: string[]): Promise<Map<string, ControlStatus>> {
  const statuses = new Map<string, ControlStatus>();

  if (EVIDENCE_API_MODE === "mock") {
    for (const instanceId of instanceIds) {
      for (const row of getInstanceControlRegisterResponse(instanceId)?.data ?? []) {
        statuses.set(row.instance_control_id, { judgment: row.latest_judgment, testedAt: row.latest_tested_at });
      }
    }
    return statuses;
  }

  const registers = await Promise.all(instanceIds.map((instanceId) => listAllInstanceControls(instanceId)));
  for (const register of registers) {
    for (const row of register.data) {
      statuses.set(row.instance_control_id, { judgment: row.latest_judgment, testedAt: row.latest_tested_at });
    }
  }
  return statuses;
}
