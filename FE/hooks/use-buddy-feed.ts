"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { BuddyError, fetchBuddyFeed, type BuddyFeed, type BuddyScope } from "@/lib/buddy-api";
import { POLL_MS } from "@/lib/buddy-model";

/**
 * Keeps the feed current while the person is looking: every 30 seconds when the
 * tab is visible, right away on focus, and after any workflow change on this page.
 * Unchanged feeds come back as 304, so polling stays cheap.
 */
export function useBuddyFeed(scope: BuddyScope) {
  // The feed belongs to the scope it was read for; switching scope shows nothing stale.
  const [snapshot, setSnapshot] = useState<{ scope: BuddyScope; feed: BuddyFeed } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<BuddyError | null>(null);
  const [checkedAt, setCheckedAt] = useState<Date | null>(null);
  const etag = useRef<string | null>(null);
  const controller = useRef<AbortController | null>(null);
  const stopped = useRef(false);

  /** `force` drops the ETag so the next answer is a full body, e.g. after a draft found stale state. */
  const load = useCallback(async (force = false) => {
    if (force) { etag.current = null; stopped.current = false; }
    if (stopped.current) return;
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    setLoading(true);
    try {
      const result = await fetchBuddyFeed(scope, etag.current, current.signal);
      if (current.signal.aborted) return;
      if (result.changed) { setSnapshot({ scope, feed: result.feed }); etag.current = result.etag; }
      setError(null);
      setCheckedAt(new Date());
    } catch (cause) {
      if (current.signal.aborted) return;
      const problem = cause instanceof BuddyError ? cause : new BuddyError(0, "피드를 불러오지 못했어요.");
      if (problem.status === 401) stopped.current = true;
      setError(problem);
    } finally {
      if (controller.current === current) { controller.current = null; setLoading(false); }
    }
  }, [scope]);

  useEffect(() => {
    etag.current = null;
    stopped.current = false;
    void load();
    const tick = window.setInterval(() => { if (document.visibilityState === "visible") void load(); }, POLL_MS);
    const onVisible = () => { if (document.visibilityState === "visible") void load(); };
    let pending: number | undefined;
    const onChange = () => { window.clearTimeout(pending); pending = window.setTimeout(() => void load(), 600); };
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("focus", onVisible);
    window.addEventListener("grc-workflow-changed", onChange);
    window.addEventListener("grc-evidence-changed", onChange);
    return () => {
      window.clearInterval(tick);
      window.clearTimeout(pending);
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("focus", onVisible);
      window.removeEventListener("grc-workflow-changed", onChange);
      window.removeEventListener("grc-evidence-changed", onChange);
      controller.current?.abort();
    };
  }, [load]);

  const feed = snapshot?.scope === scope ? snapshot.feed : null;
  return { feed, loading, error, checkedAt, refresh: load };
}
