import { AssignmentEditor } from "@/components/assignment-editor";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { StatusBadge } from "@/components/status-badge";
import type { InstanceOverview, InstanceSummary } from "@/lib/api-types";
import { compliancePercent } from "@/lib/instance-display";
import { buildOverviewCard, type OverviewCount } from "@/lib/instance-overview-model";

const asOfFormat = new Intl.DateTimeFormat("ko-KR", { timeZone: "Asia/Seoul", dateStyle: "medium", timeStyle: "short" });

/** The summary line the Instance page showed before the overview API; kept as the fallback. */
export function InstanceSummaryLine({ summary }: { summary: InstanceSummary }) {
  return <Card aria-label="인스턴스 요약">
    <CardContent>
      <p className="text-sm">준수율 {compliancePercent(summary.compliance)}% · 통제 {summary.provisioned_instance_controls}개 · Fail {summary.compliance.failed}개</p>
    </CardContent>
  </Card>;
}

function Counts({ items, unit, label }: { items: OverviewCount[]; unit: string; label: string }) {
  return <dl aria-label={label} className="grid grid-cols-3 gap-2">{items.map(item => <div className="min-w-0" key={item.key}>
    <dt className="text-xs text-muted-foreground">{item.label}</dt>
    <dd><strong aria-label={`${item.label} ${item.value}${unit}`} className={"text-xl font-semibold tabular-nums" + (item.value === 0 ? " text-muted-foreground" : "")}>{item.value}</strong><span aria-hidden="true" className="ml-0.5 text-xs text-muted-foreground">{unit}</span></dd>
  </div>)}</dl>;
}

function Section({ title, axis, children }: { title: string; axis: string; children: React.ReactNode }) {
  return <section className="flex min-w-0 flex-col gap-3 rounded-lg border p-4" aria-label={title}>
    <div><h3 className="text-sm font-semibold">{title}</h3><p className="text-xs text-muted-foreground">{axis}</p></div>
    {children}
  </section>;
}

/** Read-only Instance overview from `GET /instances/{instanceId}/overview`. */
/** `assignmentPath` is the Instance whose assignee tile sits in the second row. */
export function InstanceOverviewCard({ overview, assignmentPath }: { overview: InstanceOverview; assignmentPath: string }) {
  const card = buildOverviewCard(overview);
  const passRate = card.passRate.denominator > 0 ? `${compliancePercent(overview.compliance)}%` : "-";
  return <Card aria-labelledby="instance-overview-title" className="gap-4 p-5">
    <div className="flex flex-wrap items-baseline justify-between gap-2">
      <div><p className="eyebrow">INSTANCE OVERVIEW</p><h2 id="instance-overview-title" className="mt-1 text-lg font-semibold">운영 요약</h2></div>
      <p className="text-xs text-muted-foreground">기준 <time dateTime={overview.as_of}>{asOfFormat.format(new Date(overview.as_of))}</time> (서울)</p>
    </div>

    <div className="grid grid-cols-2 gap-3 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)] sm:gap-4">
      <div className="min-w-0 rounded-lg border p-4">
        <p className="text-sm font-semibold">시험 통과율</p>
        <strong aria-label={`시험 통과율 ${passRate}`} className="mt-1 block text-3xl font-semibold tabular-nums">{passRate}</strong>
        <p className="mt-1 text-xs text-muted-foreground">최신 시험 결과 기준 · 통과 {card.passRate.numerator} / 통제 {card.passRate.denominator}개</p>
        {card.passRate.denominator > 0 && <Progress className="mt-3 h-2" value={compliancePercent(overview.compliance)} aria-label="시험 통과율" />}
      </div>
      <div className="min-w-0 rounded-lg border p-4">
        <p className="text-sm font-semibold">통제</p>
        <strong aria-label={`통제 ${card.controls}개`} className="mt-1 block text-3xl font-semibold tabular-nums">{card.controls}<span aria-hidden="true" className="ml-1 text-base text-muted-foreground">개</span></strong>
        <p className="mt-1 text-xs text-muted-foreground">이 인스턴스에 연결된 통제</p>
      </div>
    </div>

    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      <Section title="운영 상태" axis={`통제별 현재 운영 상태 · 시험 결과와 별개 · 세 칸 합 ${card.controls}개`}>
        <Counts items={card.states} unit="개" label="운영 상태별 통제 수" />
      </Section>

      <Section title="시험 현황" axis="최신 시험 결과(Pass/Fail) 기준">
        <div className="flex flex-wrap gap-2" aria-hidden="true"><StatusBadge status="Pass · 통과" /><StatusBadge status="Fail · 실패" /></div>
        <Counts items={card.tests} unit="개" label="최신 시험 결과별 통제 수" />
        <p className={"text-xs" + (card.retestDue === 0 ? " text-muted-foreground" : "")}>재시험 필요 <strong aria-label={`재시험 필요 ${card.retestDue}개`}>{card.retestDue}</strong>개 (실패와 겹칠 수 있음)</p>
      </Section>

      <AssignmentEditor path={assignmentPath} layout="stacked" />
    </div>
    <p className="text-xs text-muted-foreground">시험 통과율은 최신 시험 결과 기준이며 법적 준수 판정이 아닙니다. 운영 상태는 증적·Issue·재시험 기한을 함께 반영한 현재 상태입니다.</p>
  </Card>;
}
