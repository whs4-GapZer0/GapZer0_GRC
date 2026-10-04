// Domain order from GapZer0_프레임워크.xlsx, Framework_v0.1!A3:A123.
// Keep this lightweight: importing the full catalog would bundle its source text.
const domainOrder = [
  "GOV", "AST", "CON", "HRS", "IAM", "INF", "ISA", "IEM",
  "LCM", "PHY", "APP", "SCF", "SUP", "SNS", "TVM",
] as const;
const classOrder = ["C", "E", "L"] as const;
const domainRank = new Map<string, number>(domainOrder.map((value, index) => [value, index]));
const classRank = new Map<string, number>(classOrder.map((value, index) => [value, index]));
const naturalOrder = new Intl.Collator("en", { numeric: true });

/** Return a copy in sheet order, keeping unfamiliar domains after known ones. */
export function sortFrameworkControls<T extends { control_key: string }>(controls: readonly T[]): T[] {
  return [...controls].sort((left, right) => {
    const [leftDomain, leftClass] = left.control_key.split("-");
    const [rightDomain, rightClass] = right.control_key.split("-");
    const domainDifference = (domainRank.get(leftDomain) ?? domainOrder.length)
      - (domainRank.get(rightDomain) ?? domainOrder.length);
    if (domainDifference) return domainDifference;

    // Unknown domains remain grouped and have a deterministic natural order.
    const domainNameDifference = naturalOrder.compare(leftDomain, rightDomain);
    if (domainNameDifference) return domainNameDifference;

    const classDifference = (classRank.get(leftClass) ?? classOrder.length)
      - (classRank.get(rightClass) ?? classOrder.length);
    return classDifference || naturalOrder.compare(left.control_key, right.control_key);
  });
}
