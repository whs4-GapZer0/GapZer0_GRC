"""Build the guideline index from a checkout of whs4-GapZer0/GapZer0_Guideline.

    python -m gapzero.buddy.guideline.sync /path/to/GapZer0_Guideline

The site is Jekyll (kramdown auto ids), so every control has an anchor such as
``/controls/identity-access-management/common/#iam-c-01``. The index keeps the
text of each field and section, the docs URL, and the commit it was built from.
Run it again when the guideline changes; the result is reviewed like code.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SITE = "https://docs.whs4-gapzer0.kro.kr"
REPO = "https://github.com/whs4-GapZer0/GapZer0_Guideline"
OUT = Path(__file__).with_name("guideline_index.json")
CONTROL = re.compile(r"^## ([A-Z]{3}-[CEL]-[0-9]{2})\s*$", re.M)
FIELD = re.compile(r"^### (.+?)\s*$", re.M)
SUB = re.compile(r"^#### (.+?)\s*$", re.M)
FRONT = re.compile(r"\A---\n(.*?)\n---\n", re.S)
LINK = re.compile(r"\[([^\]]{1,200})\]\((https?://[^)\s]{1,400})\)")
FIELD_KEYS = {
    "Control Name": "name", "Security Domain": "domain", "Control Class": "class", "Control Objective": "objective",
    "Control Statement": "statement", "적용 조건": "conditions", "Control Owner": "owner", "Stakeholders": "stakeholders",
    "매핑된 ISMS-P 항목": "isms_p", "매핑된 CSF 항목": "csf", "Implementation Guide": "implementation", "Evidence": "evidence",
    "ISMS-P Limitation": "isms_p_limitation", "CSF Coverage": "csf_coverage",
}


def kramdown_id(heading: str) -> str:
    """kramdown auto_ids: lower case, drop characters other than letters, digits, space, '-', then spaces to '-'."""
    text = unicodedata.normalize("NFC", heading).strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return re.sub(r" ", "-", text)


def plain(markdown: str) -> str:
    text = LINK.sub(lambda match: match.group(1), markdown)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"<[^>]{1,200}>", " ", text)
    text = re.sub(r"(?m)^\s*\{:[^}]*\}\s*$", "", text)  # kramdown attribute lines
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def links(markdown: str) -> list[dict[str, str]]:
    return [{"label": label.strip(), "url": url} for label, url in LINK.findall(markdown)][:12]


def bullets(markdown: str) -> list[str]:
    return [plain(line[2:]) for line in markdown.splitlines() if line.startswith("- ")]


def front_matter(text: str) -> tuple[dict[str, str], str]:
    match = FRONT.match(text)
    if not match:
        return {}, text
    meta = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip().strip('"')
    return meta, text[match.end():]


def split(pattern: re.Pattern[str], body: str) -> list[tuple[str, str]]:
    parts = pattern.split(body)
    return [(parts[i].strip(), parts[i + 1]) for i in range(1, len(parts) - 1, 2)]


def parse_control(key: str, body: str, url: str) -> dict[str, Any]:
    entry: dict[str, Any] = {"id": key, "url": f"{url}#{key.lower()}"}
    for heading, text in split(FIELD, body):
        name = FIELD_KEYS.get(heading)
        if not name:
            continue
        if name in {"isms_p", "csf", "evidence"}:
            entry[name] = bullets(text)
        elif name == "implementation":
            steps = [{"title": re.sub(r"^\d+\.\s*", "", title), "text": plain(content)} for title, content in split(SUB, text)]
            entry[name] = steps or [{"title": "", "text": plain(text)}]
        elif name == "conditions":
            subs = {title: content for title, content in split(SUB, text)}
            entry["when"] = plain(subs.get("적용 시점", ""))
            entry["scope"] = plain(subs.get("적용 대상", ""))
            entry["laws"] = [{"text": plain(item), "links": links(item)} for item in
                             [line[2:] for line in subs.get("관련 법령", "").splitlines() if line.startswith("- ")]]
        else:
            entry[name] = plain(text)
    return entry


class _Sections(HTMLParser):
    """Pages are hand-written HTML inside markdown: h2/h3, <details><summary> terms and <dt>/<dd> pairs start sections."""

    STARTS = {"h1", "h2", "h3", "h4", "summary", "dt"}
    SKIP_CLASSES = ("gz-term-number", "gz-term-toggle")

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sections: list[dict[str, str]] = []
        self.heading: list[str] | None = None
        self.depth = 0
        self.skip = 0
        self.text: list[str] = []

    def handle_starttag(self, tag, attrs):
        classes = dict(attrs).get("class") or ""
        if any(name in classes for name in self.SKIP_CLASSES):
            self.skip += 1
            return
        if self.skip:
            self.skip += 1
            return
        if tag in self.STARTS and self.heading is None:
            self._flush()
            self.heading, self.depth = [], 1
        elif self.heading is not None:
            self.depth += 1
        if tag in {"p", "li", "br", "div", "dd"}:
            self.text.append("\n")

    def handle_endtag(self, tag):
        if self.skip:
            self.skip -= 1
            return
        if self.heading is not None:
            self.depth -= 1
            if self.depth <= 0:
                title = " ".join("".join(self.heading).split())
                self.sections.append({"heading": title, "text": ""})
                self.heading = None

    def handle_data(self, data):
        if self.skip:
            return
        (self.heading if self.heading is not None else self.text).append(data)

    def _flush(self) -> None:
        text = re.sub(r"\n\s*\n+", "\n", "".join(self.text)).strip()
        text = re.sub(r"[ \t]+", " ", text)
        if self.sections:
            self.sections[-1]["text"] = (self.sections[-1]["text"] + "\n" + text).strip()
        elif text:
            self.sections.append({"heading": "", "text": text})
        self.text = []

    def result(self) -> list[dict[str, str]]:
        self._flush()
        return [section for section in self.sections if section["text"] or section["heading"]]


def html_sections(body: str) -> list[dict[str, str]]:
    parser = _Sections()
    parser.feed(body)
    parser.close()
    return parser.result()


def build(root: Path) -> dict[str, Any]:
    commit = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    controls: dict[str, Any] = {}
    pages: list[dict[str, Any]] = []
    for path in sorted((root / "_pages").rglob("*.md")):
        meta, body = front_matter(path.read_text(encoding="utf-8"))
        permalink = meta.get("permalink") or ""
        url = SITE + permalink if permalink.startswith("/") else SITE + "/"
        found = split(CONTROL, body)
        if found:
            for key, text in found:
                controls[key] = parse_control(key, text, url)
            continue
        # Every heading (markdown or HTML h2/h3, a term's <summary>, a <dt>) starts a section.
        parts = split(re.compile(r"^#{1,4} (.+?)\s*$", re.M), body)
        sections = [{"heading": plain(title), "anchor": kramdown_id(plain(title)), "text": plain(text)[:6000]}
                    for title, text in parts if plain(text)]
        if not sections and "<" in body:
            sections = [{"heading": item["heading"], "anchor": "", "text": item["text"][:6000]} for item in html_sections(body)]
        if not sections:
            sections = [{"heading": meta.get("title", path.stem), "anchor": "", "text": plain(body)[:6000]}]
        pages.append({"id": str(path.relative_to(root / "_pages")), "title": meta.get("title", path.stem), "url": url, "sections": sections})
    index = {
        "schema": "gapzero.buddy.guideline-index/v1",
        "source": {"site": SITE, "repo": REPO, "commit": commit},
        "controls": dict(sorted(controls.items())),
        "pages": pages,
    }
    index["digest"] = hashlib.sha256(json.dumps(index, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]
    return index


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    index = build(Path(argv[1]).resolve())
    OUT.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(index['controls'])} controls, {len(index['pages'])} pages from {index['source']['commit'][:7]} → {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
