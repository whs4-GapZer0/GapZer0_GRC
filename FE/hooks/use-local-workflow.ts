"use client";

import { useSyncExternalStore } from "react";
import { storeSchema, type Issue } from "@/lib/local-workflow";

const KEY = "gapzero.local-workflow.v1";
type Snapshot = { records: Issue[]; ready: boolean; error: string };
const serverSnapshot: Snapshot = { records: [], ready: false, error: "" };
let snapshot = serverSnapshot;
const listeners = new Set<() => void>();
function emit() { listeners.forEach(listener => listener()); }
function load() {
  try {
    const raw = localStorage.getItem(KEY);
    snapshot = { records: raw ? storeSchema.parse(JSON.parse(raw)).records : [], ready: true, error: "" };
  } catch {
    snapshot = { ...snapshot, ready: true, error: "로컬 저장 데이터를 읽을 수 없습니다. 브라우저 저장 권한 또는 데이터 형식을 확인하세요. 기존 데이터는 덮어쓰지 않습니다." };
  }
  emit();
}
function subscribe(listener: () => void) {
  listeners.add(listener);
  if (listeners.size === 1) {
    load();
    window.addEventListener("storage", onStorage);
  }
  return () => {
    listeners.delete(listener);
    if (!listeners.size) window.removeEventListener("storage", onStorage);
  };
}
function onStorage(event: StorageEvent) { if (event.key === KEY || event.key === null) load(); }
function save(update: (records: Issue[]) => Issue[]) {
  if (snapshot.error) throw new Error(snapshot.error);
  // Re-read before updating so another tab's recent edits are not silently replaced.
  const raw = localStorage.getItem(KEY);
  const records = raw ? storeSchema.parse(JSON.parse(raw)).records : [];
  const next = storeSchema.parse({ version: 1, records: update(records) });
  localStorage.setItem(KEY, JSON.stringify(next));
  snapshot = { records: next.records, ready: true, error: "" };
  emit();
}
export function useLocalWorkflow() {
  const state = useSyncExternalStore(subscribe, () => snapshot, () => serverSnapshot);
  return { ...state, save };
}
