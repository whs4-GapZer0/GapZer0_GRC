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
  assert.match(evidence, /Evidence Version 보기/);
  assert.match(evidence, /자동 수집된 Evidence Version과 원본 정보를 확인합니다\./);
  // Evidence is collected automatically everywhere now: the tab has no upload, link, review or unlink action.
  assert.doesNotMatch(evidence, /uploadEvidence|linkEvidence|unlinkEvidence|reviewEvidenceVersion|submitEvidenceRequest/);
});

test("증적 관리 화면은 자동 수집 증적만 보여 주고 수동 등록·확인 동작이 없다", async () => {
  const [management, page, shared] = await Promise.all([
    source("components/evidence/evidence-management-page.tsx"),
    source("app/evidence/page.tsx"),
    source("lib/business-permissions.ts"),
  ]);

  assert.match(management, /source_type: "connector"/);
  assert.match(page, /source_type: "connector"/);
  assert.doesNotMatch(management, /uploadEvidence|createEvidenceVersion|reviewEvidenceVersion|createEvidenceRequest|archiveEvidence/);
  assert.match(management, /판정 보기/);
  assert.match(shared, /process\.env\.NEXT_PUBLIC_EVIDENCE_API === "live"/);
  assert.match(shared, /live \? \[\] : assignableActors/);
});

test("프레임워크 목록은 작은 Control key와 읽기 쉬운 제목 계층을 사용한다", async () => {
  const list = await source("components/common-control-list-page.tsx");

  assert.match(list, /font-mono text-xs tracking-wide/);
  assert.match(list, /text-sm font-medium leading-6/);
  assert.match(list, /text-accent-foreground/);
});
