"""Keep Google Drive documents as instance-scoped GRC evidence versions.

The active Drive presence checks provide judgment-basis documents; optional
``control_links`` and global supporting documents provide evidence for a
human reviewer.  A global document expands only to active instances where
the named control is applicable.  The manual checklist can only be saved
against an Evidence Version that lives in GRC, so this module copies each
configured document into private evidence storage and links it only to the
matching instance controls.

* A new version is stored only when the content fingerprint changes (docx:
  SHA-256 of the bytes, Google Sheets: SHA-256 of all tab values), so the
  15-minute worker does not create a version per run.
* One asset per (instance, file); every linked control shares it.
* A PDF is retained as supporting evidence only.  Even when an automatic check
  names it, it is never pinned as the judgment source of a Test Run.
* Named links require a configured instance_id; global links resolve only to
  active controls that actually own the configured item.
"""

from __future__ import annotations

from contextlib import nullcontext
from datetime import datetime, timezone
from hashlib import sha1, sha256
import json
from typing import Any, Mapping

from botocore.exceptions import BotoCoreError, ClientError
import psycopg

from gapzero import ids, storage
from gapzero.verification.connectors import google_sheets


Connection = psycopg.Connection[dict[str, Any]]
SYSTEM_ACTOR_ID = "010000000000"
EXTENSIONS = dict(google_sheets.DOCUMENT_MIME_EXTENSIONS)
SourceEvidenceVersions = dict[tuple[str, str], tuple[str, ...]]
SourceEvidenceErrors = dict[tuple[str, str], str]


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _asset(connection: Connection, instance_id: str, ref: google_sheets.DocumentRef) -> str:
    asset_key = f"GDRIVE-{instance_id}-{sha1(ref.key.encode('utf-8')).hexdigest()[:16]}"
    row = connection.execute("SELECT id FROM evidence.evidence_assets WHERE asset_key = %s", (asset_key,)).fetchone()
    if row is not None:
        return row["id"]
    asset_id = ids.next_id(connection, ids.EVIDENCE_ASSET)
    connection.execute(
        """
        INSERT INTO evidence.evidence_assets
            (id, asset_key, owner_instance_id, owner_id, title, media_type, source_type, classification)
        VALUES (%s, %s, %s, %s, %s, %s, 'connector', 'internal')
        """,
        (asset_id, asset_key, instance_id, SYSTEM_ACTOR_ID, google_sheets.file_stem(ref.key), ref.media_type),
    )
    return asset_id


def _link(connection: Connection, instance_control_id: str, asset_id: str) -> bool:
    linked = connection.execute(
        """
        SELECT 1 FROM evidence.control_evidence_links
        WHERE instance_control_id = %s AND evidence_asset_id = %s AND unlinked_at IS NULL
        """,
        (instance_control_id, asset_id),
    ).fetchone()
    if linked is not None:
        return False
    connection.execute(
        """
        INSERT INTO evidence.control_evidence_links
            (id, instance_control_id, evidence_asset_id, link_mode, purpose, linked_by)
        VALUES (%s, %s, %s, 'rolling', 'drive_document', %s)
        """,
        (ids.next_id(connection, ids.EVIDENCE_LINK), instance_control_id, asset_id, SYSTEM_ACTOR_ID),
    )
    return True


def _sync_one(
    connection: Connection,
    link: google_sheets.DocumentLink,
    controls: list[dict[str, Any]],
    active: google_sheets.Source,
    at: datetime,
) -> dict[str, Any]:
    try:
        ref = active.document(link.file)
    except google_sheets.SheetsError as error:
        return {"status": "unavailable", "error": str(error)}
    connection.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"drive-document:{link.instance_id}:{ref.key}",))
    asset_id = _asset(connection, link.instance_id, ref)
    latest = connection.execute(
        """
        SELECT id, version_no, metadata->>'content_fingerprint' AS fingerprint
        FROM evidence.evidence_versions WHERE evidence_asset_id = %s
        ORDER BY version_no DESC LIMIT 1
        """,
        (asset_id,),
    ).fetchone()
    new_links = sum(_link(connection, row["id"], asset_id) for row in controls)
    if latest is not None and latest["fingerprint"] == ref.fingerprint:
        return {
            "status": "unchanged",
            "evidence_asset_id": asset_id,
            "evidence_version_id": latest["id"],
            "media_type": ref.media_type,
            "new_links": new_links,
        }
    try:
        data = ref.fetch()
    except google_sheets.SheetsError as error:
        return {"status": "unavailable", "error": str(error)}
    digest = sha256(data).hexdigest()
    version_id = ids.next_id(connection, ids.EVIDENCE_VERSION)
    object_key = f"evidence/{ids.TENANT}/drive-documents/{asset_id}/{version_id}{EXTENSIONS.get(ref.media_type, '')}"
    stored = False
    try:
        storage_version_id = storage.put_bytes(object_key, data, digest, ref.media_type)
        stored = True
        metadata = {
            "original_filename": ref.filename,
            "size_bytes": len(data),
            "storage_version_id": storage_version_id,
            "media_type": ref.media_type,
            "snapshot_kind": "drive_document",
            "content_fingerprint": ref.fingerprint,
            "source_link": ref.link,
            "collected_at": _iso(at),
        }
        connection.execute(
            """
            INSERT INTO evidence.evidence_versions
                (id, evidence_asset_id, version_no, storage_reference, original_url, sha256, content_status,
                 submitted_by, collected_by, submitted_at, metadata)
            VALUES (%s, %s, %s, %s, %s, %s, 'available', %s, %s, %s, %s)
            """,
            (version_id, asset_id, (latest["version_no"] if latest else 0) + 1, object_key, ref.link, f"sha256:{digest}",
             SYSTEM_ACTOR_ID, SYSTEM_ACTOR_ID, at, json.dumps(metadata, ensure_ascii=False, sort_keys=True)),
        )
        connection.execute("INSERT INTO audit.audit_streams (instance_id) VALUES (%s) ON CONFLICT (instance_id) DO NOTHING", (link.instance_id,))
        connection.execute(
            """
            INSERT INTO audit.audit_events (audit_stream_id, actor_id, event_type, subject_type, subject_id, after_state)
            SELECT id, %s, 'evidence.collected', 'evidence_version', %s, %s
            FROM audit.audit_streams WHERE instance_id = %s
            """,
            (SYSTEM_ACTOR_ID, version_id, json.dumps({"evidence_asset_id": asset_id, "file": ref.key, "sha256": f"sha256:{digest}",
                                                      "instance_control_ids": [row["id"] for row in controls]}, ensure_ascii=False),
             link.instance_id),
        )
    except BaseException:
        if stored:
            try:
                storage.delete(object_key)
            except Exception:
                pass
        raise
    return {"status": "stored", "evidence_asset_id": asset_id, "evidence_version_id": version_id,
            "media_type": ref.media_type, "new_links": new_links}


def _controls_for_link(
    connection: Connection,
    link: google_sheets.DocumentLink,
    *,
    instance_id: str | None,
) -> dict[str, list[dict[str, Any]]]:
    """Return active, applicable controls grouped by their real instance ID.

    A global supporting document resolves against the GRC database instead of
    an operator-maintained name/ID list.  New applicable instances therefore
    receive rolling evidence on the next sync, while unrelated control types
    are not linked.
    """

    if link.scope == "instance":
        if link.instance_id is None:
            return {}
        rows = connection.execute(
            """
            SELECT control.id, common.control_key, control.instance_id
            FROM grc.instance_controls AS control
            JOIN catalog.common_controls AS common ON common.id = control.common_control_id
            WHERE control.instance_id = %s AND common.control_key = ANY(%s)
            ORDER BY control.id
            """,
            (link.instance_id, list(link.control_keys)),
        ).fetchall()
        return {link.instance_id: rows} if rows else {}
    elif link.scope in {"all_active_instances", "all_matching_instances"}:
        params: list[Any] = [list(link.control_keys)]
        canary = ""
        if instance_id is not None:
            canary = " AND control.instance_id = %s"
            params.append(instance_id)
        applicability = ""
        if link.scope == "all_matching_instances":
            applicability = """
            JOIN catalog.common_control_instance_types AS applicability
              ON applicability.common_control_id = control.common_control_id
             AND applicability.instance_type = instance.instance_type
            """
        rows = connection.execute(
            """
            SELECT control.id, common.control_key, control.instance_id
            FROM grc.instance_controls AS control
            JOIN grc.instances AS instance ON instance.id = control.instance_id
            JOIN catalog.common_controls AS common ON common.id = control.common_control_id
            LEFT JOIN LATERAL (
                SELECT decision.decision
                FROM grc.applicability_decisions AS decision
                WHERE decision.instance_control_id = control.id
                ORDER BY decision.decided_at DESC, decision.id DESC
                LIMIT 1
            ) AS latest_applicability ON true
            """ + applicability + """
            WHERE common.control_key = ANY(%s)
              AND instance.lifecycle_status = 'active'
              AND (
                  latest_applicability.decision IS NULL
                  OR latest_applicability.decision = 'applicable'
              )
            """ + canary + " ORDER BY control.instance_id, control.id",
            params,
        ).fetchall()
    else:
        raise ValueError(f"unsupported document link scope: {link.scope}")
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        resolved_instance_id = row.get("instance_id")
        if isinstance(resolved_instance_id, str) and resolved_instance_id:
            grouped.setdefault(resolved_instance_id, []).append(row)
    return grouped


def sync_documents(
    connection: Connection,
    *,
    collected_at: datetime | None = None,
    settings: Mapping[str, str] | None = None,
    source: google_sheets.Source | None = None,
    instance_id: str | None = None,
    control_key: str | None = None,
) -> list[dict[str, Any]]:
    """Store changed Drive files as Evidence Versions and link them; return one entry per file.

    ``instance_id`` is the worker canary boundary: source links and database
    writes are limited to that configured GRC instance.  ``control_key``
    limits an interactive save to the files that judge or support that one
    control; the scheduled worker syncs every link.
    """

    at = (collected_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
    try:
        targets = google_sheets.load_targets(settings)
        if (
            not targets.configured_instance_ids()
            and not targets.global_supporting_documents
            and not targets.ledger_rule_checks
            and not google_sheets.all_active_instance_collector_controls(settings)
        ):
            return []
        active = source or google_sheets.default_source(targets, settings)
        links = google_sheets.document_links(settings, active, instance_id=instance_id)
    except google_sheets.SheetsError as error:
        return [{"status": "unavailable", "instance_id": instance_id, "error": str(error)}]

    if instance_id is not None:
        has_global_scope = (
            bool(targets.global_supporting_documents)
            or bool(google_sheets.all_active_instance_collector_controls(settings))
        )
        if (
            instance_id not in targets.configured_instance_ids()
            and instance_id not in targets.rule_instance_ids()
            and not has_global_scope
        ):
            return [{"status": "error", "error": "unknown_instance_id", "instance_id": instance_id}]
        links = [
            link for link in links
            if link.scope in {"all_active_instances", "all_matching_instances"} or link.instance_id == instance_id
        ]
    if control_key is not None:
        links = [link for link in links if control_key in link.control_keys]

    results: list[dict[str, Any]] = []
    for link in links:
        groups = _controls_for_link(connection, link, instance_id=instance_id)
        if not groups:
            results.append({
                "file": link.file,
                "instance_id": link.instance_id,
                "linked_controls": [],
                "link_role": link.role,
                "status": "no_matching_controls",
            })
            continue
        for resolved_instance_id, controls in groups.items():
            scoped_link = google_sheets.DocumentLink(
                link.file, resolved_instance_id, link.control_keys, link.role, link.scope,
            )
            entry: dict[str, Any] = {
                "file": link.file,
                "instance_id": resolved_instance_id,
                "linked_controls": [row["control_key"] for row in controls],
                "link_role": link.role,
            }
            # Each file is its own savepoint: one storage or provider failure never
            # rolls back (or orphans) the files already copied in this run.
            savepoint = connection.transaction() if hasattr(connection, "transaction") else nullcontext()
            try:
                with savepoint:
                    result = {**entry, **_sync_one(connection, scoped_link, controls, active, at)}
                if result.get("media_type") == google_sheets.PDF_MIME and result["link_role"] == "judgment_basis":
                    result["link_role"] = "supporting"
                    result["judgment_excluded"] = "pdf_supporting_only"
                results.append(result)
            except (BotoCoreError, ClientError, OSError, psycopg.Error) as error:
                results.append({**entry, "status": "error", "error": type(error).__name__})
    return results


def source_evidence_context(documents: list[Mapping[str, Any]]) -> tuple[SourceEvidenceVersions, SourceEvidenceErrors]:
    """Select only automatic judgment evidence for the matching Test Run.

    Supporting ``control_links`` remain rolling evidence for manual review.
    A copy failure is keyed to the same instance control so the caller can add
    an inconclusive observation without erasing an independently confirmed
    failure.
    """

    versions: dict[tuple[str, str], set[str]] = {}
    errors: SourceEvidenceErrors = {}
    for document in documents:
        if document.get("link_role") != "judgment_basis":
            continue
        if document.get("media_type") == google_sheets.PDF_MIME:
            continue
        instance_id = document.get("instance_id")
        controls = document.get("linked_controls")
        if not isinstance(instance_id, str) or not isinstance(controls, list):
            continue
        version_id = document.get("evidence_version_id")
        message = document.get("error") or document.get("status")
        for control_key in controls:
            if not isinstance(control_key, str):
                continue
            key = (control_key, instance_id)
            if isinstance(version_id, str) and version_id:
                versions.setdefault(key, set()).add(version_id)
            elif isinstance(message, str) and message:
                errors[key] = message
    return ({key: tuple(sorted(value)) for key, value in versions.items()}, errors)
