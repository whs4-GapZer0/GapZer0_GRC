"use client";

import { useEffect, useRef, useState } from "react";
import { Download, LoaderCircle } from "lucide-react";

import { importProwlerEvidence, listProwlerEvidenceVersions } from "@/lib/grc-api";
import type { InstanceControlId, ProwlerEvidenceImportRequest, ProwlerEvidenceVersionOption, ProwlerImportReceipt } from "@/lib/api-types";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";

type RetryState = { fingerprint: string; key: string };

function checkIds(value: string): string[] {
  const ids = [...new Set(value.split(/[\n,]/).map((item) => item.trim()).filter(Boolean))];
  if (!ids.length || ids.length > 25_000 || ids.some((item) => item.length > 2_000)) return [];
  return ids;
}

function formatTime(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? "기록된 증적 버전" : new Intl.DateTimeFormat("ko-KR", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Seoul" }).format(date);
}

function sourceFormatLabel(value: ProwlerImportReceipt["summary"]["source_format"]) {
  return value === "ocsf_json" ? "OCSF JSON" : "Prowler JSON";
}

function ReceiptSummary({ receipt }: { receipt: ProwlerImportReceipt }) {
  const { summary } = receipt;
  return <Card aria-live="polite" className="border-primary/35 bg-primary/5">
    <CardHeader className="gap-1"><CardTitle className="text-base">Prowler 결과를 저장했습니다</CardTitle><CardDescription>불변 증적 기반 시험 결과가 갱신되었습니다. 원본 finding·계정·리소스 정보는 표시하지 않습니다.</CardDescription></CardHeader>
    <CardContent>
      <dl className="grid gap-3 text-sm sm:grid-cols-2 xl:grid-cols-4">
        <div><dt className="text-muted-foreground">형식</dt><dd className="mt-1 font-medium">{sourceFormatLabel(summary.source_format)}</dd></div>
        <div><dt className="text-muted-foreground">검증 finding</dt><dd className="mt-1 font-medium">{summary.finding_count}건</dd></div>
        <div><dt className="text-muted-foreground">시험 결과</dt><dd className="mt-1 font-medium">{summary.materialized_finding_count}건 생성</dd></div>
        <div><dt className="text-muted-foreground">판정</dt><dd className="mt-1 font-medium">통과 {summary.passed_count} · 실패 {summary.failed_count} · 평가 불가 {summary.inconclusive_count}</dd></div>
      </dl>
    </CardContent>
  </Card>;
}

export function ProwlerEvidenceImport({ instanceControlId, onImported, allowedCheckIds = [] }: {
  instanceControlId: InstanceControlId;
  onImported: () => void;
  /** Server revalidates this exact list; this is an operator-facing hint only. */
  allowedCheckIds?: readonly string[];
}) {
  const [versions, setVersions] = useState<ProwlerEvidenceVersionOption[]>([]);
  const [versionsLoading, setVersionsLoading] = useState(true);
  const [versionsUnavailable, setVersionsUnavailable] = useState(false);
  const [sourceVersionId, setSourceVersionId] = useState("");
  const [revisionId, setRevisionId] = useState("");
  const [checkIdText, setCheckIdText] = useState(() => allowedCheckIds.join("\n"));
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [receipt, setReceipt] = useState<ProwlerImportReceipt | null>(null);
  const retry = useRef<RetryState | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    listProwlerEvidenceVersions(instanceControlId, controller.signal)
      .then((items) => {
        if (controller.signal.aborted) return;
        setVersions(items);
        setVersionsUnavailable(false);
      })
      .catch(() => {
        if (controller.signal.aborted) return;
        setVersions([]);
        setVersionsUnavailable(true);
      })
      .finally(() => { if (!controller.signal.aborted) setVersionsLoading(false); });
    return () => controller.abort();
  }, [instanceControlId]);

  const submit = async () => {
    const revision = Number(revisionId);
    const mappedCheckIds = checkIds(checkIdText);
    if (!sourceVersionId) {
      setError("이 통제에 연결되어 저장된 JSON 증적 버전을 선택하세요.");
      return;
    }
    if (!Number.isSafeInteger(revision) || revision <= 0) {
      setError("유효한 시험 정의 revision 번호를 입력하세요.");
      return;
    }
    if (!mappedCheckIds.length) {
      setError("Prowler check ID를 하나 이상 입력하세요.");
      return;
    }
    const body: ProwlerEvidenceImportRequest = {
      source_evidence_version_id: sourceVersionId,
      test_definition_revision_id: revision,
      mapped_check_ids: mappedCheckIds,
    };
    const fingerprint = JSON.stringify({ ...body, mapped_check_ids: [...mappedCheckIds].sort() });

    try {
      const idempotencyKey = retry.current?.fingerprint === fingerprint
        ? retry.current.key
        : crypto.randomUUID();
      retry.current = { fingerprint, key: idempotencyKey };
      setSubmitting(true);
      setError(null);
      const result = await importProwlerEvidence(instanceControlId, body, idempotencyKey);
      setReceipt(result);
      onImported();
    } catch {
      // Do not surface RFC 9457 detail: it may describe authorization or stored evidence state.
      setError("Prowler 결과를 가져오지 못했습니다. 증적 연결, 권한 및 입력 내용을 확인한 뒤 다시 시도하세요.");
    } finally {
      setSubmitting(false);
    }
  };

  return <div className="space-y-4">
    <Card className="min-w-0">
      <CardHeader><CardTitle>Prowler 결과 가져오기</CardTitle><CardDescription>기존 Evidence 업로드 흐름으로 저장되고 이 통제에 연결된 JSON/OCSF 증적 버전만 사용합니다. 증적 버전, 시험 정의 revision ID, 명시적 check ID 목록을 모두 제출하며 이 화면에서는 파일을 업로드하지 않습니다. 서버가 통제별 허용 check를 다시 검증합니다.</CardDescription></CardHeader>
      <CardContent className="grid gap-4">
        <div className="grid gap-1.5">
          <Label htmlFor="prowler-evidence-version">저장된 증적 버전</Label>
          <Select disabled={versionsLoading || versionsUnavailable || versions.length === 0} onValueChange={setSourceVersionId} value={sourceVersionId}>
            <SelectTrigger id="prowler-evidence-version" aria-label="저장된 Prowler 증적 버전"><SelectValue placeholder={versionsLoading ? "연결된 증적 버전을 불러오는 중" : "증적 버전 선택"} /></SelectTrigger>
            <SelectContent>{versions.map((version) => <SelectItem key={version.id} value={version.id}>{version.evidence_title} · v{version.version_no} · {formatTime(version.submitted_at)}</SelectItem>)}</SelectContent>
          </Select>
          {versionsUnavailable ? <p className="text-sm text-destructive">연결된 증적 버전을 불러오지 못했습니다. 잠시 후 다시 시도하세요.</p> : null}
          {!versionsLoading && !versionsUnavailable && versions.length === 0 ? <p className="text-sm text-muted-foreground">이 통제에 연결된 저장 가능한 JSON 증적 버전이 없습니다.</p> : null}
        </div>
        <div className="grid gap-4 md:grid-cols-[minmax(15rem,.7fr)_minmax(0,1.3fr)]">
          <div className="grid gap-1.5"><Label htmlFor="prowler-test-definition-revision">시험 정의 revision ID</Label><Input id="prowler-test-definition-revision" inputMode="numeric" min="1" onChange={(event) => setRevisionId(event.target.value)} placeholder="예: 1" type="number" value={revisionId} /></div>
          <div className="grid gap-1.5"><Label htmlFor="prowler-check-ids">명시적 Prowler check ID</Label><Textarea id="prowler-check-ids" onChange={(event) => setCheckIdText(event.target.value)} placeholder="check-id-1&#10;check-id-2" value={checkIdText} /><p className="text-xs text-muted-foreground">쉼표 또는 줄바꿈으로 구분합니다. 입력한 check만 이 통제의 시험 결과로 생성됩니다.{allowedCheckIds.length ? " 현재 통제의 허용 check가 미리 입력되어 있습니다." : ""}</p></div>
        </div>
        {error ? <p aria-live="polite" className="rounded-md border border-destructive/35 bg-destructive/5 px-3 py-2 text-sm text-destructive">{error}</p> : null}
        <div><Button disabled={submitting || versionsLoading || versionsUnavailable || versions.length === 0} onClick={submit} type="button"><Download aria-hidden="true" /> {submitting ? <><LoaderCircle className="animate-spin" aria-hidden="true" /> 가져오는 중</> : "Prowler 결과 가져오기"}</Button></div>
      </CardContent>
    </Card>
    {receipt ? <ReceiptSummary receipt={receipt} /> : null}
  </div>;
}
