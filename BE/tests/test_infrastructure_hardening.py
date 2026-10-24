"""Regression tests for the 2026-10-06 security review IaC remediation.

These read the CloudFormation templates and workflows as data.  They pin the
properties the review found missing, so a later edit cannot silently undo
them.
"""

from __future__ import annotations

from pathlib import Path
import re
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[2]
INFRA = ROOT / "infra" / "aws"
WORKFLOWS = ROOT / ".github" / "workflows"


class _CloudFormationLoader(yaml.SafeLoader):
    """SafeLoader that keeps intrinsic functions as {"!Tag": value}."""


def _intrinsic(loader: yaml.SafeLoader, suffix: str, node: yaml.Node):
    if isinstance(node, yaml.ScalarNode):
        value = loader.construct_scalar(node)
    elif isinstance(node, yaml.SequenceNode):
        value = loader.construct_sequence(node, deep=True)
    else:
        value = loader.construct_mapping(node, deep=True)
    return {f"!{suffix}": value}


_CloudFormationLoader.add_multi_constructor("!", _intrinsic)


def _template(name: str) -> dict:
    return yaml.load((INFRA / name).read_text(encoding="utf-8"), Loader=_CloudFormationLoader)


def _statements(role: dict) -> list[dict]:
    return [
        statement
        for policy in role["Properties"].get("Policies", [])
        for statement in policy["PolicyDocument"]["Statement"]
        if isinstance(statement, dict)
    ]


def _actions(statement: dict) -> list[str]:
    action = statement.get("Action", [])
    return [action] if isinstance(action, str) else list(action)


class BootstrapHardeningTest(unittest.TestCase):
    def setUp(self):
        self.resources = _template("bootstrap.yml")["Resources"]

    def test_database_keeps_seven_days_of_backups_and_cannot_be_deleted(self):
        database = self.resources["Database"]["Properties"]
        self.assertGreaterEqual(database["BackupRetentionPeriod"], 7)
        self.assertIs(database["DeletionProtection"], True)
        self.assertIs(database["PubliclyAccessible"], False)

    def test_database_is_in_an_aws_backup_plan(self):
        selection = self.resources["DatabaseBackupSelection"]["Properties"]["BackupSelection"]
        self.assertIn("db:${Database}", selection["Resources"][0]["!Sub"])
        policy = self.resources["BackupVault"]["Properties"]["AccessPolicy"]["Statement"][0]
        self.assertEqual(policy["Effect"], "Deny")
        self.assertIn("backup:DeleteRecoveryPoint", policy["Action"])

    def test_deploy_role_stages_only_its_fixed_recovery_payload_and_report_role_cannot_deploy(self):
        deploy = _statements(self.resources["GitHubDeployRole"])
        s3_statements = [statement for statement in deploy if any(action.startswith("s3:") for action in _actions(statement))]
        self.assertEqual(
            {statement["Sid"] for statement in s3_statements},
            {"StageOnlyCloudFormationTemplates", "StageOnlyVerifiedArchiveRecoveryPayload"},
        )
        recovery = next(statement for statement in s3_statements if statement["Sid"] == "StageOnlyVerifiedArchiveRecoveryPayload")
        self.assertEqual(
            recovery["Resource"],
            {"!Sub": "${EvidenceBucket.Arn}/evidence/restore/20261017/gapzero-archive-20261017.tgz"},
        )
        report = _statements(self.resources["GitHubReportPublisherRole"])
        actions = {action for statement in report for action in _actions(statement)}
        self.assertEqual(actions, {
            "ecr:GetAuthorizationToken", "ecr:BatchCheckLayerAvailability", "ecr:BatchGetImage",
            "ecr:DescribeImages", "ecr:GetDownloadUrlForLayer", "s3:PutObject",
        })
        trust = self.resources["GitHubReportPublisherRole"]["Properties"]["AssumeRolePolicyDocument"]["Statement"][0]
        self.assertEqual(trust["Condition"]["StringEquals"]["token.actions.githubusercontent.com:sub"], {"!Ref": "GitHubReportPublisherOidcSubject"})
        parameters = _template("bootstrap.yml")["Parameters"]
        self.assertIn(":environment:", parameters["GitHubReportPublisherOidcSubject"]["Default"])
        self.assertIn(":ref:refs/heads/main", parameters["GitHubOidcSubject"]["Default"])

    def test_deploy_role_cannot_stop_ec2_after_retiring_operating_hours(self):
        deploy = _statements(self.resources["GitHubDeployRole"])
        stoppers = [statement for statement in deploy if "ec2:StopInstances" in _actions(statement)]
        self.assertEqual(stoppers, [])

    def test_deploy_role_can_read_the_private_network_before_stack_deployment(self):
        deploy = _statements(self.resources["GitHubDeployRole"])
        network_read = next(
            statement
            for statement in deploy
            if statement["Sid"] == "ValidateWazuhPrivateSubnetAndRuntimeSecurityGroup"
        )
        self.assertIn("ec2:DescribeVpcs", _actions(network_read))
        self.assertIn("ec2:DescribeSubnets", _actions(network_read))

    def test_cloudformation_can_manage_the_greenbone_bootstrap_launch_template(self):
        execution = _statements(self.resources["CloudFormationExecutionRole"])
        compute = next(
            statement
            for statement in execution
            if statement["Sid"] == "ManageGapZer0ComputeNetworkAndImageResources"
        )
        self.assertTrue({
            "ec2:CreateLaunchTemplate",
            "ec2:CreateLaunchTemplateVersion",
            "ec2:DeleteLaunchTemplate",
            "ec2:DeleteLaunchTemplateVersions",
            "ec2:DescribeLaunchTemplates",
            "ec2:DescribeLaunchTemplateVersions",
        }.issubset(_actions(compute)))
        deploy = _statements(self.resources["GitHubDeployRole"])
        stack_actions = next(
            statement
            for statement in deploy
            if statement["Sid"] == "DeployOnlyGapZer0CloudFormationStacks"
        )
        self.assertIn("cloudformation:ContinueUpdateRollback", _actions(stack_actions))

    def test_deploy_role_can_only_initialize_or_describe_greenbone_secret_metadata(self):
        deploy = _statements(self.resources["GitHubDeployRole"])
        greenbone_secret = next(
            statement
            for statement in deploy
            if statement["Sid"] == "CreateOrInspectOnlyTheDedicatedGreenboneSecret"
        )
        self.assertEqual(
            set(_actions(greenbone_secret)),
            {"secretsmanager:CreateSecret", "secretsmanager:DescribeSecret"},
        )
        self.assertIn("gapzero/greenbone-practice-*", greenbone_secret["Resource"]["!Sub"])

    def test_every_evidence_prefix_is_bound_to_its_writer(self):
        statements = {item["Sid"]: item for item in self.resources["EvidenceBucketPolicy"]["Properties"]["PolicyDocument"]["Statement"]}
        for sid in (
            "OnlyChibboExporterWritesTvmExports",
            "OnlyChibboScannerWritesProwlerAndChibboTrivyExports",
            "OnlyGreenboneExporterWritesGreenboneExports",
            "OnlyReportPublisherWritesGrcTrivyReports",
            "OnlyKnownSourcesWriteEvidenceObjects",
            "OnlyKnownSourcesWriteExports",
            "DenyPermanentEvidenceVersionDeletion",
        ):
            self.assertEqual(statements[sid]["Effect"], "Deny", sid)
        self.assertEqual(statements["DenyPermanentEvidenceVersionDeletion"]["Action"], "s3:DeleteObjectVersion")

    def test_archive_recovery_is_a_fixed_command_with_a_digest_parameter(self):
        document = self.resources["GapZer0ArchiveRestoreCommandDocument"]["Properties"]
        self.assertEqual(document["Name"], "gapzero-restore-grc-archive")
        self.assertEqual(document["UpdateMethod"], "NewVersion")
        parameter = document["Content"]["parameters"]["ExpectedArchiveSha256"]
        self.assertEqual(parameter["interpolationType"], "ENV_VAR")
        self.assertEqual(parameter["allowedPattern"], "^[0-9a-f]{64}$")
        script = document["Content"]["mainSteps"][0]["inputs"]["runCommand"][0]["!Sub"]
        self.assertIn("archive_key='evidence/restore/20261017/gapzero-archive-20261017.tgz'", script)
        self.assertIn("Archive digest verification failed.", script)
        self.assertNotIn("AWS-RunShellScript", script)

    def test_evidence_bucket_access_is_logged(self):
        logging = self.resources["EvidenceBucket"]["Properties"]["LoggingConfiguration"]
        self.assertEqual(logging["DestinationBucketName"], {"!Ref": "AccessLogBucket"})


class AccountBaselineTest(unittest.TestCase):
    def setUp(self):
        self.resources = _template("account-security-baseline.yml")["Resources"]

    def test_trail_is_the_one_the_grc_check_requires(self):
        trail = self.resources["ManagementTrail"]["Properties"]
        self.assertIs(trail["IsMultiRegionTrail"], True)
        self.assertIs(trail["IsLogging"], True)
        self.assertIs(trail["EnableLogFileValidation"], True)
        self.assertEqual(trail["EventSelectors"], [{"ReadWriteType": "All", "IncludeManagementEvents": True}])

    def test_log_bucket_is_locked_versioned_and_written_only_by_cloudtrail(self):
        bucket = self.resources["TrailLogBucket"]["Properties"]
        self.assertIs(bucket["ObjectLockEnabled"], True)
        self.assertEqual(bucket["VersioningConfiguration"]["Status"], "Enabled")
        statements = {item["Sid"]: item for item in self.resources["TrailLogBucketPolicy"]["Properties"]["PolicyDocument"]["Statement"]}
        self.assertEqual(statements["DenyEveryOtherWriter"]["Effect"], "Deny")
        self.assertIn("aws:SourceArn", statements["CloudTrailWriteOnlyThisTrail"]["Condition"]["StringEquals"])


class ScheduledAndLabStacksTest(unittest.TestCase):
    def test_private_collector_network_has_no_public_collector_ip_path(self):
        template = _template("private-connectors-network.yml")
        resources = template["Resources"]
        subnet = resources["PrivateCollectorSubnet"]["Properties"]
        self.assertIs(subnet["MapPublicIpOnLaunch"], False)
        self.assertEqual(resources["PrivateCollectorDefaultRoute"]["Properties"]["NatGatewayId"], {"!Ref": "CollectorNatGateway"})
        self.assertNotIn("AWS::EC2::SecurityGroup", {item["Type"] for item in resources.values()})
        metadata = template["Metadata"]["com.aws.cloudformation.Context"]
        self.assertIn("collector subnet never assigns public IPv4 addresses", metadata["must"])

    def test_cost_scheduler_targets_only_the_greenbone_batch_instance(self):
        template = _template("cost-scheduler.yml")
        self.assertEqual(template["Parameters"]["GreenboneInstanceId"]["Default"], "")
        self.assertEqual(template["Conditions"]["HasGreenboneInstance"], {"!Not": [{"!Equals": [{"!Ref": "GreenboneInstanceId"}, ""]}]})
        role = template["Resources"]["GreenboneBatchSchedulerRole"]["Properties"]
        statement = role["Policies"][0]["PolicyDocument"]["Statement"][0]
        self.assertEqual(statement["Resource"], {"!Sub": "arn:${AWS::Partition}:ec2:${AWS::Region}:${AWS::AccountId}:instance/*"})
        self.assertEqual(statement["Condition"]["StringEquals"]["aws:ResourceTag/GapZer0GreenboneBatchSchedule"], "true")
        for name, expression in (("StartGreenboneBatchWindow", "cron(15 23 ? * * *)"), ("StopGreenboneBatchWindow", "cron(0 0 ? * * *)")):
            schedule = template["Resources"][name]
            self.assertEqual(schedule["Condition"], "HasGreenboneInstance")
            self.assertEqual(schedule["Properties"]["ScheduleExpression"], expression)
            self.assertEqual(schedule["Properties"]["Target"]["Input"], {"!Sub": '{"InstanceIds":["${GreenboneInstanceId}"]}'})

    def test_daily_schedule_runs_a_fixed_document_for_its_own_rule(self):
        resources = _template("continuity-verification-schedule.yml")["Resources"]
        role = resources["DailyLiveVerificationScheduleRole"]["Properties"]
        condition = role["AssumeRolePolicyDocument"]["Statement"][0]["Condition"]["StringEquals"]
        self.assertIn("aws:SourceArn", condition)
        self.assertIn("aws:SourceAccount", condition)
        text = (INFRA / "continuity-verification-schedule.yml").read_text(encoding="utf-8")
        self.assertNotIn("AWS-RunShellScript", text.replace("# AWS-RunShellScript would", ""))
        target = resources["DailyLiveVerificationSchedule"]["Properties"]["Targets"][0]
        # An empty Input keeps EventBridge from passing the event as parameters.
        self.assertEqual(target["Input"], "{}")

    def test_daily_schedule_runs_at_its_fixed_daily_time(self):
        rule = _template("continuity-verification-schedule.yml")["Resources"]["DailyLiveVerificationSchedule"]
        # 00:15 UTC = 09:15 KST.
        self.assertEqual(rule["Properties"]["ScheduleExpression"], "cron(15 0 * * ? *)")

    def test_snapshot_scheduler_is_no_longer_limited_to_retired_operating_hours(self):
        schedule = _template("snapshot-scheduler.yml")["Resources"]["SnapshotWorkerSchedule"]["Properties"]
        self.assertEqual(schedule["ScheduleExpression"], "cron(0/15 * ? * * *)")
        self.assertEqual(schedule["ScheduleExpressionTimezone"], "Asia/Seoul")

    def test_greenbone_lab_reads_only_its_dedicated_secret(self):
        text = (INFRA / "greenbone-practice.yml").read_text(encoding="utf-8")
        self.assertNotIn("secret:gapzero/security-connectors", text)
        self.assertIn("CONNECTOR_SECRET_ID=${GreenboneConnectorSecretArn}", text)
        self.assertIn("OnCalendar=*-*-* 14:45:00 UTC", text)
        self.assertIn("Persistent=false", text)
        self.assertNotIn("OnUnitActiveSec=15min", text)
        template = _template("greenbone-practice.yml")
        resources = template["Resources"]
        self.assertNotIn("GreenboneConnectorSecret", resources)
        self.assertIn("GreenboneConnectorSecretArn", template["Parameters"])
        policy = resources["GreenboneRuntimeRole"]["Properties"]["Policies"][0]["PolicyDocument"]["Statement"][0]
        self.assertEqual(policy["Resource"], {"!Ref": "GreenboneConnectorSecretArn"})
        instance_context = resources["GreenboneInstance"]["Metadata"]["com.aws.cloudformation.Context"]
        self.assertIn("export only a completed report selected by the dedicated secret; never start a scan", instance_context["must"])

    def test_greenbone_bootstrap_updates_replace_instead_of_restarting_the_instance(self):
        template = _template("greenbone-practice.yml")
        self.assertEqual(template["Parameters"]["BootstrapRevision"]["AllowedPattern"], "^sha256:[a-f0-9]{64}$")
        resources = template["Resources"]
        launch_template = resources["GreenboneBootstrapLaunchTemplate"]["Properties"]
        self.assertIn("${BootstrapRevision}", launch_template["LaunchTemplateData"]["UserData"]["Fn::Base64"]["!Sub"])
        instance_template = resources["GreenboneInstance"]["Properties"]["LaunchTemplate"]
        self.assertEqual(instance_template["LaunchTemplateId"], {"!Ref": "GreenboneBootstrapLaunchTemplate"})
        self.assertEqual(instance_template["Version"], {"!GetAtt": "GreenboneBootstrapLaunchTemplate.LatestVersionNumber"})

    def test_greenbone_retries_transient_compose_health_before_installing_export_timer(self):
        text = (INFRA / "greenbone-practice.yml").read_text(encoding="utf-8")
        retry = """for compose_attempt in $(seq 1 12); do
            if docker compose -f compose.yaml up -d; then
              break
            fi
            if [ \"$compose_attempt\" -eq 12 ]; then
              echo \"Greenbone Compose did not become ready after 12 attempts.\" >&2
              exit 1
            fi
            sleep 30
          done"""
        self.assertIn(retry, text)
        self.assertLess(text.index(retry), text.index("systemctl enable --now greenbone-completed-report-export.timer"))


class WorkflowSupplyChainTest(unittest.TestCase):
    def test_every_action_is_pinned_to_a_commit(self):
        for path in WORKFLOWS.glob("*.yml"):
            for line in path.read_text(encoding="utf-8").splitlines():
                match = re.search(r"uses:\s*([^\s#]+)", line)
                if match and not match.group(1).startswith("./"):
                    with self.subTest(workflow=path.name, action=match.group(1)):
                        self.assertRegex(match.group(1), r"@[0-9a-f]{40}$")

    def test_deploy_leaves_web_running_after_deployment(self):
        workflow = yaml.safe_load((WORKFLOWS / "deploy-ec2.yml").read_text(encoding="utf-8"))
        steps = workflow["jobs"]["deploy"]["steps"]
        start = next(step for step in steps if step.get("name") == "Start resources")
        stoppers = [step for step in steps if "aws ec2 stop-instances" in step.get("run", "")]
        self.assertEqual(stoppers, [])
        self.assertNotIn("OPERATING_HOURS_KST", workflow["env"])
        self.assertIn("aws ec2 start-instances", start["run"])

    def test_workflow_resolves_only_greenbone_for_cost_scheduling(self):
        workflow = yaml.safe_load((WORKFLOWS / "deploy-ec2.yml").read_text(encoding="utf-8"))
        schedules = workflow["jobs"]["schedules"]["steps"]
        resolve = next(step for step in schedules if step.get("id") == "resources")
        self.assertIn("GapZer0GreenboneBatchSchedule", resolve["run"])
        self.assertNotIn("GapZer0CostSchedule", resolve["run"])
        deploy = next(step for step in schedules if step["name"] == "Deploy the Greenbone batch schedules")
        self.assertIn("GreenboneInstanceId=$GREENBONE_INSTANCE_ID", deploy["run"])

    def test_private_collectors_are_opt_in_and_use_the_shared_network(self):
        workflow = yaml.safe_load((WORKFLOWS / "deploy-ec2.yml").read_text(encoding="utf-8"))
        private_network = workflow["jobs"]["private_connector_network"]
        self.assertIn("GAPZERO_PRIVATE_CONNECTORS_ENABLED", private_network["steps"][-1]["env"])
        private_network_script = private_network["steps"][-1]["run"]
        self.assertIn("gapzero-private-connectors-network", private_network_script)
        self.assertIn("Reusing the verified private collector subnet and NAT gateway", private_network_script)
        self.assertIn("no additional NAT gateway or Elastic IP will be allocated", private_network_script)
        self.assertIn("select(.SubnetId != $managed_subnet_id)", private_network_script)
        wazuh = workflow["jobs"]["wazuh"]
        self.assertIn("private_connector_network", wazuh["needs"])
        self.assertIn("PrivateSubnetId", wazuh["steps"][-1]["run"])
        self.assertIn("Removing the terminal failed Wazuh stack", wazuh["steps"][-1]["run"])
        greenbone = workflow["jobs"]["greenbone"]
        self.assertIn("private_connector_network", greenbone["needs"])
        greenbone_script = greenbone["steps"][-1]["run"]
        self.assertIn("InstanceType=t3.medium", greenbone_script)
        self.assertIn("GreenboneConnectorSecretArn=$greenbone_secret_arn", greenbone_script)
        self.assertIn("preserving its dedicated secret", greenbone_script)
        self.assertIn("continue-update-rollback", greenbone_script)
        self.assertIn("aws cloudformation wait stack-rollback-complete", greenbone_script)
        self.assertIn("BootstrapRevision=$greenbone_bootstrap_revision", greenbone_script)

    def test_report_workflows_never_assume_the_deployment_role(self):
        for name in ("trivy-secret-report.yml", "trivy-eol-report.yml"):
            text = (WORKFLOWS / name).read_text(encoding="utf-8")
            with self.subTest(workflow=name):
                self.assertNotIn("role/gapzero-github-deploy", text)
                self.assertIn("role/gapzero-github-report-publisher", text)
                self.assertIn("environment: gapzer0-report-publisher", text)


class ProxyHardeningTest(unittest.TestCase):
    def test_proxy_image_is_a_digest_pinned_supported_release(self):
        text = (ROOT / "FE" / "nginx.Dockerfile").read_text(encoding="utf-8")
        match = re.search(r"^FROM nginx:(\d+)\.(\d+)\.\d+-alpine@sha256:[0-9a-f]{64}$", text, re.M)
        self.assertIsNotNone(match)
        self.assertGreaterEqual((int(match.group(1)), int(match.group(2))), (1, 30))

    def test_proxy_hides_version_rejects_unknown_hosts_and_sets_headers(self):
        text = (ROOT / "FE" / "nginx.conf").read_text(encoding="utf-8")
        self.assertIn("server_tokens off;", text)
        self.assertIn("listen 80 default_server;", text)
        self.assertIn("ssl_reject_handshake on;", text)
        for header in ("Strict-Transport-Security", "X-Content-Type-Options", "X-Frame-Options", "Content-Security-Policy"):
            self.assertRegex(text, rf'add_header {header} ".+" always;')


class LocalDevelopmentPortsTest(unittest.TestCase):
    def test_development_services_listen_on_loopback_only(self):
        for path in ROOT.glob("docker-compose*.yml"):
            compose = yaml.safe_load(path.read_text(encoding="utf-8"))
            for name, service in (compose.get("services") or {}).items():
                for port in service.get("ports", []):
                    with self.subTest(file=path.name, service=name, port=port):
                        self.assertTrue(str(port).startswith("127.0.0.1:"))


if __name__ == "__main__":
    unittest.main()
