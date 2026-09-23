import { AppShell } from "@/components/app-shell";
import { ControlItemDetailPage } from "@/components/control-item-detail-page";

export default function ControlItemDetailRoute() {
  return (
    <AppShell current="instances" title="통제 항목 상세">
      <ControlItemDetailPage />
    </AppShell>
  );
}
