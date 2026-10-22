"""Patch researcher: public CVE facts and remediation steps with sources.

Only a bare CVE identifier leaves the company (outbound guard). Only fixed
fields from an allowlisted source are kept (inbound guard), and steps are
built from those fields by rules, not by a model reading web text.
"""
from __future__ import annotations

import json
import logging
import os
import socket
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock
from typing import Any, Callable, Iterable
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .connection import connect
from . import guards

LOG = logging.getLogger("gapzero.buddy")
KST = timezone(timedelta(hours=9))
CACHE_TTL = timedelta(days=7)
MAX_RESPONSE_BYTES = 3_000_000


@dataclass(frozen=True)
class ResearchSettings:
    web_enabled: bool = False
    daily_limit: int = 40
    timeout: float = 8.0
    api_key: str = ""
    fixture_dir: str = ""

    @classmethod
    def load(cls, config, environ=None) -> "ResearchSettings":
        environment = os.environ if environ is None else environ

        def value(name, default=None):
            return config.get("BUDDY_" + name, environment.get("GAPZERO_BUDDY_" + name, default))

        try:
            limit = int(value("RESEARCH_DAILY_LIMIT", 40))
        except (TypeError, ValueError):
            limit = 40
        return cls(
            web_enabled=str(value("WEB_RESEARCH", "false")).lower() == "true",
            daily_limit=max(1, min(limit, 500)),
            api_key=str(value("NVD_API_KEY", "") or "").strip(),
            fixture_dir=str(value("NVD_FIXTURE_DIR", "") or ""),
        )


# Per-process memory of lookups that should not be repeated soon: CVEs NVD does not know,
# and a cooldown after NVD refuses or times out. Prefetch consults it too.
NOT_FOUND_TTL = 6 * 3600
FAILURE_COOLDOWN = 600
REFUSED_COOLDOWN = 1800
_misses: dict[str, float] = {}
_cooldown_until = [0.0]
_state_lock = Lock()


def recently_missed(cve_id: str) -> bool:
    with _state_lock:
        return _misses.get(cve_id, 0.0) > time.monotonic()


def cooling_down() -> bool:
    with _state_lock:
        return _cooldown_until[0] > time.monotonic()


def reset_memory() -> None:
    """Forget misses and cooldowns (tests, and the local demo's --reset)."""
    with _state_lock:
        _misses.clear()
        _cooldown_until[0] = 0.0


def _remember_miss(cve_id: str) -> None:
    with _state_lock:
        if len(_misses) > 500:
            _misses.clear()
        _misses[cve_id] = time.monotonic() + NOT_FOUND_TTL


def _cool_down(seconds: int) -> None:
    with _state_lock:
        _cooldown_until[0] = max(_cooldown_until[0], time.monotonic() + seconds)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


class NvdClient:
    """Fetch one templated URL from the allowlisted host with a wall-clock deadline."""

    def fetch(self, url: str, *, timeout: float, api_key: str = "") -> bytes:
        if not guards.NVD_URL_EXACT.fullmatch(url) or guards.host_of(url) != guards.NVD_HOST:
            raise guards.OutboundBlocked(["template_mismatch"])
        headers = {"User-Agent": "GapZer0-GRC-buddy/1.0", "Accept": "application/json"}
        if api_key and "\n" not in api_key:
            headers["apiKey"] = api_key
        deadline = time.monotonic() + timeout
        opener = build_opener(_NoRedirect())
        with opener.open(Request(url, headers=headers, method="GET"), timeout=timeout) as response:
            chunks, size = [], 0
            while True:
                if time.monotonic() > deadline:
                    raise TimeoutError("NVD response exceeded the deadline")
                # read1 returns as soon as some bytes arrive, so the deadline is checked between them.
                chunk = response.read1(65536)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_RESPONSE_BYTES:
                    raise ValueError("NVD response is too large")
                chunks.append(chunk)
        return b"".join(chunks)


def _product_label(vendor: str, product: str) -> str:
    def words(value: str) -> str:
        return " ".join(part[:1].upper() + part[1:] for part in value.replace("\\", "").split("_") if part)
    return f"{words(vendor)} {words(product)}".strip()


def _affected(configurations: object, context: str = "") -> list[dict[str, Any]]:
    groups: dict[str, dict[str, Any]] = {}
    if not isinstance(configurations, list):
        return []
    for configuration in configurations[:40]:
        for node in (configuration or {}).get("nodes", [])[:40] if isinstance(configuration, dict) else []:
            for match in node.get("cpeMatch", [])[:80] if isinstance(node, dict) else []:
                if not isinstance(match, dict) or not match.get("vulnerable"):
                    continue
                parts = str(match.get("criteria", "")).split(":")
                if len(parts) < 6 or parts[0] != "cpe" or parts[2] not in {"a", "o", "h"}:
                    continue
                vendor, product, version = parts[3], parts[4], parts[5]
                key = f"{vendor}:{product}"
                tokens = [token for token in product.replace("\\", "").lower().split("_") if len(token) >= 3]
                mentioned = vendor.lower() in context and any(token in context for token in tokens)
                group = groups.setdefault(key, {"product": _product_label(vendor, product), "versions": [], "ranges": [], "fixed": [],
                                                "_part": parts[2], "_matches": 0, "_mentioned": mentioned})
                group["_matches"] += 1
                clean_version = version.replace("\\", "")[:40]
                if version not in {"*", "-", ""} and clean_version not in group["versions"] and len(group["versions"]) < 8:
                    group["versions"].append(clean_version)
                start = match.get("versionStartIncluding") or match.get("versionStartExcluding")
                end_ex, end_in = match.get("versionEndExcluding"), match.get("versionEndIncluding")
                if end_ex or end_in:
                    text = (f"{start} 이상 " if start else "") + (f"{end_ex} 미만" if end_ex else f"{end_in} 이하")
                    if text not in group["ranges"] and len(group["ranges"]) < 6:
                        group["ranges"].append(text[:80])
                if end_ex and str(end_ex)[:40] not in group["fixed"]:
                    group["fixed"].append(str(end_ex)[:40])
            if len(groups) >= 40:
                break
    # Applications first (a firmware bundling the library is secondary), then the most-referenced product.
    # The product the description itself names comes first.
    ranked = sorted(groups.values(), key=lambda group: (not group["_mentioned"], group["_part"] != "a", -group["_matches"]))
    return [{key: value for key, value in group.items() if not key.startswith("_")} for group in ranked[:6]]


def parse_nvd(raw: bytes | dict, cve_id: str) -> tuple[dict[str, Any] | None, list[str]]:
    """Inbound guard: fixed fields only. Returns (payload or None if absent, inbound categories)."""
    payload = raw if isinstance(raw, dict) else json.loads(raw.decode("utf-8"))
    vulnerabilities = payload.get("vulnerabilities") if isinstance(payload, dict) else None
    if not isinstance(vulnerabilities, list) or not vulnerabilities:
        return None, []
    cve = (vulnerabilities[0] or {}).get("cve") or {}
    if str(cve.get("id", "")).upper() != cve_id:
        return None, ["identifier_mismatch"]
    categories: list[str] = []
    description = next((item.get("value") for item in cve.get("descriptions", []) if isinstance(item, dict) and item.get("lang") == "en"), "")
    description, redacted = guards.inbound_text(description, 1200)
    if redacted:
        categories.append("instruction")
    metrics = cve.get("metrics") or {}
    score = severity = vector = None
    for key in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30", "cvssMetricV2"):
        entries = metrics.get(key)
        if isinstance(entries, list) and entries:
            primary = next((entry for entry in entries if entry.get("type") == "Primary"), entries[0])
            data = primary.get("cvssData") or {}
            score = data.get("baseScore") if isinstance(data.get("baseScore"), (int, float)) else None
            severity = str(data.get("baseSeverity") or primary.get("baseSeverity") or "")[:20] or None
            vector = str(data.get("vectorString") or "")[:120] or None
            break
    kev = None
    if cve.get("cisaExploitAdd"):
        action, action_redacted = guards.inbound_text(cve.get("cisaRequiredAction"), 300)
        name, name_redacted = guards.inbound_text(cve.get("cisaVulnerabilityName"), 160)
        if action_redacted or name_redacted:
            categories.append("instruction")
        kev = {"added": str(cve.get("cisaExploitAdd"))[:10], "due": str(cve.get("cisaActionDue") or "")[:10] or None,
               "action": action, "name": name}
    cwes = []
    for weakness in cve.get("weaknesses", [])[:5] if isinstance(cve.get("weaknesses"), list) else []:
        for item in weakness.get("description", [])[:3] if isinstance(weakness, dict) else []:
            value = str(item.get("value", ""))
            if value.startswith("CWE-") and value[4:].isdigit() and value not in cwes:
                cwes.append(value)
    references, seen, skipped = [], set(), 0
    for reference in cve.get("references", [])[:200] if isinstance(cve.get("references"), list) else []:
        if not isinstance(reference, dict):
            continue
        url = guards.allowed_reference(reference.get("url"), reference.get("tags"))
        if url is None:
            skipped += 1
            continue
        if url in seen:
            continue
        seen.add(url)
        tags = [tag for tag in reference.get("tags", []) if tag in guards.ALLOWED_REFERENCE_TAGS] if isinstance(reference.get("tags"), list) else []
        references.append({"url": url, "host": guards.host_of(url), "tags": tags})
        if len(references) >= 6:
            break
    if skipped:
        categories.append("unlisted_source")
    parsed = {
        "cve_id": cve_id,
        "published": str(cve.get("published") or "")[:10] or None,
        "status": str(cve.get("vulnStatus") or "")[:40] or None,
        "summary": {"description": description, "score": score, "severity": severity, "vector": vector,
                    "kev": kev, "cwe": cwes},
        "affected": _affected(cve.get("configurations"), (description + " " + str((kev or {}).get("name") or "")).lower()),
        "references": references,
    }
    return parsed, sorted(set(categories))


def remediation_steps(parsed: dict[str, Any]) -> list[dict[str, Any]]:
    cve_id = parsed["cve_id"]
    nvd = f"https://nvd.nist.gov/vuln/detail/{cve_id}"
    refs = parsed.get("references") or []
    vendor_ref = next((ref for ref in refs if {"Patch", "Vendor Advisory"} & set(ref.get("tags", []))), None)
    mitigation_ref = next((ref for ref in refs if "Mitigation" in ref.get("tags", [])), None)
    kev_ref = next((ref for ref in refs if guards.is_host(ref["url"], "cisa.gov")), None)
    affected = parsed.get("affected") or []
    steps: list[dict[str, Any]] = []
    if affected:
        first = affected[0]
        scope = ", ".join(first["ranges"][:3]) or ", ".join(first["versions"][:4]) or "영향 버전"
        steps.append({"text": f"영향 범위: {first['product']} {scope}. 이 버전을 쓰는 서버가 있는지 자산 목록에서 확인하세요.",
                      "source": {"url": nvd, "label": "NVD"}})
    else:
        steps.append({"text": "NVD에서 영향받는 제품과 버전을 확인하세요.", "source": {"url": nvd, "label": "NVD"}})
    fixed = next(((group["product"], group["fixed"]) for group in affected if group["fixed"]), None)
    source = {"url": vendor_ref["url"], "label": "벤더 보안 권고"} if vendor_ref else {"url": nvd, "label": "NVD"}
    if fixed:
        versions = fixed[1][:4]
        text = (f"{fixed[0]}: {versions[0]} 이상 버전으로 업데이트하세요." if len(versions) == 1 else
                f"{fixed[0]}: 쓰고 있는 버전 줄기에 맞춰 {', '.join(versions)} 이상으로 업데이트하세요.")
        steps.append({"text": text, "source": source})
    elif vendor_ref:
        steps.append({"text": "벤더 보안 권고에 안내된 패치를 적용하세요.", "source": source})
    elif mitigation_ref:
        steps.append({"text": "패치 정보가 없어요. 안내된 완화 조치를 적용하고 예외 검토를 준비하세요.",
                      "source": {"url": mitigation_ref["url"], "label": "완화 조치"}})
    else:
        steps.append({"text": "공식 패치 정보를 찾지 못했어요. 벤더 공지를 확인하고 예외 검토를 준비하세요.",
                      "source": {"url": nvd, "label": "NVD"}})
    kev = (parsed.get("summary") or {}).get("kev")
    if kev:
        steps.append({"text": "실제 공격에 쓰인 취약점이에요(CISA KEV). 다른 일보다 먼저 조치하세요.",
                      "source": {"url": kev_ref["url"] if kev_ref else f"https://www.cisa.gov/known-exploited-vulnerabilities-catalog?field_cve={cve_id}",
                                 "label": "CISA KEV"}})
    steps.append({"text": "조치를 마치면 GapZer0에서 재시험을 요청해 통과 기록을 남기세요.", "source": None})
    for order, step in enumerate(steps, start=1):
        step["order"] = order
    return steps


class CveResearcher:
    def __init__(self, connection_factory: Callable | None = None, client: NvdClient | None = None):
        self.connection_factory = connection_factory or connect
        self.client = client or NvdClient()

    # -- persistence -----------------------------------------------------
    def _cached(self, cve_id: str) -> dict[str, Any] | None:
        with self.connection_factory() as connection:
            row = connection.execute("SELECT source, payload, fetched_at FROM buddy.cve_cache WHERE cve_id = %s", (cve_id,)).fetchone()
        if not row:
            return None
        source, payload, fetched_at = (row["source"], row["payload"], row["fetched_at"]) if isinstance(row, dict) else row
        return {"source": source, "payload": payload, "fetched_at": fetched_at}

    def _store(self, cve_id: str, source: str, payload: dict[str, Any]) -> None:
        with self.connection_factory() as connection:
            connection.execute("""INSERT INTO buddy.cve_cache (cve_id, source, payload, fetched_at) VALUES (%s, %s, %s::jsonb, now())
                ON CONFLICT (cve_id) DO UPDATE SET source = EXCLUDED.source, payload = EXCLUDED.payload, fetched_at = now()""",
                               (cve_id, source, json.dumps(payload, ensure_ascii=False)))

    def record(self, actor_id: str | None, direction: str, decision: str, categories: Iterable[str] = (),
               host: str | None = None, cve_id: str | None = None) -> None:
        try:
            with self.connection_factory() as connection:
                connection.execute("""INSERT INTO buddy.guard_events (actor_id, direction, decision, categories, target_host, cve_id)
                    VALUES (%s, %s, %s, %s, %s, %s)""", (actor_id, direction, decision, sorted(set(categories)), host, cve_id))
        except Exception as error:
            LOG.warning("buddy guard event not recorded (%s)", type(error).__name__)

    def _used_today(self, actor_id: str | None) -> int:
        """Allowed lookups today by this person, or by background enrichment when actor_id is None."""
        start = datetime.now(KST).replace(hour=0, minute=0, second=0, microsecond=0)
        with self.connection_factory() as connection:
            row = connection.execute("""SELECT count(*) AS used FROM buddy.guard_events WHERE actor_id IS NOT DISTINCT FROM %s
                AND direction = 'outbound' AND decision = 'allowed' AND occurred_at >= %s""", (actor_id, start)).fetchone()
        return int(row["used"] if isinstance(row, dict) else row[0])

    # -- public ------------------------------------------------------------
    def research(self, actor_id: str | None, raw_query: str, settings: ResearchSettings, org_terms: Iterable[str] = ()) -> dict[str, Any]:
        """Research the first CVE in ``raw_query``; internal identifiers never leave."""
        terms = list(org_terms)
        found = guards.cve_ids(raw_query)
        _clean, stripped = guards.strip_internal(raw_query, terms)
        if not found:
            if stripped:
                self.record(actor_id, "outbound", "blocked", stripped)
            return {"status": "no_identifier", "cve_id": None, "stripped": stripped,
                    "message": "검색할 CVE 번호가 없어요. 서버 IP나 이름으로는 밖에서 찾지 않아요."}
        cve_id = found[0]
        if stripped:
            self.record(actor_id, "outbound", "stripped", stripped, cve_id=cve_id)
        try:
            url = guards.outbound_cve_request(cve_id, terms)
        except guards.OutboundBlocked as blocked:
            self.record(actor_id, "outbound", "blocked", blocked.categories, cve_id=None)
            return {"status": "blocked", "cve_id": None, "stripped": blocked.categories,
                    "message": "외부로 보낼 수 없는 검색어라 막았어요."}
        cached = self._cached(cve_id)
        fresh = cached and cached["fetched_at"] and datetime.now(timezone.utc) - cached["fetched_at"] < CACHE_TTL
        outbound = None
        if cached and (fresh or not settings.web_enabled):
            return self._result("cached", cached["source"], cached["payload"], cached["fetched_at"], stripped, outbound)
        if not settings.web_enabled:
            fixture = self._fixture(cve_id, settings)
            if fixture is not None:
                self._store(cve_id, "fixture", fixture)
                return self._result("fixture", "fixture", fixture, datetime.now(timezone.utc), stripped, outbound)
            return {"status": "disabled", "cve_id": cve_id, "stripped": stripped,
                    "message": "외부 조회가 꺼져 있어요. 관리자가 켜면 NVD에서 찾아 드릴게요."}
        limit = settings.daily_limit if actor_id else settings.daily_limit * 3
        if recently_missed(cve_id):
            return {"status": "not_found", "cve_id": cve_id, "stripped": stripped, "outbound": None,
                    "message": "조금 전에 찾아봤는데 NVD에 이 CVE 정보가 없었어요."}
        if cooling_down():
            return self._offline(cve_id, settings, cached, stripped, None, "NVD가 잠시 응답하지 않아 조금 뒤에 다시 찾아볼게요.")
        if self._used_today(actor_id) >= limit:
            return {"status": "rate_limited", "cve_id": cve_id, "stripped": stripped,
                    "message": "오늘 외부 조회 한도를 다 썼어요. 내일 다시 찾아볼게요."}
        outbound = {"host": guards.NVD_HOST, "sent": f"cveId={cve_id}"}
        # Every attempt counts toward the limit, whether or not NVD answers.
        self.record(actor_id, "outbound", "allowed", [], host=guards.NVD_HOST, cve_id=cve_id)
        try:
            raw = self.client.fetch(url, timeout=settings.timeout, api_key=settings.api_key)
        except (HTTPError, URLError, TimeoutError, socket.timeout, OSError, ValueError, guards.OutboundBlocked) as error:
            LOG.warning("buddy NVD lookup failed (%s)", type(error).__name__)
            refused = isinstance(error, HTTPError) and error.code in {403, 429, 503}
            _cool_down(REFUSED_COOLDOWN if refused else FAILURE_COOLDOWN)
            if isinstance(error, HTTPError):
                error.close()
            return self._offline(cve_id, settings, cached, stripped, outbound, "NVD에 연결하지 못했어요. 잠시 뒤 다시 찾아볼게요.")
        try:
            parsed, inbound = parse_nvd(raw, cve_id)
        except (ValueError, TypeError, AttributeError, KeyError, IndexError):
            # Inbound guard: a response that is not the documented shape is not used at all.
            self.record(actor_id, "inbound", "blocked", ["malformed"], host=guards.NVD_HOST, cve_id=cve_id)
            _cool_down(FAILURE_COOLDOWN)
            return self._offline(cve_id, settings, cached, stripped, outbound, "NVD 응답 형식을 확인하지 못해 쓰지 않았어요.")
        if inbound:
            self.record(actor_id, "inbound", "stripped" if parsed else "blocked", inbound, host=guards.NVD_HOST, cve_id=cve_id)
        if parsed is None:
            _remember_miss(cve_id)
            return {"status": "not_found", "cve_id": cve_id, "stripped": stripped, "outbound": outbound,
                    "message": "NVD에 이 CVE 정보가 없어요."}
        self._store(cve_id, "nvd", parsed)
        return self._result("fresh", "nvd", parsed, datetime.now(timezone.utc), stripped, outbound, inbound)

    def _offline(self, cve_id, settings, cached, stripped, outbound, message) -> dict[str, Any]:
        """Answer without NVD: the labelled local fixture, the last cached copy, or an honest no."""
        fixture = self._fixture(cve_id, settings)
        if fixture is not None:
            self._store(cve_id, "fixture", fixture)
            return self._result("fixture", "fixture", fixture, datetime.now(timezone.utc), stripped, outbound)
        if cached:
            return self._result("cached", cached["source"], cached["payload"], cached["fetched_at"], stripped, outbound)
        return {"status": "unavailable", "cve_id": cve_id, "stripped": stripped, "outbound": outbound, "message": message}

    def _fixture(self, cve_id: str, settings: ResearchSettings) -> dict[str, Any] | None:
        if not settings.fixture_dir:
            return None
        path = Path(settings.fixture_dir) / f"{cve_id}.json"
        if not path.is_file():
            return None
        parsed, _ = parse_nvd(path.read_bytes(), cve_id)
        return parsed

    @staticmethod
    def _result(status, source, payload, fetched_at, stripped, outbound, inbound=()):
        return {
            "status": status, "source": source, "cve_id": payload["cve_id"],
            "fetched_at": fetched_at.isoformat() if hasattr(fetched_at, "isoformat") else fetched_at,
            "stripped": stripped, "outbound": outbound, "inbound_redactions": list(inbound),
            "published": payload.get("published"), "summary": payload.get("summary") or {},
            "affected": payload.get("affected") or [], "references": payload.get("references") or [],
            "steps": remediation_steps(payload),
        }
