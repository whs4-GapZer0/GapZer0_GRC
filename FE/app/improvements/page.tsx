import { AppShell } from "@/components/app-shell";
import { ApiImprovementsPage } from "@/components/api-improvements-page";
export default async function ImprovementsPage({ searchParams }: { searchParams: Promise<{ control?: string }> }) {
  const { control = "" } = await searchParams;
  return <AppShell current="improvements" title="개선과제·예외"><ApiImprovementsPage initialControl={control} /></AppShell>;
}
