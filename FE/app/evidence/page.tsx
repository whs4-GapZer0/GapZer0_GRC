import { AppShell } from "@/components/app-shell";
import { EvidenceManagementPage } from "@/components/evidence/evidence-management-page";
import type { Notice } from "@/components/evidence/evidence-shared";
import { ApiProblem } from "@/lib/api-problem";
import type { EvidenceDetail, EvidenceLibraryItem, EvidenceRequest, EvidenceSummary } from "@/lib/api-types";
import { EVIDENCE_API_MODE, getEvidence, getEvidenceSummary, listEvidence, listEvidenceRequests } from "@/lib/api-evidence-service";
import { apiInstances } from "@/lib/grc-mock-data";

export default async function EvidencePage() {
  let items: EvidenceLibraryItem[] = [];
  let summary: EvidenceSummary = { as_of: new Date().toISOString(), pending_review: 0, expiring_within_7_days: 0, overdue_requests: 0, due_requests: 0, approved_evidence: 0 };
  let overdue: EvidenceRequest[] = [];
  let initialDetail: EvidenceDetail | null = null;
  let initialNotice: Notice = null;
  try {
    const [page, nextSummary, overduePage] = await Promise.all([listEvidence({}), getEvidenceSummary(), listEvidenceRequests({ due_state: "overdue" })]);
    items = page.data;
    summary = nextSummary;
    overdue = overduePage.data;
    // Judgement snapshots are hidden in the list by default, so open the first document instead of one of them.
    const first = items.find((item) => !item.asset_key.startsWith("LIVE-VERIFICATION-")) ?? items[0];
    initialDetail = first ? (await getEvidence(first.id)) ?? null : null;
  } catch (error) {
    // Live mode: render the page with the reason instead of an error screen.
    initialNotice = { kind: "error", message: error instanceof ApiProblem ? `${error.message} (${error.status} ${error.code})` : "증적 데이터를 불러오지 못했습니다." };
  }
  // Live mode lists the scopes that actually own evidence (same IDs as the API); mock uses the demo instances.
  const instances = EVIDENCE_API_MODE === "live"
    ? [...new Map(items.flatMap((item) => item.owner_instance ? [[item.owner_instance.id, item.owner_instance.name] as const] : [])).entries()].map(([id, name]) => ({ id, name }))
    : apiInstances.map(({ id, name }) => ({ id, name }));
  return <AppShell current="evidence" title="증적 관리">
    <EvidenceManagementPage initialDetail={initialDetail} initialItems={items} initialNotice={initialNotice} initialOverdue={overdue} initialSummary={summary} instances={instances} />
  </AppShell>;
}
