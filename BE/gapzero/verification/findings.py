"""Index of the failed and inconclusive observations behind each snapshot (0044).

A snapshot's reasons live only in its stored JSON; the test run keeps a count.
The guide, the feed and drafts need the reasons without reading object storage,
so each snapshot's problem observations are indexed once, append-only, next to
the source index of migration 0039. The index is derived data: a failure to
write it never loses the snapshot, and the worker fills in older snapshots.

``classify`` names why an observation is not a pass. Collectors may state it
(``cause``); otherwise it is read from the judgment, the connection state, the
observation kind and the Korean message the collectors already write.
"""
from __future__ import annotations

import re
import time
from collections.abc import Callable, Mapping, Sequence
from contextlib import nullcontext
from typing import Any

import psycopg

CAUSES = (
    "violation", "config_missing", "permission_denied", "network_unreachable", "source_stale",
    "source_absent", "evidence_missing", "format_error", "scope_incomplete", "unknown",
)
MAX_FINDINGS = 200
FINDINGS_INDEX_BATCH = 20
FINDINGS_INDEX_TIME_BUDGET_SECONDS = 60.0
# ASCII boundaries: Korean particles attach directly ("…_ID를"), so \b does not split them.
SETTING_KEY = re.compile(r"(?<![A-Za-z0-9_])[A-Z][A-Z0-9]{1,}(?:_[A-Z0-9]+){1,}(?![A-Za-z0-9_])")
NOT_SETTINGS = {"AWS_REGION"}  # named in messages as context, not as a missing value

_MISSING_FILE = ("필수 파일명", "내보내기가 아직 없습니다", "을(를) 찾지 못했습니다", "필수 Drive 증적")
_CONFIG = ("설정이 없습니다", "구성되지 않았습니다", "설정해야 합니다", "설정하세요", "설정 없음", "connector 설정")
_PERMISSION = ("권한", "AccessDenied", "Forbidden", "HTTP 403", " 403", "동의")
_NETWORK = ("연결할 수 없습니다", "시간 초과", "timed out", "timeout", "응답하지 않")
_FORMAT = ("형식", "해석하지 못", "알 수 없는 판정값")
_SCOPE = ("크기를 초과", "허용 범위를 초과", "항목 제한", "불완전", "모두 읽지 못", "페이지")
_STALE = ("최신성", "오래", "경과", "아직 완료되지 않", "최근 ", "만료")
_ABSENT = ("찾지 못", "없습니다", "아직 없")


def _has(text: str, needles: Sequence[str]) -> bool:
    return any(needle in text for needle in needles)


def setting_keys(text: str) -> list[str]:
    keys: list[str] = []
    for key in SETTING_KEY.findall(text or ""):
        if key not in NOT_SETTINGS and key not in keys:
            keys.append(key)
    return keys[:12]


def classify(observation: Mapping[str, Any]) -> tuple[str, list[str]]:
    """(cause, setting keys) for a failed or inconclusive observation."""

    summary = str(observation.get("summary") or "")
    explicit = observation.get("cause")
    explicit_keys = observation.get("setup_keys")
    keys = [str(key) for key in explicit_keys if isinstance(key, str)][:12] if isinstance(explicit_keys, list) else setting_keys(summary)
    if explicit in CAUSES:
        return str(explicit), keys if explicit == "config_missing" else []
    judgment = observation.get("judgment")
    if judgment == "failed":
        # A failed presence check means the required artifact is missing; anything
        # else a collector marks failed is a real non-compliance.
        return ("evidence_missing", []) if _has(summary, _MISSING_FILE) else ("violation", [])
    if observation.get("kind") == "source_contract":
        return "source_absent", []
    if observation.get("connection_state") == "unconnected" or _has(summary, _CONFIG):
        return "config_missing", keys
    if _has(summary, _PERMISSION):
        return "permission_denied", []
    if _has(summary, _NETWORK):
        return "network_unreachable", []
    if _has(summary, _FORMAT):
        return "format_error", []
    if _has(summary, _SCOPE):
        return "scope_incomplete", []
    if _has(summary, _STALE):
        return "source_stale", []
    if _has(summary, _ABSENT):
        return "evidence_missing", []
    return "unknown", []


def problem_rows(observations: Sequence[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Failed first, then inconclusive; at most MAX_FINDINGS rows plus the omitted count."""

    problems = [item for item in observations if item.get("judgment") in {"failed", "inconclusive"}]
    problems.sort(key=lambda item: 0 if item.get("judgment") == "failed" else 1)
    rows: list[dict[str, Any]] = []
    for item in problems[:MAX_FINDINGS]:
        cause, keys = classify(item)

        def text(field: str, limit: int) -> str | None:
            value = item.get(field)
            return value[:limit] if isinstance(value, str) and value.strip() else None

        rows.append({
            "source": (text("source", 200) or "알 수 없는 원천"), "judgment": item["judgment"], "cause": cause,
            "target": text("target", 500) or "", "reference": text("reference", 1000) or "",
            "summary": text("summary", 2000) or "", "kind": text("kind", 80), "finding_id": text("finding_id", 300),
            "connection_state": text("connection_state", 40), "severity": text("severity", 40), "setup_keys": keys,
        })
    return rows, max(0, len(problems) - MAX_FINDINGS)


def storage_ready(connection: Any) -> bool:
    row = connection.execute("SELECT to_regclass('testing.live_verification_snapshot_findings') IS NOT NULL AS ready").fetchone()
    return bool(row and (row["ready"] if isinstance(row, Mapping) else row[0]))


def record_snapshot_findings(connection: Any, test_run_id: str, observations: Sequence[Mapping[str, Any]] | None, *, status: str = "indexed") -> int:
    """Append the finding index of one snapshot (``observations`` None: unavailable)."""

    rows, omitted = problem_rows(observations or [])
    connection.execute(
        """INSERT INTO testing.live_verification_snapshot_finding_scans (test_run_id, status, finding_count, omitted_count)
           VALUES (%s, %s, %s, %s)""",
        (test_run_id, status, len(rows), omitted),
    )
    for ordinal, row in enumerate(rows):
        connection.execute(
            """
            INSERT INTO testing.live_verification_snapshot_findings
                (test_run_id, ordinal, source, judgment, cause, target, reference, summary,
                 kind, finding_id, connection_state, severity, setup_keys)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (test_run_id, ordinal, row["source"], row["judgment"], row["cause"], row["target"], row["reference"],
             row["summary"], row["kind"], row["finding_id"], row["connection_state"], row["severity"], row["setup_keys"]),
        )
    return len(rows)


def record_quietly(connection: Any, test_run_id: str, observations: Sequence[Mapping[str, Any]]) -> None:
    """Derived data: an index failure must not lose the snapshot; the worker retries."""

    savepoint = connection.transaction() if hasattr(connection, "transaction") else nullcontext()
    try:
        with savepoint:
            if storage_ready(connection):
                record_snapshot_findings(connection, test_run_id, observations)
    except psycopg.Error:
        pass


def index_missing_snapshot_findings(
    connection: Any,
    *,
    load_observations: Callable[[Mapping[str, Any]], list[dict[str, Any]]],
    unavailable_errors: tuple[type[BaseException], ...],
    transient_errors: tuple[type[BaseException], ...],
    limit: int = FINDINGS_INDEX_BATCH,
    clock: Callable[[], float] = time.monotonic,
    budget_seconds: float = FINDINGS_INDEX_TIME_BUDGET_SECONDS,
) -> dict[str, int]:
    """Index each control's latest snapshot written before the finding index existed."""

    counts = {"indexed": 0, "unavailable": 0, "deferred": 0}
    if not storage_ready(connection):
        return counts
    started = clock()
    rows = connection.execute(
        """
        SELECT latest.test_run_id, latest.storage_reference, latest.storage_version_id, latest.sha256
        FROM (
            SELECT DISTINCT ON (snapshot.instance_control_id)
                   snapshot.test_run_id, snapshot.collected_at, version.storage_reference,
                   version.metadata->>'storage_version_id' AS storage_version_id, version.sha256
            FROM testing.live_verification_snapshots AS snapshot
            JOIN evidence.evidence_versions AS version ON version.id = snapshot.evidence_version_id
            ORDER BY snapshot.instance_control_id, snapshot.collected_at DESC, snapshot.test_run_id DESC
        ) AS latest
        WHERE NOT EXISTS (
            SELECT 1 FROM testing.live_verification_snapshot_finding_scans AS scan
            WHERE scan.test_run_id = latest.test_run_id
        )
        ORDER BY latest.collected_at DESC, latest.test_run_id DESC
        LIMIT %s
        """,
        (limit,),
    ).fetchall()
    for row in rows:
        if clock() - started >= budget_seconds:
            counts["deferred"] += 1
            continue
        try:
            observations: list[dict[str, Any]] | None = load_observations(row)
            status = "indexed"
        except unavailable_errors:
            observations, status = None, "unavailable"
        except transient_errors:
            counts["deferred"] += 1
            continue
        record_snapshot_findings(connection, row["test_run_id"], observations, status=status)
        counts[status] += 1
    return counts
