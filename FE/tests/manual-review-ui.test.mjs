import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";
import test from "node:test";

const frontendRoot = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const source = async (file) => readFile(path.join(frontendRoot, file), "utf8");

test("Instance 유형 선택지는 현재 운영 유형만 노출한다", async () => {
  const [display, page] = await Promise.all([
    source("lib/instance-display.ts"),
    source("components/instance-list-page.tsx"),
  ]);

  assert.match(display, /supportedInstanceTypes = \["legal_entity", "system", "service"\]/);
  assert.match(page, /supportedInstanceTypes\.map\(key/);
  assert.doesNotMatch(page, /Object\.entries\(instanceTypeLabels\)/);
});

test("통제 목록은 Gap 등록 바로가기를 제공하지 않는다", async () => {
  const register = await source("components/instance-control-register.tsx");

  assert.doesNotMatch(register, /Gap 등록/);
  assert.doesNotMatch(register, /\/improvements\?control=/);
  assert.match(register, /상세 화면의 개선·예외 탭/);
});

test("자동 수집 통제는 수동 증적 변경을 숨기고 Evidence Version 보기를 유지한다", async () => {
  const [detail, evidence] = await Promise.all([
    source("components/control-item-detail-page.tsx"),
    source("components/evidence/control-evidence-tab.tsx"),
  ]);

  assert.match(detail, /automatedCollection=\{verificationProfile\.mode === "automatic"\}/);
  assert.match(evidence, /!automatedCollection \? <div className="flex flex-wrap gap-2">/);
  assert.match(evidence, /Evidence Version 보기/);
  assert.match(evidence, /automatedCollection \? "자동 수집된 Evidence Version과 원본 정보를 확인합니다\."/);
  assert.match(evidence, /!automatedCollection \? <Button aria-label=\{`\$\{item\.evidence_asset\.title\} 연결 해제`\}/);
});

test("증적 등록은 라이브 환경에서 mock 확인자를 선택하지 않고 미배정으로 표시한다", async () => {
  const [controlEvidence, management, shared] = await Promise.all([
    source("components/evidence/control-evidence-tab.tsx"),
    source("components/evidence/evidence-management-page.tsx"),
    source("components/evidence/evidence-shared.tsx"),
  ]);

  for (const file of [controlEvidence, management]) {
    assert.match(file, /EVIDENCE_API_MODE === "live" \? \[\] : assignableActors/);
    assert.match(file, /미배정/);
  }
  assert.doesNotMatch(shared, /SHA-256을 계산한 뒤 비공개 저장소/);
});

test("프레임워크 목록은 작은 Control key와 읽기 쉬운 제목 계층을 사용한다", async () => {
  const list = await source("components/common-control-list-page.tsx");

  assert.match(list, /font-mono text-xs tracking-wide/);
  assert.match(list, /text-sm font-medium leading-6/);
  assert.match(list, /text-teal-700/);
});
