import { CircleCheck, CircleDot, CircleHelp, CircleMinus, CircleX, Clock3, type LucideIcon } from "lucide-react";

import { Badge, badgeVariants } from "@/components/ui/badge";
import type { VariantProps } from "class-variance-authority";
import type { LatestJudgment } from "@/lib/api-types";

const judgmentByLabel: Readonly<Record<string, LatestJudgment | undefined>> = {
  "통과": "passed", "Pass": "passed", "Pass · 통과": "passed",
  "실패": "failed", "Fail": "failed", "Fail · 실패": "failed", "개선 필요": "failed",
  "평가 불가": "inconclusive", "판정 불가": "inconclusive", "판정 보류": "inconclusive",
  "미시험": "untested", "시험 불가": "blocked",
};
const judgmentIcons: Record<LatestJudgment, LucideIcon> = {
  passed: CircleCheck, failed: CircleX, untested: Clock3, blocked: CircleMinus, inconclusive: CircleHelp,
};

type StatusBadgeProps = {
  status: string;
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const judgment = judgmentByLabel[status];
  if (judgment) {
    const Icon = judgmentIcons[judgment];
    return <Badge variant="outline" className="control-judgment-badge gap-1.5 px-2.5 py-1 text-xs font-semibold [&>svg]:size-4" data-judgment={judgment}>
      <Icon aria-hidden="true" />{status}
    </Badge>;
  }

  if (status.includes("대기")) {
    return <Badge variant="outline" className="border-judgment-pending-border bg-judgment-pending-background text-judgment-pending-foreground">
      <Clock3 aria-hidden="true" />{status}
    </Badge>;
  }

  const tone: VariantProps<typeof badgeVariants>["variant"] = status.includes("통과") || status.includes("완료") || status.includes("승인")
    ? "secondary"
    : status.includes("만료") || status.includes("Fail") || status.includes("필요")
      ? "destructive"
      : "outline";
  const Icon = tone === "secondary" ? CircleCheck : tone === "destructive" ? CircleX : CircleDot;

  return (
    <Badge variant={tone}>
      <Icon aria-hidden="true" />
      {status}
    </Badge>
  );
}
