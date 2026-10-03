"use client";
import { useEffect, useState } from "react";
import { api, type Page } from "@/lib/grc-api";
import { assignableActors } from "@/lib/evidence-mock-data";
import type { ActorReference } from "@/lib/api-types";

export type ExecutionPermissions = { can_read: boolean; can_execute: boolean; assignee_id: string | null };
export type Assignment = { resource_id: string; permissions: ExecutionPermissions };

export function useAssignment(path: string | null) {
  const [state, setState] = useState<{ path: string; data: Assignment | null; error: string }>({ path: "", data: null, error: "" });
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    const load = () => {
      api<Assignment>(path + "/assignment", { signal: controller.signal })
        .then(data => { if (!controller.signal.aborted) setState({ path, data, error: "" }); })
        .catch(error => { if (!controller.signal.aborted) setState({ path, data: null, error: error instanceof Error ? error.message : "담당자 정보를 불러오지 못했습니다." }); });
    };
    load();
    const timer = window.setInterval(load, 30000);
    window.addEventListener("grc-assignment-changed", load);
    return () => { controller.abort(); window.clearInterval(timer); window.removeEventListener("grc-assignment-changed", load); };
  }, [path]);
  return state.path === path ? state : { path, data: null, error: "" };
}

export function useAssignableActors(enabled = true, forceLive = false) {
  const live = forceLive || process.env.NEXT_PUBLIC_EVIDENCE_API === "live";
  const [actors, setActors] = useState<ActorReference[]>(live ? [] : assignableActors);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!live || !enabled) return;
    const controller = new AbortController();
    api<Page<ActorReference>>("/users", { signal: controller.signal })
      .then(page => { if (!controller.signal.aborted) { setActors(page.data); setError(""); } })
      .catch(cause => { if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "사용자 목록을 불러오지 못했습니다."); });
    return () => controller.abort();
  }, [enabled, live]);
  return { actors, error };
}
