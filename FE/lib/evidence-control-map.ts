import { EVIDENCE_API_MODE, getEvidence, listEvidence } from "@/lib/api-evidence-service";
import { listAllInstanceControls } from "@/lib/api-instance-service";
import { getInstanceControlRegisterResponse } from "@/lib/grc-mock-data";
import type { EvidenceDetail, EvidenceLibraryItem, EvidenceSourceType, LatestJudgment } from "@/lib/api-types";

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
  sourceType: EvidenceSourceType;
  connector: "mock" | "aws_iam" | "github" | null | undefined;
  classification: "public" | "internal" | "confidential" | "restricted";
  relations: EvidenceControlRelation[];
};

export type EvidenceControlMapSnapshot = {
  asOf: string;
  items: EvidenceControlMapItem[];
};

export type ControlStatus = {
  judgment: EvidenceControlJudgment;
  testedAt: string | null;
};

const PAGE_LIMIT = 100;
const MAX_PAGES = 50;
const DETAIL_CONCURRENCY = 10;
/** Asset key and title given by `verification/snapshots.py` to per-control Test & Review snapshots. */
const SNAPSHOT_ASSET_KEY_PREFIX = "LIVE-VERIFICATION-";
const SNAPSHOT_TITLE_SUFFIX = "자동 Test & Review 스냅샷";
const FILE_EXTENSION = /\.(docx?|xlsx?|pptx?|pdf|csv|json|txt|hwpx?|zip)$/i;

/**
 * Builds a read model for the evidence-first operations screen. Evidence remains the
 * source for its review/validity state; the Instance Control register remains the
 * source for the latest test judgment. Keeping those paths separate avoids treating
 * an accepted file as a passing control.
 */
export async function loadEvidenceControlMap(): Promise<EvidenceControlMapSnapshot> {
  // Snapshots are the newest assets, so they would crowd real evidence out of a single page.
  const library = (await listAllEvidence()).filter((item) => !isTestReviewSnapshot(item));
  const detailResults = await settleWithConcurrency(library, (item) => getEvidence(item.id));
  const details = detailResults.flatMap((result) => result.status === "fulfilled" && result.value ? [result.value] : []);

  if (library.length > 0 && details.length === 0) {
    const firstFailure = detailResults.find((result): result is PromiseRejectedResult => result.status === "rejected");
    throw firstFailure?.reason ?? new Error("증적 연결 정보를 불러오지 못했습니다.");
  }

  const instanceIds = [...new Set(details.flatMap((detail) => detail.usages.map((usage) => usage.instance.id)))];
  const controlStatuses = await loadControlStatuses(instanceIds);

  return { asOf: new Date().toISOString(), items: buildEvidenceControlItems(details, controlStatuses) };
}

/**
 * Per-control Test & Review snapshots belong to each control item's own history,
 * not to the shared evidence list.
 */
export function isTestReviewSnapshot(item: Pick<EvidenceLibraryItem, "asset_key" | "title">): boolean {
  return item.asset_key.startsWith(SNAPSHOT_ASSET_KEY_PREFIX) || item.title.normalize("NFC").trim().endsWith(SNAPSHOT_TITLE_SUFFIX);
}

/** Same document collected per Instance (or re-uploaded) shares one identity on this screen. */
export function evidenceIdentity(title: string): string {
  return title.normalize("NFC").trim().replace(FILE_EXTENSION, "").replace(/\s+/g, " ").toLocaleLowerCase();
}

/**
 * Collapses assets that are the same evidence into one row represented by the most
 * recently submitted asset. Controls from every duplicate are kept so the control
 * table still lists each Instance scope; a control linked to several duplicates is
 * shown once, using the link of the newest asset.
 */
export function buildEvidenceControlItems(details: EvidenceDetail[], controlStatuses: Map<string, ControlStatus>): EvidenceControlMapItem[] {
  const groups = new Map<string, EvidenceDetail[]>();
  for (const detail of details) {
    if (isTestReviewSnapshot(detail)) continue;
    const key = evidenceIdentity(detail.title);
    groups.set(key, [...(groups.get(key) ?? []), detail]);
  }

  return [...groups.values()]
    .map((group) => [...group].sort((left, right) => activityTime(right) - activityTime(left)))
    .sort((left, right) => activityTime(right[0]) - activityTime(left[0]))
    .map((group) => {
      const latest = group[0];
      const relations = new Map<string, EvidenceControlRelation>();
      for (const detail of group) {
        for (const usage of detail.usages) {
          if (relations.has(usage.instance_control_id)) continue;
          const status = controlStatuses.get(usage.instance_control_id) ?? { judgment: "unknown", testedAt: null };
          relations.set(usage.instance_control_id, {
            instanceControlId: usage.instance_control_id,
            instanceId: usage.instance.id,
            instanceName: usage.instance.name,
            controlKey: usage.common_control.control_key,
            controlTitle: usage.common_control.title,
            linkedAt: usage.linked_at,
            linkMode: usage.link_mode,
            ...status,
          });
        }
      }
      return {
        evidenceId: latest.id,
        assetKey: latest.asset_key,
        title: latest.title,
        sourceType: latest.source_type,
        connector: latest.connector,
        classification: latest.classification,
        relations: [...relations.values()].sort((left, right) => left.controlKey.localeCompare(right.controlKey) || left.instanceName.localeCompare(right.instanceName, "ko")),
      };
    });
}

function activityTime(item: EvidenceLibraryItem): number {
  return Date.parse(item.latest_version?.submitted_at ?? item.created_at) || 0;
}

async function listAllEvidence(): Promise<EvidenceLibraryItem[]> {
  const rows: EvidenceLibraryItem[] = [];
  let cursor: string | undefined;
  for (let page = 0; page < MAX_PAGES; page += 1) {
    const result = await listEvidence({ limit: PAGE_LIMIT, cursor });
    rows.push(...result.data);
    if (!result.page.next_cursor) break;
    cursor = result.page.next_cursor;
  }
  return rows;
}

async function settleWithConcurrency<T, R>(items: T[], task: (item: T) => Promise<R>): Promise<PromiseSettledResult<R>[]> {
  const results: PromiseSettledResult<R>[] = [];
  for (let start = 0; start < items.length; start += DETAIL_CONCURRENCY) {
    results.push(...await Promise.allSettled(items.slice(start, start + DETAIL_CONCURRENCY).map(task)));
  }
  return results;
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
