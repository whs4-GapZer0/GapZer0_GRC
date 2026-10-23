"""비서냥 용어 사전: 기술 용어와 사람이 읽는 말 사이의 중간다리.

비서냥이 읽는 기록에는 수집 원천 이름(`NetBox network baseline`), 원인 코드(`config_missing`),
설정 키(`NETBOX_API_TOKEN`), 보안 약어(KEV, CVSS)가 그대로 들어 있다. 이 모듈은 그것들을
처음 보는 사람도 바로 이해할 말로 옮긴다.

- 사전 항목은 네 군데에서 온다. ``terms.json``에 사람이 쓴 항목(시스템·보안 용어·GapZer0 상태),
  길잡이 플레이북의 원인 설명(``causes.json``), GapZer0 가이드라인의 "주요 용어" 쪽, 그리고
  설정 키 이름을 앞뒤 조각으로 풀어 만든 항목이다.
- ``find``는 글에 나온 용어를 찾는다. 에이전트는 이 결과를 모델에 함께 보내 용어를 직접 지어내지
  않게 하고, 답 아래 "용어 풀이"로 보여 준다.
- ``describe_health``는 연결이 불안정한 수집 원천 하나를 "무엇이 / 무슨 뜻 / 할 일" 한 줄로 쓴다.
  화면 문맥, 규칙 답, 모델에 보내는 관찰이 모두 같은 문장을 쓴다.

사전 문장에는 숫자와 링크를 넣지 않는다. 답 검증은 읽은 자료에 있는 숫자만 허용하기 때문이다.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA = Path(__file__).with_name("terms.json")
CAUSES = Path(__file__).resolve().parents[1] / "guide" / "playbooks" / "causes.json"
SETTING = re.compile(r"(?<![A-Za-z0-9_])[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+(?![A-Za-z0-9_])")
CONTROL_PREFIX = re.compile(r"^([A-Z]{3})_([CEL])_?(\d{2})(?:_|$)")
PLACEHOLDER = re.compile(r"\s*\(\{[a-z_]+\}\)|\{[a-z_]+\}")
KIND_ORDER = {"setting": 0, "system": 1, "security": 2, "cause": 3, "state": 4, "guide": 5}
EXTRA_CAUSE_LABELS = {
    "config_missing": ["연동 설정 없음"], "permission_denied": ["권한 부족"], "source_absent": ["원천이 관측되지 않음"],
    "source_stale": ["원천 정보가 오래됨"], "scope_incomplete": ["범위를 다 읽지 못함"], "unconnected": ["미연결"],
    "stale_collection": ["수집이 밀림"],
}
CAUSE_ORDER = ("config_missing", "permission_denied", "network_unreachable", "source_absent", "scope_incomplete", "format_error",
               "unconnected", "source_stale", "stale_collection")
SETTING_RANK = ("URL", "TOKEN", "KEY", "USERNAME", "PASSWORD", "CLIENT_ID", "CLIENT_SECRET", "TENANT_ID", "REGION", "ROLE_ARN")


# How a final digit or Latin letter is read aloud: 0 영, 1 일, 3 삼, 6 육, 7 칠, 8 팔 and L 엘, M 엠, N 엔 end in a
# consonant ("IAM-C-03은", "CVE-2017-10271을", "Control을"); the rest do not ("SNS-C-02는", "NVD를"). A final r is
# left out: words like Prowler, Docker, Scanner are read without one ("Prowler를").
_FINAL_READING = set("013678lmnLMN")


def josa(word: str, with_final: str, without_final: str) -> str:
    """Korean particle after a word: 을/를, 이/가, 은/는, 과/와, 이에요/예요. Digits and Latin letters are read aloud."""
    last = word.rstrip(" )")[-1:] if word else ""
    if "가" <= last <= "힣":
        return word + (with_final if (ord(last) - 0xAC00) % 28 else without_final)
    return word + (with_final if last in _FINAL_READING else without_final)


def _first_sentences(text: str, limit: int = 180) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    out = ""
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if out and len(out) + len(sentence) + 1 > limit:
            break
        out = f"{out} {sentence}".strip()
    return out[:limit]


def _alias_pattern(alias: str) -> re.Pattern[str]:
    if re.fullmatch(r"[\x00-\x7f]+", alias):
        return re.compile(r"(?<![A-Za-z0-9_])" + re.escape(alias) + r"(?![A-Za-z0-9_])", re.IGNORECASE)
    # Korean words take particles after them, so only the start is anchored: "포트" must not match inside "리포트".
    return re.compile(r"(?<![가-힣A-Za-z0-9])" + re.escape(alias))


@lru_cache(maxsize=1)
def _data() -> dict[str, Any]:
    raw = json.loads(DATA.read_text(encoding="utf-8"))
    entries: dict[str, dict[str, Any]] = {}
    for item in raw["terms"]:
        entries[item["id"]] = {"id": item["id"], "term": item["term"], "plain": item["plain"], "kind": item["kind"],
                               "aliases": item["aliases"], "common": bool(item.get("common"))}
    playbook = json.loads(CAUSES.read_text(encoding="utf-8"))["causes"]
    for code, cause in raw["causes"].items():
        label = playbook.get(code, {}).get("label") or (EXTRA_CAUSE_LABELS.get(code) or [code])[0]
        explain = PLACEHOLDER.sub("", playbook.get(code, {}).get("explain") or "").strip()
        plain = explain or f"{cause['short']}."
        aliases = [label] + [alias for alias in EXTRA_CAUSE_LABELS.get(code, []) if alias != label]
        entries[f"cause:{code}"] = {"id": f"cause:{code}", "term": label, "plain": _first_sentences(plain, 200), "kind": "cause",
                                    "aliases": aliases, "common": False}
    try:
        from ..guideline import search as guideline

        pages = guideline.index()["pages"]
    except Exception:  # noqa: BLE001 - the guideline index is optional for the glossary
        pages = []
    seen = {alias.casefold() for entry in entries.values() for alias in entry["aliases"]}
    for page in pages:
        if not page["url"].rstrip("/").endswith("/terms"):
            continue
        for number, section in enumerate(page.get("sections") or [], start=1):
            heading, text = (section.get("heading") or "").strip(), (section.get("text") or "").strip()
            if not heading or not text:
                continue
            definition = _first_sentences(text.split("이렇게 활용하세요")[0], 180)
            parts = [part.strip() for part in re.split(r"\s·\s|[()]", heading) if part.strip()]
            aliases = [alias for alias in dict.fromkeys([heading] + parts) if len(alias) >= 2 and alias.casefold() not in seen]
            if not aliases or not definition:
                continue
            seen.update(alias.casefold() for alias in aliases)
            entries[f"guide:{number}"] = {"id": f"guide:{number}", "term": heading, "plain": definition, "kind": "guide",
                                          "aliases": aliases, "common": False, "url": page["url"],
                                          "source": "GapZer0 가이드라인 · 주요 용어"}
    patterns = [(entry["id"], _alias_pattern(alias)) for entry in entries.values() for alias in sorted(entry["aliases"], key=len, reverse=True)]
    return {"entries": entries, "patterns": patterns, "causes": raw["causes"], "sources": raw["sources"],
            "prefixes": sorted(raw["settings"]["prefixes"], key=lambda pair: -len(pair[0])),
            "suffixes": sorted(raw["settings"]["suffixes"], key=lambda triple: -len(triple[0]))}


# -- settings ----------------------------------------------------------------------------------------------
def _setting_parts(key: str) -> tuple[str, str, str]:
    data = _data()
    control = CONTROL_PREFIX.match(key)
    system = ""
    rest = key
    if control:
        system = f"{control.group(1)}-{control.group(2)}-{control.group(3)}"
        rest = key[control.end():]
    else:
        for prefix, label in data["prefixes"]:
            if key == prefix or key.startswith(prefix + "_"):
                system, rest = label, key[len(prefix) + 1:]
                break
    for suffix, name, what in data["suffixes"]:
        if rest == suffix or rest.endswith("_" + suffix) or key.endswith("_" + suffix):
            return system, name, what
    return system, "설정 값", "커넥터나 GapZer0 설정에 넣는 값이에요"


def setting_label(key: str) -> str:
    """``NETBOX_API_TOKEN`` → ``NetBox 접속 토큰``."""
    system, name, _what = _setting_parts(key)
    return f"{system} {name}".strip()


def setting_entry(key: str) -> dict[str, Any]:
    system, name, what = _setting_parts(key)
    label = f"{system} {name}".strip()
    return {"id": f"set:{key}", "term": key, "plain": f"{label}: {what}. 커넥터 설정(비밀 저장소)에 넣는 값이에요.", "kind": "setting",
            "label": label}


def ranked_settings(keys: list[str]) -> list[str]:
    """Setting keys in the order a person fills them in: address, then the secret, then the rest."""
    def rank(key: str) -> int:
        if key.endswith("_CONNECTOR_SECRET_ID"):
            return 99  # where the secrets live is set once per deployment, not per connection
        return next((index for index, part in enumerate(SETTING_RANK) if key.endswith(part)), len(SETTING_RANK))
    return sorted(dict.fromkeys(keys), key=rank)


def settings_phrase(keys: list[str], limit: int = 3) -> str:
    """A few setting keys as people say them, most important first: ``NetBox 접속 주소·접속 토큰``."""
    chosen = ranked_settings(keys)[:limit]
    labels: list[str] = []
    previous = None
    for key in chosen:
        system, name, _ = _setting_parts(key)
        labels.append(name if system and system == previous else f"{system} {name}".strip())
        previous = system or previous
    return "·".join(labels) + (" 등" if len(set(keys)) > len(chosen) else "")


# -- lookups -----------------------------------------------------------------------------------------------
def get(term_id: str) -> dict[str, Any] | None:
    if term_id.startswith("set:") and SETTING.fullmatch(term_id[4:]):
        return setting_entry(term_id[4:])
    entry = _data()["entries"].get(term_id)
    return dict(entry) if entry else None


def public(entry: dict[str, Any]) -> dict[str, Any]:
    """What the screen and the model see of one entry."""
    out = {"id": entry["id"], "term": entry["term"], "plain": entry["plain"]}
    if entry.get("url"):
        out["url"] = entry["url"]
    return out


def find(*texts: Any, limit: int = 12, include_common: bool = False) -> list[dict[str, Any]]:
    """Terms that appear in the texts, most technical first (setting keys, systems, security terms, causes, states)."""
    text = "\n".join(_flatten(texts))
    if not text.strip():
        return []
    data = _data()
    found: dict[str, tuple[int, int]] = {}
    for term_id, pattern in data["patterns"]:
        if term_id in found:
            continue
        entry = data["entries"][term_id]
        if entry["common"] and not include_common:
            continue
        match = pattern.search(text)
        if match:
            found[term_id] = (KIND_ORDER[entry["kind"]], match.start())
    out = [get(term_id) for term_id, _ in sorted(found.items(), key=lambda pair: pair[1])]
    settings = [setting_entry(key) for key in dict.fromkeys(SETTING.findall(text))]
    return (settings + [entry for entry in out if entry])[:limit]


def _flatten(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [part for item in value.values() for part in _flatten(item)]
    if isinstance(value, (list, tuple)):
        return [part for item in value for part in _flatten(item)]
    return []


# -- sources and causes ------------------------------------------------------------------------------------
def source_label(name: str) -> str:
    """``NetBox network baseline`` → ``네트워크 자산 대장의 승인 기준선(NetBox)``; unknown names stay as they are."""
    return _data()["sources"].get(name, name)


def cause_short(code: str) -> str:
    return _data()["causes"].get(code, {}).get("short") or "상태를 확인해야 해요"


def cause_todo(code: str) -> str:
    return _data()["causes"].get(code, {}).get("todo") or "상세 화면에서 원인을 확인해요"


def main_cause(codes: list[str]) -> str:
    """The cause to act on first: missing settings before permissions before network before staleness."""
    ranked = [code for code in CAUSE_ORDER if code in codes]
    return ranked[0] if ranked else (codes[0] if codes else "unknown")


def describe_health(item: dict[str, Any]) -> dict[str, Any]:
    """One unstable collection source in plain words: what is wrong, what it means, what to do."""
    codes = [problem["cause"] for problem in item.get("problems") or []]
    main = main_cause(codes)
    label = source_label(item["source"])
    keys = list(item.get("setup_keys") or [])
    if main == "config_missing" and keys:
        todo = f"{josa(settings_phrase(keys), '을', '를')} 연동 설정 화면에서 채워야 해요"
    else:
        todo = cause_todo(main) if main != "unknown" else "상세 화면에서 원인을 확인해요"
    others = [cause_short(code) for code in codes if code != main][:1]
    controls = item.get("controls") or []
    meaning = (f"그래서 {', '.join(controls[:3])} 통제를 새 정보로 확인하지 못하고 있어요" if controls
               else "그래서 이 원천을 쓰는 통제를 새 정보로 확인하지 못하고 있어요")
    text = f"{label}: {cause_short(main)}. {todo}"
    return {"source": item["source"], "label": label, "cause": main, "what": cause_short(main), "meaning": meaning, "todo": todo,
            "others": others, "settings": [setting_label(key) for key in ranked_settings(keys)[:4]],
            "keys": ranked_settings(keys)[:3] if main == "config_missing" else [], "text": text[:200]}


def short_name(label: str) -> str:
    """``AWS 서버 방화벽 규칙(보안 그룹)`` → ``AWS 서버 방화벽 규칙``."""
    return label.split("(")[0].strip() or label


def group_described(items: list[dict[str, Any]], limit: int = 4) -> list[dict[str, Any]]:
    """Described sources grouped by what is wrong, so one fix is said once.

    Accepts ``describe_health`` results or the agent tool's view (``plain_name``/``setup_keys``). Missing settings stay
    one group per source, because each needs its own settings; the exact names go in parentheses after the plain words."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        label = item.get("label") or item.get("plain_name") or ""
        key = f"config:{label}" if item.get("cause") == "config_missing" else str(item.get("cause") or item.get("what"))
        groups.setdefault(key, []).append({**item, "label": label})
    out = []
    for members in list(groups.values())[:limit]:
        first = members[0]
        names = ", ".join(member["label"] for member in members[:3]) + (f" 외 {len(members) - 3}곳" if len(members) > 3 else "")
        who = ", ".join(short_name(member["label"]) for member in members[:3]) + (f" 외 {len(members) - 3}곳" if len(members) > 3 else "")
        keys = list(first.get("keys") or first.get("setup_keys") or []) if first.get("cause") == "config_missing" else []
        out.append({"names": names, "who": who, "what": first["what"], "todo": first["todo"], "keys": keys[:3], "count": len(members),
                    "text": f"{names}: {first['what']}. {first['todo']}"[:200],
                    "step": f"{who}: {first['todo']}" + (f" ({', '.join(keys[:3])})" if keys else "")})
    return out


def group_health(items: list[dict[str, Any]], limit: int = 4) -> list[dict[str, Any]]:
    """``group_described`` for raw connection-health items."""
    return group_described([describe_health(item) for item in items], limit)
