import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { createServer } from "vite";

const frontendRoot = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const vite = await createServer({ appType: "custom", logLevel: "error", resolve: { alias: { "@": frontendRoot } }, root: frontendRoot });
const { buildEvidenceControlItems, evidenceIdentity, isTestReviewSnapshot, loadEvidenceControlMap } = await vite.ssrLoadModule("/lib/evidence-control-map.ts");

after(async () => vite.close());

const usage = (instanceControlId, instance, controlKey, linkedAt = "2026-09-01T00:00:00Z") => ({
  evidence_link_id: `link-${instanceControlId}`,
  instance_control_id: instanceControlId,
  instance: { id: instance.toLowerCase(), name: instance },
  common_control: { control_key: controlKey, title: `${controlKey} 통제` },
  link_mode: "rolling",
  linked_at: linkedAt,
});

const detail = ({ id, assetKey = `EVD-${id}`, title, submittedAt, usages = [] }) => ({
  id,
  asset_key: assetKey,
  title,
  source_type: "connector",
  connector: null,
  classification: "internal",
  created_at: "2026-01-01T00:00:00Z",
  latest_version: submittedAt ? { submitted_at: submittedAt } : null,
  usages,
});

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
  assert.ok(!("ownerInstanceName" in policy));
});

test("per-control Test & Review snapshots are not listed as shared evidence", () => {
  assert.equal(isTestReviewSnapshot({ asset_key: "LIVE-VERIFICATION-096642292662", title: "IEM-E-01 자동 Test & Review 스냅샷" }), true);
  assert.equal(isTestReviewSnapshot({ asset_key: "EVD-777", title: "TVM-E-03 자동 Test & Review 스냅샷" }), true);
  assert.equal(isTestReviewSnapshot({ asset_key: "GDRIVE-1-abc", title: "01_정보보호및개인정보보호_정책서" }), false);

  const items = buildEvidenceControlItems([
    detail({ id: "1", assetKey: "LIVE-VERIFICATION-1", title: "TVM-E-03 자동 Test & Review 스냅샷", submittedAt: "2026-10-04T00:00:00Z", usages: [usage("c1", "치뽀컴퍼니", "TVM-E-03")] }),
    detail({ id: "2", title: "Trivy 보고서 연동", submittedAt: "2026-10-01T00:00:00Z", usages: [usage("c2", "치뽀컴퍼니", "INF-C-01")] }),
  ], new Map());

  assert.deepEqual(items.map((item) => item.title), ["Trivy 보고서 연동"]);
});

test("duplicate evidence collapses to the newest asset and keeps every Instance scope in its control table", () => {
  const statuses = new Map([["a-gov", { judgment: "passed", testedAt: "2026-10-02T00:00:00Z" }]]);
  const items = buildEvidenceControlItems([
    detail({ id: "old-a", assetKey: "GDRIVE-A-1", title: "01_정보보호및개인정보보호_정책서", submittedAt: "2026-09-01T00:00:00Z", usages: [usage("a-gov", "치뽀컴퍼니", "GOV-C-01", "2026-09-01T00:00:00Z")] }),
    detail({ id: "new-a", assetKey: "GDRIVE-A-2", title: " 01_정보보호및개인정보보호_정책서.docx", submittedAt: "2026-10-03T00:00:00Z", usages: [usage("a-gov", "치뽀컴퍼니", "GOV-C-01", "2026-10-03T00:00:00Z")] }),
    detail({ id: "b", assetKey: "GDRIVE-B-1", title: "01_정보보호및개인정보보호_정책서", submittedAt: "2026-09-20T00:00:00Z", usages: [usage("b-gov", "서비스A", "GOV-C-01")] }),
    detail({ id: "iam-old", title: "IAM credential 연동 현황", submittedAt: "2026-08-01T00:00:00Z", usages: [usage("a-iam", "치뽀컴퍼니", "IAM-C-01")] }),
    detail({ id: "iam-new", title: "IAM  credential 연동 현황", submittedAt: "2026-09-30T00:00:00Z", usages: [usage("a-iam", "치뽀컴퍼니", "IAM-C-01")] }),
  ], statuses);

  assert.deepEqual(items.map((item) => [item.evidenceId, item.assetKey]), [["new-a", "GDRIVE-A-2"], ["iam-new", "EVD-iam-new"]]);
  const policy = items[0];
  assert.deepEqual(policy.relations.map((relation) => [relation.instanceControlId, relation.instanceName, relation.linkedAt, relation.judgment]), [
    ["b-gov", "서비스A", "2026-09-01T00:00:00Z", "unknown"],
    ["a-gov", "치뽀컴퍼니", "2026-10-03T00:00:00Z", "passed"],
  ]);
  assert.equal(items[1].relations.length, 1);
});

const connectorSource = (source, usages, latest = "2026-10-04T00:00:00Z") => ({
  source,
  latest_collected_at: latest,
  usages: usages.map(([instanceControlId, instance, controlKey, connected = true]) => ({
    instance_control_id: instanceControlId,
    instance: { id: instance.toLowerCase(), name: instance },
    common_control: { control_key: controlKey, title: `${controlKey} 통제` },
    collected_at: latest,
    judgment: "passed",
    observation_count: 1,
    connection_state: connected ? "connected" : "unconnected",
    snapshot_evidence_version_id: `snap-${instanceControlId}`,
  })),
});

test("connector sources known only from snapshots are listed with every control that used them", () => {
  const statuses = new Map([["a-iam", { judgment: "failed", testedAt: "2026-10-04T00:00:00Z" }]]);
  const items = buildEvidenceControlItems([
    detail({ id: "doc", title: "01_정보보호및개인정보보호_정책서", submittedAt: "2026-09-01T00:00:00Z", usages: [usage("a-gov", "치뽀컴퍼니", "GOV-C-01")] }),
  ], statuses, [
    connectorSource("AWS IAM Credential Report", [["a-iam", "치뽀컴퍼니", "IAM-C-01"], ["b-iam", "플랫폼", "IAM-C-01"]]),
    connectorSource("AWS Backup", [["b-con", "플랫폼", "CON-C-01", false]], "2026-10-03T00:00:00Z"),
  ]);

  assert.deepEqual(items.map((item) => [item.kind, item.title]), [
    ["connector", "AWS IAM Credential Report"],
    ["connector", "AWS Backup"],
    ["evidence", "01_정보보호및개인정보보호_정책서"],
  ]);
  const iam = items[0];
  assert.equal(iam.classification, null);
  assert.deepEqual(iam.relations.map((relation) => [relation.instanceName, relation.judgment, relation.collection.connected]), [
    ["치뽀컴퍼니", "failed", true],
    ["플랫폼", "unknown", true],
  ]);
  assert.equal(items[1].relations[0].collection.connected, false);
});

test("a connector source stored as evidence with the same name folds into that evidence row", () => {
  const items = buildEvidenceControlItems([
    detail({ id: "iam-report", title: "AWS IAM Credential Report.csv", submittedAt: "2026-10-04T01:00:00Z", usages: [usage("a-iam", "치뽀컴퍼니", "IAM-C-01")] }),
  ], new Map(), [
    connectorSource("AWS IAM Credential Report", [["a-iam", "치뽀컴퍼니", "IAM-C-01"], ["a-iam3", "치뽀컴퍼니", "IAM-C-03"]]),
  ]);

  assert.equal(items.length, 1);
  assert.equal(items[0].kind, "evidence");
  assert.deepEqual(items[0].relations.map((relation) => [relation.controlKey, Boolean(relation.collection)]), [["IAM-C-01", false], ["IAM-C-03", true]]);
});

test("mock connector sources reach the internal management map", async () => {
  const snapshot = await loadEvidenceControlMap();
  const s3 = snapshot.items.find((item) => item.title === "AWS S3 API");

  assert.equal(s3?.kind, "connector");
  assert.deepEqual(s3.relations.map((relation) => relation.controlKey), ["SCF-C-01"]);
  assert.deepEqual(snapshot.notices, []);
});

test("evidence identity ignores file extension, spacing, case and Unicode normalization", () => {
  assert.equal(evidenceIdentity("01_정보보호및개인정보보호_정책서.docx"), evidenceIdentity("01_정보보호및개인정보보호_정책서".normalize("NFD")));
  assert.equal(evidenceIdentity("IAM  Credential 연동 현황 "), evidenceIdentity("iam credential 연동 현황"));
  assert.notEqual(evidenceIdentity("개인정보_처리현황표"), evidenceIdentity("01_정보보호및개인정보보호_정책서"));
});

test("internal management shows neither lifecycle labels, owner Instances nor stored snapshots", async () => {
  const source = await readFile(path.join(frontendRoot, "components/internal-management-page.tsx"), "utf8");
  assert.doesNotMatch(source, /최신 제출|현재 사용 버전|사용 가능 상태|최신 사용 가능 버전/);
  assert.doesNotMatch(source, /ownerInstanceName|조직 범위 전체|수집 관찰값|getCollectedControlContent/);
  assert.match(source, /<TableHead>조직 범위<\/TableHead>/);
});
