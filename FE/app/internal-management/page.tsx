import { AppShell } from "@/components/app-shell";
import { InternalManagementPage } from "@/components/internal-management-page";
import { loadEvidenceControlMap, type EvidenceControlMapSnapshot } from "@/lib/evidence-control-map";

const emptyData = (): EvidenceControlMapSnapshot => ({ asOf: new Date().toISOString(), items: [] });

export default async function InternalManagementRoute() {
  let initialData = emptyData();
  let initialError: string | undefined;
  try {
    initialData = await loadEvidenceControlMap();
  } catch {
    initialError = "증적과 통제 항목의 관계를 불러오지 못했습니다. 잠시 후 다시 시도하세요.";
  }

  return <AppShell current="internal-management" title="사내 관리">
    <InternalManagementPage initialData={initialData} initialError={initialError} />
  </AppShell>;
}
