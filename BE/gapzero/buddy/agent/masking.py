"""Internal identifiers become tokens before anything reaches the model.

One :class:`Masker` lives for one run. Hosts, IPs, URLs, e-mails, account IDs,
ARNs, secrets, instance names and people's names are replaced by tokens such as
``⟦HOST1⟧``; the same value always gets the same token within the run, so the
model can still reason about "the same server". Tokens are turned back into the
original values only for the person's screen.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

from .. import guards

TOKEN = re.compile(r"⟦([A-Z]{2,8})([0-9]{1,3})⟧")
# GapZer0's own vocabulary looks host-like to the detector (tvm-c-01, con-c-02.5) but is not internal.
# ASCII lookarounds, not \b: Korean particles stick to identifiers ("TVM-C-01은").
PUBLIC_VOCABULARY = re.compile(r"(?<![A-Za-z0-9])(?:[a-z]{3}-[cel]-[0-9]{2}(?:\.[0-9]+)?|ghsa(?:-[0-9a-z]{4}){3}|cve-[0-9]{4}-[0-9]{4,7})(?![A-Za-z0-9])",
                               re.IGNORECASE)
PREFIX = {
    "ip_address": "IP", "hostname": "HOST", "internal_domain": "DOMAIN", "url": "URL", "email": "EMAIL",
    "aws_account": "ACCOUNT", "arn": "ARN", "credential": "SECRET", "org_term": "ORG", "person": "PERSON",
}


class Masker:
    def __init__(self, org_terms: Iterable[str] = (), people: Iterable[str] = ()):
        self.org_terms = [term for term in {guards.normalize(t) for t in org_terms} if len(term) >= 2]
        self.people = sorted({guards.normalize(p) for p in people if p and len(guards.normalize(p)) >= 2}, key=len, reverse=True)
        self.forward: dict[str, str] = {}
        self.reverse: dict[str, str] = {}
        self.counts: dict[str, int] = {}

    def _token(self, category: str, value: str) -> str:
        """Same value (case-insensitive) → same token; the screen gets back the text as it first appeared."""
        key = value.lower()
        if key in self.forward:
            return self.forward[key]
        prefix = PREFIX.get(category, "X")
        self.counts[prefix] = self.counts.get(prefix, 0) + 1
        token = f"⟦{prefix}{self.counts[prefix]}⟧"
        self.forward[key], self.reverse[token] = token, value
        return token

    def mask(self, text: Any) -> str:
        if not isinstance(text, str) or not text:
            return text if isinstance(text, str) else ""
        value = guards.normalize(text)
        # Shield GapZer0's own identifiers (control keys, rule ids, GHSA) from the host detector, restore them afterwards.
        shielded: list[str] = []

        def shield(match: re.Match[str]) -> str:
            shielded.append(match.group(0))
            return f"\u2063{len(shielded) - 1}\u2063"

        value = PUBLIC_VOCABULARY.sub(shield, value)
        found = guards.detect_internal(value, self.org_terms)
        fragments: list[tuple[str, str]] = [(fragment, category) for category, items in found.items() for fragment in items]
        fragments += [(name, "person") for name in self.people if name in value]
        # First names inside instance names (e.g. "치뽀 채용관리 플랫폼" → "치뽀") are organization words too.
        for term in self.org_terms:
            first = term.split(" ")[0].split("(")[0]
            if len(first) >= 2 and first in value:
                fragments.append((first, "org_term"))
        for fragment, category in sorted(fragments, key=lambda pair: len(pair[0]), reverse=True):
            if not fragment or fragment.startswith("⟦") or PUBLIC_VOCABULARY.fullmatch(fragment):
                continue
            value = re.sub(re.escape(fragment), lambda match, c=category: self._token(c, match.group(0)), value, flags=re.IGNORECASE)
        return re.sub("\u2063([0-9]+)\u2063", lambda match: shielded[int(match.group(1))], value)

    def mask_obj(self, value: Any) -> Any:
        if isinstance(value, str):
            return self.mask(value)
        if isinstance(value, list):
            return [self.mask_obj(item) for item in value]
        if isinstance(value, dict):
            return {key: self.mask_obj(item) for key, item in value.items()}
        return value

    def unmask(self, text: str) -> str:
        return TOKEN.sub(lambda match: self.reverse.get(match.group(0), match.group(0)), text or "")

    def unknown_tokens(self, text: str) -> list[str]:
        return [match.group(0) for match in TOKEN.finditer(text or "") if match.group(0) not in self.reverse]
