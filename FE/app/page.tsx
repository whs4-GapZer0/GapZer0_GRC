import Link from "next/link";
import { ArrowRight, FileCheck2, Layers3, TriangleAlert } from "lucide-react";

import { AppShell } from "@/components/app-shell";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";

const metrics = [
  { label: "적용 통제", value: "418", detail: "4개 조직 범위", icon: Layers3 },
  { label: "증적 확인 대기", value: "24", detail: "7일 이내 만료 7건", icon: FileCheck2 },
  { label: "개선·예외", value: "21", detail: "재시험 대기 3건", icon: TriangleAlert },
];

export default function OverviewPage() {
  return (
    <AppShell current="overview" title="운영 개요">
      <PageHeader
        eyebrow="GRC OPERATIONS"
        title="운영 개요"
        description="조직 범위별 통제 준수, 증적 수명주기와 개선·예외 상태를 한 화면에서 확인합니다."
        actions={<Badge variant="secondary">SAMPLE DATA</Badge>}
      />
      <section className="grid gap-4 lg:grid-cols-[minmax(0,1.35fr)_minmax(20rem,.65fr)]" aria-label="운영 준비 상태">
        <Card className="bg-sidebar text-sidebar-foreground">
          <CardHeader>
            <div>
              <p className="eyebrow text-sidebar-foreground/60">CONTROL COVERAGE</p>
              <CardTitle className="mt-1 text-sidebar-foreground">전체 운영 준비도</CardTitle>
            </div>
            <StatusBadge status="검토 필요" />
          </CardHeader>
          <CardContent className="grid gap-6 md:grid-cols-[10rem_1fr] md:items-center">
            <div>
              <strong className="text-5xl tracking-tight">82%</strong>
              <p className="mt-2 text-sm text-sidebar-foreground/65">적용 통제 기준 준수율</p>
            </div>
            <div>
              <div className="flex justify-between text-sm text-sidebar-foreground/70"><span>목표 90%</span><span>76 / 92 통제</span></div>
              <Progress value={82} className="mt-3" aria-label="전체 운영 준비도 82%" />
              <p className="mt-3 text-sm text-sidebar-foreground/65">증적 확인 대기와 재시험 대기 항목을 우선 처리하면 이번 주 목표에 도달할 수 있습니다.</p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><div><p className="eyebrow">NEXT ACTION</p><CardTitle className="mt-1">우선 조치</CardTitle></div></CardHeader>
          <CardContent className="space-y-3">
            <div className="rounded-lg border border-border bg-muted/40 p-3"><p className="font-medium">만료 임박 예외 3건</p><p className="mt-1 text-sm text-muted-foreground">7일 이내 재검토와 승인자 확인이 필요합니다.</p></div>
            <Button asChild className="w-full"><Link href="/improvements" prefetch={false}>개선·예외 확인 <ArrowRight aria-hidden="true" /></Link></Button>
          </CardContent>
        </Card>
      </section>
      <section className="mt-6 grid gap-4 md:grid-cols-3" aria-label="운영 요약 지표">
        {metrics.map((metric) => {
          const Icon = metric.icon;
          return <Card key={metric.label}><CardContent className="flex items-center gap-4 pt-6"><div className="rounded-lg bg-secondary p-3 text-secondary-foreground"><Icon aria-hidden="true" /></div><div><p className="text-sm text-muted-foreground">{metric.label}</p><p className="text-2xl font-semibold">{metric.value}</p><p className="text-xs text-muted-foreground">{metric.detail}</p></div></CardContent></Card>;
        })}
      </section>
      <section className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card><CardHeader><CardTitle>조직 범위별 준수 현황</CardTitle><CardDescription>적용 통제만을 분모로 계산한 Coverage입니다.</CardDescription></CardHeader><CardContent className="space-y-4">
          {["고객 서비스 A", "해외 법인 C", "본사 보안 플랫폼"].map((name, index) => <div key={name} className="grid grid-cols-[1fr_auto] gap-3"><div><p className="font-medium">{name}</p><Progress value={[68, 41, 93][index]} className="mt-2" aria-label={`${name} 준수율 ${[68, 41, 93][index]}%`} /></div><strong>{[68, 41, 93][index]}%</strong></div>)}
          <Button asChild variant="outline" className="w-full"><Link href="/instances" prefetch={false}>인스턴스 목록 보기</Link></Button>
        </CardContent></Card>
        <Card><CardHeader><CardTitle>최근 운영 이력</CardTitle><CardDescription>증적·시험·조치가 연결된 감사 가능한 변경 기록입니다.</CardDescription></CardHeader><CardContent className="space-y-3 text-sm"><p><strong>증적 v5 등록</strong><span className="ml-2 text-muted-foreground">IAM 자격증명 보고서 · 김대리</span></p><p><strong>시험 Fail 기록</strong><span className="ml-2 text-muted-foreground">접근권한 검토 · 개선 또는 예외 검토 대기</span></p><p><strong>예외 재검토 예정</strong><span className="ml-2 text-muted-foreground">MFA 적용 · CISO · D-5</span></p></CardContent></Card>
      </section>
    </AppShell>
  );
}
