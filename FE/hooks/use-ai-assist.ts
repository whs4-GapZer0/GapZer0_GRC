"use client";

import { useEffect, useMemo, useSyncExternalStore } from "react";
import { AiSession } from "@/lib/ai-session";
import { generateAi, type AiTarget } from "@/lib/api-ai-service";

export function useAiAssist(target: AiTarget, targetId: string) {
  const session = useMemo(() => new AiSession(target, targetId, generateAi), [target, targetId]);
  const state = useSyncExternalStore(session.subscribe, session.snapshot, session.snapshot);
  useEffect(() => {
    window.addEventListener("grc-workflow-changed", session.markChanged);
    window.addEventListener("grc-evidence-changed", session.markChanged);
    return () => {
      window.removeEventListener("grc-workflow-changed", session.markChanged);
      window.removeEventListener("grc-evidence-changed", session.markChanged);
      session.dispose();
    };
  }, [session]);
  return { ...state, generate: session.generate };
}
