"use client";

import { useEffect, useState } from "react";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
import { FrameworkError } from "@/components/framework-navigation";
import { getFrameworkControl, type CatalogControl, type FrameworkControlDetail } from "@/lib/api-framework-service";

const classes = { common: "Common", enhancement: "Enhancement", local: "Local" } as const;
function DetailText({ value }: { value?: string }) {
  return <p className="whitespace-pre-line text-sm leading-7 wrap-anywhere">{value?.trim() ? value : "미등록"}</p>;
}

/** Mount with a release/control key so changing selection resets state and cancels the previous request. */
export function CommonControlDetail({ releaseId, summary }: { releaseId: string; summary: CatalogControl }) {
  const [detail, setDetail] = useState<FrameworkControlDetail | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    getFrameworkControl(releaseId, summary.id, controller.signal)
      .then(value => { if (!controller.signal.aborted) setDetail(value); })
      .catch(cause => { if (!controller.signal.aborted) setError(cause instanceof Error ? cause : new Error("통제 상세를 불러오지 못했습니다.")); });
    return () => controller.abort();
  }, [releaseId, summary.id, attempt]);

  const control = detail ?? summary;
  const metadata = [
    ["도메인", control.domain],
    ["담당 역할 · Control Owner", control.responsible_role],
    ...(detail ? [["적용 조건", detail.scope_statement], ["협업 역할 · Stakeholders", detail.stakeholders]] : []),
    ["ISMS-P", control.mapped_isms_p_items.join(", ") || "직접 매핑 없음"],
    ["NIST CSF", control.mapped_csf_items.join(", ") || "직접 매핑 없음"],
    ["조회 권한이 있는 생성된 통제 항목 수", `${detail?.instance_control_count ?? summary.instance_control_count}개`],
  ];
  const criteria = detail ? [
    { id: "implementation", label: "Implementation Guide · 구현 가이드", value: detail.implementation_guidance },
    { id: "assessment", label: "Assessment Questions · 평가 질문", value: detail.assessment_question },
    { id: "evidence", label: "Evidence · 증적 요구사항", value: detail.evidence_requirements },
  ] : [];

  return <div className="space-y-6">
    <div className="flex flex-wrap items-center gap-2"><Badge variant="secondary">{classes[control.control_class]}</Badge><span className="font-mono text-sm">{control.control_key}</span>{detail && <span className="text-xs text-muted-foreground">통제 내용 v{detail.version}</span>}</div>
    {detail && <section className="space-y-2"><h2 className="font-semibold">Control Objective · 통제 목적</h2><DetailText value={detail.objective} /></section>}
    <section className="space-y-2"><h2 className="font-semibold">Control Statement · 통제 요구사항</h2><DetailText value={control.statement} /></section>
    <dl className="space-y-4 text-sm">{metadata.map(([label, value]) => <div key={label}><dt className="mb-1 text-muted-foreground">{label}</dt><dd><DetailText value={value} /></dd></div>)}</dl>
    {!detail && !error && <p role="status" className="text-sm text-muted-foreground">운영·평가 기준과 상세 설명을 불러오는 중입니다.</p>}
    {error && <div className="space-y-2"><p className="text-sm text-muted-foreground">목록의 요약 정보입니다. 상세 설명을 표시하려면 다시 불러오세요.</p><FrameworkError error={error} retry={() => { setError(null); setDetail(null); setAttempt(value => value + 1); }} /></div>}
    {detail && <>
      <section className="space-y-3" aria-label="운영·평가 기준"><h2 className="font-semibold">운영·평가 기준</h2>
        <Accordion type="multiple" defaultValue={["implementation", "assessment", "evidence"]} className="rounded-xl border px-4">{criteria.map(item => <AccordionItem key={item.id} value={item.id}><AccordionTrigger className="leading-6">{item.label}</AccordionTrigger><AccordionContent><DetailText value={item.value} /></AccordionContent></AccordionItem>)}</Accordion>
      </section>
      <section className="space-y-3" aria-label="매핑 보완 설명"><h2 className="font-semibold">매핑 보완 설명</h2>
        <Accordion type="multiple" className="rounded-xl border px-4">
          <AccordionItem value="isms-limitation"><AccordionTrigger className="leading-6">ISMS-P Limitation · 국내 기준의 한계·보완 근거</AccordionTrigger><AccordionContent><DetailText value={detail.isms_p_limitation} /></AccordionContent></AccordionItem>
          <AccordionItem value="csf-coverage"><AccordionTrigger className="leading-6">CSF Coverage · CSF 결과 기여 범위</AccordionTrigger><AccordionContent><DetailText value={detail.csf_coverage} /></AccordionContent></AccordionItem>
        </Accordion>
      </section>
    </>}
  </div>;
}
