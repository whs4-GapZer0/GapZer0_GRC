"use client";

import { useState } from "react";

import {
  ControlVerificationCycle,
  DomainVerificationDashboard,
  type ControlVerificationInput,
} from "@/components/control-verification-dashboard";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { findCommonControl } from "@/lib/grc-mock-data";

const previewControls: ControlVerificationInput[] = [
  { id: "SCF-C-01", title: "보안 구성 기준 적용", domain: "Secure configuration" },
  { id: "SNS-C-01", title: "네트워크 보안 통제", domain: "System and network security" },
  { id: "IAM-C-02", title: "특권 계정 추가 인증", domain: "Identity and access management" },
  { id: "IAM-E-02", title: "연합 인증 애플리케이션 보호", domain: "Identity and access management" },
  { id: "APP-E-01", title: "애플리케이션 보안 검토", domain: "Application security" },
].map((control) => ({ ...control, summary: findCommonControl(control.id).summary }));

export default function LegacyTestReviewPreviewPage() {
  const [selectedId, setSelectedId] = useState(previewControls[0].id);
  const [recorded, setRecorded] = useState(false);
  const control = previewControls.find((item) => item.id === selectedId) ?? previewControls[0];

  return (
    <main className="min-h-screen bg-muted/20 px-4 py-8 sm:px-8">
      <div className="mx-auto max-w-7xl space-y-6">
        <header className="rounded-xl border border-judgment-pending-border bg-judgment-pending-background p-5 text-judgment-pending-foreground">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline" className="border-judgment-pending-border bg-transparent text-judgment-pending-foreground">LOCAL PREVIEW</Badge>
            <Badge variant="destructive">Mock / static data</Badge>
          </div>
          <h1 className="mt-3 text-xl font-bold">이전 Test &amp; Review 보드 미리보기</h1>
          <p className="mt-2 max-w-3xl text-sm leading-6">
            이 페이지는 교체 전 보드의 고정 샘플 데이터를 그대로 보여 줍니다. 실제 API·AWS·GitHub·Microsoft Graph·Prowler와 연결되지 않으며, 현재 배포 화면이나 통제 판정에는 영향을 주지 않습니다.
          </p>
        </header>

        <section className="rounded-xl border bg-card p-4 shadow-sm">
          <p className="text-sm font-medium">미리볼 통제</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {previewControls.map((item) => (
              <Button
                key={item.id}
                variant={item.id === control.id ? "default" : "outline"}
                onClick={() => {
                  setSelectedId(item.id);
                  setRecorded(false);
                }}
              >
                {item.id}
              </Button>
            ))}
          </div>
          <p className="mt-3 text-sm text-muted-foreground">{control.title} · {control.domain}</p>
        </section>

        {recorded ? <p role="status" className="rounded-lg border border-border bg-accent px-4 py-3 text-sm text-accent-foreground">미리보기에서만 시험 결과 기록 동작을 확인했습니다. 어떤 실제 데이터도 저장하지 않았습니다.</p> : null}

        <section className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
          <DomainVerificationDashboard control={control} onRecordTest={() => setRecorded(true)} />
          <ControlVerificationCycle control={control} />
        </section>
      </div>
    </main>
  );
}
