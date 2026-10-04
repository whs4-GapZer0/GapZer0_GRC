"""Keep connector source data as GRC evidence, with how and when it was collected.

A Test & Review snapshot stores the collector's judgment and summaries, not the
provider data it was judged on.  An auditor asking "show me the source" could
only be answered by re-reading the provider, whose state has moved on since.
This module stores that source data itself as an Evidence Version, starting
with the AWS IAM Credential Report:

* the report bytes exactly as AWS served them (``text/csv``), with a server
  computed SHA-256 (the same digest IAM-C-03 observations already record);
* a provenance record in the version metadata: AWS account, the principal
  that read it, the API, AWS's ``GeneratedTime`` and our collection time;
* one asset per (instance, AWS account), linked to the instance controls whose
  latest snapshot used the report, and passed to the next snapshot as its
  source evidence so the Test Run points at the exact version.

A new version is stored only when the report bytes change.  AWS regenerates a
credential report at most every four hours, so the worker reads it at most
once per :data:`SYNC_INTERVAL`.  The report lists IAM user names, ARNs and
credential dates (no secrets); it is stored as ``confidential`` evidence and
is not copied into snapshot payloads.
"""

from __future__ import annotations

import csv
import io
import json
import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha1, sha256
from typing import Any

import psycopg

from gapzero import ids, storage
from gapzero.verification import live

Connection = psycopg.Connection[dict[str, Any]]
logger = logging.getLogger(__name__)
SYSTEM_ACTOR_ID = "010000000000"
SOURCE = "AWS IAM Credential Report"
# Observation sources whose collectors read the credential report (IAM-C-01,
# IAM-C-02 and the IAM-C-03 personnel join).
LINK_SOURCES = (SOURCE, "Google Drive personnel · AWS IAM")
ASSET_KEY_PREFIX = "AWS-IAM-CRED-REPORT"
SYNC_INTERVAL = timedelta(hours=1)
PROVIDER_API = "iam:GenerateCredentialReport, iam:GetCredentialReport"
LINK_PURPOSE = "connector_source"
CHECKED_EVENT = "evidence.source_checked"
REPORT_READY_ATTEMPTS = 3


@dataclass(frozen=True)
class CredentialReport:
    content: bytes
    generated_at: str
    account_id: str
    principal_arn: str
    row_count: int

    @property
    def digest(self) -> str:
        return f"sha256:{sha256(self.content).hexdigest()}"


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def fetch_credential_report(
    *,
    iam_client: Any | None = None,
    sts_client: Any | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> CredentialReport:
    """Read the report and the identity that read it; raise ``live.ConnectorError``."""

    iam = iam_client or live._aws_client("iam")
    for attempt in range(REPORT_READY_ATTEMPTS):
        try:
            content, generated_at = live.iam_credential_report_content(iam)
            break
        except live.ConnectorError as error:
            if "완료되지 않았습니다" not in str(error) or attempt == REPORT_READY_ATTEMPTS - 1:
                raise
            sleep(2)
    try:
        identity = (sts_client or live._aws_client("sts")).get_caller_identity()
    except Exception as error:  # provenance is required; report why it is missing
        raise live.ConnectorError(f"AWS 수집 주체를 확인하지 못했습니다: {type(error).__name__}") from error
    account_id, principal_arn = identity.get("Account"), identity.get("Arn")
    if not isinstance(account_id, str) or not account_id.isdigit() or not isinstance(principal_arn, str) or not principal_arn.startswith("arn:"):
        raise live.ConnectorError("AWS 수집 주체 응답 형식이 올바르지 않습니다.")
    try:
        rows = list(csv.DictReader(io.StringIO(content.decode("utf-8"))))
    except UnicodeDecodeError as error:
        raise live.ConnectorError("AWS IAM 자격증명 보고서 인코딩이 올바르지 않습니다.") from error
    return CredentialReport(content, generated_at, account_id, principal_arn, len(rows))


def _targets(connection: Connection, instance_id: str | None) -> list[dict[str, Any]]:
    """Active instance controls whose latest snapshot used the credential report."""

    canary = " AND control.instance_id = %s" if instance_id else ""
    params: list[Any] = [list(LINK_SOURCES)]
    if instance_id:
        params.append(instance_id)
    return connection.execute(
        f"""
        WITH latest AS (
            SELECT DISTINCT ON (snapshot.instance_control_id) snapshot.instance_control_id, snapshot.test_run_id
            FROM testing.live_verification_snapshots AS snapshot
            ORDER BY snapshot.instance_control_id, snapshot.collected_at DESC, snapshot.test_run_id DESC
        )
        SELECT DISTINCT control.id, control.instance_id, common.control_key
        FROM latest
        JOIN testing.live_verification_snapshot_sources AS source ON source.test_run_id = latest.test_run_id
        JOIN grc.instance_controls AS control ON control.id = latest.instance_control_id
        JOIN grc.instances AS instance ON instance.id = control.instance_id
        JOIN catalog.common_controls AS common ON common.id = control.common_control_id
        WHERE source.source = ANY(%s) AND instance.lifecycle_status = 'active'{canary}
        ORDER BY control.instance_id, common.control_key, control.id
        """,
        tuple(params),
    ).fetchall()


def _latest_state(connection: Connection, instance_ids: list[str]) -> dict[str, dict[str, Any]]:
    """Per instance: the newest stored report version and when the report was last read."""

    rows = connection.execute(
        """
        SELECT DISTINCT ON (asset.owner_instance_id)
               asset.owner_instance_id, asset.id AS asset_id, version.id AS version_id,
               (SELECT max(event.occurred_at) FROM audit.audit_events AS event
                WHERE event.subject_type = 'evidence_asset' AND event.subject_id = asset.id
                  AND event.event_type = %s) AS checked_at
        FROM evidence.evidence_assets AS asset
        JOIN evidence.evidence_versions AS version ON version.evidence_asset_id = asset.id
        WHERE asset.owner_instance_id = ANY(%s) AND asset.asset_key LIKE %s
        ORDER BY asset.owner_instance_id, version.submitted_at DESC, version.version_no DESC
        """,
        (CHECKED_EVENT, instance_ids, f"{ASSET_KEY_PREFIX}-%"),
    ).fetchall()
    return {row["owner_instance_id"]: row for row in rows}


def _asset(connection: Connection, instance_id: str, account_id: str) -> dict[str, Any]:
    """The asset for this instance and AWS account, with its newest version (if any)."""

    asset_key = f"{ASSET_KEY_PREFIX}-{instance_id}-{sha1(account_id.encode()).hexdigest()[:10]}"
    row = connection.execute("SELECT id FROM evidence.evidence_assets WHERE asset_key = %s", (asset_key,)).fetchone()
    if row is None:
        asset_id = ids.next_id(connection, ids.EVIDENCE_ASSET)
        connection.execute(
            """
            INSERT INTO evidence.evidence_assets
                (id, asset_key, owner_instance_id, owner_id, title, media_type, source_type, classification)
            VALUES (%s, %s, %s, %s, %s, 'text/csv', 'connector', 'confidential')
            """,
            (asset_id, asset_key, instance_id, SYSTEM_ACTOR_ID, SOURCE),
        )
        return {"asset_id": asset_id, "version_no": 0, "version_id": None, "fingerprint": None}
    latest = connection.execute(
        """
        SELECT id, version_no, metadata->>'content_fingerprint' AS fingerprint
        FROM evidence.evidence_versions WHERE evidence_asset_id = %s
        ORDER BY version_no DESC LIMIT 1
        """,
        (row["id"],),
    ).fetchone()
    if latest is None:
        return {"asset_id": row["id"], "version_no": 0, "version_id": None, "fingerprint": None}
    return {"asset_id": row["id"], "version_no": latest["version_no"], "version_id": latest["id"], "fingerprint": latest["fingerprint"]}


def _record_check(connection: Connection, instance_id: str, asset_id: str, version_id: str, report: CredentialReport,
                  *, changed: bool, at: datetime) -> None:
    """Append when the report was read and which version it matched, also when unchanged."""

    connection.execute("INSERT INTO audit.audit_streams (instance_id) VALUES (%s) ON CONFLICT (instance_id) DO NOTHING", (instance_id,))
    connection.execute(
        """
        INSERT INTO audit.audit_events (audit_stream_id, actor_id, event_type, subject_type, subject_id, after_state, occurred_at)
        SELECT id, %s, %s, 'evidence_asset', %s, %s, %s
        FROM audit.audit_streams WHERE instance_id = %s
        """,
        (SYSTEM_ACTOR_ID, CHECKED_EVENT, asset_id, json.dumps({
            "source": SOURCE, "evidence_version_id": version_id, "sha256": report.digest, "changed": changed,
            "source_generated_at": report.generated_at, "aws_account_id": report.account_id,
        }, ensure_ascii=False), at, instance_id),
    )


def _link(connection: Connection, instance_control_id: str, asset_id: str) -> bool:
    if connection.execute(
        """
        SELECT 1 FROM evidence.control_evidence_links
        WHERE instance_control_id = %s AND evidence_asset_id = %s AND unlinked_at IS NULL
        """,
        (instance_control_id, asset_id),
    ).fetchone() is not None:
        return False
    connection.execute(
        """
        INSERT INTO evidence.control_evidence_links
            (id, instance_control_id, evidence_asset_id, link_mode, purpose, linked_by)
        VALUES (%s, %s, %s, 'rolling', %s, %s)
        """,
        (ids.next_id(connection, ids.EVIDENCE_LINK), instance_control_id, asset_id, LINK_PURPOSE, SYSTEM_ACTOR_ID),
    )
    return True


def _store_version(
    connection: Connection,
    *,
    instance_id: str,
    asset_id: str,
    version_no: int,
    report: CredentialReport,
    at: datetime,
    controls: list[Mapping[str, Any]],
) -> str:
    version_id = ids.next_id(connection, ids.EVIDENCE_VERSION)
    generated = report.generated_at.replace("-", "").replace(":", "")
    object_key = f"evidence/{ids.TENANT}/connector-sources/aws-iam-credential-report/{asset_id}/{version_id}.csv"
    digest_hex = sha256(report.content).hexdigest()
    stored = False
    try:
        storage_version_id = storage.put_bytes(object_key, report.content, digest_hex, "text/csv")
        stored = True
        metadata = {
            "snapshot_kind": "connector_source",
            "connector": "aws_iam",
            "source": SOURCE,
            "provider_api": PROVIDER_API,
            "aws_account_id": report.account_id,
            "collector_principal_arn": report.principal_arn,
            "source_generated_at": report.generated_at,
            "collected_at": _iso(at),
            "content_fingerprint": report.digest,
            "row_count": report.row_count,
            "original_filename": f"aws-iam-credential-report-{report.account_id}-{generated}.csv",
            "size_bytes": len(report.content),
            "media_type": "text/csv",
            "storage_version_id": storage_version_id,
        }
        connection.execute(
            """
            INSERT INTO evidence.evidence_versions
                (id, evidence_asset_id, version_no, storage_reference, sha256, content_status,
                 submitted_by, collected_by, submitted_at, metadata)
            VALUES (%s, %s, %s, %s, %s, 'available', %s, %s, %s, %s)
            """,
            (version_id, asset_id, version_no + 1, object_key, report.digest, SYSTEM_ACTOR_ID, SYSTEM_ACTOR_ID, at,
             json.dumps(metadata, ensure_ascii=False, sort_keys=True)),
        )
        connection.execute("INSERT INTO audit.audit_streams (instance_id) VALUES (%s) ON CONFLICT (instance_id) DO NOTHING", (instance_id,))
        connection.execute(
            """
            INSERT INTO audit.audit_events (audit_stream_id, actor_id, event_type, subject_type, subject_id, after_state)
            SELECT id, %s, 'evidence.collected', 'evidence_version', %s, %s
            FROM audit.audit_streams WHERE instance_id = %s
            """,
            (SYSTEM_ACTOR_ID, version_id, json.dumps({
                "evidence_asset_id": asset_id, "source": SOURCE, "sha256": report.digest,
                "source_generated_at": report.generated_at, "aws_account_id": report.account_id,
                "collector_principal_arn": report.principal_arn,
                "instance_control_ids": [row["id"] for row in controls],
            }, ensure_ascii=False), instance_id),
        )
    except BaseException:
        if stored:
            try:
                storage.delete(object_key)
            except Exception:  # cleanup must not replace the original error
                logger.exception("Could not delete orphaned connector evidence object %s; remove it manually", object_key)
        raise
    return version_id


def sync_credential_report(
    connection: Connection,
    *,
    collected_at: datetime | None = None,
    instance_id: str | None = None,
    fetch: Callable[[], CredentialReport] = fetch_credential_report,
) -> dict[str, Any]:
    """Store the credential report for every instance that uses it and link it.

    Returns ``{"source", "status", "versions": {instance_id: version_id},
    "controls": [...], "new_links", "error"?}``.  ``status`` is ``stored``,
    ``unchanged``, ``fresh`` (read less than :data:`SYNC_INTERVAL` ago, AWS not
    contacted), ``no_targets`` or ``unavailable``.
    """

    at = (collected_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    targets = _targets(connection, instance_id)
    result: dict[str, Any] = {"source": SOURCE, "status": "no_targets", "versions": {}, "controls": [], "new_links": 0}
    if not targets:
        return result
    by_instance: dict[str, list[dict[str, Any]]] = {}
    for row in targets:
        by_instance.setdefault(row["instance_id"], []).append(row)
    instances = sorted(by_instance)
    latest = _latest_state(connection, instances)
    versions: dict[str, str] = {}
    new_links = 0
    if all(instance in latest and latest[instance]["checked_at"] is not None
           and latest[instance]["checked_at"] > at - SYNC_INTERVAL for instance in instances):
        status = "fresh"
        for instance in instances:
            versions[instance] = latest[instance]["version_id"]
            new_links += sum(_link(connection, row["id"], latest[instance]["asset_id"]) for row in by_instance[instance])
    else:
        try:
            report = fetch()
        except live.ConnectorError as error:
            return {**result, "status": "unavailable", "error": str(error)[:300]}
        status = "unchanged"
        for instance in instances:
            connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"connector-source:{SOURCE}:{instance}",))
            asset = _asset(connection, instance, report.account_id)
            new_links += sum(_link(connection, row["id"], asset["asset_id"]) for row in by_instance[instance])
            changed = asset["fingerprint"] != report.digest or asset["version_id"] is None
            if changed:
                version_id = _store_version(
                    connection, instance_id=instance, asset_id=asset["asset_id"], version_no=asset["version_no"],
                    report=report, at=at, controls=by_instance[instance],
                )
                status = "stored"
            else:
                version_id = asset["version_id"]
            _record_check(connection, instance, asset["asset_id"], version_id, report, changed=changed, at=at)
            versions[instance] = version_id
    return {
        **result,
        "status": status,
        "versions": versions,
        "controls": [{"instance_control_id": row["id"], "instance_id": row["instance_id"], "control_key": row["control_key"]} for row in targets],
        "new_links": new_links,
    }


def source_evidence_context(results: list[Mapping[str, Any]]) -> dict[tuple[str, str], tuple[str, ...]]:
    """Map ``(control_key, instance_id)`` to the source versions the next snapshot used."""

    context: dict[tuple[str, str], set[str]] = {}
    for result in results:
        versions = result.get("versions") or {}
        for control in result.get("controls") or []:
            version_id = versions.get(control.get("instance_id"))
            if isinstance(version_id, str) and version_id:
                context.setdefault((control["control_key"], control["instance_id"]), set()).add(version_id)
    return {key: tuple(sorted(value)) for key, value in context.items()}
