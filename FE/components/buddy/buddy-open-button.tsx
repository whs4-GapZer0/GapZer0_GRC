"use client";

import { Button } from "@/components/ui/button";
import { NyangMascot } from "@/components/buddy/nyang-mascot";
import { openBiseoNyang } from "@/components/buddy/biseo-nyang";

/** The dashboard's former AI Assistant entry now calls the resident 비서냥. */
export function BuddyOpenButton() {
  return (
    <Button variant="outline" className="h-10 gap-2 rounded-xl border-primary/30 bg-card px-3 text-primary hover:bg-primary/10" onClick={openBiseoNyang}>
      <NyangMascot mood="normal" size={26} decorative />
      비서냥에게 묻기
    </Button>
  );
}
