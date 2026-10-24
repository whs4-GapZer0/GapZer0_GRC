import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";
import path from "node:path";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const frontendRoot = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const vite = await createServer({ appType: "custom", logLevel: "error", resolve: { alias: { "@": frontendRoot } }, root: frontendRoot });
const { DonutRate } = await vite.ssrLoadModule("/components/donut-rate.tsx");
const { PassRate } = await vite.ssrLoadModule("/components/instance-list-page.tsx");
after(async () => { await vite.close(); });

const donut = (props) => renderToStaticMarkup(React.createElement(DonutRate, props));
const metric = (numerator, denominator) => ({ as_of: "2026-10-06T00:00:00Z", calculation_version: "v", numerator, denominator, passed: numerator, failed: 0, untested: 0, approved_exceptions: 0 });
// Default size 22 with a 3px stroke: radius 9.5.
const circumference = Number((2 * Math.PI * 9.5).toFixed(3));

test("목록의 열 제목은 통과율이고 유형·통제 수 열은 그대로다", async () => {
  const page = await readFile(path.join(frontendRoot, "components/instance-list-page.tsx"), "utf8");
  assert.match(page, /<TableHead className="p-4">통제 수<\/TableHead><TableHead className="p-4">통과율<\/TableHead><\/TableRow><\/TableHeader>/);
  assert.doesNotMatch(page, /<TableHead className="p-4">준수율<\/TableHead>/);
  assert.match(page, /<label className="sr-only" htmlFor="instance-type">유형 필터<\/label>/);
  assert.match(page, /<TableCell className="p-4" data-label="유형">\{instanceTypeLabels\[instance\.type\]\}<\/TableCell><TableCell className="p-4" data-label="통제 수">\{instance\.instance_summary\?\.provisioned_instance_controls \?\? 0\}<\/TableCell>/);
  assert.match(page, /<TableCell className="p-4" data-label="통과율"><PassRate compliance=\{instance\.instance_summary\?\.compliance\} \/><\/TableCell>/);
});

test("도넛은 0%·50%·100%를 12시에서 시계 방향으로 채운다", () => {
  const empty = donut({ value: 0 });
  assert.match(empty, /class="stroke-primary\/20"/);
  assert.doesNotMatch(empty, /class="stroke-primary"/);

  const half = donut({ value: 50 });
  assert.match(half, new RegExp(`stroke-dasharray="${Number((circumference / 2).toFixed(3))} ${circumference}"`));
  assert.match(half, /transform="rotate\(-90 11 11\)"/);
  assert.match(half, /class="stroke-primary"/);

  const full = donut({ value: 100 });
  assert.match(full, new RegExp(`stroke-dasharray="${circumference} ${circumference}"`));
});

test("도넛은 장식이라 스크린리더에서 숨기고 크기와 범위를 지킨다", () => {
  const html = donut({ value: 42, size: 24 });
  assert.match(html, /^<svg aria-hidden="true" focusable="false" width="24" height="24" viewBox="0 0 24 24"/);
  assert.match(donut({ value: 150 }), /data-percent="100"/);
  assert.match(donut({ value: -5 }), /data-percent="0"/);
  assert.match(donut({ value: Number.NaN }), /data-percent="0"/);
});

test("통과율 칸은 기존 반올림 숫자 오른쪽에 같은 값의 도넛을 둔다", () => {
  const html = renderToStaticMarkup(React.createElement(PassRate, { compliance: metric(2, 3) }));
  assert.match(html, /^<span class="inline-flex items-center gap-2"><span>67%<\/span><svg aria-hidden="true"/);
  assert.match(html, /data-percent="67"/);
  assert.match(renderToStaticMarkup(React.createElement(PassRate, { compliance: metric(74, 74) })), /<span>100%<\/span><svg[^>]*data-percent="100"/);
  assert.match(renderToStaticMarkup(React.createElement(PassRate, { compliance: metric(0, 74) })), /<span>0%<\/span><svg[^>]*data-percent="0"/);
});

test("값이 없거나 분모가 0이면 도넛 없이 '-'만 보인다", () => {
  for (const compliance of [undefined, metric(0, 0)]) {
    assert.equal(renderToStaticMarkup(React.createElement(PassRate, { compliance })), "-");
  }
});
