"use client";

import { useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { CircleCheck, CircleHelp, CircleMinus, CircleX, Clock3, type LucideIcon } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import type { InstanceControlRegisterRow, LatestJudgment } from "@/lib/api-types";

const labels: Record<LatestJudgment, string> = {
  passed: "Pass · 통과", failed: "Fail · 실패", untested: "미시험", blocked: "시험 불가", inconclusive: "판정 보류",
};
const judgmentIcons: Record<LatestJudgment, LucideIcon> = {
  passed: CircleCheck, failed: CircleX, untested: Clock3, blocked: CircleMinus, inconclusive: CircleHelp,
};

function JudgmentBadge({ judgment }: { judgment: LatestJudgment }) {
  const Icon = judgmentIcons[judgment];
  return <Badge variant="outline" className="control-judgment-badge gap-1.5 px-2.5 py-1 text-xs font-semibold [&>svg]:size-4" data-judgment={judgment}>
    <Icon aria-hidden="true" />{labels[judgment]}
  </Badge>;
}

export function InstanceControlRegister({ rows }: { rows: InstanceControlRegisterRow[] }) {
  const searchParams = useSearchParams();
  const [query, setQuery] = useState("");
  const [domain, setDomain] = useState(searchParams.get("domain") ?? "");
  const [judgment, setJudgment] = useState(searchParams.get("judgment") ?? "");
  const domains = [...new Set(rows.map(row => row.common_control.domain))];
  const filtered = useMemo(() => rows.filter(row =>
    (!domain || row.common_control.domain === domain) &&
    (!judgment || row.latest_judgment === judgment) &&
    (row.common_control.control_key + " " + row.common_control.title).toLowerCase().includes(query.trim().toLowerCase()),
  ), [rows, query, domain, judgment]);
  return <section className="mt-6 overflow-hidden rounded-lg border bg-card" aria-labelledby="control-table-title">
    <div className="space-y-3 border-b p-4">
      <h2 id="control-table-title" className="font-semibold">Common Control · {filtered.length} / {rows.length}건</h2>
      <p className="text-sm text-muted-foreground">통제명을 선택하면 해당 Instance의 통제 상세로 이동합니다. 실패 시험은 상세 화면의 개선·예외 탭에서 후속 조치합니다.</p>
      <div className="flex flex-wrap gap-2">
        <Input className="sm:max-w-xs" aria-label="통제 ID 또는 제목 검색" placeholder="통제 ID 또는 제목 검색" value={query} onChange={event => setQuery(event.target.value)} />
        <select className="rounded-md border bg-background px-3 text-sm" aria-label="보안 도메인 필터" value={domain} onChange={event => setDomain(event.target.value)}><option value="">전체 도메인</option>{domains.map(value => <option key={value}>{value}</option>)}</select>
        <select className="rounded-md border bg-background px-3 text-sm" aria-label="최신 시험 결과 필터" value={judgment} onChange={event => setJudgment(event.target.value)}><option value="">전체 시험 결과</option>{Object.entries(labels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select>
      </div>
    </div>
    <div className="overflow-x-auto"><table className="w-full min-w-[640px] text-left text-sm">
      <thead><tr className="border-b"><th className="p-4">Common Control</th><th className="p-4">도메인</th><th className="p-4">최신 시험</th><th className="p-4">담당자</th></tr></thead>
      <tbody>{filtered.map(row => <tr className="border-b" key={row.instance_control_id}>
        <td className="p-4"><a className="no-underline transition-colors hover:text-accent-foreground" href={`/control-items/${row.instance_control_id}`}><span className="block font-mono text-xs">{row.common_control.control_key}</span>{row.common_control.title}</a></td>
        <td className="p-4">{row.common_control.domain}</td>
        <td className="p-4">
          <JudgmentBadge judgment={row.latest_judgment} />
          <div className="mt-2 space-y-0.5 whitespace-nowrap text-xs text-muted-foreground">
            <p>{row.latest_tested_at ? <time dateTime={row.latest_tested_at}>{row.latest_tested_at.slice(0, 10)}</time> : "시험 이력 없음"}</p>
            <p>증적 {row.evidence_count}건</p>
          </div>
        </td>
        <td className="p-4">{row.owner.display_name}</td>
      </tr>)}{!filtered.length && <tr><td className="p-8 text-center" colSpan={4}>조건에 맞는 통제가 없습니다.</td></tr>}</tbody>
    </table></div>
  </section>;
}
