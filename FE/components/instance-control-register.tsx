"use client";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

import { useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { StatusBadge } from "@/components/status-badge";
import { Input } from "@/components/ui/input";
import type { InstanceControlRegisterRow, LatestJudgment } from "@/lib/api-types";

const labels: Record<LatestJudgment, string> = {
  passed: "Pass · 통과", failed: "Fail · 실패", untested: "미시험", blocked: "시험 불가", inconclusive: "판정 보류",
};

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
      <div className="grid gap-2 sm:grid-cols-3">
        <Input className="sm:max-w-xs" aria-label="통제 ID 또는 제목 검색" placeholder="통제 ID 또는 제목 검색" value={query} onChange={event => setQuery(event.target.value)} />
        <NativeSelect aria-label="보안 도메인 필터" value={domain} onChange={event => setDomain(event.target.value)}><NativeSelectOption value="">전체 도메인</NativeSelectOption>{domains.map(value => <NativeSelectOption key={value}>{value}</NativeSelectOption>)}</NativeSelect>
        <NativeSelect aria-label="최신 시험 결과 필터" value={judgment} onChange={event => setJudgment(event.target.value)}><NativeSelectOption value="">전체 시험 결과</NativeSelectOption>{Object.entries(labels).map(([value, label]) => <NativeSelectOption key={value} value={value}>{label}</NativeSelectOption>)}</NativeSelect>
      </div>
    </div>
    <div className="overflow-x-auto"><Table stack="cards" className="table-auto w-full min-w-[640px] text-left text-sm">
      <TableHeader><TableRow className="border-b"><TableHead className="p-4">Common Control</TableHead><TableHead className="p-4">도메인</TableHead><TableHead className="p-4">최신 시험</TableHead><TableHead className="p-4">담당자</TableHead></TableRow></TableHeader>
      <TableBody>{filtered.map(row => <TableRow data-buddy-target={`control:${row.instance_control_id}`} className="border-b" key={row.instance_control_id}>
        <TableCell className="p-4"><a className="no-underline transition-colors hover:text-accent-foreground" href={`/control-items/${row.instance_control_id}`}><span className="block font-mono text-xs">{row.common_control.control_key}</span>{row.common_control.title}</a></TableCell>
        <TableCell className="p-4" data-label="도메인">{row.common_control.domain}</TableCell>
        <TableCell className="p-4" data-label="최신 시험">
          <StatusBadge status={labels[row.latest_judgment]} />
          <div className="mt-2 space-y-0.5 whitespace-nowrap text-xs text-muted-foreground">
            <p>{row.latest_tested_at ? <time dateTime={row.latest_tested_at}>{row.latest_tested_at.slice(0, 10)}</time> : "시험 이력 없음"}</p>
            <p>증적 {row.evidence_count}건</p>
          </div>
        </TableCell>
        <TableCell className="p-4" data-label="담당자">{row.owner.display_name}</TableCell>
      </TableRow>)}{!filtered.length && <TableRow><TableCell className="p-8 text-center" colSpan={4}>조건에 맞는 통제가 없습니다.</TableCell></TableRow>}</TableBody>
    </Table></div>
  </section>;
}
