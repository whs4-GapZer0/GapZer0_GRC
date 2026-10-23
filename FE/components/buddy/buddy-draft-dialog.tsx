"use client";

import { useRef, useState, type FormEvent } from "react";
import { Lock } from "lucide-react";
import { FormField } from "@/components/form-field";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Spinner } from "@/components/ui/spinner";
import { Textarea } from "@/components/ui/textarea";
import type { BuddyDraft } from "@/lib/buddy-api";
import { approvedMessage, draftBody, draftLabels } from "@/lib/buddy-model";
import { ApiProblem } from "@/lib/api-problem";
import { post } from "@/lib/grc-api";

export type DraftState = { status: "loading" } | { status: "ready"; draft: BuddyDraft } | { status: "error"; message: string };

function DraftForm({ draft, onClose, onApproved }: { draft: BuddyDraft; onClose: () => void; onApproved: (message: string) => void }) {
  const [values, setValues] = useState<Record<string, string>>(() => Object.fromEntries(draft.fields.map(field => [field.name, field.value])));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  // One Idempotency-Key for the life of this dialog. If an earlier press reached the server but
  // the answer was lost, a retry (edited or not) cannot register a second record.
  const key = useRef<string | null>(null);

  async function approve(event: FormEvent) {
    event.preventDefault();
    setError("");
    let body: Record<string, unknown>;
    try { body = draftBody(draft, values); } catch (cause) { setError((cause as Error).message); return; }
    key.current ??= crypto.randomUUID();
    setBusy(true);
    try {
      await post(draft.request.path, body, key.current);
      window.dispatchEvent(new Event("grc-workflow-changed"));
      onApproved(approvedMessage(draft.kind));
    } catch (cause) {
      const reused = cause instanceof ApiProblem && cause.code === "IDEMPOTENCY_KEY_REUSED";
      setError(reused ? "앞서 누른 승인이 이미 처리됐을 수 있어요. 창을 닫고 목록에서 확인해 주세요."
        : (cause as Error).message || "등록하지 못했어요.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <form id="buddy-draft-form" onSubmit={approve} className="grid gap-4">
        <Alert role="note"><Lock aria-hidden="true" /><AlertDescription>아직 아무것도 바뀌지 않았어요. 확인하고 승인하면 그때 등록돼요.</AlertDescription></Alert>
        <p className="text-sm">{draft.summary}</p>
        <fieldset disabled={busy || !draft.can_execute} className="grid min-w-0 gap-3">
          {draft.fields.map(field => {
            const value = values[field.name] ?? field.value;
            const set = (next: string) => setValues(current => ({ ...current, [field.name]: next }));
            const hintId = field.hint ? `buddy-draft-hint-${field.name}` : undefined;
            const required = field.required_when ? (values[field.required_when.field] ?? "") === field.required_when.value : !field.optional;
            if (field.required_when && !required) return null;
            const rows = field.name === "note" ? 3 : field.name === "description" ? 7 : 4;
            return (
              <div key={field.name} className="grid gap-1.5">
                <FormField label={field.label}>
                  {field.type === "textarea" ? <Textarea rows={rows} maxLength={field.max} value={value} aria-describedby={hintId} aria-required={required || undefined} onChange={event => set(event.target.value)} />
                    : field.type === "select" ? (
                      <NativeSelect value={value} onChange={event => set(event.target.value)}>
                        {field.options?.map(option => <NativeSelectOption key={option.value} value={option.value}>{option.label}</NativeSelectOption>)}
                      </NativeSelect>)
                    : <Input type={field.type === "date" ? "date" : "text"} maxLength={field.max} value={value} aria-describedby={hintId} onChange={event => set(event.target.value)} />}
                </FormField>
                {field.hint && <p id={hintId} className="text-xs text-muted-foreground">{field.hint}</p>}
              </div>
            );
          })}
        </fieldset>
        <div className="text-xs text-muted-foreground">
          <p>담당자: {draft.assignee.display_name}</p>
          {draft.basis.map(line => <p key={line}>초안 근거: {line}</p>)}
        </div>
        {!draft.can_execute && <p role="status" className="text-sm text-judgment-pending-foreground">이 업무의 담당자만 등록할 수 있어요. 초안 내용을 담당자에게 전달해 주세요.</p>}
        {error && <Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>}
      </form>
      <DialogFooter>
        <Button variant="outline" type="button" onClick={onClose} disabled={busy}>닫기</Button>
        <Button type="submit" form="buddy-draft-form" disabled={busy || !draft.can_execute}>{busy ? "등록 중…" : "승인하고 등록"}</Button>
      </DialogFooter>
    </>
  );
}

/**
 * Approval gate: the draft changes nothing until the person presses 승인하고 등록,
 * and then only through the existing write API that checks the assignee itself.
 */
export function BuddyDraftDialog({ state, onClose, onApproved }: { state: DraftState | null; onClose: () => void; onApproved: (message: string) => void }) {
  const draft = state?.status === "ready" ? state.draft : null;
  return (
    <Dialog open={state !== null} onOpenChange={open => { if (!open) onClose(); }}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{draft ? draftLabels[draft.kind] : "초안 준비 중"}</DialogTitle>
          <DialogDescription>
            {draft ? `${draft.control.key} ${draft.control.title} · ${draft.control.instance_name}` : "비서냥이 초안을 만들고 있어요."}
          </DialogDescription>
        </DialogHeader>
        {state?.status === "loading" && <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground"><Spinner className="size-4" aria-label="만드는 중" />기존 기록을 읽어 초안을 만드는 중이에요.</p>}
        {state?.status === "error" && <>
          <Alert variant="destructive"><AlertDescription>{state.message}</AlertDescription></Alert>
          <DialogFooter><Button variant="outline" type="button" onClick={onClose}>닫기</Button></DialogFooter>
        </>}
        {draft && <DraftForm key={`${draft.kind}:${draft.generated_at}`} draft={draft} onClose={onClose} onApproved={onApproved} />}
      </DialogContent>
    </Dialog>
  );
}
