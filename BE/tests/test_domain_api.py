import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from jsonschema import Draft202012Validator, FormatChecker
from app import create_app, load_openapi, default_spec_path
from domain_store import Store, Session
from domain_service import metric, now
from seed_demo import seed_demo

ACTOR = "100000000001"
SCOPE = "030001000001"
CONTROL = "090001000002"
OTHER_CONTROL = "090001000018"


def mapped_control_count(s, instance_type):
    return s.one("""SELECT COUNT(*) AS n FROM grc_common_controls cc
        JOIN grc_common_control_instance_types t ON t.common_control_id=cc.id
        WHERE cc.status='published' AND t.instance_type=?""", (instance_type,))["n"]


class ComplianceMetricTest(unittest.TestCase):
    def test_active_exception_stays_in_the_denominator_without_counting_as_pass(self):
        result = metric([
            {"id": "passed", "judgment": "passed"},
            {"id": "exception", "judgment": "failed"},
            {"id": "failed", "judgment": "failed"},
        ], {"exception"}, datetime(2026, 10, 3, tzinfo=timezone.utc))
        # 보강안 §1: the denominator is every provisioned control; the
        # exception is reported separately and is not a pass.
        self.assertEqual(result["denominator"], 3)
        self.assertEqual(result["numerator"], 1)
        self.assertEqual(result["passed"], 1)
        self.assertEqual(result["failed"], 2)
        self.assertEqual(result["approved_exceptions"], 1)


class DomainApiTest(unittest.TestCase):
    def test_postgres_only_catalog_routes_fail_cleanly_in_sqlite_demo(self):
        path = "/api/v1/framework-releases/050001000001/080001000001"
        # This case simulates unavailable PostgreSQL, independently of another
        # test suite or developer's DATABASE_URL/DB_HOST configuration.
        with patch.object(self.app.config["FRAMEWORK_READER"], "connection_factory",
                          side_effect=RuntimeError("Test catalog is unavailable")) as connect:
            for suffix in ("", "/instance-controls"):
                response = self.client.get(path + suffix)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json["code"], "CATALOG_UNAVAILABLE")
            self.assertEqual(connect.call_count, 2)

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = Store(Path(self.directory.name) / "test.sqlite3")
        self.store.initialize_local()
        seed_demo(self.store)
        self.app = create_app(config={"TESTING": True, "LOCAL_DEMO": True, "DOMAIN_STORE": self.store})
        self.client = self.app.test_client()
        self.spec = load_openapi(default_spec_path())
        self.alert = self.client.get(f"/api/v1/instance-controls/{CONTROL}/verification-alerts").json["data"][0]

    def post(self, path, data, key=None, client=None, **kwargs):
        return (client or self.client).post("/api/v1" + path, json=data,
                    headers={"Idempotency-Key": key or str(uuid4())}, **kwargs)

    def issue_body(self):
        return {"instance_control_id": CONTROL, "alert_id": self.alert["id"]}

    def exception_body(self):
        return {**self.issue_body(), "exception_type": "risk_acceptance",
                "risk_rationale": "승인 검토 요청", "compensating_controls": "일일 수동 검토",
                "expiry_at": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
                "review_at": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()}

    def validate(self, schema, response, status=200):
        self.assertEqual(response.status_code, status, response.json)
        root = {"$ref": "#/components/schemas/" + schema, "components": self.spec["components"]}
        Draft202012Validator(root, format_checker=FormatChecker()).validate(response.json)
        return response.json

    def test_instance_creation_atomic_published_only_and_idempotency(self):
        with self.store.transaction(write=True) as s:
            s.insert("grc_common_controls", dict(id="089999999999", control_key="DRAFT", title="Draft", domain="Draft", display_order=999, status="draft"))
            s.insert("grc_common_control_instance_types", dict(common_control_id="089999999999", instance_type="service"))
            count = mapped_control_count(s, "service")
        body = {"name": "새 서비스", "type": "service", "owner_id": ACTOR}
        key = str(uuid4())
        response = self.post("/instances", body, key)
        value = self.validate("Instance", response, 201)
        self.assertTrue(value["id"].startswith("03"))
        self.assertEqual(value["initial_provisioning"]["provisioned_instance_control_count"], count)
        self.assertEqual(value["instance_summary"]["compliance"]["denominator"], count)
        self.assertEqual(value["instance_summary"]["compliance"]["untested"], count)
        self.assertEqual(response.headers["Location"], "/api/v1/instances/" + value["id"])
        replay = self.post("/instances", body, key)
        self.assertEqual(replay.json, value)
        self.assertEqual(replay.headers["Location"], response.headers["Location"])
        self.assertEqual(self.post("/instances", {**body, "name": "변경"}, key).status_code, 409)
        with self.store.transaction() as s:
            self.assertEqual(s.one("SELECT COUNT(*) AS n FROM grc_instance_controls WHERE instance_id=?", (value["id"],))["n"], count)

    def test_instance_creation_provisions_only_controls_mapped_to_its_type(self):
        """Legal entities, services and systems get their reviewed control sets."""
        expected = {"legal_entity": 74, "service": 24, "system": 35}
        for instance_type, count in expected.items():
            with self.subTest(instance_type=instance_type):
                created = self.validate("Instance", self.post("/instances", {"name": instance_type, "type": instance_type}), 201)
                self.assertEqual(created["initial_provisioning"]["provisioned_instance_control_count"], count)
                with self.store.transaction() as s:
                    keys = {r["control_key"] for r in s.all("""SELECT cc.control_key FROM grc_instance_controls ic
                        JOIN grc_common_controls cc ON cc.id=ic.common_control_id WHERE ic.instance_id=?""", (created["id"],))}
                self.assertEqual(len(keys), count)
        with self.store.transaction() as s:
            self.assertEqual(s.one("""SELECT t.instance_type FROM grc_common_control_instance_types t
                JOIN grc_common_controls cc ON cc.id=t.common_control_id WHERE cc.control_key='SCF-C-02'""")["instance_type"], "system")
            published = s.one("SELECT COUNT(*) AS n FROM grc_common_controls WHERE status='published'")["n"]
        # Types without a reviewed mapping keep the full published catalog.
        unmapped = self.validate("Instance", self.post("/instances", {"name": "사업부", "type": "business_unit"}), 201)
        self.assertEqual(unmapped["initial_provisioning"]["provisioned_instance_control_count"], published)

    def test_instance_creation_applies_published_connector_cadences(self):
        legal_entity = self.validate("Instance", self.post("/instances", {"name": "cadence legal", "type": "legal_entity"}), 201)
        service = self.validate("Instance", self.post("/instances", {"name": "cadence service", "type": "service"}), 201)
        system = self.validate("Instance", self.post("/instances", {"name": "cadence system", "type": "system"}), 201)
        with self.store.transaction() as s:
            legal_cadences = {
                row["control_key"]: row["frequency"]
                for row in s.all("""SELECT control.frequency, common.control_key
                                  FROM grc_instance_controls AS control
                                  JOIN grc_common_controls AS common ON common.id = control.common_control_id
                                  WHERE control.instance_id=?""", (legal_entity["id"],))
            }
            service_cadences = {
                row["control_key"]: row["frequency"]
                for row in s.all("""SELECT control.frequency, common.control_key
                                  FROM grc_instance_controls AS control
                                  JOIN grc_common_controls AS common ON common.id = control.common_control_id
                                  WHERE control.instance_id=?""", (service["id"],))
            }
            system_cadences = {
                row["control_key"]: row["frequency"]
                for row in s.all("""SELECT control.frequency, common.control_key
                                  FROM grc_instance_controls AS control
                                  JOIN grc_common_controls AS common ON common.id = control.common_control_id
                                  WHERE control.instance_id=?""", (system["id"],))
            }
        self.assertEqual(legal_cadences["PHY-C-01"], "quarterly")
        self.assertEqual(legal_cadences["SUP-C-06"], "monthly")
        self.assertEqual(legal_cadences["GOV-C-02"], "monthly")
        self.assertEqual(legal_cadences["SUP-C-02"], "daily")
        self.assertEqual(legal_cadences["SUP-C-05"], "daily")
        self.assertEqual(legal_cadences["SUP-E-04"], "daily")
        self.assertEqual(legal_cadences["IEM-C-02"], "event_driven")
        self.assertEqual(service_cadences["IAM-C-01"], "daily")
        self.assertEqual(service_cadences["IAM-C-02"], "daily")
        self.assertEqual(service_cadences["IAM-E-01"], "daily")
        self.assertEqual(service_cadences["IAM-L-01"], "daily")
        self.assertEqual(system_cadences["CON-C-01"], "daily")
        self.assertEqual(system_cadences["CON-C-07"], "daily")
        self.assertEqual(system_cadences["INF-C-01"], "weekly")
        self.assertEqual(system_cadences["IEM-C-01"], "daily")
        self.assertEqual(system_cadences["TVM-C-01"], "daily")
        self.assertEqual(system_cadences["IAM-E-02"], "daily")

    def test_instance_control_detail_exposes_its_persisted_published_cadence(self):
        response = self.validate("InstanceControl", self.client.get(f"/api/v1/instance-controls/{CONTROL}"))
        with self.store.transaction() as s:
            expected = s.one("SELECT frequency FROM grc_instance_controls WHERE id=?", (CONTROL,))["frequency"]
        self.assertEqual(response["frequency"], expected)

    def test_transaction_rolls_back_provisioning_failure(self):
        original = Session.insert
        def broken(session, table, data):
            original(session, table, data)
            if table == "grc_instance_controls":
                raise RuntimeError("simulated storage failure")
        with patch.object(Session, "insert", broken):
            response = self.post("/instances", {"name": "rollback", "type": "service", "owner_id": ACTOR})
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("simulated", response.get_data(as_text=True))
        with self.store.transaction() as s:
            self.assertEqual(s.one("SELECT COUNT(*) AS n FROM grc_instances")["n"], 4)
            self.assertEqual(s.one("SELECT COUNT(*) AS n FROM grc_idempotency")["n"], 0)

    def test_instance_filters_pagination_and_response_contract(self):
        first = self.validate("InstancePage", self.client.get("/api/v1/instances?include=instance_summary&limit=2"))
        second = self.client.get("/api/v1/instances", query_string={"limit": 2, "cursor": first["page"]["next_cursor"]}).json
        self.assertEqual(len({r["id"] for r in first["data"] + second["data"]}), 4)
        self.assertIsNone(second["page"]["next_cursor"])
        filtered = self.client.get("/api/v1/instances", query_string={"q": "서비스", "type": "service"}).json
        self.assertEqual([r["id"] for r in filtered["data"]], [SCOPE])
        self.assertEqual(self.client.get("/api/v1/instances?limit=0").status_code, 422)
        self.assertEqual(self.client.get("/api/v1/instances?cursor=bad!").status_code, 422)
        self.assertEqual(self.client.get("/api/v1/instances?q=x").status_code, 422)
        self.assertEqual(self.client.get("/api/v1/instances/039999999999").status_code, 404)

    def test_archived_instances_leave_the_list_but_stay_readable(self):
        listed = self.client.get("/api/v1/instances?include=instance_summary").json["data"]
        archived = next(row for row in listed if row["id"] != SCOPE)
        with self.store.transaction(write=True) as s:
            s.execute("UPDATE grc_instances SET status='archived' WHERE id=?", (archived["id"],))
        page = self.validate("InstancePage", self.client.get("/api/v1/instances?include=instance_summary"))
        self.assertEqual([row["id"] for row in page["data"]], [row["id"] for row in listed if row != archived])
        searched = self.client.get("/api/v1/instances", query_string={"q": archived["name"]}).json["data"]
        self.assertNotIn(archived["id"], [row["id"] for row in searched])
        detail = self.client.get(f"/api/v1/instances/{archived['id']}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json["status"], "retired")

    def test_latest_test_only_top_five_and_zero_domain(self):
        result = self.validate("InstanceControlSummary", self.client.get(f"/api/v1/instances/{SCOPE}/control-summary"))
        self.assertEqual(len(result["top_failures"]), 5)
        target = result["top_failures"][0]["instance_control_id"]
        with self.store.transaction(write=True) as s:
            s.insert("grc_test_results", dict(id="299999999999", instance_control_id=target, judgment="passed", tested_at=now(), priority=1))
            s.insert("grc_common_controls", dict(id="089999999999", control_key="NEW", title="New", domain="Zero domain", display_order=999, status="published"))
        changed = self.client.get(f"/api/v1/instances/{SCOPE}/control-summary").json
        self.assertNotIn(target, [r["instance_control_id"] for r in changed["top_failures"]])
        self.assertEqual(changed["compliance"]["passed"], result["compliance"]["passed"] + 1)
        self.assertEqual(changed["compliance"]["denominator"], result["compliance"]["denominator"])
        zero = next(d for d in changed["domains"] if d["domain"] == "Zero domain")
        self.assertEqual(zero["compliance"]["denominator"], 0)
        self.validate("InstanceControlRegister", self.client.get(f"/api/v1/instances/{SCOPE}/instance-controls?latest_judgment=failed"))
        self.validate("InstanceControl", self.client.get(f"/api/v1/instance-controls/{CONTROL}"))

    def test_instance_control_register_uses_catalog_control_order_across_pages(self):
        """The register follows the catalog sequence, not random instance-control IDs."""

        instance_id = "039999999999"
        expected = ["GOV-C-01", "GOV-C-02", "APP-E-01"]
        with self.store.transaction(write=True) as s:
            s.insert("grc_instances", dict(id=instance_id, name="정렬 검증", type="system", parent_id=None,
                     owner_id=ACTOR, status="active", provisioned_count=len(expected),
                     created_at=now(), created_by=ACTOR))
            for control_key, instance_control_id in zip(expected, ["099999999903", "099999999901", "099999999902"]):
                common_control = s.one("SELECT id FROM grc_common_controls WHERE control_key=?", (control_key,))
                s.insert("grc_instance_controls", dict(id=instance_control_id, instance_id=instance_id,
                         common_control_id=common_control["id"], owner_id=ACTOR, created_at=now()))

        control_keys, cursor = [], None
        for _ in expected:
            page = self.validate("InstanceControlRegister", self.client.get(
                f"/api/v1/instances/{instance_id}/instance-controls",
                query_string={"limit": 1, **({"cursor": cursor} if cursor else {})},
            ))
            control_keys.extend(row["common_control"]["control_key"] for row in page["data"])
            cursor = page["page"]["next_cursor"]

        self.assertEqual(control_keys, expected)
        self.assertIsNone(cursor)

    def test_instance_directory_reads_are_batched_and_summary_reads_exceptions_once(self):
        """A 121-control Instance must not issue one SQL read per register row."""

        original = Session.execute
        calls = []

        def counted(session, sql, values=()):
            calls.append(sql)
            return original(session, sql, values)

        with patch.object(Session, "execute", counted):
            directory = self.client.get("/api/v1/instances?include=instance_summary&limit=100")
        self.validate("InstancePage", directory)
        self.assertLessEqual(len(calls), 2)
        self.assertEqual(directory.headers["Cache-Control"], "private, max-age=10, must-revalidate")
        self.assertEqual(directory.headers["Vary"], "Cookie")

        calls.clear()
        with patch.object(Session, "execute", counted):
            register = self.client.get(f"/api/v1/instances/{SCOPE}/instance-controls?limit=100")
        self.validate("InstanceControlRegister", register)
        self.assertEqual(len(register.json["data"]), 100)
        self.assertLessEqual(len(calls), 5)

        calls.clear()
        with patch.object(Session, "execute", counted):
            summary = self.client.get(f"/api/v1/instances/{SCOPE}/control-summary")
        self.validate("InstanceControlSummary", summary)
        self.assertEqual(sum("grc_exceptions" in sql for sql in calls), 1)
        self.assertLessEqual(len(calls), 5)

    def test_alert_issue_detail_and_scope_timeline(self):
        self.validate("VerificationAlertPage", self.client.get(f"/api/v1/instance-controls/{CONTROL}/verification-alerts"))
        self.assertEqual(self.client.get("/api/v1/issues").json["data"], [])
        self.assertEqual(self.post("/issues", {**self.issue_body(), "instance_control_id": OTHER_CONTROL}).status_code, 409)
        item = self.validate("Issue", self.post("/issues", self.issue_body()), 201)
        self.validate("Issue", self.client.get("/api/v1/issues/" + item["id"]))
        self.assertEqual(self.post("/issues", self.issue_body()).status_code, 409)
        alerts = self.client.get(f"/api/v1/instance-controls/{CONTROL}/verification-alerts").json["data"]
        self.assertEqual(alerts[0]["resolution_id"], item["id"])
        self.validate("IssuePage", self.client.get("/api/v1/issues?instance_control_id=" + CONTROL))
        self.assertEqual(self.client.get("/api/v1/issues?instance_control_id=" + OTHER_CONTROL).json["data"], [])
        timeline = self.validate("TimelineEventPage", self.client.get(f"/api/v1/instance-controls/{CONTROL}/timeline"))
        self.assertIn(item["id"], [event["subject_id"] for event in timeline["data"]])
        self.assertFalse(item["closure_eligibility"]["can_close"])

    def test_exception_create_conversion_and_history(self):
        item = self.validate("Exception", self.post("/exceptions", self.exception_body()), 201)
        self.assertEqual(item["status"], "open")
        self.assertEqual(item["expiry_state"], "expiring_within_7_days")
        issue_id = item["issue_id"]
        reopened = self.validate("Issue", self.post("/issues", {**self.issue_body(), "existing_issue_id": issue_id}), 201)
        self.assertEqual(reopened["workstream"], "remediation")
        self.assertEqual(reopened["record_version"], 2)
        old = self.client.get("/api/v1/exceptions").json["data"][0]
        self.assertEqual(old["status"], "closed")
        again = self.validate("Exception", self.post("/exceptions", {**self.exception_body(), "existing_issue_id": issue_id}), 201)
        self.assertNotEqual(again["id"], item["id"])
        self.assertEqual(self.post("/exceptions", {**self.exception_body(), "existing_issue_id": issue_id}).status_code, 409)
        self.validate("ExceptionPage", self.client.get("/api/v1/exceptions?expiry_state=expiring_within_7_days"))
        with self.store.transaction() as s:
            self.assertEqual(s.one("SELECT COUNT(*) AS n FROM grc_issues")["n"], 1)
            self.assertEqual(s.one("SELECT COUNT(*) AS n FROM grc_timeline WHERE type='issue_workstream_changed'")["n"], 2)

    def test_invalid_exception_dates_leave_alert_unconsumed(self):
        data = {**self.exception_body(), "review_at": "2000-01-01T00:00:00Z"}
        self.assertEqual(self.post("/exceptions", data).status_code, 422)
        with self.store.transaction() as s:
            self.assertEqual(s.one("SELECT COUNT(*) AS n FROM grc_issues")["n"], 0)
            self.assertEqual(s.one("SELECT resolution_state FROM grc_verification_alerts WHERE id=?", (self.alert["id"],))["resolution_state"], "open")

    def test_exception_allows_review_and_expiry_at_the_same_time(self):
        timestamp = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
        response = self.post("/exceptions", {**self.exception_body(), "review_at": timestamp, "expiry_at": timestamp})
        self.assertEqual(response.status_code, 201, response.json)

    def test_risk_acceptance_does_not_require_compensating_controls(self):
        body = self.exception_body()
        body.pop("compensating_controls")
        self.assertEqual(self.post("/exceptions", body).status_code, 201)

    def test_rejects_invalid_body_missing_key_unknown_actor_and_date(self):
        self.assertEqual(self.client.post("/api/v1/issues", json=self.issue_body()).status_code, 422)
        self.assertEqual(self.post("/issues", {**self.issue_body(), "owner_id": "199999999999"}).status_code, 422)
        self.assertEqual(self.post("/issues", {**self.issue_body(), "due_at": "2026-02-30T00:00:00Z"}).status_code, 422)
        self.assertEqual(self.post("/issues", {**self.issue_body(), "unexpected": True}).status_code, 422)
        self.assertEqual(self.post("/instances", {"name": " ", "type": "service", "owner_id": ACTOR}).status_code, 422)
        self.assertEqual(self.post("/issues", []).status_code, 422)

    def test_auth_scope_roles_and_no_header_impersonation(self):
        self.app.secret_key = "test-only-domain-session"
        self.app.config["LOCAL_DEMO"] = False
        self.assertEqual(self.client.get("/api/v1/issues", headers={"X-Actor-Id": ACTOR}).status_code, 401)
        from flask import request
        from test_app import FakeAuthenticator
        self.app.secret_key = "test-only-domain-session"
        self.app.config["AUTH_ALLOWED_EMAIL_DOMAINS"] = frozenset({"gapzero.internal"})
        self.app.config["AUTH_EXPECTED_ORIGIN"] = "https://gapzero.test"
        self.app.config["PRINCIPAL_RESOLVER"] = lambda actor: request.environ["gapzero.principal"]
        with self.client.session_transaction() as browser_session:
            browser_session["actor"] = FakeAuthenticator().actor.as_session_value()
        principal = {"actor_id": ACTOR, "roles": ["control_owner"], "instance_ids": [SCOPE]}
        env = {"gapzero.principal": principal, "HTTP_ORIGIN":"https://gapzero.test"}
        visible = self.client.get("/api/v1/instances", environ_overrides=env).json["data"]
        self.assertEqual(len(visible), 4)
        self.assertEqual(self.client.get(f"/api/v1/instance-controls/{OTHER_CONTROL}/timeline", environ_overrides=env).status_code, 200)
        # Instance creation is no longer restricted to tenant_admin: an approved
        # member with a workflow role may register a new scope.
        self.assertEqual(self.post("/instances", {"name": "Allowed", "type": "service", "owner_id": ACTOR}, environ_overrides=env).status_code, 201)
        response = self.post("/issues", self.issue_body(), environ_overrides=env)
        self.assertEqual(response.status_code, 201)
        denied = {"gapzero.principal": {**principal, "instance_ids": []}}
        self.assertEqual(self.client.get("/api/v1/issues/" + response.json["id"], environ_overrides=denied).status_code, 200)

    def test_instance_creation_defaults_the_owner_to_the_caller(self):
        """Omitting owner_id stores the signed-in caller as the owner.

        The form has no way to know a twelve-digit account id, so the server
        fills it in. Every provisioned Instance Control gets the same owner, and
        an explicit owner_id is still honoured.
        """
        with self.store.transaction() as s:
            count = mapped_control_count(s, "service")

        created = self.validate("Instance", self.post("/instances", {"name": "담당자 자동", "type": "service"}), 201)
        self.assertEqual(created["owner_id"], ACTOR)
        self.assertEqual(created["initial_provisioning"]["provisioned_instance_control_count"], count)
        with self.store.transaction() as s:
            owners = s.all("SELECT DISTINCT owner_id FROM grc_instance_controls WHERE instance_id=?", (created["id"],))
        self.assertEqual([row["owner_id"] for row in owners], [ACTOR])

        explicit = self.validate("Instance", self.post("/instances", {"name": "담당자 지정", "type": "system", "owner_id": ACTOR}), 201)
        self.assertEqual(explicit["owner_id"], ACTOR)

        self.assertEqual(self.post("/instances", {"name": "없는 담당자", "type": "service", "owner_id": "109999999999"}).status_code, 422)
        self.assertEqual(self.post("/instances", {"type": "service"}).status_code, 422)

    def sign_in(self, principal):
        """Put the client in the state of a signed-in browser and return its environ."""
        from flask import request
        from test_app import FakeAuthenticator
        self.app.secret_key = "test-only-domain-session"
        self.app.config["LOCAL_DEMO"] = False
        self.app.config["AUTH_ALLOWED_EMAIL_DOMAINS"] = frozenset({"gapzero.internal"})
        self.app.config["AUTH_EXPECTED_ORIGIN"] = "https://gapzero.test"
        self.app.config["PRINCIPAL_RESOLVER"] = lambda actor: request.environ["gapzero.principal"]
        with self.client.session_transaction() as browser_session:
            browser_session["actor"] = FakeAuthenticator().actor.as_session_value()
        return {"gapzero.principal": principal, "HTTP_ORIGIN": "https://gapzero.test"}

    def test_instance_creation_is_open_to_any_approved_member(self):
        """A signed-in, approved member may create an Instance without a role grant.

        Anonymous callers and accounts the principal resolver rejects stay blocked,
        and every other write still requires a workflow role.
        """
        body = {"name": "신규 서비스", "type": "service", "owner_id": ACTOR}

        # 1. Not signed in: blocked before any domain logic runs.
        self.app.secret_key = "test-only-domain-session"
        self.app.config["LOCAL_DEMO"] = False
        self.assertEqual(self.post("/instances", body).status_code, 401)

        # 2. Signed in with no role at all: creation succeeds.
        member = {"actor_id": ACTOR, "roles": [], "instance_ids": [], "instance_roles": {}}
        env = self.sign_in(member)
        created = self.post("/instances", body, environ_overrides=env)
        self.assertEqual(created.status_code, 201, created.json)
        self.assertEqual(created.json["name"], body["name"])
        self.assertEqual(created.headers["Location"], "/api/v1/instances/" + created.json["id"])

        # 3. Repeating the same request with the same Idempotency-Key replays the
        #    first result instead of creating a second Instance; reusing that key
        #    for a different body is rejected; a malformed key is rejected.
        key = str(uuid4())
        first = self.post("/instances", body, key=key, environ_overrides=env)
        replay = self.post("/instances", body, key=key, environ_overrides=env)
        self.assertEqual((first.status_code, replay.status_code), (201, 201))
        self.assertEqual(first.json["id"], replay.json["id"])
        reused = self.post("/instances", {**body, "name": "다른 이름"}, key=key, environ_overrides=env)
        self.assertEqual(reused.status_code, 409)
        malformed = self.client.post("/api/v1/instances", json=body,
                                     headers={"Idempotency-Key": "not-a-uuid"}, environ_overrides=env)
        self.assertEqual(malformed.status_code, 422)

        # 4. Assigned owners execute without any legacy role.
        self.assertEqual(self.post("/issues", self.issue_body(), environ_overrides=env).status_code, 201)

        # 5. An account the principal resolver refuses (not an active application
        #    user) is denied even though the SAML session is valid.
        from framework_api import CatalogAccessError

        def refuse(actor):
            raise CatalogAccessError(403)

        self.app.config["PRINCIPAL_RESOLVER"] = refuse
        self.assertEqual(self.post("/instances", body, environ_overrides=env).status_code, 403)

    def test_concurrent_requests_cannot_consume_alert_twice(self):
        def create(_):
            with self.app.test_client() as client:
                return self.post("/issues", self.issue_body(), client=client).status_code
        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = sorted(executor.map(create, range(2)))
        self.assertEqual(statuses, [201, 409])

    def test_concurrent_idempotent_retry_and_persistence(self):
        key = str(uuid4())
        def create(_):
            with self.app.test_client() as client:
                return self.post("/issues", self.issue_body(), key, client).json["id"]
        with ThreadPoolExecutor(max_workers=2) as executor:
            ids = list(executor.map(create, range(2)))
        self.assertEqual(ids[0], ids[1])
        app = create_app(config={"TESTING": True, "LOCAL_DEMO": True, "DOMAIN_STORE": Store(self.store.path)})
        self.assertEqual(app.test_client().get("/api/v1/issues/" + ids[0]).status_code, 200)

    def test_retest_api_requires_postgres_outside_the_local_demo(self):
        response = self.client.post("/api/v1/issues/400000000001/retests", json={})
        self.assertEqual(response.status_code, 501)
        self.assertEqual(response.json["code"], "RETEST_POSTGRES_REQUIRED")


if __name__ == "__main__":
    unittest.main()
