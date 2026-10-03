import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { createServer } from "vite";

const frontendRoot = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const vite = await createServer({ appType: "custom", logLevel: "error", resolve: { alias: { "@": frontendRoot } }, root: frontendRoot });
const { loadEvidenceControlMap } = await vite.ssrLoadModule("/lib/evidence-control-map.ts");
const { getCollectedControlContent } = await vite.ssrLoadModule("/lib/evidence-control-collection.ts");
const { collectionStateMessage } = await vite.ssrLoadModule("/components/internal-management-page.tsx");
const { mockControls } = await vite.ssrLoadModule("/lib/evidence-mock-data.ts");

after(async () => vite.close());

test("evidence-first map exposes links and their control judgments without lifecycle metadata", async () => {
  const snapshot = await loadEvidenceControlMap();
  const policy = snapshot.items.find((item) => item.assetKey === "EVD-004");

  assert.ok(policy);
  assert.deepEqual(
    policy.relations.map((relation) => [relation.controlKey, relation.judgment]).sort((left, right) => left[0].localeCompare(right[0])),
    [["GOV-C-01", "passed"], ["GOV-C-02", "failed"]],
  );
  assert.ok(!("latestVersion" in policy));
  assert.ok(!("usableVersion" in policy));
});

test("S3 collection content is a simulated stored observation with a precise scope", async () => {
  const content = await getCollectedControlContent(mockControls.awsScf01.id);

  assert.equal(content.observationState, "available");
  assert.deepEqual(content.observations[0], {
    source: "AWS S3 API",
    target: "gapzero-audit-evidence-prod",
    reference: "s3://gapzero-audit-evidence-prod",
    observed_at: "2026-09-25T01:00:00Z",
    judgment: "passed",
    summary: "공개 접근 차단과 기본 암호화가 적용되었습니다.",
    simulated: true,
  });
});

test("collection state messages do not turn missing observations into a pass", () => {
  assert.equal(collectionStateMessage("pending"), "수집 대기 중입니다. 아직 저장된 수집 관찰값이 없습니다.");
  assert.equal(collectionStateMessage("unavailable"), "스냅샷 조회 불가 상태입니다. 수집 결과가 없음을 통과로 해석하지 않습니다.");
  assert.equal(collectionStateMessage("not_applicable"), "이 통제는 자동 수집 대상이 아닙니다.");
  assert.equal(collectionStateMessage("available"), "저장된 수집 관찰값이 아직 없습니다.");
});

test("internal management does not show evidence lifecycle labels", async () => {
  const source = await readFile(path.join(frontendRoot, "components/internal-management-page.tsx"), "utf8");
  assert.doesNotMatch(source, /최신 제출|현재 사용 버전|사용 가능 상태|최신 사용 가능 버전/);
});
