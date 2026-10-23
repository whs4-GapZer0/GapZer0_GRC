"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle, CircleCheck, CircleDashed, CircleX, ClipboardCopy, CloudCog, Download, ExternalLink, FlaskConical, History,
  Mail, RefreshCw, Save, Search, Wand2,
} from "lucide-react";

import { ConnectionFieldInput, fieldId, type Option } from "@/components/connections/connection-field";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { FieldGroup, FieldLegend, FieldSet } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { Spinner } from "@/components/ui/spinner";
import { Textarea } from "@/components/ui/textarea";
import {
  ConnectionError, discoverOptions, getConnection, roleTemplateHref, saveConnection, testConnection,
  type ConnectionDetail, type ConnectionTest, type SystemId,
} from "@/lib/connections-api";
import { buildDraft, emptyRequired, formatWhen, hasChanges, newIdempotencyKey, parseAppJson, sections, stepTone, type Edits } from "@/lib/connections-model";
import { cn } from "@/lib/utils";
import { StatusPill } from "@/components/connections/status-pill";

const APP_KEYS: Partial<Record<SystemId, { tenant: string; client: string; secret: string }>> = {
  entra: { tenant: "ENTRA_TENANT_ID", client: "ENTRA_CLIENT_ID", secret: "ENTRA_CLIENT_SECRET" },
  azure_backup: { tenant: "AZURE_BACKUP_TENANT_ID", client: "AZURE_BACKUP_CLIENT_ID", secret: "AZURE_BACKUP_CLIENT_SECRET" },
};

const stepIcons = { ok: CircleCheck, warn: AlertTriangle, fail: CircleX, skip: CircleDashed } as const;
const toneClass = {
  pass: "border-judgment-pass-border bg-judgment-pass-background text-judgment-pass-foreground",
  pending: "border-judgment-pending-border bg-judgment-pending-background text-judgment-pending-foreground",
  fail: "border-judgment-fail-border bg-judgment-fail-background text-judgment-fail-foreground",
  neutral: "border-judgment-neutral-border bg-judgment-neutral-background text-judgment-neutral-foreground",
} as const;
const outcomeText = { ok: "모두 통과했어요", warn: "연결은 됐지만 살펴볼 것이 있어요", fail: "연결하지 못했어요" } as const;

function CopyButton({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Button type="button" size="sm" variant="ghost" aria-label={`${label} 복사`} onClick={async () => {
      try { await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1500); } catch { /* clipboard blocked */ }
    }}>
      <ClipboardCopy aria-hidden="true" />{copied ? "복사했어요" : "복사"}
    </Button>
  );
}

function CopyLine({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-xs text-muted-foreground">{label}</span>
      <div className="flex items-center gap-1 rounded-md border bg-muted/50 py-1 pl-3">
        <code className="min-w-0 flex-1 text-xs break-all">{value}</code>
        <CopyButton text={value} label={label} />
      </div>
    </div>
  );
}

type Props = {
  systemId: SystemId | null;
  onClose: () => void;
  onSaved: () => void;
  onOpen: (id: SystemId) => void;
};

export function ConnectionSheet({ systemId, onClose, onSaved, onOpen }: Props) {
  const [detail, setDetail] = useState<ConnectionDetail | null>(null);
  const [loadError, setLoadError] = useState("");
  const [edits, setEdits] = useState<Edits>({});
  const [secretEdits, setSecretEdits] = useState<Edits>({});
  const [clear, setClear] = useState<Set<string>>(new Set());
  const [replacing, setReplacing] = useState<Set<string>>(new Set());
  const [options, setOptions] = useState<Record<string, Option[]>>({});
  const [discovering, setDiscovering] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ tone: "ok" | "error"; text: string; conflict?: boolean } | null>(null);
  const [test, setTest] = useState<ConnectionTest | null>(null);
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [highlight, setHighlight] = useState<string | null>(null);
  const [pasted, setPasted] = useState("");
  const [domain, setDomain] = useState("");
  const idempotency = useRef(newIdempotencyKey());
  const body = useRef<HTMLDivElement>(null);

  const reset = useCallback(() => {
    setEdits({}); setSecretEdits({}); setClear(new Set()); setReplacing(new Set()); setOptions({}); setTest(null); setNotice(null);
    setHighlight(null); setPasted(""); idempotency.current = newIdempotencyKey();
  }, []);

  const load = useCallback(async (id: SystemId, keepEdits = false) => {
    setLoadError("");
    try {
      const next = await getConnection(id);
      setDetail(next);
      if (!keepEdits) reset();
    } catch (error) {
      setLoadError(error instanceof ConnectionError ? error.message : "연결 정보를 불러오지 못했어요.");
    }
  }, [reset]);

  useEffect(() => {
    if (!systemId) return;
    const timer = setTimeout(() => { setDetail(null); void load(systemId); }, 0);
    return () => clearTimeout(timer);
  }, [systemId, load]);

  const fields = useMemo(() => detail?.fields ?? [], [detail]);
  const draft = useMemo(() => buildDraft(fields, edits, secretEdits, clear), [fields, edits, secretEdits, clear]);
  const changed = hasChanges(draft);
  const empty = useMemo(() => emptyRequired(fields, edits, secretEdits, clear), [fields, edits, secretEdits, clear]);
  const grouped = useMemo(() => sections(fields), [fields]);
  const canManage = Boolean(detail?.can_manage);
  const app = systemId ? APP_KEYS[systemId] : undefined;

  useEffect(() => { idempotency.current = newIdempotencyKey(); }, [draft]);

  const setValue = (key: string, value: string) => { setEdits((current) => ({ ...current, [key]: value })); setHighlight(null); };
  const setSecret = (key: string, value: string) => { setSecretEdits((current) => ({ ...current, [key]: value })); setHighlight(null); };
  const toggle = (setter: (update: (current: Set<string>) => Set<string>) => void, key: string) =>
    setter((current) => { const next = new Set(current); if (next.has(key)) next.delete(key); else next.add(key); return next; });

  const focusField = (key: string | null) => {
    if (!key) return;
    setHighlight(key);
    setTimeout(() => document.getElementById(fieldId(key))?.focus(), 0);
  };

  async function runTest() {
    if (!systemId) return;
    setTesting(true); setNotice(null);
    try {
      setTest(await testConnection(systemId, draft));
      body.current?.scrollTo({ top: 0, behavior: "smooth" });
    } catch (error) {
      setNotice({ tone: "error", text: error instanceof ConnectionError ? error.message : "테스트하지 못했어요." });
    } finally {
      setTesting(false);
    }
  }

  async function discover(key: string, list: string) {
    if (!systemId) return;
    setDiscovering(key); setNotice(null);
    try {
      const result = await discoverOptions(systemId, list, draft);
      setOptions((current) => ({ ...current, [key]: result.options }));
    } catch (error) {
      setNotice({ tone: "error", text: error instanceof ConnectionError ? error.message : "목록을 불러오지 못했어요." });
    } finally {
      setDiscovering(null);
    }
  }

  async function findTenant() {
    if (!systemId || !app) return;
    setDiscovering("tenant"); setNotice(null);
    try {
      const result = await discoverOptions(systemId, "tenant_from_domain", draft, domain);
      if (result.options[0]) setValue(app.tenant, result.options[0].value);
    } catch (error) {
      setNotice({ tone: "error", text: error instanceof ConnectionError ? error.message : "조직을 찾지 못했어요." });
    } finally {
      setDiscovering(null);
    }
  }

  function applyPasted() {
    if (!app) return;
    const parsed = parseAppJson(pasted);
    if (!parsed) { setNotice({ tone: "error", text: "JSON을 읽지 못했어요. 명령이 출력한 내용을 그대로 붙여 넣어 주세요." }); return; }
    if (parsed.tenant) setValue(app.tenant, parsed.tenant);
    if (parsed.clientId) setValue(app.client, parsed.clientId);
    if (parsed.secret) { setReplacing((current) => new Set(current).add(app.secret)); setSecret(app.secret, parsed.secret); }
    setPasted("");
    setNotice({ tone: "ok", text: "칸을 채웠어요. 연결 테스트로 확인해 보세요." });
  }

  async function save() {
    if (!systemId || !detail) return;
    setSaving(true); setNotice(null);
    try {
      const result = await saveConnection(systemId, detail.version, draft, idempotency.current);
      setDetail(result.connection);
      const labels = [...result.saved.changed_labels, ...result.saved.cleared_labels.map((label) => `${label}(지움)`)];
      reset();
      setNotice({ tone: "ok", text: labels.length ? `저장했어요: ${labels.join(", ")}. ${result.saved.applies}` : "바뀐 값이 없어요." });
      onSaved();
    } catch (error) {
      const conflict = error instanceof ConnectionError && error.code === "CONNECTION_VERSION_CONFLICT";
      setNotice({ tone: "error", text: error instanceof ConnectionError ? error.message : "저장하지 못했어요.", conflict });
    } finally {
      setSaving(false);
    }
  }

  const fieldProps = (key: string) => {
    const field = fields.find((item) => item.key === key)!;
    return {
      field, canManage, value: edits[key], secret: secretEdits[key], cleared: clear.has(key), replacing: replacing.has(key),
      options: options[key], discovering: discovering === key, highlighted: highlight === key,
      onValue: (value: string) => setValue(key, value), onSecret: (value: string) => setSecret(key, value),
      onReplace: () => { toggle(setReplacing, key); setTimeout(() => document.getElementById(fieldId(key))?.focus(), 0); },
      onClear: () => toggle(setClear, key), onDiscover: () => field.discover && void discover(key, field.discover),
    };
  };

  const pendingNeeds = detail?.needs.filter((need) => need.status.code !== "connected") ?? [];

  return (
    <Sheet open={systemId !== null} onOpenChange={(open) => { if (!open) onClose(); }}>
      <SheetContent className="w-full gap-0 p-0 sm:max-w-2xl">
        <SheetHeader className="border-b px-6 pt-6 pb-4">
          <div className="flex flex-wrap items-center gap-2 pr-8">
            <SheetTitle className="text-lg">{detail?.system.name ?? "연결"}</SheetTitle>
            {detail ? <StatusPill code={detail.system.status.code} label={detail.system.status.label} /> : null}
          </div>
          <SheetDescription>{detail ? `${detail.system.technical} · ${detail.system.summary}` : "불러오는 중이에요."}</SheetDescription>
        </SheetHeader>

        <div ref={body} className="flex-1 overflow-y-auto px-6 py-5" data-testid="connection-sheet-body">
          {loadError ? (
            <Alert variant="destructive"><AlertTitle>불러오지 못했어요</AlertTitle><AlertDescription>{loadError}</AlertDescription></Alert>
          ) : !detail ? (
            <div className="flex flex-col gap-3"><Skeleton className="h-20 w-full" /><Skeleton className="h-10 w-full" /><Skeleton className="h-10 w-full" /></div>
          ) : (
            <div className="flex flex-col gap-6">
              {!canManage ? (
                <Alert><AlertTitle>보기 전용이에요</AlertTitle><AlertDescription>값은 연동 관리자만 보고 바꿀 수 있어요. 무엇이 비어 있는지만 보여 드려요.</AlertDescription></Alert>
              ) : null}
              {test ? (
                <section aria-live="polite" aria-labelledby="connection-test-title" className={cn("flex flex-col gap-3 rounded-lg border p-4", toneClass[stepTone[test.outcome]])}>
                  <div id="connection-test-title" className="text-sm font-semibold">연결 테스트 · {outcomeText[test.outcome]}{test.unsaved ? " (저장 전 값으로)" : ""}</div>
                  <ol className="flex flex-col gap-2">
                    {test.steps.map((step) => {
                      const Icon = stepIcons[step.status];
                      return (
                        <li key={step.id} className="flex gap-2 rounded-md bg-card p-2.5 text-sm text-card-foreground">
                          <Icon className={cn("mt-0.5 size-4 shrink-0", step.status === "ok" ? "text-primary" : step.status === "fail" ? "text-destructive" : "text-muted-foreground")} aria-hidden="true" />
                          <div className="flex min-w-0 flex-col gap-1">
                            <span><strong className="font-semibold">{step.label}</strong> · {step.message}</span>
                            {step.hint ? <span className="text-xs text-muted-foreground">{step.hint}</span> : null}
                            {step.field && fields.some((field) => field.key === step.field) ? (
                              <Button type="button" size="sm" variant="link" className="h-auto w-fit px-0" onClick={() => focusField(step.field)}>
                                &apos;{fields.find((field) => field.key === step.field)?.label}&apos; 칸으로 가기
                              </Button>
                            ) : null}
                          </div>
                        </li>
                      );
                    })}
                  </ol>
                </section>
              ) : null}

              {pendingNeeds.map((need) => (
                <Alert key={need.id}>
                  <AlertTitle>{need.name}을(를) 먼저 연결해요</AlertTitle>
                  <AlertDescription className="flex flex-wrap items-center gap-2">
                    이 연결은 {need.name}의 정보를 함께 읽어요.
                    <Button type="button" size="sm" variant="outline" onClick={() => onOpen(need.id)}>{need.name} 열기</Button>
                  </AlertDescription>
                </Alert>
              ))}

              <section aria-labelledby="connection-prep" className="flex flex-col gap-3">
                <h3 id="connection-prep" className="text-sm font-semibold">준비할 것</h3>
                <ul className="flex list-disc flex-col gap-1.5 pl-5 text-sm">
                  {detail.prerequisites.map((item) => <li key={item}>{item}</li>)}
                </ul>
                {detail.permissions.length ? (
                  <div className="flex flex-col gap-2">
                    <span className="text-xs text-muted-foreground">필요한 권한(모두 읽기 전용)</span>
                    {detail.permissions.map((item) => (
                      <div key={item} className="flex items-start gap-1 rounded-md border bg-muted/50 py-1 pl-3">
                        <code className="min-w-0 flex-1 py-1 text-xs break-all whitespace-pre-wrap">{item}</code>
                        <CopyButton text={item.split("   #")[0]} label="권한" />
                      </div>
                    ))}
                  </div>
                ) : null}
                {detail.docs.map((doc) => (
                  <a key={doc.url} href={doc.url} target="_blank" rel="noreferrer noopener" className="inline-flex w-fit items-center gap-1 text-sm text-primary underline-offset-4 hover:underline">
                    {doc.title}<ExternalLink className="size-3.5" aria-hidden="true" />
                  </a>
                ))}
              </section>

              {detail.google ? (
                <section className="flex flex-col gap-2 rounded-lg border p-4" aria-label="공유할 서비스 계정">
                  <div className="flex items-center gap-2 text-sm font-semibold"><Mail className="size-4" aria-hidden="true" />이 이메일에 폴더를 &apos;뷰어&apos;로 공유해요</div>
                  <CopyLine label="서비스 계정 이메일" value={detail.google.service_account_email} />
                </section>
              ) : null}

              {detail.aws && canManage ? (
                <section className="flex flex-col gap-3 rounded-lg border p-4" aria-labelledby="aws-one-click">
                  <div id="aws-one-click" className="flex items-center gap-2 text-sm font-semibold"><CloudCog className="size-4" aria-hidden="true" />클릭 한 번 역할 만들기</div>
                  {detail.aws.ready ? (
                    <>
                      <ol className="flex list-decimal flex-col gap-1.5 pl-5 text-sm">
                        <li>읽을 AWS 계정에 관리자 권한으로 로그인해 둬요.</li>
                        {detail.aws.quick_create_url
                          ? <li>아래 버튼을 누르고, 열린 화면 맨 아래 &apos;IAM 리소스 생성 확인&apos;을 체크한 뒤 [스택 생성]을 눌러요.</li>
                          : <li>템플릿을 내려받아 CloudFormation에서 [스택 생성] → 파일 업로드로 올려요. 값은 미리 채워져 있어요. CloudShell을 쓰면 아래 명령 한 줄로 끝나요.</li>}
                        <li>만든 계정의 12자리 ID를 아래 &apos;다른 계정 읽기 역할&apos;에 넣고 [연결 테스트]를 눌러요.</li>
                      </ol>
                      <div className="flex flex-wrap gap-2">
                        {detail.aws.quick_create_url ? (
                          <Button asChild><a href={detail.aws.quick_create_url} target="_blank" rel="noreferrer noopener"><ExternalLink aria-hidden="true" />AWS 콘솔에서 역할 만들기</a></Button>
                        ) : (
                          <>
                            <Button asChild><a href={roleTemplateHref} download={detail.aws.template_file}><Download aria-hidden="true" />템플릿 내려받기</a></Button>
                            <Button asChild variant="outline"><a href={detail.aws.console_url} target="_blank" rel="noreferrer noopener"><ExternalLink aria-hidden="true" />CloudFormation 열기</a></Button>
                          </>
                        )}
                      </div>
                      {!detail.aws.quick_create_url && detail.aws.cli_command ? <CopyLine label="CloudShell 명령(템플릿 파일을 올린 뒤)" value={detail.aws.cli_command} /> : null}
                      <Collapsible>
                        <CollapsibleTrigger asChild><Button type="button" variant="link" size="sm" className="h-auto px-0">역할에 들어가는 값 보기</Button></CollapsibleTrigger>
                        <CollapsibleContent className="mt-2 flex flex-col gap-2">
                          <CopyLine label="역할 확인값(External ID)" value={detail.aws.external_id ?? ""} />
                          <CopyLine label="GapZer0 실행 역할" value={detail.aws.trusted_principal ?? ""} />
                        </CollapsibleContent>
                      </Collapsible>
                    </>
                  ) : (
                    <p className="text-sm text-muted-foreground">이 서버에서 GapZer0 실행 역할을 확인하지 못했어요. 배포된 GapZer0에서 열면 버튼이 나와요.</p>
                  )}
                </section>
              ) : null}

              {app && canManage ? (
                <section className="flex flex-col gap-3 rounded-lg border p-4" aria-labelledby="app-paste">
                  <div id="app-paste" className="flex items-center gap-2 text-sm font-semibold"><Wand2 className="size-4" aria-hidden="true" />앱 정보 한 번에 넣기</div>
                  <Label htmlFor="connection-app-json" className="text-xs font-normal text-muted-foreground">앱을 만든 명령이 출력한 JSON을 붙여 넣으면 세 칸이 채워져요.</Label>
                  <Textarea id="connection-app-json" rows={3} className="font-mono text-xs" spellCheck={false} value={pasted}
                    placeholder='{"appId": "…", "password": "…", "tenant": "…"}' onChange={(event) => setPasted(event.target.value)} />
                  <div><Button type="button" size="sm" variant="secondary" onClick={applyPasted} disabled={!pasted.trim()}>칸 채우기</Button></div>
                  <Separator />
                  <Label htmlFor="connection-domain" className="text-xs font-normal text-muted-foreground">조직 ID를 모르면 회사 도메인으로 찾아요.</Label>
                  <div className="flex gap-2">
                    <Input id="connection-domain" value={domain} placeholder="example.com" onChange={(event) => setDomain(event.target.value)} />
                    <Button type="button" variant="secondary" onClick={() => void findTenant()} disabled={!domain.trim() || discovering === "tenant"}>
                      {discovering === "tenant" ? <Spinner /> : <Search aria-hidden="true" />}찾기
                    </Button>
                  </div>
                </section>
              ) : null}

              <FieldSet>
                <FieldLegend>입력할 것</FieldLegend>
                <FieldGroup className="gap-6">
                  {grouped.basic.map((section) => (
                    <div key={section.group || "main"} className="flex flex-col gap-5">
                      {section.group ? <h4 className="text-sm font-semibold text-muted-foreground">{section.group}</h4> : null}
                      {section.fields.map((field) => <ConnectionFieldInput key={field.key} {...fieldProps(field.key)} />)}
                    </div>
                  ))}
                  {fields.filter((field) => field.kind === "generated").map((field) => <ConnectionFieldInput key={field.key} {...fieldProps(field.key)} />)}
                </FieldGroup>
              </FieldSet>

              {grouped.advanced.length ? (
                <Collapsible defaultOpen={grouped.advanced.some((field) => field.configured || field.source === "env")}>
                  <CollapsibleTrigger asChild>
                    <Button type="button" variant="outline" size="sm" className="w-full justify-between">고급 설정 {grouped.advanced.length}개<span aria-hidden="true">▾</span></Button>
                  </CollapsibleTrigger>
                  <CollapsibleContent className="mt-4 flex flex-col gap-5">
                    {grouped.advanced.map((field) => <ConnectionFieldInput key={field.key} {...fieldProps(field.key)} />)}
                  </CollapsibleContent>
                </Collapsible>
              ) : null}
              {grouped.deployment.length ? (
                <div className="flex flex-col gap-3">
                  <span className="text-xs text-muted-foreground">배포할 때 정해지는 값(여기서 바꾸지 않아요)</span>
                  {grouped.deployment.map((field) => <ConnectionFieldInput key={field.key} {...fieldProps(field.key)} />)}
                </div>
              ) : null}

              {detail.controls.length ? (
                <section className="flex flex-col gap-2" aria-labelledby="connection-controls">
                  <h3 id="connection-controls" className="text-sm font-semibold">연결하면 자동으로 확인되는 통제 {detail.controls.length}개</h3>
                  <div className="flex flex-wrap gap-1.5">
                    {detail.controls.map((control) => <Badge key={control.key} variant="outline" title={control.title || undefined}>{control.key}</Badge>)}
                  </div>
                </section>
              ) : null}

              {detail.history.length ? (
                <section className="flex flex-col gap-2" aria-labelledby="connection-history">
                  <h3 id="connection-history" className="flex items-center gap-1.5 text-sm font-semibold"><History className="size-4" aria-hidden="true" />바꾼 기록</h3>
                  <ul className="flex flex-col gap-1.5 text-sm">
                    {detail.history.slice(0, 8).map((item) => (
                      <li key={item.id} className="flex flex-wrap gap-x-2 text-muted-foreground">
                        <span className="tabular-nums">{formatWhen(item.at)}</span><span className="text-foreground">{item.actor}</span>
                        {item.action === "test"
                          ? <span>연결 테스트 · {item.outcome === "ok" ? "통과" : item.outcome === "warn" ? "살펴볼 것 있음" : "실패"}{item.targets.length ? ` · ${item.targets.join(", ")}` : ""}</span>
                          : <span>저장 · {[...item.changed.map((label) => item.hints[label] ? `${label}(${item.hints[label]})` : label), ...item.cleared.map((label) => `${label} 지움`)].join(", ")}</span>}
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}
            </div>
          )}
        </div>

        {detail && canManage ? (
          <SheetFooter className="gap-3 border-t bg-card px-6 py-4">
            {notice ? (
              <Alert variant={notice.tone === "error" ? "destructive" : "default"} role="status">
                <AlertDescription className="flex flex-wrap items-center gap-2">
                  {notice.text}
                  {notice.conflict && systemId ? <Button type="button" size="sm" variant="outline" onClick={() => void load(systemId, true)}><RefreshCw aria-hidden="true" />새로 불러오기</Button> : null}
                </AlertDescription>
              </Alert>
            ) : empty.length && changed ? (
              <p className="text-xs text-muted-foreground">아직 비어 있는 칸: {empty.join(", ")}. 비워 둔 채 저장해도 돼요.</p>
            ) : null}
            <div className="flex flex-wrap items-center justify-end gap-2">
              <span className="mr-auto text-xs text-muted-foreground">
                {detail.store.writable ? "저장하면 다음 수집부터 새 값을 써요." : "이 배포는 저장용 역할이 없어 테스트만 할 수 있어요."}
              </span>
              <Button type="button" variant="outline" onClick={() => void runTest()} disabled={testing || saving}>
                {testing ? <Spinner /> : <FlaskConical aria-hidden="true" />}연결 테스트
              </Button>
              <Button type="button" onClick={() => void save()} disabled={!changed || saving || testing || !detail.store.writable}>
                {saving ? <Spinner /> : <Save aria-hidden="true" />}저장
              </Button>
            </div>
          </SheetFooter>
        ) : null}
      </SheetContent>
    </Sheet>
  );
}
