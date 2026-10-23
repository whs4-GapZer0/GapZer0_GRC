"""Search the GapZer0 Guideline snapshot (BM25 over Korean bigrams and ASCII words).

Every hit carries the docs URL it came from, so 비서냥 can cite the guideline
page (and the control's anchor) next to anything it says.
"""
from __future__ import annotations

import json
import logging
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any

LOG = logging.getLogger("gapzero.buddy")
INDEX = Path(__file__).with_name("guideline_index.json")
# ASCII edges, so a Korean particle right after the key ("IAM-C-03은") still counts.
CONTROL_ID = re.compile(r"(?<![A-Za-z0-9])([A-Z]{3})-([CEL])-([0-9]{2})(?![A-Za-z0-9])", re.IGNORECASE)
# kramdown attribute lines ({: id="..."}) and the self-assessment form's loading/noscript lines are page markup, not guidance.
MARKUP = re.compile(r"^\s*\{:[^}]*\}\s*$|^.*(?:불러오는 중입니다|JavaScript를 허용하세요).*$", re.MULTILINE)
ASCII = re.compile(r"[a-z0-9][a-z0-9.+_-]*", re.IGNORECASE)
HANGUL = re.compile(r"[가-힣]+")
STOP = {"하는", "있는", "합니", "니다", "입니", "에서", "으로", "하고", "어떻", "해야", "방법", "알려", "줘요", "주세", "세요", "뭐야", "무엇"}
K1, B = 1.2, 0.75
# Everyday words people type → the guideline's own words.
SYNONYMS = {
    "퇴사": "퇴직", "퇴사자": "퇴직자", "입사": "입사 신규", "직원": "임직원", "패치": "보안 업데이트 패치", "업데이트": "업데이트 패치",
    "백업": "백업 복구", "로그": "로그 기록", "비번": "비밀번호", "권한": "권한 접근권한", "외주": "외부인력 공급자",
    "협력사": "공급자", "업체": "공급자", "취약점": "취약점 점검", "증거": "증적 Evidence", "증적": "증적 Evidence",
    "출입": "출입 물리적", "망분리": "네트워크 분리", "암호화": "암호화 암호키",
}


def expand(query: str) -> str:
    extra = [value for key, value in SYNONYMS.items() if key in (query or "")]
    return " ".join([query or "", *extra])


def tokens(text: str) -> list[str]:
    text = (text or "").lower()
    out = [word for word in ASCII.findall(text) if len(word) > 1]
    for run in HANGUL.findall(text):
        if len(run) == 1:
            out.append(run)
        out += [run[i:i + 2] for i in range(len(run) - 1) if run[i:i + 2] not in STOP]
    return out


@lru_cache(maxsize=1)
def index() -> dict[str, Any]:
    try:
        return json.loads(INDEX.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        LOG.warning("guideline index unavailable (%s)", type(error).__name__)
        return {"controls": {}, "pages": [], "source": {}}


def source() -> dict[str, str]:
    return dict(index().get("source") or {})


def control(key: str) -> dict[str, Any] | None:
    return (index().get("controls") or {}).get((key or "").upper())


def clean_text(text: str) -> str:
    """Passage text without page markup, blank runs collapsed."""
    return re.sub(r"\n{3,}", "\n\n", MARKUP.sub("", text or "")).strip()


def _passages_for(entry: dict[str, Any]) -> list[dict[str, Any]]:
    key, name, url = entry["id"], entry.get("name", ""), entry["url"]
    base = {"control": key, "url": url}
    out = [
        {**base, "id": f"{key}:overview", "title": f"{key} {name}", "section": "목적",
         "text": "\n".join(part for part in (entry.get("objective"), entry.get("statement")) if part)},
        {**base, "id": f"{key}:conditions", "title": f"{key} 적용 조건", "section": "적용 조건",
         "text": "\n".join([entry.get("when", ""), entry.get("scope", "")] + [law["text"] for law in entry.get("laws") or []])},
        {**base, "id": f"{key}:evidence", "title": f"{key} Evidence", "section": "Evidence", "text": "\n".join(entry.get("evidence") or [])},
        {**base, "id": f"{key}:roles", "title": f"{key} 책임과 관계자", "section": "Owner",
         "text": f"{entry.get('owner', '')}\n{entry.get('stakeholders', '')}"},
    ]
    for number, step in enumerate(entry.get("implementation") or [], start=1):
        out.append({**base, "id": f"{key}:impl{number}", "title": f"{key} 이행 {number}. {step.get('title', '')}".strip(),
                    "section": "Implementation Guide", "text": step.get("text", "")})
    for passage in out:
        passage["text"] = clean_text(passage["text"])
    return [passage for passage in out if passage["text"]]


@lru_cache(maxsize=1)
def _corpus() -> tuple[list[dict[str, Any]], list[Counter], dict[str, int], float]:
    passages: list[dict[str, Any]] = []
    for entry in (index().get("controls") or {}).values():
        passages += _passages_for(entry)
    for page in index().get("pages") or []:
        for number, section in enumerate(page.get("sections") or []):
            text = clean_text(section.get("text") or "")
            if not text:
                continue
            anchor = section.get("anchor") or ""
            passages.append({"id": f"{page['id']}#{number}", "control": None, "section": "문서",
                             "title": f"{page['title']} · {section.get('heading') or ''}".strip(" ·"),
                             "url": page["url"] + (f"#{anchor}" if anchor else ""), "text": text})
    # Titles (control names, step titles, terms) count twice.
    counts = [Counter(tokens(f"{passage['title']} {passage['title']} {passage['text']}")) for passage in passages]
    frequency: Counter = Counter()
    for count in counts:
        frequency.update(count.keys())
    average = sum(sum(count.values()) for count in counts) / max(1, len(counts))
    return passages, counts, dict(frequency), average


def search(query: str, *, control_key: str | None = None, limit: int = 5) -> list[dict[str, Any]]:
    """Top passages for ``query``; ``control_key`` keeps hits to one control (and boosts it otherwise)."""

    passages, counts, frequency, average = _corpus()
    terms = tokens(expand(query))
    mentioned = {f"{a}-{b}-{c}".upper() for a, b, c in CONTROL_ID.findall(query or "")}
    wanted = (control_key or "").upper() or None
    total = len(passages) or 1
    scored = []
    for passage, count in zip(passages, counts):
        if wanted and passage["control"] != wanted:
            continue
        length = sum(count.values()) or 1
        score = 0.0
        for term in terms:
            tf = count.get(term, 0)
            if not tf:
                continue
            idf = math.log(1 + (total - frequency.get(term, 0) + 0.5) / (frequency.get(term, 0) + 0.5))
            score += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * length / average))
        if passage["control"] and passage["control"] in mentioned:
            score += 8.0
        if score > 0 or (wanted and not terms):
            scored.append((score, passage))
    if wanted and not any(score > 0 for score, _passage in scored):
        # Nothing in this control matched the words ("다시 쉽게 설명해 줘"): its own passages, overview first.
        scored = [(0.0, passage) for passage in passages if passage["control"] == wanted]
    scored.sort(key=lambda pair: -pair[0])
    out = []
    for score, passage in scored[:limit]:
        out.append({"id": passage["id"], "control": passage["control"], "title": passage["title"][:160], "section": passage["section"],
                    "url": passage["url"], "text": passage["text"][:700], "score": round(score, 2)})
    return out


def controls_for(query: str, limit: int = 3) -> list[str]:
    """Control IDs a natural-language question is most likely about."""

    seen: list[str] = []
    for hit in search(query, limit=12):
        if hit["control"] and hit["control"] not in seen:
            seen.append(hit["control"])
        if len(seen) >= limit:
            break
    return seen
