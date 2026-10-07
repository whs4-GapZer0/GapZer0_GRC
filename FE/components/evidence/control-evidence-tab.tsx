"use client";

import { useEffect, useState } from "react";
import { ArrowRight, Link2 } from "lucide-react";

import { NoticeBar, problemNotice, type Notice } from "@/components/evidence/evidence-shared";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { InstanceControlEvidenceLinkItem, InstanceControlId, InstanceId } from "@/lib/api-types";
import { listInstanceControlEvidenceLinks } from "@/lib/api-evidence-service";
import { formatDate, sourceLabel, webLink } from "@/lib/evidence-display";

type ControlEvidenceTabProps = {
  instanceControlId: InstanceControlId;
  instanceId: InstanceId;
  /** Kept for the caller: every control's evidence is collected automatically now, so the tab is always read-only. */
  automatedCollection?: boolean;
  ownerName?: string;
};

/** Evidence tab of an Instance Control: the collected evidence this control is judged on. Read-only. */
export function ControlEvidenceTab({ instanceControlId, instanceId }: ControlEvidenceTabProps) {
  const [links, setLinks] = useState<InstanceControlEvidenceLinkItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<Notice>(null);

  useEffect(() => {
    let cancelled = false;
    listInstanceControlEvidenceLinks(instanceControlId).then((items) => {
      if (cancelled) return;
      setLinks(items.filter((item) => item.evidence_asset.source_type === "connector"));
      setLoading(false);
    }).catch((error) => {
      if (cancelled) return;
      setNotice(problemNotice(error));
      setLoading(false);
    });
    return () => { cancelled = true; };
  }, [instanceControlId]);

  return <div className="space-y-5">
    <NoticeBar notice={notice} />

    <Card>
      <CardHeader className="gap-3 border-b">
        <div><CardTitle className="flex items-center gap-2"><Link2 className="size-4" aria-hidden="true" /> 연결된 증적 {links.length}건</CardTitle><CardDescription className="mt-1">자동 수집된 Evidence Version과 원본 정보를 확인합니다. 판정은 검증·재시험 탭에서 확인합니다.</CardDescription></div>
      </CardHeader>
      <CardContent className="divide-y p-0">
        {links.map((item) => {
          const latest = item.latest_version;
          const original = webLink(latest?.original_url);
          return <article className="grid gap-3 p-4 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center" key={item.evidence_link.id}>
            <div className="min-w-0">
              <p className="font-semibold">{item.evidence_asset.title}</p>
              <p className="mt-1 text-sm text-muted-foreground">최신 <strong className="text-foreground">{latest ? `v${latest.version_no}` : "—"}</strong>{latest ? ` · ${formatDate(latest.submitted_at)} 수집` : ""}</p>
              <p className="mt-1 text-xs text-muted-foreground">{item.evidence_asset.asset_key} · {sourceLabel(item.evidence_asset.source_type, item.evidence_asset.connector)}{item.evidence_asset.active_usage_count > 1 ? <span className="font-medium text-foreground"> · {item.evidence_asset.active_usage_count}개 통제에서 재사용 중</span> : null}</p>
            </div>
            <div className="flex flex-wrap gap-2 lg:justify-end">
              {original ? <a className={buttonVariants({ size: "sm", variant: "outline" })} href={original} rel="noreferrer" target="_blank">Drive 원본 열기 <ArrowRight aria-hidden="true" /></a> : null}
              <a className={buttonVariants({ size: "sm", variant: "ghost" })} href={`/evidence?evidence=${encodeURIComponent(item.evidence_asset.id)}&instance=${encodeURIComponent(instanceId)}`}>Evidence Version 보기 <ArrowRight aria-hidden="true" /></a>
            </div>
          </article>;
        })}
        {!loading && links.length === 0 ? <p className="p-6 text-center text-sm text-muted-foreground">연결된 증적이 없습니다.</p> : null}
        {loading ? <p className="p-6 text-center text-sm text-muted-foreground">불러오는 중…</p> : null}
      </CardContent>
    </Card>
  </div>;
}
