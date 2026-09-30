export type TestReviewDomainMode = "existing" | "live";

// Only these four WBS-owned domains use the real-provider Test & Review flow.
// Every other domain remains on its already-delivered domain implementation.
const liveProviderDomains = new Set([
  "secure configuration",
  "system and network security",
  "identity and access management",
  "application security",
]);

export function getTestReviewDomainMode(domain: string): TestReviewDomainMode {
  return liveProviderDomains.has(domain.trim().toLowerCase()) ? "live" : "existing";
}
