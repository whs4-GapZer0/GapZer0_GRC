import { AppShell } from "@/components/app-shell";
import { EvidenceManagementPage } from "@/components/evidence-management-page";

export default function EvidencePage() {
  return <AppShell current="evidence" title="증적 관리"><EvidenceManagementPage /></AppShell>;
}
