import { AppShell } from "@/components/app-shell";
import { CommonControlListPage } from "@/components/common-control-list-page";

export default function CommonControlsPage() {
  return <AppShell current="common-controls" title="Common Control 목록"><CommonControlListPage /></AppShell>;
}
