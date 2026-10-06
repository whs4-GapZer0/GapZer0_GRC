import type { InstanceOverview } from "./api-types";

export type OverviewCount = { key: string; label: string; value: number };

export type OverviewCardModel = {
  /** Latest-test result axis (Pass/Fail), from compliance. */
  passRate: { numerator: number; denominator: number };
  controls: number;
  /** Operational state axis; the three counts add up to `controls`. */
  states: OverviewCount[];
  tests: OverviewCount[];
  retestDue: number;
};

/** The overview is PostgreSQL-only (501) and may be briefly unavailable (503); the page then keeps the summary line. */
export function overviewFallsBack(error: unknown): boolean {
  const status = typeof error === "object" && error !== null ? (error as { status?: unknown }).status : undefined;
  return status === 501 || status === 503;
}

/**
 * Display values for the Instance overview card. The response's coverage,
 * evidence and issue counts (and exception counts) are deliberately not shown.
 */
export function buildOverviewCard(overview: InstanceOverview): OverviewCardModel {
  const linked = overview.linked_instance_controls;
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
  };
}
