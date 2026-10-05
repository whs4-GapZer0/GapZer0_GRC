"""Domain service for the Instance / Issues / Exceptions WBS."""
import base64
import json
import secrets
from gapzero.authorization import can_read, capabilities
from gapzero import issue_closure
from datetime import datetime, timedelta, timezone


class DomainError(Exception):
    def __init__(self, status, detail):
        self.status, self.detail = status, detail


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def stamp(value):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError()
        return parsed.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    except (ValueError, TypeError, AttributeError):
        raise DomainError(422, "Timezone-aware RFC3339 timestamp required")


def uid(prefix):
    return prefix + f"{secrets.randbelow(10 ** 10):010d}"


def meta(row, at=None, actor=None):
    created = row.get("created_at", at or now())
    creator = (row.get("created_by") or actor or "010000000000")
    return dict(id=row["id"], created_at=created, updated_at=row.get("updated_at", created),
                created_by=creator, updated_by=(row.get("updated_by") or creator), record_version=row.get("record_version", 1))


def permitted(p, instance_id):
    return can_read(p)


def actor(s, actor_id):
    if actor_id is None:
        return {"id": "010000000000", "display_name": "미지정"}
    value = s.one("SELECT * FROM grc_actors WHERE id=?", (actor_id,))
    if not value:
        raise DomainError(422, "Unknown actor ID")
    return value


def instance(s, instance_id, p):
    value = s.one("SELECT * FROM grc_instances WHERE id=?", (instance_id,))
    if not value or not permitted(p, instance_id):
        raise DomainError(404, "Instance not found")
    return value


def control(s, control_id, p):
    value = s.one("SELECT * FROM grc_instance_controls WHERE id=?", (control_id,))
    if not value:
        raise DomainError(404, "Instance Control not found")
    instance(s, value["instance_id"], p)
    return value


def common(s, common_id):
    row = s.one("SELECT * FROM grc_common_controls WHERE id=?", (common_id,))
    return {key: row[key] for key in ("id", "control_key", "title", "domain")}


def reference(s, ic):
    return {"id": ic["id"], "name": common(s, ic["common_control_id"])["title"],
            "instance_name": s.one("SELECT name FROM grc_instances WHERE id=?", (ic["instance_id"],))["name"],
            "common_control": common(s, ic["common_control_id"])}


def rows_for_instance(s, instance_id):
    return s.all("""SELECT ic.*, cc.control_key, cc.title, cc.domain, cc.display_order,
        (SELECT judgment FROM grc_test_results t WHERE t.instance_control_id=ic.id
          ORDER BY tested_at DESC, id DESC LIMIT 1) AS judgment,
        (SELECT tested_at FROM grc_test_results t WHERE t.instance_control_id=ic.id
          ORDER BY tested_at DESC, id DESC LIMIT 1) AS tested_at,
        (SELECT priority FROM grc_test_results t WHERE t.instance_control_id=ic.id
          ORDER BY tested_at DESC, id DESC LIMIT 1) AS priority
        FROM grc_instance_controls ic JOIN grc_common_controls cc ON cc.id=ic.common_control_id
        WHERE ic.instance_id=? ORDER BY ic.id""", (instance_id,))


def approved_exception_control_ids(s, instance_id, at):
    """Return the currently approved controls once for one Instance.

    The caller may calculate an overall and several per-domain metrics from the
    same set.  Querying all active exceptions for every domain made the
    expanded Instance summary perform the same database read repeatedly.
    """

    rows = s.all("""SELECT DISTINCT e.instance_control_id, e.expiry_at
        FROM grc_exceptions e
        JOIN grc_instance_controls ic ON ic.id=e.instance_control_id
        WHERE e.status='active' AND ic.instance_id=?""", (instance_id,))
    return {row["instance_control_id"] for row in rows if row["expiry_at"] and row["expiry_at"] > at}


def metric(rows, approved_ids=(), at=None):
    at, ids = at or now(), {row["id"] for row in rows}
    approved = ids & set(approved_ids)
    # The denominator is every provisioned control (보강안 §1).  An active,
    # unexpired exception is reported separately in approved_exceptions and
    # never counts as a pass; the control keeps its latest test judgment.
    passed = sum(row["judgment"] == "passed" for row in rows)
    return dict(as_of=at, calculation_version="latest-effective-v1", numerator=passed,
                denominator=len(rows), passed=passed,
                failed=sum(row["judgment"] == "failed" for row in rows),
                untested=sum(row["judgment"] is None for row in rows),
                approved_exceptions=len(approved))


def metric_from_counts(denominator, passed, failed, untested, approved_exceptions, at):
    return dict(as_of=at, calculation_version="latest-effective-v1", numerator=passed,
                denominator=denominator, passed=passed, failed=failed,
                untested=untested,
                approved_exceptions=approved_exceptions)


def instance_json(s, row, include=False):
    value = {**meta(row), **{key: row[key] for key in ("name", "type", "parent_id", "owner_id", "status")},
             "owner": actor(s, row["owner_id"]),
             "initial_provisioning": dict(status="completed",
                published_common_control_count=row["provisioned_count"],
                provisioned_instance_control_count=row["provisioned_count"], completed_at=row["created_at"])}
    if include:
        rows = rows_for_instance(s, row["id"])
        opened = s.one("""SELECT COUNT(*) AS n FROM grc_issues i JOIN grc_instance_controls ic
                      ON ic.id=i.instance_control_id WHERE ic.instance_id=? AND i.status!='closed'""", (row["id"],))["n"]
        at = now()
        approved_ids = approved_exception_control_ids(s, row["id"], at)
        value["instance_summary"] = dict(as_of=at, total_common_controls=len(rows),
            provisioned_instance_controls=len(rows), compliance=metric(rows, approved_ids, at), open_issues=opened)
    return value


def closure_eligibilities(s, ids):
    """closure_eligibility for a batch of Issues; PostgreSQL answers with one query.

    The SQLite demo has no retest records, so nothing there can close.
    """
    if s.postgres:
        return issue_closure.eligibility(s.connection, ids)
    return {}


def issue_json(s, row, p, eligibility=None):
    ic = control(s, row["instance_control_id"], p)
    if eligibility is None:
        eligibility = closure_eligibilities(s, [row["id"]]).get(row["id"])
    if eligibility is None:
        blockers = ["no_passing_retest"]
        if row["status"] != "pending_retest":
            blockers.append("issue_not_in_pending_retest")
        if row["workstream"] == "exception_review":
            blockers.append("exception_workstream_active")
        eligibility = {"can_close": False, "passing_retest_id": None, "blockers": blockers}
    return {**row, **meta(row), "instance_control": reference(s, ic), "owner": actor(s, row["owner_id"]),
            "permissions": capabilities(p["actor_id"], row["owner_id"] or ic["owner_id"]),
            "closed_at": row.get("closed_at"), "closure_eligibility": eligibility}


def exception_json(s, row, p):
    at = datetime.now(timezone.utc)
    expiry = datetime.fromisoformat(row["expiry_at"].replace("Z", "+00:00")) if row["expiry_at"] else at
    state = "active" if not row["expiry_at"] else "expired" if expiry <= at else "expiring_within_7_days" if expiry <= at + timedelta(days=7) else "active"
    return {**row, **meta(row), "expiry_state": state, "closure_reason": row.get("closure_reason"), "supersedes_id": None,
            "instance_control": reference(s, control(s, row["instance_control_id"], p))}


def page_request(args):
    try:
        limit = int(args.get("limit", 50))
        if not 1 <= limit <= 100:
            raise ValueError()
        cursor = args.get("cursor")
        return limit, base64.b64decode(cursor.encode(), altchars=b"-_", validate=True).decode() if cursor else ""
    except (ValueError, UnicodeError):
        raise DomainError(422, "Invalid limit or cursor")


def next_cursor(identifier):
    return base64.urlsafe_b64encode(identifier.encode()).decode()


def instance_control_register_cursor(value):
    """Decode the stable, catalog-ordered cursor for the control register."""

    if not value:
        return -1, "", ""
    try:
        display_order, control_key, instance_control_id = json.loads(value)
        if (not isinstance(display_order, int) or isinstance(display_order, bool)
                or not isinstance(control_key, str) or not control_key
                or not isinstance(instance_control_id, str) or not instance_control_id):
            raise ValueError()
        return display_order, control_key, instance_control_id
    except (TypeError, ValueError, json.JSONDecodeError):
        raise DomainError(422, "Invalid instance control cursor")


def next_instance_control_register_cursor(row):
    return next_cursor(json.dumps(
        [row["display_order"], row["control_key"], row["instance_control_id"]],
        separators=(",", ":"),
    ))


def page(items, args):
    limit, last = page_request(args)
    try:
        start = next(i + 1 for i, item in enumerate(items) if item.get("id", item.get("instance_control_id")) == last) if last else 0
    except StopIteration:
        raise DomainError(422, "Invalid limit or cursor")
    data = items[start:start + limit]
    last_id = data[-1].get("id", data[-1].get("instance_control_id")) if data else None
    cursor = next_cursor(last_id) if data and start + limit < len(items) else None
    return {"data": data, "page": {"limit": limit, "next_cursor": cursor, "total_estimate": len(items)}}


def sql_contains(value):
    """Produce a portable, literal substring pattern for SQL LIKE."""

    return "%" + value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def permitted_instance_clause(p):
    return ("", []) if can_read(p) else (" AND 1=0", [])


def list_instances_page(s, p, args):
    """Fetch exactly one visible page and its summaries with set-based SQL.

    The prior implementation loaded every Instance, then performed four more
    reads for each visible row before slicing in Python.  This query applies
    scope/filter/cursor first, and only aggregates controls for the page.
    """

    limit, cursor = page_request(args)
    q = args.get("q", "").strip().casefold()
    kind, owner_id = args.get("type", ""), args.get("owner_id", "")
    scope_clause, scope_values = permitted_instance_clause(p)
    at = now()
    # Archived Instances keep their controls and audit history but leave the
    # Instance management list; they stay readable by id.
    where = """i.name IS NOT NULL
        AND i.status<>'archived'
        AND (?='' OR LOWER(i.name) LIKE ? ESCAPE '\\')
        AND (?='' OR i.type=?)
        AND (?='' OR i.owner_id=?)""" + scope_clause
    values = [q, sql_contains(q), kind, kind, owner_id, owner_id, *scope_values]
    query = f"""WITH visible AS (
        SELECT i.*, COUNT(*) OVER() AS total_estimate
        FROM grc_instances i
        WHERE {where}
    ), paged AS (
        SELECT * FROM visible
        WHERE (?='' OR id>?)
        ORDER BY id
        LIMIT ?
    ), ranked_tests AS (
        SELECT t.instance_control_id, t.judgment, t.tested_at,
               ROW_NUMBER() OVER (PARTITION BY t.instance_control_id ORDER BY t.tested_at DESC, t.id DESC) AS rank
        FROM grc_test_results t
        JOIN grc_instance_controls ic ON ic.id=t.instance_control_id
        JOIN paged p ON p.id=ic.instance_id
    ), latest_tests AS (
        SELECT instance_control_id, judgment FROM ranked_tests WHERE rank=1
    ), approved_exception_controls AS (
        SELECT DISTINCT exception.instance_control_id
        FROM grc_exceptions exception
        JOIN grc_instance_controls ic ON ic.id=exception.instance_control_id
        JOIN paged p ON p.id=ic.instance_id
        WHERE exception.status='active' AND exception.expiry_at IS NOT NULL AND exception.expiry_at>?
    ), control_metrics AS (
        SELECT ic.instance_id, COUNT(*) AS denominator,
               COALESCE(SUM(CASE WHEN t.judgment='passed' THEN 1 ELSE 0 END), 0) AS passed,
               COALESCE(SUM(CASE WHEN t.judgment='failed' THEN 1 ELSE 0 END), 0) AS failed,
               COALESCE(SUM(CASE WHEN t.judgment IS NULL THEN 1 ELSE 0 END), 0) AS untested
        FROM grc_instance_controls ic
        JOIN paged p ON p.id=ic.instance_id
        LEFT JOIN latest_tests t ON t.instance_control_id=ic.id
        GROUP BY ic.instance_id
    ), open_issues AS (
        SELECT ic.instance_id, COUNT(*) AS count
        FROM grc_issues issue
        JOIN grc_instance_controls ic ON ic.id=issue.instance_control_id
        JOIN paged p ON p.id=ic.instance_id
        -- A bound value: the store rewrites a literal 'closed' in any query that
        -- mentions grc_exceptions to the exception status 'cancelled'.
        WHERE issue.status!=?
        GROUP BY ic.instance_id
    ), approved_exceptions AS (
        SELECT ic.instance_id, COUNT(*) AS count
        FROM approved_exception_controls exception
        JOIN grc_instance_controls ic ON ic.id=exception.instance_control_id
        GROUP BY ic.instance_id
    )
    SELECT p.*, owner.display_name AS owner_display_name,
           COALESCE(metrics.denominator, 0) AS summary_denominator,
           COALESCE(metrics.passed, 0) AS summary_passed,
           COALESCE(metrics.failed, 0) AS summary_failed,
           COALESCE(metrics.untested, 0) AS summary_untested,
           COALESCE(issues.count, 0) AS summary_open_issues,
           COALESCE(exceptions.count, 0) AS summary_approved_exceptions
    FROM paged p
    JOIN grc_actors owner ON owner.id=p.owner_id
    LEFT JOIN control_metrics metrics ON metrics.instance_id=p.id
    LEFT JOIN open_issues issues ON issues.instance_id=p.id
    LEFT JOIN approved_exceptions exceptions ON exceptions.instance_id=p.id
    ORDER BY p.id"""
    # One extra row proves that another SQL page exists without computing it.
    rows = s.all(query, (*values, cursor, cursor, limit + 1, at, "closed"))
    has_next = len(rows) > limit
    rows = rows[:limit]
    if rows:
        total_estimate = int(rows[0]["total_estimate"])
    else:
        total_estimate = s.one(f"SELECT COUNT(*) AS n FROM grc_instances i WHERE {where}", tuple(values))["n"]

    include = args.get("include") == "instance_summary"
    data = []
    for row in rows:
        value = {**meta(row), **{key: row[key] for key in ("name", "type", "parent_id", "owner_id", "status")},
                 "owner": {"id": row["owner_id"], "display_name": row["owner_display_name"]},
                 "initial_provisioning": dict(status="completed",
                     published_common_control_count=row["provisioned_count"],
                     provisioned_instance_control_count=row["provisioned_count"], completed_at=row["created_at"])}
        if include:
            denominator, passed, failed, untested = (int(row[key]) for key in ("summary_denominator", "summary_passed", "summary_failed", "summary_untested"))
            value["instance_summary"] = dict(as_of=at, total_common_controls=denominator,
                provisioned_instance_controls=denominator,
                compliance=metric_from_counts(denominator, passed, failed, untested,
                    int(row["summary_approved_exceptions"]), at),
                open_issues=int(row["summary_open_issues"]))
        data.append(value)
    return {"data": data, "page": {"limit": limit,
            "next_cursor": next_cursor(data[-1]["id"]) if data and has_next else None,
            "total_estimate": total_estimate}}


COVERAGE_METRIC = "usable_evidence_control_coverage"


def instance_overview(s, row, p):
    """GET /instances/{instanceId}/overview, evaluated once at the request time (PostgreSQL only)."""

    from gapzero.evidence import service as evidence_service

    at = now()
    states = s.all("""SELECT state.instance_control_id, state.control_key, state.operational_state,
            state.state_group, state.usable_evidence_count, mode.collection_mode
        FROM grc.instance_control_states(?::timestamptz) AS state
        LEFT JOIN grc.instance_control_collection_modes(?::timestamptz) AS mode
          ON mode.instance_control_id = state.instance_control_id
        WHERE state.instance_id = ?
        ORDER BY state.control_key, state.instance_control_id""", (at, at, row["id"]))
    groups = {"healthy": 0, "needs_attention": 0, "testing": 0}
    for state in states:
        groups[state["state_group"]] += 1

    # Automated-collection controls are judged by their test run, not by a
    # reviewed Evidence Version, so they are not in the evidence denominator.
    excluded = [state for state in states if state["collection_mode"] == "automated_collection"]
    eligible = [state for state in states if state["collection_mode"] != "automated_collection"]
    coverage = dict(as_of=at, calculation_version="usable-evidence-v1", metrics=[dict(
        name=COVERAGE_METRIC,
        numerator=sum(state["usable_evidence_count"] > 0 for state in eligible),
        denominator=len(eligible),
        excluded_count=len(excluded),
        exclusions=[f"{state['control_key']} ({state['instance_control_id']}): automated_collection" for state in excluded],
        note="Controls with at least one usable (accepted, unexpired) Evidence Version. "
             "Automated-collection controls are excluded because their test run judges the evidence.",
    )])

    approved_ids = approved_exception_control_ids(s, row["id"], at)
    compliance = metric(rows_for_instance(s, row["id"]), approved_ids, at)
    issues = s.one("""SELECT COUNT(*) AS open,
            COALESCE(SUM(CASE WHEN i.severity IN ('critical','high') THEN 1 ELSE 0 END), 0) AS high_critical
        FROM grc_issues i JOIN grc_instance_controls ic ON ic.id=i.instance_control_id
        WHERE ic.instance_id=? AND i.status!='closed'""", (row["id"],))
    # Same rule as the exception_active state (0041): approved and not expired at as_of.
    exceptions = s.one("""SELECT COUNT(*) AS n FROM grc_exceptions e
        JOIN grc_instance_controls ic ON ic.id=e.instance_control_id
        WHERE ic.instance_id=? AND e.status='active'
          AND e.expiry_at IS NOT NULL AND e.expiry_at > ?::timestamptz""", (row["id"], at))
    evidence = evidence_service.summary(s.connection, instance_id=row["id"])
    total = len(states)
    return dict(
        instance=instance_json(s, row, True), as_of=at,
        linked_instance_controls=dict(total=total, **groups),
        coverage=coverage, compliance=compliance,
        evidence=dict(due=evidence["due_requests"], overdue=evidence["overdue_requests"], approved=evidence["approved_evidence"]),
        tests=dict(passed=compliance["passed"], failed=compliance["failed"],
                   pending=total - compliance["passed"] - compliance["failed"],
                   retest_due=sum(state["operational_state"] == "retest_due" for state in states)),
        issues=dict(open=int(issues["open"]), high_critical=int(issues["high_critical"]),
                    active_exceptions=int(exceptions["n"])),
    )


def control_compliance(s, instance_id, approved_ids, at):
    return metric(rows_for_instance(s, instance_id), approved_ids, at)


def instance_control_register_page(s, instance_id, args, approved_ids, at, actor_id):
    """Return one control-register page without per-row control/actor lookups."""

    limit, cursor = page_request(args)
    display_order, control_key, instance_control_id = instance_control_register_cursor(cursor)
    q = args.get("q", "").strip().casefold()
    domain, judgment = args.get("domain", ""), args.get("latest_judgment", "")
    query = """WITH ranked_tests AS (
        SELECT t.instance_control_id, t.judgment, t.tested_at,
               ROW_NUMBER() OVER (PARTITION BY t.instance_control_id ORDER BY t.tested_at DESC, t.id DESC) AS rank
        FROM grc_test_results t
        JOIN grc_instance_controls scoped ON scoped.id=t.instance_control_id
        WHERE scoped.instance_id=?
    ), latest_tests AS (
        SELECT instance_control_id, judgment, tested_at FROM ranked_tests WHERE rank=1
    ), filtered AS (
        SELECT ic.id AS instance_control_id, cc.id AS common_control_id, cc.control_key, cc.title, cc.domain,
               cc.display_order,
               owner.id AS owner_id, owner.display_name AS owner_display_name,
               latest.judgment AS latest_judgment, latest.tested_at AS latest_tested_at
        FROM grc_instance_controls ic
        JOIN grc_common_controls cc ON cc.id=ic.common_control_id
        JOIN grc_instances instance ON instance.id=ic.instance_id
        LEFT JOIN grc_actors owner ON owner.id=COALESCE(ic.owner_id,instance.owner_id)
        LEFT JOIN latest_tests latest ON latest.instance_control_id=ic.id
        WHERE ic.instance_id=?
          AND (?='' OR cc.domain=?)
          AND (?='' OR COALESCE(latest.judgment, 'untested')=?)
          AND (?='' OR LOWER(cc.control_key || ' ' || cc.title) LIKE ? ESCAPE '\\')
    ), numbered AS (
        SELECT filtered.*, COUNT(*) OVER() AS total_estimate FROM filtered
    )
    SELECT * FROM numbered
    WHERE (? < 0 OR display_order > ?
           OR (display_order = ? AND (control_key > ?
               OR (control_key = ? AND instance_control_id > ?))))
    ORDER BY display_order, control_key, instance_control_id
    LIMIT ?"""
    rows = s.all(query, (instance_id, instance_id, domain, domain, judgment, judgment,
                         q, sql_contains(q), display_order, display_order, display_order,
                         control_key, control_key, instance_control_id, limit + 1))
    has_next = len(rows) > limit
    rows = rows[:limit]
    compliance = control_compliance(s, instance_id, approved_ids, at)
    # Evidence lives only in PostgreSQL (evidence schema); the in-memory store used by unit tests has none.
    evidence_counts = {}
    if s.postgres and rows:
        marks = ",".join("?" * len(rows))
        evidence_counts = {row["instance_control_id"]: int(row["count"]) for row in s.all(
            "SELECT instance_control_id, COUNT(*) AS count FROM evidence.control_evidence_links "
            f"WHERE unlinked_at IS NULL AND instance_control_id IN ({marks}) GROUP BY instance_control_id",
            tuple(row["instance_control_id"] for row in rows))}
    data = [dict(instance_control_id=row["instance_control_id"],
                 common_control={"id": row["common_control_id"], "control_key": row["control_key"],
                                 "title": row["title"], "domain": row["domain"]},
                 owner={"id": row["owner_id"], "display_name": row["owner_display_name"]},
                 permissions=capabilities(actor_id, row["owner_id"]),
                 latest_judgment=row["latest_judgment"] or "untested",
                 latest_tested_at=row["latest_tested_at"],
                 evidence_count=evidence_counts.get(row["instance_control_id"], 0)) for row in rows]
    total_estimate = int(rows[0]["total_estimate"]) if rows else 0
    return dict(instance_id=instance_id, as_of=at, compliance=compliance, data=data,
                page={"limit": limit, "next_cursor": next_instance_control_register_cursor(rows[-1]) if rows and has_next else None,
                      "total_estimate": total_estimate})


def event(s, ic_id, kind, subject_type, subject_id, summary, p):
    s.insert("grc_timeline", dict(id=uid("70"), instance_control_id=ic_id, type=kind,
             subject_type=subject_type, subject_id=subject_id, summary=summary, occurred_at=now(), actor_id=p["actor_id"]))


def create_from_alert(s, data, p, as_exception=False):
    ic = control(s, data["instance_control_id"], p)
    alert = s.one("SELECT * FROM grc_verification_alerts WHERE id=?", (data["alert_id"],))
    if not alert or alert["instance_control_id"] != ic["id"]:
        raise DomainError(409, "Alert does not belong to this Instance Control")
    existing_id = data.get("existing_issue_id")
    row = None
    if existing_id:
        row = s.one("SELECT * FROM grc_issues WHERE id=?", (existing_id,))
        if not row or row["instance_control_id"] != ic["id"] or row["alert_id"] != alert["id"] or alert["resolution_id"] != row["id"]:
            raise DomainError(409, "Existing issue does not match this alert")
        if row["status"] != "open":
            raise DomainError(409, "Only open issues can change workstream")
        expected = "remediation" if as_exception else "exception_review"
        if row["workstream"] != expected:
            raise DomainError(409, "Issue is already in the requested workstream")
    elif alert["resolution_state"] != "open":
        raise DomainError(409, "Alert has already been handled")
    at = now()
    if as_exception:
        expiry, review = stamp(data["expiry_at"]), stamp(data["review_at"])
        # A same-day review/expiry pair is valid. The UI stores review at the
        # beginning of the Seoul day and expiry at the end of it.
        if review <= at or expiry < review:
            raise DomainError(422, "Require now < review_at <= expiry_at")
        if data["exception_type"] == "compensating_control" and not data.get("compensating_controls", "").strip():
            raise DomainError(422, "Compensating controls are required for compensating_control exceptions")
    if not row:
        owner_id = data.get("owner_id") or ic["owner_id"] or p["actor_id"]
        actor(s, owner_id)
        due_at = stamp(data.get("due_at", (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()))
        if due_at < at:
            raise DomainError(422, "Issue due date must be in the future")
        row = dict(id=uid("40"), instance_control_id=ic["id"], alert_id=alert["id"],
                   severity=data.get("severity", "medium"), title=data.get("title", alert["title"]),
                   description=data.get("description", alert["finding_summary"]), owner_id=owner_id,
                   due_at=due_at, status="open", workstream="exception_review" if as_exception else "remediation",
                   created_at=at, created_by=p["actor_id"], updated_at=at, updated_by=p["actor_id"], record_version=1)
        s.insert("grc_issues", row)
        s.execute("UPDATE grc_verification_alerts SET resolution_state='resolved', resolution_id=? WHERE id=?", (row["id"], alert["id"]))
        event(s, ic["id"], "issue_created", "issue", row["id"], "검증 경고에서 개선과제 생성: " + row["title"], p)
    else:
        row.update(workstream="exception_review" if as_exception else "remediation",
                   updated_at=at, updated_by=p["actor_id"], record_version=row["record_version"] + 1)
        s.execute("UPDATE grc_issues SET workstream=?,updated_at=?,updated_by=?,record_version=? WHERE id=?",
                  (row["workstream"], at, p["actor_id"], row["record_version"], row["id"]))
        event(s, ic["id"], "issue_workstream_changed", "issue", row["id"], "예외 검토로 전환" if as_exception else "개선과제로 전환", p)
        if not as_exception:
            active = s.all("SELECT * FROM grc_exceptions WHERE issue_id=? AND status IN ('open','active','expired','draft')", (row["id"],))
            for item in active:
                s.execute("UPDATE grc_exceptions SET status='closed',closure_reason='remediation_resumed',updated_at=?,updated_by=?,record_version=record_version+1 WHERE id=?",
                          (at, p["actor_id"], item["id"]))
                event(s, ic["id"], "exception_status_changed", "exception", item["id"], "예외 종료 및 개선 재개", p)
    if not as_exception:
        return issue_json(s, row, p)
    item = dict(id=uid("50"), issue_id=row["id"], instance_control_id=ic["id"],
                exception_type=data["exception_type"], risk_rationale=data["risk_rationale"],
                compensating_controls=data.get("compensating_controls", ""), residual_risk=data.get("residual_risk", "medium"),
                expiry_at=expiry, review_at=review, status="open", closure_reason=None,
                created_at=at, created_by=p["actor_id"], updated_at=at, updated_by=p["actor_id"], record_version=1)
    s.insert("grc_exceptions", item)
    event(s, ic["id"], "exception_status_changed", "exception", item["id"], "예외 검토 요청: " + data["risk_rationale"], p)
    return exception_json(s, item, p)


MAPPED_INSTANCE_TYPES = {"legal_entity", "service", "system"}

# The published item-level Test & Review plan is the sole source for these
# defaults.  A cadence can describe a manual review as well as a connector
# collection: ``ad_hoc`` means the plan explicitly calls for a manual review
# without a time cadence, while ``event_driven`` waits for its named business
# event.  The snapshot worker separately limits itself to live collectors and
# timer-compatible frequencies, so saving a manual cadence never fabricates a
# provider observation.
PUBLISHED_CONTROL_FREQUENCIES = {
    # Governance: the active policy document is checked monthly for the
    # configured legal-entity evidence scope.
    "GOV-C-02": "monthly",
    # Secure configuration
    "SCF-C-01": "daily", "SCF-C-02": "daily",
    # Human resource security
    "HRS-C-01": "monthly", "HRS-C-02": "annual", "HRS-C-03": "annual",
    # Asset management
    "AST-C-01": "quarterly", "AST-C-02": "monthly", "AST-C-03": "semiannual",
    "AST-C-04": "annual", "AST-C-05": "semiannual", "AST-C-06": "monthly",
    "AST-C-07": "semiannual", "AST-E-01": "monthly", "AST-E-02": "semiannual",
    # Application and system/network security
    "APP-E-01": "daily", "SNS-C-01": "daily",
    # Identity and access management: these established live collector checks
    # are the daily records in the published Test & Review plan.
    "IAM-C-01": "daily", "IAM-C-02": "daily", "IAM-E-01": "daily", "IAM-E-02": "daily",
    # IAM-L-01 reads the same Wazuh manager as SCF-C-02 for endpoint
    # agent, FIM and package collection health.
    "IAM-L-01": "daily",
    # Continuity: AWS Backup status is collected daily; policy and restore
    # exercises remain separate evidence paths.
    "CON-C-01": "daily", "CON-C-07": "daily",
    # The Trivy secret scan is CI/deploy triggered plus a weekly full scan.
    "INF-C-01": "weekly", "INF-E-01": "daily", "INF-E-02": "daily",
    # Information security assurance
    "ISA-C-01": "quarterly", "ISA-C-02": "ad_hoc", "ISA-C-03": "ad_hoc",
    "ISA-C-04": "monthly", "ISA-C-05": "annual",
    # Information security event management
    "IEM-C-01": "daily", "IEM-C-02": "event_driven", "IEM-C-03": "ad_hoc",
    "IEM-C-04": "daily", "IEM-C-05": "daily", "IEM-C-06": "daily", "IEM-C-07": "daily",
    "IEM-C-08": "ad_hoc", "IEM-C-09": "ad_hoc", "IEM-C-10": "ad_hoc", "IEM-C-11": "ad_hoc",
    "IEM-C-12": "ad_hoc", "IEM-C-13": "ad_hoc", "IEM-C-14": "ad_hoc", "IEM-C-15": "ad_hoc",
    "IEM-C-16": "ad_hoc", "IEM-C-17": "ad_hoc", "IEM-C-18": "ad_hoc",
    "IEM-E-01": "monthly", "IEM-E-02": "ad_hoc", "IEM-E-03": "ad_hoc", "IEM-E-04": "ad_hoc",
    # Supplier relationships.  SUP-C-02 and SUP-E-04 have live supply-chain
    # collectors, so they are collected daily like SUP-C-05; supplier
    # onboarding and change reviews remain separate evidence paths.
    "SUP-C-01": "semiannual", "SUP-C-02": "daily", "SUP-C-03": "event_driven",
    "SUP-C-04": "event_driven", "SUP-C-05": "daily", "SUP-C-06": "monthly",
    "SUP-C-07": "event_driven", "SUP-E-04": "daily",
    # Threat and vulnerability management.  TVM-C-01's daily timer is the
    # Prowler component; CI/image and Greenbone-weekly work remain distinct
    # triggers in its published schedule text.
    "TVM-C-01": "daily", "TVM-C-02": "daily", "TVM-C-03": "ad_hoc", "TVM-C-04": "ad_hoc",
    "TVM-C-05": "ad_hoc", "TVM-C-06": "ad_hoc", "TVM-E-01": "ad_hoc", "TVM-E-02": "ad_hoc",
    "TVM-E-03": "event_driven", "TVM-E-04": "ad_hoc",
    # Physical security: C-02 also produces real-time alarms; monthly is the
    # scheduled log-review cadence represented in the control record.
    "PHY-C-01": "quarterly", "PHY-C-02": "monthly", "PHY-C-03": "quarterly", "PHY-L-01": "quarterly",
}


def initial_control_frequency(control_key):
    """Return the published item cadence or the general ad-hoc default."""

    return PUBLISHED_CONTROL_FREQUENCIES.get(control_key, "ad_hoc")


def applicable_catalog(s, instance_type):
    """Published Common Controls a new Instance of this type is provisioned with.

    Legal entities, services and systems receive only the controls mapped to
    their type. Types without a reviewed mapping (business unit, data domain,
    location) keep the full published catalog until one is agreed.
    """
    mapped_type = {"organization": "legal_entity"}.get(instance_type, instance_type)
    if mapped_type not in MAPPED_INSTANCE_TYPES:
        return s.all("SELECT * FROM grc_common_controls WHERE status='published' ORDER BY display_order,id")
    return s.all("""SELECT cc.* FROM grc_common_controls cc
        JOIN grc_common_control_instance_types t ON t.common_control_id=cc.id
        WHERE cc.status='published' AND t.instance_type=?
        ORDER BY cc.display_order,cc.id""", (mapped_type,))


def execute(s, operation, params, data, p, args):
    if operation == "createInstance":
        # The owner defaults to the signed-in caller. A client cannot know the
        # twelve-digit account id of the person at the keyboard, so requiring it
        # in the request body made the form unusable outside the local demo.
        # An explicit owner_id is still honoured when one is supplied.
        owner_id = data.get("owner_id") or p["actor_id"]
        actor(s, owner_id)
        if data.get("parent_id"):
            instance(s, data["parent_id"], p)
        catalog = applicable_catalog(s, data["type"])
        row = dict(id=uid("03"), name=data["name"].strip(), type=data["type"], parent_id=data.get("parent_id"),
                   owner_id=owner_id, status="active", provisioned_count=len(catalog), created_at=now(), created_by=p["actor_id"])
        s.insert("grc_instances", row)
        for cc in catalog:
            s.insert("grc_instance_controls", dict(id=uid("09"), instance_id=row["id"],
                      common_control_id=cc["id"], owner_id=owner_id, created_at=row["created_at"],
                      frequency=initial_control_frequency(cc["control_key"])))
        return instance_json(s, row, True)
    if operation == "listInstances":
        return list_instances_page(s, p, args)
    if operation == "getInstanceOverview":
        if not s.postgres:
            from gapzero.errors import ApiProblem
            raise ApiProblem(501, "OVERVIEW_POSTGRES_REQUIRED", "인스턴스 개요는 PostgreSQL 개발 환경에서 사용할 수 있습니다.")
        return instance_overview(s, instance(s, params["instanceId"], p), p)
    if operation in {"getInstance", "getInstanceControlSummary", "listInstanceControlRegister"}:
        row = instance(s, params["instanceId"], p)
        if operation == "getInstance":
            return instance_json(s, row, True)
        at = now()
        approved_ids = approved_exception_control_ids(s, row["id"], at)
        if operation == "listInstanceControlRegister":
            return instance_control_register_page(s, row["id"], args, approved_ids, at, p["actor_id"])
        rows = rows_for_instance(s, row["id"])
        compliance = metric(rows, approved_ids, at)
        if operation == "getInstanceControlSummary":
            domains = s.all("SELECT domain, MIN(display_order) AS n FROM grc_common_controls WHERE status='published' GROUP BY domain ORDER BY n")
            failures = sorted((r for r in rows if r["judgment"] == "failed"), key=lambda r: (r["priority"], r["id"]))[:5]
            return dict(instance_id=row["id"], as_of=now(), compliance=compliance,
                domains=[dict(domain=d["domain"], display_order=i, compliance=metric([r for r in rows if r["domain"] == d["domain"]], approved_ids, at))
                         for i, d in enumerate(domains)],
                top_failures=[dict(instance_control_id=r["id"], common_control={"id": r["common_control_id"],
                                  "control_key": r["control_key"], "title": r["title"], "domain": r["domain"]},
                                   latest_judgment="failed", priority=i + 1) for i, r in enumerate(failures)])
    if operation in {"getInstanceControl", "listInstanceControlVerificationAlerts", "getInstanceControlTimeline"}:
        ic = control(s, params["instanceControlId"], p)
        if operation == "getInstanceControl":
            scope = instance(s, ic["instance_id"], p)
            return {**meta(ic, actor=scope["created_by"]), **ic, "common_control": common(s, ic["common_control_id"]),
                    "instance": {key: scope[key] for key in ("id", "name", "type")},
                    "frequency": ic["frequency"], "operational_state": "not_ready"}
        if operation == "listInstanceControlVerificationAlerts":
            rows = s.all("SELECT * FROM grc_verification_alerts WHERE instance_control_id=? ORDER BY id", (ic["id"],))
            return page([{**meta(a, a["detected_at"], a["reported_by"]), **a, "reported_by": actor(s, a["reported_by"])} for a in rows], args)
        if s.postgres:
            from gapzero.control_history import list_history
            return list_history(s.connection, ic["id"], args)
        rows = s.all("SELECT * FROM grc_timeline WHERE instance_control_id=? ORDER BY occurred_at DESC,id DESC", (ic["id"],))
        return page([{**e, "actor": actor(s, e["actor_id"]), "transition": None} for e in rows], args)
    if operation == "createIssueRecord":
        return create_from_alert(s, data, p)
    if operation == "createExceptionRecord":
        return create_from_alert(s, data, p, True)
    if operation == "getIssue":
        row = s.one("SELECT * FROM grc_issues WHERE id=?", (params["issueId"],))
        if not row:
            raise DomainError(404, "Issue not found")
        return issue_json(s, row, p)
    if operation in {"listIssues", "listExceptions"}:
        is_issue = operation == "listIssues"
        table = "grc_issues" if is_issue else "grc_exceptions"
        rows = s.all(f"SELECT r.*, ic.instance_id AS scope_id FROM {table} r JOIN grc_instance_controls ic ON ic.id=r.instance_control_id ORDER BY r.id")
        results = []
        # One batch query for every Issue's closure_eligibility instead of one per row.
        eligibilities = closure_eligibilities(s, [row["id"] for row in rows]) if is_issue else {}
        for row in rows:
            if not permitted(p, row.pop("scope_id")):
                continue
            value = issue_json(s, row, p, eligibilities.get(row["id"])) if is_issue else exception_json(s, row, p)
            keys = ("status", "owner_id", "instance_control_id", "workstream") if is_issue else ("status", "instance_control_id", "expiry_state")
            if any(args.get(key) and value.get(key) != args[key] for key in keys):
                continue
            before, field = ("due_before", "due_at") if is_issue else ("expiry_before", "expiry_at")
            if args.get(before) and value[field] >= stamp(args[before]):
                continue
            results.append(value)
        return page(results, args)
    raise DomainError(501, "Operation belongs to another workstream")
