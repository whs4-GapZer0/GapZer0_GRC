import { AppShell } from "@/components/app-shell";
import { EvidenceManagementPage } from "@/components/evidence/evidence-management-page";
import { getEvidence, getEvidenceSummary, listEvidence, listEvidenceRequests } from "@/lib/api-evidence-service";
import { apiInstances } from "@/lib/grc-mock-data";

export default async function EvidencePage() {
  const [page, summary, overdue] = await Promise.all([listEvidence(), getEvidenceSummary(), listEvidenceRequests({ due_state: "overdue" })]);
  const initialDetail = page.data[0] ? (await getEvidence(page.data[0].id)) ?? null : null;
  const instances = apiInstances.map(({ id, name }) => ({ id, name }));
  return <AppShell current="evidence" title="증적 관리">
    <EvidenceManagementPage initialDetail={initialDetail} initialItems={page.data} initialOverdue={overdue.data} initialSummary={summary} instances={instances} />
  </AppShell>;
}
