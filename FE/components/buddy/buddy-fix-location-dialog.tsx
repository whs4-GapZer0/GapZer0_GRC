"use client";

import { useRef, useState, type FormEvent } from "react";
import { FormField } from "@/components/form-field";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { BuddyError, fixKinds, saveFixLocation, type BuddyFixLocation, type FixLocationInput } from "@/lib/buddy-api";

const kindLabels: Record<BuddyFixLocation["kind"], string> = {
  iac: "인프라 코드", app_ci: "앱·CI 설정", repo_governance: "저장소 거버넌스", ledger: "관리대장·문서",
  external: "외부 시스템 설정", grc_setting: "GapZer0 연동 설정", procedure: "업무 절차",
};
type PointerType = BuddyFixLocation["pointer"]["type"];
const pointerFor: Record<BuddyFixLocation["kind"], PointerType> = {
  iac: "repo", app_ci: "repo", repo_governance: "repo", ledger: "drive", external: "external", grc_setting: "grc_setting", procedure: "external",
};
const pointerFields: Record<PointerType, { name: string; label: string; max: number; list?: boolean }[]> = {
  repo: [{ name: "path", label: "저장소 안 파일 경로", max: 200 }, { name: "class", label: "클래스(선택)", max: 80 },
    { name: "construct", label: "구성 요소(선택)", max: 120 }, { name: "property", label: "속성(선택)", max: 80 }],
  drive: [{ name: "file", label: "파일 이름", max: 120 }, { name: "tab", label: "탭(선택)", max: 80 }, { name: "columns", label: "열(쉼표로 구분, 선택)", max: 400, list: true }],
  external: [{ name: "system", label: "시스템", max: 60 }, { name: "screen", label: "화면 경로(선택)", max: 160 }, { name: "item", label: "항목(선택)", max: 160 }],
  grc_setting: [{ name: "store", label: "설정 묶음", max: 60 }, { name: "keys", label: "설정 이름(쉼표로 구분)", max: 400, list: true }],
};

export type FixLocationEdit = { mode: "edit"; location: BuddyFixLocation } | { mode: "add" };

function initial(edit: FixLocationEdit) {
  const location = edit.mode === "edit" ? edit.location : null;
  const pointer: Record<string, string> = {};
  for (const [key, value] of Object.entries(location?.pointer ?? {})) {
    if (key !== "type") pointer[key] = Array.isArray(value) ? value.join(", ") : String(value ?? "");
  }
  return {
    kind: location?.kind ?? "external", title: location?.title ?? "", change: location?.change ?? "",
    route: location?.route ?? "", note: location?.note ?? "", pointer,
  };
}

/**
 * The organization's own map of where a control is fixed. Only the control's
 * assignee saves; every save is a new version, so the previous one stays.
 */
export function BuddyFixLocationDialog({ instanceControlId, edit, onClose, onSaved }: {
  instanceControlId: string; edit: FixLocationEdit | null; onClose: () => void; onSaved: (message: string) => void;
}) {
  return (
    <Dialog open={edit !== null} onOpenChange={open => { if (!open) onClose(); }}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-lg">
        {edit && <LocationForm key={edit.mode === "edit" ? `${edit.location.location_key}:${edit.location.version}` : "add"}
          instanceControlId={instanceControlId} edit={edit} onClose={onClose} onSaved={onSaved} />}
      </DialogContent>
    </Dialog>
  );
}

function LocationForm({ instanceControlId, edit, onClose, onSaved }: {
  instanceControlId: string; edit: FixLocationEdit; onClose: () => void; onSaved: (message: string) => void;
}) {
  const [values, setValues] = useState(() => initial(edit));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const key = useRef<string | null>(null);
  const location = edit.mode === "edit" ? edit.location : null;
  const pointerType = location?.pointer.type ?? pointerFor[values.kind];

  async function send(body: FixLocationInput, message: string) {
    key.current ??= crypto.randomUUID();
    setBusy(true); setError("");
    try {
      await saveFixLocation(instanceControlId, body, key.current);
      onSaved(message);
    } catch (cause) {
      const conflict = cause instanceof BuddyError && cause.status === 409;
      setError(conflict ? "그사이 다른 사람이 고쳤어요. 창을 닫으면 최신 내용을 다시 불러올게요." : (cause as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const pointer: Record<string, string | string[]> = { type: pointerType };
    for (const field of pointerFields[pointerType]) {
      const raw = (values.pointer[field.name] ?? "").trim();
      if (!raw) continue;
      pointer[field.name] = field.list ? raw.split(",").map(part => part.trim()).filter(Boolean).slice(0, field.name === "columns" ? 8 : 12) : raw;
    }
    if (!values.title.trim() || !values.change.trim()) { setError("이름과 바꿀 내용을 적어 주세요."); return; }
    const body: FixLocationInput = {
      base_version: location?.version ?? 0, kind: values.kind, title: values.title.trim(), change: values.change.trim(), pointer,
      ...(location ? { location_key: location.location_key, match: location.match ?? {} } : {}),
      ...(values.route.trim() ? { route: values.route.trim() } : {}), ...(values.note.trim() ? { note: values.note.trim() } : {}),
      ...(location?.asset ? { asset: location.asset } : {}),
    };
    void send(body, location ? "고칠 곳을 고쳤어요. 이전 내용은 버전으로 남아요." : "고칠 곳을 추가했어요.");
  }

  function retire() {
    if (!location) return;
    void send({ location_key: location.location_key, base_version: location.version, status: "retired" }, "이 인스턴스에서는 이 고칠 곳을 숨겼어요.");
  }

  const set = (name: string, value: string) => setValues(current => ({ ...current, [name]: value }));
  const setPointer = (name: string, value: string) => setValues(current => ({ ...current, pointer: { ...current.pointer, [name]: value } }));
  return (
    <form onSubmit={submit} className="grid gap-4">
      <DialogHeader>
        <DialogTitle>{location ? "고칠 곳 고치기" : "고칠 곳 추가"}</DialogTitle>
        <DialogDescription>
          {location ? `${location.origin === "default" ? "기본 지도" : `버전 ${location.version}`}를 바탕으로 이 인스턴스의 새 버전을 남겨요.` : "이 통제를 고칠 때 손대는 곳을 우리 조직 기준으로 적어 두세요."}
        </DialogDescription>
      </DialogHeader>
      <fieldset disabled={busy} className="grid min-w-0 gap-3">
        {!location && (
          <FormField label="종류">
            <NativeSelect value={values.kind} onChange={event => set("kind", event.target.value)}>
              {fixKinds.map(kind => <NativeSelectOption key={kind} value={kind}>{kindLabels[kind]}</NativeSelectOption>)}
            </NativeSelect>
          </FormField>
        )}
        <FormField label="이름"><Input maxLength={80} value={values.title} onChange={event => set("title", event.target.value)} /></FormField>
        {pointerFields[pointerType].map(field => (
          <FormField key={field.name} label={field.label}>
            <Input maxLength={field.max} value={values.pointer[field.name] ?? ""} onChange={event => setPointer(field.name, event.target.value)} />
          </FormField>
        ))}
        <FormField label="바꿀 내용"><Textarea rows={3} maxLength={240} value={values.change} onChange={event => set("change", event.target.value)} /></FormField>
        <FormField label="반영 경로(선택)"><Input maxLength={160} placeholder="예: PR → 배포 파이프라인" value={values.route} onChange={event => set("route", event.target.value)} /></FormField>
        <FormField label="메모(선택)"><Input maxLength={240} value={values.note} onChange={event => set("note", event.target.value)} /></FormField>
      </fieldset>
      <p className="text-xs text-muted-foreground">비밀번호, 토큰, 서버 주소는 적지 마세요. 이 지도는 변경 요청 문구에도 들어가요.</p>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      <DialogFooter className="gap-2 sm:justify-between">
        {location ? <Button type="button" variant="ghost" disabled={busy} onClick={retire}>이 인스턴스에서 숨기기</Button> : <span />}
        <div className="flex gap-2">
          <Button type="button" variant="outline" disabled={busy} onClick={onClose}>닫기</Button>
          <Button type="submit" disabled={busy}>{busy ? "저장 중…" : "저장"}</Button>
        </div>
      </DialogFooter>
    </form>
  );
}
