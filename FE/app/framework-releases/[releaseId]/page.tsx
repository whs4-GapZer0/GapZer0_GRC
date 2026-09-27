import { AppShell } from "@/components/app-shell";
import { FrameworkReleasePage } from "@/components/framework-release-page";

export default async function ReleasePage({ params }: { params: Promise<{ releaseId: string }> }) {
  const { releaseId } = await params;
  return <AppShell current="common-controls" title="프레임워크 카탈로그"><FrameworkReleasePage key={releaseId} releaseId={releaseId} /></AppShell>;
}
