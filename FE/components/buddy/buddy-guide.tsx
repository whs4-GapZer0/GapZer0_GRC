"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { ArrowLeft, BookOpen, Check, CircleDot, Copy, ExternalLink, FilePen, Info, MapPin, Pencil, Plus, RefreshCw, Search, Sparkles, X } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Item, ItemActions, ItemContent, ItemDescription, ItemHeader, ItemTitle } from "@/components/ui/item";
import { Label } from "@/components/ui/label";
import { Spinner } from "@/components/ui/spinner";
import { Switch } from "@/components/ui/switch";
import { BuddyReferenceCard } from "@/components/buddy/buddy-reference-card";
import { Code, CodeBlock, Fold, StepText, TermList, ToneBadge } from "@/components/buddy/buddy-ui";
import { BuddyFixLocationDialog, type FixLocationEdit } from "@/components/buddy/buddy-fix-location-dialog";
import {
  fetchGuide, lookupReference, polishGuide, type BuddyDraft, type BuddyGuide as Guide, type BuddyGuideReference,
  type BuddyPolish, type BuddyReference,
} from "@/lib/buddy-api";
import { causeTone, draftActionLabels, pointerText, repoLink, seoulDateTime, stepOriginLabel, verifyLabels } from "@/lib/buddy-model";

type Load = { status: "loading" } | { status: "ready"; guide: Guide } | { status: "error"; message: string };
type PublicId = Extract<BuddyGuideReference, { type: "public_id" }>;

function Section({ title, children, aside }: { title: string; children: ReactNode; aside?: ReactNode }) {
  return (
    <section className="grid gap-2">
      <div className="flex items-center justify-between gap-2">
        <h4 className="text-sm font-bold tracking-tight">{title}</h4>
        {aside}
      </div>
      {children}
    </section>
  );
}

/**
 * 길잡이 for one Instance Control: why it is in this state (from the finding
 * index and workflow records), the steps in order of specificity, where in our
 * infrastructure or process to change, how it gets re-checked, and the pass
 * criteria, then what the GapZer0 Guideline asks for this control. Everything
 * comes from rules, reviewed playbooks and the guideline index; the only AI is
 * the optional plain-words rewording of standard steps.
 */
export function BuddyGuide({ instanceControlId, onDraft, onBack }: {
  instanceControlId: string;
  onDraft: (kind: BuddyDraft["kind"], targetId: string) => void;
  onBack?: () => void;
}) {
  const [load, setLoad] = useState<Load>({ status: "loading" });
  const [plain, setPlain] = useState(false);
  const [polish, setPolish] = useState<BuddyPolish | "loading" | null>(null);
  const [lookups, setLookups] = useState<Record<string, BuddyReference | "loading">>({});
  const [edit, setEdit] = useState<FixLocationEdit | null>(null);
  const [notice, setNotice] = useState("");
  const ticket = useRef(0);
  const heading = useRef<HTMLHeadingElement>(null);
  const focused = useRef(false);

  const reload = useCallback(async () => {
    // The first state is already "loading"; later reloads keep the current guide on screen.
    const mine = ++ticket.current;
    try {
      const guide = await fetchGuide(instanceControlId);
      if (mine === ticket.current) { setLoad({ status: "ready", guide }); setPolish(null); }
    } catch (cause) {
      if (mine === ticket.current) setLoad({ status: "error", message: (cause as Error).message });
    }
  }, [instanceControlId]);

  useEffect(() => {
    const first = window.setTimeout(() => void reload(), 0);
    const onChange = () => void reload();
    window.addEventListener("grc-workflow-changed", onChange);
    return () => { window.clearTimeout(first); ticket.current += 1; window.removeEventListener("grc-workflow-changed", onChange); };
  }, [reload]);

  // Opening a guide moves focus to its title once, so keyboard and screen reader users land in it.
  useEffect(() => {
    if (load.status === "ready" && !focused.current) { focused.current = true; heading.current?.focus(); }
  }, [load.status]);

  async function togglePlain(next: boolean) {
    setPlain(next);
    if (!next || polish) return;
    setPolish("loading");
    try { setPolish(await polishGuide(instanceControlId)); }
    catch (cause) { setPolish(null); setPlain(false); setNotice((cause as Error).message); }
  }

  async function lookup(reference: PublicId) {
    const key = `${reference.kind}:${reference.id}`;
    setLookups(current => ({ ...current, [key]: "loading" }));
    try {
      const result = await lookupReference(reference.kind, reference.id);
      setLookups(current => ({ ...current, [key]: result }));
    } catch (cause) {
      setLookups(current => { const next = { ...current }; delete next[key]; return next; });
      setNotice((cause as Error).message);
    }
  }

  async function copyNote(note: string) {
    try { await navigator.clipboard.writeText(note); setNotice("변경 요청 문구를 복사했어요. 저장소의 변경 요청에 붙여 넣으세요."); }
    catch { setNotice("복사하지 못했어요. 아래 '변경 요청 문구 보기'에서 직접 골라 복사해 주세요."); }
  }

  if (load.status === "loading") return <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground"><Spinner className="size-4" aria-label="불러오는 중" />길잡이를 만들고 있어요.</p>;
  if (load.status === "error") {
    return (
      <div className="grid gap-2">
        {onBack && <Button variant="ghost" size="sm" className="justify-self-start" onClick={onBack}><ArrowLeft aria-hidden="true" />돌아가기</Button>}
        <Alert variant="destructive"><AlertDescription>{load.message}</AlertDescription></Alert>
        <Button variant="outline" size="sm" className="justify-self-start" onClick={() => void reload()}><RefreshCw aria-hidden="true" />다시 불러오기</Button>
      </div>
    );
  }

  const { guide } = load;
  const polished = plain && polish && polish !== "loading" ? new Map(polish.steps.map(step => [step.order, step])) : null;
  const judged = seoulDateTime(guide.status.judged_at);
  const next = seoulDateTime(guide.verify.next_collection_at);
  const isms = guide.references.filter((ref): ref is Extract<BuddyGuideReference, { type: "isms_p" }> => ref.type === "isms_p");
  const publicIds = guide.references.filter((ref): ref is PublicId => ref.type === "public_id");
  const links = guide.references.filter((ref): ref is Extract<BuddyGuideReference, { type: "link" }> => ref.type === "link");
  const usedLocations = new Set(guide.steps.map(step => step.location_key).filter(Boolean));
  const guideline = guide.guideline ?? null;
  const more = [
    { title: "왜 중요한가요", items: guide.why_it_matters ? [guide.why_it_matters] : [] },
    { title: "흔한 원인", items: guide.common_reasons },
    { title: "먼저 갖출 것", items: guide.prerequisites },
    { title: "하지 말 것", items: guide.never },
  ].filter(block => block.items.length);
  const statusTone = guide.status.state === "failed" ? "fail" : guide.status.state === "passed" ? "pass" : "pending";

  return (
    <article className="grid gap-5" aria-labelledby={`buddy-guide-${guide.instance_control_id}`}>
      {onBack && <Button variant="ghost" size="sm" className="-ml-2 justify-self-start" onClick={onBack}><ArrowLeft aria-hidden="true" />돌아가기</Button>}
      <header className="grid gap-2">
        <h3 id={`buddy-guide-${guide.instance_control_id}`} ref={heading} tabIndex={-1} className="text-base font-bold leading-snug tracking-tight outline-none">
          <span className="mr-1.5">{guide.control.key}</span>{guide.control.title}
        </h3>
        <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
          <ToneBadge tone={statusTone}>{guide.status.label}</ToneBadge>
          <span>담당 {guide.status.assignee.display_name}</span>
          {judged && <span>{judged} 판정</span>}
          <span>{guide.control.instance_name}</span>
        </p>
        <p className="rounded-lg bg-muted/60 px-3 py-2 text-sm leading-relaxed">{guide.headline}</p>
        <TermList terms={guide.terms ?? []} />
      </header>

      {guide.problems.length > 0 && (
        <Section title="왜 이런 판정인가요">
          <ul className="grid gap-2">
            {guide.problems.map(problem => {
              const tone = causeTone(problem.cause);
              return (
                <Item asChild key={problem.cause} variant="outline" size="sm"
                  className={`bg-card ${tone === "fail" ? "border-l-4 border-l-destructive" : tone === "pending" ? "border-l-4 border-l-chart-3" : ""}`}>
                  <li data-tone={tone}>
                    <ItemContent className="gap-1.5">
                      <ItemTitle className="flex flex-wrap items-center gap-2">
                        <ToneBadge tone={tone === "neutral" ? "neutral" : tone}>{problem.label}</ToneBadge>
                        <span className="tabular-nums">{problem.count}건</span>
                        {problem.sources.length > 0 && <span className="text-xs font-normal text-muted-foreground">{problem.sources.slice(0, 2).join(", ")}</span>}
                      </ItemTitle>
                      {problem.explain && <ItemDescription className="line-clamp-none text-xs leading-relaxed text-foreground">{problem.explain}</ItemDescription>}
                      {problem.setup_keys.length > 0 && (
                        <p className="flex flex-wrap items-center gap-1 text-xs"><span className="text-muted-foreground">필요한 설정</span>
                          {problem.setup_keys.map(key => <Code key={key}>{key}</Code>)}</p>
                      )}
                      {problem.permissions.length > 0 && <p className="text-xs"><span className="text-muted-foreground">필요한 권한 </span>{problem.permissions.join(", ")}</p>}
                      {problem.rows.some(row => row.summary) && (
                        <Fold label={`관측 ${Math.min(problem.rows.length, problem.count)}건 보기${problem.count > problem.rows.length ? ` (전체 ${problem.count}건 중)` : ""}`}>
                          <ul className="grid gap-1.5 text-xs">
                            {problem.rows.map((row, index) => (
                              <li key={`${row.target}-${index}`} className="grid gap-0.5 border-l-2 pl-2">
                                {row.target && <span className="font-semibold wrap-anywhere">{row.target}</span>}
                                <span className="leading-relaxed wrap-anywhere">{row.summary}</span>
                              </li>
                            ))}
                          </ul>
                        </Fold>
                      )}
                    </ItemContent>
                  </li>
                </Item>
              );
            })}
          </ul>
          {guide.status.omitted_count > 0 && <p className="text-xs text-muted-foreground">이번 수집의 관측 중 {guide.status.omitted_count}건은 너무 많아 정리하지 않았어요. 시험 탭에서 원본을 확인하세요.</p>}
        </Section>
      )}

      <Section title={guide.problems.length ? "이렇게 고쳐요" : "통과를 지키려면"} aside={guide.steps.some(step => !step.origin.startsWith("location:")) && (
        <div className="flex items-center gap-1.5">
          <Switch id={`plain-${guide.instance_control_id}`} size="sm" checked={plain} onCheckedChange={value => void togglePlain(value)} disabled={polish === "loading"} />
          <Label htmlFor={`plain-${guide.instance_control_id}`} className="text-xs font-normal">쉬운 말로 보기</Label>
        </div>
      )}>
        {polish === "loading" && <p role="status" className="flex items-center gap-2 text-xs text-muted-foreground"><Spinner className="size-3.5" aria-label="다듬는 중" />표준 문장만 다듬는 중이에요. 우리 이름과 값은 보내지 않아요.</p>}
        {plain && polish && polish !== "loading" && polish.message && <p className="text-xs text-muted-foreground">{polish.message}</p>}
        <ol className="grid gap-2.5">
          {guide.steps.map(step => {
            const reworded = polished?.get(step.order);
            return (
              <li key={step.order} className="flex gap-2.5 text-sm">
                <Badge variant="outline" className="size-6 shrink-0 rounded-full p-0 tabular-nums" aria-hidden="true">{step.order}</Badge>
                <span className="grid min-w-0 gap-0.5">
                  <span className="leading-relaxed wrap-anywhere"><StepText text={reworded?.polished ? reworded.text : step.text} /></span>
                  <span className="text-[0.68rem] text-muted-foreground">
                    {stepOriginLabel(step.origin)}{reworded?.polished ? " · AI가 쉬운 말로 다듬음" : ""}
                  </span>
                </span>
              </li>
            );
          })}
          <li className="flex gap-2.5 text-sm">
            <Badge className="size-6 shrink-0 rounded-full p-0" aria-hidden="true"><Check /></Badge>
            <span className="grid min-w-0 gap-0.5">
              <span className="font-semibold">확인: {verifyLabels[guide.verify.how]}</span>
              <span className="leading-relaxed">{guide.verify.text}</span>
              {next && <span className="text-xs text-muted-foreground">다음 자동 수집 {next}</span>}
            </span>
          </li>
        </ol>
      </Section>

      <Section title="고칠 곳" aside={guide.status.can_execute && (
        <Button size="xs" variant="ghost" onClick={() => setEdit({ mode: "add" })}><Plus aria-hidden="true" />추가</Button>
      )}>
        {guide.fix_locations.length === 0
          ? <p className="text-xs text-muted-foreground">아직 이 통제의 고칠 곳 지도가 없어요.{guide.status.can_execute ? " '추가'로 우리 조직의 위치를 적어 두면 다음부터 단계에 들어가요." : " 담당자가 추가할 수 있어요."}</p>
          : (
            <ul className="grid gap-2">
              {guide.fix_locations.map(location => {
                const href = repoLink(location);
                const used = usedLocations.has(location.location_key);
                return (
                  <Item asChild key={location.location_key} variant="outline" size="sm" className={used ? "border-primary/40 bg-card" : "bg-card"}>
                    <li data-used={used}>
                      <ItemHeader className="items-start">
                        <ItemTitle className="min-w-0"><MapPin className="size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" /><span className="min-w-0 wrap-anywhere">{location.title}</span></ItemTitle>
                        {guide.status.can_execute && (
                          <ItemActions><Button size="icon-xs" variant="ghost" aria-label={`${location.title} 고치기`} onClick={() => setEdit({ mode: "edit", location })}><Pencil aria-hidden="true" /></Button></ItemActions>
                        )}
                      </ItemHeader>
                      <ItemContent className="gap-1">
                        <p className="text-xs text-muted-foreground">{location.kind_label}{location.asset ? ` · 자산 ${location.asset}` : ""}</p>
                        <p className="font-mono text-[0.72rem] leading-relaxed wrap-anywhere">
                          {href ? <a className="underline underline-offset-2" href={href} target="_blank" rel="noopener noreferrer nofollow">{pointerText(location)}<ExternalLink className="ml-0.5 inline size-3" aria-hidden="true" /></a> : pointerText(location)}
                        </p>
                        <p className="text-xs leading-relaxed">{location.change}</p>
                        {location.route && <p className="text-xs text-muted-foreground">반영 경로: {location.route}</p>}
                        <p className="text-[0.68rem] text-muted-foreground">
                          {location.origin === "default" ? `기본 지도${location.confidence === "inferred" ? "(코드에서 추정)" : ""}` : `우리 버전 ${location.version}${location.updated_by ? ` · ${location.updated_by}` : ""}`}
                        </p>
                      </ItemContent>
                    </li>
                  </Item>
                );
              })}
            </ul>
          )}
      </Section>

      {guide.criteria.length > 0 && (
        <Section title="통과 조건">
          <ul className="grid gap-1.5 text-xs leading-relaxed">
            {guide.criteria.map((criterion, index) => (
              <li key={`${criterion.origin}-${index}`} className="flex gap-2" data-violated={criterion.violated}>
                {criterion.violated ? <X className="mt-0.5 size-3.5 shrink-0 text-destructive" aria-label="지금 어긋남" /> : <CircleDot className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />}
                <span className="min-w-0 wrap-anywhere">{criterion.rule_id && criterion.origin === "ledger_rule" ? <strong className="mr-1">{criterion.rule_id}</strong> : null}{criterion.text}</span>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {guideline && (
        <Section title="GapZer0 가이드라인 기준" aside={
          <Button asChild size="xs" variant="ghost">
            <a href={guideline.url} target="_blank" rel="noopener noreferrer">문서에서 보기<ExternalLink aria-hidden="true" /></a>
          </Button>
        }>
          <div className="grid gap-2 rounded-lg border bg-card p-3 text-xs leading-relaxed" data-guideline={guide.control.key}>
            {guideline.objective && <p><span className="font-semibold">목적 </span>{guideline.objective}</p>}
            {guideline.when && <p className="text-muted-foreground"><span className="font-semibold text-foreground">언제 </span>{guideline.when}</p>}
            {guideline.owner && <p className="text-muted-foreground"><span className="font-semibold text-foreground">책임 </span>{guideline.owner}</p>}
            {(guideline.implementation.length > 0 || guideline.evidence.length > 0 || guideline.laws.length > 0) && (
              <Fold label={[
                guideline.implementation.length ? `이행 단계 ${guideline.implementation.length}` : "",
                guideline.evidence.length ? `증적 ${guideline.evidence.length}` : "",
                guideline.laws.length ? `법령 ${guideline.laws.length}` : "",
              ].filter(Boolean).join(" · ") + " 보기"}>
                <div className="grid gap-3">
                  {guideline.implementation.length > 0 && (
                    <ol className="grid gap-2">
                      {guideline.implementation.map((step, index) => (
                        <li key={step.title} className="flex gap-2">
                          <Badge variant="outline" className="size-5 shrink-0 rounded-full p-0 text-[0.65rem] tabular-nums" aria-hidden="true">{index + 1}</Badge>
                          <span className="grid min-w-0 gap-0.5">
                            <span className="font-semibold">{step.title}</span>
                            {step.text && <span className="wrap-anywhere"><StepText text={step.text} /></span>}
                          </span>
                        </li>
                      ))}
                    </ol>
                  )}
                  {guideline.evidence.length > 0 && (
                    <div className="grid gap-1">
                      <p className="font-semibold">남길 증적</p>
                      <ul className="grid list-disc gap-0.5 pl-4">{guideline.evidence.map(item => <li key={item}>{item}</li>)}</ul>
                    </div>
                  )}
                  {guideline.laws.length > 0 && (
                    <div className="grid gap-1">
                      <p className="font-semibold">관련 법령·기준</p>
                      <ul className="grid gap-1">
                        {guideline.laws.map(law => (
                          <li key={law.text} className="flex flex-wrap items-center gap-1.5">
                            <span>{law.text}</span>
                            {law.links.map(link => (
                              <Badge key={link.url} asChild variant="outline" className="font-normal">
                                <a href={link.url} target="_blank" rel="noopener noreferrer nofollow">{link.label}<ExternalLink aria-hidden="true" /></a>
                              </Badge>
                            ))}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </Fold>
            )}
            <p className="flex items-center gap-1 text-[0.68rem] text-muted-foreground"><BookOpen className="size-3" aria-hidden="true" />{guideline.name} · 문서 커밋 {guideline.commit.slice(0, 7)}</p>
          </div>
        </Section>
      )}

      {(guide.actions.length > 0 || guide.change_note) && (
        <Section title="다음에 할 일">
          <div className="flex flex-wrap gap-1.5">
            {guide.actions.map(action => (
              <Button key={`${action.draft}-${action.target_id}`} size="xs" variant={action.draft === "exception_from_alert" ? "outline" : "secondary"} onClick={() => onDraft(action.draft, action.target_id)}>
                <FilePen aria-hidden="true" />{draftActionLabels[action.draft]}
              </Button>
            ))}
            <Button size="xs" variant="outline" onClick={() => void copyNote(guide.change_note)}><Copy aria-hidden="true" />변경 요청 문구 복사</Button>
          </div>
          <Fold label="변경 요청 문구 보기">
            <CodeBlock>{guide.change_note}</CodeBlock>
            <p className="mt-1 text-xs text-muted-foreground">관측 내용(서버 이름, 주소, 계정)은 넣지 않았어요. 저장소가 공개일 수 있어서예요.</p>
          </Fold>
        </Section>
      )}

      {(isms.length > 0 || publicIds.length > 0 || links.length > 0) && (
        <Section title="참고">
          {isms.length > 0 && (
            <ul className="flex flex-wrap gap-1.5" aria-label="ISMS-P 인증기준">
              {isms.map(item => <li key={item.id}><ToneBadge tone="teal">ISMS-P {item.id}{item.title ? ` ${item.title}` : ""}</ToneBadge></li>)}
            </ul>
          )}
          {publicIds.length > 0 && (
            <ul className="grid gap-2">
              {publicIds.map(reference => {
                const key = `${reference.kind}:${reference.id}`;
                const result = lookups[key];
                return (
                  <li key={key} className="grid gap-1.5">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <Code>{reference.kind === "prowler" ? `Prowler ${reference.id}` : reference.id}</Code>
                      {reference.lookup && result === undefined && <Button size="xs" variant="outline" onClick={() => void lookup(reference)}><Search aria-hidden="true" />공개 정보 찾아보기</Button>}
                      {result === "loading" && <span role="status" className="flex items-center gap-1.5 text-muted-foreground"><Spinner className="size-3.5" aria-label="찾는 중" />찾아보는 중이에요</span>}
                    </div>
                    {result && result !== "loading" && <BuddyReferenceCard result={result} />}
                  </li>
                );
              })}
            </ul>
          )}
          {links.length > 0 && (
            <p className="flex flex-wrap gap-1.5 text-xs">
              {links.map(link => (
                <Badge key={link.url} asChild variant="outline" className="font-normal">
                  <a href={link.url} target="_blank" rel="noopener noreferrer nofollow">{link.label}<ExternalLink aria-hidden="true" /></a>
                </Badge>
              ))}
            </p>
          )}
        </Section>
      )}

      {more.length > 0 && (
        <Fold label="더 알아보기">
          <div className="grid gap-2 text-xs">
            {more.map(block => (
              <div key={block.title} className="grid gap-0.5">
                <p className="font-semibold">{block.title}</p>
                {block.items.length === 1 ? <p className="leading-relaxed">{block.items[0]}</p>
                  : <ul className="grid list-disc gap-0.5 pl-4 leading-relaxed">{block.items.map(item => <li key={item}>{item}</li>)}</ul>}
              </div>
            ))}
          </div>
        </Fold>
      )}

      <footer className="grid gap-1 text-[0.68rem] text-muted-foreground">
        <p className="flex items-center gap-1"><Sparkles className="size-3" aria-hidden="true" />규칙, 검토된 플레이북, GapZer0 가이드라인으로 만든 길잡이예요. 판정은 바꾸지 않아요.</p>
        {guide.freshness.unavailable_sources.length > 0 && <p className="text-judgment-pending-foreground">일부 기록을 읽지 못했어요({guide.freshness.unavailable_sources.join(", ")}). 없는 것과 달라요.</p>}
        {guide.freshness.seed_commit && <p>고칠 곳 기본 지도 기준 커밋 {guide.freshness.seed_commit.slice(0, 7)}</p>}
      </footer>
      {notice && <Alert role="status"><Info aria-hidden="true" /><AlertDescription className="text-xs">{notice}</AlertDescription></Alert>}
      <BuddyFixLocationDialog instanceControlId={guide.instance_control_id} edit={edit}
        onClose={() => { setEdit(null); void reload(); }}
        onSaved={message => { setEdit(null); setNotice(message); void reload(); }} />
    </article>
  );
}
