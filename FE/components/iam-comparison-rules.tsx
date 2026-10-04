"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { AlertCircle, Bot, CheckCircle2, Clock3, Link2, ListChecks, Loader2, RefreshCw, RotateCcw } from "lucide-react";

import type { IdentityJoinAccount, IdentityJoinWorkspace } from "@/lib/api-types";
import { getIdentityJoinWorkspace, materializeLiveVerificationSnapshot, saveIdentityJoinPolicy } from "@/lib/grc-api";
import {
  DEFAULT_EXCEPTION_REASON,
  EXCEPTION_DAYS,
  applyDecisions,
  defaultOwner,
  groupAccounts,
  isComplete,
  rulesChanged,
  rulesFrom,
  suggestedDecision,
  type Decision,
  type PersonGroup,
  type RuleDraft,
} from "@/lib/identity-join";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const PROVIDER_LABEL = { aws: "AWS IAM", github: "GitHub" } as const;
const CHIP_LABEL = { aws: "AWS", github: "GitHub" } as const;
const REVIEW_CYCLES = [30, 90, 180] as const;

function formatTime(value: string | null) {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : new Intl.DateTimeFormat("ko-KR", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Seoul" }).format(date);
}

function AccountChips({ accounts }: { accounts: IdentityJoinAccount[] }) {
  return <ul className="flex flex-wrap gap-1.5" aria-label="연결 대상 계정">
    {accounts.map((account) => <li className="inline-flex items-center gap-1.5 rounded-md border bg-background px-2 py-0.5 text-xs" key={account.provider + account.name}>
      <span className="text-muted-foreground">{CHIP_LABEL[account.provider]}</span>
      <span className="font-mono">{account.name}</span>
      {account.judgment === "passed" ? <CheckCircle2 aria-label="통과" className="size-3.5 text-judgment-pass-foreground" /> : null}
      {account.provider === "aws" && !account.has_access ? <span className="text-muted-foreground">로그인 수단 없음</span> : null}
    </li>)}
  </ul>;
}

type BoardProps = {
  workspace: IdentityJoinWorkspace;
  decisions: Record<string, Decision>;
  rules: RuleDraft;
  selected: string[];
  saving: boolean;
  message: { tone: "success" | "error"; text: string } | null;
  onDecide: (key: string, decision: Decision | null) => void;
  onSelect: (keys: string[]) => void;
  onRules: (rules: RuleDraft) => void;
  onApplySuggestions: () => void;
  onExceptSelected: () => void;
  onReset: () => void;
  onSave: () => void;
  onReload: () => void;
};

function DecisionControls({ item, workspace, decision, readOnly, onDecide }: {
  item: PersonGroup;
  workspace: IdentityJoinWorkspace;
  decision: Decision | undefined;
  readOnly: boolean;
  onDecide: (decision: Decision | null) => void;
}) {
  const users = workspace.entra_users;
  const noUsers = users.length === 0;
  const linkTarget = item.suggestion?.action === "link" && item.suggestion.entra_user_id ? item.suggestion.entra_user_id : "";
  const choose = (kind: Decision["kind"]) => onDecide(
    kind === "link" ? { kind, entraUserId: linkTarget }
      : kind === "service" ? { kind, owner: defaultOwner(workspace) }
        : { kind, reason: DEFAULT_EXCEPTION_REASON },
  );
  if (readOnly) return null;
  const option = (kind: Decision["kind"], icon: ReactNode, label: string, disabled = false) =>
    <Button aria-pressed={decision?.kind === kind} disabled={disabled} onClick={() => (decision?.kind === kind ? onDecide(null) : choose(kind))} size="sm" type="button" variant={decision?.kind === kind ? "default" : "outline"}>{icon}{label}</Button>;
  return <div className="flex flex-wrap gap-2" role="group" aria-label={`${item.label} 결정`}>
    {option("link", <Link2 />, "연결", noUsers)}
    {option("service", <Bot />, "서비스 계정", noUsers)}
    {option("exception", <Clock3 />, `예외 ${EXCEPTION_DAYS}일`)}
  </div>;
}

function DecisionDetail({ item, workspace, decision, onDecide }: {
  item: PersonGroup;
  workspace: IdentityJoinWorkspace;
  decision: Decision;
  onDecide: (decision: Decision | null) => void;
}) {
  const users = workspace.entra_users;
  return <div className="space-y-2">
    {decision.kind === "link" || decision.kind === "service" ? <div className="grid max-w-md gap-1.5">
      <Label className="text-xs" htmlFor={`entra-${item.key}`}>{decision.kind === "link" ? `${item.label}의 실제 사용자(Entra)` : "소유자(Entra 사용자)"}</Label>
      <Select onValueChange={(value) => onDecide(decision.kind === "link" ? { kind: "link", entraUserId: value } : { kind: "service", owner: value })} value={(decision.kind === "link" ? decision.entraUserId : decision.owner) || undefined}>
        <SelectTrigger className="w-full" id={`entra-${item.key}`}><SelectValue placeholder="사용자 선택" /></SelectTrigger>
        <SelectContent>{users.map((user) => <SelectItem disabled={!user.enabled && decision.kind === "service"} key={user.id} value={user.id}>{user.label}{user.enabled ? "" : " (비활성)"}</SelectItem>)}</SelectContent>
      </Select>
      {decision.kind === "service" ? <p className="text-xs text-muted-foreground">저장하면 오늘({workspace.today})을 검토일로 기록합니다.</p> : null}
    </div> : null}
    {decision.kind === "exception" ? <div className="grid max-w-md gap-1.5">
      <Label className="text-xs" htmlFor={`reason-${item.key}`}>예외 사유</Label>
      <Input id={`reason-${item.key}`} maxLength={256} onChange={(event) => onDecide({ kind: "exception", reason: event.target.value })} value={decision.reason} />
      <p className="text-xs text-muted-foreground">{EXCEPTION_DAYS}일 뒤 만료되며, 만료되면 다시 실패로 표시됩니다.</p>
    </div> : null}
  </div>;
}

/** Presentational board; all state lives in the container so this renders on the server for tests. */
export function IdentityJoinBoard(props: BoardProps) {
  const { workspace, decisions, rules, selected, saving, message } = props;
  const readOnly = !workspace.permissions.can_execute;
  const { attention, passed, inconclusive } = useMemo(() => groupAccounts(workspace.accounts), [workspace.accounts]);
  const failedAccounts = attention.reduce((total, item) => total + item.pending.length, 0);
  const passedAccounts = workspace.accounts.filter((account) => account.judgment === "passed").length;
  const suggestions = attention.filter((item) => !decisions[item.key] && suggestedDecision(item, workspace));
  const decided = Object.entries(decisions).filter(([key]) => attention.some((item) => item.key === key));
  const incomplete = decided.filter(([, decision]) => !isComplete(decision)).length;
  const changedRules = rulesChanged(rules, rulesFrom(workspace.policy));
  const changeCount = decided.length + (changedRules ? 1 : 0);
  const errors = Object.entries(workspace.source_errors);
  const reasonCounts = new Map<string, number>();
  for (const item of attention) reasonCounts.set(item.reason, (reasonCounts.get(item.reason) ?? 0) + 1);
  const commonReason = [...reasonCounts.entries()].sort((a, b) => b[1] - a[1])[0];
  const sharedReason = commonReason && commonReason[1] > 1 ? commonReason[0] : "";
  const allSelected = attention.length > 0 && selected.length === attention.length;
  const sourceNote = workspace.policy_source === "database"
    ? `저장된 규칙 v${workspace.version}을 쓰고 있습니다. 마지막 저장 ${formatTime(workspace.updated_at)}.`
    : workspace.policy_source === "connector_secret"
      ? "아직 화면에서 저장한 규칙이 없어 커넥터 설정의 규칙으로 판정했습니다. 처음 저장하면 이 화면의 규칙이 우선합니다."
      : "아직 저장된 규칙이 없어 권장 규칙으로 판정했습니다.";

  return <div className="space-y-5">
    <dl className="grid grid-cols-3 gap-2 sm:gap-3" aria-label="대조 요약">
      <div className="rounded-lg border p-3"><dt className="flex items-center gap-1.5 text-xs text-muted-foreground sm:text-sm"><CheckCircle2 aria-hidden="true" className="hidden size-4 text-judgment-pass-foreground sm:block" />통과</dt><dd className="mt-1 text-lg font-semibold tabular-nums sm:text-2xl">{passedAccounts}개</dd></div>
      <div className="rounded-lg border p-3"><dt className="flex items-center gap-1.5 text-xs text-muted-foreground sm:text-sm"><AlertCircle aria-hidden="true" className="hidden size-4 text-destructive sm:block" />확인 필요</dt><dd className="mt-1 text-lg font-semibold tabular-nums sm:text-2xl">{failedAccounts}개</dd><dd className="text-xs text-muted-foreground">{attention.length}명</dd></div>
      <div className="rounded-lg border p-3"><dt className="flex items-center gap-1.5 text-xs text-muted-foreground sm:text-sm"><RefreshCw aria-hidden="true" className="hidden size-4 sm:block" />원천 오류</dt><dd className="mt-1 text-lg font-semibold tabular-nums sm:text-2xl">{errors.length}건</dd></div>
    </dl>

    <p className="text-sm text-muted-foreground">{sourceNote}</p>

    {errors.length ? <Alert variant="destructive"><AlertCircle aria-hidden="true" /><AlertTitle>일부 원천을 읽지 못했습니다</AlertTitle><AlertDescription><ul className="space-y-1">{errors.map(([source, error]) => <li key={source}><span className="font-medium">{source === "entra" ? "Entra ID" : PROVIDER_LABEL[source as "aws" | "github"]}</span> {error}</li>)}</ul></AlertDescription></Alert> : null}
    {workspace.policy_problem ? <Alert variant="destructive"><AlertCircle aria-hidden="true" /><AlertTitle>저장된 규칙을 쓸 수 없습니다</AlertTitle><AlertDescription>{workspace.policy_problem}</AlertDescription></Alert> : null}
    {!workspace.storage_ready ? <Alert><AlertCircle aria-hidden="true" /><AlertTitle>아직 저장할 수 없습니다</AlertTitle><AlertDescription>규칙 저장소(DB migration 0037)가 적용되지 않았습니다. 배포가 끝나면 저장할 수 있습니다.</AlertDescription></Alert> : null}
    {readOnly ? <p className="rounded-md border bg-muted/20 p-3 text-sm">통제 담당자만 결정을 저장할 수 있습니다. 지금은 결과만 볼 수 있습니다.</p> : null}

    <section aria-labelledby="identity-attention-title" className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="font-semibold" id="identity-attention-title">확인이 필요한 사람 {attention.length}명</h3>
        {!readOnly && attention.length ? <div className="flex flex-wrap gap-2">
          {suggestions.length ? <Button onClick={props.onApplySuggestions} size="sm" type="button" variant="secondary"><ListChecks />추천 {suggestions.length}건 적용</Button> : null}
          <Button disabled={!selected.length} onClick={props.onExceptSelected} size="sm" type="button" variant="outline"><Clock3 />선택한 {selected.length}명 예외 {EXCEPTION_DAYS}일</Button>
        </div> : null}
      </div>
      {attention.length === 0 ? <p className="rounded-lg border p-4 text-sm text-muted-foreground">확인할 계정이 없습니다. 모든 계정이 연결됐거나 허용된 예외입니다.</p> : <>
        {sharedReason ? <p className="text-sm text-muted-foreground">공통 사유: {sharedReason}</p> : null}
        {!readOnly ? <label className="flex w-fit items-center gap-2 text-sm"><Checkbox checked={allSelected} onCheckedChange={(checked) => props.onSelect(checked === true ? attention.map((item) => item.key) : [])} />모두 선택{selected.length && !allSelected ? ` (${selected.length}명 선택됨)` : ""}</label> : null}
        <ul className="divide-y rounded-lg border">
          {attention.map((item) => {
            const decision = decisions[item.key];
            const suggestion = !decision ? suggestedDecision(item, workspace) : null;
            return <li className="flex gap-3 p-3 sm:p-4" key={item.key}>
              {!readOnly ? <Checkbox aria-label={`${item.label} 선택`} checked={selected.includes(item.key)} className="mt-1" onCheckedChange={(checked) => props.onSelect(checked === true ? [...selected, item.key] : selected.filter((key) => key !== item.key))} /> : null}
              <div className="min-w-0 flex-1 space-y-2">
                <div className="flex flex-col gap-2 lg:flex-row lg:items-start lg:justify-between">
                  <div className="min-w-0 space-y-1.5">
                    <p className="flex flex-wrap items-center gap-2 font-medium">{item.label}{decision ? <Badge variant="secondary">저장 전</Badge> : null}</p>
                    <AccountChips accounts={item.accounts} />
                  </div>
                  <DecisionControls decision={decision} item={item} onDecide={(next) => props.onDecide(item.key, next)} readOnly={readOnly} workspace={workspace} />
                </div>
                {item.reason !== sharedReason ? <p className="text-sm text-muted-foreground">{item.reason}</p> : null}
                {suggestion && item.suggestion ? <p className="text-sm">추천: {item.suggestion.reason}</p> : null}
                {decision ? <DecisionDetail decision={decision} item={item} onDecide={(next) => props.onDecide(item.key, next)} workspace={workspace} /> : null}
              </div>
            </li>;
          })}
        </ul>
      </>}
    </section>

    {inconclusive.length ? <section aria-labelledby="identity-inconclusive-title" className="space-y-2"><h3 className="font-semibold" id="identity-inconclusive-title">판정하지 못한 계정</h3><ul className="space-y-2">{inconclusive.map((item) => <li className="rounded-lg border p-3" key={item.key}><AccountChips accounts={item.accounts} /><p className="mt-1 text-sm text-muted-foreground">{item.accounts[0].summary}</p></li>)}</ul></section> : null}

    <details className="rounded-lg border">
      <summary className="cursor-pointer px-4 py-3 font-medium">통과한 사람 {passed.length}명</summary>
      <ul className="divide-y border-t">{passed.map((item) => <li className="space-y-1 p-3" key={item.key}><AccountChips accounts={item.accounts} /><p className="text-sm text-muted-foreground">{item.accounts[0].summary}</p></li>)}</ul>
    </details>

    <details className="rounded-lg border">
      <summary className="cursor-pointer px-4 py-3 font-medium">기본 규칙</summary>
      <div className="grid gap-4 border-t p-4 md:grid-cols-2">
        <div className="grid gap-2">
          <Label htmlFor="identity-join-strategy">자동 연결 방식</Label>
          <Select disabled={readOnly} onValueChange={(value) => props.onRules({ ...rules, join_strategy: value as RuleDraft["join_strategy"] })} value={rules.join_strategy}>
            <SelectTrigger className="w-full" id="identity-join-strategy"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="entra-upn-login">로그인이 Entra UPN의 @ 앞부분과 같으면 연결</SelectItem>
              <SelectItem value="entra-email-login">로그인이 Entra 메일·UPN 전체와 같을 때만 연결</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="grid gap-2">
          <Label htmlFor="identity-review-cycle">서비스 계정 검토 주기</Label>
          <Select disabled={readOnly} onValueChange={(value) => props.onRules({ ...rules, max_review_age_days: Number(value) })} value={String(rules.max_review_age_days)}>
            <SelectTrigger className="w-full" id="identity-review-cycle"><SelectValue /></SelectTrigger>
            <SelectContent>{[...new Set([...REVIEW_CYCLES, rules.max_review_age_days])].sort((a, b) => a - b).map((days) => <SelectItem key={days} value={String(days)}>{days}일마다</SelectItem>)}</SelectContent>
          </Select>
        </div>
        <div className="grid gap-2 md:col-span-2">
          <Label htmlFor="identity-service-patterns">서비스 계정으로 볼 이름</Label>
          <Input disabled={readOnly} id="identity-service-patterns" onChange={(event) => props.onRules({ ...rules, service_account_patterns: event.target.value.split(",").map((value) => value.trim()).filter(Boolean) })} value={rules.service_account_patterns.join(", ")} />
          <p className="text-xs text-muted-foreground">쉼표로 구분합니다. * 는 아무 글자나 뜻합니다.</p>
        </div>
      </div>
    </details>

    {message ? <p aria-live="polite" className={message.tone === "error" ? "text-sm text-destructive" : "text-sm"} role="status">{message.text}</p> : null}

    {!readOnly ? <div className="sticky bottom-0 z-10 -mx-6 flex flex-wrap items-center justify-between gap-3 border-t bg-card px-6 py-3">
      <p className="text-sm text-muted-foreground">{changeCount ? `저장 전 변경 ${changeCount}건${incomplete ? `, 사용자를 고르지 않은 결정 ${incomplete}건` : ""}. 저장하면 바로 다시 수집합니다.` : "결정을 고르면 여기서 한 번에 저장합니다."}</p>
      <div className="flex gap-2">
        <Button disabled={!changeCount || saving} onClick={props.onReset} type="button" variant="outline"><RotateCcw />되돌리기</Button>
        <Button disabled={!changeCount || incomplete > 0 || saving || !workspace.storage_ready} onClick={props.onSave} type="button">{saving ? <Loader2 className="animate-spin" /> : <CheckCircle2 />}저장하고 다시 수집</Button>
      </div>
    </div> : <div className="flex justify-end border-t pt-4"><Button onClick={props.onReload} size="sm" type="button" variant="outline"><RefreshCw />다시 읽기</Button></div>}
  </div>;
}

/** IAM-C-01 account matching: real accounts, one decision per person, save then re-collect. */
export function IamComparisonRules({ instanceControlId, onApplied }: { instanceControlId: string; onApplied?: () => void }) {
  const [workspace, setWorkspace] = useState<IdentityJoinWorkspace | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [decisions, setDecisions] = useState<Record<string, Decision>>({});
  const [rules, setRules] = useState<RuleDraft | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<BoardProps["message"]>(null);
  const [reload, setReload] = useState(0);
  const saveKey = useRef<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    getIdentityJoinWorkspace(instanceControlId, controller.signal)
      .then((value) => { setError(null); setWorkspace(value); setRules(rulesFrom(value.policy)); setDecisions({}); setSelected([]); })
      .catch((reason: unknown) => { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : "계정 대조 정보를 불러오지 못했습니다."); });
    return () => controller.abort();
  }, [instanceControlId, reload]);

  const groups = useMemo(() => (workspace ? groupAccounts(workspace.accounts).attention : []), [workspace]);
  const decide = useCallback((key: string, decision: Decision | null) => {
    saveKey.current = null;
    setDecisions((current) => {
      const next = { ...current };
      if (decision) next[key] = decision; else delete next[key];
      return next;
    });
  }, []);

  const save = async () => {
    if (!workspace || !rules) return;
    const chosen = groups.filter((item) => decisions[item.key]).map((item) => ({ accounts: item.pending, decision: decisions[item.key] }));
    const policy = applyDecisions(workspace.policy, rules, chosen, workspace.today);
    saveKey.current ??= crypto.randomUUID();
    setSaving(true);
    setMessage(null);
    try {
      const receipt = await saveIdentityJoinPolicy(instanceControlId, { base_version: workspace.version, policy }, saveKey.current);
      saveKey.current = null;
      let collected = "";
      try {
        const snapshot = await materializeLiveVerificationSnapshot(instanceControlId, crypto.randomUUID());
        collected = snapshot.judgment === "passed" ? " 다시 수집한 결과는 통과입니다." : snapshot.judgment === "failed" ? " 다시 수집한 결과는 실패이며, 남은 계정은 아래에 표시됩니다." : " 다시 수집했지만 아직 평가 불가입니다. 아래 원천 오류를 확인하세요.";
      } catch (reason: unknown) {
        collected = ` 다만 다시 수집하지 못했습니다(${reason instanceof Error ? reason.message : "알 수 없는 오류"}). 다음 일일 수집에서 반영됩니다.`;
      }
      setMessage({ tone: "success", text: `규칙 v${receipt.version}을 저장했습니다.${collected}` });
      onApplied?.();
      setReload((value) => value + 1);
    } catch (reason: unknown) {
      setMessage({ tone: "error", text: reason instanceof Error ? reason.message : "규칙을 저장하지 못했습니다." });
    } finally {
      setSaving(false);
    }
  };

  return <Card aria-label="IAM-C-01 계정 대조" className="min-w-0">
    <CardHeader className="border-b">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <CardTitle>계정 대조</CardTitle>
          <CardDescription className="mt-1 max-w-3xl">AWS IAM과 GitHub 계정이 Entra 사용자와 연결되는지 확인합니다. 사람마다 결정을 한 번 고르고 저장하면 바로 다시 수집합니다.</CardDescription>
        </div>
        {workspace ? <Badge variant="outline">{workspace.policy_source === "database" ? `규칙 v${workspace.version}` : "저장된 규칙 없음"}</Badge> : null}
      </div>
    </CardHeader>
    <CardContent className="pt-6">
      {error ? <Alert variant="destructive"><AlertCircle aria-hidden="true" /><AlertTitle>계정 대조 정보를 불러오지 못했습니다</AlertTitle><AlertDescription className="space-y-2"><p>{error}</p><Button onClick={() => { setError(null); setReload((value) => value + 1); }} size="sm" type="button" variant="outline"><RefreshCw />다시 시도</Button></AlertDescription></Alert>
        : !workspace || !rules ? <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status"><Loader2 className="size-4 animate-spin" />Entra ID, AWS IAM, GitHub 계정을 읽는 중입니다.</p>
          : <IdentityJoinBoard
            decisions={decisions}
            message={message}
            onApplySuggestions={() => setDecisions((current) => {
              const next = { ...current };
              for (const item of groups) {
                const suggestion = next[item.key] ? null : suggestedDecision(item, workspace);
                if (suggestion) next[item.key] = suggestion;
              }
              return next;
            })}
            onDecide={decide}
            onExceptSelected={() => { setDecisions((current) => ({ ...current, ...Object.fromEntries(selected.map((key) => [key, { kind: "exception", reason: DEFAULT_EXCEPTION_REASON } satisfies Decision])) })); setSelected([]); }}
            onReload={() => setReload((value) => value + 1)}
            onReset={() => { setDecisions({}); setRules(rulesFrom(workspace.policy)); setSelected([]); setMessage(null); }}
            onRules={(next) => { saveKey.current = null; setRules(next); }}
            onSave={save}
            onSelect={setSelected}
            rules={rules}
            saving={saving}
            selected={selected}
            workspace={workspace}
          />}
    </CardContent>
  </Card>;
}

