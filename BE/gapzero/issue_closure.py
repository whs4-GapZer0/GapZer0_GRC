"""Whether an Issue may be closed: one rule for closeIssue and closure_eligibility.

An Issue closes when it is waiting for retest (stored `resolved`, public
`pending_retest`), a retest of it has passed, and no exception linked to it is
in progress.  An exception is in progress while it awaits approval, or while it
is approved and unexpired — the same `exception_active` rule as the instance
control state function (0041).  An approved exception past its expiry no longer
blocks closing.

The query names the workflow schema directly and binds every status value, so it
is safe on any psycopg connection.  It is never sent through
``domain_store.Session.execute``, which rewrites the literals 'open' and
'closed' in SQL that mentions grc_exceptions.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable

# Stored Issue status that the API shows as pending_retest.
CLOSABLE_STATUS = "resolved"

ELIGIBILITY_SQL = """
SELECT issue.id, issue.status,
       (SELECT retest.id FROM workflow.retests AS retest
         WHERE retest.issue_id = issue.id AND retest.outcome = %(passed)s
         ORDER BY retest.executed_at DESC, retest.id DESC LIMIT 1) AS passing_retest_id,
       EXISTS (
           SELECT 1 FROM workflow.exceptions AS exception
            WHERE exception.issue_id = issue.id
              AND (exception.status = %(pending)s
                   OR (exception.status = %(active)s AND exception.expires_at IS NOT NULL
                       AND exception.expires_at > %(at)s))
       ) AS exception_in_progress
  FROM workflow.issues AS issue
 WHERE issue.id = ANY(%(ids)s)
"""


def blockers(status: str, passing_retest_id: str | None, exception_in_progress: bool) -> list[str]:
    """Reasons an Issue cannot close, in the order the API reports them."""

    found = []
    if passing_retest_id is None:
        found.append("no_passing_retest")
    if status != CLOSABLE_STATUS:
        found.append("issue_not_in_pending_retest")
    if exception_in_progress:
        found.append("exception_workstream_active")
    return found


def eligibility(connection: Any, issue_ids: Iterable[str], at: datetime | None = None) -> dict[str, dict[str, object]]:
    """closure_eligibility for each Issue, with a single query for the whole batch."""

    ids = list(dict.fromkeys(issue_ids))
    if not ids:
        return {}
    rows = connection.execute(ELIGIBILITY_SQL, {
        "ids": ids, "passed": "passed", "pending": "pending_approval", "active": "active",
        "at": at or datetime.now(timezone.utc),
    }).fetchall()
    result = {}
    for row in rows:
        found = blockers(row["status"], row["passing_retest_id"], row["exception_in_progress"])
        result[row["id"]] = {"can_close": not found, "passing_retest_id": row["passing_retest_id"], "blockers": found}
    return result
