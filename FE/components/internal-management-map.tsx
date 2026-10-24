"use client";

import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { AlertTriangle, Clock3, LocateFixed, Minus, Plus, PlugZap, Tags } from "lucide-react";
import { siGithub, siGoogledrive, siTrivy } from "simple-icons";

import { formatDate, formatDateTime } from "@/lib/evidence-display";
import { loadEvidenceContent, type EvidenceContent } from "@/lib/evidence-content";
import type { EvidenceControlJudgment, EvidenceControlMapItem, EvidenceControlRelation } from "@/lib/evidence-control-map";

/**
 * 증적 마을 — the evidence-first overview as an isometric town.
 *
 * Every connected piece of evidence is one building, grouped into the district
 * of the system it comes from (AWS, Google Drive, Wazuh, …). Controls and
 * Instances are never drawn. Hovering a building previews what the evidence
 * currently says (IAM users, scanned hosts, …); clicking it opens the full
 * content in the side panel, which shows the hero (the IAM credential report)
 * until something else is chosen. The layout never changes with filters.
 *
 * Status is encoded on four independent facets, each with a non-colour channel
 * (WCAG 1.4.1): connector state (dashed foundation + plug glyph), freshness
 * (clock glyph + relative text), linked-control results (failed/total badge),
 * and review state (seal glyph, when the item carries one).
 *
 * Brand icons are never skewed onto a roof. An official SVG placed at
 * `/icons/<provider>.svg` is shown upright, at native proportions, inside a
 * neutral sign above the building; until then a category glyph and the plain
 * product name stand in (brand guidelines of AWS, Microsoft, Google and GitHub
 * all forbid distorting or rotating the mark).
 */

type Provider = {
  id: string;
  name: string;
  color: string;
  /** Glyph drawn when no icon file is available: a 24×24 outline path. */
  glyph: string;
  /** simple-icons path when the set still ships the brand (not AWS/Microsoft). */
  mark?: string;
  rank: number;
};

const GLYPH = {
  cloud: "M7 18a4 4 0 0 1-.6-7.95A6 6 0 0 1 18 9a4.5 4.5 0 0 1-.5 9H7z",
  document: "M6 3h8l4 4v14H6z M14 3v4h4 M9 12h6 M9 16h6",
  shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z M9 12l2 2 4-4",
  scanner: "M4 7V4h3 M20 7V4h-3 M4 17v3h3 M20 17v3h-3 M4 12h16",
  repo: "M6 3h12v18H6z M9 7h6 M9 11h6 M9 15h3",
  identity: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21a8 8 0 0 1 16 0",
  upload: "M12 16V5 M8 9l4-4 4 4 M5 19h14",
  plug: "M9 3v5 M15 3v5 M7 8h10v4a5 5 0 0 1-10 0z M12 17v4",
};

const PROVIDERS: Provider[] = [
  { id: "aws", name: "AWS", color: "#c7511f", glyph: GLYPH.cloud, rank: 0 },
  { id: "google-drive", name: "Google Drive", color: "#1a73e8", glyph: GLYPH.document, mark: siGoogledrive.path, rank: 1 },
  { id: "wazuh", name: "Wazuh", color: "#3585c5", glyph: GLYPH.shield, rank: 3 },
  { id: "microsoft-entra", name: "Microsoft Entra", color: "#0f6cbd", glyph: GLYPH.identity, rank: 4 },
  { id: "github", name: "GitHub", color: "#24292f", glyph: GLYPH.repo, mark: siGithub.path, rank: 5 },
  { id: "trivy", name: "Trivy", color: "#1904da", glyph: GLYPH.scanner, mark: siTrivy.path, rank: 6 },
  { id: "prowler", name: "Prowler", color: "#0f766e", glyph: GLYPH.scanner, rank: 7 },
  { id: "greenbone", name: "Greenbone", color: "#4d9a2a", glyph: GLYPH.scanner, rank: 8 },
  { id: "upload", name: "직접 올린 파일", color: "#5b6c7c", glyph: GLYPH.upload, rank: 9 },
  { id: "other", name: "기타 연동", color: "#7a8a9a", glyph: GLYPH.plug, rank: 10 },
];
const providerById = new Map(PROVIDERS.map((provider) => [provider.id, provider]));

export function providerOf(item: EvidenceControlMapItem): Provider {
  const text = `${item.title} ${item.assetKey}`;
  const has = (pattern: RegExp) => pattern.test(text);
  const pick = (id: string) => providerById.get(id)!;
  // Sheets, Docs and PDFs synced from Drive are all Drive files: one district, one icon.
  if (/^GDRIVE-/.test(item.assetKey) || has(/google (drive|sheets|docs)|구글 드라이브/i)) return pick("google-drive");
  if (has(/wazuh/i) && !has(/cloudtrail/i)) return pick("wazuh");
  if (has(/trivy/i)) return pick("trivy");
  if (has(/prowler/i)) return pick("prowler");
  if (has(/greenbone|openvas/i)) return pick("greenbone");
  if (has(/github/i) || item.connector === "github") return pick("github");
  if (has(/microsoft|entra|graph|azure/i)) return pick("microsoft-entra");
  if (has(/\baws\b|amazon|cloudtrail|\biam\b|s3 api|vpc|ec2|cloudwatch/i) || item.connector === "aws_iam") return pick("aws");
  if (item.sourceType === "manual_upload" || item.sourceType === "link") return pick("upload");
  return pick("other");
}

/** An AWS building's own service or resource, drawn with the official AWS Architecture Icon. */
export type AwsService = { id: string; name: string; href: string };

const awsIcon = (id: string, name: string): AwsService => ({ id, name, href: `/icons/aws/${id}.svg` });

/**
 * First match wins. Service icons (filled squares) stay legible on a small
 * sign; VPC parts that would all share the purple VPC square use their own
 * resource icon instead. Security groups have no icon of their own, so they
 * keep EC2, the API that returns them.
 */
const AWS_SERVICES: [RegExp, AwsService][] = [
  [/credential report|\biam\b/i, awsIcon("iam", "IAM")],
  [/flow logs?/i, awsIcon("vpc-flow-logs", "VPC Flow Logs")],
  [/network acls?/i, awsIcon("vpc-network-acl", "VPC Network ACL")],
  [/route tables?/i, awsIcon("vpc-router", "VPC Route Table")],
  [/cloudtrail/i, awsIcon("cloudtrail", "CloudTrail")],
  [/\bs3\b|bucket/i, awsIcon("s3", "S3")],
  [/backup/i, awsIcon("backup", "Backup")],
  [/cloudwatch/i, awsIcon("cloudwatch", "CloudWatch")],
  [/\bec2\b|security groups?/i, awsIcon("ec2", "EC2")],
  [/\bvpc\b/i, awsIcon("vpc", "VPC")],
];

export function awsServiceOf(item: EvidenceControlMapItem): AwsService | null {
  if (providerOf(item).id !== "aws") return null;
  if (item.connector === "aws_iam") return AWS_SERVICES[0][1];
  return AWS_SERVICES.find(([pattern]) => pattern.test(item.title))?.[1] ?? null;
}

/** The hero of the landing view: the first immutable source document the project stores. */
const HERO = /aws iam credential report|iam 자격증명 보고서/i;
const STALE_AFTER_DAYS = 7;

export type Attention = "unconnected" | "failed" | "stale";

export function attentionOf(item: EvidenceControlMapItem, now = Date.now()): Attention[] {
  const flags: Attention[] = [];
  if (item.relations.some((relation) => relation.collection && !relation.collection.connected)) flags.push("unconnected");
  if (item.relations.some((relation) => relation.judgment === "failed")) flags.push("failed");
  // Stored files get a new version only when they change, so age says nothing about them.
  const collected = item.kind === "connector" && item.latestCollectedAt ? Date.parse(item.latestCollectedAt) : NaN;
  if (!Number.isNaN(collected) && now - collected > STALE_AFTER_DAYS * 86_400_000) flags.push("stale");
  return flags;
}

/** Stored files are houses (gable roof), live connector sources are flat-roofed blocks. */
type Form = "house" | "block";
type Tile = {
  item: EvidenceControlMapItem; provider: Provider; service: AwsService | null;
  /** Footprint corner and side, in tiles. */
  gx: number; gy: number; foot: number;
  height: number; form: Form; attention: Attention[]; hero: boolean;
};
/** What a sign shows: an icon file and its width/height ratio. */
type Mark = { href: string; aspect: number };
type Lot = { i: number; j: number };
type District = { provider: Provider; lots: Lot[]; tiles: Tile[] };
type Tree = { x: number; y: number; size: number };

const TILE = 36;
const COS = 0.866;
/**
 * One building per lot, about a building of air around it (the Cloudcraft
 * reference). Lots of one district touch, so the district is a Tetris piece.
 */
const LOT = 1.8;
/** Road between two blocks (districts or parks), in tiles; each block gives up half of it. */
const ROAD = 0.4;
const PIECE_INSET = ROAD / 2;
const MIN_ZOOM = 0.7;
const MAX_ZOOM = 3;
/** Names of ordinary buildings appear once the town is this close (semantic zoom). */
const NAMES_AT_ZOOM = 1.45;
/** Attention chips listed on the map; the rest are counted. */
const ATTENTION_SHOWN = 3;
const judgmentLabel: Record<EvidenceControlJudgment, string> = {
  passed: "통과", failed: "실패", untested: "미시험", blocked: "시험 불가", inconclusive: "판정 보류", unknown: "조회 불가",
};
const judgmentColor: Record<EvidenceControlJudgment, string> = {
  passed: "#31b59f", failed: "#cf4e45", inconclusive: "#e0a33b", blocked: "#e0a33b", untested: "#9aa7b3", unknown: "#9aa7b3",
};

function project(x: number, y: number, z = 0): [number, number] {
  return [(x - y) * TILE * COS, (x + y) * TILE * 0.5 - z];
}
const pts = (list: [number, number][]) => list.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");

/** Height grows with the number of controls that use the evidence (log scale, low like a village). */
export function buildingHeight(controls: number): number {
  return Math.round(Math.min(72, 12 + 14 * Math.log2(1 + Math.max(0, controls))));
}

function seedOf(text: string): number {
  return [...text].reduce((hash, char) => (hash * 31 + char.charCodeAt(0)) >>> 0, 7);
}

/**
 * District shapes by building count: the Tetris pieces (single square,
 * domino, L tromino, then O, T, L, S, I), and thick L, T and S letters for
 * five to eight buildings. The provider picks one, so districts differ.
 */
const PIECES: Record<number, string[][]> = {
  1: [["#"]],
  2: [["##"]],
  3: [["##", "#."]],
  4: [["##", "##"], ["###", ".#."], ["###", "#.."], [".##", "##."], ["####"]],
  5: [["###", "##."], ["###", ".#.", ".#."], ["#..", "#..", "###"]],
  6: [["###.", ".###"], ["####", "##.."], ["##..", ".##.", "..##"]],
  7: [["##.", "##.", "###"], ["###", "###", ".#."], ["##..", ".###", "..##"]],
  8: [["##..", "##..", "####"], ["####", ".##.", ".##."], ["###.", ".##.", ".###"]],
};

function cellsOf(rows: string[]): Lot[] {
  return rows.flatMap((row, j) => [...row].flatMap((cell, i) => (cell === "#" ? [{ i, j }] : [])));
}

/** The piece for a district of `count` buildings; past eight, a tetromino of m×m lots with trees on spare lots. */
export function pieceFor(count: number, seed: number): Lot[] {
  const n = Math.max(1, count);
  if (n <= 8) return cellsOf(PIECES[n][seed % PIECES[n].length]);
  const m = Math.ceil(Math.sqrt(n / 4));
  return cellsOf(PIECES[4][seed % PIECES[4].length])
    .flatMap(({ i, j }) => Array.from({ length: m * m }, (_, k) => ({ i: i * m + (k % m), j: j * m + Math.floor(k / m) })));
}

function normalise(cells: Lot[]): Lot[] {
  const minI = Math.min(...cells.map((cell) => cell.i)), minJ = Math.min(...cells.map((cell) => cell.j));
  return cells.map(({ i, j }) => ({ i: i - minI, j: j - minJ })).sort((a, b) => a.j - b.j || a.i - b.i);
}

/** The rotations and mirror images of a piece, without repeats. */
export function orientations(cells: Lot[]): Lot[][] {
  const found = new Map<string, Lot[]>();
  let turned = cells;
  for (let turn = 0; turn < 4; turn += 1) {
    for (const shape of [turned, turned.map(({ i, j }) => ({ i: -i, j }))]) {
      const shaped = normalise(shape);
      found.set(shaped.map(({ i, j }) => `${i},${j}`).join(" "), shaped);
    }
    turned = turned.map(({ i, j }) => ({ i: -j, j: i }));
  }
  return [...found.values()];
}

const lotKey = (i: number, j: number) => `${i},${j}`;

/**
 * Stacks pieces on a `width`×`depth` board around the reserved plaza, first
 * piece at the origin. Each piece takes the spot that keeps the stack
 * shallowest, then the one touching the most pieces, edges and plaza, so the
 * pieces interlock like Tetris.
 */
function packPieces(pieces: Lot[][], width: number, depth: number, reserved: Set<string>): Lot[][] | null {
  const taken = new Set(reserved);
  const placed: Lot[][] = [];
  let reach = 0;
  for (const piece of pieces) {
    let best: { cells: Lot[]; score: number } | null = null;
    for (const shape of orientations(piece)) {
      const w = Math.max(...shape.map((cell) => cell.i)) + 1, h = Math.max(...shape.map((cell) => cell.j)) + 1;
      if (w > width || h > depth) continue;
      for (let y = 0; y + h <= depth; y += 1) for (let x = 0; x + w <= width; x += 1) {
        const cells = shape.map(({ i, j }) => ({ i: x + i, j: y + j }));
        if (cells.some(({ i, j }) => taken.has(lotKey(i, j)))) continue;
        const own = new Set(cells.map(({ i, j }) => lotKey(i, j)));
        // The hero's piece must hold the corner that becomes the front of the town.
        if (placed.length === 0 && !own.has(lotKey(0, 0))) continue;
        let snug = 0;
        for (const { i, j } of cells) for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
          const ni = i + di, nj = j + dj;
          if (!own.has(lotKey(ni, nj)) && (ni < 0 || nj < 0 || ni >= width || nj >= depth || taken.has(lotKey(ni, nj)))) snug += 1;
        }
        const score = Math.max(reach, y + h) * 1000 - snug * 10 + (y * width + x) * 0.01;
        if (!best || score < best.score) best = { cells, score };
      }
    }
    if (!best) return null;
    for (const { i, j } of best.cells) taken.add(lotKey(i, j));
    reach = Math.max(reach, ...best.cells.map((cell) => cell.j + 1));
    placed.push(best.cells);
  }
  return placed;
}

/** The central park: 2×2 lots for a real town, one lot for a hamlet, none for a handful of buildings. */
export function plazaSide(buildings: number): number {
  return buildings >= 10 ? 2 : buildings >= 6 ? 1 : 0;
}

/**
 * The board size whose stack leaves the fewest spare lots, stays roughly
 * square and puts the plaza exactly in the middle.
 */
function packTown(pieces: Lot[][]) {
  const total = pieces.reduce((sum, piece) => sum + piece.length, 0);
  const side = plazaSide(total);
  const need = total + side * side;
  const narrowest = Math.max(1, side, ...pieces.map((piece) => Math.min(...orientations(piece).map((shape) => Math.max(...shape.map((cell) => cell.i)) + 1))));
  const base = Math.ceil(Math.sqrt(need));
  let best: { placed: Lot[][]; width: number; depth: number; plaza: Lot[]; score: number } | null = null;
  for (let width = Math.max(narrowest, base - 1); width <= Math.max(narrowest, base + 3); width += 1) {
    const shallowest = Math.max(side, Math.ceil(need / width));
    for (let depth = shallowest; depth <= shallowest + 2; depth += 1) {
      const i0 = Math.floor((width - side) / 2), j0 = Math.floor((depth - side) / 2);
      const plaza = Array.from({ length: side * side }, (_, k) => ({ i: i0 + (k % side), j: j0 + Math.floor(k / side) }));
      const placed = packPieces(pieces, width, depth, new Set(plaza.map(({ i, j }) => lotKey(i, j))));
      if (!placed) continue;
      const offCentre = ((width - side) % 2) + ((depth - side) % 2);
      const score = (width * depth - need) * 2 + Math.abs(width - depth) * 3 + offCentre * 2;
      if (!best || score < best.score) best = { placed, width, depth, plaza, score };
    }
  }
  if (best) return best;
  // A piece too awkward for any bounded board: stack without a plaza.
  const width = Math.max(narrowest, base);
  const placed = packPieces(pieces, width, need, new Set()) ?? [];
  return { placed, width, depth: Math.max(1, ...placed.flat().map((cell) => cell.j + 1)), plaza: [] as Lot[], score: 0 };
}

/** Trees around the edge of the central park, leaving its middle for the fountain. */
function plazaTrees(plaza: Lot[]): Tree[] {
  if (!plaza.length) return [];
  const i0 = Math.min(...plaza.map((lot) => lot.i)), j0 = Math.min(...plaza.map((lot) => lot.j));
  const span = Math.sqrt(plaza.length) * LOT;
  const near = PIECE_INSET + 0.38, far = span - PIECE_INSET - 0.38, mid = span / 2;
  // Two trees per quadrant, clear of the cross paths and the fountain.
  const spots = span > LOT
    ? [-1, 1].flatMap((sx) => [-1, 1].flatMap((sy) => [[mid + sx * 1.15, mid + sy * 1.15, 1.15], [mid + sx * 1.2, mid + sy * 0.45, 0.8]]))
    : [[near, near, 0.9], [far, far, 0.95]];
  return spots.map(([x, y, size]) => ({ x: i0 * LOT + x, y: j0 * LOT + y, size }));
}

/** A few trees on an empty lot; the pattern depends only on where the lot is. */
function grove({ i, j }: Lot): Tree[] {
  const patterns = [
    [[0.55, 0.6, 1.1], [1.25, 1.2, 0.85]],
    [[0.95, 0.5, 1], [0.5, 1.25, 0.9], [1.3, 1.3, 0.75]],
    [[0.9, 0.9, 1.2]],
  ];
  return patterns[(i * 7 + j * 3) % patterns.length].map(([x, y, size]) => ({ x: i * LOT + x, y: j * LOT + y, size }));
}

/**
 * Each provider's district is one Tetris piece; the pieces are stacked so
 * they interlock, and the lots nothing claims become parks. The hero's piece
 * is laid first and mirrored to the front corner, with the hero (the IAM
 * credential report) on its front lot. The layout depends only on the items.
 */
export function buildTown(items: EvidenceControlMapItem[], now = Date.now()) {
  const groups = new Map<string, Tile[]>();
  for (const item of items) {
    const provider = providerOf(item);
    groups.set(provider.id, [...(groups.get(provider.id) ?? []), {
      item, provider, service: awsServiceOf(item), gx: 0, gy: 0, foot: 1,
      height: buildingHeight(item.relations.length), form: item.kind === "evidence" ? "house" : "block",
      attention: attentionOf(item, now), hero: HERO.test(item.title),
    }]);
  }
  const candidates = [...groups.values()].flat().filter((tile) => tile.hero)
    .sort((a, b) => Number(b.item.kind === "evidence") - Number(a.item.kind === "evidence") || b.item.relations.length - a.item.relations.length);
  for (const tile of candidates.slice(1)) tile.hero = false;
  const ordered = [...groups.values()].sort((a, b) => Number(b.some((tile) => tile.hero)) - Number(a.some((tile) => tile.hero))
    || Number(b[0].provider.id === "aws") - Number(a[0].provider.id === "aws") || b.length - a.length || a[0].provider.rank - b[0].provider.rank);
  for (const tiles of ordered) tiles.sort((a, b) => Number(b.hero) - Number(a.hero) || b.item.relations.length - a.item.relations.length || a.item.title.localeCompare(b.item.title, "ko"));

  const { placed, width, depth, plaza: plazaLots } = packTown(ordered.map((tiles) => pieceFor(tiles.length, seedOf(tiles[0].provider.id))));
  // Mirror so the first piece laid (the hero's) stands at the front corner.
  const flip = ({ i, j }: Lot): Lot => ({ i: width - 1 - i, j: depth - 1 - j });
  const claimed = new Set<string>();
  const plaza = plazaLots.map(flip);
  for (const lot of plaza) claimed.add(lotKey(lot.i, lot.j));
  const trees: Tree[] = plazaTrees(plaza);
  const districts: District[] = ordered.map((tiles, index) => {
    const lots = placed[index].map(flip).sort((a, b) => b.i + b.j - (a.i + a.j) || b.i - a.i);
    for (const lot of lots) claimed.add(lotKey(lot.i, lot.j));
    tiles.forEach((tile, k) => {
      const lot = lots[k];
      tile.form = tile.hero ? "block" : tile.form;
      tile.foot = tile.hero ? 1.3 : tile.form === "house" ? 0.95 : 1;
      // A little play so a district looks settled, not printed on a grid.
      const seed = seedOf(tile.item.evidenceId);
      const jx = tile.hero ? 0 : ((seed % 7) - 3) * 0.04, jy = tile.hero ? 0 : ((Math.floor(seed / 7) % 7) - 3) * 0.04;
      tile.gx = (lot.i + 0.5) * LOT - tile.foot / 2 + jx;
      tile.gy = (lot.j + 0.5) * LOT - tile.foot / 2 + jy;
    });
    for (const lot of lots.slice(tiles.length)) trees.push(...grove(lot));
    return { provider: tiles[0].provider, lots, tiles };
  });
  const parks: Lot[] = [...plaza];
  for (let i = 0; i < width; i += 1) for (let j = 0; j < depth; j += 1) {
    if (claimed.has(lotKey(i, j))) continue;
    parks.push({ i, j });
    trees.push(...grove({ i, j }));
  }
  const fountain = plaza.length
    ? { x: (Math.min(...plaza.map((lot) => lot.i)) * LOT) + Math.sqrt(plaza.length) * LOT / 2, y: (Math.min(...plaza.map((lot) => lot.j)) * LOT) + Math.sqrt(plaza.length) * LOT / 2, size: Math.sqrt(plaza.length) }
    : null;
  return { districts, tiles: districts.flatMap((district) => district.tiles), trees, parks, plaza, fountain, cols: width, rows: depth, width: width * LOT, depth: depth * LOT };
}

/** Wrap a name into at most two short lines (Hangul is about twice as wide as Latin). */
export function wrapLabel(text: string, budget = 9): string[] {
  const width = (value: string) => [...value].reduce((sum, char) => sum + (/[ㄱ-힝]/.test(char) ? 1 : char === " " ? 0.32 : 0.56), 0);
  const words = text.split(/\s+/);
  const lines: string[] = [];
  let current = "";
  for (const word of words) {
    const next = current ? `${current} ${word}` : word;
    if (width(next) <= budget || !current) current = next;
    else { lines.push(current); current = word; }
  }
  if (current) lines.push(current);
  const fit = (line: string) => {
    if (width(line) <= budget) return line;
    let out = "";
    for (const char of line) { if (width(`${out}${char}…`) > budget) break; out += char; }
    return `${out}…`;
  };
  if (lines.length <= 2) return lines.map(fit);
  return [fit(lines[0]), fit(`${lines.slice(1).join(" ")}`).replace(/…?$/, "…")];
}

export function InternalManagementMap({ items, now }: { items: EvidenceControlMapItem[]; now?: number }) {
  const town = useMemo(() => buildTown(items, now), [items, now]);
  const icons = useIconAspects(town.districts.map((district) => district.provider.id).filter((id) => id !== "upload" && id !== "other"));
  const heroId = town.tiles.find((tile) => tile.hero)?.item.evidenceId ?? town.tiles[0]?.item.evidenceId ?? null;
  const [hovered, setHovered] = useState<string | null>(null);
  const [chosen, setChosen] = useState<string | null>(null);
  const [pointer, setPointer] = useState<Pointer | null>(null);
  const home = useMemo(() => homeView(), []);
  const [view, setView] = useState<View>(home);
  const [showNames, setShowNames] = useState(false);
  const [dragging, setDragging] = useState(false);
  const svgRef = useRef<SVGSVGElement>(null);
  const drag = useRef<{ x: number; y: number; dx: number; dy: number; moved: boolean } | null>(null);

  const tileById = useMemo(() => new Map(town.tiles.map((tile) => [tile.item.evidenceId, tile])), [town.tiles]);
  // The panel always shows something: the chosen building, else the hero.
  const selected = chosen && tileById.has(chosen) ? chosen : heroId;
  const selectedTile = selected ? tileById.get(selected) ?? null : null;
  const hoveredTile = hovered && hovered !== selected ? tileById.get(hovered) ?? null : null;

  const { corners, minX, minY, maxX, maxY } = townBounds(town);
  const vw = (maxX - minX) / view.zoom, vh = (maxY - minY) / view.zoom;
  const viewBox = `${minX + (maxX - minX - vw) / 2 - view.dx} ${minY + (maxY - minY - vh) / 2 - view.dy} ${vw} ${vh}`;
  const drawOrder = [...town.tiles].sort((a, b) => a.gx + a.gy - (b.gx + b.gy) || a.gx - b.gx);
  // Buildings and trees are painted back to front together, by the depth of their centre.
  const scene = [
    ...town.tiles.map((tile) => ({ depth: tile.gx + tile.gy + tile.foot, tile, tree: null })),
    ...town.trees.map((tree) => ({ depth: tree.x + tree.y, tile: null, tree })),
  ].sort((a, b) => a.depth - b.depth);
  const attention = town.tiles.filter((tile) => tile.attention.length > 0).sort((a, b) => b.attention.length - a.attention.length);

  const box = useMemo(() => ({ minX, minY, width: maxX - minX, height: maxY - minY }), [minX, minY, maxX, maxY]);
  // React's wheel listener is passive; zooming needs preventDefault so the page does not scroll.
  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return;
    const onWheel = (event: globalThis.WheelEvent) => {
      event.preventDefault();
      const rect = svg.getBoundingClientRect();
      setView((current) => zoomAt(current, current.zoom * (event.deltaY < 0 ? 1.12 : 1 / 1.12), box, rect, event.clientX - rect.left, event.clientY - rect.top));
    };
    svg.addEventListener("wheel", onWheel, { passive: false });
    return () => svg.removeEventListener("wheel", onWheel);
  }, [box]);
  const zoomBy = (factor: number) => {
    const rect = svgRef.current?.getBoundingClientRect();
    if (rect) setView((current) => zoomAt(current, current.zoom * factor, box, rect, rect.width / 2, rect.height / 2));
  };
  const namesVisible = showNames || view.zoom >= NAMES_AT_ZOOM;
  const onPointerDown = (event: PointerEvent<SVGSVGElement>) => {
    if (event.button !== 0) return;
    drag.current = { x: event.clientX, y: event.clientY, dx: view.dx, dy: view.dy, moved: false };
  };
  const onPointerMove = (event: PointerEvent<SVGSVGElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    setPointer({ x: event.clientX - rect.left, y: event.clientY - rect.top, stageWidth: rect.width, stageHeight: rect.height });
    const start = drag.current;
    if (start && (start.moved || Math.hypot(event.clientX - start.x, event.clientY - start.y) > 4)) {
      start.moved = true;
      setDragging(true);
      const scale = vw / rect.width;
      setView((current) => ({ ...current, dx: start.dx + (event.clientX - start.x) * scale, dy: start.dy + (event.clientY - start.y) * scale }));
    }
  };
  const endDrag = () => { drag.current = null; setDragging(false); };
  const choose = (id: string) => { if (!dragging) setChosen(id); };
  const onKeyTile = (event: KeyboardEvent<SVGGElement>, id: string) => {
    if (event.key === "Enter" || event.key === " ") { event.preventDefault(); setChosen(id); }
    if (event.key === "Escape") setHovered(null);
  };

  const focusId = hovered ?? null;
  const dimmed = (tile: Tile) => (focusId
    ? tile.item.evidenceId !== focusId && tile.item.evidenceId !== selected
    : false);
  const owner = useMemo(() => new Map([
    ...town.districts.flatMap((piece) => piece.lots.map((lot) => [lotKey(lot.i, lot.j), piece.provider.id] as const)),
    ...town.parks.map((lot) => [lotKey(lot.i, lot.j), PARK] as const),
  ]), [town.districts, town.parks]);
  const scenery = focusId !== null;
  const roads = useMemo(() => roadLines(town.cols, town.rows, owner), [town.cols, town.rows, owner]);

  return <div className="town" data-town-root>
    <div className="town-stage">
      <div className="town-canvas">
        <svg aria-label="연동된 증적 지도" className={`town-svg${dragging ? " is-dragging" : ""}${view.zoom > 1.01 ? " is-zoomed" : ""}`} onPointerCancel={endDrag} onPointerDown={onPointerDown} onPointerLeave={() => { setPointer(null); endDrag(); }} onPointerMove={onPointerMove} onPointerUp={endDrag} ref={svgRef} role="img" viewBox={viewBox}>
          <defs>
            <pattern height={TILE / 2} id="town-grid" patternTransform={`matrix(${COS} 0.5 ${-COS} 0.5 0 0)`} patternUnits="userSpaceOnUse" width={TILE / 2}>
              <path d={`M ${TILE / 2} 0 L 0 0 0 ${TILE / 2}`} fill="none" stroke="#c9d7e2" strokeWidth="0.6" />
            </pattern>
          </defs>
          {/* The board is road; districts and parks are blocks set back from it on every side. */}
          <polygon className="town-road" points={pts(corners)} />
          <g aria-hidden="true">
            {roads.map(([a, b]) => {
              const [x1, y1] = project(a[0], a[1]), [x2, y2] = project(b[0], b[1]);
              return <line className="town-road-line" key={`${a.join(",")}-${b.join(",")}`} x1={x1} x2={x2} y1={y1} y2={y2} />;
            })}
          </g>

          <g aria-hidden="true" className={scenery ? "town-parks is-dim" : "town-parks"}>
            {pieceShapes(town.parks, PARK, owner).map((shape) => <polygon className="town-park" key={shape.key} points={pts(shape.polygon)} />)}
            {town.fountain ? <Plaza fountain={town.fountain} /> : null}
          </g>

          {town.districts.map((piece) => {
            const shapes = pieceShapes(piece.lots, piece.provider.id, owner);
            return <g className="town-piece" key={piece.provider.id} style={{ color: piece.provider.color }}>
              {shapes.map((shape) => <polygon className="town-piece-lot" key={shape.key} points={pts(shape.polygon)} style={{ fill: `color-mix(in srgb, ${piece.provider.color} 12%, #f7f9fb)` }} />)}
              {shapes.map((shape) => <polygon className="town-piece-grid" key={`${shape.key}-grid`} points={pts(shape.polygon)} />)}
              {shapes.flatMap((shape) => shape.edges.map(([a, b], index) => {
                const [x1, y1] = project(a[0], a[1]), [x2, y2] = project(b[0], b[1]);
                return <line className="town-piece-edge" key={`${shape.key}-${index}`} x1={x1} x2={x2} y1={y1} y2={y2} />;
              }))}
            </g>;
          })}

          {scene.map(({ tile, tree }) => tile
            ? <Building dimmed={dimmed(tile)} key={tile.item.evidenceId} mark={markOf(tile, icons)} onEnter={() => setHovered(tile.item.evidenceId)} onKey={onKeyTile} onLeave={() => setHovered(null)} onSelect={() => choose(tile.item.evidenceId)} selected={selected === tile.item.evidenceId} tile={tile} />
            : tree ? <TreeShape dimmed={scenery} key={`tree-${tree.x.toFixed(2)}-${tree.y.toFixed(2)}`} tree={tree} /> : null)}

          {/* A name hangs above its own sign, drawn over every building so no neighbour hides it. */}
          <g aria-hidden="true" className="town-labels">
            {drawOrder.filter((tile) => namesVisible || tile.hero || tile.item.evidenceId === selected || tile.item.evidenceId === hovered).map((tile) => {
              // The hero stands at the front corner, so its name goes below it where nothing is in front.
              const [x, y] = tile.hero ? project(tile.gx + tile.foot, tile.gy + tile.foot) : signAnchor(tile);
              const lines = tile.hero ? [tile.item.title] : wrapLabel(tile.item.title);
              const lineHeight = 10.5;
              const top = tile.hero ? y + 16 : y - signSize(tile) - 11 - (lines.length - 1) * lineHeight;
              return <text className={["town-label", tile.hero && "is-hero", dimmed(tile) && "is-dim"].filter(Boolean).join(" ")} key={tile.item.evidenceId} x={x} y={top}>
                {lines.map((line, index) => <tspan dy={index === 0 ? 0 : lineHeight} key={line} x={x}>{line}</tspan>)}
              </text>;
            })}
          </g>
        </svg>

        {hoveredTile ? <Preview mark={markOf(hoveredTile, icons)} pointer={pointer} tile={hoveredTile} /> : null}

        <div className="town-controls" role="toolbar" aria-label="지도 보기">
          <button aria-label="확대" onClick={() => zoomBy(1.25)} type="button"><Plus aria-hidden="true" className="size-4" /></button>
          <button aria-label="축소" onClick={() => zoomBy(0.8)} type="button"><Minus aria-hidden="true" className="size-4" /></button>
          <button aria-label="처음 위치로" onClick={() => setView(home)} type="button"><LocateFixed aria-hidden="true" className="size-4" /></button>
          <button aria-label="모든 건물 이름 보기" aria-pressed={namesVisible} className={namesVisible ? "is-on" : undefined} onClick={() => setShowNames((value) => !value)} type="button"><Tags aria-hidden="true" className="size-4" /></button>
        </div>

        {/* Attention sits in the empty front-left corner of the diamond, not over the back row. */}
        {attention.length ? <div aria-label="주의가 필요한 증적" className="town-attention" role="group">
          <span className="town-attention-title">주의 {attention.length}</span>
          {attention.slice(0, ATTENTION_SHOWN).map((tile) => <button className={selected === tile.item.evidenceId ? "is-current" : undefined} key={tile.item.evidenceId} onClick={() => setChosen(tile.item.evidenceId)} onPointerEnter={() => setHovered(tile.item.evidenceId)} onPointerLeave={() => setHovered(null)} type="button">
            {tile.item.title}{tile.attention.map((flag) => <AttentionChip compact flag={flag} key={flag} />)}
          </button>)}
          {attention.length > ATTENTION_SHOWN ? <span className="town-attention-more">외 {attention.length - ATTENTION_SHOWN}</span> : null}
        </div> : null}
      </div>

      {selectedTile ? <EvidencePanel mark={markOf(selectedTile, icons)} tile={selectedTile} /> : null}
    </div>

    <div className="town-legend">
      <span><i className="town-key-dashed" />연동 미설정</span>
      <span><Clock3 aria-hidden="true" className="size-3.5" />{STALE_AFTER_DAYS}일 넘게 수집 없음</span>
      <span><i className="town-key-badge">1/3</i>연결 통제 중 실패</span>
      <span className="town-legend-note">높은 건물일수록 많은 통제가 쓰는 증적입니다. <span className="max-[1100px]:hidden">건물을 누르면 오른쪽에 증적 내용이 열립니다. 휠로 확대, 끌어서 이동.</span><span className="hidden max-[1100px]:inline">건물을 누르면 아래에 증적 내용이 열립니다. + 버튼이나 휠로 확대, 끌어서 이동.</span></span>
    </div>
  </div>;
}

/**
 * Official brand files live at /icons/<provider>.svg (each brand's own terms
 * apply; see icons/SOURCES.md). Read each once for its aspect ratio — wide
 * wordmarks get a wider sign instead of being squeezed. Missing files fall
 * back to a category glyph.
 */
function useIconAspects(providerIds: string[]): Map<string, number> {
  const key = providerIds.join(",");
  const [aspects, setAspects] = useState<Map<string, number>>(() => new Map());
  useEffect(() => {
    const controller = new AbortController();
    const ids = key ? key.split(",") : [];
    Promise.all(ids.map(async (id): Promise<[string, number] | null> => {
      try {
        const response = await fetch(`/icons/${id}.svg`, { signal: controller.signal });
        if (!response.ok || !(response.headers.get("content-type") ?? "").includes("svg")) return null;
        const head = (await response.text()).slice(0, 2000);
        const box = head.match(/viewBox\s*=\s*["']\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)/i);
        const ratio = box ? Number(box[1]) / Number(box[2]) : 1;
        return [id, Number.isFinite(ratio) && ratio > 0 ? ratio : 1];
      } catch {
        return null;
      }
    })).then((found) => {
      if (!controller.signal.aborted) setAspects(new Map(found.filter((entry): entry is [string, number] => entry !== null)));
    });
    return () => controller.abort();
  }, [key]);
  return aspects;
}

/** Content of one building, loaded on demand and cached per item. */
function useEvidenceContent(item: EvidenceControlMapItem | null): { content: EvidenceContent | null; error: boolean } {
  const [state, setState] = useState<{ id: string | null; content: EvidenceContent | null; error: boolean }>({ id: null, content: null, error: false });
  useEffect(() => {
    if (!item) return;
    let active = true;
    loadEvidenceContent(item)
      .then((content) => { if (active) setState({ id: item.evidenceId, content, error: false }); })
      .catch(() => { if (active) setState({ id: item.evidenceId, content: null, error: true }); });
    return () => { active = false; };
  }, [item]);
  return item && state.id === item.evidenceId ? state : { content: null, error: false };
}

function AttentionChip({ flag, compact = false }: { flag: Attention; compact?: boolean }) {
  const text = flag === "failed" ? "실패" : flag === "unconnected" ? "미연결" : "오래됨";
  const Icon = flag === "failed" ? AlertTriangle : flag === "unconnected" ? PlugZap : Clock3;
  return <em className={flag === "failed" ? "is-failed" : undefined} title={compact ? text : undefined}><Icon aria-hidden="true" className="size-3" />{compact ? <span className="sr-only">{text}</span> : text}</em>;
}

const signSize = (tile: Tile) => (tile.hero ? 30 : 22);

/** Where a building's sign stands: over the middle of a flat roof, or over the ridge of a house. */
function signAnchor(tile: Tile): [number, number] {
  const { gx, gy, foot, height } = tile;
  return project(gx + foot / 2, gy + foot / 2, height);
}

/** Roofs take the district colour, softened so dark brands (GitHub, uploads) do not read as holes. */
const roofTint = (color: string) => `color-mix(in srgb, ${color} 62%, #ffffff)`;

function Building({ tile, selected, dimmed, mark, onEnter, onLeave, onSelect, onKey }: {
  tile: Tile; selected: boolean; dimmed: boolean; mark: Mark | null; onEnter: () => void; onLeave: () => void; onSelect: () => void;
  onKey: (event: KeyboardEvent<SVGGElement>, id: string) => void;
}) {
  const { gx, gy, foot, height: H, provider, item, attention, form } = tile;
  const x0 = gx, x1 = gx + foot, y0 = gy, y1 = gy + foot, ym = (y0 + y1) / 2;
  const house = form === "house";
  // A house is walls plus a gable roof whose ridge reaches the full height.
  const rise = house ? Math.round(Math.min(14, Math.max(9, H * 0.38))) : 0;
  const wall = H - rise;
  const unconnected = attention.includes("unconnected");
  const stale = attention.includes("stale");
  const failed = item.relations.filter((relation) => relation.judgment === "failed").length;
  const size = signSize(tile);
  const className = ["town-block", house && "is-house", unconnected && "is-unconnected", selected && "is-selected", tile.hero && "is-hero", dimmed && "is-dim"].filter(Boolean).join(" ");
  const tint = unconnected ? undefined : roofTint(provider.color);
  const left = [project(x0, y1, wall), project(x1, y1, wall), project(x1, y1, 0), project(x0, y1, 0)];
  const right = house
    ? [project(x1, y0, wall), project(x1, ym, H), project(x1, y1, wall), project(x1, y1, 0), project(x1, y0, 0)]
    : [project(x1, y0, H), project(x1, y1, H), project(x1, y1, 0), project(x1, y0, 0)];
  const top = [project(x0, y0, H), project(x1, y0, H), project(x1, y1, H), project(x0, y1, H)];
  const [cx, cy] = signAnchor(tile);
  const eave = 0.06;
  const pane = (face: "left" | "right", a: number, b: number, z0: number, z1: number) => face === "left"
    ? [project(x0 + a * foot, y1, z1), project(x0 + b * foot, y1, z1), project(x0 + b * foot, y1, z0), project(x0 + a * foot, y1, z0)]
    : [project(x1, y0 + a * foot, z1), project(x1, y0 + b * foot, z1), project(x1, y0 + b * foot, z0), project(x1, y0 + a * foot, z0)];
  return <g aria-label={`${tile.service ? `AWS ${tile.service.name}` : provider.name} · ${item.title}`} aria-pressed={selected} className={className} onBlur={onLeave} onClick={onSelect} onFocus={onEnter} onKeyDown={(event) => onKey(event, item.evidenceId)} onPointerEnter={onEnter} onPointerLeave={onLeave} role="button" tabIndex={0}>
    <polygon className="town-shadow" points={pts([project(x0 + 0.05, y0 + 0.05), project(x1 + 0.2, y0 + 0.05), project(x1 + 0.2, y1 + 0.2), project(x0 + 0.05, y1 + 0.2)])} />
    <polygon className="town-face-left" points={pts(left)} />
    <polygon className="town-face-right" points={pts(right)} />
    {house ? <>
      <polygon className="town-door" points={pts(pane("left", 0.3, 0.5, 0, Math.min(8, wall - 2)))} />
      {wall >= 14 ? <polygon className="town-pane" points={pts(pane("left", 0.62, 0.82, wall * 0.42, wall * 0.42 + 5))} /> : null}
      {wall >= 14 ? <polygon className="town-pane is-right" points={pts(pane("right", 0.18, 0.36, wall * 0.42, wall * 0.42 + 5))} /> : null}
      <polygon className="town-roof-back" points={pts([project(x0 - eave, y0 - eave, wall - 1), project(x1 + eave, y0 - eave, wall - 1), project(x1 + eave, ym, H), project(x0 - eave, ym, H)])} style={{ fill: tint }} />
      <polygon className="town-roof-front" points={pts([project(x0 - eave, ym, H), project(x1 + eave, ym, H), project(x1 + eave, y1 + eave, wall - 1), project(x0 - eave, y1 + eave, wall - 1)])} style={{ fill: tint }} />
    </> : <>
      {Array.from({ length: Math.max(1, Math.floor((H - 6) / 16)) }, (_, level) => {
        const z0 = 7 + level * 16;
        return [
          <polygon className="town-pane" key={`l${level}a`} points={pts(pane("left", 0.16, 0.38, z0, z0 + 6))} />,
          <polygon className="town-pane" key={`l${level}b`} points={pts(pane("left", 0.56, 0.78, z0, z0 + 6))} />,
          <polygon className="town-pane is-right" key={`r${level}`} points={pts(pane("right", 0.3, 0.6, z0, z0 + 6))} />,
        ];
      })}
      <polygon className="town-face-top" points={pts(top)} style={{ stroke: provider.color }} />
      <polygon className="town-roof-stripe" points={pts([project(x0, y1 - 0.12, H), project(x1, y1 - 0.12, H), project(x1, y1, H), project(x0, y1, H)])} style={{ fill: unconnected ? undefined : provider.color }} />
    </>}
    <Sign mark={mark} provider={provider} size={size} x={cx} y={cy} />
    {failed > 0 ? <g className="town-badge" transform={`translate(${cx + size / 2 + 2} ${cy - size - 4})`}><rect height="12" rx="3" width={failed >= 10 ? 32 : 26} x="-4" y="-9" /><text y="0">{failed}/{item.relations.length}</text></g> : null}
    {stale ? <g className="town-stale" transform={`translate(${cx - size / 2 - 8} ${cy - size - 2})`}><circle r="6" /><path d="M0 -3.4v3.4l2.2 1.6" /></g> : null}
    {unconnected ? <g className="town-plug" transform={`translate(${cx} ${cy + 3})`}><path d="M-3 -4v3 M3 -4v3 M-4 -1h8v2a4 4 0 0 1-8 0z M0 5v3" /></g> : null}
  </g>;
}

/** A round tree on a short trunk; scenery only, so it never takes focus or pointer events. */
function TreeShape({ tree, dimmed }: { tree: Tree; dimmed: boolean }) {
  const [x, y] = project(tree.x, tree.y);
  const r = 5.5 * tree.size, trunk = 4.5 * tree.size;
  return <g aria-hidden="true" className={dimmed ? "town-tree is-dim" : "town-tree"} transform={`translate(${x.toFixed(1)} ${y.toFixed(1)})`}>
    <ellipse className="town-tree-shadow" cx={r * 0.35} cy={0.5} rx={r * 0.95} ry={r * 0.42} />
    <path className="town-tree-trunk" d={`M0 0V${(-trunk - r * 0.4).toFixed(1)}`} />
    <circle className="town-tree-canopy" cy={-trunk - r * 0.85} r={r} />
    <circle className="town-tree-light" cx={-r * 0.32} cy={-trunk - r * 1.15} r={r * 0.42} />
  </g>;
}

type Pointer = { x: number; y: number; stageWidth: number; stageHeight: number };
type View = { zoom: number; dx: number; dy: number };
type Town = ReturnType<typeof buildTown>;

/** The ring road around the town is as wide as the roads inside it. */
const RING = ROAD / 2;

/** The camera frames what is built (ground plus the tallest sign), not an empty board. */
function townBounds(town: Town) {
  const corners = [project(-RING, -RING), project(town.width + RING, -RING), project(town.width + RING, town.depth + RING), project(-RING, town.depth + RING)];
  const tops = town.tiles.map((tile) => project(tile.gx + tile.foot / 2, tile.gy + tile.foot / 2, tile.height + (tile.hero ? 30 : 22) + 22)[1]);
  return {
    corners,
    minX: Math.min(...corners.map((c) => c[0])) - 10,
    maxX: Math.max(...corners.map((c) => c[0])) + 10,
    minY: Math.min(corners[0][1], ...tops) - 8,
    maxY: Math.max(...corners.map((c) => c[1])) + 22,
  };
}

/** The whole town fills the frame; AWS and its IAM credential report stand at the front. */
function homeView(): View {
  return { zoom: 1, dx: 0, dy: 0 };
}

/**
 * Centre lines of the roads: every lot edge where two different blocks meet,
 * merged into straight runs so the dashes stay even.
 */
function roadLines(cols: number, rows: number, owner: Map<string, string>): [[number, number], [number, number]][] {
  const runs: [[number, number], [number, number]][] = [];
  const sweep = (lines: number, length: number, split: (line: number, at: number) => boolean, at: (line: number, from: number, to: number) => [[number, number], [number, number]]) => {
    for (let line = 1; line < lines; line += 1) {
      let start: number | null = null;
      for (let k = 0; k <= length; k += 1) {
        const apart = k < length && split(line, k);
        if (apart && start === null) start = k;
        if (!apart && start !== null) { runs.push(at(line, start, k)); start = null; }
      }
    }
  };
  sweep(cols, rows, (i, j) => owner.get(lotKey(i - 1, j)) !== owner.get(lotKey(i, j)), (i, from, to) => [[i * LOT, from * LOT], [i * LOT, to * LOT]]);
  sweep(rows, cols, (j, i) => owner.get(lotKey(i, j - 1)) !== owner.get(lotKey(i, j)), (j, from, to) => [[from * LOT, j * LOT], [to * LOT, j * LOT]]);
  return runs;
}

/** The central park's cross paths and fountain (an isometric circle is an ellipse √2 wide). */
function Plaza({ fountain }: { fountain: { x: number; y: number; size: number } }) {
  const { x, y, size } = fountain;
  const half = (size * LOT) / 2 - PIECE_INSET, lane = 0.13;
  const strip = (x0: number, y0: number, x1: number, y1: number) => pts([project(x0, y0), project(x1, y0), project(x1, y1), project(x0, y1)]);
  const [cx, cy] = project(x, y);
  const radius = 0.42 * size;
  const rx = radius * TILE * COS * Math.SQRT2, ry = radius * TILE * 0.5 * Math.SQRT2;
  return <g className="town-plaza">
    <polygon className="town-path" points={strip(x - half, y - lane, x + half, y + lane)} />
    <polygon className="town-path" points={strip(x - lane, y - half, x + lane, y + half)} />
    <ellipse className="town-fountain-rim" cx={cx} cy={cy} rx={rx} ry={ry} />
    <ellipse className="town-fountain-water" cx={cx} cy={cy - 1} rx={rx * 0.78} ry={ry * 0.78} />
    <path className="town-fountain-jet" d={`M${cx.toFixed(1)} ${(cy - 2).toFixed(1)}v${(-7 * size).toFixed(1)}`} />
    <ellipse className="town-fountain-water" cx={cx} cy={cy - 2 - 7 * size} rx={2.2 * size} ry={1.1 * size} />
  </g>;
}

/** Lots that are parks rather than part of a district. */
const PARK = "park";

/** Lot polygons of one Tetris piece (or the parks), pulled in only on sides that face something else. */
function pieceShapes(lots: Lot[], id: string, owner: Map<string, string>) {
  const same = (i: number, j: number) => owner.get(lotKey(i, j)) === id;
  return lots.map(({ i, j }) => {
    const x0 = i * LOT + (same(i - 1, j) ? 0 : PIECE_INSET), x1 = (i + 1) * LOT - (same(i + 1, j) ? 0 : PIECE_INSET);
    const y0 = j * LOT + (same(i, j - 1) ? 0 : PIECE_INSET), y1 = (j + 1) * LOT - (same(i, j + 1) ? 0 : PIECE_INSET);
    const edges: [[number, number], [number, number]][] = [];
    if (!same(i - 1, j)) edges.push([[x0, y0], [x0, y1]]);
    if (!same(i + 1, j)) edges.push([[x1, y0], [x1, y1]]);
    if (!same(i, j - 1)) edges.push([[x0, y0], [x1, y0]]);
    if (!same(i, j + 1)) edges.push([[x0, y1], [x1, y1]]);
    return { key: `${i},${j}`, polygon: [project(x0, y0), project(x1, y0), project(x1, y1), project(x0, y1)] as [number, number][], edges };
  });
}

/** Zoom so the world point under (px, py) stays under the pointer (viewBox letterboxing included). */
function zoomAt(view: View, nextZoom: number, box: { minX: number; minY: number; width: number; height: number }, rect: DOMRect, px: number, py: number): View {
  const zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, nextZoom));
  const frame = (current: View) => {
    const vw = box.width / current.zoom, vh = box.height / current.zoom;
    const vx = box.minX + (box.width - vw) / 2 - current.dx, vy = box.minY + (box.height - vh) / 2 - current.dy;
    const scale = Math.min(rect.width / vw, rect.height / vh);
    return { vw, vh, vx, vy, scale, offX: (rect.width - vw * scale) / 2, offY: (rect.height - vh * scale) / 2 };
  };
  const before = frame(view);
  const wx = before.vx + (px - before.offX) / before.scale, wy = before.vy + (py - before.offY) / before.scale;
  const vw = box.width / zoom, vh = box.height / zoom;
  const scale = before.scale * (zoom / view.zoom);
  const vx = wx - (px - before.offX) / scale, vy = wy - (py - before.offY) / scale;
  return { zoom, dx: box.minX + (box.width - vw) / 2 - vx, dy: box.minY + (box.height - vh) / 2 - vy };
}

/** An AWS building shows its own service icon; every other building shows its provider's brand file, if one is installed. */
function markOf(tile: Tile, aspects: Map<string, number>): Mark | null {
  if (tile.service) return { href: tile.service.href, aspect: 1 };
  const aspect = aspects.get(tile.provider.id);
  return aspect ? { href: `/icons/${tile.provider.id}.svg`, aspect } : null;
}

/** Small upright icon for cards and the panel header; a category glyph when no file is installed. */
function MarkIcon({ mark, provider, size }: { mark: Mark | null; provider: Provider; size: number }) {
  if (mark) {
    const width = Math.min(size * 3, size * mark.aspect);
    return <svg aria-hidden="true" height={size} width={width}><image height={size} href={mark.href} preserveAspectRatio="xMidYMid meet" width={width} /></svg>;
  }
  return <svg aria-hidden="true" height={size} viewBox="0 0 24 24" width={size}>{provider.mark ? <path d={provider.mark} fill={provider.color} /> : <path d={provider.glyph} fill="none" stroke={provider.color} strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.8" />}</svg>;
}

/** Brand sign: upright, native proportions, on a neutral card — never skewed onto the roof. */
function Sign({ provider, mark, size, x, y }: { provider: Provider; mark: Mark | null; size: number; x: number; y: number }) {
  const inner = size - 7;
  const width = mark ? Math.min(size * 2.8, Math.max(size, inner * mark.aspect + 7)) : size;
  return <g className="town-sign" transform={`translate(${x - width / 2} ${y - size - 6})`}>
    <rect height={size} rx="5" width={width} />
    {mark
      ? <image height={inner} href={mark.href} preserveAspectRatio="xMidYMid meet" width={width - 7} x="3.5" y="3.5" />
      : provider.mark
        ? <path d={provider.mark} fill={provider.color} transform={`translate(3.5 3.5) scale(${inner / 24})`} />
        : <path d={provider.glyph} fill="none" stroke={provider.color} strokeLinecap="round" strokeLinejoin="round" strokeWidth="1.8" transform={`translate(3.5 3.5) scale(${inner / 24})`} />}
  </g>;
}

function cardStyle(pointer: Pointer | null, width: number, height: number) {
  if (!pointer) return { right: 16, top: 16 };
  const left = pointer.x + 18 + width > pointer.stageWidth ? Math.max(8, pointer.x - 18 - width) : pointer.x + 18;
  const top = pointer.y + 18 + height > pointer.stageHeight ? Math.max(8, pointer.y - 18 - height) : pointer.y + 18;
  return { left, top };
}

function Preview({ tile, mark, pointer }: { tile: Tile; mark: Mark | null; pointer: Pointer | null }) {
  const { item, provider, attention } = tile;
  const { content } = useEvidenceContent(item);
  const failed = item.relations.filter((relation) => relation.judgment === "failed").length;
  const rows = content?.rows ?? [];
  return <aside className="town-card" role="tooltip" style={cardStyle(pointer, 320, 290)}>
    <p className="town-card-kicker"><MarkIcon mark={mark} provider={provider} size={14} />{tile.service ? `AWS ${tile.service.name}` : provider.name}{item.kind === "evidence" ? ` · ${item.assetKey}` : " · 자동 수집"}</p>
    <h3>{item.title}</h3>
    <p className="town-card-status">{collectedText(item)} · 통제 {item.relations.length}건{failed ? " · " : ""}{failed ? <span className="is-bad">실패 {failed}</span> : null}</p>
    {attention.length ? <p className="town-card-flags">{attention.map((flag) => <AttentionChip flag={flag} key={flag} />)}</p> : null}
    <p className="town-card-sub">현재 내용{content ? ` · ${rows.length}건` : ""}</p>
    {!content ? <p className="town-card-hint">내용을 읽는 중…</p> : rows.length === 0 ? <p className="town-card-hint">{emptyContentText(item, content)}</p> : <ul className="town-content-mini">
      {rows.slice(0, 4).map((row) => <li key={`${row.source}-${row.target}`}>
        <i style={{ background: judgmentColor[row.judgment] }} />
        <span><b>{row.target}</b> {row.summary}</span>
      </li>)}
    </ul>}
    {rows.length > 4 ? <p className="town-card-hint">외 {rows.length - 4}건 · 건물을 누르면 전체 내용이 열립니다.</p> : <p className="town-card-hint">건물을 누르면 오른쪽에 전체 내용이 열립니다.</p>}
  </aside>;
}

function collectedText(item: EvidenceControlMapItem): string {
  if (!item.latestCollectedAt) return item.kind === "evidence" ? "등록된 버전 없음" : "수집 기록 없음";
  return item.kind === "evidence" ? `${formatDate(item.latestCollectedAt)} 버전` : `${formatDate(item.latestCollectedAt)} 수집`;
}

function emptyContentText(item: EvidenceControlMapItem, content: EvidenceContent): string {
  if (content.state === "unavailable") return "저장된 스냅샷을 읽지 못했습니다. 통제 항목의 검증 탭에서 확인하세요.";
  if (content.state === "pending") return "아직 이 증적을 쓴 Test & Review 스냅샷이 없습니다.";
  return item.kind === "evidence" ? "스냅샷에 이 파일을 직접 가리키는 관찰값이 없습니다. 파일 내용은 증적 관리에서 확인하세요." : "이 연동의 관찰값이 없습니다.";
}

function formatBytes(value: number | null): string {
  if (value === null) return "—";
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / 1024 / 1024).toFixed(1)} MB`;
}

const CONTENT_FILTERS: { id: "all" | "failed" | "inconclusive" | "passed"; label: string }[] = [
  { id: "all", label: "전체" }, { id: "failed", label: "실패" }, { id: "inconclusive", label: "판정 보류" }, { id: "passed", label: "통과" },
];

function EvidencePanel({ tile, mark }: { tile: Tile; mark: Mark | null }) {
  const { item, provider, attention } = tile;
  const { content, error } = useEvidenceContent(item);
  const [filter, setFilter] = useState<(typeof CONTENT_FILTERS)[number]["id"]>("all");
  const [showControls, setShowControls] = useState(false);
  const rows = (content?.rows ?? []).filter((row) => filter === "all" || row.judgment === filter);
  const counts = { failed: 0, inconclusive: 0, passed: 0 };
  for (const row of content?.rows ?? []) counts[row.judgment] += 1;
  const byScope = new Map<string, EvidenceControlRelation[]>();
  for (const relation of item.relations) byScope.set(relation.instanceName, [...(byScope.get(relation.instanceName) ?? []), relation]);
  const logLike = /cloudtrail|flow logs|alerts|sign-ins|audit/i.test(item.title);

  return <section aria-label={`${item.title} 증적 내용`} aria-live="polite" className="town-panel">
    <header className="town-panel-head">
      <span className="town-panel-mark"><MarkIcon mark={mark} provider={provider} size={22} /></span>
      <div>
        <p className="town-card-kicker">{tile.service ? `AWS ${tile.service.name}` : provider.name} · {item.kind === "evidence" ? `저장된 증적 ${item.assetKey}` : "자동 수집 연동"}</p>
        <h3>{item.title}</h3>
        <p className="town-panel-meta">{collectedText(item)} · 통제 {item.relations.length}건</p>
      </div>
    </header>
    {attention.length ? <p className="town-card-flags">{attention.map((flag) => <AttentionChip flag={flag} key={flag} />)}</p> : null}

    <div className="town-panel-section">
      <div className="town-panel-title">
        <h4>현재 내용</h4>
        {content?.latestObservedAt ? <span>{formatDateTime(content.latestObservedAt)} 기준</span> : null}
      </div>
      {content && content.rows.length > 0 ? <div className="town-filter" role="tablist" aria-label="내용 판정 필터">
        {CONTENT_FILTERS.map((option) => {
          const count = option.id === "all" ? content.rows.length : counts[option.id];
          if (option.id !== "all" && count === 0) return null;
          return <button aria-selected={filter === option.id} className={filter === option.id ? "is-on" : undefined} key={option.id} onClick={() => setFilter(option.id)} role="tab" type="button">{option.label} {count}</button>;
        })}
      </div> : null}
      {error ? <p className="town-card-hint">내용을 불러오지 못했습니다. 잠시 후 다시 시도하세요.</p>
        : !content ? <p className="town-card-hint">내용을 읽는 중…</p>
          : content.rows.length === 0 ? <p className="town-card-hint">{emptyContentText(item, content)}</p>
            : <ul className="town-content">
              {rows.slice(0, 60).map((row) => <li className={row.judgment === "failed" ? "is-failed" : undefined} key={`${row.source}-${row.target}`}>
                <div className="town-content-head">
                  <i style={{ background: judgmentColor[row.judgment] }} />
                  <b>{row.target}</b>
                  <em>{judgmentLabel[row.judgment]}{row.unconnected ? " · 연동 미설정" : ""}</em>
                </div>
                <p>{row.summary}</p>
                <small>{row.controls.map((control) => `${control.key} ${control.instanceName}`).join(" · ")}{row.source !== item.title ? ` · ${row.source}` : ""}</small>
              </li>)}
            </ul>}
      {rows.length > 60 ? <p className="town-card-hint">{rows.length - 60}건 더 있습니다. 통제 항목의 검증 탭에서 전체를 확인하세요.</p> : null}
    </div>

    {content?.file ? <div className="town-panel-section">
      <h4>파일</h4>
      <dl className="town-facts">
        <div><dt>파일</dt><dd>{content.file.fileName ?? "—"} (v{content.file.versionNo}, {formatBytes(content.file.sizeBytes)})</dd></div>
        {content.file.sourceGeneratedAt ? <div><dt>원천 생성</dt><dd>{formatDateTime(content.file.sourceGeneratedAt)} (KST)</dd></div> : null}
        <div><dt>보관</dt><dd>{formatDateTime(content.file.collectedAt ?? content.file.submittedAt)} (KST)</dd></div>
        <div><dt>SHA-256</dt><dd className="town-digest">{content.file.digest ? content.file.digest.replace(/^sha256:/, "").slice(0, 16) + "…" : "—"}</dd></div>
      </dl>
    </div> : null}

    <div className="town-panel-section">
      <button aria-expanded={showControls} className="town-panel-toggle" onClick={() => setShowControls((open) => !open)} type="button">
        <h4>이 증적을 쓰는 통제 {item.relations.length}건</h4><span>{showControls ? "접기" : "펼치기"}</span>
      </button>
      {showControls ? [...byScope.entries()].map(([scope, relations]) => <div className="town-scope" key={scope}>
        <p>{scope} <span>{relations.length}건</span></p>
        <ul>{relations.map((relation) => <li key={relation.instanceControlId}>
          <i style={{ background: judgmentColor[relation.judgment] }} />
          <a href={`/control-items/${relation.instanceControlId}?tab=${relation.collection ? "test" : "evidence"}`}><b>{relation.controlKey}</b> {relation.controlTitle}</a>
          <em>{judgmentLabel[relation.judgment]}</em>
        </li>)}</ul>
      </div>) : null}
    </div>

    <p className="town-panel-foot">{item.kind === "evidence" ? "원본은 증적 버전으로 보관되고 SHA-256으로 검증됩니다." : logLike ? "요약만 보관합니다. 원본 로그는 원천 시스템에 있습니다(2.9.4)." : "내용은 통제별 Test & Review 스냅샷(SHA-256 기록)에서 읽었습니다."}
      {item.kind === "evidence" ? <> <a href={`/evidence?q=${encodeURIComponent(item.assetKey)}`}>증적 관리에서 열기</a></> : null}</p>
  </section>;
}
