import type { PageContext } from "./buddy-api";

/** What screen the person is on, for 비서냥. Only page names and record ids leave the browser. */

export const SELECTION_EVENT = "biseo-nyang:selection";
export const ID12 = /^\d{12}$/;
export const KEY = /^[A-Z]{3}-[CEL]-\d{2}$/i;

export type Selection = Partial<Pick<PageContext, "instance_control_id" | "instance_id" | "evidence_id" | "issue_id" | "control_key" | "title">>;

let latest: { path: string; value: Selection } | null = null;

/** The last selection announced in this tab, so a listener that mounts later (비서냥 after the page) still sees it. */
export function latestBuddySelection(): { path: string; value: Selection } | null {
  return latest;
}

/** Pages call this when the person selects a record that the URL does not show. */
export function announceBuddySelection(selection: Selection | null): void {
  try {
    latest = { path: window.location.pathname, value: selection ?? {} };
    window.dispatchEvent(new CustomEvent(SELECTION_EVENT, { detail: selection ?? {} }));
  } catch { /* not in a browser */ }
}

export function contextFromLocation(pathname: string, params: URLSearchParams): PageContext {
  const parts = pathname.split("/").filter(Boolean);
  const id = (value: string | null | undefined) => (value && ID12.test(value) ? value : undefined);
  const key = (value: string | null | undefined) => (value && KEY.test(value) ? value.toUpperCase() : undefined);
  const clean = (context: PageContext): PageContext =>
    Object.fromEntries(Object.entries(context).filter(([, value]) => value !== undefined)) as PageContext;
  if (parts.length === 0) return { page: "overview" };
  switch (parts[0]) {
    case "control-items":
      return clean({ page: id(parts[1]) ? "control" : "other", instance_control_id: id(parts[1]), tab: params.get("tab")?.slice(0, 20) || undefined });
    case "instances":
      return parts[1] ? clean({ page: "instance", instance_id: id(parts[1]) }) : { page: "instances" };
    case "controls":
    case "framework-releases": {
      const control = key(params.get("control")) ?? key(parts[0] === "controls" ? parts[1] : undefined);
      return clean({ page: control ? "catalog_control" : "catalog", control_key: control, release_id: id(parts[0] === "framework-releases" ? parts[1] : undefined) });
    }
    case "evidence":
      return parts[1] === "audit-package" ? { page: "audit_package" } : clean({ page: "evidence", evidence_id: id(params.get("evidence")), instance_id: id(params.get("instance")) });
    case "internal-management":
      return { page: "internal_management" };
    case "improvements":
      return clean({ page: "improvements", issue_id: id(params.get("issue")), instance_id: id(params.get("instance")) });
    default:
      return { page: "other" };
  }
}

export const pageLabels: Record<PageContext["page"], string> = {
  overview: "운영 개요", control: "통제 상세", instance: "인스턴스", instances: "인스턴스 목록", evidence: "증적 관리",
  audit_package: "감사 증적 묶음", internal_management: "사내 관리", improvements: "개선·예외", catalog: "프레임워크 항목",
  catalog_control: "통제 카탈로그", other: "이 화면",
};
