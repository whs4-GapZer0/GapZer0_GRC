export type MappingFilter = "all" | "isms" | "csf" | "both";
export function matchesMapping(control: { ismsP: string; nistCsf: string }, filter: string) {
  const isms = /\b\d+\.\d+\.\d+\b/.test(control.ismsP);
  const csf = /\b(?:GV|ID|PR|DE|RS|RC)\.[A-Z]{2}-\d{2}\b/.test(control.nistCsf);
  return filter === "isms" ? isms : filter === "csf" ? csf : filter === "both" ? isms && csf : true;
}
