"""Regression tests for the deployment-time secret transport boundary."""

import json
import os
import re
import shutil
from pathlib import Path
import subprocess
import unittest


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DEPLOY_WORKFLOW = REPOSITORY_ROOT / ".github" / "workflows" / "deploy-ec2.yml"
BOOTSTRAP_TEMPLATE = REPOSITORY_ROOT / "infra" / "aws" / "bootstrap.yml"
PARAMETER_BUILDER = REPOSITORY_ROOT / "scripts" / "build-deployment-ssm-parameters.sh"


class DeploymentSecretBoundaryTests(unittest.TestCase):
    def test_remote_ssm_command_reads_the_deployment_secret_by_arn(self) -> None:
        workflow = DEPLOY_WORKFLOW.read_text(encoding="utf-8")

        self.assertIn("--document-name gapzero-deploy-ec2", workflow)
        self.assertIn("secretsmanager put-secret-value", workflow)
        self.assertIn('"file://$runtime_deployment_config_file"', workflow)
        self.assertNotIn("AWS-RunShellScript", workflow)

    def test_remote_ssm_command_does_not_embed_deployment_secret_values(self) -> None:
        workflow = DEPLOY_WORKFLOW.read_text(encoding="utf-8")

        for forbidden in (
            "--argjson commands",
            "runtime_deployment_config=",
            "write_deployment_value .tls_private_key_b64",
            "write_deployment_value .saml_metadata_b64",
        ):
            self.assertNotIn(forbidden, workflow)

    @unittest.skipUnless(shutil.which("bash") and shutil.which("jq"), "needs bash and jq (present on the CI runner)")
    def test_serialized_ssm_parameters_exclude_deployment_secret_sentinels(self) -> None:
        sentinels = {
            "TLS_CERT_B64": "certificate-sentinel",
            "TLS_CA_BUNDLE_B64": "ca-bundle-sentinel",
            "TLS_PRIVATE_KEY_B64": "private-key-sentinel",
            "SAML_METADATA_B64": "saml-metadata-sentinel",
            "AUTH_ALLOWED_SUBJECTS": "subjects-sentinel",
            "AUTH_ALLOWED_EMAIL_DOMAINS": "domains-sentinel",
        }
        completed = subprocess.run(
            ["bash", str(PARAMETER_BUILDER)],
            check=True,
            capture_output=True,
            text=True,
            env={
                **os.environ,
                **sentinels,
                "IMAGE_REVISION": "a" * 40,
                "DATABASE_ACTION": "migrate",
            },
        )
        parameters = json.loads(completed.stdout)

        self.assertEqual(parameters, {"ImageRevision": ["a" * 40], "DatabaseAction": ["migrate"]})
        for sentinel in sentinels.values():
            self.assertNotIn(sentinel, completed.stdout)

    def test_template_scopes_runtime_read_and_deployment_write_to_one_secret(self) -> None:
        template = BOOTSTRAP_TEMPLATE.read_text(encoding="utf-8")

        self.assertIn("RuntimeDeploymentConfigurationSecret:", template)
        self.assertIn("GapZer0DeploymentCommandDocument:", template)
        self.assertIn("UpdateMethod: NewVersion", template)
        self.assertIn("Name: gapzero/runtime-deployment-configuration", template)
        self.assertIn("Sid: ReadOnlyRuntimeDeploymentConfiguration", template)
        self.assertIn("Sid: WriteOnlyRuntimeDeploymentConfiguration", template)
        self.assertIn("Action: secretsmanager:PutSecretValue", template)
        self.assertIn("Resource: !Ref RuntimeDeploymentConfigurationSecret", template)
        self.assertIn("interpolationType: ENV_VAR", template)
        self.assertIn("allowedPattern: '^[0-9a-f]{40}$'", template)
        self.assertNotIn("AWS-RunShellScript", template)

    def test_fixed_document_preserves_keyless_google_runtime_configuration(self) -> None:
        template = BOOTSTRAP_TEMPLATE.read_text(encoding="utf-8")

        self.assertIn("GOOGLE_APPLICATION_CREDENTIALS=/etc/gapzero/google-wif-credentials.json", template)
        self.assertIn("-e GOOGLE_APPLICATION_CREDENTIALS", template)

    def test_ai_secret_is_independent_and_only_api_receives_validated_env_file(self) -> None:
        template = BOOTSTRAP_TEMPLATE.read_text(encoding="utf-8")
        workflow = DEPLOY_WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("Name: gapzero/ai-assist", template)
        self.assertIn("Resource: !Ref AIAssistConfigurationSecret", template)
        self.assertIn("Sid: ReadOnlyAIAssistConfiguration", template)
        self.assertIn('python ai_assist_runtime_env.py > "$ai_runtime_env_file"', template)
        lines = template.splitlines()
        consumers = [line for line in lines if "--env-file" in line]
        self.assertEqual(len(consumers), 1)
        self.assertIn("--name gapzero-api", consumers[0])
        self.assertLess(template.index("python ai_assist_runtime_env.py"), template.index("docker rm -f gapzero-api"))
        self.assertIn('trap \'rm -f "$ai_runtime_env_file"\' EXIT', template)
        self.assertNotIn("GAPZERO_AI_API_KEY", workflow)
        # Inspect only the IAM resource, excluding later resources and Outputs.
        deploy_role = re.search(r"(?ms)^  GitHubDeployRole:\n.*?(?=^  \S|^\S|\Z)", template)
        self.assertIsNotNone(deploy_role)
        self.assertNotIn("AIAssistConfigurationSecret", deploy_role.group())


if __name__ == "__main__":
    unittest.main()
