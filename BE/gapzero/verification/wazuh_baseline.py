"""Build an SCF-C-02 approval baseline candidate from live Wazuh inventory.

The output is a *candidate*: it records what is installed now so a security
reviewer can approve it into ``WAZUH_SCF_C_02_POLICY_JSON`` in the dedicated
Wazuh connector secret. The command only reads the Wazuh API; it never writes
the secret and never prints connector credentials.

Usage inside the API runtime::

    python -m gapzero.verification.wazuh_baseline --fim-max-age-hours 24
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from gapzero.verification import live


def build_scf_c_02_baseline(fim_max_age_hours: int = 24) -> tuple[dict[str, Any], list[str]]:
    """Return ``(policy, notes)`` for every active Wazuh agent."""

    if isinstance(fim_max_age_hours, bool) or not 1 <= fim_max_age_hours <= 168:
        raise ValueError("fim_max_age_hours는 1~168 사이여야 합니다.")
    base_url, headers, context, agents = live._wazuh_agents()
    active = [agent for agent in agents if agent.get("status") == "active" and isinstance(agent.get("id"), str)]
    if not active:
        raise live.ConnectorError("기준선을 만들 활성 Wazuh agent가 없습니다.")
    policy: dict[str, Any] = {"schema": live.WAZUH_SCF_C02_POLICY_SCHEMA, "agents": {}}
    notes: list[str] = []
    for agent in sorted(active, key=lambda item: str(item.get("name") or item["id"])):
        name = str(agent.get("name") or agent["id"]).strip()
        _, packages = live._wazuh_packages(base_url, headers, context, agent["id"])
        if any(not isinstance(package.get("name"), str) or not package["name"].strip() for package in packages):
            raise live.ConnectorError(f"{name}: 이름이 없는 package inventory 항목이 있습니다.")
        names = sorted({package["name"].strip() for package in packages})
        if not names:
            raise live.ConnectorError(f"{name}: package inventory가 비어 있습니다.")
        _, last_scan = live._wazuh_last_scan(base_url, headers, context, agent["id"])
        policy["agents"][name] = {"allowed_packages": names, "fim_max_age_hours": fim_max_age_hours}
        notes.append(
            f"agent={name} id={agent['id']} packages={len(packages)} unique={len(names)} "
            f"fim_last_scan={last_scan.isoformat() if last_scan else 'none'}"
        )
    return policy, notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fim-max-age-hours", type=int, default=24)
    args = parser.parse_args(argv)
    try:
        policy, notes = build_scf_c_02_baseline(args.fim_max_age_hours)
    except (live.ConnectorError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    for note in notes:
        print(note, file=sys.stderr)
    print(json.dumps(policy, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
