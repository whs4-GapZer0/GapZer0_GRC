"use client";

import { useId, useState } from "react";
import { AlertTriangle, CheckCircle2, CircleCheck, CircleDot, CircleX, Clock3, Link2, Upload, XCircle } from "lucide-react";

import { ApiProblem, EVIDENCE_API_MODE, type NewFile } from "@/lib/api-evidence-service";
import type { StatusTone } from "@/lib/evidence-display";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";

const toneIcon = { ok: CircleCheck, wait: Clock3, danger: CircleX, neutral: CircleDot } satisfies Record<StatusTone, unknown>;

/** Status chip for evidence states. Colour is never the only signal: icon + label. */
export function EvidenceBadge({ label, tone }: { label: string; tone: StatusTone }) {
  const Icon = toneIcon[tone];
  return <Badge className="evidence-tone" data-tone={tone} variant="outline"><Icon aria-hidden="true" />{label}</Badge>;
}

export function SampleDataBadge() {
  if (EVIDENCE_API_MODE === "live") return null;
  return <Badge variant="outline" className="font-mono text-[0.65rem] tracking-[0.08em]">SAMPLE DATA</Badge>;
}

export type Notice = { kind: "ok" | "error"; message: string } | null;

export function NoticeBar({ notice }: { notice: Notice }) {
  if (!notice) return null;
  const Icon = notice.kind === "ok" ? CheckCircle2 : AlertTriangle;
  return <div className={notice.kind === "ok" ? "operation-notice flex items-center gap-2 rounded-lg border px-4 py-3 text-sm" : "flex items-center gap-2 rounded-lg border border-destructive/40 bg-destructive/5 px-4 py-3 text-sm text-destructive"} role={notice.kind === "ok" ? "status" : "alert"}>
    <Icon className="size-4 shrink-0" aria-hidden="true" />{notice.message}
  </div>;
}

/** Turn any thrown value into a notice; ApiProblem messages come from the server contract. */
export function problemNotice(error: unknown): Notice {
  if (error instanceof ApiProblem) return { kind: "error", message: `${error.message} (${error.status} ${error.code})` };
  return { kind: "error", message: "요청을 처리하지 못했습니다. 잠시 후 다시 시도하세요." };
}

export type SourceValue = { mode: "file"; file: NewFile | null } | { mode: "link"; url: string; file: NewFile | null };

/**
 * File or link input. A link alone is recorded as "원본 미보관"; attaching the original
 * keeps it in storage so the audit bundle can include it.
 */
export function EvidenceSourceFields({ value, onChange }: { value: SourceValue; onChange: (value: SourceValue) => void }) {
  const fileId = useId();
  const urlId = useId();
  const [fileName, setFileName] = useState("");
  const readFile = (list: FileList | null): NewFile | null => {
    const file = list?.[0];
    setFileName(file?.name ?? "");
    // Keep the File itself: live mode uploads its bytes; mock mode only reads name/size/type.
    return file ?? null;
  };

  return <div className="grid gap-3">
    <Tabs value={value.mode} onValueChange={(mode) => onChange(mode === "file" ? { mode: "file", file: value.file } : { mode: "link", url: "", file: value.file })}>
      <TabsList aria-label="제출 방식">
        <TabsTrigger value="file"><Upload aria-hidden="true" /> 파일 업로드</TabsTrigger>
        <TabsTrigger value="link"><Link2 aria-hidden="true" /> 링크 등록</TabsTrigger>
      </TabsList>
    </Tabs>
    {value.mode === "link" ? <div className="grid gap-1.5">
      <Label htmlFor={urlId}>원본 URL</Label>
      <Input id={urlId} inputMode="url" placeholder="https://" value={value.url} onChange={(event) => onChange({ ...value, url: event.target.value })} />
    </div> : null}
    <div className="grid gap-1.5">
      <Label htmlFor={fileId}>{value.mode === "file" ? "증적 파일" : "원본 파일 (선택, 권장)"}</Label>
      <Input id={fileId} type="file" accept=".pdf,.xlsx,.xls,.csv,.docx,.json,.png,.jpg,.zip,.txt" onChange={(event) => onChange({ ...value, file: readFile(event.target.files) })} />
      <p className="text-xs leading-5 text-muted-foreground">
        {value.mode === "file"
          ? "서버가 형식·크기(50MB 이하)를 검사하고 SHA-256을 계산한 뒤 비공개 저장소(S3)에 보관합니다."
          : fileName
            ? "원본 파일이 함께 보관되어 감사 묶음에 포함됩니다."
            : "URL만 등록하면 '원본 미보관'으로 표시되고 감사 묶음 파일에서 제외됩니다."}
      </p>
    </div>
  </div>;
}

export function sourcePayload(value: SourceValue): { file?: NewFile; original_url?: string } {
  if (value.mode === "file") return value.file ? { file: value.file } : {};
  return { original_url: value.url.trim() || undefined, file: value.file ?? undefined };
}

/** Rejection needs a reason; the server returns 422 without one. */
export function RejectDialog({ target, onOpenChange, onSubmit }: { target: { id: string; version_no: number } | null; onOpenChange: (open: boolean) => void; onSubmit: (comment: string) => void }) {
  const [comment, setComment] = useState("");
  return <Dialog open={target !== null} onOpenChange={(open) => { if (!open) setComment(""); onOpenChange(open); }}>
    <DialogContent>
      <DialogHeader><DialogTitle>v{target?.version_no} 반려</DialogTitle><DialogDescription>반려 사유는 필수이며 제출자와 요청 이력에 그대로 남습니다.</DialogDescription></DialogHeader>
      <div className="grid gap-1.5"><Label htmlFor="reject-reason">반려 사유</Label><Textarea id="reject-reason" onChange={(event) => setComment(event.target.value)} placeholder="예: 요청한 8월 자료 대신 7월 자료가 제출되었습니다." rows={4} value={comment} /></div>
      <DialogFooter><Button onClick={() => onOpenChange(false)} type="button" variant="outline">취소</Button><Button disabled={!comment.trim()} onClick={() => { onSubmit(comment); setComment(""); }} type="button" variant="destructive"><XCircle aria-hidden="true" /> 반려</Button></DialogFooter>
    </DialogContent>
  </Dialog>;
}
