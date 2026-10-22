"""Run due live Test & Review snapshot cycles, queued automated retests and Drive evidence sync.

Invoke this process from the platform scheduler (for example, once per minute).
It never creates records for an on-demand verification page read.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import sys
import time

from gapzero import db
from gapzero.retests.service import run_pending_automated_retests
from gapzero.verification import connector_evidence
from gapzero.verification.connectors import dependency_track_bom
from gapzero.verification.sheet_documents import source_evidence_context, sync_documents
from gapzero.verification.snapshots import index_missing_snapshot_findings, index_missing_snapshot_sources, run_criteria_recollections, run_due_snapshots


def parse_time(value: str | None) -> datetime | None:
    if value is None:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("--at must include a UTC offset, for example 2026-09-29T00:00:00Z")
    return parsed.astimezone(timezone.utc)


def merge_source_versions(*contexts: dict[tuple[str, str], tuple[str, ...]]) -> dict[tuple[str, str], tuple[str, ...]]:
    merged: dict[tuple[str, str], set[str]] = {}
    for context in contexts:
        for key, versions in context.items():
            merged.setdefault(key, set()).update(versions)
    return {key: tuple(sorted(value)) for key, value in merged.items()}


def main(argv: list[str] | None = None) -> int:
    started = time.monotonic()
    parser = argparse.ArgumentParser(description="Materialize due live Test & Review evidence snapshots.")
    parser.add_argument("--at", help="UTC RFC 3339 time for a deterministic local run")
    parser.add_argument(
        "--only-instance-rules",
        action="store_true",
        help="Local check: run only Google Sheets rule targets; skip AWS/SaaS providers and queued retests",
    )
    parser.add_argument(
        "--instance-id",
        help="Canary scope: run Google Sheets snapshots and Drive document sync for exactly one GRC instance",
    )
    args = parser.parse_args(argv)
    if args.instance_id and not args.only_instance_rules:
        parser.error("--instance-id requires --only-instance-rules")
    try:
        at = parse_time(args.at)
    except ValueError as error:
        parser.error(str(error))
    if not db.is_configured():
        parser.error("DATABASE_URL or DB_HOST is required")
    with db.transaction() as connection:
        documents = sync_documents(connection, collected_at=at, instance_id=args.instance_id)
    connector_results: list[dict] = []
    connector_errors: list[dict[str, str]] = []
    bom_sync: dict | None = None
    if not args.only_instance_rules:
        # Provider source data kept as evidence (AWS IAM Credential Report); a
        # failure here never blocks the snapshots below.
        try:
            with db.transaction() as connection:
                connector_results = [connector_evidence.sync_credential_report(connection, collected_at=at)]
        except Exception as error:  # noqa: BLE001 - reported; snapshots still run
            connector_errors.append({"source": "connector_sources", "error": type(error).__name__, "detail": str(error)[:300]})
        # The deployed image's SBOM into Dependency-Track before TVM-C-01 and
        # SUP-* read the project (WS2); it never blocks the snapshots.
        try:
            bom_sync = dependency_track_bom.sync()
        except Exception as error:  # noqa: BLE001 - reported; snapshots still run
            # Only the type: an unexpected message may carry a request header.
            bom_sync = {"source": dependency_track_bom.NAME, "status": "unavailable", "error": type(error).__name__}
        if bom_sync.get("status") == "unavailable":
            connector_errors.append({"source": "dependency_track_bom", "error": bom_sync.get("error", "unavailable")})
    source_versions, source_errors = source_evidence_context(documents)
    source_versions = merge_source_versions(source_versions, connector_evidence.source_evidence_context(connector_results))
    with db.transaction() as connection:
        created = run_due_snapshots(
            connection,
            collected_at=at,
            only_instance_rules=args.only_instance_rules,
            instance_id=args.instance_id,
            source_evidence_versions=source_versions,
            source_evidence_errors=source_errors,
        )
        retests = [] if args.only_instance_rules else run_pending_automated_retests(connection, completed_at=at)
    if not args.only_instance_rules:
        # Snapshots judged under earlier criteria, in their own transaction so
        # a slow provider cannot roll back the cycles committed above.
        try:
            with db.transaction() as connection:
                recollected = run_criteria_recollections(
                    connection,
                    collected_at=at,
                    started=started,
                    source_evidence_versions=source_versions,
                    source_evidence_errors=source_errors,
                )
            # Reported only once committed.
            created.extend(recollected)
        except Exception as error:  # noqa: BLE001 - reported; the snapshots above are already committed
            created.append({"error": type(error).__name__, "detail": str(error)[:300], "source": "criteria_recollection"})
    source_index: dict[str, int] | None = None
    finding_index: dict[str, int] | None = None
    index_errors: list[dict[str, str]] = []
    if not args.only_instance_rules:
        # Derived 사내 관리 index of older snapshots; never blocks collection.
        try:
            with db.transaction() as connection:
                source_index = index_missing_snapshot_sources(connection)
        except Exception as error:  # noqa: BLE001 - reported, the snapshots above are already committed
            index_errors.append({"source": "snapshot_source_index", "error": type(error).__name__, "detail": str(error)[:300]})
        # Derived 비서냥 길잡이 index of failed/inconclusive rows; never blocks collection.
        try:
            with db.transaction() as connection:
                finding_index = index_missing_snapshot_findings(connection)
        except Exception as error:  # noqa: BLE001 - reported, the snapshots above are already committed
            index_errors.append({"source": "snapshot_finding_index", "error": type(error).__name__, "detail": str(error)[:300]})
    snapshot_errors = [item for item in created if "error" in item]
    document_errors = [
        {
            "source": "documents",
            "status": item.get("status"),
            "file": item.get("file"),
            "instance_id": item.get("instance_id"),
            "error": item.get("error") or item.get("status"),
        }
        for item in documents
        if item.get("status") in {"error", "unavailable"} or "error" in item
    ]
    connector_errors.extend(
        {"source": "connector_sources", "status": item["status"], "error": item.get("error") or item["status"]}
        for item in connector_results if item.get("status") == "unavailable"
    )
    errors = [*snapshot_errors, *document_errors, *connector_errors, *index_errors]
    snapshots = [item for item in created if "error" not in item]
    print(json.dumps({
        "created": snapshots, "count": len(snapshots), "errors": errors, "retests": retests, "documents": documents,
        "source_index": source_index,
        "finding_index": finding_index,
        "dependency_track_bom": bom_sync,
        "connector_sources": [
            {"source": item["source"], "status": item["status"], "versions": len(item.get("versions") or {}),
             "controls": len(item.get("controls") or []), "new_links": item.get("new_links", 0)}
            for item in connector_results
        ],
    }, ensure_ascii=False))
    return 1 if args.instance_id and errors else 0


if __name__ == "__main__":  # pragma: no cover - executable entrypoint
    sys.exit(main())
