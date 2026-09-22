import { AppShell } from "@/components/app-shell";
import { ImprovementExceptionPage } from "@/components/improvement-exception-page";

export default function ImprovementsPage() {
  return <AppShell current="improvements" title="개선·예외"><ImprovementExceptionPage /></AppShell>;
}
