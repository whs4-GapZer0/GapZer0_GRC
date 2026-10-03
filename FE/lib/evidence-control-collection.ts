import { EVIDENCE_API_MODE } from "@/lib/api-evidence-service";
import { getInstanceControlVerification } from "@/lib/grc-api";
import { mockControls } from "@/lib/evidence-mock-data";
import type { EvidenceVerificationResult, InstanceControlVerification, LiveVerificationObservation } from "@/lib/api-types";

export type CollectedControlContent = {
  observationState: NonNullable<InstanceControlVerification["live_observation_state"]>;
  observations: LiveVerificationObservation[];
  evidenceResults: EvidenceVerificationResult[];
};

/**
 * Keeps the evidence-first screen on the same immutable observation data used by
 * the control-item detail. A GET never contacts a provider or creates a snapshot.
 */
export async function getCollectedControlContent(instanceControlId: string, signal?: AbortSignal): Promise<CollectedControlContent> {
  if (EVIDENCE_API_MODE === "mock") return mockCollectedContent(instanceControlId);
  const verification = await getInstanceControlVerification(instanceControlId, signal);
  return {
    observationState: verification.live_observation_state ?? "unavailable",
    observations: verification.live_observations ?? [],
    evidenceResults: verification.evidence_results,
  };
}

function mockCollectedContent(instanceControlId: string): CollectedControlContent {
  if (instanceControlId === mockControls.awsScf01.id) {
    return {
      observationState: "available",
      observations: [{
        source: "AWS S3 API",
        target: "gapzero-audit-evidence-prod",
        reference: "s3://gapzero-audit-evidence-prod",
        observed_at: "2026-09-25T01:00:00Z",
        judgment: "passed",
        summary: "공개 접근 차단과 기본 암호화가 적용되었습니다.",
        simulated: true,
      }],
      evidenceResults: [],
    };
  }
  return { observationState: "not_applicable", observations: [], evidenceResults: [] };
}
