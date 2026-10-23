"""Materialize due live Test & Review checks as immutable evidence snapshots.

The UI's verification GET remains read-only.  This module is called by the
separate scheduled worker so opening a tab never creates audit evidence or
changes the next test date.
"""

from __future__ import annotations

from calendar import monthrange
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import time
from typing import Any, Callable, Mapping, Sequence

from botocore.exceptions import BotoCoreError, ClientError
import psycopg

from gapzero import ids, storage
from gapzero.verification.connector_contract import normalize_observations
from gapzero.verification import findings, live


Connection = psycopg.Connection[dict[str, Any]]
InstanceCollect = Callable[[str, str], list[dict[str, Any]]]
InstanceMode = Callable[[str, str], str | None]
SourceEvidenceVersions = Mapping[tuple[str, str], Sequence[str]]
SourceEvidenceErrors = Mapping[tuple[str, str], str]
SYSTEM_ACTOR_ID = "010000000000"
SNAPSHOT_DEFINITION_TITLE = "자동 Test & Review 스냅샷"
SNAPSHOT_SCHEMA = "gapzero.live-verification-snapshot/v2"
LEGACY_SNAPSHOT_SCHEMA = "gapzero.live-verification-snapshot/v1"
# ``event_driven`` controls are triggered by their owning workflow, not by the
# snapshot timer.  Weekly is an actual periodic cadence in the published
# Test & Review plan (for example the full Trivy secret scan).
VALID_FREQUENCIES = {"daily", "weekly", "monthly", "quarterly", "semiannual", "annual"}
OBSERVATION_FIELDS = ("source", "target", "reference", "observed_at", "judgment", "summary")
# A connector reports ``unconnected`` when it could not use its server-side
# settings at collection time (for CON-C-01: "CONTINUITY_EXPECTED_ASSETS 설정이
# 없습니다").  Waiting a full cycle after an operator adds them leaves the
# control on that stale result for a day or longer, so such controls are
# re-collected by later worker runs.  A new snapshot is written only when the
# outcome actually changed; it then starts the next regular cycle like a
# scheduled run.  Retries run after every due snapshot, in a rotating order,
# and stop at a count and a wall-clock budget so the worker's single
# transaction stays short.
SETUP_RETRY_CONNECTION_STATE = "unconnected"
SETUP_RETRY_TRIGGER = "setup_retry"
# An Issue's retest re-runs the existing verification on request; like a
# manual save it is not a scheduled cycle and does not move the next test date.
RETEST_TRIGGER = "retest"
# A deployment that changes a control's published criteria (or its logic
# revision) leaves the stored result answering the old question until the
# next cycle, which can be a month away.  After the regular work is committed,
# the worker re-collects such controls under the current criteria in a
# separate transaction, within a count and a deadline measured from the
# worker's start (the systemd unit stops it after 10 minutes), so a release
# that touches many controls is spread over several runs.  Like a setup
# retry, the new snapshot starts the next regular cycle.  Snapshots written
# before the basis was recorded count as changed.
CRITERIA_CHANGE_TRIGGER = "criteria_change"
JUDGMENT_BASIS_METADATA_KEY = "judgment_basis"
MAX_CRITERIA_RECOLLECTIONS_PER_RUN = 10
CRITERIA_RECOLLECTION_DEADLINE_SECONDS = 300.0
MAX_SETUP_RETRIES_PER_RUN = 20
SETUP_RETRY_TIME_BUDGET_SECONDS = 120.0
UNCONNECTED_COUNT_METADATA_KEY = "unconnected_observation_count"
# Older snapshots are indexed by connector source in bounded batches by the
# worker (see :func:`index_missing_snapshot_sources`).
SOURCE_INDEX_BATCH = 100
SOURCE_INDEX_TIME_BUDGET_SECONDS = 30.0
SOURCE_NAME_LIMIT = 200
_MISSING_OBJECT_CODES = {"NoSuchKey", "NoSuchVersion", "404", "NotFound"}


class StoredSnapshotUnavailable(ValueError):
    """The stored object is missing, fails its digest check or is not a snapshot."""


@dataclass(frozen=True)
class ScheduledControl:
    id: str
    instance_id: str
    common_control_id: str
    control_key: str
    title: str
    frequency: str
    created_at: datetime


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def add_months(value: datetime, months: int) -> datetime:
    """Advance a test cycle by calendar months, preserving its scheduled clock time."""

    month_index = value.month - 1 + months
    year, month = value.year + month_index // 12, month_index % 12 + 1
    return value.replace(year=year, month=month, day=min(value.day, monthrange(year, month)[1]))


def next_scheduled_at(frequency: str, latest: datetime | None) -> datetime | None:
    if latest is None:
        return None
    if frequency == "daily":
        return latest + timedelta(days=1)
    if frequency == "weekly":
        return latest + timedelta(days=7)
    months = {"monthly": 1, "quarterly": 3, "semiannual": 6, "annual": 12}.get(frequency)
    return add_months(latest, months) if months else None


def judgment_for(observations: list[dict[str, str]]) -> str:
    judgments = {item["judgment"] for item in observations}
    if "failed" in judgments:
        return "failed"
    if judgments == {"passed"}:
        return "passed"
    return "inconclusive"


def _safe_observations(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize provider observations without inventing provider evidence.

    An empty collection is represented by the snapshot envelope itself.  Its
    aggregate judgment is inconclusive, but it must not acquire a fabricated
    provider row or a made-up source reference.
    """

    return normalize_observations(raw)


def observations_from_snapshot(payload: object) -> list[dict[str, Any]]:
    """Read v1 and v2 snapshots; v1 observations simply lack v2 extras."""

    if not isinstance(payload, dict) or payload.get("schema_version") not in {LEGACY_SNAPSHOT_SCHEMA, SNAPSHOT_SCHEMA}:
        return []
    raw = payload.get("live_observations")
    return normalize_observations(raw) if isinstance(raw, list) else []


def latest_stored_observations(connection: Connection, control_id: str) -> tuple[list[dict[str, Any]], str]:
    """Read the newest immutable snapshot's observations from evidence storage.

    Returns ``(observations, state)`` where state is ``available``,
    ``pending`` (no snapshot yet) or ``unavailable`` (object missing, digest
    mismatch or unreadable payload).  No provider is contacted.
    """

    row = connection.execute(
        """
        SELECT version.storage_reference,
               version.metadata->>'storage_version_id' AS storage_version_id,
               version.sha256
        FROM testing.live_verification_snapshots AS snapshot
        JOIN evidence.evidence_versions AS version ON version.id = snapshot.evidence_version_id
        WHERE snapshot.instance_control_id = %s
          AND version.storage_reference IS NOT NULL
          AND version.content_status = 'available'
        ORDER BY snapshot.collected_at DESC, snapshot.test_run_id DESC
        LIMIT 1
        """,
        (control_id,),
    ).fetchone()
    if row is None:
        return [], "pending"

    try:
        observations = stored_snapshot_observations(row)
    except (OSError, ValueError, KeyError, TypeError, BotoCoreError, ClientError):
        return [], "unavailable"
    return observations, "available"


def stored_snapshot_observations(row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Read one stored snapshot object and verify it against its recorded SHA-256.

    ``row`` carries ``storage_reference``, ``storage_version_id`` and
    ``sha256``.  A missing object, digest mismatch or non-snapshot payload
    raises :class:`StoredSnapshotUnavailable`; storage transport errors are
    raised unchanged so a caller can retry them later.
    """

    digest = row.get("sha256")
    if not row.get("storage_reference") or not isinstance(digest, str) or not digest.startswith("sha256:"):
        raise StoredSnapshotUnavailable("snapshot has no stored object or recorded digest")
    try:
        raw = storage.get_bytes(row["storage_reference"], version_id=row.get("storage_version_id"))
    except ClientError as error:
        if str(error.response.get("Error", {}).get("Code", "")) in _MISSING_OBJECT_CODES:
            raise StoredSnapshotUnavailable("stored snapshot object is missing") from error
        raise
    except ValueError as error:  # larger than a snapshot can be
        raise StoredSnapshotUnavailable(str(error)) from error
    if sha256(raw).hexdigest() != digest.removeprefix("sha256:"):
        raise StoredSnapshotUnavailable("stored snapshot does not match its recorded SHA-256")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise StoredSnapshotUnavailable("stored snapshot is not JSON") from error
    if not isinstance(payload, dict) or payload.get("schema_version") not in {LEGACY_SNAPSHOT_SCHEMA, SNAPSHOT_SCHEMA}:
        raise StoredSnapshotUnavailable("stored object is not a Test & Review snapshot")
    return observations_from_snapshot(payload)


def source_summaries(observations: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Group a snapshot's observations by connector source, one row per source."""

    groups: dict[str, list[Mapping[str, Any]]] = {}
    for item in observations:
        source = item.get("source")
        if isinstance(source, str) and source.strip():
            groups.setdefault(source.strip()[:SOURCE_NAME_LIMIT], []).append(item)
    return [
        {
            "source": source,
            "judgment": judgment_for(items),  # type: ignore[arg-type]
            "observation_count": len(items),
            "unconnected_count": sum(item.get("connection_state") == SETUP_RETRY_CONNECTION_STATE for item in items),
        }
        for source, items in sorted(groups.items())
    ]


def record_snapshot_sources(
    connection: Connection,
    test_run_id: str,
    observations: Sequence[Mapping[str, Any]] | None,
    *,
    status: str = "indexed",
) -> int:
    """Append the source index of one snapshot (``observations`` None: unavailable)."""

    connection.execute(
        "INSERT INTO testing.live_verification_snapshot_source_scans (test_run_id, status) VALUES (%s, %s)",
        (test_run_id, status),
    )
    summaries = source_summaries(observations or [])
    for summary in summaries:
        connection.execute(
            """
            INSERT INTO testing.live_verification_snapshot_sources
                (test_run_id, source, judgment, observation_count, unconnected_count)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (test_run_id, summary["source"], summary["judgment"], summary["observation_count"], summary["unconnected_count"]),
        )
    return len(summaries)


def index_missing_snapshot_sources(
    connection: Connection,
    *,
    limit: int = SOURCE_INDEX_BATCH,
    clock: Callable[[], float] = time.monotonic,
    budget_seconds: float = SOURCE_INDEX_TIME_BUDGET_SECONDS,
) -> dict[str, int]:
    """Index each control's latest snapshot that predates the source index.

    Only the latest snapshot per control is read: it is what 사내 관리 shows.
    New snapshots are indexed when they are written, so this converges after a
    few worker runs.  A storage transport error leaves the snapshot for a later
    run; a missing or tampered object is recorded as ``unavailable``.
    """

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
            SELECT 1 FROM testing.live_verification_snapshot_source_scans AS scan
            WHERE scan.test_run_id = latest.test_run_id
        )
        ORDER BY latest.collected_at DESC, latest.test_run_id DESC
        LIMIT %s
        """,
        (limit,),
    ).fetchall()
    counts = {"indexed": 0, "unavailable": 0, "deferred": 0}
    for row in rows:
        if clock() - started >= budget_seconds:
            counts["deferred"] += 1
            continue
        try:
            observations: list[dict[str, Any]] | None = stored_snapshot_observations(row)
            status = "indexed"
        except StoredSnapshotUnavailable:
            observations, status = None, "unavailable"
        except (OSError, BotoCoreError, ClientError):
            counts["deferred"] += 1
            continue
        record_snapshot_sources(connection, row["test_run_id"], observations, status=status)
        counts[status] += 1
    return counts


def _outcome_signature(observations: Sequence[Mapping[str, Any]]) -> tuple[tuple[str, ...], ...]:
    """What a re-collection must change before it is worth a new snapshot.

    Connected observations compare by judgment only, so a provider summary
    that embeds a count or a time does not create a snapshot on every worker
    run.  Setup and availability messages are part of the outcome: replacing
    one missing setting with another is a change the operator must see.
    """

    def text(value: Any) -> str:
        return value if isinstance(value, str) else ""

    return tuple(sorted(
        (
            text(item.get("source")), text(item.get("target")), text(item.get("reference")),
            text(item.get("judgment")), text(item.get("connection_state")),
            text(item.get("summary")) if item.get("connection_state") in {"unconnected", "unavailable"} else "",
        )
        for item in observations
    ))


def _latest_completed_at(connection: Connection, control_id: str) -> datetime | None:
    row = connection.execute(
        """
        SELECT snapshot.collected_at
        FROM testing.live_verification_snapshots AS snapshot
        JOIN evidence.evidence_versions AS evidence
          ON evidence.id = snapshot.evidence_version_id
        WHERE snapshot.instance_control_id = %s
          AND evidence.metadata ->> 'collection_trigger' IN ('initial', 'scheduled', 'setup_retry', 'criteria_change')
        ORDER BY snapshot.collected_at DESC, snapshot.test_run_id DESC
        LIMIT 1
        """,
        (control_id,),
    ).fetchone()
    return row["collected_at"] if row else None


def _ensure_definition(connection: Connection, control: ScheduledControl) -> int:
    # testing.test_definitions allows exactly one active definition per common
    # control (one_active_test_definition_per_common_control).  A snapshot is
    # therefore recorded against that definition's latest revision whatever its
    # title; a dedicated snapshot definition is created only when none exists.
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"live-verification-definition:{control.common_control_id}",))
    row = connection.execute(
        """
        SELECT revision.id
        FROM testing.test_definitions AS definition
        JOIN testing.test_definition_revisions AS revision ON revision.test_definition_id = definition.id
        WHERE definition.common_control_id = %s
          AND definition.status = 'active'
        ORDER BY revision.revision_no DESC, revision.id DESC
        LIMIT 1
        """,
        (control.common_control_id,),
    ).fetchone()
    if row:
        return row["id"]

    active = connection.execute(
        "SELECT id FROM testing.test_definitions WHERE common_control_id = %s AND status = 'active' LIMIT 1",
        (control.common_control_id,),
    ).fetchone()
    if active is not None:
        definition_id = active["id"]
    else:
        definition_id = ids.next_id(connection, ids.TEST_DEFINITION)
        connection.execute(
            """INSERT INTO testing.test_definitions (id, common_control_id, title)
               VALUES (%s, %s, %s)""",
            (definition_id, control.common_control_id, SNAPSHOT_DEFINITION_TITLE),
        )
    revision = connection.execute(
        """
        INSERT INTO testing.test_definition_revisions
            (test_definition_id, revision_no, description, method, sample, pass_criteria)
        VALUES (%s, 1, %s, %s, %s, %s)
        RETURNING id
        """,
        (
            definition_id,
            f"{control.title}의 연결된 보안 제공자 관측값을 고정 증적으로 보관합니다.",
            "주기 실행 API 조회 및 JSON 스냅샷 보관",
            "현재 접근 가능한 대상 전체",
            "실패가 없고, 수집 불가 또는 권한 거부가 없는 경우 통과",
        ),
    ).fetchone()
    return revision["id"]


def _ensure_published_definition(connection: Connection, control: ScheduledControl) -> None:
    """Give a rule-judged control a published Test & Review definition if it has none.

    Manual checklist results and retests are recorded against the published
    (non-snapshot) definition.  A control that only now received a ledger rule
    may never have had one in production, so a neutral manual_upload template
    is created once; the instance's effective mode comes from the snapshot.
    """

    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"live-verification-definition:{control.common_control_id}",))
    existing = connection.execute(
        """
        SELECT definition.id, definition.title,
               EXISTS (SELECT 1 FROM testing.test_definition_revisions AS revision
                       WHERE revision.test_definition_id = definition.id) AS has_revision
        FROM testing.test_definitions AS definition
        WHERE definition.common_control_id = %s AND definition.status = 'active'
        LIMIT 1
        """,
        (control.common_control_id,),
    ).fetchone()
    published_title = f"{control.control_key} · {control.title}"
    if existing is not None:
        # Only one active definition is allowed per control.  A connector-only
        # snapshot definition becomes the published one so checklists and
        # retests (which ignore the snapshot title) can use it.
        if existing["title"] == SNAPSHOT_DEFINITION_TITLE:
            connection.execute("UPDATE testing.test_definitions SET title = %s WHERE id = %s", (published_title, existing["id"]))
        if existing["has_revision"]:
            return
        definition_id = existing["id"]
    else:
        definition_id = ids.next_id(connection, ids.TEST_DEFINITION)
        connection.execute(
            "INSERT INTO testing.test_definitions (id, common_control_id, title) VALUES (%s, %s, %s)",
            (definition_id, control.common_control_id, published_title),
        )
    connection.execute(
        """
        INSERT INTO testing.test_definition_revisions
            (test_definition_id, revision_no, description, method, sample, pass_criteria, collection_mode, manual_checklist)
        VALUES (%s, 1, %s, %s, %s, %s, 'manual_upload', '[]'::jsonb)
        """,
        (
            definition_id,
            "관리대장·문서 판정 규칙(sheet_rules)을 적용한 기본 재시험 템플릿.",
            "관리대장 자동 판정 + 필요 시 수동 증적 검토",
            "현재 접근 가능한 대상 전체",
            "항목별 PASS/FAIL 기준은 검증 기획 산출물의 상세 기준과 sheet_rules를 따른다.",
        ),
    )


def effective_collection_mode(connection: Connection, instance_control_id: str, published: str | None) -> str | None:
    """Collection mode for one instance control: its latest rule snapshot wins over the published one."""

    row = connection.execute(
        """
        SELECT version.metadata->>'instance_collection_mode' AS mode
        FROM testing.live_verification_snapshots AS snapshot
        JOIN evidence.evidence_versions AS version ON version.id = snapshot.evidence_version_id
        WHERE snapshot.instance_control_id = %s
        ORDER BY snapshot.collected_at DESC, snapshot.test_run_id DESC
        LIMIT 1
        """,
        (instance_control_id,),
    ).fetchone()
    mode = row["mode"] if row else None
    return mode if mode in {"automated_collection", "hybrid_collection"} else published


def _asset(connection: Connection, control: ScheduledControl) -> tuple[str, int]:
    asset_key = f"LIVE-VERIFICATION-{control.id}"
    row = connection.execute(
        "SELECT id FROM evidence.evidence_assets WHERE asset_key = %s",
        (asset_key,),
    ).fetchone()
    if row is None:
        asset_id = ids.next_id(connection, ids.EVIDENCE_ASSET)
        connection.execute(
            """
            INSERT INTO evidence.evidence_assets
                (id, asset_key, owner_instance_id, owner_id, title, media_type, source_type, classification)
            VALUES (%s, %s, %s, %s, %s, 'application/json', 'connector', 'internal')
            """,
            (asset_id, asset_key, control.instance_id, SYSTEM_ACTOR_ID, f"{control.control_key} 자동 Test & Review 스냅샷"),
        )
    else:
        asset_id = row["id"]
    version = connection.execute(
        "SELECT COALESCE(max(version_no), 0) AS version_no FROM evidence.evidence_versions WHERE evidence_asset_id = %s",
        (asset_id,),
    ).fetchone()
    return asset_id, int(version["version_no"])


def _ensure_rolling_link(connection: Connection, control: ScheduledControl, asset_id: str) -> None:
    linked = connection.execute(
        """
        SELECT 1 FROM evidence.control_evidence_links
        WHERE instance_control_id = %s AND evidence_asset_id = %s AND unlinked_at IS NULL
        """,
        (control.id, asset_id),
    ).fetchone()
    if linked is None:
        connection.execute(
            """
            INSERT INTO evidence.control_evidence_links
                (id, instance_control_id, evidence_asset_id, link_mode, purpose, linked_by)
            VALUES (%s, %s, %s, 'rolling', 'live_verification_snapshot', %s)
            """,
            (ids.next_id(connection, ids.EVIDENCE_LINK), control.id, asset_id, SYSTEM_ACTOR_ID),
        )


def materialize_control_if_due(
    connection: Connection,
    control: ScheduledControl,
    *,
    collected_at: datetime,
    collect: Callable[[str], list[dict[str, Any]]] = live.collect,
    instance_collect: InstanceCollect | None = None,
    instance_mode: InstanceMode | None = None,
    source_evidence_versions: SourceEvidenceVersions | None = None,
    source_evidence_errors: SourceEvidenceErrors | None = None,
) -> dict[str, Any] | None:
    """Collect and persist exactly one due cycle for a control.

    The per-control advisory lock makes retrying the worker safe.  It is held
    before the provider is contacted, so parallel workers cannot collect and
    create two versions for one scheduled cycle.
    """

    if control.frequency not in VALID_FREQUENCIES:
        return None
    collected_at = collected_at.astimezone(timezone.utc)
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"live-verification-snapshot:{control.id}",))
    baseline = _latest_completed_at(connection, control.id) or control.created_at
    scheduled_for = next_scheduled_at(control.frequency, baseline)
    if scheduled_for is None or collected_at < scheduled_for:
        return None

    return _materialize(
        connection,
        control,
        collected_at=collected_at,
        scheduled_for=scheduled_for,
        trigger="scheduled",
        requested_by=SYSTEM_ACTOR_ID,
        collect=collect,
        instance_collect=instance_collect,
        instance_mode=instance_mode,
        source_evidence_versions=source_evidence_versions,
        source_evidence_errors=source_evidence_errors,
    )


def materialize_control_now(
    connection: Connection,
    control: ScheduledControl,
    *,
    collected_at: datetime | None = None,
    requested_by: str | None = None,
    collect: Callable[[str], list[dict[str, Any]]] = live.collect,
    instance_collect: InstanceCollect | None = None,
    instance_mode: InstanceMode | None = None,
    source_evidence_versions: SourceEvidenceVersions | None = None,
    source_evidence_errors: SourceEvidenceErrors | None = None,
) -> dict[str, Any]:
    """Persist one explicit, user-requested live verification result.

    This is intentionally separate from the read-only verification GET.  A
    user can turn a current provider observation into immutable evidence and a
    Test Run without waiting for the scheduled worker.  The resulting failed
    Test Run is what drives the existing verification-alert workflow.
    """

    at = (collected_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"live-verification-snapshot:{control.id}",))
    return _materialize(
        connection,
        control,
        collected_at=at,
        scheduled_for=at,
        trigger="manual",
        requested_by=requested_by or SYSTEM_ACTOR_ID,
        collect=collect,
        instance_collect=instance_collect,
        instance_mode=instance_mode,
        source_evidence_versions=source_evidence_versions,
        source_evidence_errors=source_evidence_errors,
    )


def materialize_for_retest(
    connection: Connection,
    control: ScheduledControl,
    *,
    collected_at: datetime | None = None,
    requested_by: str,
    source_evidence_versions: SourceEvidenceVersions | None = None,
    source_evidence_errors: SourceEvidenceErrors | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Run the control's existing live verification once more for an Issue retest.

    This is the same collection and immutable snapshot as an explicit save
    (:func:`materialize_control_now`), recorded with the ``retest`` trigger.
    It does not move the scheduled cycle.  The normalized observations are
    returned with the receipt so the retest can state what was found.  The
    receipt also carries ``storage_reference`` so a caller whose transaction
    later rolls back can delete the stored object.
    """

    at = (collected_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"live-verification-snapshot:{control.id}",))
    collected = _collect_observations(
        connection,
        control,
        collected_at=at,
        collect=live.collect,
        source_evidence_versions=source_evidence_versions,
        source_evidence_errors=source_evidence_errors,
    )
    result = _materialize(
        connection,
        control,
        collected_at=at,
        scheduled_for=at,
        trigger=RETEST_TRIGGER,
        requested_by=requested_by,
        collect=live.collect,
        collected=collected,
    )
    return {**result, "storage_reference": snapshot_object_key(control.id, result["evidence_version_id"])}, collected[0]


def materialize_initial_snapshot_if_missing(
    connection: Connection,
    control: ScheduledControl,
    *,
    collected_at: datetime,
    collect: Callable[[str], list[dict[str, Any]]] = live.collect,
    instance_collect: InstanceCollect | None = None,
    instance_mode: InstanceMode | None = None,
    source_evidence_versions: SourceEvidenceVersions | None = None,
    source_evidence_errors: SourceEvidenceErrors | None = None,
) -> dict[str, Any] | None:
    """Create exactly one automatic baseline for a newly connected control.

    A scheduled control can have a recent Test Run for another evidence path
    while never having saved a connector observation.  Waiting until that
    unrelated cycle becomes due leaves the Test & Review screen permanently
    empty after a connector is first deployed.  The snapshot table, not the
    Test Run table, is the authoritative marker for this initial collection.
    """

    at = collected_at.astimezone(timezone.utc)
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"live-verification-snapshot:{control.id}",))
    existing = connection.execute(
        "SELECT 1 FROM testing.live_verification_snapshots WHERE instance_control_id = %s LIMIT 1",
        (control.id,),
    ).fetchone()
    if existing is not None:
        return None
    return _materialize(
        connection,
        control,
        collected_at=at,
        scheduled_for=at,
        trigger="initial",
        requested_by=SYSTEM_ACTOR_ID,
        collect=collect,
        instance_collect=instance_collect,
        instance_mode=instance_mode,
        source_evidence_versions=source_evidence_versions,
        source_evidence_errors=source_evidence_errors,
    )


def pending_setup_observations(
    connection: Connection,
    control: ScheduledControl,
    *,
    at: datetime | None = None,
) -> list[dict[str, Any]] | None:
    """Return the latest snapshot's observations when it is waiting on setup.

    ``None`` means the latest snapshot is complete (or unreadable), so the
    control simply waits for its next scheduled cycle.  The evidence object is
    read only when the database cannot already rule a retry out: a passed run
    holds no ``unconnected`` observation, and newer snapshots record how many
    they hold.  A snapshot dated after ``at`` is left alone.
    """

    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"live-verification-snapshot:{control.id}",))
    latest = connection.execute(
        """
        SELECT run.status, snapshot.collected_at,
               version.metadata->>'unconnected_observation_count' AS unconnected_observation_count
        FROM testing.live_verification_snapshots AS snapshot
        JOIN testing.test_runs AS run ON run.id = snapshot.test_run_id
        JOIN evidence.evidence_versions AS version ON version.id = snapshot.evidence_version_id
        WHERE snapshot.instance_control_id = %s
        ORDER BY snapshot.collected_at DESC, snapshot.test_run_id DESC
        LIMIT 1
        """,
        (control.id,),
    ).fetchone()
    if latest is None or latest["status"] == "passed":
        return None
    collected_at = latest.get("collected_at")
    if at is not None and isinstance(collected_at, datetime) and collected_at > at:
        return None
    if latest.get(UNCONNECTED_COUNT_METADATA_KEY) == "0":
        return None
    observations, state = latest_stored_observations(connection, control.id)
    if state != "available":
        return None
    if not any(item.get("connection_state") == SETUP_RETRY_CONNECTION_STATE for item in observations):
        return None
    return observations


def materialize_setup_retry(
    connection: Connection,
    control: ScheduledControl,
    stored: list[dict[str, Any]],
    *,
    collected_at: datetime,
    collect: Callable[[str], list[dict[str, Any]]] = live.collect,
    instance_collect: InstanceCollect | None = None,
    instance_mode: InstanceMode | None = None,
    source_evidence_versions: SourceEvidenceVersions | None = None,
    source_evidence_errors: SourceEvidenceErrors | None = None,
) -> dict[str, Any] | None:
    """Re-collect a control whose last snapshot lacked connector settings.

    The new snapshot is written only when the outcome differs from ``stored``
    (for example the setting now exists and the backup check passed).  It is
    recorded as ``setup_retry`` and, like a scheduled run, starts the next
    regular cycle, so the screen's next test date matches the worker.  An
    unchanged outcome is still written, as ``criteria_change``, when the
    stored snapshot predates the current criteria: the worker skips the
    criteria re-collection for a control it retried in the same run.
    """

    at = collected_at.astimezone(timezone.utc)
    collected = _collect_observations(
        connection,
        control,
        collected_at=at,
        collect=collect,
        instance_collect=instance_collect,
        source_evidence_versions=source_evidence_versions,
        source_evidence_errors=source_evidence_errors,
    )
    trigger = SETUP_RETRY_TRIGGER
    if _outcome_signature(collected[0]) == _outcome_signature(stored):
        current = live.judgment_basis(control.control_key)
        if current is None or latest_judgment_basis(connection, control.id) == (True, current):
            return None
        trigger = CRITERIA_CHANGE_TRIGGER
    return _materialize(
        connection,
        control,
        collected_at=at,
        scheduled_for=at,
        trigger=trigger,
        requested_by=SYSTEM_ACTOR_ID,
        collect=collect,
        instance_collect=instance_collect,
        instance_mode=instance_mode,
        collected=collected,
    )


def latest_judgment_basis(connection: Connection, control_id: str) -> tuple[bool, str | None]:
    """``(has_snapshot, basis)`` of the newest snapshot, whatever triggered it."""

    row = connection.execute(
        """
        SELECT version.metadata->>'judgment_basis' AS judgment_basis
        FROM testing.live_verification_snapshots AS snapshot
        JOIN evidence.evidence_versions AS version ON version.id = snapshot.evidence_version_id
        WHERE snapshot.instance_control_id = %s
        ORDER BY snapshot.collected_at DESC, snapshot.test_run_id DESC
        LIMIT 1
        """,
        (control_id,),
    ).fetchone()
    if row is None:
        return False, None
    basis = row.get("judgment_basis")
    return True, basis if isinstance(basis, str) and basis else None


def live_observation_basis(connection: Connection, control_id: str, control_key: str) -> str:
    """Whether the latest snapshot was judged under the current criteria.

    ``current``, ``outdated`` (the criteria changed after it was taken; the
    worker re-collects a scheduled control, others wait for a manual save) or
    ``unknown`` (no snapshot, or the control has no published live criteria).
    """

    current = live.judgment_basis(control_key)
    if current is None:
        return "unknown"
    exists, stored = latest_judgment_basis(connection, control_id)
    if not exists:
        return "unknown"
    return "current" if stored == current else "outdated"


def materialize_criteria_change(
    connection: Connection,
    control: ScheduledControl,
    *,
    collected_at: datetime,
    collect: Callable[[str], list[dict[str, Any]]] = live.collect,
    instance_collect: InstanceCollect | None = None,
    instance_mode: InstanceMode | None = None,
    source_evidence_versions: SourceEvidenceVersions | None = None,
    source_evidence_errors: SourceEvidenceErrors | None = None,
) -> dict[str, Any] | None:
    """Re-collect a control whose latest snapshot predates its current criteria.

    The snapshot is written even when the outcome is unchanged: the stored
    one answered a different question, and the new one records the basis so
    the control is not re-collected again.
    """

    at = collected_at.astimezone(timezone.utc)
    current = live.judgment_basis(control.control_key)
    if current is None:
        return None
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"live-verification-snapshot:{control.id}",))
    exists, stored = latest_judgment_basis(connection, control.id)
    if not exists or stored == current:
        return None
    newer = connection.execute(
        "SELECT 1 FROM testing.live_verification_snapshots WHERE instance_control_id = %s AND collected_at > %s LIMIT 1",
        (control.id, at),
    ).fetchone()
    if newer is not None:
        # A snapshot dated after this run (a manual save during the run, or a
        # backfill with --at) is the one the screen shows; one written now
        # would sort behind it and leave the control outdated.
        return None
    return _materialize(
        connection,
        control,
        collected_at=at,
        scheduled_for=at,
        trigger=CRITERIA_CHANGE_TRIGGER,
        requested_by=SYSTEM_ACTOR_ID,
        collect=collect,
        instance_collect=instance_collect,
        instance_mode=instance_mode,
        source_evidence_versions=source_evidence_versions,
        source_evidence_errors=source_evidence_errors,
    )


def _materialize(
    connection: Connection,
    control: ScheduledControl,
    *,
    collected_at: datetime,
    scheduled_for: datetime,
    trigger: str,
    requested_by: str,
    collect: Callable[[str], list[dict[str, Any]]],
    instance_collect: InstanceCollect | None = None,
    instance_mode: InstanceMode | None = None,
    source_evidence_versions: SourceEvidenceVersions | None = None,
    source_evidence_errors: SourceEvidenceErrors | None = None,
    collected: tuple[list[dict[str, Any]], tuple[str, ...]] | None = None,
) -> dict[str, Any]:
    """Write one immutable provider snapshot after the caller chose its cycle.

    ``collected`` carries observations the caller already gathered with
    :func:`_collect_observations` (a setup retry compares them before
    deciding to write); otherwise the providers are contacted here.
    """

    observations, source_version_ids = collected if collected is not None else _collect_observations(
        connection,
        control,
        collected_at=collected_at,
        collect=collect,
        instance_collect=instance_collect,
        source_evidence_versions=source_evidence_versions,
        source_evidence_errors=source_evidence_errors,
    )
    # The rules also declare how this one instance control is verified
    # (자동/하이브리드).  It is recorded on the snapshot instead of changing the
    # control-wide published definition, so other instances keep their mode.
    collection_mode = (instance_mode or live.instance_collection_mode)(control.control_key, control.instance_id)
    if collection_mode:
        _ensure_published_definition(connection, control)
    return _write_snapshot(
        connection,
        control,
        collected_at=collected_at,
        scheduled_for=scheduled_for,
        trigger=trigger,
        requested_by=requested_by,
        observations=observations,
        source_version_ids=source_version_ids,
        collection_mode=collection_mode,
        # A canary run skips the control-keyed providers, so its snapshot
        # does not show the control judged under the current criteria.
        record_basis=collect is not _skip_control_keyed_collectors or not live.COLLECTORS.get(control.control_key),
    )


def _collect_observations(
    connection: Connection,
    control: ScheduledControl,
    *,
    collected_at: datetime,
    collect: Callable[[str], list[dict[str, Any]]],
    instance_collect: InstanceCollect | None = None,
    source_evidence_versions: SourceEvidenceVersions | None = None,
    source_evidence_errors: SourceEvidenceErrors | None = None,
) -> tuple[list[dict[str, Any]], tuple[str, ...]]:
    """Contact the control's providers and return normalized observations."""

    # Control-keyed collectors apply to every instance; instance-scoped Drive
    # collectors apply only to their configured instance.
    by_instance = instance_collect if instance_collect is not None else live.collect_for_instance
    if control.control_key in live.tvm.ROLES:
        connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"manual-verification:{control.id}",))
    source_key = (control.control_key, control.instance_id)
    source_version_ids = tuple(sorted({value for value in (source_evidence_versions or {}).get(source_key, ()) if isinstance(value, str) and value}))
    if control.control_key in live.tvm.ROLES and instance_collect is None and source_version_ids:
        by_instance = lambda key, instance: live.tvm.collect_saved(connection, key, instance, source_version_ids, collected_at)
    control_rows = _safe_observations(collect(control.control_key))
    observations = _safe_observations([*control_rows, *by_instance(control.control_key, control.instance_id)])
    # A declared source that produced no row cannot leave the control passed.
    observations = _safe_observations([
        *observations,
        *live.source_contract_gaps(control.control_key, observations, control_observations=control_rows, observed_at=collected_at),
    ])
    if source_error := (source_evidence_errors or {}).get(source_key):
        observations = _safe_observations([
            *observations,
            {
                "source": "Google Drive",
                "target": "원본 증적",
                "reference": "evidence-sync",
                "observed_at": iso(collected_at),
                "judgment": "inconclusive",
                "summary": "판정 원본을 GRC Evidence Version으로 보관하지 못했습니다.",
            },
        ])
    return observations, source_version_ids


def snapshot_object_key(instance_control_id: str, evidence_version_id: str) -> str:
    """Object-storage key of one snapshot's JSON."""

    return f"evidence/{ids.TENANT}/live-verification/{instance_control_id}/{evidence_version_id}.json"


def _write_snapshot(
    connection: Connection,
    control: ScheduledControl,
    *,
    collected_at: datetime,
    scheduled_for: datetime,
    trigger: str,
    requested_by: str,
    observations: list[dict[str, Any]],
    source_version_ids: tuple[str, ...],
    collection_mode: str | None,
    record_basis: bool = True,
) -> dict[str, Any]:
    judgment = judgment_for(observations)
    basis = live.judgment_basis(control.control_key) if record_basis else None
    payload = {
        "schema_version": SNAPSHOT_SCHEMA,
        "instance_control_id": control.id,
        "control_key": control.control_key,
        "scheduled_for": iso(scheduled_for),
        "collected_at": iso(collected_at),
        "collection_trigger": trigger,
        "judgment": judgment,
        "live_observations": observations,
    }
    if basis:
        payload[JUDGMENT_BASIS_METADATA_KEY] = basis
    if source_version_ids:
        payload["source_evidence_version_ids"] = list(source_version_ids)
    if collection_mode:
        payload["instance_collection_mode"] = collection_mode
    source = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = sha256(source).hexdigest()
    revision_id = _ensure_definition(connection, control)
    asset_id, prior_version_no = _asset(connection, control)
    version_id = ids.next_id(connection, ids.EVIDENCE_VERSION)
    object_key = snapshot_object_key(control.id, version_id)
    filename = f"live-verification-{control.control_key}-{collected_at:%Y%m%dT%H%M%SZ}.json"

    stored = False
    try:
        storage_version_id = storage.put_bytes(object_key, source, digest, "application/json")
        stored = True
        metadata = {
            "original_filename": filename,
            "size_bytes": len(source),
            "storage_version_id": storage_version_id,
            "source_generated_at": iso(collected_at),
            "collected_at": iso(collected_at),
            "snapshot_kind": "live_verification",
            "snapshot_schema": SNAPSHOT_SCHEMA,
            "scheduled_for": iso(scheduled_for),
            "collection_trigger": trigger,
            "requested_by": requested_by,
            "control_key": control.control_key,
            "judgment": judgment,
            "observation_count": len(observations),
            UNCONNECTED_COUNT_METADATA_KEY: sum(
                item.get("connection_state") == SETUP_RETRY_CONNECTION_STATE for item in observations
            ),
        }
        if collection_mode:
            metadata["instance_collection_mode"] = collection_mode
        if basis:
            metadata[JUDGMENT_BASIS_METADATA_KEY] = basis
        connection.execute(
            """
            INSERT INTO evidence.evidence_versions
                (id, evidence_asset_id, version_no, storage_reference, sha256, content_status,
                 submitted_by, collected_by, submitted_at, metadata)
            VALUES (%s, %s, %s, %s, %s, 'available', %s, %s, %s, %s)
            """,
            (version_id, asset_id, prior_version_no + 1, object_key, f"sha256:{digest}", SYSTEM_ACTOR_ID,
             SYSTEM_ACTOR_ID, collected_at, json.dumps(metadata, ensure_ascii=False, sort_keys=True)),
        )
        _ensure_rolling_link(connection, control, asset_id)
        test_run_id = ids.next_id(connection, ids.TEST_RUN)
        trigger_label = {"manual": "수동 저장", RETEST_TRIGGER: "재시험", CRITERIA_CHANGE_TRIGGER: "판정 기준 변경 후 재수집"}.get(trigger, "자동 수집")
        summary = f"{trigger_label} Test & Review 스냅샷: {len(observations)}건 ({judgment})"
        connection.execute(
            """
            INSERT INTO testing.test_runs
                (id, instance_control_id, test_definition_revision_id, executed_by, status,
                 finding_summary, started_at, completed_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (test_run_id, control.id, revision_id, SYSTEM_ACTOR_ID, judgment, summary, collected_at, collected_at),
        )
        connection.execute(
            """INSERT INTO testing.test_run_evidence (test_run_id, evidence_version_id, purpose)
               VALUES (%s, %s, 'live_verification_snapshot')""",
            (test_run_id, version_id),
        )
        for source_version_id in source_version_ids:
            connection.execute(
                """INSERT INTO testing.test_run_evidence (test_run_id, evidence_version_id, purpose)
                   VALUES (%s, %s, 'source_document')""",
                (test_run_id, source_version_id),
            )
        connection.execute(
            """
            INSERT INTO testing.live_verification_snapshots
                (test_run_id, instance_control_id, evidence_version_id, scheduled_for, collected_at, snapshot_sha256)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (test_run_id, control.id, version_id, scheduled_for, collected_at, f"sha256:{digest}"),
        )
        _record_sources_quietly(connection, test_run_id, observations)
        connection.execute("INSERT INTO audit.audit_streams (instance_id) VALUES (%s) ON CONFLICT (instance_id) DO NOTHING", (control.instance_id,))
        connection.execute(
            """
            INSERT INTO audit.audit_events (audit_stream_id, actor_id, event_type, subject_type, subject_id, after_state)
            SELECT id, %s, 'verification.snapshot_collected', 'test_run', %s, %s
            FROM audit.audit_streams WHERE instance_id = %s
            """,
            (
                requested_by,
                test_run_id,
                json.dumps({
                    "evidence_version_id": version_id,
                    "judgment": judgment,
                    "scheduled_for": iso(scheduled_for),
                    "collection_trigger": trigger,
                    "source_evidence_version_ids": list(source_version_ids),
                }),
                control.instance_id,
            ),
        )
    except BaseException:
        if stored:
            try:
                storage.delete(object_key)
            except Exception:
                pass
        raise

    # ad_hoc/event_driven controls have no periodic cycle: a manual save is
    # still valid, it just has no next scheduled test.
    next_test_at = next_scheduled_at(control.frequency, collected_at)
    return {
        "instance_control_id": control.id,
        "test_run_id": test_run_id,
        "evidence_asset_id": asset_id,
        "evidence_version_id": version_id,
        "judgment": judgment,
        "source_evidence_version_ids": list(source_version_ids),
        "scheduled_for": iso(scheduled_for),
        "collected_at": iso(collected_at),
        "next_test_at": iso(next_test_at) if next_test_at is not None else None,
    }


def _record_sources_quietly(connection: Connection, test_run_id: str, observations: Sequence[Mapping[str, Any]]) -> None:
    """The source index is derived data: a failure must not lose the snapshot.

    The insert runs in its own savepoint; an unindexed snapshot is picked up
    by :func:`index_missing_snapshot_sources` on a later worker run.
    """

    savepoint = connection.transaction() if hasattr(connection, "transaction") else nullcontext()
    try:
        with savepoint:
            record_snapshot_sources(connection, test_run_id, observations)
    except psycopg.Error:
        pass
    # The finding index (0044) for 비서냥 길잡이: same rule, its own savepoint.
    findings.record_quietly(connection, test_run_id, observations)


def index_missing_snapshot_findings(connection: Connection, **options: Any) -> dict[str, int]:
    """Index the problem observations of each control's latest pre-0044 snapshot."""

    return findings.index_missing_snapshot_findings(
        connection,
        load_observations=stored_snapshot_observations,
        unavailable_errors=(StoredSnapshotUnavailable,),
        transient_errors=(OSError, BotoCoreError, ClientError),
        **options,
    )


def due_controls(
    connection: Connection,
    targets: set[tuple[str, str]] | None = None,
    all_active_controls: set[str] | None = None,
) -> list[ScheduledControl]:
    """Return control-keyed checks plus active Drive collector controls.

    Explicit legacy Drive pairs retain their exact scope.  A Drive check with
    ``scope: all_active_instances`` expands only where the database has both
    an active instance and its matching Instance Control.
    """

    rows = connection.execute(
        """
        SELECT control.id, control.instance_id, control.common_control_id, common.control_key,
               common.title, control.frequency, control.created_at
        FROM grc.instance_controls AS control
        JOIN catalog.common_controls AS common ON common.id = control.common_control_id
        WHERE common.control_key = ANY(%s) AND control.frequency = ANY(%s)
        ORDER BY control.id
        """,
        (list(live.COLLECTORS), sorted(VALID_FREQUENCIES)),
    ).fetchall()
    selected = {row["id"]: ScheduledControl(**row) for row in rows}
    pairs = live.instance_collector_targets() if targets is None else targets
    global_controls = live.all_active_instance_collector_controls() if all_active_controls is None else all_active_controls
    collector_keys = {key for key, _ in pairs} | global_controls
    if collector_keys:
        # Drive rules are collected daily unless the published cadence is an
        # actual periodic one (ad_hoc/event_driven controls are otherwise skipped).
        extra = connection.execute(
            """
            SELECT control.id, control.instance_id, control.common_control_id, common.control_key, common.title,
                   CASE WHEN control.frequency = ANY(%s) THEN control.frequency ELSE 'daily' END AS frequency,
                   control.created_at
            FROM grc.instance_controls AS control
            JOIN catalog.common_controls AS common ON common.id = control.common_control_id
            JOIN grc.instances AS instance ON instance.id = control.instance_id
            WHERE common.control_key = ANY(%s)
              AND instance.lifecycle_status = 'active'
            ORDER BY control.id
            """,
            (sorted(VALID_FREQUENCIES), sorted(collector_keys)),
        ).fetchall()
        for row in extra:
            # PostgreSQL applies the CASE expression above.  Normalize once
            # more at this boundary so an adapter/mocked row cannot re-enable
            # an ad-hoc or event-driven cadence and silently skip an
            # otherwise configured Drive collector.
            if row["frequency"] not in VALID_FREQUENCIES:
                row = {**row, "frequency": "daily"}
            applicable = (
                (row["control_key"], row["instance_id"]) in pairs
                or row["control_key"] in global_controls
            )
            if applicable and row["id"] not in selected:
                selected[row["id"]] = ScheduledControl(**row)
    return [selected[key] for key in sorted(selected)]


def run_due_snapshots(
    connection: Connection,
    *,
    collected_at: datetime | None = None,
    only_instance_rules: bool = False,
    instance_id: str | None = None,
    source_evidence_versions: SourceEvidenceVersions | None = None,
    source_evidence_errors: SourceEvidenceErrors | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> list[dict[str, Any]]:
    """Create a missing initial snapshot, then run currently due cycles once.

    Afterwards, controls that were not due but whose latest snapshot reported
    missing connector settings are re-collected (see
    :func:`materialize_setup_retry`), within a count and time budget.
    Controls judged under earlier criteria are handled afterwards, in the
    worker's next transaction, by :func:`run_criteria_recollections`.

    Each control runs in its own savepoint: one failing control is reported
    (``error``) without rolling back the snapshots of every other control.
    ``only_instance_rules`` restricts a local check to the configured Drive
    targets and skips control-keyed providers (no AWS or SaaS calls).
    Supplying ``instance_id`` narrows that mode to the matching Drive targets
    and also skips control-keyed providers.
    """

    started = clock()
    at = (collected_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    created: list[dict[str, Any]] = []
    canary = only_instance_rules or bool(instance_id)
    targets = live.instance_collector_targets() if canary else None
    global_controls = live.all_active_instance_collector_controls()
    if instance_id:
        targets = {pair for pair in (targets or set()) if pair[1] == instance_id}
    controls = (
        due_controls(connection, targets, global_controls)
        if targets is not None
        else due_controls(connection)
    )
    if canary:
        controls = [
            control for control in controls
            if (
                (control.control_key, control.instance_id) in (targets or set())
                or control.control_key in global_controls
            )
            and (instance_id is None or control.instance_id == instance_id)
        ]
    options: dict[str, Any] = {}
    if source_evidence_versions is not None:
        options["source_evidence_versions"] = source_evidence_versions
    if source_evidence_errors is not None:
        options["source_evidence_errors"] = source_evidence_errors
    if canary:
        options["collect"] = _skip_control_keyed_collectors
    not_due: list[ScheduledControl] = []
    for control in controls:
        savepoint = connection.transaction() if hasattr(connection, "transaction") else nullcontext()
        try:
            with savepoint:
                initial = materialize_initial_snapshot_if_missing(connection, control, collected_at=at, **options)
                if initial is not None:
                    created.append(initial)
                elif (scheduled := materialize_control_if_due(connection, control, collected_at=at, **options)) is not None:
                    created.append(scheduled)
                else:
                    not_due.append(control)
        except Exception as error:  # noqa: BLE001 - reported per control, never hides other controls
            created.append(_control_error(control, error))

    # A canary run never contacts control-keyed providers, so it cannot tell
    # whether missing settings have since been added.
    if canary:
        return created
    setup_retries = 0
    for control in setup_retry_order(not_due, at):
        if setup_retries >= MAX_SETUP_RETRIES_PER_RUN or clock() - started >= SETUP_RETRY_TIME_BUDGET_SECONDS:
            break
        savepoint = connection.transaction() if hasattr(connection, "transaction") else nullcontext()
        try:
            with savepoint:
                stored = pending_setup_observations(connection, control, at=at)
                if stored is None:
                    continue
                setup_retries += 1
                if (retried := materialize_setup_retry(connection, control, stored, collected_at=at, **options)) is not None:
                    created.append(retried)
        except Exception as error:  # noqa: BLE001 - reported per control, never hides other controls
            created.append(_control_error(control, error))

    return created


def run_criteria_recollections(
    connection: Connection,
    *,
    collected_at: datetime | None = None,
    started: float | None = None,
    source_evidence_versions: SourceEvidenceVersions | None = None,
    source_evidence_errors: SourceEvidenceErrors | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> list[dict[str, Any]]:
    """Re-collect scheduled controls whose latest snapshot predates the current criteria.

    The worker calls this in its own transaction after the regular cycles are
    committed, so a slow provider here can neither roll those back nor hold
    their per-control locks.  ``started`` is the worker's own start on
    ``clock``; no new collection starts after
    :data:`CRITERIA_RECOLLECTION_DEADLINE_SECONDS` from it, and at most
    :data:`MAX_CRITERIA_RECOLLECTIONS_PER_RUN` controls are collected, in the
    rotating setup-retry order so none is starved.  Controls the worker does
    not schedule (ad hoc or event driven) are left to their next manual save.
    """

    begin = clock() if started is None else started
    at = (collected_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    options: dict[str, Any] = {}
    if source_evidence_versions is not None:
        options["source_evidence_versions"] = source_evidence_versions
    if source_evidence_errors is not None:
        options["source_evidence_errors"] = source_evidence_errors
    created: list[dict[str, Any]] = []
    recollections = 0
    for control in setup_retry_order(due_controls(connection), at):
        if recollections >= MAX_CRITERIA_RECOLLECTIONS_PER_RUN or clock() - begin >= CRITERIA_RECOLLECTION_DEADLINE_SECONDS:
            break
        current = live.judgment_basis(control.control_key)
        if current is None:
            continue
        savepoint = connection.transaction() if hasattr(connection, "transaction") else nullcontext()
        try:
            with savepoint:
                exists, stored = latest_judgment_basis(connection, control.id)
                if not exists or stored == current:
                    continue
                recollections += 1
                if (recollected := materialize_criteria_change(connection, control, collected_at=at, **options)) is not None:
                    created.append(recollected)
        except Exception as error:  # noqa: BLE001 - reported per control, never hides other controls
            created.append(_control_error(control, error))
    return created


def _skip_control_keyed_collectors(_control_key: str) -> list[dict[str, Any]]:
    """A canary run's stand-in for the control-keyed providers it never contacts."""

    return []


def _control_error(control: ScheduledControl, error: Exception) -> dict[str, Any]:
    return {"instance_control_id": control.id, "control_key": control.control_key, "error": type(error).__name__, "detail": str(error)[:300]}


def setup_retry_order(controls: Sequence[ScheduledControl], at: datetime) -> list[ScheduledControl]:
    """Rotate the retry candidates every 15 minutes.

    The per-run budget could otherwise be spent on the same permanently
    unconfigured controls forever, starving a control later in id order.
    """

    if not controls:
        return []
    offset = int(at.timestamp() // 900) % len(controls)
    return [*controls[offset:], *controls[:offset]]
