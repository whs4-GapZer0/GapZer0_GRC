"""Operator-only readiness check: DB/configuration reads, no OpenAI calls."""
import argparse
import json
import sys

from framework_repository import application_connection
from gapzero.ai_assist.config import Settings
from gapzero.ai_assist.usage import reservation
from gapzero.errors import ApiProblem

TABLES = ("grc.instances", "grc.instance_controls", "evidence.control_evidence_links",
          "evidence.evidence_versions", "evidence.evidence_version_reviews", "evidence.evidence_requests",
          "testing.test_runs", "workflow.issues", "workflow.exceptions", "workflow.control_events",
          "audit.audit_events", "audit.audit_streams", "ai_assist.requests")


def schema_check(factory=application_connection):
    with factory() as db:
        db.execute("SET TRANSACTION READ ONLY")
        db.execute("SET LOCAL statement_timeout = '3s'")
        missing = [table for table in TABLES if not db.execute("SELECT to_regclass(%s)", (table,)).fetchone()[0]]
        if missing:
            return {"schema_ready": False, "missing_tables": missing}
        access = db.execute("""SELECT has_schema_privilege(current_user,'ai_assist','USAGE'),
            has_table_privilege(current_user,'ai_assist.requests','SELECT'),
            has_table_privilege(current_user,'ai_assist.requests','INSERT'),
            has_table_privilege(current_user,'ai_assist.requests','UPDATE')""").fetchone()
        return {"schema_ready": all(access), "usage_permissions": dict(zip(("usage", "select", "insert", "update"), access))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema-only", action="store_true", help="check DB before AI activation, without requiring a key")
    args = parser.parse_args()
    try:
        result = schema_check()
        if not args.schema_only:
            settings = Settings.load({})
            tokens, cost = reservation(settings)
            result.update(model=settings.model, daily_budget_usd=settings.daily_micro_usd / 1_000_000,
                          max_reserved_tokens=tokens, max_reserved_per_request_usd=cost / 1_000_000)
        result["provider_called"] = False
        print(json.dumps(result))
        return 0 if result["schema_ready"] else 1
    except ApiProblem as error:
        print(json.dumps({"ready": False, "code": error.code, "provider_called": False}))
    except Exception:
        print(json.dumps({"ready": False, "code": "AI_DATABASE_NOT_READY", "provider_called": False}))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
