import { AppShell } from "@/components/app-shell";
import { AuditPackagePage } from "@/components/evidence/audit-package-page";
import { EVIDENCE_API_MODE } from "@/lib/api-evidence-service";
import { allInstances } from "@/lib/api-instance-service";
import { apiInstances } from "@/lib/grc-mock-data";

export default async function AuditPackageRoute() {
  // Live mode needs the real scope IDs; an empty list shows the page with nothing to pick instead of an error screen.
  const instances = EVIDENCE_API_MODE === "live" ? await allInstances().catch(() => []) : apiInstances;
  return <AppShell current="evidence" title="감사 증적 묶음"><AuditPackagePage instances={instances.map(({ id, name }) => ({ id, name }))} /></AppShell>;
}
