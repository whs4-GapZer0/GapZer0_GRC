import { AppShell } from "@/components/app-shell";
import { ConnectionsPage } from "@/components/connections/connections-page";

export default function ConnectionsRoute() {
  return <AppShell current="connections" title="연동 설정">
    <ConnectionsPage />
  </AppShell>;
}
