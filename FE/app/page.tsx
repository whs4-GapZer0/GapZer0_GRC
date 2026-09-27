import { AppShell } from "@/components/app-shell";
import { OperationsDashboard } from "@/components/operations-dashboard";

export default function Home() {
  return <AppShell current="overview" title="운영 개요"><OperationsDashboard /></AppShell>;
}
