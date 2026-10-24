import type { LiveVerificationObservation } from "@/lib/api-types";

import { ReferenceLink } from "@/components/reference-link";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

function formatObservedAt(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf())
    ? value
    : new Intl.DateTimeFormat("ko-KR", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Seoul" }).format(date);
}

/**
 * Describes the immutable NetBox baseline that the most recently saved
 * SNS-C-01 observation was evaluated against. This intentionally consumes
 * saved observations only; opening the detail screen never contacts NetBox.
 */
export function NetBoxNetworkBaselineSummary({ observations }: { observations: LiveVerificationObservation[] }) {
  const baselines = observations.filter((item) => item.kind === "network_baseline");

  return <Card className="min-w-0">
    <CardHeader className="border-b">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <CardTitle>NetBox 기준선 설정</CardTitle>
          <CardDescription className="mt-1">SNS-C-01이 가장 최근 저장된 검증에서 대조한 승인 기준입니다. 화면을 열어도 NetBox를 다시 조회하지 않습니다.</CardDescription>
        </div>
        <Badge variant="secondary">읽기 전용</Badge>
      </div>
    </CardHeader>
    <CardContent className="space-y-5 pt-6">
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">기준선 위치</p><p className="mt-1 font-medium">활성 NetBox Config Context</p></div>
        <div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">스키마</p><p className="mt-1 break-all font-mono text-sm">gapzero.netbox-network-baseline/v1</p></div>
        <div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">공개 인바운드</p><p className="mt-1 font-medium">VPC별 TCP·UDP 허용 목록</p></div>
        <div className="rounded-lg border p-3"><p className="text-xs text-muted-foreground">감사 로그</p><p className="mt-1 font-medium">VPC Flow Log 요구 여부</p></div>
      </div>

      <div className="rounded-lg border bg-muted/20 p-4 text-sm leading-6 text-muted-foreground">
        <p><span className="font-medium text-foreground">판정 방식:</span> <code>allow_internet_gateway</code>가 허용된 VPC만 인터넷 게이트웨이 기본 경로를 사용할 수 있습니다. <code>allowed_public_tcp_ports</code>와 <code>allowed_public_udp_ports</code>에 없는 전체 공개 인바운드 규칙은 실패로 처리하며, <code>require_vpc_flow_logs</code>가 참이면 VPC 범위 <code>ACTIVE · ALL</code> Flow Log가 필요합니다.</p>
      </div>

      <section aria-label="현재 저장된 NetBox 기준선">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><div><p className="font-semibold">현재 저장된 VPC별 승인값</p><p className="mt-1 text-sm text-muted-foreground">최신 불변 스냅샷에 기록된 값입니다.</p></div><Badge variant="outline">{baselines.length}개 VPC</Badge></div>
        {baselines.length ? <div className="overflow-x-auto rounded-lg border"><Table stack="cards" className="min-w-[44rem]"><TableHeader className="bg-muted/50"><TableRow><TableHead>VPC</TableHead><TableHead>승인 설정</TableHead><TableHead>수집 시각</TableHead><TableHead>기준선 원본</TableHead></TableRow></TableHeader><TableBody>{baselines.map((item) => <TableRow key={`${item.target}:${item.reference}`}><TableCell className="font-mono text-sm font-medium">{item.target}</TableCell><TableCell className="min-w-96 text-sm leading-6" data-label="승인 설정" data-stack="full">{item.summary}</TableCell><TableCell className="whitespace-nowrap text-sm" data-label="수집 시각">{formatObservedAt(item.observed_at)}</TableCell><TableCell className="text-xs text-muted-foreground" data-label="기준선 원본"><ReferenceLink reference={item.reference} source={item.source} /></TableCell></TableRow>)}</TableBody></Table></div> : <p className="rounded-lg border px-4 py-5 text-sm text-muted-foreground">VPC별 승인값이 기록된 NetBox 기준선 스냅샷이 아직 없습니다. 다음 SNS-C-01 수집 결과가 저장되면 이곳에 실제 기준선 값을 표시합니다.</p>}
      </section>
    </CardContent>
  </Card>;
}
