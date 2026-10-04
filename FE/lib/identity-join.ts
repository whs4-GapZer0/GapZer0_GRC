/**
 * IAM-C-01 one-touch account matching: grouping and decision → policy logic.
 *
 * The server judges accounts; this module only turns the operator's decisions
 * into the next append-only policy version.  It never invents a link: every
 * link or owner names an Entra user the server returned.
 */
import type { IdentityJoinAccount, IdentityJoinPolicy, IdentityJoinProvider, IdentityJoinWorkspace } from "./api-types";

export const EXCEPTION_DAYS = 90;
export const DEFAULT_EXCEPTION_REASON = "정리 계획 수립 중";

export type Decision =
  | { kind: "link"; entraUserId: string }
  | { kind: "service"; owner: string }
  | { kind: "exception"; reason: string };

export type PersonGroup = {
  key: string;
  /** Display name: the AWS login when present, else the first login. */
  label: string;
  accounts: IdentityJoinAccount[];
  /** Accounts a decision applies to (failed ones). */
  pending: IdentityJoinAccount[];
  suggestion: IdentityJoinAccount["suggestion"];
  reason: string;
};

export type RuleDraft = Pick<Required<IdentityJoinPolicy>, "join_strategy" | "max_review_age_days" | "service_account_patterns">;

const providerOrder: Record<IdentityJoinProvider, number> = { aws: 0, github: 1 };

function group(accounts: IdentityJoinAccount[]): PersonGroup[] {
  const groups = new Map<string, IdentityJoinAccount[]>();
  for (const account of accounts) groups.set(account.group, [...(groups.get(account.group) ?? []), account]);
  return [...groups.entries()].map(([key, members]) => {
    const sorted = [...members].sort((a, b) => providerOrder[a.provider] - providerOrder[b.provider] || a.name.localeCompare(b.name));
    const pending = sorted.filter((account) => account.judgment === "failed");
    const reasons = [...new Set(pending.map((account) => account.summary))];
    return {
      key,
      label: sorted[0].name,
      accounts: sorted,
      pending,
      suggestion: pending.find((account) => account.suggestion)?.suggestion ?? null,
      reason: reasons.join(" "),
    };
  }).sort((a, b) => a.label.localeCompare(b.label));
}

/** Split the workspace into people needing a decision, passed people, and unjudged accounts. */
export function groupAccounts(accounts: IdentityJoinAccount[]) {
  const all = group(accounts);
  return {
    attention: all.filter((item) => item.pending.length > 0),
    passed: all.filter((item) => item.accounts.every((account) => account.judgment === "passed")),
    inconclusive: all.filter((item) => item.pending.length === 0 && item.accounts.some((account) => account.judgment === "inconclusive")),
  };
}

/** The one-touch default: the server's suggestion, else nothing (exceptions are never defaulted). */
export function suggestedDecision(item: PersonGroup, workspace: Pick<IdentityJoinWorkspace, "entra_users">): Decision | null {
  if (item.suggestion?.action === "link" && item.suggestion.entra_user_id) return { kind: "link", entraUserId: item.suggestion.entra_user_id };
  if (item.suggestion?.action === "service") {
    const owner = defaultOwner(workspace);
    return owner ? { kind: "service", owner } : null;
  }
  return null;
}

/** A single enabled Entra user is the only safe automatic owner; otherwise the operator picks. */
export function defaultOwner(workspace: Pick<IdentityJoinWorkspace, "entra_users">) {
  const enabled = workspace.entra_users.filter((user) => user.enabled);
  return enabled.length === 1 ? enabled[0].id : "";
}

export function isComplete(decision: Decision) {
  if (decision.kind === "link") return decision.entraUserId.length > 0;
  if (decision.kind === "service") return decision.owner.length > 0;
  return decision.reason.trim().length > 0;
}

export function addDays(isoDate: string, days: number) {
  const date = new Date(`${isoDate}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

const same = (provider: IdentityJoinProvider, name: string) => (entry: { provider: IdentityJoinProvider; name: string }) =>
  entry.provider === provider && entry.name.toLowerCase() === name.toLowerCase();

/** Build the next policy version from the current one, rule edits and per-person decisions. */
export function applyDecisions(
  policy: IdentityJoinPolicy,
  rules: RuleDraft,
  decisions: Array<{ accounts: IdentityJoinAccount[]; decision: Decision }>,
  today: string,
): IdentityJoinPolicy {
  let aliases = [...(policy.aliases ?? [])];
  let serviceAccounts = [...(policy.service_accounts ?? [])];
  let exceptions = [...(policy.exceptions ?? [])];
  for (const { accounts, decision } of decisions) {
    for (const { provider, name } of accounts) {
      // One account has exactly one current decision: drop earlier entries first.
      aliases = aliases
        .map((alias) => (alias[provider]?.toLowerCase() === name.toLowerCase() ? { ...alias, [provider]: undefined } : alias))
        .filter((alias) => alias.aws || alias.github)
        .map(({ entra, aws, github }) => ({ entra, ...(aws ? { aws } : {}), ...(github ? { github } : {}) }));
      serviceAccounts = serviceAccounts.filter((entry) => !same(provider, name)(entry));
      exceptions = exceptions.filter((entry) => !same(provider, name)(entry));
      if (decision.kind === "link") aliases.push(provider === "aws" ? { entra: decision.entraUserId, aws: name } : { entra: decision.entraUserId, github: name });
      if (decision.kind === "service") serviceAccounts.push({ provider, name, owner: decision.owner, reviewed_at: today });
      if (decision.kind === "exception") exceptions.push({ provider, name, reason: decision.reason.trim(), expires_at: addDays(today, EXCEPTION_DAYS) });
    }
  }
  return {
    ...policy,
    join_strategy: rules.join_strategy,
    max_review_age_days: rules.max_review_age_days,
    service_account_patterns: rules.service_account_patterns,
    aliases,
    service_accounts: serviceAccounts,
    exceptions,
  };
}

export function rulesFrom(policy: IdentityJoinPolicy): RuleDraft {
  return {
    join_strategy: policy.join_strategy,
    max_review_age_days: policy.max_review_age_days ?? 90,
    service_account_patterns: policy.service_account_patterns ?? [],
  };
}

export function rulesChanged(a: RuleDraft, b: RuleDraft) {
  return a.join_strategy !== b.join_strategy
    || a.max_review_age_days !== b.max_review_age_days
    || a.service_account_patterns.join("\n") !== b.service_account_patterns.join("\n");
}
