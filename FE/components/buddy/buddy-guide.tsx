"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { ArrowLeft, Check, CircleDot, Copy, ExternalLink, FilePen, MapPin, Pencil, Plus, RefreshCw, Search, Sparkles, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { BuddyReferenceCard } from "@/components/buddy/buddy-reference-card";
import { BuddyFixLocationDialog, type FixLocationEdit } from "@/components/buddy/buddy-fix-location-dialog";
import {
  fetchGuide, lookupReference, polishGuide, type BuddyDraft, type BuddyGuide as Guide, type BuddyGuideReference,
  type BuddyPolish, type BuddyReference,
} from "@/lib/buddy-api";
import { causeTone, draftActionLabels, pointerText, repoLink, seoulDateTime, stepOriginLabel, verifyLabels } from "@/lib/buddy-model";

type Load = { status: "loading" } | { status: "ready"; guide: Guide } | { status: "error"; message: string };
type PublicId = Extract<BuddyGuideReference, { type: "public_id" }>;

/** Reviewed playbook text may quote a command or setting in backticks; show those as code. */
function StepText({ text }: { text: string }) {
  const parts = text.split(/`([^`]{1,300})`/);
  return <>{parts.map((part, index) => index % 2 ? <code key={index} className="buddy-key wrap-anywhere">{part}</code> : part)}</>;
}

function Section({ title, children, aside }: { title: string; children: ReactNode; aside?: ReactNode }) {
  return (
    <section className="grid gap-2">
      <div className="flex items-center justify-between gap-2">
        <h4 className="text-sm font-bold">{title}</h4>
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
 * criteria. Everything comes from rules and reviewed playbooks; the only AI is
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

  if (load.status === "loading") return <p role="status" className="text-sm text-muted-foreground">길잡이를 만들고 있어요.</p>;
  if (load.status === "error") {
    return (
      <div className="grid gap-2">
        {onBack && <Button variant="ghost" size="sm" className="justify-self-start" onClick={onBack}><ArrowLeft aria-hidden="true" />오늘 할 일</Button>}
        <p role="alert" className="text-sm text-destructive">{load.message}</p>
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
  const more = [
    { title: "왜 중요한가요", items: guide.why_it_matters ? [guide.why_it_matters] : [] },
    { title: "흔한 원인", items: guide.common_reasons },
    { title: "먼저 갖출 것", items: guide.prerequisites },
    { title: "하지 말 것", items: guide.never },
  ].filter(block => block.items.length);

  return (
    <article className="buddy-guide grid gap-4" aria-labelledby={`buddy-guide-${guide.instance_control_id}`}>
      {onBack && <Button variant="ghost" size="sm" className="-ml-2 justify-self-start" onClick={onBack}><ArrowLeft aria-hidden="true" />오늘 할 일</Button>}
      <header className="grid gap-2">
        <h3 id={`buddy-guide-${guide.instance_control_id}`} ref={heading} tabIndex={-1} className="text-base font-bold leading-snug tracking-tight outline-none">
          <span className="mr-1.5">{guide.control.key}</span>{guide.control.title}
        </h3>
        <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
          <span className="buddy-chip" data-tone={guide.status.state === "failed" ? "fail" : guide.status.state === "passed" ? "teal" : "pending"}>{guide.status.label}</span>
          <span>담당 {guide.status.assignee.display_name}</span>
          {judged && <span>{judged} 판정</span>}
          <span>{guide.control.instance_name}</span>
        </p>
        <p className="buddy-say">{guide.headline}</p>
      </header>

      {guide.problems.length > 0 && (
        <Section title="왜 이런 판정인가요">
          <ul className="grid gap-2">
            {guide.problems.map(problem => (
              <li key={problem.cause} className="buddy-problem grid gap-1.5 rounded-xl border bg-card p-3" data-tone={causeTone(problem.cause)}>
                <p className="flex flex-wrap items-center gap-2 text-sm font-semibold">
                  <span className="buddy-chip" data-tone={causeTone(problem.cause) === "neutral" ? undefined : causeTone(problem.cause)}>{problem.label}</span>
                  <span className="tabular-nums">{problem.count}건</span>
                  {problem.sources.length > 0 && <span className="text-xs font-normal text-muted-foreground">{problem.sources.slice(0, 2).join(", ")}</span>}
                </p>
                {problem.explain && <p className="text-xs leading-relaxed">{problem.explain}</p>}
                {problem.setup_keys.length > 0 && (
                  <p className="flex flex-wrap items-center gap-1 text-xs"><span className="text-muted-foreground">필요한 설정</span>
                    {problem.setup_keys.map(key => <code key={key} className="buddy-key">{key}</code>)}</p>
                )}
                {problem.permissions.length > 0 && <p className="text-xs"><span className="text-muted-foreground">필요한 권한 </span>{problem.permissions.join(", ")}</p>}
                {problem.rows.some(row => row.summary) && (
                  <details className="text-xs">
                    <summary className="cursor-pointer text-muted-foreground">관측 {Math.min(problem.rows.length, problem.count)}건 보기{problem.count > problem.rows.length ? ` (전체 ${problem.count}건 중)` : ""}</summary>
                    <ul className="mt-1.5 grid gap-1.5">
                      {problem.rows.map((row, index) => (
                        <li key={`${row.target}-${index}`} className="grid gap-0.5 border-l-2 pl-2">
                          {row.target && <span className="font-semibold wrap-anywhere">{row.target}</span>}
                          <span className="leading-relaxed wrap-anywhere">{row.summary}</span>
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
              </li>
            ))}
          </ul>
          {guide.status.omitted_count > 0 && <p className="text-xs text-muted-foreground">이번 수집의 관측 중 {guide.status.omitted_count}건은 너무 많아 정리하지 않았어요. 시험 탭에서 원본을 확인하세요.</p>}
        </Section>
      )}

      <Section title={guide.problems.length ? "이렇게 고쳐요" : "통과를 지키려면"} aside={guide.steps.some(step => !step.origin.startsWith("location:")) && (
        <div className="flex items-center gap-1.5">
          <Switch id={`plain-${guide.instance_control_id}`} checked={plain} onCheckedChange={value => void togglePlain(value)} disabled={polish === "loading"} />
          <Label htmlFor={`plain-${guide.instance_control_id}`} className="text-xs font-normal">쉬운 말로 보기</Label>
        </div>
      )}>
        {polish === "loading" && <p role="status" className="text-xs text-muted-foreground">표준 문장만 다듬는 중이에요. 우리 이름과 값은 보내지 않아요.</p>}
        {plain && polish && polish !== "loading" && polish.message && <p className="text-xs text-muted-foreground">{polish.message}</p>}
        <ol className="grid gap-2">
          {guide.steps.map(step => {
            const reworded = polished?.get(step.order);
            return (
              <li key={step.order} className="flex gap-2.5 text-sm">
                <span className="buddy-rank" aria-hidden="true">{step.order}</span>
                <span className="grid min-w-0 gap-0.5">
                  <span className="leading-relaxed wrap-anywhere"><StepText text={reworded?.polished ? reworded.text : step.text} /></span>
                  <span className="text-[0.68rem] text-muted-foreground">
                    {stepOriginLabel(step.origin)}{reworded?.polished ? " · AI가 쉬운 말로 다듬음" : ""}
                  </span>
                </span>
              </li>
            );
          })}
          <li className="buddy-verify flex gap-2.5 text-sm">
            <span className="buddy-rank" data-verify="true" aria-hidden="true"><Check className="size-3.5" /></span>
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
                return (
                  <li key={location.location_key} className="buddy-location grid gap-1 rounded-xl border bg-card p-3 text-sm" data-used={usedLocations.has(location.location_key)}>
                    <div className="flex items-start justify-between gap-2">
                      <p className="flex min-w-0 items-start gap-1.5 font-semibold"><MapPin className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
                        <span className="min-w-0 wrap-anywhere">{location.title}</span></p>
                      {guide.status.can_execute && <Button size="icon-xs" variant="ghost" aria-label={`${location.title} 고치기`} onClick={() => setEdit({ mode: "edit", location })}><Pencil aria-hidden="true" /></Button>}
                    </div>
                    <p className="text-xs text-muted-foreground">{location.kind_label}{location.asset ? ` · 자산 ${location.asset}` : ""}</p>
                    <p className="buddy-pointer wrap-anywhere">
                      {href ? <a className="underline underline-offset-2" href={href} target="_blank" rel="noopener noreferrer nofollow">{pointerText(location)}<ExternalLink className="ml-0.5 inline size-3" aria-hidden="true" /></a> : pointerText(location)}
                    </p>
                    <p className="text-xs leading-relaxed">{location.change}</p>
                    {location.route && <p className="text-xs text-muted-foreground">반영 경로: {location.route}</p>}
                    <p className="text-[0.68rem] text-muted-foreground">
                      {location.origin === "default" ? `기본 지도${location.confidence === "inferred" ? "(코드에서 추정)" : ""}` : `우리 버전 ${location.version}${location.updated_by ? ` · ${location.updated_by}` : ""}`}
                    </p>
                  </li>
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
          <details className="text-xs">
            <summary className="cursor-pointer text-muted-foreground">변경 요청 문구 보기</summary>
            <pre className="buddy-code mt-1 whitespace-pre-wrap">{guide.change_note}</pre>
            <p className="mt-1 text-muted-foreground">관측 내용(서버 이름, 주소, 계정)은 넣지 않았어요. 저장소가 공개일 수 있어서예요.</p>
          </details>
        </Section>
      )}

      {(isms.length > 0 || publicIds.length > 0 || links.length > 0) && (
        <Section title="참고">
          {isms.length > 0 && (
            <ul className="flex flex-wrap gap-1.5" aria-label="ISMS-P 인증기준">
              {isms.map(item => <li key={item.id} className="buddy-chip" data-tone="teal">ISMS-P {item.id}{item.title ? ` ${item.title}` : ""}</li>)}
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
                      <code className="buddy-key">{reference.kind === "prowler" ? `Prowler ${reference.id}` : reference.id}</code>
                      {reference.lookup && result === undefined && <Button size="xs" variant="outline" onClick={() => void lookup(reference)}><Search aria-hidden="true" />공개 정보 찾아보기</Button>}
                      {result === "loading" && <span role="status" className="text-muted-foreground">찾아보는 중이에요…</span>}
                    </div>
                    {result && result !== "loading" && <BuddyReferenceCard result={result} />}
                  </li>
                );
              })}
            </ul>
          )}
          {links.length > 0 && (
            <p className="flex flex-wrap gap-x-3 gap-y-1 text-xs">
              {links.map(link => <a key={link.url} className="inline-flex items-center gap-0.5 font-semibold underline underline-offset-2" href={link.url} target="_blank" rel="noopener noreferrer nofollow">{link.label}<ExternalLink className="size-3" aria-hidden="true" /></a>)}
            </p>
          )}
        </Section>
      )}

      {more.length > 0 && (
        <details className="text-xs">
          <summary className="cursor-pointer font-semibold">더 알아보기</summary>
          <div className="mt-2 grid gap-2">
            {more.map(block => (
              <div key={block.title} className="grid gap-0.5">
                <p className="font-semibold">{block.title}</p>
                {block.items.length === 1 ? <p className="leading-relaxed">{block.items[0]}</p>
                  : <ul className="grid list-disc gap-0.5 pl-4 leading-relaxed">{block.items.map(item => <li key={item}>{item}</li>)}</ul>}
              </div>
            ))}
          </div>
        </details>
      )}

      <footer className="grid gap-1 text-[0.68rem] text-muted-foreground">
        <p className="flex items-center gap-1"><Sparkles className="size-3" aria-hidden="true" />규칙과 검토된 플레이북으로 만든 길잡이예요. 판정은 바꾸지 않아요.</p>
        {guide.freshness.unavailable_sources.length > 0 && <p className="text-judgment-pending-foreground">일부 기록을 읽지 못했어요({guide.freshness.unavailable_sources.join(", ")}). 없는 것과 달라요.</p>}
        {guide.freshness.seed_commit && <p>고칠 곳 기본 지도 기준 커밋 {guide.freshness.seed_commit.slice(0, 7)}</p>}
      </footer>
      {notice && <p className="buddy-guard" role="status">{notice}</p>}
      <BuddyFixLocationDialog instanceControlId={guide.instance_control_id} edit={edit}
        onClose={() => { setEdit(null); void reload(); }}
        onSaved={message => { setEdit(null); setNotice(message); void reload(); }} />
    </article>
  );
}
