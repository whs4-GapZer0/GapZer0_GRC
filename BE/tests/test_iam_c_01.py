"""IAM-C-01 account join: policy validation, judgments and provider reads."""

from __future__ import annotations

import json
import unittest
from datetime import date
from unittest.mock import Mock, patch

from botocore.exceptions import ClientError

from gapzero.verification import iam_c_01, live, snapshots
from gapzero.verification.iam_c_01 import EntraUser, ProviderAccount

TODAY = date(2026, 10, 4)
FIELDS = {"source", "target", "reference", "observed_at", "judgment", "summary"}
USERS = [
    EntraUser("id-alice", "alice@corp.example", "alice@corp.example", True),
    EntraUser("id-bob", "bob@corp.example", "bob.personal@mail.example", True),
    EntraUser("id-carol", "carol@corp.example", "", False),
]


def policy(**overrides) -> str:
    value = {
        "schema": iam_c_01.SCHEMA,
        "join_strategy": "entra-upn-login",
        "aliases": [],
        "service_account_patterns": ["svc-*", "github-actions-*"],
        "service_accounts": [],
        "service_owner_rule": "owner-and-review",
        "max_review_age_days": 90,
        "exceptions": [],
    }
    value.update(overrides)
    return json.dumps(value)


def run(policy_raw: str, *, aws=(), github=(), entra=USERS, **kwargs) -> list[dict[str, str]]:
    return iam_c_01.evaluate(
        live.observation, policy_raw=policy_raw, entra=entra,
        providers={"aws": list(aws) if not isinstance(aws, str) else aws, "github": list(github) if not isinstance(github, str) else github},
        today=TODAY, **kwargs,
    )


def by_target(results: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    return {item["target"]: item for item in results}


def aws(name: str, access: bool = True) -> ProviderAccount:
    return ProviderAccount("aws", name, access)


def gh(name: str) -> ProviderAccount:
    return ProviderAccount("github", name, True)


class PolicyTest(unittest.TestCase):
    def test_missing_or_invalid_policy_never_judges_accounts(self) -> None:
        for raw, message in (
            ("", "IAM_C_01_POLICY_JSON(계정 대조 정책)이 커넥터 설정에 없습니다."),
            ("{", "JSON 형식이 올바르지 않습니다"),
            (json.dumps({"schema": "other"}), "schema는 gapzero.iam-c-01/v1"),
            (policy(join_strategy="name"), "join_strategy"),
            (policy(max_review_age_days=0), "max_review_age_days"),
            (policy(aliases=[{"entra": "alice@corp.example"}]), "aws 또는 github 계정이 하나 이상"),
            (policy(aliases=[{"entra": "alice@corp.example", "aws": "x"}, {"entra": "bob@corp.example", "aws": "X"}]), "중복 매핑"),
            (policy(service_accounts=[{"provider": "azure", "name": "x", "owner": "alice@corp.example"}]), "aws 또는 github"),
            (policy(exceptions=[{"provider": "aws", "name": "x", "reason": "r", "expires_at": "soon"}]), "YYYY-MM-DD"),
        ):
            with self.subTest(raw=raw[:40]):
                results = run(raw, aws=[aws("alice")], github=[gh("alice")])
                self.assertEqual({item["judgment"] for item in results}, {"inconclusive"})
                self.assertTrue(all(message in item["summary"] for item in results), results)
                self.assertTrue(all(set(item) == FIELDS for item in results))
        results = run("", aws=[aws("alice"), aws("bob")])
        self.assertIn("AWS IAM 계정 2건을 읽었지만 판정하지 않았습니다.", by_target(results)["AWS account"]["summary"])

    def test_policy_error_from_secret_read_is_reported_instead_of_missing_policy(self) -> None:
        results = run(policy(), aws=[aws("alice")], policy_error="계정 대조 정책을 읽지 못했습니다. AWS 읽기 권한이 부족합니다.")
        self.assertEqual({item["judgment"] for item in results}, {"inconclusive"})
        self.assertIn("AWS 읽기 권한이 부족합니다.", results[0]["summary"])


class JudgmentTest(unittest.TestCase):
    def test_people_link_by_upn_local_part_or_alias_and_unlinked_accounts_fail(self) -> None:
        raw = policy(aliases=[{"entra": "bob@corp.example", "github": "bobby-gh"}])
        results = by_target(run(raw, aws=[aws("alice"), aws("mallory")], github=[gh("Alice"), gh("bobby-gh"), gh("stranger")]))
        self.assertEqual(results["Entra tenant"]["judgment"], "passed")
        self.assertEqual(results["alice"]["judgment"], "passed")
        self.assertEqual(results["Alice"]["judgment"], "passed")
        self.assertIn("별칭으로", results["bobby-gh"]["summary"])
        self.assertEqual(results["bobby-gh"]["judgment"], "passed")
        for name in ("mallory", "stranger"):
            self.assertEqual(results[name]["judgment"], "failed")
            self.assertIn("Entra 사용자와 연결되지 않았습니다", results[name]["summary"])

    def test_alias_to_unknown_entra_user_fails_and_ambiguous_upn_needs_alias(self) -> None:
        users = USERS + [EntraUser("id-alice-2", "alice@other.example", "", True)]
        results = by_target(run(policy(aliases=[{"entra": "ghost@corp.example", "aws": "bob"}]), aws=[aws("bob"), aws("alice")], entra=users))
        self.assertEqual(results["bob"]["judgment"], "failed")
        self.assertIn("ghost@corp.example", results["bob"]["summary"])
        self.assertEqual(results["alice"]["judgment"], "failed")
        self.assertIn("여러 명", results["alice"]["summary"])

    def test_disabled_entra_user_fails_only_while_provider_access_remains(self) -> None:
        results = by_target(run(policy(), aws=[aws("carol", access=True)], github=[]))
        self.assertEqual(results["carol"]["judgment"], "failed")
        self.assertIn("비활성 Entra 계정(carol@corp.example)에 AWS IAM 접근이 남아 있습니다.", results["carol"]["summary"])
        results = by_target(run(policy(), aws=[aws("carol", access=False)]))
        self.assertEqual(results["carol"]["judgment"], "passed")
        results = by_target(run(policy(), github=[gh("carol")]))
        self.assertEqual(results["carol"]["judgment"], "failed")

    def test_email_strategy_links_only_full_mail_or_upn(self) -> None:
        raw = policy(join_strategy="entra-email-login")
        results = by_target(run(raw, aws=[aws("bob.personal@mail.example"), aws("alice")]))
        self.assertEqual(results["bob.personal@mail.example"]["judgment"], "passed")
        self.assertEqual(results["alice"]["judgment"], "failed")

    def test_service_accounts_need_enabled_owner_and_recent_review(self) -> None:
        raw = policy(service_accounts=[
            {"provider": "aws", "name": "svc-deploy", "owner": "alice@corp.example", "reviewed_at": "2026-09-01"},
            {"provider": "aws", "name": "svc-old", "owner": "alice@corp.example", "reviewed_at": "2026-01-01"},
            {"provider": "aws", "name": "svc-orphan", "owner": "carol@corp.example", "reviewed_at": "2026-09-30"},
            {"provider": "aws", "name": "svc-noreview", "owner": "id-bob"},
            {"provider": "github", "name": "release-bot", "owner": "bob.personal@mail.example", "reviewed_at": "2026-10-04"},
        ])
        results = by_target(run(raw, aws=[aws("svc-deploy"), aws("svc-old"), aws("svc-orphan"), aws("svc-noreview"), aws("svc-unregistered")],
                                github=[gh("release-bot"), gh("github-actions-x")]))
        self.assertEqual(results["svc-deploy"]["judgment"], "passed")
        self.assertIn("서비스 계정 소유자 alice@corp.example, 검토 2026-09-01", results["svc-deploy"]["summary"])
        self.assertEqual(results["release-bot"]["judgment"], "passed")
        self.assertIn("90일 기준을 넘었습니다", results["svc-old"]["summary"])
        self.assertIn("소유자 Entra 계정(carol@corp.example)이 비활성입니다.", results["svc-orphan"]["summary"])
        self.assertIn("최근 검토일(reviewed_at)이 없습니다.", results["svc-noreview"]["summary"])
        for name in ("svc-old", "svc-orphan", "svc-noreview", "svc-unregistered", "github-actions-x"):
            self.assertEqual(results[name]["judgment"], "failed", name)
        owner_only = by_target(run(policy(service_owner_rule="owner-only", service_accounts=[{"provider": "aws", "name": "svc-noreview", "owner": "id-bob"}]), aws=[aws("svc-noreview")]))
        self.assertEqual(owner_only["svc-noreview"]["judgment"], "passed")

    def test_only_unexpired_exceptions_allow_a_failing_account(self) -> None:
        raw = policy(exceptions=[
            {"provider": "github", "name": "contractor", "reason": "외부 감사 기간", "expires_at": "2026-10-31"},
            {"provider": "aws", "name": "legacy", "reason": "이관 중", "expires_at": "2026-10-03"},
        ])
        results = by_target(run(raw, aws=[aws("legacy")], github=[gh("contractor")]))
        self.assertEqual(results["contractor"]["judgment"], "passed")
        self.assertIn("승인된 예외로 허용합니다(외부 감사 기간, 2026-10-31까지)", results["contractor"]["summary"])
        self.assertEqual(results["legacy"]["judgment"], "failed")
        self.assertIn("예외가 2026-10-03에 만료되었습니다.", results["legacy"]["summary"])

    def test_source_errors_stay_inconclusive_without_hiding_other_results(self) -> None:
        results = run(policy(), aws="AWS 읽기 권한이 부족합니다.", github=[gh("alice")])
        self.assertEqual(by_target(results)["AWS account"]["judgment"], "inconclusive")
        self.assertEqual(by_target(results)["alice"]["judgment"], "passed")
        self.assertEqual(snapshots.judgment_for(results), "inconclusive")
        results = run(policy(), entra="Microsoft Graph 권한이 부족합니다.", aws=[aws("alice")], github=[gh("alice")])
        self.assertEqual({item["judgment"] for item in results}, {"inconclusive"})
        self.assertIn("Entra 사용자 목록을 읽지 못해", by_target(results)["AWS account"]["summary"])

    def test_empty_provider_lists_pass_and_full_join_passes_control(self) -> None:
        results = run(policy(), aws=[], github=[gh("bob")])
        self.assertEqual(snapshots.judgment_for(results), "passed")
        self.assertIn("대조할 AWS IAM 계정이 없습니다.", by_target(results)["AWS account"]["summary"])


def _credential_report(*rows: str) -> bytes:
    header = "user,arn,password_enabled,access_key_1_active,access_key_2_active,cert_1_active,cert_2_active"
    return ("\n".join((header, *rows)) + "\n").encode()


class ProviderReadTest(unittest.TestCase):
    def test_credential_report_excludes_root_and_marks_active_credentials(self) -> None:
        client = Mock()
        client.generate_credential_report.return_value = {"State": "COMPLETE"}
        client.get_credential_report.return_value = {"GeneratedTime": "2026-10-04T00:00:00Z", "Content": _credential_report(
            "<root_account>,arn:root,not_supported,false,false,false,false",
            "alice,arn:alice,true,false,false,false,false",
            "svc-deploy,arn:svc,false,false,TRUE,false,false",
            "dormant,arn:dormant,false,false,false,false,false",
        )}
        with patch.object(live, "_aws_client", return_value=client):
            accounts = live._aws_iam_credential_accounts()
        self.assertEqual([(a.name, a.has_access) for a in accounts], [("alice", True), ("svc-deploy", True), ("dormant", False)])

    def test_credential_report_still_generating_is_an_error_not_an_empty_list(self) -> None:
        client = Mock()
        client.generate_credential_report.return_value = {"State": "STARTED"}
        with patch.object(live, "_aws_client", return_value=client), patch.object(live.time, "sleep") as sleep:
            with self.assertRaisesRegex(live.ConnectorError, "아직 완료되지 않았습니다"):
                live._aws_iam_credential_accounts()
        self.assertEqual(client.generate_credential_report.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        client = Mock()
        client.generate_credential_report.side_effect = ClientError({"Error": {"Code": "AccessDenied"}}, "GenerateCredentialReport")
        with patch.object(live, "_aws_client", return_value=client):
            with self.assertRaisesRegex(live.ConnectorError, "AWS 읽기 권한이 부족합니다."):
                live._aws_iam_credential_accounts()

    def test_github_reads_every_page_and_rejects_an_unbounded_list(self) -> None:
        pages = [[{"login": f"user{index}"} for index in range(100)], [{"login": "last"}]]
        with patch.object(live, "_json_request", side_effect=pages) as request:
            accounts = live._github_organization_logins("org", "token")
        self.assertEqual(len(accounts), 101)
        self.assertIn("&page=2", request.call_args_list[1].args[0])
        full = [{"login": f"u{index}"} for index in range(100)]
        with patch.object(live, "_json_request", return_value=full):
            with self.assertRaisesRegex(live.ConnectorError, "1000건을 넘어"):
                live._github_organization_logins("org", "token")
        with patch.object(live, "_json_request", return_value=[{"id": 1}]):
            with self.assertRaisesRegex(live.ConnectorError, "응답이 올바르지 않습니다"):
                live._github_organization_logins("org", "token")

    def test_entra_users_require_typed_fields(self) -> None:
        with patch.object(live, "_graph_token", return_value=("t", "https://graph.microsoft.com/v1.0")), \
             patch.object(live, "_graph_items", return_value=[{"id": "1", "userPrincipalName": "a@x", "mail": None, "accountEnabled": True}]) as items:
            self.assertEqual(live._entra_directory_users(), [EntraUser("1", "a@x", "", True)])
        self.assertIn("$select=id,userPrincipalName,mail,displayName,accountEnabled&$top=100", items.call_args.args[0])
        with patch.object(live, "_graph_token", return_value=("t", "https://graph.microsoft.com/v1.0")), \
             patch.object(live, "_graph_items", return_value=[{"id": "1", "userPrincipalName": "a@x", "accountEnabled": "yes"}]):
            with self.assertRaisesRegex(live.ConnectorError, "형식이 올바르지 않습니다"):
                live._entra_directory_users()


class CollectorTest(unittest.TestCase):
    def test_collector_joins_sources_under_the_connector_policy(self) -> None:
        with patch.object(live, "_entra_directory_users", return_value=USERS), \
             patch.object(live, "_aws_iam_credential_accounts", return_value=[aws("alice")]), \
             patch.object(live, "_configured", return_value=("whs4-org", "repo", "token")), \
             patch.object(live, "_github_organization_logins", return_value=[gh("bob")]) as github, \
             patch.object(live, "_connector_value", return_value=policy()) as setting:
            results = live.iam_c_01_identity_join()
        setting.assert_called_once_with("IAM_C_01_POLICY_JSON")
        github.assert_called_once_with("whs4-org", "token")
        self.assertEqual(snapshots.judgment_for(results), "passed")
        self.assertEqual([item["source"] for item in results], ["Microsoft Graph Users", "AWS IAM Credential Report", "GitHub Organization Members"])
        self.assertTrue(all(set(item) == FIELDS for item in results))

    def test_every_provider_failure_is_inconclusive_never_passed(self) -> None:
        failure = live.ConnectorError("fixture-only failure")
        with patch.object(live, "_entra_directory_users", side_effect=failure), \
             patch.object(live, "_aws_iam_credential_accounts", side_effect=failure), \
             patch.object(live, "_configured", side_effect=failure), \
             patch.object(live, "_connector_value", side_effect=failure):
            results = live.iam_c_01_identity_join()
        self.assertEqual({item["judgment"] for item in results}, {"inconclusive"})
        self.assertEqual(len(results), 3)
        self.assertTrue(all(set(item) == FIELDS for item in results))

    def test_registered_as_the_only_iam_c_01_collector(self) -> None:
        self.assertEqual(live.COLLECTORS["IAM-C-01"], (live.iam_c_01_identity_join,))


if __name__ == "__main__":
    unittest.main()
