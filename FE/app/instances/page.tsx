import { AppShell } from "@/components/app-shell";
import { InstanceListPage } from "@/components/instance-list-page";
export default function InstancesPage() {
  return <AppShell current="instances" title="Instance 목록"><InstanceListPage /></AppShell>;
}
