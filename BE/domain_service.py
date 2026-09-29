"""Domain service for the Instance / Issues / Exceptions WBS."""
import base64
import secrets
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
    return "tenant_admin" in p.get("roles", []) or instance_id in p.get("instance_ids", [])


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
    return s.all("""SELECT ic.*, cc.domain, cc.display_order,
        (SELECT judgment FROM grc_test_results t WHERE t.instance_control_id=ic.id
          ORDER BY tested_at DESC, id DESC LIMIT 1) AS judgment,
        (SELECT tested_at FROM grc_test_results t WHERE t.instance_control_id=ic.id
          ORDER BY tested_at DESC, id DESC LIMIT 1) AS tested_at,
        (SELECT priority FROM grc_test_results t WHERE t.instance_control_id=ic.id
          ORDER BY tested_at DESC, id DESC LIMIT 1) AS priority
        FROM grc_instance_controls ic JOIN grc_common_controls cc ON cc.id=ic.common_control_id
        WHERE ic.instance_id=? ORDER BY ic.id""", (instance_id,))


def metric(s, rows):
    at, ids = now(), {row["id"] for row in rows}
    approved = s.all("SELECT instance_control_id, expiry_at FROM grc_exceptions WHERE status='active'")
    passed = sum(row["judgment"] == "passed" for row in rows)
    return dict(as_of=at, calculation_version="latest-effective-v1", numerator=passed,
                denominator=len(rows), passed=passed,
                failed=sum(row["judgment"] == "failed" for row in rows),
                untested=sum(row["judgment"] is None for row in rows),
                approved_exceptions=len({e["instance_control_id"] for e in approved
                                         if e["instance_control_id"] in ids and e["expiry_at"] and e["expiry_at"] > at}))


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
        value["instance_summary"] = dict(as_of=now(), total_common_controls=len(rows),
            provisioned_instance_controls=len(rows), compliance=metric(s, rows), open_issues=opened)
    return value


def evidence_counts(s, instance_id):
    """Overview evidence block, taken from GET /evidence/summary?instance_id=... so the two never disagree.

    due + overdue = every request still waiting for evidence (they never overlap);
    approved = evidence assets with a usable (accepted, unexpired) version now.
    """
    if not s.postgres:
        # The local SQLite store has no evidence tables.
        return dict(due=0, overdue=0, approved=0)
    from gapzero.evidence import service as evidence_service
    summary = evidence_service.summary(s.connection, instance_id=instance_id)
    return dict(due=summary["due_requests"], overdue=summary["overdue_requests"], approved=summary["approved_evidence"])


def issue_json(s, row, p):
    ic = control(s, row["instance_control_id"], p)
    blockers = ["no_passing_retest"]
    if row["status"] != "pending_retest":
        blockers.append("issue_not_in_pending_retest")
    if row["workstream"] == "exception_review":
        blockers.append("exception_workstream_active")
    return {**row, **meta(row), "instance_control": reference(s, ic), "owner": actor(s, row["owner_id"]),
            "closed_at": row.get("closed_at"), "closure_eligibility": {"can_close": False, "passing_retest_id": None, "blockers": blockers}}


def exception_json(s, row, p):
    at = datetime.now(timezone.utc)
    expiry = datetime.fromisoformat(row["expiry_at"].replace("Z", "+00:00")) if row["expiry_at"] else at
    state = "active" if not row["expiry_at"] else "expired" if expiry <= at else "expiring_within_7_days" if expiry <= at + timedelta(days=7) else "active"
    return {**row, **meta(row), "expiry_state": state, "closure_reason": row.get("closure_reason"), "supersedes_id": None,
            "instance_control": reference(s, control(s, row["instance_control_id"], p))}


def page(items, args):
    try:
        limit = int(args.get("limit", 50))
        if not 1 <= limit <= 100:
            raise ValueError()
        cursor, start = args.get("cursor"), 0
        if cursor:
            last = base64.b64decode(cursor.encode(), altchars=b"-_", validate=True).decode()
            start = next(i + 1 for i, item in enumerate(items) if item.get("id", item.get("instance_control_id")) == last)
    except (ValueError, StopIteration, UnicodeError):
        raise DomainError(422, "Invalid limit or cursor")
    data = items[start:start + limit]
    last_id = data[-1].get("id", data[-1].get("instance_control_id")) if data else None
    cursor = base64.urlsafe_b64encode(last_id.encode()).decode() if data and start + limit < len(items) else None
    return {"data": data, "page": {"limit": limit, "next_cursor": cursor, "total_estimate": len(items)}}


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
        if review <= at or expiry <= review:
            raise DomainError(422, "Require now < review_at < expiry_at")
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
                compensating_controls=data["compensating_controls"], residual_risk=data.get("residual_risk", "medium"),
                expiry_at=expiry, review_at=review, status="open", closure_reason=None,
                created_at=at, created_by=p["actor_id"], updated_at=at, updated_by=p["actor_id"], record_version=1)
    s.insert("grc_exceptions", item)
    event(s, ic["id"], "exception_status_changed", "exception", item["id"], "예외 검토 요청: " + data["risk_rationale"], p)
    return exception_json(s, item, p)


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
        catalog = s.all("SELECT * FROM grc_common_controls WHERE status='published' ORDER BY display_order,id")
        row = dict(id=uid("03"), name=data["name"].strip(), type=data["type"], parent_id=data.get("parent_id"),
                   owner_id=owner_id, status="active", provisioned_count=len(catalog), created_at=now(), created_by=p["actor_id"])
        s.insert("grc_instances", row)
        for cc in catalog:
            s.insert("grc_instance_controls", dict(id=uid("09"), instance_id=row["id"],
                      common_control_id=cc["id"], owner_id=owner_id, created_at=row["created_at"]))
        return instance_json(s, row, True)
    if operation == "listInstances":
        rows = s.all("SELECT * FROM grc_instances ORDER BY id")
        q = args.get("q", "").strip().casefold()
        return page([instance_json(s, row, args.get("include") == "instance_summary") for row in rows
            if permitted(p, row["id"]) and (not q or q in row["name"].casefold())
            and (not args.get("type") or row["type"] == args["type"])
            and (not args.get("owner_id") or row["owner_id"] == args["owner_id"])], args)
    if operation in {"getInstance", "getInstanceOverview", "getInstanceControlSummary", "listInstanceControlRegister"}:
        row = instance(s, params["instanceId"], p)
        if operation == "getInstance":
            return instance_json(s, row, True)
        rows = rows_for_instance(s, row["id"])
        compliance = metric(s, rows)
        if operation == "getInstanceOverview":
            at = now()
            opened = s.all("""SELECT i.severity FROM grc_issues i JOIN grc_instance_controls ic
                ON ic.id=i.instance_control_id WHERE ic.instance_id=? AND i.status!='closed'""", (row["id"],))
            return dict(instance=instance_json(s, row, True), as_of=at,
                # operational_state 계산 방식이 아직 미정 — 은서님 확인 후 A안(운영 뷰 표준화) 또는
                # B안(domain_service 자체 계산) 중 하나로 채울 예정. 그때까지 total만 실제 값.
                linked_instance_controls=dict(total=len(rows), healthy=0, needs_attention=0, testing=0),
                # 담을 지표가 아직 미정 — 스펙 작성자(은서님) 확인 후 채울 예정.
                coverage=dict(as_of=at, calculation_version="pending", metrics=[]),
                compliance=compliance,
                evidence=evidence_counts(s, row["id"]),
                # retest_due는 재시험 기한 데이터가 아직 채워지지 않아 0.
                tests=dict(passed=compliance["passed"], failed=compliance["failed"],
                           pending=compliance["untested"], retest_due=0),
                issues=dict(open=len(opened), high_critical=sum(i["severity"] in ("critical", "high") for i in opened),
                            active_exceptions=compliance["approved_exceptions"]),
                # 검토 기간 규칙이 아직 미정 — 정해질 때까지 기준 시각과 빈 목록.
                next_review_window=dict(due_before=at, instance_control_ids=[]))
        if operation == "getInstanceControlSummary":
            domains = s.all("SELECT domain, MIN(display_order) AS n FROM grc_common_controls WHERE status='published' GROUP BY domain ORDER BY n")
            failures = sorted((r for r in rows if r["judgment"] == "failed"), key=lambda r: (r["priority"], r["id"]))[:5]
            return dict(instance_id=row["id"], as_of=now(), compliance=compliance,
                domains=[dict(domain=d["domain"], display_order=i, compliance=metric(s, [r for r in rows if r["domain"] == d["domain"]]))
                         for i, d in enumerate(domains)],
                top_failures=[dict(instance_control_id=r["id"], common_control=common(s, r["common_control_id"]),
                                   latest_judgment="failed", priority=i + 1) for i, r in enumerate(failures)])
        register = [dict(instance_control_id=r["id"], common_control=common(s, r["common_control_id"]),
                         owner=actor(s, r["owner_id"]), latest_judgment=r["judgment"] or "untested",
                         latest_tested_at=r["tested_at"], evidence_count=0) for r in rows]
        q = args.get("q", "").strip().casefold()
        register = [r for r in register if (not args.get("domain") or r["common_control"]["domain"] == args["domain"])
                    and (not args.get("latest_judgment") or r["latest_judgment"] == args["latest_judgment"])
                    and (not q or q in (r["common_control"]["control_key"] + " " + r["common_control"]["title"]).casefold())]
        return dict(instance_id=row["id"], as_of=now(), compliance=compliance, **page(register, args))
    if operation in {"getInstanceControl", "listInstanceControlVerificationAlerts", "getInstanceControlTimeline"}:
        ic = control(s, params["instanceControlId"], p)
        if operation == "getInstanceControl":
            scope = instance(s, ic["instance_id"], p)
            return {**meta(ic, actor=scope["created_by"]), **ic, "common_control": common(s, ic["common_control_id"]),
                    "instance": {key: scope[key] for key in ("id", "name", "type")},
                    "frequency": "ad_hoc", "operational_state": "not_ready"}
        if operation == "listInstanceControlVerificationAlerts":
            rows = s.all("SELECT * FROM grc_verification_alerts WHERE instance_control_id=? ORDER BY id", (ic["id"],))
            return page([{**meta(a, a["detected_at"], a["reported_by"]), **a, "reported_by": actor(s, a["reported_by"])} for a in rows], args)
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
        for row in rows:
            if not permitted(p, row.pop("scope_id")):
                continue
            value = issue_json(s, row, p) if is_issue else exception_json(s, row, p)
            keys = ("status", "owner_id", "instance_control_id", "workstream") if is_issue else ("status", "instance_control_id", "expiry_state")
            if any(args.get(key) and value.get(key) != args[key] for key in keys):
                continue
            before, field = ("due_before", "due_at") if is_issue else ("expiry_before", "expiry_at")
            if args.get(before) and value[field] >= stamp(args[before]):
                continue
            results.append(value)
        return page(results, args)
    raise DomainError(501, "Operation belongs to another workstream")
