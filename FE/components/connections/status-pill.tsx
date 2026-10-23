import { CircleCheck, CircleDashed, CircleDot } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

const tone = {
  connected: { icon: CircleCheck, className: "border-judgment-pass-border bg-judgment-pass-background text-judgment-pass-foreground" },
  partial: { icon: CircleDot, className: "border-judgment-pending-border bg-judgment-pending-background text-judgment-pending-foreground" },
  missing: { icon: CircleDashed, className: "border-judgment-neutral-border bg-judgment-neutral-background text-judgment-neutral-foreground" },
} as const;

export function StatusPill({ code, label, className }: { code: keyof typeof tone; label: string; className?: string }) {
  const { icon: Icon, className: toneClass } = tone[code];
  return (
    <Badge variant="outline" className={cn("gap-1.5", toneClass, className)} data-status={code}>
      <Icon aria-hidden="true" />{label}
    </Badge>
  );
}
