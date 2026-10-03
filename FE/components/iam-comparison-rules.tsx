"use client";

import { useState } from "react";
import { AlertCircle, CheckCircle2, Copy, RotateCcw, Save } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";

export const IAM_C_01_POLICY_KEY = "IAM_C_01_POLICY_JSON";
const POLICY_SCHEMA = "gapzero.iam-c-01/v1";
const STORAGE_KEY = "gapzero:iam-c-01:comparison-rules:v2";

type ComparisonRules = {
  joinStrategy: "entra-upn-login" | "entra-email-login";
  aliases: string;
  serviceAccountPatterns: string;
  serviceAccounts: string;
  serviceOwnerRule: "owner-and-review" | "owner-only";
  maximumReviewAgeDays: string;
  exceptions: string;
};

const defaultRules: ComparisonRules = {
  joinStrategy: "entra-upn-login",
  aliases: "",
  serviceAccountPatterns: "svc-*, bot-*, github-actions-*",
  serviceAccounts: "",
  serviceOwnerRule: "owner-and-review",
  maximumReviewAgeDays: "90",
  exceptions: "",
};

type Provider = "aws" | "github";
type PolicyDraft = { policy: Record<string, unknown>; problems: string[] };

const DATE = /^\d{4}-\d{2}-\d{2}$/;

function lines(value: string) {
  return value.split("\n").map((line, index) => ({ line: line.trim(), number: index + 1 })).filter(({ line }) => line && !line.startsWith("#"));
}

function fields(line: string) {
  return line.split("=").map((part) => part.trim());
}

function providerAccount(value: string): { provider: Provider; name: string } | null {
  const [provider, ...rest] = value.split(":");
  const name = rest.join(":").trim();
  return (provider === "aws" || provider === "github") && name ? { provider, name } : null;
}

/** Build the server policy JSON; malformed lines are reported, never guessed. */
export function buildIamC01Policy(rules: ComparisonRules): PolicyDraft {
  const problems: string[] = [];
  const aliases = lines(rules.aliases).flatMap(({ line, number }) => {
    const [entra = "", aws = "", github = ""] = fields(line);
    const linked = { aws: aws === "-" ? "" : aws, github: github === "-" ? "" : github };
    if (!entra || (!linked.aws && !linked.github)) {
      problems.push(`별칭 ${number}행: "entra = aws = github" 형식이어야 하고 계정이 하나 이상 필요합니다.`);
      return [];
    }
    return [{ entra, ...(linked.aws ? { aws: linked.aws } : {}), ...(linked.github ? { github: linked.github } : {}) }];
  });
  const serviceAccounts = lines(rules.serviceAccounts).flatMap(({ line, number }) => {
    const [account = "", owner = "", reviewedAt = ""] = fields(line);
    const parsed = providerAccount(account);
    if (!parsed || !owner || (reviewedAt && !DATE.test(reviewedAt))) {
      problems.push(`서비스 계정 ${number}행: "aws:이름 = 소유자 = YYYY-MM-DD" 형식이어야 합니다.`);
      return [];
    }
    return [{ ...parsed, owner, ...(reviewedAt ? { reviewed_at: reviewedAt } : {}) }];
  });
  const exceptions = lines(rules.exceptions).flatMap(({ line, number }) => {
    const [account = "", reason = "", expiresAt = ""] = fields(line);
    const parsed = providerAccount(account);
    if (!parsed || !reason || !DATE.test(expiresAt)) {
      problems.push(`예외 ${number}행: "github:이름 = 사유 = 만료일(YYYY-MM-DD)" 형식이어야 합니다.`);
      return [];
    }
    return [{ ...parsed, reason, expires_at: expiresAt }];
  });
  const maxAge = Number(rules.maximumReviewAgeDays);
  if (!Number.isInteger(maxAge) || maxAge < 1 || maxAge > 365) problems.push("최대 검토 경과일은 1~365 사이 정수여야 합니다.");
  return {
    problems,
    policy: {
      schema: POLICY_SCHEMA,
      join_strategy: rules.joinStrategy,
      aliases,
      service_account_patterns: rules.serviceAccountPatterns.split(",").map((pattern) => pattern.trim()).filter(Boolean),
      service_accounts: serviceAccounts,
      service_owner_rule: rules.serviceOwnerRule,
      max_review_age_days: Number.isInteger(maxAge) ? maxAge : 90,
      exceptions,
    },
  };
}

function readRules(value: unknown): ComparisonRules | null {
  if (!value || typeof value !== "object") return null;
  const rules = value as Partial<ComparisonRules>;
  if (
    (rules.joinStrategy !== "entra-upn-login" && rules.joinStrategy !== "entra-email-login")
    || (rules.serviceOwnerRule !== "owner-and-review" && rules.serviceOwnerRule !== "owner-only")
    || [rules.aliases, rules.serviceAccountPatterns, rules.serviceAccounts, rules.maximumReviewAgeDays, rules.exceptions].some((field) => typeof field !== "string")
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

const inconclusiveReasons = [
  { title: "정책 미등록", detail: `커넥터 시크릿에 ${IAM_C_01_POLICY_KEY}가 없거나 형식이 맞지 않으면 계정을 읽어도 판정하지 않습니다.` },
  { title: "원천 조회 실패", detail: "Microsoft Graph 사용자, AWS IAM 자격증명 보고서, GitHub 조직 구성원 중 하나라도 읽지 못하면 그 원천은 평가 불가로 남습니다. Entra를 읽지 못하면 대조 기준이 없어 전부 평가 불가입니다." },
  { title: "불완전한 목록", detail: "GitHub 구성원이 1,000명을 넘거나 IAM 자격증명 보고서가 아직 생성 중이면 일부만 보고 통과시키지 않습니다." },
];

export function IamComparisonRules() {
  const [{ rules, storageState }, setState] = useState(initialState);
  const [copyState, setCopyState] = useState<"idle" | "copied" | "failed">("idle");
  const draft = buildIamC01Policy(rules);
  const policyText = JSON.stringify(draft.policy, null, 2);

  const update = <Key extends keyof ComparisonRules>(key: Key, value: ComparisonRules[Key]) => {
    setCopyState("idle");
    setState((current) => ({
      rules: { ...current.rules, [key]: value },
      storageState: current.storageState === "unavailable" ? "unavailable" : "unsaved",
    }));
  };

  const persist = (next: ComparisonRules) => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      setState({ rules: next, storageState: "saved" });
    } catch {
      setState({ rules: next, storageState: "unavailable" });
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

  const copyPolicy = async () => {
    try {
      await navigator.clipboard.writeText(policyText);
      setCopyState("copied");
    } catch {
      setCopyState("failed");
    }
  };

  const storageLabel = storageState === "saved"
    ? "초안이 이 브라우저에 저장됨"
    : storageState === "unavailable"
      ? "브라우저 저장소를 사용할 수 없음"
      : "초안 저장 전";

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
      <Alert>
        <CheckCircle2 aria-hidden="true" />
        <AlertTitle>판정은 서버에 등록된 정책으로만 합니다</AlertTitle>
        <AlertDescription>
          수집기는 커넥터 시크릿의 <code>{IAM_C_01_POLICY_KEY}</code>를 읽어 계정마다 통과·실패를 정합니다. 이 화면은 그 JSON을 만드는 작성기이고, 여기서 저장한 초안은 판정에 반영되지 않습니다. 완성한 JSON을 보안 관리자가 시크릿에 등록하면 다음 수집부터 적용됩니다.
        </AlertDescription>
      </Alert>

      <details className="rounded-lg border">
        <summary className="cursor-pointer px-4 py-3 font-medium">판정 기준과 평가 불가 사유</summary>
        <div className="space-y-4 border-t p-4 text-sm leading-6">
          <ul className="list-disc space-y-1 pl-5">
            <li>사람 계정은 기본 매칭 방식이나 승인된 별칭으로 Entra 사용자에 연결되어야 합니다. 연결되지 않으면 실패입니다.</li>
            <li>비활성 Entra 사용자에 연결된 계정에 AWS 콘솔 암호·액세스 키 또는 GitHub 조직 구성원 자격이 남아 있으면 실패입니다.</li>
            <li>서비스 계정(패턴 일치 또는 대장 등록)은 활성 Entra 소유자와 최대 경과일 이내의 검토일이 있어야 합니다.</li>
            <li>만료일이 지나지 않은 예외만 실패한 계정을 허용합니다. AWS 루트 계정은 IAM 사용자가 아니어서 IAM-C-02에서 따로 봅니다.</li>
          </ul>
          <Alert>
            <AlertCircle aria-hidden="true" />
            <AlertTitle>평가 불가가 남는 경우</AlertTitle>
            <AlertDescription>
              <ul className="mt-1 space-y-1">{inconclusiveReasons.map((reason) => <li key={reason.title}><span className="font-medium">{reason.title}:</span> {reason.detail}</li>)}</ul>
            </AlertDescription>
          </Alert>
        </div>
      </details>

      <form className="space-y-5" onSubmit={(event) => { event.preventDefault(); persist(rules); }}>
        <section aria-labelledby="person-account-rule-title" className="rounded-lg border">
          <div className="border-b bg-muted/30 px-4 py-3"><h3 className="font-semibold" id="person-account-rule-title">사람 계정 연결</h3><p className="mt-1 text-sm text-muted-foreground">Entra ID를 기준으로 AWS IAM과 GitHub의 사람 계정을 찾습니다.</p></div>
          <div className="grid gap-4 p-4 md:grid-cols-2">
            <div className="grid gap-2 md:col-span-2">
              <Label htmlFor="iam-c-01-join-strategy">기본 매칭 방식</Label>
              <Select onValueChange={(value) => update("joinStrategy", value as ComparisonRules["joinStrategy"])} value={rules.joinStrategy}>
                <SelectTrigger className="w-full" id="iam-c-01-join-strategy"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="entra-upn-login">Entra UPN의 로컬 파트 ↔ IAM 사용자명 ↔ GitHub 로그인</SelectItem>
                  <SelectItem value="entra-email-login">Entra 메일·UPN 전체와 같은 로그인만 자동 연결, 나머지는 별칭</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-2 md:col-span-2">
              <Label htmlFor="iam-c-01-aliases">승인된 별칭 매핑</Label>
              <Textarea id="iam-c-01-aliases" onChange={(event) => update("aliases", event.target.value)} placeholder="한 줄에 하나씩: entra-upn-또는-메일 = aws-iam-user = github-login (없으면 -)" value={rules.aliases} />
              <p className="text-xs text-muted-foreground">표기가 다른 사람 계정만 등록합니다. 매핑되지 않은 계정은 통과가 아니라 실패로 남습니다.</p>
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
            <div className="grid gap-2 md:col-span-2">
              <Label htmlFor="iam-c-01-service-accounts">서비스 계정 대장</Label>
              <Textarea id="iam-c-01-service-accounts" onChange={(event) => update("serviceAccounts", event.target.value)} placeholder="한 줄에 하나씩: aws:svc-deploy = 소유자-entra-upn = 2026-10-01" value={rules.serviceAccounts} />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="iam-c-01-review-age">최대 검토 경과일</Label>
              <Input id="iam-c-01-review-age" max="365" min="1" onChange={(event) => update("maximumReviewAgeDays", event.target.value)} type="number" value={rules.maximumReviewAgeDays} />
            </div>
          </div>
        </section>

        <section aria-labelledby="exception-rule-title" className="rounded-lg border">
          <div className="border-b bg-muted/30 px-4 py-3"><h3 className="font-semibold" id="exception-rule-title">승인된 예외</h3><p className="mt-1 text-sm text-muted-foreground">만료일이 지나지 않은 예외만 실패한 계정을 허용합니다.</p></div>
          <div className="grid gap-2 p-4">
            <Label htmlFor="iam-c-01-exceptions">예외 목록</Label>
            <Textarea id="iam-c-01-exceptions" onChange={(event) => update("exceptions", event.target.value)} placeholder="한 줄에 하나씩: github:contractor = 승인 사유 = 2026-12-31" value={rules.exceptions} />
          </div>
        </section>

        <section aria-labelledby="policy-json-title" className="rounded-lg border">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b bg-muted/30 px-4 py-3">
            <div><h3 className="font-semibold" id="policy-json-title">등록할 정책 JSON</h3><p className="mt-1 text-sm text-muted-foreground">{IAM_C_01_POLICY_KEY} 값으로 그대로 붙여 넣습니다.</p></div>
            <Button disabled={draft.problems.length > 0} onClick={copyPolicy} type="button" variant="outline"><Copy /> {copyState === "copied" ? "복사됨" : "JSON 복사"}</Button>
          </div>
          {draft.problems.length > 0 ? <Alert className="m-4 w-auto" variant="destructive"><AlertCircle aria-hidden="true" /><AlertTitle>형식 확인 필요</AlertTitle><AlertDescription><ul>{draft.problems.map((problem) => <li key={problem}>{problem}</li>)}</ul></AlertDescription></Alert> : null}
          {copyState === "failed" ? <p className="px-4 pt-3 text-sm text-destructive">클립보드에 복사하지 못했습니다. 아래 내용을 직접 선택해 복사하세요.</p> : null}
          <pre className="max-h-80 overflow-auto p-4 text-xs leading-5">{policyText}</pre>
        </section>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-5">
          <p className="max-w-3xl text-xs leading-5 text-muted-foreground">초안은 현재 브라우저에만 저장되며 판정에는 영향을 주지 않습니다.</p>
          <div className="flex gap-2"><Button onClick={resetRules} type="button" variant="outline"><RotateCcw /> 기본값으로 되돌리기</Button><Button type="submit"><Save /> 초안 저장</Button></div>
        </div>
      </form>
    </CardContent>
  </Card>;
}
