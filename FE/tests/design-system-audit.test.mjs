import assert from "node:assert/strict";
import test from "node:test";
import { auditSource } from "../scripts/design-system-audit.mjs";

test("reports nested native controls and exact source locations", () => {
  const findings = auditSource('<div>\n<label>Instance<select><option>All</option></select></label>\n<input /></div>');
  assert.deepEqual(findings.map(item => item.rule), ["raw-ui", "raw-ui", "raw-ui"]);
  assert.deepEqual(findings.map(item => item.line), [2, 2, 3]);
});

test("accepts shared controls and semantic layout elements", () => {
  assert.deepEqual(auditSource('<section><FormField label="Instance"><NativeSelect><NativeSelectOption value="">All</NativeSelectOption></NativeSelect></FormField><Button /><Table><TableBody><TableRow><TableCell>Text</TableCell></TableRow></TableBody></Table></section>'), []);
});

test("detects palette overrides in constants, dark states, and templates", () => {
  const findings = auditSource('const tone = "text-amber-800"; const View = () => <p className={`dark:hover:bg-teal-900 ${tone}`}>Text</p>;');
  assert.equal(findings.filter(item => item.rule === "palette-color").length, 2);
});

test("detects literal colors without rejecting SVG gradient references or geometry", () => {
  const findings = auditSource('<svg><path fill="url(#gradient)" stroke="#aabbcc" /></svg>');
  assert.equal(findings.filter(item => item.rule === "literal-color").length, 1);
  assert.deepEqual(auditSource('<div style={{width: "20px"}} className="bg-judgment-pending-background text-accent-foreground" />'), []);
});

test("ignores narrative text and comments", () => {
  assert.deepEqual(auditSource('// <button> text-red-600\nconst View = () => <p>text-red-600 #abcdef</p>;'), []);
});

test("rejects malformed JSX before claiming the component passes", () => {
  assert.ok(auditSource('<FormField><NativeSelect /></label>').some(item => item.rule === "invalid-tsx"));
});
