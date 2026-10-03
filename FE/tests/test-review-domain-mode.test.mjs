import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { createServer } from "vite";

const frontendRoot = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const vite = await createServer({
  appType: "custom",
  logLevel: "error",
  resolve: { alias: { "@": frontendRoot } },
  root: frontendRoot,
});
const { getTestReviewDomainMode } = await vite.ssrLoadModule("/lib/test-review-domain-mode.ts");

after(async () => {
  await vite.close();
});

test("실연동 Test & Review는 육은서 담당 네 도메인에만 적용한다", () => {
  for (const domain of ["Secure configuration", "System and network security", "Identity and access management", "Application security"]) {
    assert.equal(getTestReviewDomainMode(domain), "live", domain);
  }
});

test("정세영 담당 도메인은 기존 Test & Review 구현을 유지한다", () => {
  for (const domain of ["Governance", "Asset management", "Legal and compliance", "Human resource security"]) {
    assert.equal(getTestReviewDomainMode(domain), "existing", domain);
  }
});

test("통제 상세 화면은 도메인 모드에 따라 실연동과 기존 보드를 분기한다", async () => {
  const detailPage = await readFile(path.join(frontendRoot, "components/control-item-detail-page.tsx"), "utf8");

  assert.match(detailPage, /const usesLiveTestReview = getTestReviewDomainMode\(control\.domain\) === "live"/);
  assert.match(detailPage, /usesLiveTestReview\s*\? <LiveTestReview/);
  assert.match(detailPage, /: <ExistingDomainTestReview afterOverview=\{prowlerImport\} control=\{control\} onSaveManualResult=\{saveManualVerificationResult\} verification=\{verification\}/);
  assert.match(detailPage, /const fetchesVerification = usesLiveTestReview \|\| LIVE_BOARD_CONTROL_IDS\.has\(control\.id\) \|\| verificationProfile\.mode === "manual"/);
});
