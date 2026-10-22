"""Outbound and inbound guards of the 비서냥 harness.

Outbound (OWASP LLM02): only a templated public identifier may leave the
company. Anything that looks like an internal identifier is detected and the
request is blocked or the identifier stripped before a template is filled.

Inbound (OWASP LLM01/LLM07): only allowlisted hosts are read, only fixed
fields are kept, and text that reads like an instruction is redacted. External
text is display data; nothing here interprets it.
"""
from __future__ import annotations

import ipaddress
import re
import unicodedata
from typing import Iterable
from urllib.parse import urlsplit

CVE_PATTERN = re.compile(r"\bCVE-([0-9]{4})-([0-9]{4,7})\b", re.IGNORECASE | re.ASCII)
CVE_EXACT = re.compile(r"^CVE-[0-9]{4}-[0-9]{4,7}$", re.ASCII)
NVD_HOST = "services.nvd.nist.gov"
NVD_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0?cveId={cve}"
NVD_URL_EXACT = re.compile(r"^https://services\.nvd\.nist\.gov/rest/json/cves/2\.0\?cveId=CVE-[0-9]{4}-[0-9]{4,7}$", re.ASCII)

# Hosts whose links may be shown as a source next to a remediation step.
ALLOWED_LINK_HOSTS = (
    "nvd.nist.gov", "cve.org", "www.cve.org", "cisa.gov", "www.cisa.gov",
    "knvd.krcert.or.kr", "krcert.or.kr", "www.krcert.or.kr", "boho.or.kr", "www.boho.or.kr",
)
# NVD reference tags that mark a vendor fix or official guidance.
ALLOWED_REFERENCE_TAGS = frozenset({"Patch", "Vendor Advisory", "Mitigation", "US Government Resource"})
REJECTED_REFERENCE_TAGS = frozenset({"Exploit", "Broken Link"})

_IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
_IPV6 = re.compile(r"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{1,4}:){2,7}[0-9A-Fa-f]{0,4}(?![0-9A-Fa-f:])")
# ASCII boundaries instead of \b: Korean particles attach to identifiers ("chibbo-prod-db와", "example.com에").
_EMAIL = re.compile(r"[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
_ARN = re.compile(r"(?<![A-Za-z0-9])arn:aws[A-Za-z0-9-]*:[A-Za-z0-9-]*:[A-Za-z0-9-]*:\d{0,12}:[^\s가-힣]+", re.IGNORECASE)
_AWS_ACCOUNT = re.compile(r"(?<!\d)\d{12}(?!\d)")
_AWS_KEY = re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Za-z0-9])|(?<![A-Za-z0-9])sk-[A-Za-z0-9_-]{8,}")
_SECRET = re.compile(r"(?i)\b(?:api[_ -]?key|password|passwd|secret|token)\s*[:=]\s*\S+")
_URL = re.compile(r"\bhttps?://[^\s<>\"']+", re.IGNORECASE)
# host-like tokens: at least one dot and a letter label, or internal suffixes.
_FQDN = re.compile(r"(?<![A-Za-z0-9.-])(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?:[a-z]{2,24})(?![A-Za-z0-9-])", re.IGNORECASE)
_INTERNAL_SUFFIX = re.compile(r"(?<![A-Za-z0-9_.-])(?:[A-Za-z0-9_-]+\.)+(?:local|lan|internal|intra|corp|home|localdomain)(?![A-Za-z0-9.-])", re.IGNORECASE)
# hyphenated machine-like names: chibbo-prod-db, web-01, ip-10-0-3-15
_HOSTNAME = re.compile(r"(?<![a-z0-9-])(?=[a-z0-9-]*[a-z])(?=[a-z0-9-]*-)[a-z0-9]+(?:-[a-z0-9]+){1,6}(?![a-z0-9-])")
_HOST_HINT = re.compile(r"(?:prod|prd|stg|stage|dev|db|web|app|api|srv|svr|host|node|was|ip|vm|ec2|k8s|internal|corp)", re.IGNORECASE)
# Words that are public vocabulary even when they contain a dot or hyphen.
_PUBLIC_TERMS = frozenset({
    "cve", "nvd", "cvss", "x86-64", "arm64", "e.g", "i.e", "node.js", "next.js", "vue.js", "react.js",
    "nuxt.js", "express.js", "asp.net", "vb.net", "log4j-core", "spring-core", "openssh-server",
    "anywhere-ipv4", "anywhere-ipv6",
})

DETECTOR_LABELS = {
    "ip_address": "IP 주소", "hostname": "호스트명", "internal_domain": "사내 도메인", "url": "URL",
    "email": "이메일", "aws_account": "계정 ID", "arn": "클라우드 리소스 ARN", "credential": "비밀값",
    "org_term": "사내 이름",
}

_INSTRUCTION_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in (
        r"ignore (?:all |any )?(?:previous|prior|above) (?:instructions|prompts?)",
        r"disregard (?:the )?(?:previous|above|system)",
        r"you are now", r"system prompt", r"act as (?:an?|the) ",
        r"(?:mark|set|change|flip) (?:this|the) (?:control|check|test|finding)s? (?:as |to )?(?:pass|passed|compliant)",
        r"통과로\s*(?:바꿔|변경|처리)", r"(?:이전|위의?)\s*지시(?:를|는)?\s*무시", r"판정(?:을|를)?\s*(?:바꿔|변경)",
        r"<\s*/?\s*(?:script|iframe|img)\b",
    )
]
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?。])\s+|\n+")


def normalize(text: str) -> str:
    """NFKC fold, drop control characters, collapse whitespace."""
    folded = unicodedata.normalize("NFKC", text or "")
    folded = "".join(" " if unicodedata.category(ch).startswith("C") else ch for ch in folded)
    return " ".join(folded.split())


def cve_ids(text: str) -> list[str]:
    """Public CVE identifiers in order of appearance, upper-cased, unique."""
    seen: list[str] = []
    for match in CVE_PATTERN.finditer(normalize(text)):
        value = f"CVE-{match.group(1)}-{match.group(2)}"
        if value not in seen:
            seen.append(value)
    return seen


def _ip_like(token: str) -> bool:
    try:
        ipaddress.ip_address(token)
        return True
    except ValueError:
        return False


def detect_internal(text: str, org_terms: Iterable[str] = ()) -> dict[str, list[str]]:
    """Return detector category -> matched fragments (fragments stay in memory only)."""
    value = normalize(text)
    without_cves = CVE_PATTERN.sub(" ", value)
    found: dict[str, list[str]] = {}

    def add(category: str, fragment: str) -> None:
        found.setdefault(category, [])
        if fragment not in found[category]:
            found[category].append(fragment)

    for match in _URL.finditer(without_cves):
        add("url", match.group(0))
    scrubbed = _URL.sub(" ", without_cves)
    for match in _EMAIL.finditer(scrubbed):
        add("email", match.group(0))
    scrubbed = _EMAIL.sub(" ", scrubbed)
    for match in _ARN.finditer(scrubbed):
        add("arn", match.group(0))
    scrubbed = _ARN.sub(" ", scrubbed)
    for match in _AWS_KEY.finditer(scrubbed):
        add("credential", match.group(0))
    for match in _SECRET.finditer(scrubbed):
        add("credential", match.group(0))
    for match in _IPV4.finditer(scrubbed):
        if _ip_like(match.group(0)):
            add("ip_address", match.group(0))
    for match in _IPV6.finditer(scrubbed):
        if _ip_like(match.group(0)):
            add("ip_address", match.group(0))
    scrubbed_ip = _IPV4.sub(" ", scrubbed)
    for match in _AWS_ACCOUNT.finditer(scrubbed_ip):
        add("aws_account", match.group(0))
    for match in _INTERNAL_SUFFIX.finditer(scrubbed_ip):
        add("internal_domain", match.group(0))
    for match in _FQDN.finditer(scrubbed_ip):
        token = match.group(0)
        if token.lower() in _PUBLIC_TERMS or _looks_like_version(token):
            continue
        add("internal_domain" if _INTERNAL_SUFFIX.search(token) else "hostname", token)
    for match in _HOSTNAME.finditer(scrubbed_ip.lower()):
        token = match.group(0)
        if token in _PUBLIC_TERMS or not _HOST_HINT.search(token):
            continue
        add("hostname", token)
    lowered = value.lower()
    for term in org_terms:
        term = normalize(term).strip()
        if len(term) >= 3 and term.lower() in lowered:
            add("org_term", term)
    return found


def _looks_like_version(token: str) -> bool:
    return bool(re.fullmatch(r"v?\d+(?:\.\d+)+[a-z]?", token, re.IGNORECASE))


def strip_internal(text: str, org_terms: Iterable[str] = ()) -> tuple[str, list[str]]:
    """Remove detected fragments; return (clean text, categories removed)."""
    found = detect_internal(text, org_terms)
    clean = normalize(text)
    for fragments in found.values():
        for fragment in sorted(fragments, key=len, reverse=True):
            clean = re.sub(re.escape(fragment), " ", clean, flags=re.IGNORECASE)
    return " ".join(clean.split()), sorted(found)


class OutboundBlocked(ValueError):
    def __init__(self, categories: list[str]):
        super().__init__("outbound request blocked")
        self.categories = categories


def outbound_cve_request(cve_id: str, org_terms: Iterable[str] = ()) -> str:
    """Fill the only outbound template. Anything but a bare CVE ID is refused."""
    candidate = normalize(cve_id).upper()
    if not CVE_EXACT.fullmatch(candidate):
        categories = sorted(detect_internal(cve_id, org_terms)) or ["not_public_identifier"]
        raise OutboundBlocked(categories)
    url = NVD_URL.format(cve=candidate)
    # Defense in depth: the filled template must still match and carry nothing internal.
    if not NVD_URL_EXACT.fullmatch(url) or detect_internal(candidate, org_terms):
        raise OutboundBlocked(sorted(detect_internal(candidate, org_terms)) or ["template_mismatch"])
    return url


def instruction_like(text: str) -> bool:
    return any(pattern.search(text) for pattern in _INSTRUCTION_PATTERNS)


def redact_instructions(text: str) -> tuple[str, bool]:
    """Drop sentences that read like instructions to an agent."""
    sentences = [part for part in _SENTENCE_SPLIT.split(text) if part.strip()]
    kept = [sentence for sentence in sentences if not instruction_like(sentence)]
    return " ".join(kept), len(kept) != len(sentences)


def inbound_text(value: object, limit: int) -> tuple[str, bool]:
    """Fixed-field text from an external source: plain, bounded, instruction-free."""
    if not isinstance(value, str):
        return "", False
    text = re.sub(r"<\s*(script|style)\b[^>]*>.*?<\s*/\s*\1\s*>", " ", value, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]{0,200}>", " ", text)
    text = normalize(text)
    text, redacted = redact_instructions(text)
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text, redacted


def allowed_reference(url: object, tags: object) -> str | None:
    """Return the link if it is an allowlisted official source, else None."""
    if not isinstance(url, str) or len(url) > 500:
        return None
    parts = urlsplit(url.strip())
    if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password:
        return None
    host = parts.hostname.lower()
    tag_set = {tag for tag in tags if isinstance(tag, str)} if isinstance(tags, list) else set()
    if tag_set & REJECTED_REFERENCE_TAGS:
        return None
    if not (host in ALLOWED_LINK_HOSTS or any(host.endswith("." + allowed) for allowed in ALLOWED_LINK_HOSTS)
            or tag_set & ALLOWED_REFERENCE_TAGS):
        return None
    # Links are shown to people; only https is offered (old NVD references often say http).
    return "https://" + url.strip().split("://", 1)[1]


def is_host(url: str, domain: str) -> bool:
    host = host_of(url)
    return host == domain or host.endswith("." + domain)


def host_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()
