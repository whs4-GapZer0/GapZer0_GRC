import { CircleCheck, CircleDot, CircleX } from "lucide-react";

import { Badge, badgeVariants } from "@/components/ui/badge";
import type { VariantProps } from "class-variance-authority";

type StatusBadgeProps = {
  status: string;
};

export function StatusBadge({ status }: StatusBadgeProps) {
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
