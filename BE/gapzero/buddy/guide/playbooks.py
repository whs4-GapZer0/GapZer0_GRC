"""Read-only access to the reviewed guide content.

Files are loaded once per process. A missing or invalid file is treated as
empty (logged), so the guide still shows what the database knows instead of
failing; the playbook tests keep the shipped files valid.
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

from gapzero.verification import live

from . import playbook_schema

LOG = logging.getLogger("gapzero.buddy")
DIR = playbook_schema.PLAYBOOK_DIR
TARGETS = Path(live.__file__).with_name("connectors") / "google_sheets_targets.json"


def _read(name: str, schema: str) -> dict[str, Any]:
    path = DIR / name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        LOG.warning("buddy playbook %s unavailable (%s)", name, type(error).__name__)
        return {}
    if data.get("schema") != schema:
        LOG.warning("buddy playbook %s has an unexpected schema", name)
        return {}
    return data


@lru_cache(maxsize=1)
def causes() -> dict[str, dict[str, Any]]:
    return _read("causes.json", "gapzero.buddy.causes/v1").get("causes") or {}


@lru_cache(maxsize=1)
def sources() -> dict[str, dict[str, Any]]:
    return _read("sources.json", "gapzero.buddy.sources/v1").get("sources") or {}


@lru_cache(maxsize=1)
def ledger_kinds() -> dict[str, dict[str, Any]]:
    return _read("ledger_kinds.json", "gapzero.buddy.ledger-kinds/v1").get("kinds") or {}


@lru_cache(maxsize=1)
def controls() -> dict[str, dict[str, Any]]:
    return _read("controls.json", "gapzero.buddy.controls/v1").get("controls") or {}


@lru_cache(maxsize=1)
def seed() -> dict[str, Any]:
    return _read("fix_locations_seed.json", "gapzero.buddy.fix-locations-seed/v1")


@lru_cache(maxsize=1)
def isms_p_items() -> dict[str, str]:
    return _read("isms_p_items.json", "gapzero.buddy.isms-p-items/v1").get("items") or {}


@lru_cache(maxsize=1)
def _targets() -> dict[str, Any]:
    try:
        return json.loads(TARGETS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ledger_rules(control_key: str, instance_id: str) -> list[dict[str, Any]]:
    """The Drive ledger rules that judge this control for this instance."""

    rules = []
    for rule in _targets().get("ledger_rule_checks") or []:
        if rule.get("control_key") != control_key:
            continue
        if rule.get("scope") == "instances" and instance_id not in (rule.get("instance_ids") or []):
            continue
        rules.append(rule)
    return rules


def document_checks(control_key: str) -> list[dict[str, Any]]:
    return [check for check in _targets().get("document_presence_checks") or [] if check.get("control_key") == control_key]


def rule(rule_id: str) -> dict[str, Any] | None:
    return next((item for item in _targets().get("ledger_rule_checks") or [] if item.get("rule_id") == rule_id), None)


def profile(control_key: str) -> live.ControlProfile | None:
    return live.CONTROL_PROFILES.get(control_key)


@lru_cache(maxsize=1)
def version() -> str:
    """A short fingerprint of the content in use, shown with every guide."""

    import hashlib

    digest = hashlib.sha256()
    for name in ("causes.json", "sources.json", "ledger_kinds.json", "controls.json", "fix_locations_seed.json"):
        try:
            digest.update((DIR / name).read_bytes())
        except OSError:
            digest.update(name.encode())
    return digest.hexdigest()[:12]


def reset() -> None:
    for loader in (causes, sources, ledger_kinds, controls, seed, isms_p_items, _targets, version):
        loader.cache_clear()
