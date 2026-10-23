"use client";

import { Button } from "@/components/ui/button";
import { NyangMascot } from "@/components/buddy/nyang-mascot";
import { openBiseoNyangGuide } from "@/components/buddy/biseo-nyang";

/** Opens 비서냥's docked panel at this control's 길잡이; the page layout stays as it is. */
export function BuddyGuideButton({ instanceControlId }: { instanceControlId: string }) {
  return (
    <Button variant="outline" className="gap-1.5" onClick={() => openBiseoNyangGuide(instanceControlId)}>
      <NyangMascot mood="normal" size={20} decorative />
      어떻게 고치나요?
    </Button>
  );
}
