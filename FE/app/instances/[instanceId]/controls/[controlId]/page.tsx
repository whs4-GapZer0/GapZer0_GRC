import { AppShell } from "@/components/app-shell";
import { ControlInstanceDetailPage } from "@/components/control-instance-detail-page";

export default function ControlInstanceDetailRoute() {
  return (
    <AppShell current="instances" title="통제 인스턴스 상세">
      <ControlInstanceDetailPage />
    </AppShell>
  );
}
