import type { InstanceOverview } from "./api-types";

/** The single coverage metric `GET /instances/{instanceId}/overview` returns. */
export const USABLE_EVIDENCE_CONTROL_COVERAGE = "usable_evidence_control_coverage";

export type OverviewCount = { key: string; label: string; value: number };

export type OverviewCardModel = {
  /** Latest-test result axis (Pass/Fail), from compliance. */
  passRate: { numerator: number; denominator: number };
  controls: number;
  /** Operational state axis; the three counts add up to `controls`. */
  states: OverviewCount[];
  tests: OverviewCount[];
  retestDue: number;
  coverage: { label: string; numerator: number; denominator: number; excludedCount: number } | null;
  evidence: OverviewCount[];
  issues: OverviewCount[];
};

/** Rounded percentage, or "-" when there is nothing to divide by. */
export function rateLabel(numerator: number, denominator: number): string {
  return denominator > 0 ? `${Math.round((numerator / denominator) * 100)}%` : "-";
}

/** The overview is PostgreSQL-only (501) and may be briefly unavailable (503); the page then keeps the summary line. */
export function overviewFallsBack(error: unknown): boolean {
  const status = typeof error === "object" && error !== null ? (error as { status?: unknown }).status : undefined;
  return status === 501 || status === 503;
}

/** Display values for the Instance overview card. Exception counts are deliberately not shown. */
export function buildOverviewCard(overview: InstanceOverview): OverviewCardModel {
  const linked = overview.linked_instance_controls;
  const metric = overview.coverage.metrics.find((item) => item.name === USABLE_EVIDENCE_CONTROL_COVERAGE);
  return {
    passRate: { numerator: overview.compliance.numerator, denominator: overview.compliance.denominator },
    controls: linked.total,
    states: [
      { key: "healthy", label: "정상", value: linked.healthy },
      { key: "needs_attention", label: "주의 필요", value: linked.needs_attention },
      { key: "testing", label: "테스트 중", value: linked.testing },
    ],
    tests: [
      { key: "passed", label: "통과", value: overview.tests.passed },
      { key: "failed", label: "실패", value: overview.tests.failed },
      { key: "pending", label: "미결", value: overview.tests.pending },
    ],
    retestDue: overview.tests.retest_due,
    coverage: metric
      ? { label: rateLabel(metric.numerator, metric.denominator), numerator: metric.numerator, denominator: metric.denominator, excludedCount: metric.excluded_count }
      : null,
    evidence: [
      { key: "due", label: "제출 대기 요청", value: overview.evidence.due },
      { key: "overdue", label: "기한 초과 요청", value: overview.evidence.overdue },
      { key: "approved", label: "사용 가능 증적", value: overview.evidence.approved },
    ],
    issues: [
      { key: "open", label: "열린 Issue", value: overview.issues.open },
      { key: "high_critical", label: "높음·치명", value: overview.issues.high_critical },
    ],
  };
}
