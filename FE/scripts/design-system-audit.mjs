import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";

const rawControls = new Map([
  ["select", "NativeSelect / Select"], ["option", "NativeSelectOption"],
  ["optgroup", "NativeSelectOptGroup"], ["input", "Input / Checkbox"],
  ["textarea", "Textarea"], ["button", "Button"],
  ["table", "Table"], ["thead", "TableHeader"], ["tbody", "TableBody"],
  ["tfoot", "TableFooter"], ["tr", "TableRow"], ["th", "TableHead"],
  ["td", "TableCell"], ["caption", "TableCaption"],
]);
const palette = /\b(?:bg|text|border|ring|fill|stroke|decoration|shadow)-(?:red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|slate|gray|zinc|neutral|stone)-\d{2,3}\b/g;
const literalColor = /(?:#[\da-f]{3,8}\b|\b(?:rgb|rgba|hsl|hsla|oklch|oklab)\s*\()/gi;

export function auditSource(source, fileName = "component.tsx") {
  const file = ts.createSourceFile(fileName, source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const findings = [];
  const report = (node, rule, message) => {
    const { line, character } = file.getLineAndCharacterOfPosition(node.getStart(file));
    findings.push({ file: fileName, line: line + 1, column: character + 1, rule, message });
  };
  for (const diagnostic of file.parseDiagnostics) {
    const { line, character } = file.getLineAndCharacterOfPosition(diagnostic.start ?? 0);
    findings.push({ file: fileName, line: line + 1, column: character + 1,
      rule: "invalid-tsx", message: ts.flattenDiagnosticMessageText(diagnostic.messageText, " ") });
  }
  const visit = node => {
    if (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) {
      const name = node.tagName.getText(file);
      if (rawControls.has(name)) report(node, "raw-ui", `<${name}> → ${rawControls.get(name)}`);
    }
    // Check every class fragment, including constants and conditional/template values.
    // Narrative JSX text and comments are intentionally ignored.
    if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node) ||
        ts.isTemplateHead(node) || ts.isTemplateMiddle(node) || ts.isTemplateTail(node)) {
      for (const match of node.text.matchAll(palette)) {
        report(node, "palette-color", `${match[0]} → semantic color token`);
      }
    }
    if (ts.isJsxAttribute(node) && ["className", "style", "fill", "stroke", "color"].includes(node.name.getText(file)) && node.initializer) {
      for (const match of node.initializer.getText(file).matchAll(literalColor)) {
        report(node, "literal-color", `${match[0]} → globals.css token`);
      }
    }
    ts.forEachChild(node, visit);
  };
  visit(file);
  return findings;
}

async function tsxFiles(directory) {
  const entries = await readdir(directory, { withFileTypes: true });
  const nested = await Promise.all(entries.filter(entry => entry.name !== "ui").map(async entry => {
    const name = path.join(directory, entry.name);
    return entry.isDirectory() ? tsxFiles(name) : entry.name.endsWith(".tsx") ? [name] : [];
  }));
  return nested.flat().sort();
}

export async function auditProject(root) {
  const files = (await Promise.all([tsxFiles(path.join(root, "app")), tsxFiles(path.join(root, "components"))])).flat();
  const findings = (await Promise.all(files.map(async file => auditSource(await readFile(file, "utf8"), path.relative(root, file).replaceAll("\\", "/"))))).flat();
  return { files: files.length, findings };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
  const result = await auditProject(root);
  for (const item of result.findings) console.error(`${item.file}:${item.line}:${item.column} [${item.rule}] ${item.message}`);
  console.log(`Design system QA: ${result.files} product TSX files, ${result.findings.length} violations.`);
  if (result.findings.length) process.exitCode = 1;
}
