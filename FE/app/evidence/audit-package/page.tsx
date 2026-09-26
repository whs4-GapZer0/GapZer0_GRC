import { AppShell } from "@/components/app-shell";
import { AuditPackagePage } from "@/components/evidence/audit-package-page";
import { apiInstances } from "@/lib/grc-mock-data";

export default function AuditPackageRoute() {
  return <AppShell current="evidence" title="감사 증적 묶음"><AuditPackagePage instances={apiInstances.map(({ id, name }) => ({ id, name }))} /></AppShell>;
}
