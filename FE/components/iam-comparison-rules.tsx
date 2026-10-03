"use client";

import { useState } from "react";
import { AlertCircle, CheckCircle2, RotateCcw, Save } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";

type ComparisonRules = {
  joinStrategy: "entra-upn-login" | "entra-email-login";
  aliases: string;
  disabledAccountHandling: "remove-access" | "review-exception";
  serviceAccountPatterns: string;
  serviceOwnerRule: "owner-and-review" | "owner-only";
  maximumReviewAgeDays: string;
  exceptionsNeedExpiry: boolean;
};

const STORAGE_KEY = "gapzero:iam-c-01:comparison-rules:v1";

const defaultRules: ComparisonRules = {
  joinStrategy: "entra-upn-login",
  aliases: "",
  disabledAccountHandling: "remove-access",
  serviceAccountPatterns: "svc-*, bot-*, github-actions-*",
  serviceOwnerRule: "owner-and-review",
  maximumReviewAgeDays: "90",
  exceptionsNeedExpiry: true,
};

function readRules(value: unknown): ComparisonRules | null {
  if (!value || typeof value !== "object") return null;
  const rules = value as Partial<ComparisonRules>;
  if (
    (rules.joinStrategy !== "entra-upn-login" && rules.joinStrategy !== "entra-email-login")
    || (rules.disabledAccountHandling !== "remove-access" && rules.disabledAccountHandling !== "review-exception")
    || (rules.serviceOwnerRule !== "owner-and-review" && rules.serviceOwnerRule !== "owner-only")
    || typeof rules.aliases !== "string"
    || typeof rules.serviceAccountPatterns !== "string"
    || typeof rules.maximumReviewAgeDays !== "string"
    || typeof rules.exceptionsNeedExpiry !== "boolean"
  ) return null;
  return rules as ComparisonRules;
}

function initialState() {
  if (typeof window === "undefined") return { rules: defaultRules, storageState: "unsaved" as const };
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    const rules = saved ? readRules(JSON.parse(saved)) : null;
    return rules ? { rules, storageState: "saved" as const } : { rules: defaultRules, storageState: "unsaved" as const };
  } catch {
    return { rules: defaultRules, storageState: "unavailable" as const };
  }
}

const blockers = [
  {
    source: "Microsoft Entra ID",
    reason: "UPN과 employeeId는 Entra 내부 식별자라 AWS IAM 사용자명·GitHub 로그인과 자동으로 연결되지 않습니다.",
    action: "아래 기본 매칭 방식과 별칭 매핑을 정해 사람 계정의 기준 키를 고정하세요.",
  },
  {
    source: "AWS IAM",
    reason: "Credential Report에는 사용자명만 있고, 서비스 계정 소유자와 최근 검토일은 포함되지 않습니다.",
    action: "서비스 계정에는 owner·reviewed_at 태그 또는 동등한 승인 대장을 수집하세요.",
  },
  {
    source: "GitHub",
    reason: "조직 구성원 응답은 로그인만 제공하며, 100건 이상이면 현재 수집 범위가 완전한지도 확인할 수 없습니다.",
    action: "전체 페이지를 수집하고 SSO/SCIM 또는 승인된 별칭 대장으로 사람·서비스 계정을 연결하세요.",
  },
];

export function IamComparisonRules() {
  const [state, setState] = useState(initialState);
  const { rules, storageState } = state;

  const update = <Key extends keyof ComparisonRules>(key: Key, value: ComparisonRules[Key]) => {
    setState((current) => ({
      rules: { ...current.rules, [key]: value },
      storageState: current.storageState === "unavailable" ? "unavailable" : "unsaved",
    }));
  };

  const saveRules = () => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(rules));
      setState((current) => ({ ...current, storageState: "saved" }));
    } catch {
      setState((current) => ({ ...current, storageState: "unavailable" }));
    }
  };

  const applyRecommendedRules = () => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(defaultRules));
      setState({ rules: defaultRules, storageState: "saved" });
    } catch {
      setState({ rules: defaultRules, storageState: "unavailable" });
    }
  };

  const resetRules = () => {
    try {
      window.localStorage.removeItem(STORAGE_KEY);
      setState({ rules: defaultRules, storageState: "unsaved" });
    } catch {
      setState({ rules: defaultRules, storageState: "unavailable" });
    }
  };

  const storageLabel = storageState === "saved"
    ? "이 브라우저에 저장됨"
    : storageState === "unavailable"
      ? "브라우저 저장소를 사용할 수 없음"
      : "저장 전";

  return <Card aria-label="IAM-C-01 대조 규칙" className="min-w-0">
    <CardHeader className="border-b">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <CardTitle>대조 규칙</CardTitle>
          <CardDescription className="mt-1">Entra ID·AWS IAM·GitHub 계정을 같은 기준으로 대조합니다.</CardDescription>
        </div>
        <Badge variant={storageState === "saved" ? "secondary" : "outline"}>{storageLabel}</Badge>
      </div>
    </CardHeader>
    <CardContent className="space-y-6 pt-6">
      <section aria-labelledby="recommended-rule-title" className="rounded-lg border bg-muted/20 p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h3 className="font-semibold" id="recommended-rule-title">권장 규칙을 한 번에 적용</h3>
            <p className="mt-1 max-w-3xl text-sm leading-6 text-muted-foreground">UPN 로컬 파트로 사람 계정을 연결하고, 비활성 계정의 접근은 차단하며, 서비스 계정에는 소유자·90일 검토일·예외 만료일을 요구합니다.</p>
          </div>
          <Button onClick={applyRecommendedRules} type="button"><CheckCircle2 /> {storageState === "saved" ? "권장 규칙 다시 적용" : "권장 규칙 한 번에 적용"}</Button>
        </div>
        <p aria-live="polite" className="mt-4 text-sm text-muted-foreground">{storageState === "saved" ? "권장 규칙이 이 브라우저에 저장되어 있습니다. 세부 설정은 필요할 때만 열어 변경하세요." : "기본 환경이라면 별도 입력 없이 이 버튼 한 번으로 시작할 수 있습니다."}</p>
      </section>

      <details className="rounded-lg border">
        <summary className="cursor-pointer px-4 py-3 font-medium">왜 아직 평가 불가인가요?</summary>
        <div className="space-y-4 border-t p-4">
          <Alert>
            <AlertCircle aria-hidden="true" />
            <AlertTitle>평가 불가가 남는 이유</AlertTitle>
            <AlertDescription>각 제공자는 계정 목록만 반환합니다. 계정 식별자·서비스 계정 소유자·예외 만료 규칙이 없으면 서로 다른 목록을 통과 또는 실패로 판정할 수 없습니다.</AlertDescription>
          </Alert>
          <div className="grid gap-3 lg:grid-cols-3">
            {blockers.map((blocker) => <section className="rounded-lg border p-4" key={blocker.source}>
              <p className="text-sm font-semibold">{blocker.source}</p>
              <p className="mt-2 text-sm leading-6 text-muted-foreground">{blocker.reason}</p>
              <p className="mt-3 text-sm leading-6"><span className="font-medium">해결:</span> {blocker.action}</p>
            </section>)}
          </div>
        </div>
      </details>

      <form className="space-y-5" onSubmit={(event) => { event.preventDefault(); saveRules(); }}>
        <details className="rounded-lg border">
          <summary className="cursor-pointer px-4 py-3 font-medium">세부 규칙 직접 조정</summary>
          <div className="space-y-5 border-t p-4">
            <p className="text-sm leading-6 text-muted-foreground">별칭이 있거나 서비스 계정 정책이 다를 때만 변경하세요. 변경 후에는 아래 저장 버튼을 누릅니다.</p>
        <section aria-labelledby="person-account-rule-title" className="rounded-lg border">
          <div className="border-b bg-muted/30 px-4 py-3"><h3 className="font-semibold" id="person-account-rule-title">사람 계정 연결</h3><p className="mt-1 text-sm text-muted-foreground">Entra ID를 기준으로 AWS IAM과 GitHub의 사람 계정을 찾습니다.</p></div>
          <div className="grid gap-4 p-4 md:grid-cols-2">
            <div className="grid gap-2">
              <Label htmlFor="iam-c-01-join-strategy">기본 매칭 방식</Label>
              <Select onValueChange={(value) => update("joinStrategy", value as ComparisonRules["joinStrategy"])} value={rules.joinStrategy}>
                <SelectTrigger className="w-full" id="iam-c-01-join-strategy"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="entra-upn-login">Entra UPN의 로컬 파트 ↔ IAM 사용자명 ↔ GitHub 로그인</SelectItem>
                  <SelectItem value="entra-email-login">정규화한 Entra 이메일 ↔ 승인된 IAM·GitHub 별칭</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-2">
              <Label htmlFor="iam-c-01-disabled-account-handling">비활성 Entra 계정 처리</Label>
              <Select onValueChange={(value) => update("disabledAccountHandling", value as ComparisonRules["disabledAccountHandling"])} value={rules.disabledAccountHandling}>
                <SelectTrigger className="w-full" id="iam-c-01-disabled-account-handling"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="remove-access">AWS IAM·GitHub 접근이 없으면 통과</SelectItem>
                  <SelectItem value="review-exception">승인된 예외가 있으면 검토 대상으로 유지</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-2 md:col-span-2">
              <Label htmlFor="iam-c-01-aliases">승인된 별칭 매핑</Label>
              <Textarea id="iam-c-01-aliases" onChange={(event) => update("aliases", event.target.value)} placeholder="한 줄에 하나씩 입력: entra-upn = aws-iam-user = github-login" value={rules.aliases} />
              <p className="text-xs text-muted-foreground">동일 사용자의 표기가 다른 경우만 등록합니다. 매핑되지 않은 계정은 통과가 아니라 검토 대상으로 남깁니다.</p>
            </div>
          </div>
        </section>

        <section aria-labelledby="service-account-rule-title" className="rounded-lg border">
          <div className="border-b bg-muted/30 px-4 py-3"><h3 className="font-semibold" id="service-account-rule-title">서비스 계정 소유·검토</h3><p className="mt-1 text-sm text-muted-foreground">사람 계정과 다른 이름 규칙을 쓰는 자동화 계정의 책임 소재를 확인합니다.</p></div>
          <div className="grid gap-4 p-4 md:grid-cols-2">
            <div className="grid gap-2">
              <Label htmlFor="iam-c-01-service-patterns">서비스 계정 패턴</Label>
              <Input id="iam-c-01-service-patterns" onChange={(event) => update("serviceAccountPatterns", event.target.value)} value={rules.serviceAccountPatterns} />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="iam-c-01-service-owner-rule">필수 소유자 정보</Label>
              <Select onValueChange={(value) => update("serviceOwnerRule", value as ComparisonRules["serviceOwnerRule"])} value={rules.serviceOwnerRule}>
                <SelectTrigger className="w-full" id="iam-c-01-service-owner-rule"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="owner-and-review">owner와 reviewed_at 모두 필요</SelectItem>
                  <SelectItem value="owner-only">owner만 필요</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-2">
              <Label htmlFor="iam-c-01-review-age">최대 검토 경과일</Label>
              <Input id="iam-c-01-review-age" max="365" min="1" onChange={(event) => update("maximumReviewAgeDays", event.target.value)} type="number" value={rules.maximumReviewAgeDays} />
            </div>
            <div className="flex items-start gap-3 rounded-md border bg-muted/20 p-3">
              <Switch aria-label="예외 만료일 필수" checked={rules.exceptionsNeedExpiry} id="iam-c-01-exception-expiry" onCheckedChange={(checked) => update("exceptionsNeedExpiry", checked)} />
              <div><Label htmlFor="iam-c-01-exception-expiry">예외에는 만료일을 필수로 지정</Label><p className="mt-1 text-xs leading-5 text-muted-foreground">만료된 예외는 대조에서 자동 허용하지 않습니다.</p></div>
            </div>
          </div>
        </section>
          </div>
        </details>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-5">
          <p className="max-w-3xl text-xs leading-5 text-muted-foreground">이 규칙은 현재 브라우저에만 저장됩니다. 실제 통과·실패 판정에는 다음 수집 주기에서 전체 GitHub 페이지, AWS IAM 소유자·검토 정보, 그리고 이 규칙을 서버 판정기에 연결해야 합니다.</p>
          <div className="flex gap-2"><Button onClick={resetRules} type="button" variant="outline"><RotateCcw /> 기본값으로 되돌리기</Button><Button type="submit"><Save /> 대조 규칙 저장</Button></div>
        </div>
      </form>
    </CardContent>
  </Card>;
}
