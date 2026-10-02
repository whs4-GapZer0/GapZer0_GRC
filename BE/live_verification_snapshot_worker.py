"""Run due live Test & Review snapshot cycles and queued automated retests.

Invoke this process from the platform scheduler (for example, once per minute).
It never creates records for an on-demand verification page read.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import sys

from gapzero import db
from gapzero.retests.service import run_pending_automated_retests
from gapzero.verification.snapshots import run_due_snapshots


def parse_time(value: str | None) -> datetime | None:
    if value is None:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("--at must include a UTC offset, for example 2026-09-29T00:00:00Z")
    return parsed.astimezone(timezone.utc)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Materialize due live Test & Review evidence snapshots.")
    parser.add_argument("--at", help="UTC RFC 3339 time for a deterministic local run")
    args = parser.parse_args(argv)
    try:
        at = parse_time(args.at)
    except ValueError as error:
        parser.error(str(error))
    if not db.is_configured():
        parser.error("DATABASE_URL or DB_HOST is required")
    with db.transaction() as connection:
        created = run_due_snapshots(connection, collected_at=at)
        retests = run_pending_automated_retests(connection, completed_at=at)
    errors = [item for item in created if "error" in item]
    snapshots = [item for item in created if "error" not in item]
    print(json.dumps({"created": snapshots, "count": len(snapshots), "errors": errors, "retests": retests}, ensure_ascii=False))
    return 0


if __name__ == "__main__":  # pragma: no cover - executable entrypoint
    sys.exit(main())
