import { ArrowLeft, ClipboardCheck, FileUp, History, ShieldCheck, TriangleAlert } from "lucide-react";

import { AppShell } from "@/components/app-shell";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { findInstance } from "@/lib/grc-mock-data";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

export default async function ControlInstanceDetailPage({ params }: { params: Promise<{ instanceId: string; controlId: string }> }) {
  const { instanceId, controlId } = await params;
  const instance = findInstance(instanceId);
  const normalizedControl = controlId.toUpperCase().replace(".", "-");

  return (
    <AppShell current="instances" title="통제 인스턴스 상세">
      <PageHeader
        eyebrow="통제 인스턴스 상세"
        title={`${normalizedControl} · 전략 결과 검토·방향 조정`}
        description="정보보호 전략·정책, 위험등록부 및 경영진 검토 기록이 정기적으로 확인·갱신되는지 검토합니다."
        actions={<div className="flex flex-wrap gap-2"><Badge variant="secondary">{instance.id}</Badge><Badge variant="outline">{instance.name}</Badge><Button asChild variant="outline"><a href={`/instances/${instance.slug}`}><ArrowLeft aria-hidden="true" /> 인스턴스 관리</a></Button></div>}
      />
      <section className="grid gap-4 md:grid-cols-3" aria-label="통제 상태 요약">
        <Card><CardHeader className="pb-2"><CardDescription>증적</CardDescription><CardTitle>3건 승인됨</CardTitle></CardHeader><CardContent className="text-sm text-muted-foreground">마지막 업로드 2026-09-18 · 김대리</CardContent></Card>
        <Card><CardHeader className="pb-2"><CardDescription>검증</CardDescription><CardTitle>최근 결과 통과</CardTitle></CardHeader><CardContent className="text-sm text-muted-foreground">다음 시험 예정 2026-09-26</CardContent></Card>
        <Card><CardHeader className="pb-2"><CardDescription>개선·예외</CardDescription><CardTitle>검토 필요 1건</CardTitle></CardHeader><CardContent className="text-sm text-muted-foreground">증적 최신성 경고가 연결되어 있습니다.</CardContent></Card>
      </section>
      <Tabs defaultValue="test-review" className="mt-6">
        <TabsList aria-label="통제 인스턴스 운영 탭" variant="line" className="w-full justify-start gap-1 overflow-x-auto rounded-none border-b border-border px-1 scrollbar-none">
          <TabsTrigger value="overview" className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary">개요</TabsTrigger>
          <TabsTrigger value="evidence" className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary">증적</TabsTrigger>
          <TabsTrigger value="test-review" className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary">검증·재시험</TabsTrigger>
          <TabsTrigger value="improvements" className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary">개선·예외</TabsTrigger>
          <TabsTrigger value="history" className="h-10 flex-none px-4 text-muted-foreground data-[state=active]:text-primary after:bottom-[-1px] after:h-0.5 after:bg-primary">이력</TabsTrigger>
        </TabsList>
        <TabsContent value="overview" className="mt-4"><Card><CardHeader><CardTitle>통제 정의</CardTitle><CardDescription>전략 결과 검토와 방향 조정의 운영 기준입니다.</CardDescription></CardHeader><CardContent className="text-sm leading-6">정보보호 전략·정책, 위험 현황 및 성과 지표를 정기 검토하고 승인 기록·후속 조치를 보존합니다.</CardContent></Card></TabsContent>
        <TabsContent value="evidence" className="mt-4"><Card><CardHeader><CardTitle>증적 현황</CardTitle><CardDescription>제출자, 버전, 검증 요청 이력이 연결됩니다.</CardDescription></CardHeader><CardContent><Button type="button"><FileUp aria-hidden="true" /> 증적 업로드</Button></CardContent></Card></TabsContent>
        <TabsContent value="test-review" className="mt-4"><Card><CardHeader><CardTitle>검증과 재시험</CardTitle><CardDescription>증적 검토와 표본 확인으로 운영 효과성을 판정합니다.</CardDescription></CardHeader><CardContent className="grid gap-4 md:grid-cols-2"><div className="rounded-lg border p-4"><p className="text-sm text-muted-foreground">최근 판정</p><div className="mt-2"><StatusBadge status="통과" /></div><p className="mt-3 text-sm">2026-09-18 · 육은서</p></div><div className="rounded-lg border p-4"><p className="text-sm text-muted-foreground">다음 시험</p><p className="mt-2 text-xl font-semibold">2026-09-26</p><p className="mt-3 text-sm">경영진 검토·승인 기록 표본 확인</p></div><Button type="button" variant="outline" className="md:col-span-2"><ClipboardCheck aria-hidden="true" /> 시험 결과 기록</Button></CardContent></Card></TabsContent>
        <TabsContent value="improvements" className="mt-4"><Card><CardHeader><CardTitle>경고와 처리 선택</CardTitle><CardDescription>Fail 또는 Gap은 자동 종결하지 않고 개선과제·예외 중 적합한 처리 흐름을 선택합니다.</CardDescription></CardHeader><CardContent className="flex flex-wrap gap-2"><Button type="button"><TriangleAlert aria-hidden="true" /> 개선과제 등록</Button><Button type="button" variant="outline"><ShieldCheck aria-hidden="true" /> 예외 검토</Button></CardContent></Card></TabsContent>
        <TabsContent value="history" className="mt-4"><Card><CardHeader><CardTitle>변경 이력</CardTitle><CardDescription>증적, 시험, 조치의 감사 가능한 커밋형 기록입니다.</CardDescription></CardHeader><CardContent className="space-y-3 text-sm"><p><History className="mr-2 inline size-4" aria-hidden="true" /><strong>2026-09-18</strong> 증적 v3 승인 · 육은서</p><p><History className="mr-2 inline size-4" aria-hidden="true" /><strong>2026-09-12</strong> 정기 시험 통과</p></CardContent></Card></TabsContent>
      </Tabs>
    </AppShell>
  );
}
