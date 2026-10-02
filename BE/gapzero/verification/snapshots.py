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
from typing import Any, Callable

import psycopg

from gapzero import ids, storage
from gapzero.verification.connector_contract import normalize_observations
from gapzero.verification import live


Connection = psycopg.Connection[dict[str, Any]]
SYSTEM_ACTOR_ID = "010000000000"
SNAPSHOT_DEFINITION_TITLE = "자동 Test & Review 스냅샷"
SNAPSHOT_SCHEMA = "gapzero.live-verification-snapshot/v2"
LEGACY_SNAPSHOT_SCHEMA = "gapzero.live-verification-snapshot/v1"
# ``event_driven`` controls are triggered by their owning workflow, not by the
# snapshot timer.  Weekly is an actual periodic cadence in the published
# Test & Review plan (for example the full Trivy secret scan).
VALID_FREQUENCIES = {"daily", "weekly", "monthly", "quarterly", "semiannual", "annual"}
OBSERVATION_FIELDS = ("source", "target", "reference", "observed_at", "judgment", "summary")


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


def _latest_completed_at(connection: Connection, control_id: str) -> datetime | None:
    row = connection.execute(
        """
        SELECT completed_at
        FROM testing.test_runs
        WHERE instance_control_id = %s
          AND status IN ('passed', 'failed', 'inconclusive')
          AND completed_at IS NOT NULL
        ORDER BY completed_at DESC, id DESC
        LIMIT 1
        """,
        (control_id,),
    ).fetchone()
    return row["completed_at"] if row else None


def _ensure_definition(connection: Connection, control: ScheduledControl) -> int:
    # testing.test_definitions allows exactly one active definition per common
    # control (one_active_test_definition_per_common_control).  A snapshot is
    # therefore recorded against that definition's latest revision whatever its
    # title (for example one published by migration 0019/0024); a dedicated
    # snapshot definition is created only when the control has none.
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
    )


def materialize_control_now(
    connection: Connection,
    control: ScheduledControl,
    *,
    collected_at: datetime | None = None,
    requested_by: str | None = None,
    collect: Callable[[str], list[dict[str, Any]]] = live.collect,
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
    )


def materialize_initial_snapshot_if_missing(
    connection: Connection,
    control: ScheduledControl,
    *,
    collected_at: datetime,
    collect: Callable[[str], list[dict[str, Any]]] = live.collect,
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
) -> dict[str, Any]:
    """Write one immutable provider snapshot after the caller chose its cycle."""

    observations = _safe_observations(collect(control.control_key))
    judgment = judgment_for(observations)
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
    source = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = sha256(source).hexdigest()
    revision_id = _ensure_definition(connection, control)
    asset_id, prior_version_no = _asset(connection, control)
    version_id = ids.next_id(connection, ids.EVIDENCE_VERSION)
    object_key = f"evidence/{ids.TENANT}/live-verification/{control.id}/{version_id}.json"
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
        }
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
        trigger_label = "수동 저장" if trigger == "manual" else "자동 수집"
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
        connection.execute(
            """
            INSERT INTO testing.live_verification_snapshots
                (test_run_id, instance_control_id, evidence_version_id, scheduled_for, collected_at, snapshot_sha256)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (test_run_id, control.id, version_id, scheduled_for, collected_at, f"sha256:{digest}"),
        )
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

    return {
        "instance_control_id": control.id,
        "test_run_id": test_run_id,
        "evidence_asset_id": asset_id,
        "evidence_version_id": version_id,
        "judgment": judgment,
        "scheduled_for": iso(scheduled_for),
        "collected_at": iso(collected_at),
        "next_test_at": iso(next_scheduled_at(control.frequency, collected_at)),
    }


def due_controls(connection: Connection) -> list[ScheduledControl]:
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
    return [ScheduledControl(**row) for row in rows]


def run_due_snapshots(connection: Connection, *, collected_at: datetime | None = None) -> list[dict[str, Any]]:
    """Create a missing initial snapshot, then run currently due cycles once.

    Each control runs in its own savepoint: one failing control is reported
    (``error``) without rolling back the snapshots of every other control.
    """

    at = (collected_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    created: list[dict[str, Any]] = []
    for control in due_controls(connection):
        savepoint = connection.transaction() if hasattr(connection, "transaction") else nullcontext()
        try:
            with savepoint:
                initial = materialize_initial_snapshot_if_missing(connection, control, collected_at=at)
                if initial is not None:
                    created.append(initial)
                elif (scheduled := materialize_control_if_due(connection, control, collected_at=at)) is not None:
                    created.append(scheduled)
        except Exception as error:  # noqa: BLE001 - reported per control, never hides other controls
            created.append({
                "instance_control_id": control.id,
                "control_key": control.control_key,
                "error": type(error).__name__,
                "detail": str(error)[:300],
            })
    return created
