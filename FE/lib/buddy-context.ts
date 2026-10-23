"use client";

import { useEffect, useMemo, useState } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import type { PageContext } from "./buddy-api";
import { contextFromLocation, ID12, KEY, latestBuddySelection, SELECTION_EVENT, type Selection } from "./buddy-page-context";

export { announceBuddySelection, contextFromLocation, pageLabels } from "./buddy-page-context";

export function usePageContext(): PageContext {
  const pathname = usePathname() ?? "/";
  const search = useSearchParams();
  const query = search?.toString() ?? "";
  const [selection, setSelection] = useState<{ path: string; value: Selection }>({ path: "", value: {} });
  useEffect(() => {
    const onSelect = (event: Event) => {
      const detail = (event as CustomEvent<unknown>).detail;
      const value = detail && typeof detail === "object" ? detail as Selection : {};
      setSelection({ path: window.location.pathname, value });
    };
    window.addEventListener(SELECTION_EVENT, onSelect);
    // The page may have announced before this listener existed (its effects run first).
    const catchUp = window.setTimeout(() => { const last = latestBuddySelection(); if (last) setSelection(last); }, 0);
    return () => { window.clearTimeout(catchUp); window.removeEventListener(SELECTION_EVENT, onSelect); };
  }, []);
  return useMemo(() => {
    const base = contextFromLocation(pathname, new URLSearchParams(query));
    // A selection belongs to the page it was made on; moving to another page drops it.
    if (selection.path !== pathname) return base;
    const merged: PageContext = { ...base };
    const value = selection.value;
    if (value.instance_control_id && ID12.test(value.instance_control_id)) merged.instance_control_id = value.instance_control_id;
    if (value.instance_id && ID12.test(value.instance_id)) merged.instance_id = value.instance_id;
    if (value.evidence_id && ID12.test(value.evidence_id)) merged.evidence_id = value.evidence_id;
    if (value.issue_id && ID12.test(value.issue_id)) merged.issue_id = value.issue_id;
    if (value.control_key && KEY.test(value.control_key)) {
      merged.control_key = value.control_key.toUpperCase();
      if (merged.page === "catalog") merged.page = "catalog_control";
    }
    if (value.title) merged.title = String(value.title).slice(0, 80);
    return merged;
  }, [pathname, query, selection]);
}
