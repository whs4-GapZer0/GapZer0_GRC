import { frameworkCatalog, type FrameworkControl } from "@/lib/framework-catalog";

export type FrameworkControlDetail = Pick<FrameworkControl,
  "objective" | "applicability" | "owner" | "stakeholders" | "ismsP" | "nistCsf" |
  "implementationGuide" | "assessmentQuestions" | "evidence" | "ismsPLimitation" | "csfCoverage"
>;

export const frameworkControlDetails: Record<string, FrameworkControlDetail> =
  Object.fromEntries(frameworkCatalog.map((control) => [control.id, control]));
