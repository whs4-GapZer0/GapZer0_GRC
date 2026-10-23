"""Public-identifier lookups beyond CVE: GHSA (OSV), CWE (MITRE), Prowler check (Prowler Hub).

The same harness as CVE research (research.py):

* Outbound guard: only a templated URL with a strictly matched public identifier
  leaves, to one allowlisted host per kind, with no redirects, a size cap and a
  wall-clock deadline. What was sent is returned to the screen and logged
  (host and identifier only).
* Inbound guard: fixed fields only; text goes through ``guards.inbound_text``
  (instructions and markup removed); links only to allowlisted documentation hosts,
  upgraded to https.
* Cache per identifier, a daily per-person limit shared with CVE lookups, a
  cooldown after a host refuses or times out, and memory of unknown identifiers.
* Each source can be switched off (``GAPZERO_BUDDY_REFERENCE_SOURCES``).
"""
from __future__ import annotations

import json
import logging
import re
import socket
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from . import guards
from .connection import connect
from .guide.playbook_schema import ALLOWED_LINK_HOSTS
from .research import MAX_RESPONSE_BYTES, CveResearcher, ResearchSettings, _NoRedirect

LOG = logging.getLogger("gapzero.buddy")

KINDS: dict[str, dict[str, Any]] = {
    "ghsa": {"host": "api.osv.dev", "url": "https://api.osv.dev/v1/vulns/{id}", "source": "osv", "label": "OSV",
             "pattern": re.compile(r"^GHSA(-[23456789cfghjmpqrvwx]{4}){3}$", re.ASCII)},
    "cwe": {"host": "cwe-api.mitre.org", "url": "https://cwe-api.mitre.org/api/v1/cwe/weakness/{id}", "source": "mitre", "label": "MITRE CWE",
            "pattern": re.compile(r"^[0-9]{1,5}$", re.ASCII)},
    "prowler": {"host": "hub.prowler.com", "url": "https://hub.prowler.com/api/check/{id}", "source": "prowler_hub", "label": "Prowler Hub",
                "pattern": re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+){1,20}$", re.ASCII), "max": 120},
}
VALUE = re.compile(r"^(cve|ghsa|cwe|prowler):(.{1,140})$")
NOT_FOUND_TTL = 6 * 3600
FAILURE_COOLDOWN = 600
REFUSED_COOLDOWN = 1800
_misses: dict[str, float] = {}
_cooldown: dict[str, float] = {}
_lock = Lock()


def reset_memory() -> None:
    with _lock:
        _misses.clear()
        _cooldown.clear()


def parse_value(value: str) -> tuple[str, str]:
    """('ghsa', 'GHSA-…') from 'ghsa:GHSA-…'; anything else is blocked before any lookup."""

    match = VALUE.match((value or "").strip())
    if not match:
        raise guards.OutboundBlocked(["not_public_identifier"])
    kind, identifier = match.group(1), match.group(2).strip()
    if kind == "cve":
        identifier = identifier.upper()
        if not guards.CVE_EXACT.match(identifier):
            raise guards.OutboundBlocked(["not_public_identifier"])
        return kind, identifier
    spec = KINDS[kind]
    if kind == "cwe":
        identifier = identifier.upper().removeprefix("CWE-")
    if kind == "ghsa":
        identifier = "GHSA" + identifier[4:].lower() if identifier.upper().startswith("GHSA") else identifier
    if not spec["pattern"].match(identifier) or len(identifier) > spec.get("max", 140):
        raise guards.OutboundBlocked(["not_public_identifier"])
    return kind, identifier


def template(kind: str, identifier: str) -> str:
    spec = KINDS[kind]
    if not spec["pattern"].match(identifier):
        raise guards.OutboundBlocked(["template_mismatch"])
    return spec["url"].format(id=identifier)


def doc_link(url: Any) -> str | None:
    """Allowlisted documentation hosts only, https only, no credentials."""

    if not isinstance(url, str) or len(url) > 500:
        return None
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if parts.scheme not in {"http", "https"} or parts.username or parts.password or not host:
        return None
    if not any(host == allowed or host.endswith("." + allowed) for allowed in ALLOWED_LINK_HOSTS):
        return None
    if any(char in url for char in "\"'<>\\ \n"):
        return None
    return "https://" + url.strip().split("://", 1)[1]


def _code(value: Any, limit: int, *, single_line: bool = False) -> str:
    """A command or IaC sample from a public source: shown as plain text, dropped if it
    carries markup or instruction-like prose rather than code."""

    if not isinstance(value, str):
        return ""
    code = value.strip().strip("`").strip()
    if not code or len(code) > limit or (single_line and "\n" in code):
        return ""
    if re.search(r"<\s*/?\s*(script|style|iframe|img|a)\b", code, re.IGNORECASE) or guards.instruction_like(code):
        return ""
    return code


_MD_LINK = re.compile(r"\[([^\]]{1,200})\]\([^)]{1,500}\)")
_MD_MARKS = re.compile(r"(\*\*|__|`+)")
_MD_HEADING = re.compile(r"(?m)^\s{0,3}#{1,6}\s+[^\n]*$")
_STEP_NUMBER = re.compile(r"(?:^|\s)(\d{1,2})\.\s+(?=\S)")


def _plain(value: Any) -> str:
    """Markdown from a public source as plain text (headings dropped, links reduced to their text)."""

    if not isinstance(value, str):
        return ""
    text = _MD_HEADING.sub(" ", value)
    text = _MD_LINK.sub(lambda match: match.group(1), text)
    return _MD_MARKS.sub("", text)


def _text(value: Any, limit: int) -> tuple[str, list[str]]:
    text, redacted = guards.inbound_text(_plain(value), limit)
    return text, (["instruction"] if redacted else [])


def _steps(value: Any, limit: int = 8) -> tuple[list[str], list[str]]:
    """Numbered console steps ("1. … 2. …", on one line or many) as a list."""

    raw = _plain(value)
    if not raw.strip():
        return [], []
    parts = [part for part in re.split(r"\n+", raw) if part.strip()]
    if len(parts) <= 1:
        parts = [part for part in _STEP_NUMBER.split(" " + raw) if part and not part.isdigit()]
    steps, categories = [], []
    for part in parts:
        text, more = _text(re.sub(r"^\s*(?:\d{1,2}\.|[-*])\s*", "", part), 300)
        categories += more
        if text:
            steps.append(text)
        if len(steps) >= limit:
            break
    return steps, categories


class ReferenceClient:
    def fetch(self, kind: str, identifier: str, *, timeout: float) -> bytes:
        url = template(kind, identifier)
        if guards.host_of(url) != KINDS[kind]["host"]:
            raise guards.OutboundBlocked(["template_mismatch"])
        deadline = time.monotonic() + timeout
        opener = build_opener(_NoRedirect())
        request = Request(url, headers={"User-Agent": "GapZer0-GRC-buddy/1.0", "Accept": "application/json"}, method="GET")
        with opener.open(request, timeout=timeout) as response:
            chunks, size = [], 0
            while True:
                if time.monotonic() > deadline:
                    raise TimeoutError("reference response exceeded the deadline")
                chunk = response.read1(65536)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_RESPONSE_BYTES:
                    raise ValueError("reference response is too large")
                chunks.append(chunk)
        return b"".join(chunks)


def parse(kind: str, identifier: str, raw: bytes | dict) -> tuple[dict[str, Any] | None, list[str]]:
    """Inbound guard: fixed fields per kind. Returns (payload or None if absent, categories)."""

    data = raw if isinstance(raw, dict) else json.loads(raw.decode("utf-8"))
    categories: list[str] = []
    if kind == "prowler":
        if not isinstance(data, dict) or data.get("id") != identifier:
            return None, (["identifier_mismatch"] if isinstance(data, dict) and data.get("id") else [])
        remediation = data.get("remediation") if isinstance(data.get("remediation"), dict) else {}

        def part(name: str) -> str:
            block = remediation.get(name)
            return block.get("description", "") if isinstance(block, dict) and isinstance(block.get("description"), str) else ""

        title, c1 = _text(data.get("title"), 200)
        risk, c2 = _text(data.get("risk"), 600)
        steps, c3 = _steps(part("other"))
        recommendation, c4 = _text(part("wui"), 800)
        cli = _code(part("cli"), 300, single_line=True)
        iac = _code(part("terraform") or part("nativeiac"), 1500)
        categories += c1 + c2 + c3 + c4
        links = [link for link in (doc_link(url) for url in (data.get("additional_urls") or [])[:6]) if link][:4]
        compliances = [item.get("name") for item in (data.get("compliances") or []) if isinstance(item, dict)
                       and isinstance(item.get("id"), str) and "isms" in item["id"].lower()]
        payload = {
            "title": title, "summary": risk, "severity": data.get("severity") if data.get("severity") in {"critical", "high", "medium", "low", "informational"} else None,
            "steps": steps, "recommendation": recommendation, "cli": cli, "iac": iac.strip(), "links": links,
            "isms_p_mapped": bool(compliances), "page": f"https://hub.prowler.com/check/{identifier}",
            "attribution": "Prowler Hub · Apache-2.0", "language": "en",
        }
        return payload, sorted(set(categories))
    if kind == "cwe":
        weaknesses = data.get("Weaknesses") if isinstance(data, dict) else None
        if not isinstance(weaknesses, list) or not weaknesses or not isinstance(weaknesses[0], dict):
            return None, []
        weakness = weaknesses[0]
        if str(weakness.get("ID")) != identifier:
            return None, ["identifier_mismatch"]
        name, c1 = _text(weakness.get("Name"), 200)
        description, c2 = _text(weakness.get("Description"), 600)
        categories += c1 + c2
        steps = []
        for mitigation in (weakness.get("PotentialMitigations") or [])[:4]:
            if not isinstance(mitigation, dict):
                continue
            text, more = _text(" ".join(str(mitigation.get("Description") or "").split()), 300)
            categories += more
            phase = ", ".join(mitigation.get("Phase") or []) if isinstance(mitigation.get("Phase"), list) else ""
            if text:
                steps.append(f"[{phase}] {text}" if phase else text)
        payload = {"title": f"CWE-{identifier} {name}".strip(), "summary": description, "severity": None, "steps": steps,
                   "recommendation": "", "cli": "", "iac": "", "links": [f"https://cwe.mitre.org/data/definitions/{identifier}.html"],
                   "isms_p_mapped": False, "page": f"https://cwe.mitre.org/data/definitions/{identifier}.html",
                   "attribution": "MITRE CWE", "language": "en"}
        return payload, sorted(set(categories))
    # ghsa via OSV
    if not isinstance(data, dict) or data.get("id") != identifier:
        return None, (["identifier_mismatch"] if isinstance(data, dict) and data.get("id") else [])
    summary, c1 = _text(data.get("summary"), 300)
    details, c2 = _text(data.get("details"), 600)
    categories += c1 + c2
    packages: dict[tuple[str, str], set[str]] = {}
    for affected in (data.get("affected") or [])[:12]:
        if not isinstance(affected, dict):
            continue
        package = affected.get("package") if isinstance(affected.get("package"), dict) else {}
        name = str(package.get("name") or "")[:120]
        ecosystem = str(package.get("ecosystem") or "")[:40]
        fixed = {str(event.get("fixed"))[:40] for rng in (affected.get("ranges") or [])[:4] if isinstance(rng, dict)
                 for event in (rng.get("events") or [])[:8] if isinstance(event, dict) and event.get("fixed")}
        if name and fixed and re.fullmatch(r"[\w@./:+-]{1,120}", name) and re.fullmatch(r"[\w .+-]{1,40}", ecosystem or "-"):
            packages.setdefault((ecosystem, name), set()).update(version for version in fixed if re.fullmatch(r"[\w.+:~-]{1,40}", version))
    steps = []
    for (ecosystem, name), versions in list(packages.items())[:4]:
        if not versions:
            continue
        ordered = sorted(versions, key=lambda value: [int(piece) if piece.isdigit() else 0 for piece in re.split(r"[.+~-]", value)])
        prefix = f"{ecosystem} 패키지 " if ecosystem else "패키지 "
        if len(ordered) == 1:
            steps.append(f"{prefix}{name}을(를) {ordered[0]} 이상으로 올려요.")
        else:
            steps.append(f"{prefix}{name}을(를) 쓰는 버전 계열의 고정 버전({', '.join(ordered[:4])}) 이상으로 올려요.")
    aliases = [alias for alias in (data.get("aliases") or []) if isinstance(alias, str) and guards.CVE_EXACT.match(alias)][:3]
    severity = ((data.get("database_specific") or {}).get("severity") or "").lower() if isinstance(data.get("database_specific"), dict) else ""
    links = [link for link in (doc_link(ref.get("url")) for ref in (data.get("references") or [])[:12] if isinstance(ref, dict)) if link][:4]
    payload = {"title": f"{identifier} {summary}".strip(), "summary": details or summary,
               "severity": severity if severity in {"critical", "high", "moderate", "medium", "low"} else None,
               "steps": steps, "recommendation": "", "cli": "", "iac": "", "links": links, "aliases": aliases,
               "isms_p_mapped": False, "page": f"https://osv.dev/vulnerability/{identifier}", "attribution": "OSV.dev",
               "language": "mixed"}
    return payload, sorted(set(categories))


@dataclass
class ReferenceResearcher:
    connection_factory: Callable | None = None
    client: ReferenceClient = field(default_factory=ReferenceClient)
    cve: CveResearcher | None = None
    fixture_dir: str = ""

    def __post_init__(self) -> None:
        self.connection_factory = self.connection_factory or connect
        self.cve = self.cve or CveResearcher(self.connection_factory)

    # -- persistence --------------------------------------------------------------
    def _cached(self, kind: str, identifier: str) -> dict[str, Any] | None:
        with self.connection_factory() as connection:
            row = connection.execute("SELECT source, payload, fetched_at FROM buddy.reference_cache WHERE kind=%s AND identifier=%s",
                                     (kind, identifier)).fetchone()
        if not row:
            return None
        source, payload, fetched_at = (row["source"], row["payload"], row["fetched_at"]) if isinstance(row, dict) else row
        return {"source": source, "payload": payload, "fetched_at": fetched_at}

    def _store(self, kind: str, identifier: str, source: str, payload: dict[str, Any]) -> None:
        with self.connection_factory() as connection:
            connection.execute("""INSERT INTO buddy.reference_cache (kind, identifier, source, payload, fetched_at)
                VALUES (%s, %s, %s, %s::jsonb, now())
                ON CONFLICT (kind, identifier) DO UPDATE SET source = EXCLUDED.source, payload = EXCLUDED.payload, fetched_at = now()""",
                               (kind, identifier, source, json.dumps(payload, ensure_ascii=False)))

    def record(self, actor_id: str | None, direction: str, decision: str, categories: list[str], host: str, identifier: str) -> None:
        try:
            with self.connection_factory() as connection:
                connection.execute("""INSERT INTO buddy.guard_events (actor_id, direction, decision, categories, target_host, identifier)
                    VALUES (%s, %s, %s, %s, %s, %s)""", (actor_id, direction, decision, sorted(set(categories)), host, identifier[:140]))
        except Exception as error:  # noqa: BLE001 - the log must not break the answer
            LOG.warning("buddy guard event not recorded (%s)", type(error).__name__)

    def _used_today(self, actor_id: str | None) -> int:
        return self.cve._used_today(actor_id)

    def _fixture(self, kind: str, identifier: str, settings: ResearchSettings) -> dict[str, Any] | None:
        directory = self.fixture_dir or (str(Path(settings.fixture_dir).parent / "references") if settings.fixture_dir else "")
        if not directory:
            return None
        path = Path(directory) / f"{kind}_{identifier}.json"
        if not path.is_file():
            return None
        try:
            payload, _ = parse(kind, identifier, path.read_bytes())
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            return None
        return payload

    # -- public ---------------------------------------------------------------------
    def lookup(self, actor_id: str | None, value: str, settings: ResearchSettings, enabled_sources: set[str]) -> dict[str, Any]:
        try:
            kind, identifier = parse_value(value)
        except guards.OutboundBlocked as blocked:
            return {"status": "blocked", "kind": None, "id": None, "message": "공개 식별자(CVE, GHSA, CWE, Prowler 점검 ID)만 찾아볼 수 있어요.",
                    "stripped": blocked.categories}
        if kind == "cve":
            result = self.cve.research(actor_id, identifier, settings)
            return {"kind": "cve", "id": identifier, **{k: v for k, v in result.items() if k != "cve_id"}}
        spec = KINDS[kind]
        key = f"{kind}:{identifier}"
        base = {"kind": kind, "id": identifier, "source_label": spec["label"]}
        cached = self._cached(kind, identifier)
        if cached and (datetime.now(timezone.utc) - cached["fetched_at"]).days < 7:
            return {**base, "status": "cached", "source": cached["source"], "fetched_at": cached["fetched_at"].isoformat(),
                    "outbound": None, **cached["payload"]}
        if not settings.web_enabled or spec["source"] not in enabled_sources:
            fixture = self._fixture(kind, identifier, settings)
            if fixture is not None:
                return {**base, "status": "fixture", "source": "fixture", "fetched_at": datetime.now(timezone.utc).isoformat(), "outbound": None, **fixture}
            if cached:
                return {**base, "status": "cached", "source": cached["source"], "fetched_at": cached["fetched_at"].isoformat(), "outbound": None, **cached["payload"]}
            return {**base, "status": "disabled", "message": f"{spec['label']} 조회가 꺼져 있어요. 관리자가 켜면 찾아볼게요.", "outbound": None}
        with _lock:
            missed = _misses.get(key, 0.0) > time.monotonic()
            cooling = _cooldown.get(spec["host"], 0.0) > time.monotonic()
        if missed:
            return {**base, "status": "not_found", "message": "조금 전에 찾아봤는데 공개 정보가 없었어요.", "outbound": None}
        if cooling:
            return self._offline(base, kind, identifier, settings, cached, None, f"{spec['label']}가 잠시 응답하지 않아 조금 뒤에 다시 찾아볼게요.")
        if self._used_today(actor_id) >= (settings.daily_limit * 3 if actor_id is None else settings.daily_limit):
            return {**base, "status": "rate_limited", "message": "오늘 외부 조회 한도를 다 썼어요. 내일 다시 찾아볼게요.", "outbound": None}
        outbound = {"host": spec["host"], "sent": urlsplit(template(kind, identifier)).path}
        self.record(actor_id, "outbound", "allowed", [], spec["host"], key)
        try:
            raw = self.client.fetch(kind, identifier, timeout=settings.timeout)
        except HTTPError as error:
            error.close()
            if error.code == 404:
                with _lock:
                    if len(_misses) > 500:
                        _misses.clear()
                    _misses[key] = time.monotonic() + NOT_FOUND_TTL
                return {**base, "status": "not_found", "message": f"{spec['label']}에 이 식별자 정보가 없어요.", "outbound": outbound}
            self._cool(spec["host"], REFUSED_COOLDOWN if error.code in {403, 429, 503} else FAILURE_COOLDOWN)
            return self._offline(base, kind, identifier, settings, cached, outbound, f"{spec['label']}에 연결하지 못했어요. 잠시 뒤 다시 찾아볼게요.")
        except (URLError, TimeoutError, socket.timeout, OSError, ValueError, guards.OutboundBlocked) as error:
            LOG.warning("buddy reference lookup failed (%s)", type(error).__name__)
            self._cool(spec["host"], FAILURE_COOLDOWN)
            return self._offline(base, kind, identifier, settings, cached, outbound, f"{spec['label']}에 연결하지 못했어요. 잠시 뒤 다시 찾아볼게요.")
        try:
            payload, inbound = parse(kind, identifier, raw)
        except (ValueError, TypeError, AttributeError, KeyError, IndexError):
            self.record(actor_id, "inbound", "blocked", ["malformed"], spec["host"], key)
            self._cool(spec["host"], FAILURE_COOLDOWN)
            return self._offline(base, kind, identifier, settings, cached, outbound, "응답 형식을 확인하지 못해 쓰지 않았어요.")
        if inbound:
            self.record(actor_id, "inbound", "stripped" if payload else "blocked", inbound, spec["host"], key)
        if payload is None:
            return {**base, "status": "not_found", "message": f"{spec['label']}에 이 식별자 정보가 없어요.", "outbound": outbound}
        self._store(kind, identifier, spec["source"], payload)
        return {**base, "status": "fresh", "source": spec["source"], "fetched_at": datetime.now(timezone.utc).isoformat(),
                "outbound": outbound, "inbound_redactions": inbound, **payload}

    def _cool(self, host: str, seconds: int) -> None:
        with _lock:
            _cooldown[host] = max(_cooldown.get(host, 0.0), time.monotonic() + seconds)

    def _offline(self, base, kind, identifier, settings, cached, outbound, message) -> dict[str, Any]:
        fixture = self._fixture(kind, identifier, settings)
        if fixture is not None:
            return {**base, "status": "fixture", "source": "fixture", "fetched_at": datetime.now(timezone.utc).isoformat(), "outbound": outbound, **fixture}
        if cached:
            return {**base, "status": "cached", "source": cached["source"], "fetched_at": cached["fetched_at"].isoformat(), "outbound": outbound, **cached["payload"]}
        return {**base, "status": "unavailable", "message": message, "outbound": outbound}


def enabled_sources(config, environ=None) -> set[str]:
    import os

    environment = os.environ if environ is None else environ
    raw = config.get("BUDDY_REFERENCE_SOURCES", environment.get("GAPZERO_BUDDY_REFERENCE_SOURCES", "osv,mitre,prowler_hub"))
    return {part.strip() for part in str(raw).split(",") if part.strip() in {"osv", "mitre", "prowler_hub"}}
