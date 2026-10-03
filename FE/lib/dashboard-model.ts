import type { EvidenceDetail, EvidenceRequest, InstanceControlEvidenceLinkItem, InstanceControlRegisterRow, EvidenceVersionDetail } from "./api-types";
import type { Issue } from "./local-workflow";

export type DashboardTask = { id: string; title: string; kind: string; owner: string; due: string | null; status: string; href: string; priority: number };
export type DashboardSource = {
  instanceId: string;
  asOf: string;
  evidenceAsOf: string;
  rows: InstanceControlRegisterRow[];
  links: InstanceControlEvidenceLinkItem[];
  assets: EvidenceDetail[];
  requests: EvidenceRequest[];
};
export type TaskFilter = "all" | "overdue" | "week";

export function seoulDay(value: string) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(value));
}
export function daysAway(day: string, today: string) {
  return Math.round((Date.parse(day + "T00:00:00Z") - Date.parse(today + "T00:00:00Z")) / 86400000);
}
export function filterTasks(tasks: DashboardTask[], filter: TaskFilter, today: string) {
  return tasks.filter(task => filter === "all" || (task.due !== null && (filter === "overdue" ? daysAway(task.due, today) < 0 : daysAway(task.due, today) >= 0 && daysAway(task.due, today) <= 7)));
}
export function usableVersion(version: EvidenceVersionDetail, asOf: string) {
  return version.review_status === "accepted" && version.content_status === "available" && version.storage_state === "stored"
    && version.reviewed_at !== null && Date.parse(version.reviewed_at) <= Date.parse(asOf)
    && (!version.expires_at || Date.parse(version.expires_at) > Date.parse(asOf));
}
export function buildDashboard(source: DashboardSource, issues: Issue[], today: string) {
  const rows = [...new Map(source.rows.map(row => [row.instance_control_id, row])).values()];
  const controls = new Set(rows.map(row => row.instance_control_id));
  const assets = new Map(source.assets.map(asset => [asset.id, asset]));
  const links = source.links.filter(link => controls.has(link.evidence_link.instance_control_id) && link.evidence_link.status === "active");
  const covered = new Set(links.filter(link => {
    const asset = assets.get(link.evidence_asset.id);
    const id = link.evidence_link.link_mode === "snapshot" ? link.evidence_link.evidence_version_id : link.usable_version?.id;
    const version = asset?.versions.find(version => version.id === id);
    return version && usableVersion(version, source.evidenceAsOf);
  }).map(link => link.evidence_link.instance_control_id));
  const activeIssues = [...new Map(issues.filter(issue => issue.instanceId === source.instanceId && issue.state !== "closed").map(issue => [issue.id, issue])).values()];
  const tasks: DashboardTask[] = [];
  for (const row of rows.filter(row => row.latest_judgment === "failed")) tasks.push({
    id: `test:${row.instance_control_id}`, title: row.common_control.title, kind: "실패 결과 검토", owner: row.owner.display_name,
    due: null, status: "원인·영향 검토 필요", href: `/control-items/${encodeURIComponent(row.instance_control_id)}?tab=test`, priority: 2,
  });
  for (const request of source.requests.filter(request => controls.has(request.instance_control_id) && !["accepted", "cancelled", "superseded"].includes(request.status))) tasks.push({
    id: `request:${request.id}`, title: request.title, kind: "증적 요청", owner: request.assignee?.display_name ?? "미지정", due: seoulDay(request.due_at),
    status: request.status === "submitted" || request.status === "in_review" ? "제출 검토 대기" : request.status === "rejected" ? "재제출 필요" : "제출 대기",
    href: `/control-items/${request.instance_control_id}?tab=evidence`, priority: 3,
  });
  // One task per asset even when the same evidence supports several controls.
  for (const assetId of new Set(links.map(link => link.evidence_asset.id))) {
    const asset = assets.get(assetId);
    const latest = asset?.latest_version;
    if (!asset || !latest) continue;
    const due = latest.expires_at ? seoulDay(latest.expires_at) : null;
    const needsReview = latest.review_status !== "accepted";
    if (needsReview || (due && daysAway(due, today) <= 7)) tasks.push({
      id: `asset:${asset.id}`, title: asset.title, kind: "증적 확인", owner: asset.versions.find(v => v.id === latest.id)?.reviewer?.display_name ?? "미지정", due,
      status: needsReview ? (latest.review_status === "pending_review" ? "검토 대기" : "보완 필요") : "유효기간 확인",
      href: `/evidence?evidence=${encodeURIComponent(asset.id)}&instance=${encodeURIComponent(source.instanceId)}`, priority: 3,
    });
  }
  for (const issue of activeIssues) {
    const exception = issue.exception?.status === "approved" ? issue.exception : null;
    tasks.push({ id: `issue:${issue.id}`, title: issue.controlTitle, kind: exception ? "예외 재검토" : "개선과제", owner: issue.owner,
      due: exception?.expiresOn ?? issue.dueOn,
      status: exception ? "승인된 예외" : issue.exception?.status === "requested" ? "예외 승인 대기" : { open: "개선 진행", retest_pending: "재시험 대기", verified: "종결 검토", closed: "종결" }[issue.state],
      href: issue.controlId ? `/control-items/${encodeURIComponent(issue.controlId)}?tab=issue` : "/improvements", priority: 3 });
  }
  const uniqueTasks = [...new Map(tasks.map(task => [task.id, task])).values()].map(task => ({ ...task,
    priority: task.due && daysAway(task.due, today) < 0 ? 0 : task.due && daysAway(task.due, today) <= 7 ? 1 : task.priority,
  })).sort((a, b) => a.priority - b.priority || (a.due ?? "9999").localeCompare(b.due ?? "9999") || a.id.localeCompare(b.id));
  const domains = [...new Set(rows.map(row => row.common_control.domain))].map(name => {
    const items = rows.filter(row => row.common_control.domain === name);
    return { name, total: items.length, passed: items.filter(row => row.latest_judgment === "passed").length,
      failed: items.filter(row => row.latest_judgment === "failed").length, untested: items.filter(row => row.latest_judgment === "untested").length,
      pending: items.filter(row => ["blocked", "inconclusive"].includes(row.latest_judgment)).length };
  });
  return { total: rows.length, passed: rows.filter(row => row.latest_judgment === "passed").length, covered: covered.size, coveredIds: covered, openIssues: activeIssues.length, tasks: uniqueTasks, domains };
}
