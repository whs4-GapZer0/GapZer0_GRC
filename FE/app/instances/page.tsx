import { AppShell } from "@/components/app-shell";
import { InstanceListPage } from "@/components/instance-list-page";

export default function InstancesPage() {
  return <AppShell current="instances" title="인스턴스 목록"><InstanceListPage /></AppShell>;
}
