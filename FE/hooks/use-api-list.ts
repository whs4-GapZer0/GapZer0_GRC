"use client";
import { useEffect, useState } from "react";
import { allPages } from "@/lib/grc-api";

export function useApiList<T>(path: string | null, revision = 0, cache: RequestCache = "no-store") {
  const [state, setState] = useState<{ key: string; data: T[]; error: string }>({ key: "", data: [], error: "" });
  const key = path + ":" + revision;
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    allPages<T>(path, controller.signal, { cache })
      .then(data => { if (!controller.signal.aborted) setState({ key, data, error: "" }); })
      .catch(cause => { if (!controller.signal.aborted) setState({ key, data: [], error: cause.message }); });
    return () => controller.abort();
  }, [path, key, cache]);
  return { data: state.key === key ? state.data : [], error: state.key === key ? state.error : "", loading: !!path && state.key !== key };
}
