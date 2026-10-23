"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { BuddyError, getAgentRun, getAgentThread, newAgentThread, startAgentRun, type AgentRun, type PageContext } from "@/lib/buddy-api";

const POLL_MS = 600;
const GIVE_UP_MS = 90_000;

/**
 * One conversation with the agent. A question starts a run on the server and
 * returns at once; the run is polled so each step appears as it happens.
 * The thread is the person's memory and is loaded when the panel opens.
 */
export function useBuddyAgent(active: boolean) {
  const [threadId, setThreadId] = useState<string | null>(null);
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const loaded = useRef(false);
  const alive = useRef(true);
  const timer = useRef<number | null>(null);

  useEffect(() => {
    alive.current = true;
    return () => { alive.current = false; if (timer.current) window.clearTimeout(timer.current); };
  }, []);

  useEffect(() => {
    if (!active || loaded.current) return;
    loaded.current = true;
    getAgentThread()
      .then(thread => { if (alive.current) { setThreadId(thread.thread_id); setRuns(thread.runs); } })
      .catch(cause => { if (alive.current && !(cause instanceof BuddyError && cause.status === 401)) setError((cause as Error).message); });
  }, [active]);

  const replace = useCallback((run: AgentRun) => {
    setRuns(current => current.some(item => item.run_id === run.run_id) ? current.map(item => item.run_id === run.run_id ? run : item) : [...current, run].slice(-12));
  }, []);

  const poll = useCallback((runId: string, started: number) => {
    const tick = () => {
      timer.current = window.setTimeout(async () => {
        if (!alive.current) return;
        try {
          const run = await getAgentRun(runId);
          if (!alive.current) return;
          replace(run);
          if (run.status === "running" && Date.now() - started < GIVE_UP_MS) { tick(); return; }
          setBusy(false);
          if (run.status === "running") setError("비서냥이 오래 걸리고 있어요. 잠시 뒤 패널을 다시 열면 결과가 보여요.");
        } catch (cause) {
          if (!alive.current) return;
          setBusy(false);
          setError((cause as Error).message);
        }
      }, POLL_MS);
    };
    tick();
  }, [replace]);

  const ask = useCallback(async (question: string, context: PageContext | null) => {
    if (busy) return;
    setError(null);
    setBusy(true);
    try {
      const started = await startAgentRun(question, context, threadId);
      setThreadId(started.thread_id);
      const now = new Date().toISOString();
      replace({ run_id: started.run_id, thread_id: started.thread_id, question: question.trim(), status: "running", mode: "llm",
                page: context?.page ?? "other", steps: [], answer: null, created_at: now, finished_at: null });
      poll(started.run_id, Date.now());
    } catch (cause) {
      setBusy(false);
      setError((cause as Error).message);
    }
  }, [busy, poll, replace, threadId]);

  const reset = useCallback(async () => {
    if (busy) return;
    try {
      const thread = await newAgentThread();
      setThreadId(thread.thread_id);
      setRuns([]);
      setError(null);
    } catch (cause) {
      setError((cause as Error).message);
    }
  }, [busy]);

  return { threadId, runs, busy, error, ask, reset };
}
