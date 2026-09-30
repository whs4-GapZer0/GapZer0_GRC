"use client";

import { useState } from "react";

import {
  ControlVerificationCycle,
  DomainVerificationDashboard,
  getControlVerificationProfile,
  getManualEvidenceContract,
  type ControlVerificationInput,
} from "@/components/control-verification-dashboard";
import { StatusBadge } from "@/components/status-badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

type TestResultRecord = {
  id: string;
  title: string;
  uploader: string;
  submittedAt: string;
  result: string;
  retest: string;
  rationale: string;
};

// Hybrid controls: the automated comparison rows shown next to the uploaded
// evidence row. Values mirror the control's board in control-verification-dashboard.
const hybridAutomatedRecords: Record<string, TestResultRecord[]> = {
  "AST-C-06": [{
    id: "SCAN-AST-0601",
    title: "EOL 소프트웨어 스캔 대조",
    uploader: "자동 수집",
    submittedAt: "2026-09-27",
    result: "개선 필요",
    retest: "EOL 조치 확인 시 재검증",
    rationale: "openssl 1.1.1이 EOL 상태이며 패치 예정만 등록되어 있습니다.",
  }],
  "AST-E-01": [{
    id: "SYNC-AST-E0101",
    title: "자산대장·AWS 네트워크 구성 대조",
    uploader: "자동 수집",
    submittedAt: "2026-09-27",
    result: "개선 필요",
    retest: "네트워크 구성 변경 시 즉시 재검증",
    rationale: "ec2-batch-worker, s3-backup-bucket 2건이 자산대장 등록 구성과 일치하지 않습니다.",
  }],
};

function manualEvidenceRecord(control: ControlVerificationInput, retest: string): TestResultRecord {
  const contract = getManualEvidenceContract(control);
  return {
    id: `MAN-${control.id}`,
    title: `${control.title} 검토 증적`,
    uploader: "—",
    submittedAt: "—",
    result: "미시험",
    retest,
    rationale: `${contract.sheetOrScope}의 필수 필드와 검토 기준을 업로드 후 실행합니다.`,
  };
}

function existingEvidenceRecordsForControl(control: ControlVerificationInput): TestResultRecord[] {
  const profile = getControlVerificationProfile(control.id);
  if (profile.mode === "manual") return [manualEvidenceRecord(control, "자동 일정 없음")];
  if (profile.mode === "hybrid") return [...(hybridAutomatedRecords[control.id] ?? []), manualEvidenceRecord(control, "자동 대조와 함께 검토")];
  if (control.id === "HRS-C-01") return [{
    id: "SYNC-HRS-0101",
    title: "인사 이벤트·계정 회수 대조",
    uploader: "자동 수집",
    submittedAt: "2026-09-27",
    result: "개선 필요",
    retest: "인사 이벤트 발생 시 재검증",
    rationale: "퇴직자 1명의 Entra 계정이 아직 활성 상태입니다.",
  }];
  if (control.id === "HRS-C-02") return [{
    id: "SYNC-HRS-0201",
    title: "필수 보안교육 이수 현황",
    uploader: "자동 수집",
    submittedAt: "2026-09-27",
    result: "개선 필요",
    retest: "신규 입사 시 재검증",
    rationale: "신규 입사자 1명의 필수 교육 이수 기록이 없습니다.",
  }];

  return [
    {
      id: "SCAN-TVM-2401",
      title: "취약점 Finding 수집",
      uploader: "자동 수집",
      submittedAt: "2026-09-18",
      result: "개선 필요",
      retest: "다음 CI·일일·주간 검사",
      rationale: "Finding ID·자산 ID·탐지 시각·상태 연결을 확인합니다.",
    },
    {
      id: "SCAN-TVM-2402",
      title: "취약점 우선순위 계산",
      uploader: "자동 수집",
      submittedAt: "2026-09-18",
      result: "통과",
      retest: "다음 스캔 후 재계산",
      rationale: "심각도와 자산 맥락을 바탕으로 우선순위를 재계산합니다.",
    },
  ];
}

export function ExistingDomainTestReview({ control }: { control: ControlVerificationInput }) {
  const [notice, setNotice] = useState("");
  const evidenceRecords = existingEvidenceRecordsForControl(control);

  return <>
    {notice ? <div className="operation-notice mb-5 flex items-center gap-2 rounded-lg border px-4 py-3 text-sm" role="status">{notice}</div> : null}
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(19rem,.85fr)] xl:items-stretch">
      <DomainVerificationDashboard control={control} onRecordTest={() => setNotice("시험 결과 기록 초안을 열었습니다.")} />
      <ControlVerificationCycle control={control} />
      <Card className="min-w-0 xl:col-span-2">
        <CardHeader className="border-b">
          <CardTitle>증적별 시험 결과</CardTitle>
          <CardDescription>실패 증적은 재시험으로 이어지고, 제출·검토 상태와 분리해 판정합니다.</CardDescription>
        </CardHeader>
        <CardContent className="divide-y p-0">
          {evidenceRecords.map((record) => <article className="grid gap-3 p-4 md:grid-cols-[minmax(0,1.1fr)_7rem_7rem_8rem_minmax(0,1fr)] md:items-center" key={record.id}>
            <div><p className="font-medium">{record.title}</p><p className="mt-1 text-xs text-muted-foreground">{record.id} · 제출자 {record.uploader}</p></div>
            <p className="text-sm">{record.submittedAt}</p>
            <StatusBadge status={record.result} />
            <p className="text-sm">{record.retest}</p>
            <p className="text-sm leading-6 text-muted-foreground">{record.rationale}</p>
          </article>)}
        </CardContent>
      </Card>
    </div>
  </>;
}
