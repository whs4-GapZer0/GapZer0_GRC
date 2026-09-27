import { AppShell } from "@/components/app-shell";
import { LatestFrameworkPage } from "@/components/framework-navigation";

export default function CommonControlsPage() {
  return <AppShell current="common-controls" title="프레임워크 항목"><LatestFrameworkPage /></AppShell>;
}
