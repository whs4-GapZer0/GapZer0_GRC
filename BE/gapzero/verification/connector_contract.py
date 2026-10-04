"""Normalized, additive contract shared by connector-backed observations.

The original six fields are required so existing live collectors remain
compatible.  Connector-specific context is optional and deliberately does not
change an observation's judgment.
"""

from __future__ import annotations

from typing import Any, Iterable


REQUIRED_FIELDS = ("source", "target", "reference", "observed_at", "judgment", "summary")
OPTIONAL_STRING_FIELDS = (
    "connection_state", "kind", "finding_id", "severity",
    "branch", "commit_sha", "workflow_run_id",
    "rule_version",
    # IAM-C-03 keeps provenance without storing a username, employee ID, or
    # raw credential-report content in the snapshot.  The report itself is
    # kept once as confidential evidence (verification/connector_evidence.py)
    # and credential_report_sha256 matches that Evidence Version's digest.
    "credential_kinds", "credential_report_sha256", "credential_report_generated_at",
)
JUDGMENTS = frozenset({"passed", "failed", "inconclusive"})


def normalize_observation(value: object) -> dict[str, Any] | None:
    """Return a display-safe normalized observation, or reject invalid input.

    Unknown optional fields are intentionally dropped: snapshot evidence has a
    stable contract, while adapters may only add fields explicitly adopted by
    this module.
    """

    if not isinstance(value, dict):
        return None
    if any(not isinstance(value.get(field), str) or not value[field].strip() for field in REQUIRED_FIELDS):
        return None
    observation: dict[str, Any] = {field: value[field] for field in REQUIRED_FIELDS}
    if observation["judgment"] not in JUDGMENTS:
        observation["judgment"] = "inconclusive"
        observation["summary"] = "수집기가 알 수 없는 판정값을 반환했습니다."
    for field in OPTIONAL_STRING_FIELDS:
        optional = value.get(field)
        if isinstance(optional, str) and optional.strip():
            observation[field] = optional
    if isinstance(value.get("simulated"), bool):
        observation["simulated"] = value["simulated"]
    return observation


def normalize_observations(values: Iterable[object]) -> list[dict[str, Any]]:
    """Normalize valid observations without fabricating a connector result."""

    return [normalized for value in values if (normalized := normalize_observation(value)) is not None]
