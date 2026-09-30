import assert from "node:assert/strict";
import { after, afterEach, test } from "node:test";
import { fileURLToPath } from "node:url";
import path from "node:path";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";
import { importProwlerEvidence, listProwlerEvidenceVersions } from "../lib/grc-api.ts";

const frontendRoot = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const vite = await createServer({
  appType: "custom",
  logLevel: "error",
  resolve: { alias: { "@": frontendRoot } },
  root: frontendRoot,
});
const { ProwlerEvidenceImport } = await vite.ssrLoadModule("/components/prowler-evidence-import.tsx");

const originalFetch = globalThis.fetch;
const originalWindow = globalThis.window;
const json = (value, status = 200) => new Response(JSON.stringify(value), { status, headers: { "content-type": "application/json" } });

function browserFetch(handler) {
  globalThis.window = {};
  globalThis.fetch = handler;
}

afterEach(() => {
  globalThis.fetch = originalFetch;
  globalThis.window = originalWindow;
});

after(async () => {
  await vite.close();
});

test("Prowler import API는 세 필드와 호출자가 만든 Idempotency-Key를 그대로 전송한다", async () => {
  const request = {
    source_evidence_version_id: "120001000001",
    test_definition_revision_id: 7,
    mapped_check_ids: ["secure-config-check"],
  };
  browserFetch(async (url, options) => {
    assert.equal(url, "/api/v1/instance-controls/090001000001/prowler-imports");
    assert.equal(options.method, "POST");
    assert.equal(new Headers(options.headers).get("Idempotency-Key"), "0a284ca0-d768-4e2e-b104-82b52d66da7e");
    assert.deepEqual(JSON.parse(options.body), request);
    return json({
      id: "d5f4f644-0064-4e8e-93b9-97c5bb479a14",
      status: "completed",
      source_evidence_version_id: request.source_evidence_version_id,
      instance_id: "030001000001",
      instance_control_id: "090001000001",
      summary: { source_format: "prowler_json", finding_count: 1, materialized_finding_count: 1, passed_count: 0, failed_count: 1, inconclusive_count: 0 },
      materialized_test_runs: [{ test_run_id: "150001000001", check_id: request.mapped_check_ids[0], judgment: "failed" }],
    }, 201);
  });

  const result = await importProwlerEvidence("090001000001", request, "0a284ca0-d768-4e2e-b104-82b52d66da7e");
  assert.equal(result.summary.materialized_finding_count, 1);
});

test("Prowler 선택 목록은 현재 통제에 연결된 stored JSON version만 포함한다", async () => {
  const controlId = "090001000001";
  browserFetch(async (url) => {
    if (String(url).startsWith(`/api/v1/instance-controls/${controlId}/evidence-links`)) {
      return json({
        data: [
          { evidence_link: { link_mode: "rolling", evidence_version_id: null }, evidence_asset: { id: "110001000001", title: "Prowler 결과", media_type: "application/json" } },
          { evidence_link: { link_mode: "snapshot", evidence_version_id: "120001000003" }, evidence_asset: { id: "110001000002", title: "OCSF 결과", media_type: "application/ocsf+json" } },
          { evidence_link: { link_mode: "rolling", evidence_version_id: null }, evidence_asset: { id: "110001000003", title: "PDF", media_type: "application/pdf" } },
        ],
        page: { next_cursor: null, limit: 100 },
      });
    }
    const assetId = String(url).match(/\/evidence\/(\d+)/)?.[1];
    const versions = {
      "110001000001": [
        { id: "120001000001", version_no: 1, content_status: "available", storage_state: "stored", submitted_at: "2026-09-29T00:00:00Z" },
        { id: "120001000002", version_no: 2, content_status: "pending", storage_state: "stored", submitted_at: "2026-09-30T00:00:00Z" },
      ],
      "110001000002": [
        { id: "120001000003", version_no: 1, content_status: "available", storage_state: "stored", submitted_at: "2026-09-28T00:00:00Z" },
        { id: "120001000004", version_no: 2, content_status: "available", storage_state: "stored", submitted_at: "2026-09-30T00:00:00Z" },
      ],
      "110001000003": [
        { id: "120001000005", version_no: 1, content_status: "available", storage_state: "stored", submitted_at: "2026-09-30T00:00:00Z" },
      ],
    };
    return json({ versions: versions[assetId] ?? [] });
  });

  const options = await listProwlerEvidenceVersions(controlId);
  assert.deepEqual(options.map((item) => item.id), ["120001000001", "120001000003"]);
});

test("Test & Review UI는 raw 업로드 없이 Prowler receipt 전용 panel을 제공한다", () => {
  const markup = renderToStaticMarkup(React.createElement(ProwlerEvidenceImport, {
    instanceControlId: "090001000001",
    onImported: () => {},
  }));
  assert.match(markup, /Prowler 결과 가져오기/);
  assert.match(markup, /저장된 증적 버전/);
  assert.match(markup, /시험 정의 revision ID/);
  assert.match(markup, /파일을 업로드하지 않습니다/);
});
