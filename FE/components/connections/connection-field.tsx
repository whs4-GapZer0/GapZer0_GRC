"use client";

import { KeyRound, ListChecks, Lock, RotateCcw, Trash2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Spinner } from "@/components/ui/spinner";
import { Textarea } from "@/components/ui/textarea";
import type { ConnectionField } from "@/lib/connections-api";
import { listItems, listText, toggleItem } from "@/lib/connections-model";
import { cn } from "@/lib/utils";

export type Option = { value: string; label: string };

type Props = {
  field: ConnectionField;
  canManage: boolean;
  value: string | undefined;
  secret: string | undefined;
  cleared: boolean;
  replacing: boolean;
  options: Option[] | undefined;
  discovering: boolean;
  highlighted: boolean;
  onValue: (value: string) => void;
  onSecret: (value: string) => void;
  onReplace: () => void;
  onClear: () => void;
  onDiscover: () => void;
};

export const fieldId = (key: string) => `connection-field-${key}`;

function placeholderFor(field: ConnectionField): string {
  if (field.default) return `비우면 ${field.default}`;
  if (field.example) return field.example;
  if (field.kind === "list" || field.kind === "csv") return "한 줄에 하나씩 적어요";
  return "";
}

export function ConnectionFieldInput(props: Props) {
  const { field, canManage, cleared, replacing, options, discovering, highlighted } = props;
  const id = fieldId(field.key);
  const shown = props.value ?? (field.kind === "list" || field.kind === "csv" ? listText(field.value ?? "") : field.value ?? "");
  const locked = !field.editable;
  const multi = field.kind === "list" || field.kind === "csv";

  return (
    <Field data-invalid={highlighted || undefined} className={cn("rounded-lg", highlighted && "ring-2 ring-destructive/40 ring-offset-4 ring-offset-background")}>
      <div className="flex flex-wrap items-center gap-2">
        <FieldLabel htmlFor={id} className="text-sm font-semibold">
          {field.label}
          {field.required || field.one_of ? <span className="text-destructive" aria-label="필수">*</span> : null}
        </FieldLabel>
        {field.source === "env" ? <Badge variant="outline" className="gap-1"><Lock aria-hidden="true" />환경변수가 정함</Badge> : null}
        {field.deployment ? <Badge variant="outline">배포 설정</Badge> : null}
        {field.kind === "generated" ? <Badge variant="outline">GapZer0가 만듦</Badge> : null}
        {!canManage && !field.deployment ? <Badge variant={field.configured ? "secondary" : "outline"}>{field.configured ? "설정됨" : "비어 있음"}</Badge> : null}
      </div>

      {!canManage ? null : field.deployment || field.kind === "generated" ? (
        <p className="rounded-md bg-muted px-3 py-2 font-mono text-xs text-muted-foreground break-all">
          {field.value || (field.kind === "generated" ? "역할을 저장하면 함께 저장돼요" : "배포 환경에서 정해요")}
        </p>
      ) : field.source === "env" ? (
        <Input id={id} value={field.kind === "secret" ? "••••••••" : field.value ?? ""} disabled readOnly />
      ) : field.kind === "secret" ? (
        field.configured && !replacing ? (
          <div className="flex flex-wrap items-center gap-2">
            <span className={cn("inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-sm", cleared && "line-through opacity-60")}>
              <KeyRound className="size-4 text-muted-foreground" aria-hidden="true" />설정됨 {field.hint ? <span className="font-mono">{field.hint}</span> : null}
            </span>
            {cleared ? (
              <Button type="button" size="sm" variant="ghost" onClick={props.onClear}><RotateCcw aria-hidden="true" />지우지 않기</Button>
            ) : (
              <>
                <Button type="button" size="sm" variant="outline" onClick={props.onReplace} id={id} aria-label={`${field.label} 바꾸기`}>바꾸기</Button>
                <Button type="button" size="sm" variant="ghost" onClick={props.onClear} aria-label={`${field.label} 지우기`}><Trash2 aria-hidden="true" />지우기</Button>
              </>
            )}
          </div>
        ) : (
          <Input id={id} type="password" autoComplete="new-password" spellCheck={false} value={props.secret ?? ""}
            placeholder="값을 붙여 넣어요" onChange={(event) => props.onSecret(event.target.value)} />
        )
      ) : multi || field.kind === "json" || field.kind === "pem" ? (
        <Textarea id={id} value={shown} rows={field.kind === "pem" || field.kind === "json" ? 4 : 3} spellCheck={false}
          className={cn((field.kind === "pem" || field.kind === "json") && "font-mono text-xs")} placeholder={placeholderFor(field)}
          onChange={(event) => props.onValue(event.target.value)} disabled={locked} />
      ) : (
        <Input id={id} value={shown} inputMode={field.kind === "number" ? "decimal" : undefined} spellCheck={false}
          placeholder={placeholderFor(field)} onChange={(event) => props.onValue(event.target.value)} disabled={locked} />
      )}

      {canManage && field.discover && field.editable ? (
        <div className="flex flex-col gap-2">
          <div>
            <Button type="button" size="sm" variant="secondary" onClick={props.onDiscover} disabled={discovering}>
              {discovering ? <Spinner /> : <ListChecks aria-hidden="true" />}목록에서 고르기
            </Button>
          </div>
          {options && options.length === 0 ? <p className="text-xs text-muted-foreground">고를 항목이 없어요. 연결 테스트로 권한을 먼저 확인해 보세요.</p> : null}
          {options && options.length > 0 && !multi ? (
            <Select value={options.some((option) => option.value === shown) ? shown : undefined} onValueChange={props.onValue}>
              <SelectTrigger className="w-full" aria-label={`${field.label} 고르기`}><SelectValue placeholder={`${options.length}개 중에서 골라요`} /></SelectTrigger>
              <SelectContent>
                {options.map((option) => <SelectItem key={option.value} value={option.value}>{option.label}</SelectItem>)}
              </SelectContent>
            </Select>
          ) : null}
          {options && options.length > 0 && multi ? (
            <div className="grid max-h-52 gap-1.5 overflow-y-auto rounded-md border p-2" role="group" aria-label={`${field.label} 고르기`}>
              {options.map((option) => {
                const checked = listItems(shown).includes(option.value);
                const optionId = `${id}-${option.value}`;
                return (
                  <div key={option.value} className="flex items-center gap-2">
                    <Checkbox id={optionId} checked={checked} onCheckedChange={() => props.onValue(toggleItem(shown, option.value))} />
                    <Label htmlFor={optionId} className="min-w-0 text-sm font-normal break-all">{option.label}</Label>
                  </div>
                );
              })}
            </div>
          ) : null}
        </div>
      ) : null}

      {field.help || (field.source === "env" && canManage) ? (
        <FieldDescription>
          {field.source === "env" ? "환경변수로 정해져 있어 여기서 바꿀 수 없어요. " : ""}{field.help}
        </FieldDescription>
      ) : null}
    </Field>
  );
}
