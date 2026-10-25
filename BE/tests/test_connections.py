"""연동 설정 without a database: catalog, value rules, the save plan, the probe guard, test steps and the AWS role."""
import json
import re
import unittest
from datetime import datetime, timedelta, timezone

import connections_demo as demo
from gapzero.connections import aws_role, catalog, probes, settings
from gapzero.connections.http import Client, HttpRequest, HttpResponse, ProbeError, check_url, urllib_transport
from gapzero.connections.store import AwsSecretStore, MemorySecretStore
from gapzero.errors import ApiProblem
from gapzero.verification import live


def state(security=None, wazuh=None, environ=None, missing=(), lab=None):
    secrets = {"security": security or {}, "wazuh": wazuh or {}, **({"lab": lab} if lab is not None else {})}
    store = MemorySecretStore(secrets, missing=tuple(missing) + (() if lab is not None else ("lab",)))
    return settings.read_state(store, environ or {}), store


def ctx(values, environ=None, transport=demo.transport, resolve=demo.resolve, **extra):
    return probes.Context(values=values, http=Client(transport=transport, resolve=resolve),
                          environ=environ if environ is not None else demo.ENVIRON, **extra)


class CatalogTest(unittest.TestCase):
    def test_every_control_with_a_declared_source_is_covered_by_a_card(self):
        covered = {control for controls in catalog.control_map().values() for control in controls}
        self.assertEqual(covered, set(live.CONTROL_PROFILES))
        self.assertEqual(len(catalog.SYSTEMS), 13)
        self.assertEqual(set(catalog.control_systems()), covered)

    def test_keys_are_unique_per_card_and_secrets_never_have_defaults(self):
        for system in catalog.SYSTEMS:
            keys = [item.key for item in system.fields]
            self.assertEqual(len(keys), len(set(keys)), system.id)
            for item in system.fields:
                self.assertFalse(item.secret and item.default, item.key)
                if item.pattern:
                    re.compile(item.pattern)
                expected = ("wazuh" if item.key.startswith("WAZUH_") else
                            "lab" if item.key.startswith(("NETBOX_", "DEPENDENCY_TRACK_", "THINGSBOARD_", "PHYSICAL_DOOR_")) else "security")
                self.assertEqual(item.store, expected, item.key)
        self.assertTrue(all(catalog.get(need) for system in catalog.SYSTEMS for need in system.needs))

    def test_every_discover_list_has_an_implementation(self):
        lists = {item.discover for system in catalog.SYSTEMS for item in system.fields if item.discover}
        from pathlib import Path
        source = Path(probes.__file__).read_text(encoding="utf-8")
        for name in lists:
            self.assertIn(f'"{name}"', source, name)

    def test_account_id_becomes_the_fixed_role(self):
        self.assertEqual(catalog.role_arn_for("123456789012"), "arn:aws:iam::123456789012:role/GapZer0Collector")
        self.assertEqual(catalog.role_arn_for("arn:aws:iam::123456789012:role/Other"), "arn:aws:iam::123456789012:role/Other")
        self.assertIsNone(catalog.role_arn_for("12345"))


class SettingsTest(unittest.TestCase):
    def test_environment_wins_then_secret_then_default_and_deployment_keys_are_env_only(self):
        current, _ = state({"GRAPH_API_URL": "https://graph.example", "AWS_REGION": "us-east-1"}, environ={"ENTRA_TENANT_ID": "x"})
        entra = catalog.get("entra")
        self.assertEqual(current.effective(entra.field("ENTRA_TENANT_ID")), ("x", "env"))
        self.assertEqual(current.effective(entra.field("GRAPH_API_URL")), ("https://graph.example", "secret"))
        self.assertEqual(current.effective(entra.field("IEM_C07_MAX_EVENT_AGE_HOURS")), ("24", "default"))
        self.assertEqual(current.effective(catalog.get("aws").field("AWS_REGION")), ("", "unset"))

    def test_secrets_are_never_returned_and_values_only_to_admins(self):
        current, _ = state({"GITHUB_TOKEN": "ghp_abcdefghijklmnop1234", "GITHUB_OWNER": "acme"})
        github = catalog.get("github")
        token = settings.field_state(github.field("GITHUB_TOKEN"), current, reveal=True)
        self.assertEqual((token["value"], token["hint"], token["configured"]), (None, "…1234", True))
        self.assertEqual(settings.field_state(github.field("GITHUB_TOKEN"), current, reveal=False)["hint"], "")
        self.assertEqual(settings.field_state(github.field("GITHUB_OWNER"), current, reveal=True)["value"], "acme")
        self.assertIsNone(settings.field_state(github.field("GITHUB_OWNER"), current, reveal=False)["value"])
        self.assertNotIn("ghp_abcdefghijklmnop1234", json.dumps([settings.field_state(item, current, reveal=True) for item in github.fields]))

    def test_status_counts_required_fields_and_one_of_groups(self):
        current, _ = state({"GITHUB_TOKEN": "t", "GITHUB_OWNER": "acme"})
        self.assertEqual(settings.status(catalog.get("github"), current)["code"], "partial")
        self.assertEqual(settings.status(catalog.get("github"), current)["missing"], ["저장소"])
        self.assertEqual(settings.status(catalog.get("aws"), current)["label"], "연결됨(같은 계정)")
        self.assertEqual(settings.status(catalog.get("netbox"), current)["code"], "missing")
        tb, _ = state({"THINGSBOARD_API_URL": "https://tb.example", "THINGSBOARD_API_TOKEN": "jwt", "PHYSICAL_DOOR_BINDINGS_JSON": "[]"})
        self.assertEqual(settings.status(catalog.get("thingsboard"), tb)["code"], "connected")

    def test_lab_keys_live_in_the_lab_secret_when_the_deployment_has_one(self):
        netbox = catalog.get("netbox")
        values = {"NETBOX_API_URL": "https://10.0.0.5:8443", "NETBOX_API_TOKEN": "nbt_abc.def", "NETBOX_NETWORK_BASELINE_CONTEXT_ID": "1"}
        with_lab, store = state({"GITHUB_TOKEN": "t", "NETBOX_API_URL": "https://stale.example"}, lab=values)
        self.assertEqual(settings.status(netbox, with_lab)["code"], "connected")
        self.assertEqual(with_lab.effective(netbox.field("NETBOX_API_URL")), ("https://10.0.0.5:8443", "secret"))
        change = settings.plan_change(netbox, with_lab, {"NETBOX_VM_TENANT_SLUG": "chibbo"}, {}, [])
        self.assertEqual(list(change.writes), ["lab"])
        self.assertEqual(change.writes["lab"]["NETBOX_API_TOKEN"], "nbt_abc.def")
        without_lab, _ = state({"NETBOX_API_URL": "https://netbox.example"})
        self.assertEqual(without_lab.effective(netbox.field("NETBOX_API_URL")), ("https://netbox.example", "secret"))
        self.assertEqual(list(settings.plan_change(netbox, without_lab, {"NETBOX_VM_TENANT_SLUG": "x"}, {}, []).writes), ["security"])

    def test_what_people_paste_becomes_what_collectors_read(self):
        aws, drive, entra = catalog.get("aws"), catalog.get("google_drive"), catalog.get("entra")
        self.assertEqual(settings.normalize(aws.field("AWS_TARGET_ROLE_ARN"), " 123456789012 "), "arn:aws:iam::123456789012:role/GapZer0Collector")
        self.assertEqual(settings.normalize(drive.field("GOOGLE_DRIVE_EVIDENCE_FOLDER_ID"),
                                            "https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOp?usp=sharing"), "1AbCdEfGhIjKlMnOp")
        self.assertEqual(settings.normalize(aws.field("IEM_C04_AWS_FLOW_LOG_GROUPS"), "/a\n/b\n/a"), '["/a","/b"]'.replace(",", ", "))
        self.assertEqual(settings.normalize(catalog.get("scorecard").field("SCORECARD_REPOSITORIES"), "a/b\nc/d"), "a/b,c/d")
        with self.assertRaises(ApiProblem) as caught:
            settings.normalize(entra.field("ENTRA_CLIENT_SECRET"), "0f8fad5b-d9cb-469f-a165-70867728950e")
        self.assertEqual(caught.exception.code, "CONNECTION_SECRET_ID_NOT_VALUE")
        for field, raw in ((catalog.get("netbox").field("NETBOX_API_URL"), "http://netbox"), (entra.field("ENTRA_TENANT_ID"), "acme"),
                           (catalog.get("netbox").field("NETBOX_CA_BUNDLE"), "not a pem"), (aws.field("AWS_TARGET_ROLE_ARN"), "role"),
                           (aws.field("IEM_C04_MAX_LOG_AGE_MINUTES"), "-1")):
            with self.assertRaises(ApiProblem, msg=field.key):
                settings.normalize(field, raw)

    def test_save_merges_only_changed_keys_and_keeps_others(self):
        current, _ = state({"GITHUB_TOKEN": "old-token-0000000000", "UNRELATED": "kept"})
        change = settings.plan_change(catalog.get("github"), current, {"GITHUB_OWNER": "acme"}, {"GITHUB_TOKEN": "new-token-123456789"}, [])
        self.assertEqual(change.writes["security"], {"GITHUB_TOKEN": "new-token-123456789", "UNRELATED": "kept", "GITHUB_OWNER": "acme"})
        self.assertEqual((sorted(change.changed), change.secret_keys, change.hints), (["GITHUB_OWNER", "GITHUB_TOKEN"], ["GITHUB_TOKEN"], {"GITHUB_TOKEN": "…6789"}))
        empty_secret = settings.plan_change(catalog.get("github"), current, {}, {"GITHUB_TOKEN": ""}, [])
        self.assertEqual(empty_secret.writes, {})  # an empty secret box means "keep", clearing is explicit
        cleared = settings.plan_change(catalog.get("github"), current, {}, {}, ["GITHUB_TOKEN"])
        self.assertEqual((cleared.cleared, cleared.writes["security"]), (["GITHUB_TOKEN"], {"UNRELATED": "kept"}))

    def test_wazuh_keys_go_to_the_wazuh_secret(self):
        current, _ = state(wazuh={"WAZUH_API_URL": "https://w:55000", "NODE_ONLY": "x"})
        change = settings.plan_change(catalog.get("wazuh"), current, {"WAZUH_API_USERNAME": "reader", "IEM_C06_MIN_RULE_LEVEL": "10"}, {}, [])
        self.assertEqual(change.writes["wazuh"], {"WAZUH_API_URL": "https://w:55000", "NODE_ONLY": "x", "WAZUH_API_USERNAME": "reader"})
        self.assertEqual(change.writes["security"], {"IEM_C06_MIN_RULE_LEVEL": "10"})

    def test_save_refuses_secrets_in_values_env_overrides_unknown_keys_and_missing_store(self):
        current, _ = state(environ={"NETBOX_API_URL": "https://from-env"})
        netbox = catalog.get("netbox")
        cases = [({"NETBOX_API_TOKEN": "t"}, {}, [], "CONNECTION_SECRET_IN_VALUES"), ({}, {"NETBOX_API_URL": "https://x"}, [], "CONNECTION_NOT_SECRET"),
                 ({"NETBOX_API_URL": "https://x.example"}, {}, [], "CONNECTION_ENV_OVERRIDE"), ({"GITHUB_TOKEN": "x"}, {}, [], "CONNECTION_UNKNOWN_FIELD"),
                 ({}, {}, ["AWS_REGION"], "CONNECTION_UNKNOWN_FIELD")]
        for values, secrets, clear, code in cases:
            with self.assertRaises(ApiProblem, msg=code) as caught:
                settings.plan_change(netbox, current, values, secrets, clear)
            self.assertEqual(caught.exception.code, code)
        missing, _ = state(missing=("security",))
        with self.assertRaises(ApiProblem) as caught:
            settings.plan_change(catalog.get("github"), missing, {"GITHUB_OWNER": "acme"}, {}, [])
        self.assertEqual(caught.exception.status, 503)

    def test_aws_role_and_external_id_travel_together(self):
        aws = catalog.get("aws")
        fresh, _ = state()
        change = settings.plan_change(aws, fresh, {"AWS_TARGET_ROLE_ARN": "123456789012"}, {}, [], external_id="gz-" + "a" * 32)
        self.assertEqual(change.writes["security"]["AWS_TARGET_ROLE_EXTERNAL_ID"], "gz-" + "a" * 32)
        handmade, _ = state({"AWS_TARGET_ROLE_ARN": "arn:aws:iam::1:role/x", "AWS_TARGET_ROLE_EXTERNAL_ID": "their-id"})
        kept = settings.plan_change(aws, handmade, {"AWS_TARGET_ROLE_ARN": "arn:aws:iam::123456789012:role/Legacy"}, {}, [], external_id="gz-" + "b" * 32)
        self.assertEqual(kept.writes["security"]["AWS_TARGET_ROLE_EXTERNAL_ID"], "their-id")
        cleared = settings.plan_change(aws, handmade, {"AWS_TARGET_ROLE_ARN": ""}, {}, [], external_id="gz-" + "b" * 32)
        self.assertNotIn("AWS_TARGET_ROLE_EXTERNAL_ID", cleared.writes["security"])

    def test_values_the_collectors_would_refuse_or_crash_on_are_refused(self):
        rpo = catalog.get("aws_backup").field("CONTINUITY_RPO_HOURS")
        level = catalog.get("aws").field("IEM_C01_MIN_ALERT_LEVEL")
        for field, raw in ((rpo, "inf"), (rpo, "nan"), (rpo, "1e300"), (rpo, "0"), (level, "7.5"), (level, "17"),
                           (catalog.get("github").field("GITHUB_TOKEN"), "ghp_abc\ndef"), (catalog.get("github").field("GITHUB_OWNER"), "a\tb")):
            with self.assertRaises(ApiProblem, msg=f"{field.key}={raw!r}"):
                settings.normalize(field, raw)
        self.assertEqual(settings.normalize(rpo, "0.5"), "0.5")
        self.assertEqual(settings.normalize(level, "7"), "7")
        exclusions = catalog.get("entra").field("IAM_C02_CA_APPROVED_EXCLUSIONS")
        with self.assertRaises(ApiProblem):
            settings.normalize(exclusions, "\n".join(f"id-{index}" for index in range(21)))
        for system in catalog.SYSTEMS:
            for item in system.fields:
                if item.kind == "number" and item.default:
                    self.assertEqual(settings.normalize(item, item.default), item.default, item.key)

    def test_version_is_keyed_so_it_cannot_be_used_to_test_guesses(self):
        one, _ = state({"OSM_API_KEY": "osm_secret_value"})
        osm = catalog.get("osm")
        self.assertNotEqual(settings.system_version(osm, one, b"a"), settings.system_version(osm, one, b"b"))

    def test_version_changes_when_a_value_changes(self):
        one, _ = state({"GITHUB_OWNER": "a"})
        two, _ = state({"GITHUB_OWNER": "b"})
        github = catalog.get("github")
        self.assertNotEqual(settings.system_version(github, one), settings.system_version(github, two))
        self.assertRegex(settings.system_version(github, one), r"^[0-9a-f]{24}$")


class ProbeGuardTest(unittest.TestCase):
    def test_only_https_and_no_metadata_loopback_or_credentials_in_the_url(self):
        resolve = lambda host: {"meta.example": ["169.254.169.254"], "local.example": ["127.0.0.1"], "lan.example": ["10.0.0.5"],
                                "v6.example": ["::1"]}.get(host, [])
        self.assertEqual(check_url("https://lan.example/api", resolve=resolve), "lan.example")
        for url, kind in (("http://lan.example", "invalid_url"), ("https://user:pw@lan.example", "invalid_url"), ("https://meta.example", "blocked"),
                          ("https://local.example", "blocked"), ("https://v6.example", "blocked"), ("https://nowhere.example", "dns"),
                          ("https://169.254.169.254/latest/meta-data", "blocked"), ("https://[::ffff:169.254.169.254]/", "blocked")):
            with self.assertRaises(ProbeError, msg=url) as caught:
                check_url(url, resolve=lambda host: [host] if host[0].isdigit() else resolve(host))
            self.assertEqual(caught.exception.kind, kind, url)

    def test_a_header_with_a_line_break_fails_without_echoing_the_value(self):
        with self.assertRaises(ProbeError) as caught:
            urllib_transport(HttpRequest("GET", "https://pin.test:9/", {"Authorization": "Bearer secret\nvalue"}, None, "", "127.0.0.1"))
        self.assertEqual(caught.exception.kind, "header")
        self.assertNotIn("secret", str(caught.exception) + repr(caught.exception.__cause__) + repr(caught.exception.__context__))
        self.assertIsNone(caught.exception.__cause__)

    def test_injected_transport_still_goes_through_the_guard(self):
        called = []
        client = Client(transport=lambda request: called.append(request) or HttpResponse(200, b"{}"), resolve=lambda host: ["169.254.169.254"])
        with self.assertRaises(ProbeError):
            client.send("GET", "https://metadata.example/")
        self.assertEqual(called, [])


class ProbeStepsTest(unittest.TestCase):
    NETBOX = {"NETBOX_API_URL": "https://netbox.buddy-demo.test", "NETBOX_API_TOKEN": demo.DEMO_SECRETS["netbox"]}

    def test_netbox_steps_and_wrong_token_points_at_the_token_field(self):
        steps = probes.run_test("netbox", ctx({**self.NETBOX, "NETBOX_NETWORK_BASELINE_CONTEXT_ID": "3"}))
        self.assertEqual([(item.id, item.status) for item in steps.items], [("status", "ok"), ("baseline", "warn")])
        self.assertIn("비활성", steps.items[1].message)
        wrong = probes.run_test("netbox", ctx({**self.NETBOX, "NETBOX_API_TOKEN": "nope"}))
        self.assertEqual((wrong.outcome, wrong.items[0].field), ("fail", "NETBOX_API_TOKEN"))
        self.assertIn("권한", wrong.items[0].message)
        empty = probes.run_test("netbox", ctx({}))
        self.assertEqual((empty.items[0].id, empty.items[0].field), ("input", "NETBOX_API_URL"))

    def test_network_failures_are_explained_in_plain_words(self):
        cases = {"dns": "이름을 찾지", "connect": "방화벽", "timeout": "방화벽", "tls": "인증서 묶음"}
        for kind, phrase in cases.items():
            def broken(request, kind=kind):
                raise ProbeError(kind)
            steps = probes.run_test("netbox", ctx(self.NETBOX, transport=broken))
            self.assertEqual(steps.outcome, "fail")
            self.assertIn(phrase, steps.items[0].message + steps.items[0].hint, kind)
        steps = probes.run_test("netbox", ctx(self.NETBOX, transport=lambda request: (_ for _ in ()).throw(ProbeError("tls"))))
        self.assertEqual(steps.items[0].field, "NETBOX_CA_BUNDLE")

    def test_wazuh_checks_only_the_alert_read_path(self):
        values = {
            "WAZUH_API_URL": "https://wazuh.buddy-demo.test:55000",
            "WAZUH_API_USERNAME": "gapzero-reader",
            "WAZUH_API_PASSWORD": demo.DEMO_SECRETS["wazuh"],
            "WAZUH_INDEXER_URL": "https://wazuh.buddy-demo.test:9200",
            "WAZUH_INDEXER_USERNAME": "gapzero-reader",
            "WAZUH_INDEXER_PASSWORD": demo.DEMO_SECRETS["wazuh"],
        }
        steps = probes.run_test("wazuh", ctx(values))
        self.assertEqual(steps.outcome, "ok", [item.view() for item in steps.items])
        self.assertEqual(steps.items[-1].message, "경보 인덱스를 읽을 수 있어요.")

    def test_entra_explains_a_secret_id_and_soft_permissions(self):
        values = {"ENTRA_TENANT_ID": demo.TENANT, "ENTRA_CLIENT_ID": "0f8fad5b-d9cb-469f-a165-70867728950e", "ENTRA_CLIENT_SECRET": "demo-entra-xyz"}
        steps = probes.run_test("entra", ctx(values))
        self.assertEqual([item.status for item in steps.items], ["ok", "ok", "warn", "ok"])
        self.assertEqual(steps.outcome, "warn")
        wrong = probes.run_test("entra", ctx({**values, "ENTRA_CLIENT_SECRET": "bad"}))
        self.assertIn("'값'", wrong.items[0].hint)
        self.assertEqual(probes.discover("tenant_from_domain", ctx({}), param="eunseo@buddy-demo.test"), [{"value": demo.TENANT, "label": "buddy-demo.test의 조직 ID"}])

    def test_entra_checks_free_tenant_mfa_through_role_and_method_apis(self):
        values = {"ENTRA_TENANT_ID": demo.TENANT, "ENTRA_CLIENT_ID": "0f8fad5b-d9cb-469f-a165-70867728950e", "ENTRA_CLIENT_SECRET": "demo-entra-xyz"}

        def free_tenant(request):
            if request.url.startswith("https://graph.microsoft.com/v1.0/users?"):
                return HttpResponse(200, b'{"value":[{"id":"user-1"}]}')
            if "/reports/authenticationMethods/userRegistrationDetails" in request.url:
                return HttpResponse(403, b'{"error":{"code":"Authentication_RequestFromNonPremiumTenantOrB2CTenant"}}')
            if request.url.startswith("https://graph.microsoft.com/v1.0/directoryRoles?"):
                return HttpResponse(200, b'{"value":[{"id":"role-1"}]}')
            if request.url.endswith("/users/user-1/authentication/methods"):
                return HttpResponse(200, b'{"value":[{"@odata.type":"#microsoft.graph.microsoftAuthenticatorAuthenticationMethod"}]}')
            return demo.transport(request)

        steps = probes.run_test("entra", ctx(values, transport=free_tenant))
        self.assertEqual([item.status for item in steps.items], ["ok", "ok", "ok", "ok", "ok"])
        self.assertEqual([item.id for item in steps.items], ["token", "users", "roles", "methods", "audit"])

    def test_secrets_never_appear_in_steps(self):
        values = {**self.NETBOX, "NETBOX_API_TOKEN": "nbt_supersecretvalue"}
        for system in ("netbox", "github", "wazuh", "dependency_track"):
            steps = probes.run_test(system, ctx({**values, "GITHUB_TOKEN": "ghp_supersecretvalue", "WAZUH_API_URL": "https://wazuh.buddy-demo.test:55000",
                                                 "WAZUH_API_USERNAME": "u", "WAZUH_API_PASSWORD": "supersecretvalue",
                                                 "DEPENDENCY_TRACK_URL": "https://dtrack.buddy-demo.test", "DEPENDENCY_TRACK_API_KEY": "supersecretvalue"}))
            self.assertNotIn("supersecretvalue", json.dumps([item.view() for item in steps.items], ensure_ascii=False), system)

    def test_aws_same_account_reads_little_and_the_collector_role_reads_everything(self):
        same = probes.run_test("aws", ctx({}, aws_factory=demo.aws_factory))
        self.assertEqual(same.items[0].id, "runtime")
        self.assertIn("warn", [item.status for item in same.items])
        role = probes.run_test("aws", ctx({"AWS_TARGET_ROLE_ARN": "arn:aws:iam::123456789012:role/GapZer0Collector",
                                           "AWS_TARGET_ROLE_EXTERNAL_ID": "gz-" + "c" * 32}, aws_factory=demo.aws_factory))
        self.assertEqual(role.outcome, "ok", [item.view() for item in role.items])
        denied = probes.run_test("aws", ctx({"AWS_TARGET_ROLE_ARN": "arn:aws:iam::123456789012:role/Other"}, aws_factory=demo.aws_factory))
        self.assertEqual((denied.outcome, denied.items[-1].field), ("fail", "AWS_TARGET_ROLE_ARN"))
        self.assertIn("GapZer0Collector 이름의 역할만", denied.items[-1].hint)
        no_region = probes.run_test("aws_backup", ctx({}, environ={}, aws_factory=demo.aws_factory))
        self.assertEqual(no_region.items[0].id, "region")

    def test_scanner_reports_check_age(self):
        old = datetime.now(timezone.utc) - timedelta(hours=100)

        class S3:
            def head_object(self, **_):
                return {"LastModified": old}

            def list_objects_v2(self, **_):
                return {"Contents": [{"LastModified": datetime.now(timezone.utc)}]}

        steps = probes.run_test("scanner_reports", ctx({"TRIVY_REPORT_S3_URI": "s3://bucket/trivy.json"}, aws_factory=lambda *a, **k: S3()))
        by_id = {item.id: item for item in steps.items}
        self.assertEqual(by_id["prowler"].status, "ok")
        self.assertEqual(by_id["trivy_eol"].status, "warn")
        self.assertIn("오래됐어요", by_id["trivy_eol"].message)
        self.assertEqual(by_id["greenbone"].field, "GREENBONE_REPORT_MANIFEST_S3_URI")

    def test_github_protection_tells_plan_limits_apart_from_token_permissions(self):
        def run(repo, transport=demo.transport):
            steps = probes.run_test("github", ctx({"GITHUB_TOKEN": "ghp_demo_x", "GITHUB_OWNER": "buddy-demo", "GITHUB_REPOSITORY": repo},
                                                  transport=transport))
            return {item.id: item for item in steps.items}["protection"]

        plan = run("chibbo-infra")
        self.assertEqual((plan.status, plan.field), ("warn", None))
        self.assertIn("토큰 권한은 문제가 아니에요", plan.message)
        self.assertNotIn("Administration", plan.hint)
        denied = run("chibbo-web")
        self.assertEqual((denied.status, denied.field), ("warn", "GITHUB_TOKEN"))
        self.assertIn("Administration: Read-only", denied.hint)

        def unprotected(request):
            if request.url.endswith("/branches/main/protection"):
                return HttpResponse(404, b'{"message":"Branch not protected"}')
            return demo.transport(request)

        self.assertEqual(run("chibbo-web", unprotected).status, "ok")

    def test_thingsboard_reads_a_bound_doors_telemetry_like_the_collector(self):
        base = {"THINGSBOARD_API_URL": "https://things.buddy-demo.test", "THINGSBOARD_API_KEY": demo.DEMO_SECRETS["thingsboard"]}
        bound = {**base, "PHYSICAL_DOOR_BINDINGS_JSON": '[{"door_id":"d","netbox_device_id":"1","thingsboard_device_id":"tb-door-1"}]'}
        auth = {item.id: item for item in probes.run_test("thingsboard", ctx(bound)).items}["auth"]
        self.assertEqual((auth.status, auth.message), ("ok", "출입문 신호를 읽을 수 있어요."))
        missing = {**base, "PHYSICAL_DOOR_BINDINGS_JSON": '[{"door_id":"d","netbox_device_id":"1","thingsboard_device_id":"gone"}]'}
        self.assertEqual({item.id: item for item in probes.run_test("thingsboard", ctx(missing)).items}["auth"].status, "fail")
        unbound = {item.id: item for item in probes.run_test("thingsboard", ctx(base)).items}
        self.assertEqual((unbound["auth"].status, unbound["bindings"].status), ("ok", "warn"))

    def test_discovery_lists_come_back_as_value_and_label(self):
        netbox = probes.discover("netbox_contexts", ctx(self.NETBOX))
        self.assertIn({"value": "3", "label": "옛 기준선 (#3) · 비활성"}, netbox)
        repos = probes.discover("github_repos", ctx({"GITHUB_TOKEN": "ghp_demo_x", "GITHUB_OWNER": "buddy-demo"}))
        self.assertEqual([item["value"] for item in repos], ["chibbo-web", "chibbo-infra"])
        public = probes.discover("github_repo_names", ctx({"GITHUB_TOKEN": "ghp_demo_x"}))
        self.assertEqual([item["value"] for item in public], ["buddy-demo/chibbo-web", "eunseo-demo/notes"])
        regions = probes.discover("aws_regions", ctx({}, aws_factory=demo.aws_factory))
        self.assertIn("ap-northeast-2", [item["value"] for item in regions])
        with self.assertRaises(ApiProblem):
            probes.discover("netbox_contexts", ctx({**self.NETBOX, "NETBOX_API_TOKEN": "wrong"}))

    def test_drive_test_compares_the_ledgers_the_collector_reads(self):
        steps = probes.run_test("google_drive", ctx({"GOOGLE_DRIVE_EVIDENCE_FOLDER_ID": "1DemoEvidenceFolder0001"}, google_token=demo.google_token))
        by_id = {item.id: item for item in steps.items}
        self.assertEqual(by_id["folder"].status, "ok")
        self.assertEqual(by_id["ledgers"].status, "warn")
        self.assertRegex(by_id["ledgers"].message, r"관리대장 \d+개 중 \d+개를 찾았어요")
        offline = probes.run_test("google_drive", ctx({"GOOGLE_DRIVE_EVIDENCE_FOLDER_ID": "x" * 12}, google_token=lambda: (_ for _ in ()).throw(RuntimeError())))
        self.assertIn("배포", offline.items[0].hint)


class FakeAws:
    """Records which credentials each client was made with and what it was asked to do."""

    WRITER = "arn:aws:iam::123456789012:role/gapzero-connector-settings-writer"

    def __init__(self, version="v1", deny_assume=False):
        self.calls, self.version, self.deny_assume = [], version, deny_assume

    def __call__(self, service, **credentials):
        fake = self

        class Client:
            def get_secret_value(self, **kwargs):
                fake.calls.append(("get", service, credentials.get("aws_access_key_id"), kwargs))
                return {"SecretString": '{"KEEP":"1"}', "VersionId": fake.version}

            def assume_role(self, **kwargs):
                fake.calls.append(("assume", service, credentials.get("aws_access_key_id"), kwargs))
                if fake.deny_assume:
                    from botocore.exceptions import ClientError
                    raise ClientError({"Error": {"Code": "AccessDenied"}}, "AssumeRole")
                return {"Credentials": {"AccessKeyId": "ASIAWRITER", "SecretAccessKey": "s", "SessionToken": "t"}}

            def put_secret_value(self, **kwargs):
                fake.calls.append(("put", service, credentials.get("aws_access_key_id"), kwargs))
                return {"VersionId": "v2"}

        return Client()


class AwsSecretStoreTest(unittest.TestCase):
    ENV = {"SECURITY_CONNECTOR_SECRET_ID": "gapzero/security-connectors", "AWS_REGION": "ap-northeast-2"}

    def test_reads_with_the_instance_role_and_writes_only_through_the_writer_for_a_named_admin(self):
        fake = FakeAws()
        store = AwsSecretStore({**self.ENV, "GAPZERO_CONNECTOR_WRITER_ROLE_ARN": FakeAws.WRITER}, client_factory=fake)
        self.assertTrue(store.writable())
        self.assertEqual(store.write("security", {"A": "1"}, "v1", actor="Admin@Example.test"), "v2")
        assume = next(call for call in fake.calls if call[0] == "assume")
        self.assertEqual(assume[3]["RoleArn"], FakeAws.WRITER)
        self.assertTrue(assume[3]["RoleSessionName"].startswith("gapzero-connection-save-"))
        self.assertEqual((assume[3]["SourceIdentity"], assume[3]["DurationSeconds"]), ("admin@example.test", 900))
        put = next(call for call in fake.calls if call[0] == "put")
        self.assertEqual(put[2], "ASIAWRITER")  # the writer's credentials, never the instance role's
        store.write("security", {"A": "2"}, "v1", actor="admin@example.test")
        self.assertEqual(len([call for call in fake.calls if call[0] == "assume"]), 1)  # one session per save, undo included
        self.assertTrue(all(call[2] is None for call in fake.calls if call[0] in {"get", "assume"}))

    def test_without_the_writer_role_or_a_named_admin_nothing_is_written(self):
        fake = FakeAws()
        bare = AwsSecretStore(self.ENV, client_factory=fake)
        self.assertFalse(bare.writable())
        with self.assertRaises(ApiProblem) as caught:
            bare.write("security", {"A": "1"}, "v1", actor="admin@example.test")
        self.assertEqual(caught.exception.code, "CONNECTION_WRITER_UNAVAILABLE")
        wrong = AwsSecretStore({**self.ENV, "GAPZERO_CONNECTOR_WRITER_ROLE_ARN": "arn:aws:iam::123456789012:role/Admin"}, client_factory=fake)
        self.assertFalse(wrong.writable())
        store = AwsSecretStore({**self.ENV, "GAPZERO_CONNECTOR_WRITER_ROLE_ARN": FakeAws.WRITER}, client_factory=fake)
        for actor in ("", "no-email", "a b@example.test", "관리자@example.kr", "josé@example.com"):
            with self.assertRaises(ApiProblem) as caught:
                store.write("security", {"A": "1"}, "v1", actor=actor)
            self.assertEqual(caught.exception.code, "CONNECTION_ACTOR_UNNAMED")
        denied = AwsSecretStore({**self.ENV, "GAPZERO_CONNECTOR_WRITER_ROLE_ARN": FakeAws.WRITER}, client_factory=FakeAws(deny_assume=True))
        with self.assertRaises(ApiProblem) as caught:
            denied.write("security", {"A": "1"}, "v1", actor="admin@example.test")
        self.assertEqual(caught.exception.code, "CONNECTION_WRITER_UNAVAILABLE")
        stale = AwsSecretStore({**self.ENV, "GAPZERO_CONNECTOR_WRITER_ROLE_ARN": FakeAws.WRITER}, client_factory=FakeAws(version="v9"))
        with self.assertRaises(ApiProblem) as caught:
            stale.write("security", {"A": "1"}, "v1", actor="admin@example.test")
        self.assertEqual(caught.exception.code, "CONNECTION_VERSION_CONFLICT")
        self.assertFalse([call for call in fake.calls if call[0] == "put"])


class AwsRoleTest(unittest.TestCase):
    def test_principal_comes_from_the_runtime_identity(self):
        self.assertEqual(aws_role.role_from_identity("arn:aws:sts::123456789012:assumed-role/gapzero-ec2-runtime/i-0abc"),
                         "arn:aws:iam::123456789012:role/gapzero-ec2-runtime")
        self.assertIsNone(aws_role.role_from_identity("arn:aws:iam::123456789012:user/alice"))
        self.assertEqual(aws_role.trusted_principal({}, lambda: demo._Client("sts", False)), "arn:aws:iam::123456789012:role/gapzero-ec2-runtime")
        self.assertIsNone(aws_role.trusted_principal({}, None))

    def test_one_click_link_needs_a_template_in_s3_otherwise_file_and_command(self):
        external, principal = aws_role.new_external_id(), "arn:aws:iam::123456789012:role/gapzero-ec2-runtime"
        self.assertRegex(external, r"^gz-[0-9a-f]{32}$")
        linked = aws_role.setup(region="ap-northeast-2", external=external, principal=principal,
                                template_url="https://bucket.s3.ap-northeast-2.amazonaws.com/gapzer0-collector-role.yml")
        self.assertIn("#/stacks/create/review?templateURL=", linked["quick_create_url"])
        self.assertIn(f"param_ExternalId={external}", linked["quick_create_url"])
        plain = aws_role.setup(region="ap-northeast-2", external=external, principal=principal, template_url="https://evil.example/t.yml")
        self.assertIsNone(plain["quick_create_url"])
        self.assertIn(f"ExternalId={external}", plain["cli_command"])
        self.assertFalse(aws_role.setup(region="", external=None, principal=principal)["ready"])

    def test_template_trusts_only_the_principal_with_the_external_id_and_is_read_only(self):
        text = aws_role.filled_template("arn:aws:iam::123456789012:role/gapzero-ec2-runtime", "gz-" + "d" * 32)
        self.assertIn("sts:ExternalId: !Ref ExternalId", text)
        self.assertIn("policy/SecurityAudit", text)
        self.assertIn("RoleName: GapZer0Collector", text)
        self.assertIn("Default: 'gz-" + "d" * 32 + "'", text)
        actions = re.findall(r"- (\w+:\w+)", text) + re.findall(r"Action: (\w+:\w+)", text)
        self.assertTrue(all(action.split(":")[1].startswith(("Get", "List", "Describe", "Lookup", "Start", "Stop", "Generate", "AssumeRole"))
                            for action in actions), actions)


if __name__ == "__main__":
    unittest.main()
