import assert from "node:assert/strict";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { createServer } from "vite";

const frontendRoot = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const vite = await createServer({ appType: "custom", logLevel: "error", resolve: { alias: { "@": frontendRoot } }, root: frontendRoot });
const { attentionOf, awsServiceOf, buildingHeight, buildTown, orientations, pieceFor, providerOf } = await vite.ssrLoadModule("/components/internal-management-map.tsx");

after(async () => vite.close());

const NOW = Date.parse("2026-10-05T00:00:00Z");
const relation = (id, judgment = "passed", collection) => ({
  instanceControlId: id, instanceId: "030001000001", instanceName: "치뽀컴퍼니", controlKey: "IAM-C-01", controlTitle: "계정",
  linkedAt: "2026-10-01T00:00:00Z", linkMode: "rolling", judgment, testedAt: null, ...(collection ? { collection } : {}),
});
const evidence = (id, title, extra = {}) => ({
  kind: "evidence", evidenceId: id, assetKey: id, title, sourceType: "connector", connector: null, classification: "internal",
  latestCollectedAt: "2026-09-01T00:00:00Z", relations: [relation(`${id}-c`)], ...extra,
});
const connector = (title, extra = {}) => ({
  kind: "connector", evidenceId: `connector:${title}`, assetKey: "", title, sourceType: "connector", connector: null, classification: null,
  latestCollectedAt: "2026-10-04T00:00:00Z", relations: [relation(`${title}-c`)], ...extra,
});

test("each evidence lands in the district of the system it comes from", () => {
  const ids = (item) => providerOf(item).id;
  assert.equal(ids(evidence("GDRIVE-030001000001-abc", "01_정보보호및개인정보보호_정책서")), "google-drive");
  assert.equal(ids(evidence("GDRIVE-030001000001-def", "05_인원·권한_관리대장")), "google-drive", "a sheet synced from Drive is a Drive file");
  assert.equal(ids(connector("Wazuh Syscheck")), "wazuh");
  assert.equal(ids(connector("AWS CloudTrail + Wazuh")), "aws");
  assert.equal(ids(connector("Trivy secret scan")), "trivy");
  assert.equal(ids(connector("Microsoft Graph Users")), "microsoft-entra");
  assert.equal(ids(evidence("AWS-IAM-CRED-REPORT-030001000001-x", "AWS IAM Credential Report", { connector: "aws_iam" })), "aws");
  assert.equal(ids(evidence("EVD-002", "퇴사자 계정 회수 내역", { sourceType: "manual_upload" })), "upload");
});

test("the AWS district is laid first at the front corner and the IAM credential report stands in front", () => {
  const town = buildTown([
    connector("Wazuh Syscheck"),
    connector("AWS S3 API"),
    connector("AWS IAM Credential Report", { relations: [relation("a"), relation("b")] }),
    evidence("AWS-IAM-CRED-REPORT-1", "AWS IAM Credential Report", { connector: "aws_iam" }),
    connector("AWS VPC Flow Logs"),
    evidence("GDRIVE-1-a", "01_정보보호및개인정보보호_정책서"),
  ], NOW);

  assert.equal(town.districts[0].provider.id, "aws");
  const heroes = town.tiles.filter((tile) => tile.hero);
  assert.equal(heroes.length, 1);
  assert.equal(heroes[0].item.kind, "evidence");
  const front = (tile) => tile.gx + tile.gy + tile.foot;
  assert.equal(Math.max(...town.tiles.map(front)), front(heroes[0]));
});

const sample = () => [
  ...["AWS S3 API", "AWS VPC Flow Logs", "AWS Backup", "AWS EC2 Security Groups", "AWS VPC Network ACLs", "AWS VPC Route Tables", "AWS CloudTrail + Wazuh"].map((title) => connector(title)),
  evidence("AWS-IAM-CRED-REPORT-1", "AWS IAM Credential Report", { connector: "aws_iam" }),
  ...["Wazuh Syscheck", "Wazuh indexer alerts"].map((title) => connector(title)),
  ...["a", "b", "c", "d", "e", "f", "g"].map((key) => evidence(`EVD-00${key}`, `업로드 ${key}`, { sourceType: "manual_upload" })),
  evidence("GDRIVE-1-a", "01_정책서"), evidence("GDRIVE-1-b", "03_절차서"),
  connector("GitHub REST API"), connector("Prowler OSS"), connector("Greenbone"), connector("Microsoft Graph Users"),
];

test("every district is one connected Tetris piece and pieces never overlap", () => {
  const items = sample();
  const town = buildTown(items, NOW);
  const owner = new Map();
  for (const district of town.districts) {
    const keys = new Set(district.lots.map(({ i, j }) => `${i},${j}`));
    // Flood fill from one lot reaches every lot of the piece.
    const seen = new Set([[...keys][0]]);
    const queue = [[...keys][0]];
    while (queue.length) {
      const [i, j] = queue.pop().split(",").map(Number);
      for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const next = `${i + di},${j + dj}`;
        if (keys.has(next) && !seen.has(next)) { seen.add(next); queue.push(next); }
      }
    }
    assert.equal(seen.size, keys.size, `${district.provider.id} is split`);
    for (const key of keys) { assert.ok(!owner.has(key), `${key} is in two districts`); owner.set(key, district.provider.id); }
    assert.ok(district.lots.length >= district.tiles.length);
    for (const lot of district.lots) assert.ok(lot.i >= 0 && lot.j >= 0 && lot.i < town.cols && lot.j < town.rows);
  }
  assert.equal(town.tiles.length, items.length);
  // Lots nobody claims are parks; besides the plaza the board stays built.
  assert.equal(owner.size + town.parks.length, town.cols * town.rows);
  assert.ok(town.parks.length - town.plaza.length <= town.cols, `${town.parks.length} parks on a ${town.cols}×${town.rows} board`);
});

test("the central park sits in the middle of the town", () => {
  const items = sample();
  const town = buildTown(items, NOW);
  assert.equal(town.plaza.length, 4);
  for (const lot of town.plaza) assert.ok(town.districts.every((district) => !district.lots.some(({ i, j }) => i === lot.i && j === lot.j)));
  const mean = (values) => values.reduce((sum, value) => sum + value, 0) / values.length;
  assert.ok(Math.abs(mean(town.plaza.map((lot) => lot.i + 0.5)) - town.cols / 2) <= 0.5);
  assert.ok(Math.abs(mean(town.plaza.map((lot) => lot.j + 0.5)) - town.rows / 2) <= 0.5);
  assert.ok(town.fountain);
  assert.equal(buildTown(items.slice(0, 3), NOW).plaza.length, 0, "a handful of buildings needs no park");
});

test("small districts get the Tetris piece for their size, big ones a tetromino with trees on spare lots", () => {
  const signature = (cells) => orientations(cells).map((shape) => shape.map(({ i, j }) => `${i},${j}`).join(" ")).sort()[0];
  const square = signature([{ i: 0, j: 0 }, { i: 1, j: 0 }, { i: 0, j: 1 }, { i: 1, j: 1 }]);
  for (let count = 1; count <= 8; count += 1) assert.equal(pieceFor(count, 3).length, count);
  // Five tetrominoes (O, T, L, S, I), all different.
  assert.equal(new Set([0, 1, 2, 3, 4].map((seed) => signature(pieceFor(4, seed)))).size, 5);
  assert.ok([0, 1, 2, 3, 4].map((seed) => signature(pieceFor(4, seed))).includes(square));
  assert.equal(pieceFor(12, 0).length, 16);
  assert.equal(orientations(pieceFor(4, 0)).length, 1, "the O piece looks the same every way round");
  assert.equal(orientations(pieceFor(4, 2)).length, 8, "the L piece has eight orientations");
});

test("buildings grow with the number of controls that use the evidence, staying village-low", () => {
  const heights = [0, 1, 2, 3, 5, 8, 20, 200].map(buildingHeight);
  heights.slice(1).forEach((height, index) => assert.ok(height >= heights[index]));
  assert.ok(heights[1] < heights[3]);
  assert.equal(heights.at(-1), 72);
});

test("stored files are houses and live sources are blocks", () => {
  const town = buildTown([connector("AWS S3 API"), evidence("GDRIVE-1-a", "01_정책서"), evidence("AWS-IAM-CRED-REPORT-1", "AWS IAM Credential Report", { connector: "aws_iam" })], NOW);
  const form = (title) => town.tiles.find((tile) => tile.item.title === title).form;
  assert.equal(form("AWS S3 API"), "block");
  assert.equal(form("01_정책서"), "house");
  assert.equal(form("AWS IAM Credential Report"), "block", "the hero is a wide block, not a house");
});

test("each AWS building shows the icon of the service or resource it reads", () => {
  const icon = (item) => awsServiceOf(item)?.id ?? null;
  assert.equal(icon(evidence("AWS-IAM-CRED-REPORT-1", "AWS IAM Credential Report", { connector: "aws_iam" })), "iam");
  assert.equal(icon(connector("AWS IAM User Tags")), "iam");
  assert.equal(icon(connector("AWS S3 API")), "s3");
  assert.equal(icon(connector("AWS VPC Flow Logs")), "vpc-flow-logs");
  assert.equal(icon(connector("AWS VPC Network ACLs")), "vpc-network-acl");
  assert.equal(icon(connector("AWS VPC Route Tables")), "vpc-router");
  assert.equal(icon(connector("AWS EC2 Security Groups")), "ec2");
  assert.equal(icon(connector("AWS CloudTrail + Wazuh")), "cloudtrail");
  assert.equal(icon(connector("AWS Backup")), "backup");
  assert.equal(icon(connector("Wazuh Syscheck")), null);
  assert.equal(awsServiceOf(connector("AWS Backup")).href, "/icons/aws/backup.svg");
});

test("attention flags are independent and age only counts for collected sources", () => {
  assert.deepEqual(attentionOf(connector("Trivy secret scan", { relations: [relation("t", "inconclusive", { collectedAt: null, connected: false })] }), NOW), ["unconnected"]);
  assert.deepEqual(attentionOf(connector("Wazuh indexer alerts", { latestCollectedAt: "2026-09-10T00:00:00Z", relations: [relation("w", "failed")] }), NOW), ["failed", "stale"]);
  assert.deepEqual(attentionOf(evidence("GDRIVE-1-a", "정책서", { latestCollectedAt: "2025-01-01T00:00:00Z" }), NOW), []);
});

test("the layout depends only on the evidence, not on its order", () => {
  const items = [connector("AWS S3 API"), connector("Wazuh Syscheck"), evidence("GDRIVE-1-a", "정책서"), connector("GitHub REST API")];
  const place = (town) => Object.fromEntries(town.tiles.map((tile) => [tile.item.evidenceId, [tile.gx, tile.gy]]));
  assert.deepEqual(place(buildTown(items, NOW)), place(buildTown([...items].reverse(), NOW)));
});
