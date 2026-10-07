"""Contract tests for read-only continuity and simulated-door adapters."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch

from gapzero.verification.connectors.continuity_physical import ConnectorError, collect_con_c_01, collect_con_c_07, collect_phy_c_01


NOW = datetime(2026, 10, 1, tzinfo=timezone.utc)
ASSET = "arn:aws:ec2:ap-northeast-2:123456789012:volume/vol-1"
AZURE_ASSET = "azure-vm-1"


class BackupClient:
    def __init__(self, *, failed=False, truncate=False, stale=False):
        self.calls: list[str] = []
        self.failed, self.truncate, self.stale = failed, truncate, stale

    def list_protected_resources(self, **kwargs):
        self.calls.append("list_protected_resources")
        return {"Results": [{"ResourceArn": ASSET}], **({"NextToken": "again"} if self.truncate else {})}

    def list_backup_jobs(self, **kwargs):
        self.calls.append("list_backup_jobs")
        return {"BackupJobs": [{"ResourceArn": ASSET, "State": "FAILED" if self.failed else "COMPLETED"}]}

    def list_restore_jobs(self, **kwargs):
        self.calls.append("list_restore_jobs")
        return {"RestoreJobs": []}

    def list_recovery_points_by_resource(self, **kwargs):
        self.calls.append("list_recovery_points_by_resource")
        created = NOW - timedelta(hours=48 if self.stale else 1)
        return {"RecoveryPoints": [{"CreationDate": created, "Status": "COMPLETED"}]}


def azure_ok(url, headers):
    if "backupProtectedItems" in url:
        return {"value": [{"name": AZURE_ASSET, "properties": {"lastRecoveryPoint": "2026-09-30T23:00:00Z", "lastBackupStatus": "Completed", "protectionState": "Protected"}}]}
    if "backupJobs" in url:
        return {"value": [{"properties": {"status": "Completed"}}]}
    raise AssertionError(url)


class ContinuityConnectorTest(TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "AWS_REGION": "ap-northeast-2", "CONTINUITY_EXPECTED_ASSETS": '["' + ASSET + '"]',
            "CONTINUITY_RPO_HOURS": "24", "AZURE_BACKUP_ACCESS_TOKEN": "test-token",
            "AZURE_BACKUP_VAULT_RESOURCE_ID": "/subscriptions/sub/resourceGroups/rg/providers/Microsoft.RecoveryServices/vaults/vault",
            "CONTINUITY_EXPECTED_AZURE_ASSETS": '["' + AZURE_ASSET + '"]',
        }, clear=False)
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_aws_uses_only_explicit_read_methods_and_maps_healthy_rpo(self):
        client = BackupClient()
        results = collect_con_c_01(aws_client_factory=lambda *_a, **_kw: client, azure_get=azure_ok, now=lambda: NOW)
        self.assertEqual([item["judgment"] for item in results], ["passed", "passed"])
        self.assertEqual(set(client.calls), {"list_protected_resources", "list_backup_jobs", "list_restore_jobs", "list_recovery_points_by_resource"})
        self.assertFalse(any("start" in method or "create" in method or "delete" in method for method in client.calls))

    def test_failed_job_stale_rpo_and_truncated_history_never_pass(self):
        for client, expected in ((BackupClient(failed=True), "failed"), (BackupClient(stale=True), "failed"), (BackupClient(truncate=True), "inconclusive")):
            with self.subTest(expected=expected):
                results = collect_con_c_01(aws_client_factory=lambda *_a, **_kw: client, azure_get=azure_ok, now=lambda: NOW)
                self.assertEqual(results[0]["judgment"], expected)

    def test_bad_config_and_azure_failure_are_inconclusive(self):
        with patch.dict(os.environ, {"CONTINUITY_EXPECTED_ASSETS": "not-json"}, clear=False):
            results = collect_con_c_01(azure_get=azure_ok)
        self.assertEqual(results[0]["judgment"], "inconclusive")
        client = BackupClient()
        results = collect_con_c_01(aws_client_factory=lambda *_a, **_kw: client, azure_get=lambda *_: (_ for _ in ()).throw(TimeoutError()))
        self.assertEqual(results[-1]["judgment"], "inconclusive")

    def test_azure_auth_rate_limit_and_schema_errors_are_inconclusive(self):
        client = BackupClient()
        for failure in (
            ConnectorError("외부 API 읽기 권한 또는 토큰이 유효하지 않습니다."),
            ConnectorError("외부 API가 HTTP 429 오류를 반환했습니다."),
        ):
            with self.subTest(failure=str(failure)):
                results = collect_con_c_01(
                    aws_client_factory=lambda *_a, **_kw: client,
                    azure_get=lambda *_a, error=failure, **_kw: (_ for _ in ()).throw(error),
                )
                self.assertEqual(results[-1]["judgment"], "inconclusive")
        results = collect_con_c_01(
            aws_client_factory=lambda *_a, **_kw: client,
            azure_get=lambda *_: {"value": "not-a-list"},
        )
        self.assertEqual(results[-1]["judgment"], "inconclusive")

    def test_azure_zero_missing_and_stale_recovery_state_never_passes(self):
        def azure_items(item):
            def get(url, headers):
                if "backupProtectedItems" in url:
                    return {"value": item}
                return {"value": []}
            return get
        for items in (
            [],
            [{"name": AZURE_ASSET, "properties": {}}],
            [{"name": AZURE_ASSET, "properties": {"lastBackupTime": "2026-09-28T00:00:00Z"}}],
        ):
            with self.subTest(items=items):
                results = collect_con_c_01(
                    aws_client_factory=lambda *_a, **_kw: BackupClient(), azure_get=azure_items(items), now=lambda: NOW,
                )
                self.assertEqual(results[-1]["judgment"], "failed")

    def test_aws_error_does_not_suppress_healthy_azure_result(self):
        def unavailable_aws(*_args, **_kwargs):
            raise ConnectorError("AWS Backup 권한이 없습니다.")
        results = collect_con_c_01(aws_client_factory=unavailable_aws, azure_get=azure_ok, now=lambda: NOW)
        self.assertEqual(results[0]["source"], "AWS Backup")
        self.assertEqual(results[0]["judgment"], "inconclusive")
        self.assertEqual(results[0]["connection_state"], "unavailable")
        self.assertEqual(results[-1]["source"], "Azure Backup")
        self.assertEqual(results[-1]["judgment"], "passed")

    def test_missing_azure_config_is_unconnected(self):
        with patch.dict(os.environ, {"CONTINUITY_EXPECTED_AZURE_ASSETS": "[]"}, clear=False):
            results = collect_con_c_01(aws_client_factory=lambda *_a, **_kw: BackupClient(), azure_get=azure_ok, now=lambda: NOW)
        self.assertEqual(results[-1]["connection_state"], "unconnected")

    def test_azure_service_principal_gets_a_fresh_token_for_every_collection(self):
        sp = {
            "AZURE_BACKUP_TENANT_ID": "tenant-1", "AZURE_BACKUP_CLIENT_ID": "client-1",
            "AZURE_BACKUP_CLIENT_SECRET": "client-secret", "AZURE_BACKUP_ACCESS_TOKEN": "stale-static-token",
        }
        posts: list[tuple[str, dict[str, str]]] = []
        seen_headers: list[str] = []

        def post(url, form):
            posts.append((url, form))
            return {"access_token": f"fresh-{len(posts)}", "expires_in": 3599}

        def get(url, headers):
            seen_headers.append(headers["Authorization"])
            return azure_ok(url, headers)

        with patch.dict(os.environ, sp, clear=False):
            for _ in range(2):
                results = collect_con_c_01(aws_client_factory=lambda *_a, **_kw: BackupClient(), azure_get=get, azure_post=post, now=lambda: NOW)
                self.assertEqual(results[-1]["judgment"], "passed")
        self.assertEqual(len(posts), 2)
        url, form = posts[0]
        self.assertEqual(url, "https://login.microsoftonline.com/tenant-1/oauth2/v2.0/token")
        self.assertEqual(form, {
            "client_id": "client-1", "client_secret": "client-secret",
            "scope": "https://management.azure.com/.default", "grant_type": "client_credentials",
        })
        self.assertEqual(seen_headers, ["Bearer fresh-1", "Bearer fresh-1", "Bearer fresh-2", "Bearer fresh-2"])
        self.assertNotIn("Bearer stale-static-token", seen_headers)

    def test_partial_service_principal_is_unconnected_and_token_failure_is_unavailable(self):
        with patch.dict(os.environ, {"AZURE_BACKUP_TENANT_ID": "tenant-1", "AZURE_BACKUP_CLIENT_ID": "client-1"}, clear=False):
            results = collect_con_c_01(aws_client_factory=lambda *_a, **_kw: BackupClient(), azure_get=azure_ok, azure_post=lambda *_: {"access_token": "x"}, now=lambda: NOW)
        self.assertEqual((results[-1]["judgment"], results[-1]["connection_state"]), ("inconclusive", "unconnected"))
        sp = {"AZURE_BACKUP_TENANT_ID": "tenant-1", "AZURE_BACKUP_CLIENT_ID": "client-1", "AZURE_BACKUP_CLIENT_SECRET": "bad"}
        for post in (
            lambda *_: (_ for _ in ()).throw(ConnectorError("Azure Backup 서비스 주체 인증에 실패했습니다.")),
            lambda *_: {"token_type": "Bearer"},
        ):
            with self.subTest(post=post), patch.dict(os.environ, sp, clear=False):
                results = collect_con_c_01(aws_client_factory=lambda *_a, **_kw: BackupClient(), azure_get=azure_ok, azure_post=post, now=lambda: NOW)
                self.assertEqual((results[-1]["judgment"], results[-1]["connection_state"]), ("inconclusive", "unavailable"))

    def test_continuity_reads_expected_baselines_from_the_deployed_connector_secret(self):
        secret = {
            "CONTINUITY_EXPECTED_ASSETS": '["' + ASSET + '"]',
            "CONTINUITY_RPO_HOURS": "24",
            "AZURE_BACKUP_ACCESS_TOKEN": "test-token",
            "AZURE_BACKUP_VAULT_RESOURCE_ID": "/subscriptions/sub/resourceGroups/rg/providers/Microsoft.RecoveryServices/vaults/vault",
            "CONTINUITY_EXPECTED_AZURE_ASSETS": '["' + AZURE_ASSET + '"]',
        }
        with patch.dict(os.environ, {"AWS_REGION": "ap-northeast-2", "SECURITY_CONNECTOR_SECRET_ID": "gapzero/security-connectors"}, clear=True), \
             patch("gapzero.verification.connectors.runtime_settings._secret_values", return_value=secret):
            results = collect_con_c_01(aws_client_factory=lambda *_a, **_kw: BackupClient(), azure_get=azure_ok, now=lambda: NOW)
        self.assertEqual([item["judgment"] for item in results], ["passed", "passed"])

    def test_con_c_07_passes_only_when_aws_backup_has_a_complete_nonempty_resource_list(self):
        client = BackupClient()
        results = collect_con_c_07(aws_client_factory=lambda *_a, **_kw: client)

        self.assertEqual([item["judgment"] for item in results], ["passed"])
        self.assertEqual(client.calls, ["list_protected_resources"])

        class EmptyBackupClient(BackupClient):
            def list_protected_resources(self, **kwargs):
                self.calls.append("list_protected_resources")
                return {"Results": []}

        class IncompleteBackupClient(BackupClient):
            def list_protected_resources(self, **kwargs):
                self.calls.append("list_protected_resources")
                return {"Results": [{"ResourceArn": ASSET}], "NextToken": "again"}

        for client, expected in ((EmptyBackupClient(), "failed"), (IncompleteBackupClient(), "inconclusive")):
            with self.subTest(expected=expected):
                results = collect_con_c_07(aws_client_factory=lambda *_a, selected=client, **_kw: selected)
                self.assertEqual(results[0]["judgment"], expected)


class PhysicalConnectorTest(TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "NETBOX_API_URL": "https://netbox.example", "NETBOX_API_TOKEN": "netbox-token",
            "THINGSBOARD_API_URL": "https://thingsboard.example", "THINGSBOARD_API_TOKEN": "tb-token",
            "PHYSICAL_DOOR_BINDINGS_JSON": '[{"door_id":"door-a","netbox_device_id":"42","thingsboard_device_id":"tb-42"}]',
            "PHYSICAL_DOOR_TELEMETRY_MAX_AGE_MINUTES": "15",
        }, clear=False)
        self.env.start()

    def tearDown(self):
        self.env.stop()

    @staticmethod
    def _get(url, headers):
        if "/api/dcim/devices/42/" in url:
            return {"custom_fields": {"physical_door_id": "door-a", "thingsboard_device_id": "tb-42"}}
        if "timeseries" in url:
            return {"doorState": [{"ts": int((NOW - timedelta(minutes=1)).timestamp() * 1000), "value": "locked"}]}
        if "/api/alarm/" in url:
            return {"data": [{"status": "CLEARED_UNACK", "cleared": True}], "hasNext": False}
        raise AssertionError(url)

    def test_resolved_binding_and_safe_simulator_pass_with_simulation_label(self):
        results = collect_phy_c_01(http_get=self._get, now=lambda: NOW)
        self.assertEqual([item["judgment"] for item in results], ["passed", "passed"])
        simulated = [item for item in results if item["source"] == "ThingsBoard simulated door"]
        self.assertEqual(simulated[0]["simulated"], True)

    def test_mismatched_binding_is_inconclusive_and_never_trusts_telemetry(self):
        def bad_binding(url, headers):
            if "/api/dcim/" in url:
                return {"custom_fields": {"physical_door_id": "different", "thingsboard_device_id": "tb-42"}}
            raise AssertionError("ThingsBoard must not be read on a mismatched binding")
        results = collect_phy_c_01(http_get=bad_binding, now=lambda: NOW)
        self.assertTrue(all(item["judgment"] == "inconclusive" for item in results))
        self.assertTrue(results[-1]["simulated"])

    def test_alarm_stale_or_schema_failure_do_not_pass(self):
        def alarm(url, headers):
            if "/api/dcim/" in url:
                return {"custom_fields": {"physical_door_id": "door-a", "thingsboard_device_id": "tb-42"}}
            if "timeseries" in url:
                return {"doorState": [{"ts": int((NOW - timedelta(hours=1)).timestamp() * 1000), "value": "locked"}]}
            return {"data": [{"status": "ACTIVE_UNACK", "cleared": False}], "hasNext": False}
        results = collect_phy_c_01(http_get=alarm, now=lambda: NOW)
        self.assertEqual(results[-1]["judgment"], "inconclusive")
        with patch.dict(os.environ, {"THINGSBOARD_API_URL": "http://bad.example"}, clear=False):
            results = collect_phy_c_01(http_get=self._get, now=lambda: NOW)
        self.assertEqual(results[0]["judgment"], "inconclusive")

    def test_unavailable_or_malformed_simulator_source_is_inconclusive(self):
        def unavailable(url, headers):
            if "/api/dcim/" in url:
                return {"custom_fields": {"physical_door_id": "door-a", "thingsboard_device_id": "tb-42"}}
            raise ConnectorError("외부 API가 HTTP 429 오류를 반환했습니다.")
        results = collect_phy_c_01(http_get=unavailable, now=lambda: NOW)
        self.assertEqual(results[-1]["judgment"], "inconclusive")

        def malformed(url, headers):
            if "/api/dcim/" in url:
                return {"custom_fields": {"physical_door_id": "door-a", "thingsboard_device_id": "tb-42"}}
            if "timeseries" in url:
                return {"doorState": [{"ts": int(NOW.timestamp() * 1000), "value": "locked"}]}
            return {"data": "not-a-list"}
        results = collect_phy_c_01(http_get=malformed, now=lambda: NOW)
        self.assertEqual(results[-1]["judgment"], "inconclusive")

    def _door(self, state, alarm_pages=None):
        """A binding-valid getter whose door reports ``state`` and the given alarm pages."""

        calls = []
        pages = alarm_pages if alarm_pages is not None else [{"data": [], "hasNext": False}]

        def get(url, headers):
            calls.append((url, dict(headers)))
            if "/api/dcim/devices/42/" in url:
                return {"custom_fields": {"physical_door_id": "door-a", "thingsboard_device_id": "tb-42"}}
            if "timeseries" in url:
                return {"doorState": [{"ts": int((NOW - timedelta(minutes=1)).timestamp() * 1000), "value": state}]}
            if "/api/alarm/" in url:
                page = int(url.rsplit("page=", 1)[1].split("&", 1)[0])
                return pages[page]
            raise AssertionError(url)
        return get, calls

    def test_netbox_v2_token_uses_bearer_and_legacy_token_keeps_token_scheme(self):
        for token, expected in (("nbt_abc.def", "Bearer nbt_abc.def"), ("0123456789abcdef", "Token 0123456789abcdef")):
            with self.subTest(token=token), patch.dict(os.environ, {"NETBOX_API_TOKEN": token}, clear=False):
                get, calls = self._door("locked")
                collect_phy_c_01(http_get=get, now=lambda: NOW)
                netbox_headers = [headers for url, headers in calls if "/api/dcim/" in url]
                self.assertEqual(netbox_headers[0]["Authorization"], expected)

    def test_thingsboard_api_key_is_preferred_over_jwt(self):
        with patch.dict(os.environ, {"THINGSBOARD_API_KEY": "tb-api-key"}, clear=False):
            get, calls = self._door("locked")
            results = collect_phy_c_01(http_get=get, now=lambda: NOW)
        tb_headers = {headers["X-Authorization"] for url, headers in calls if "thingsboard.example" in url}
        self.assertEqual(tb_headers, {"ApiKey tb-api-key"})
        self.assertEqual(results[-1]["judgment"], "passed")
        get, calls = self._door("locked")
        collect_phy_c_01(http_get=get, now=lambda: NOW)
        self.assertEqual({headers["X-Authorization"] for url, headers in calls if "thingsboard.example" in url}, {"Bearer tb-token"})

    def test_missing_thingsboard_credentials_are_unconnected(self):
        with patch.dict(os.environ, {"THINGSBOARD_API_TOKEN": "", "THINGSBOARD_API_KEY": ""}, clear=False):
            results = collect_phy_c_01(http_get=self._get, now=lambda: NOW)
        self.assertEqual(results[0]["judgment"], "inconclusive")
        self.assertEqual(results[0]["connection_state"], "unconnected")

    def test_alarm_pages_are_read_with_mandatory_page_until_has_next_is_false(self):
        pages = [{"data": [], "hasNext": True}, {"data": [{"status": "ACTIVE_UNACK", "cleared": False}], "hasNext": False}]
        get, calls = self._door("locked", pages)
        results = collect_phy_c_01(http_get=get, now=lambda: NOW)
        alarm_urls = [url for url, _ in calls if "/api/alarm/" in url]
        self.assertEqual(len(alarm_urls), 2)
        self.assertTrue(all("searchStatus=ACTIVE" in url and "pageSize=100" in url for url in alarm_urls))
        self.assertIn("page=0", alarm_urls[0])
        self.assertIn("page=1", alarm_urls[1])
        self.assertEqual(results[-1]["judgment"], "failed")

    def test_missing_has_next_or_endless_alarm_pages_are_inconclusive(self):
        get, _ = self._door("locked", [{"data": []}])
        self.assertEqual(collect_phy_c_01(http_get=get, now=lambda: NOW)[-1]["judgment"], "inconclusive")
        get, _ = self._door("locked", [{"data": [], "hasNext": True}] * 50)
        self.assertEqual(collect_phy_c_01(http_get=get, now=lambda: NOW)[-1]["judgment"], "inconclusive")

    def test_cleared_alarm_variants_are_not_active(self):
        for alarm in ({"status": "CLEARED_ACK"}, {"status": "CLEARED_UNACK"}, {"status": "ACTIVE_ACK", "cleared": True}):
            with self.subTest(alarm=alarm):
                get, _ = self._door("locked", [{"data": [alarm], "hasNext": False}])
                self.assertEqual(collect_phy_c_01(http_get=get, now=lambda: NOW)[-1]["judgment"], "passed")

    def test_forced_and_open_states_fail(self):
        for state in ("forced", "open", "unlocked"):
            with self.subTest(state=state):
                get, _ = self._door(state)
                self.assertEqual(collect_phy_c_01(http_get=get, now=lambda: NOW)[-1]["judgment"], "failed")

    def test_private_ca_bundles_are_used_and_a_bad_bundle_is_inconclusive(self):
        from gapzero.verification.connectors import continuity_physical as module

        sentinel = {}

        def fake_context(settings, name, label):
            sentinel[name] = object()
            return sentinel[name]

        seen = []

        def fake_json_get(url, headers, *, context=None):
            seen.append((url, context))
            return self._door("locked")[0](url, headers)

        with patch.object(module, "_ca_context", side_effect=fake_context), patch.object(module, "_json_get", side_effect=fake_json_get):
            results = collect_phy_c_01(now=lambda: NOW)
        self.assertEqual(results[-1]["judgment"], "passed")
        self.assertTrue(all(context is sentinel["NETBOX_CA_BUNDLE"] for url, context in seen if "netbox.example" in url))
        self.assertTrue(all(context is sentinel["THINGSBOARD_CA_BUNDLE"] for url, context in seen if "thingsboard.example" in url))

        with patch.dict(os.environ, {"THINGSBOARD_CA_BUNDLE": "-----BEGIN CERTIFICATE-----\nnot-a-cert\n-----END CERTIFICATE-----"}, clear=False):
            results = collect_phy_c_01(now=lambda: NOW)
        self.assertEqual(results[0]["judgment"], "inconclusive")
        self.assertIn("ThingsBoard CA", results[0]["summary"])
