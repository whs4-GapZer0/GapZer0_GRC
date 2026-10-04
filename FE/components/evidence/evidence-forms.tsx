"use client";

import { useEffect, useId, useMemo, useState } from "react";
import { Link2, Search, Send, X } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import type { ActorReference, Classification, InstanceControlId } from "@/lib/api-types";
import { listLinkableControls, type LinkableControl } from "@/lib/api-evidence-service";
import { classificationLabel, endOfLocalDay, startOfLocalDay } from "@/lib/evidence-display";
import { useAssignableActors } from "@/lib/business-permissions";

const PICKER_LIMIT = 60;

/** Loads the linkable Instance Controls once per mounted form. */
export function useLinkableControls(enabled: boolean) {
  const [controls, setControls] = useState<LinkableControl[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!enabled) return;
    let cancelled = false;
    listLinkableControls()
      .then((rows) => {
        if (cancelled) return;
        const executable = rows.filter(row => row.can_execute !== false);
        setControls(executable);
        // Loaded, but the signed-in user is the assignee of none: say so instead of "loading" forever.
        if (executable.length === 0) setError("담당자로 지정된 통제 항목이 없습니다. 통제 항목 상세에서 담당자로 지정받으면 여기에 나타납니다.");
      })
      .catch(() => { if (!cancelled) setError("통제 항목 목록을 불러오지 못했습니다."); });
    return () => { cancelled = true; };
  }, [enabled]);
  return { controls, error };
}

/**
 * Pick one or more Instance Controls. One evidence can serve many controls, so the upload and
 * link forms use `multiple`; a request belongs to exactly one control.
 */
export function ControlPicker({ controls, error, excludeIds = [], label, multiple = true, onChange, value }: {
  controls: LinkableControl[];
  error?: string;
  excludeIds?: InstanceControlId[];
  label: string;
  multiple?: boolean;
  onChange: (ids: InstanceControlId[]) => void;
  value: InstanceControlId[];
}) {
  const id = useId();
  const [scope, setScope] = useState("all");
  const [query, setQuery] = useState("");
  const scopes = useMemo(() => [...new Map(controls.map((control) => [control.instance_id, control.instance_name])).entries()], [controls]);
  const selected = value.map((selectedId) => controls.find((control) => control.id === selectedId)).filter((control): control is LinkableControl => Boolean(control));
  const needle = query.trim().toLocaleLowerCase();
  const matches = controls.filter((control) => !excludeIds.includes(control.id)
    && (scope === "all" || control.instance_id === scope)
    && (!needle || `${control.control_key} ${control.title}`.toLocaleLowerCase().includes(needle)));

  const toggle = (controlId: InstanceControlId) => {
    if (!multiple) return onChange(value.includes(controlId) ? [] : [controlId]);
    onChange(value.includes(controlId) ? value.filter((item) => item !== controlId) : [...value, controlId]);
  };

  return <div className="grid gap-1.5">
    <Label htmlFor={`${id}-search`}>{label}</Label>
    {selected.length > 0 ? <ul aria-label="선택한 통제 항목" className="flex flex-wrap gap-1.5">
      {selected.map((control) => <li key={control.id}>
        <Badge className="h-auto gap-1 py-1 pr-1 font-normal whitespace-normal" variant="secondary">
          <span className="font-mono text-xs">{control.control_key}</span> {control.instance_name}
          <Button aria-label={`${control.control_key} ${control.instance_name} 선택 해제`} className="size-5" onClick={() => toggle(control.id)} size="icon" type="button" variant="ghost"><X aria-hidden="true" /></Button>
        </Badge>
      </li>)}
    </ul> : null}
    <div className="rounded-lg border">
      <div className="flex flex-col gap-2 border-b p-2 sm:flex-row">
        <Select value={scope} onValueChange={setScope}>
          <SelectTrigger aria-label={`${label} 조직 범위`} className="sm:w-40"><SelectValue /></SelectTrigger>
          <SelectContent><SelectItem value="all">조직 범위 전체</SelectItem>{scopes.map(([scopeId, name]) => <SelectItem key={scopeId} value={scopeId}>{name}</SelectItem>)}</SelectContent>
        </Select>
        <div className="relative flex-1"><Search aria-hidden="true" className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" /><Input className="pl-9" id={`${id}-search`} onChange={(event) => setQuery(event.target.value)} placeholder="통제 코드 또는 이름 (예: IAM-C-01)" value={query} /></div>
      </div>
      <ul className="max-h-44 divide-y overflow-y-auto" role="list">
        {matches.slice(0, PICKER_LIMIT).map((control) => {
          const checkboxId = `${id}-${control.id}`;
          return <li key={control.id}>
            <label className="flex cursor-pointer items-start gap-2.5 px-3 py-2 text-sm hover:bg-accent" htmlFor={checkboxId}>
              <Checkbox checked={value.includes(control.id)} className="mt-0.5" id={checkboxId} onCheckedChange={() => toggle(control.id)} />
              <span className="min-w-0"><span className="font-mono text-xs text-muted-foreground">{control.control_key}</span> <span className="font-medium">{control.title}</span><span className="block text-xs text-muted-foreground">{control.instance_name}</span></span>
            </label>
          </li>;
        })}
        {matches.length > PICKER_LIMIT ? <li className="px-3 py-2 text-xs text-muted-foreground">{matches.length - PICKER_LIMIT}개 더 있습니다. 조직 범위나 검색어로 좁히세요.</li> : null}
        {matches.length === 0 ? <li className="px-3 py-5 text-center text-sm text-muted-foreground">{error || (controls.length === 0 ? "통제 항목을 불러오는 중…" : "조건에 맞는 통제 항목이 없습니다.")}</li> : null}
      </ul>
    </div>
  </div>;
}

export function ClassificationSelect({ value, onChange }: { value: Classification; onChange: (value: Classification) => void }) {
  return <div className="grid gap-1.5">
    <Label>보안 등급</Label>
    <Select value={value} onValueChange={(next) => onChange(next as Classification)}>
      <SelectTrigger aria-label="보안 등급" className="w-full"><SelectValue /></SelectTrigger>
      <SelectContent>{(Object.keys(classificationLabel) as Classification[]).map((key) => <SelectItem key={key} value={key}>{classificationLabel[key]}</SelectItem>)}</SelectContent>
    </Select>
  </div>;
}

export function PeriodFields({ idPrefix, start, end, onStart, onEnd }: { idPrefix: string; start: string; end: string; onStart: (value: string) => void; onEnd: (value: string) => void }) {
  return <>
    <div className="grid gap-1.5"><Label htmlFor={`${idPrefix}-period-start`}>대상 기간 시작 (선택)</Label><Input id={`${idPrefix}-period-start`} onChange={(event) => onStart(event.target.value)} type="date" value={start} /></div>
    <div className="grid gap-1.5"><Label htmlFor={`${idPrefix}-period-end`}>대상 기간 끝 (선택)</Label><Input id={`${idPrefix}-period-end`} min={start || undefined} onChange={(event) => onEnd(event.target.value)} type="date" value={end} /></div>
  </>;
}

export type RequestInput = {
  instance_control_id?: InstanceControlId;
  title: string;
  acceptance_criteria: string;
  assignee: ActorReference;
  due_at: string;
  target_period_start: string | null;
  target_period_end: string | null;
};

/**
 * `POST /evidence-requests`. In a control's evidence tab the control is fixed; on the Evidence page
 * (`chooseControl`) the requester picks it, and the assignee defaults to that control's owner.
 */
export function CreateRequestDialog({ chooseControl = false, defaultAssignee, open, onOpenChange, onSubmit }: {
  chooseControl?: boolean;
  defaultAssignee?: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: (input: RequestInput) => void;
}) {
  const { controls, error } = useLinkableControls(open && chooseControl);
  const { actors: assignableActors } = useAssignableActors(open);
  const [controlIds, setControlIds] = useState<InstanceControlId[]>([]);
  const control = controls.find((row) => row.id === controlIds[0]);
  const ownerName = control?.owner_name ?? defaultAssignee;
  const fallback = assignableActors.find((actor) => actor.display_name === ownerName) ?? assignableActors[0];
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [due, setDue] = useState("");
  const [periodStart, setPeriodStart] = useState("");
  const [periodEnd, setPeriodEnd] = useState("");
  const assignee = assignableActors.find((actor) => actor.id === assigneeId) ?? fallback;
  const ready = Boolean(assignee && title.trim() && description.trim() && due && (!chooseControl || control));

  return <Dialog open={open} onOpenChange={onOpenChange}>
    <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-xl">
      <DialogHeader><DialogTitle>증적 요청</DialogTitle><DialogDescription>담당자에게 제출할 자료와 기한을 요청합니다. 담당자 기본값은 통제 항목 담당자이고, 제출 기한은 해당일 23:59 (KST)까지입니다.</DialogDescription></DialogHeader>
      <div className="grid gap-4 py-1">
        {chooseControl ? <ControlPicker controls={controls} error={error} label="요청할 통제 항목 (필수)" multiple={false} onChange={setControlIds} value={controlIds} /> : null}
        <div className="grid gap-1.5"><Label htmlFor="request-title">제목 (필수)</Label><Input id="request-title" onChange={(event) => setTitle(event.target.value)} placeholder="예: 분기 권한 목록" value={title} /></div>
        <div className="grid gap-1.5"><Label htmlFor="request-description">요청 내용 (필수)</Label><Textarea id="request-description" onChange={(event) => setDescription(event.target.value)} placeholder="필수 항목, 서명 여부 등 확인 기준" rows={3} value={description} /></div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="grid gap-1.5"><Label>담당자</Label><Select value={assignee?.id ?? ""} onValueChange={setAssigneeId}><SelectTrigger aria-label="담당자" className="w-full"><SelectValue /></SelectTrigger><SelectContent>{assignableActors.map((actor) => <SelectItem key={actor.id} value={actor.id}>{actor.display_name}{actor.display_name === ownerName ? " · 통제 담당" : ""}</SelectItem>)}</SelectContent></Select></div>
          <div className="grid gap-1.5"><Label htmlFor="request-due">제출 기한 (필수)</Label><Input id="request-due" onChange={(event) => setDue(event.target.value)} type="date" value={due} /></div>
        </div>
        <details className="rounded-lg border px-3 py-2">
          <summary className="cursor-pointer text-sm font-medium">추가 정보 (선택) · 대상 기간</summary>
          <div className="mt-3 grid gap-4 sm:grid-cols-2"><PeriodFields end={periodEnd} idPrefix="request" onEnd={setPeriodEnd} onStart={setPeriodStart} start={periodStart} /></div>
        </details>
      </div>
      <DialogFooter>
        <Button onClick={() => onOpenChange(false)} type="button" variant="outline">취소</Button>
        <Button disabled={!ready} onClick={() => onSubmit({ instance_control_id: control?.id, title, acceptance_criteria: description, assignee: assignee!, due_at: endOfLocalDay(due), target_period_start: periodStart ? startOfLocalDay(periodStart) : null, target_period_end: periodEnd ? endOfLocalDay(periodEnd) : null })} type="button"><Send aria-hidden="true" /> 요청 보내기</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>;
}

/** Link an existing asset to more controls from the Evidence page: the file is not uploaded again. */
export function LinkControlsDialog({ evidenceTitle, linkedIds, open, onOpenChange, onSubmit }: {
  evidenceTitle: string;
  linkedIds: InstanceControlId[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: (ids: InstanceControlId[]) => void;
}) {
  const { controls, error } = useLinkableControls(open);
  const [ids, setIds] = useState<InstanceControlId[]>([]);
  return <Dialog open={open} onOpenChange={(next) => { if (!next) setIds([]); onOpenChange(next); }}>
    <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-xl">
      <DialogHeader><DialogTitle>다른 통제에 연결 · {evidenceTitle}</DialogTitle><DialogDescription>같은 자료를 다시 올리지 않고 여러 통제 항목에서 함께 사용합니다. 이미 연결된 통제는 목록에서 제외됩니다.</DialogDescription></DialogHeader>
      <ControlPicker controls={controls} error={error} excludeIds={linkedIds} label="연결할 통제 항목" onChange={setIds} value={ids} />
      <DialogFooter><Button onClick={() => onOpenChange(false)} type="button" variant="outline">취소</Button><Button disabled={ids.length === 0} onClick={() => onSubmit(ids)} type="button"><Link2 aria-hidden="true" /> {ids.length > 0 ? `${ids.length}개 통제에 연결` : "연결"}</Button></DialogFooter>
    </DialogContent>
  </Dialog>;
}
