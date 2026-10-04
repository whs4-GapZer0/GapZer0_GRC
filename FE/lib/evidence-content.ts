import { EVIDENCE_API_MODE, getEvidence } from "@/lib/api-evidence-service";
import type { LiveVerificationObservation } from "@/lib/api-types";
import { evidenceIdentity, type EvidenceControlMapItem } from "@/lib/evidence-control-map";
import { mockLiveObservations } from "@/lib/evidence-mock-data";
import { getInstanceControlVerification } from "@/lib/grc-api";

/** One thing the evidence currently says: an IAM user, a scanned image, a document tab … */
export type EvidenceContentRow = {
  target: string;
  judgment: LiveVerificationObservation["judgment"];
  summary: string;
  observedAt: string;
  source: string;
  controls: { key: string; instanceName: string }[];
  unconnected: boolean;
  simulated: boolean;
};

export type EvidenceFileFacts = {
  fileName: string | null;
  sizeBytes: number | null;
  digest: string | null;
  versionNo: number;
  submittedAt: string;
  sourceGeneratedAt: string | null;
  collectedAt: string | null;
};

export type EvidenceContent = {
  rows: EvidenceContentRow[];
  /** `pending`: no snapshot yet for any linked control; `unavailable`: snapshots could not be read. */
  state: "available" | "pending" | "unavailable";
  latestObservedAt: string | null;
  file: EvidenceFileFacts | null;
};

/** Connector names that a stored asset stands for (the raw credential report is the report the collectors read). */
const SOURCE_ALIASES: Record<string, string[]> = {
  aws_iam: ["AWS IAM Credential Report", "Google Drive personnel · AWS IAM"],
};

const cache = new Map<string, Promise<EvidenceContent>>();

/**
 * What the evidence currently contains, read from the latest Test & Review
 * snapshot of every control that uses it. Nothing is collected: the snapshot
 * is the stored, hash-checked copy of what the provider returned. Rows are
 * merged by target so an IAM user checked by two controls appears once.
 */
export function loadEvidenceContent(item: EvidenceControlMapItem): Promise<EvidenceContent> {
  const key = `${item.evidenceId}:${item.relations.map((relation) => relation.instanceControlId).join(",")}`;
  const cached = cache.get(key);
  if (cached) return cached;
  const promise = readContent(item).catch((error) => {
    cache.delete(key);
    throw error;
  });
  cache.set(key, promise);
  return promise;
}

async function readContent(item: EvidenceControlMapItem): Promise<EvidenceContent> {
  const matches = observationMatcher(item);
  const reads = await Promise.allSettled(item.relations.map(async (relation) => {
    const observations = EVIDENCE_API_MODE === "mock"
      ? { state: "available" as const, rows: mockLiveObservations[relation.instanceControlId] ?? [] }
      : await getInstanceControlVerification(relation.instanceControlId).then((verification) => ({
        state: verification.live_observation_state ?? "unavailable",
        rows: verification.live_observations ?? [],
      }));
    return { relation, ...observations };
  }));

  const merged = new Map<string, EvidenceContentRow>();
  let available = 0, failedReads = 0;
  for (const read of reads) {
    if (read.status === "rejected") { failedReads += 1; continue; }
    if (read.value.state === "available") available += 1;
    for (const observation of read.value.rows.filter(matches)) {
      const id = `${observation.source}\u0000${observation.target}`;
      const control = { key: read.value.relation.controlKey, instanceName: read.value.relation.instanceName };
      const existing = merged.get(id);
      if (existing) {
        if (!existing.controls.some((known) => known.key === control.key && known.instanceName === control.instanceName)) existing.controls.push(control);
        // A target is as bad as its worst check.
        if (rank(observation.judgment) > rank(existing.judgment)) Object.assign(existing, { judgment: observation.judgment, summary: observation.summary });
        if (observation.observed_at > existing.observedAt) existing.observedAt = observation.observed_at;
        continue;
      }
      merged.set(id, {
        target: observation.target,
        judgment: observation.judgment,
        summary: observation.summary,
        observedAt: observation.observed_at,
        source: observation.source,
        controls: [control],
        unconnected: observation.connection_state === "unconnected",
        simulated: observation.simulated === true,
      });
    }
  }
  const rows = [...merged.values()].sort((a, b) => rank(b.judgment) - rank(a.judgment) || a.target.localeCompare(b.target, "ko"));
  const latestObservedAt = rows.reduce<string | null>((latest, row) => (!latest || row.observedAt > latest ? row.observedAt : latest), null);
  const state = available > 0 || rows.length > 0 ? "available" : failedReads > 0 ? "unavailable" : "pending";
  return { rows, state, latestObservedAt, file: item.kind === "evidence" ? await fileFacts(item.evidenceId) : null };
}

function observationMatcher(item: EvidenceControlMapItem): (observation: LiveVerificationObservation) => boolean {
  const identity = evidenceIdentity(item.title);
  const sources = new Set([identity, ...(item.connector ? SOURCE_ALIASES[item.connector] ?? [] : []).map(evidenceIdentity)]);
  return (observation) => {
    if (sources.has(evidenceIdentity(observation.source))) return true;
    // Drive checks name the file in their target or reference ("05_인원·권한_관리대장.xlsx · personnel").
    if (item.kind !== "evidence" || identity.length < 4) return false;
    return evidenceIdentity(observation.target).includes(identity) || evidenceIdentity(observation.reference).includes(identity);
  };
}

function rank(judgment: LiveVerificationObservation["judgment"]): number {
  return judgment === "failed" ? 2 : judgment === "inconclusive" ? 1 : 0;
}

async function fileFacts(evidenceId: string): Promise<EvidenceFileFacts | null> {
  try {
    const detail = await getEvidence(evidenceId);
    const version = detail?.versions[0];
    if (!version) return null;
    return {
      fileName: version.file_name,
      sizeBytes: version.size_bytes,
      digest: version.digest,
      versionNo: version.version_no,
      submittedAt: version.submitted_at,
      sourceGeneratedAt: version.source_generated_at,
      collectedAt: version.collected_at,
    };
  } catch {
    return null;
  }
}
