import { EVIDENCE_API_MODE, getEvidence, listEvidence, listEvidenceConnectorSources } from "@/lib/api-evidence-service";
import { listAllInstanceControls } from "@/lib/api-instance-service";
import { getInstanceControlRegisterResponse } from "@/lib/grc-mock-data";
import type { EvidenceConnectorSource, EvidenceDetail, EvidenceLibraryItem, EvidenceSourceType, LatestJudgment } from "@/lib/api-types";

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
  /** Set when the control uses this item through its latest Test & Review snapshot (connector source). */
  collection?: { collectedAt: string | null; connected: boolean };
};

export type EvidenceControlMapItem = {
  /** `evidence`: a stored Evidence Asset. `connector`: a source known only from Test & Review snapshots. */
  kind: "evidence" | "connector";
  evidenceId: string;
  assetKey: string;
  title: string;
  sourceType: EvidenceSourceType;
  connector: "mock" | "aws_iam" | "github" | null | undefined;
  classification: "public" | "internal" | "confidential" | "restricted" | null;
  latestCollectedAt?: string | null;
  relations: EvidenceControlRelation[];
};

export type EvidenceControlMapSnapshot = {
  asOf: string;
  items: EvidenceControlMapItem[];
  notices?: string[];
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
  const [libraryResult, sourcesResult] = await Promise.allSettled([listAllEvidence(), listEvidenceConnectorSources()]);
  if (libraryResult.status === "rejected") throw libraryResult.reason;
  const library = libraryResult.value.filter((item) => !isTestReviewSnapshot(item));
  const connectorSources = sourcesResult.status === "fulfilled" ? sourcesResult.value.data : [];
  const notices = sourcesResult.status === "rejected" ? ["자동 수집 연동 목록을 불러오지 못해 저장된 증적만 표시합니다."] : [];
  const detailResults = await settleWithConcurrency(library, (item) => getEvidence(item.id));
  const details = detailResults.flatMap((result) => result.status === "fulfilled" && result.value ? [result.value] : []);

  if (library.length > 0 && details.length === 0) {
    const firstFailure = detailResults.find((result): result is PromiseRejectedResult => result.status === "rejected");
    throw firstFailure?.reason ?? new Error("증적 연결 정보를 불러오지 못했습니다.");
  }

  const instanceIds = [...new Set([
    ...details.flatMap((detail) => detail.usages.map((usage) => usage.instance.id)),
    ...connectorSources.flatMap((source) => source.usages.map((usage) => usage.instance.id)),
  ])];
  const controlStatuses = await loadControlStatuses(instanceIds);

  return { asOf: new Date().toISOString(), items: buildEvidenceControlItems(details, controlStatuses, connectorSources), notices };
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
 *
 * Connector sources (AWS IAM Credential Report, Trivy …) become their own rows. Once
 * a source is also stored as an Evidence Asset with the same name, its controls are
 * folded into that asset's row instead of being listed twice.
 */
export function buildEvidenceControlItems(
  details: EvidenceDetail[],
  controlStatuses: Map<string, ControlStatus>,
  connectorSources: EvidenceConnectorSource[] = [],
): EvidenceControlMapItem[] {
  const groups = new Map<string, EvidenceDetail[]>();
  for (const detail of details) {
    if (isTestReviewSnapshot(detail)) continue;
    const key = evidenceIdentity(detail.title);
    groups.set(key, [...(groups.get(key) ?? []), detail]);
  }

  const evidenceItems = [...groups.values()]
    .map((group) => [...group].sort((left, right) => activityTime(right) - activityTime(left)))
    .map((group): RankedItem => {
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
        item: {
          kind: "evidence",
          evidenceId: latest.id,
          assetKey: latest.asset_key,
          title: latest.title,
          sourceType: latest.source_type,
          connector: latest.connector,
          classification: latest.classification,
          latestCollectedAt: latest.latest_version?.submitted_at ?? null,
          relations: [...relations.values()],
        },
        activity: activityTime(latest),
      };
    });

  const byIdentity = new Map(evidenceItems.map((entry) => [evidenceIdentity(entry.item.title), entry]));
  const connectorItems: RankedItem[] = [];
  for (const source of connectorSources) {
    const relations = source.usages.map((usage): EvidenceControlRelation => ({
      instanceControlId: usage.instance_control_id,
      instanceId: usage.instance.id,
      instanceName: usage.instance.name,
      controlKey: usage.common_control.control_key,
      controlTitle: usage.common_control.title,
      linkedAt: usage.collected_at ?? "",
      linkMode: "rolling",
      ...(controlStatuses.get(usage.instance_control_id) ?? { judgment: "unknown", testedAt: null }),
      collection: { collectedAt: usage.collected_at, connected: usage.connection_state === "connected" },
    }));
    const stored = byIdentity.get(evidenceIdentity(source.source));
    if (stored) {
      const known = new Set(stored.item.relations.map((relation) => relation.instanceControlId));
      stored.item.relations.push(...relations.filter((relation) => !known.has(relation.instanceControlId)));
      continue;
    }
    connectorItems.push({
      item: {
        kind: "connector",
        evidenceId: `connector:${source.source}`,
        assetKey: "",
        title: source.source,
        sourceType: "connector",
        connector: null,
        classification: null,
        latestCollectedAt: source.latest_collected_at,
        relations,
      },
      activity: Date.parse(source.latest_collected_at ?? "") || 0,
    });
  }

  return [...evidenceItems, ...connectorItems]
    .sort((left, right) => right.activity - left.activity)
    .map(({ item }) => ({
      ...item,
      relations: [...item.relations].sort((left, right) => left.controlKey.localeCompare(right.controlKey) || left.instanceName.localeCompare(right.instanceName, "ko")),
    }));
}

type RankedItem = { item: EvidenceControlMapItem; activity: number };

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
