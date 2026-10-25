"""연동 설정 security architecture, pinned as data.

Threat: any container on the web host that can reach instance metadata gets the instance role.
So (1) the instance role may read the connector secrets but change no secret, (2) changes go only
through a separate writer role that the API borrows for one save on behalf of a named admin, (3)
each connector secret's resource policy refuses writes from anyone else, and (4) only the backend
container bridge can reach instance metadata at all.
"""

from __future__ import annotations

import unittest

from test_infrastructure_hardening import _actions, _statements, _template

WRITER = "gapzero-connector-settings-writer"
CONNECTOR_SECRETS = ("gapzero/security-connectors-*", "gapzero/wazuh-connector-*", "gapzero/connector-lab-*")
SECRET_WRITES = {"secretsmanager:PutSecretValue", "secretsmanager:UpdateSecret", "secretsmanager:UpdateSecretVersionStage",
                 "secretsmanager:RestoreSecret"}


def _text(value) -> str:
    return repr(value)


class InstanceRoleCannotChangeSecretsTest(unittest.TestCase):
    def setUp(self):
        self.template = _template("bootstrap.yml")
        self.resources = self.template["Resources"]
        self.runtime = self.resources["WebRuntimeRole"]

    def test_instance_role_has_no_secret_write_and_an_explicit_deny(self):
        statements = []
        for policy in self.runtime["Properties"]["Policies"]:
            for statement in policy["PolicyDocument"]["Statement"]:
                # Conditional statements ({"!If": [condition, statement, NoValue]}) count as granted.
                statements += [item for item in statement["!If"][1:] if isinstance(item, dict) and "Effect" in item] if "!If" in statement else [statement]
        allowed = {action for statement in statements if statement["Effect"] == "Allow" for action in _actions(statement)}
        self.assertFalse({action for action in allowed if action.startswith("secretsmanager:") and action != "secretsmanager:GetSecretValue"})
        deny = next(statement for statement in statements if statement.get("Sid") == "DenyEverySecretWrite")
        self.assertEqual((deny["Effect"], deny["Resource"]), ("Deny", "*"))
        self.assertTrue(SECRET_WRITES | {"secretsmanager:PutResourcePolicy", "secretsmanager:DeleteResourcePolicy"} <= set(_actions(deny)))

    def test_instance_role_may_only_borrow_the_writer(self):
        statement = next(statement for statement in _statements(self.runtime) if statement.get("Sid") == "AssumeConnectorSettingsWriterOnSave")
        self.assertEqual(set(_actions(statement)), {"sts:AssumeRole", "sts:SetSourceIdentity"})
        self.assertIn(f"role/{WRITER}", _text(statement["Resource"]))


class WriterRoleTest(unittest.TestCase):
    def setUp(self):
        self.writer = _template("bootstrap.yml")["Resources"]["ConnectorSettingsWriterRole"]

    def test_only_the_api_for_a_named_admin_can_assume_it(self):
        properties = self.writer["Properties"]
        self.assertEqual(properties["RoleName"], WRITER)
        trust = properties["AssumeRolePolicyDocument"]["Statement"]
        self.assertEqual({_text(statement["Principal"]) for statement in trust}, {_text({"AWS": {"!GetAtt": "WebRuntimeRole.Arn"}})})
        assume = next(statement for statement in trust if statement["Action"] == "sts:AssumeRole")
        self.assertEqual(assume["Condition"]["StringLike"]["sts:RoleSessionName"], "gapzero-connection-save-*")
        self.assertIn("@", assume["Condition"]["StringLike"]["sts:SourceIdentity"])
        source = next(statement for statement in trust if statement["Action"] == "sts:SetSourceIdentity")
        self.assertIn("sts:SourceIdentity", source["Condition"]["StringLike"])

    def test_it_can_only_add_connector_secret_versions(self):
        statements = _statements(self.writer)
        self.assertEqual([_actions(statement) for statement in statements], [["secretsmanager:PutSecretValue"]])
        resources = _text(statements[0]["Resource"])
        for secret in CONNECTOR_SECRETS:
            self.assertIn(secret, resources)
        self.assertNotIn("'*'", resources)


class SecretResourcePolicyTest(unittest.TestCase):
    def _lock(self, resource: dict) -> dict:
        self.assertEqual(resource["Type"], "AWS::SecretsManager::ResourcePolicy")
        self.assertIs(resource["Properties"]["BlockPublicPolicy"], True)
        statement = resource["Properties"]["ResourcePolicy"]["Statement"][0]
        self.assertEqual((statement["Effect"], statement["Principal"]), ("Deny", "*"))
        self.assertTrue(SECRET_WRITES <= set(_actions(statement)))
        return statement["Condition"]["ArnNotLike"]["aws:PrincipalArn"]

    def test_security_connector_secret_refuses_writes_from_everyone_but_the_writer_and_operators(self):
        resources = _template("bootstrap.yml")["Resources"]
        lock = resources["SecurityConnectorSecretWriteLock"]
        self.assertEqual(lock["Properties"]["SecretId"], "gapzero/security-connectors")
        allowed = _text(self._lock(lock))
        self.assertIn(f"role/{WRITER}", allowed)
        self.assertIn("aws-reserved/sso.amazonaws.com/*", allowed)
        self.assertNotIn("gapzero-ec2-runtime", allowed)

    def test_wazuh_secret_also_allows_its_node(self):
        template = _template("wazuh.yml")
        allowed = _text(self._lock(template["Resources"]["WazuhConnectorSecretWriteLock"]))
        self.assertIn("WazuhRuntimeRole.Arn", allowed)
        self.assertIn(f"role/{WRITER}", allowed)
        self.assertNotIn("gapzero-ec2-runtime", allowed)

    def test_wazuh_node_merges_instead_of_replacing_and_keeps_values_off_the_command_line(self):
        script = (_template("wazuh.yml")["Resources"]["WazuhInstance"]["Properties"]["UserData"])
        text = _text(script)
        self.assertIn("--slurpfile existing", text)
        self.assertIn("$existing[0] + {WAZUH_API_URL", text)
        self.assertNotIn("--argjson existing", text)


class DetectionTest(unittest.TestCase):
    def test_every_connector_secret_change_can_be_sent_to_a_topic(self):
        template = _template("bootstrap.yml")
        rule = template["Resources"]["ConnectorSecretChangeAlert"]
        self.assertEqual(rule["Condition"], "HasConnectorSecretChangeTopicArn")
        pattern = rule["Properties"]["EventPattern"]["detail"]
        self.assertTrue({"PutSecretValue", "UpdateSecret", "PutResourcePolicy", "DeleteResourcePolicy"} <= set(pattern["eventName"]))
        self.assertEqual(pattern["requestParameters"]["secretId"], [{"wildcard": "*gapzero/security-connectors*"}, {"wildcard": "*gapzero/wazuh-connector*"},
                                                                    {"wildcard": "*gapzero/connector-lab*"}])

    def test_both_locks_take_a_break_glass_principal(self):
        for name, resource in (("bootstrap.yml", "SecurityConnectorSecretWriteLock"), ("wazuh.yml", "WazuhConnectorSecretWriteLock")):
            template = _template(name)
            self.assertIn("ConnectorSecretOperatorPrincipalArn", template["Parameters"])
            allowed = _text(template["Resources"][resource]["Properties"]["ResourcePolicy"]["Statement"][0]["Condition"])
            self.assertIn("HasConnectorSecretOperatorPrincipalArn", allowed)


class ContainerMetadataAccessTest(unittest.TestCase):
    def setUp(self):
        resources = _template("bootstrap.yml")["Resources"]
        content = resources["GapZer0DeploymentCommandDocument"]["Properties"]["Content"]
        self.script = content["mainSteps"][0]["inputs"]["runCommand"][0]["!Sub"]
        self.lines = self.script.splitlines()

    def _line(self, needle: str) -> str:
        found = [line for line in self.lines if needle in line]
        self.assertEqual(len(found), 1, needle)
        return found[0]

    def test_three_bridges_and_only_the_backend_reaches_metadata(self):
        self.assertIn("docker network create --driver bridge -o com.docker.network.bridge.name=gz-backend gapzero-backend", self.script)
        self.assertIn("docker network create --driver bridge --internal -o com.docker.network.bridge.name=gz-web gapzero-web", self.script)
        self.assertIn("-o com.docker.network.bridge.name=gz-ingress gapzero-ingress", self.script)
        # mangle PREROUTING: Docker never edits it, so the rule does not depend on Docker's chains
        self.assertIn("iptables -t mangle -I GAPZERO-IMDS 1 -i gz-backend -j RETURN", self.script)
        self.assertIn("iptables -t mangle -A GAPZERO-IMDS -j DROP", self.script)
        self.assertIn("iptables -t mangle -I PREROUTING 1 -d 169.254.169.254/32 -j GAPZERO-IMDS", self.script)
        self.assertNotIn("-F GAPZERO-IMDS", self.script)  # rules are only added: no empty-chain window
        self.assertNotIn("DOCKER-USER", self.script)
        unit = self._line("> /etc/systemd/system/gapzero-imds-guard.service")
        for part in ("'Before=docker.service network-pre.target'", "'RequiredBy=docker.service'", "'DefaultDependencies=no'"):
            self.assertIn(part, unit)  # in place before any container starts at boot; Docker does not start without it
        self.assertIn("systemctl enable gapzero-imds-guard.service", self.script)
        self.assertLess(self.script.index("systemctl restart gapzero-imds-guard.service"), self.script.index("case \"$database_action\" in"))

    def test_containers_sit_on_the_right_bridges(self):
        api = self._line("docker create --name gapzero-api")
        self.assertIn("--network gapzero-backend", api)
        self.assertIn("GAPZERO_CONNECTOR_WRITER_ROLE_ARN=${ConnectorSettingsWriterRole.Arn}", api)
        self.assertIn("docker network connect gapzero-web gapzero-api", self.script)
        self.assertIn("--network gapzero-web", self._line("docker run -d --name gapzero-grc"))
        proxy = self._line("docker create --name gapzero-proxy")
        self.assertIn("--network gapzero-ingress", proxy)
        self.assertLess(self.script.index("docker network connect gapzero-web gapzero-proxy"), self.script.index("docker start gapzero-proxy"))
        self.assertIn("--network gapzero-backend", self._line("snapshot_worker_unit="))
        for action in ("bootstrap)", "migrate)", "inspect)"):
            self.assertIn("--network gapzero-backend", self._line(f"  {action} docker run"))
        self.assertFalse([line for line in self.lines if "--network gapzero-network" in line])

    def test_the_rule_itself_is_checked_from_bridges_that_have_a_gateway(self):
        self.assertIn("for network in gapzero-ingress bridge; do", self.script)
        self.assertIn('docker run --rm --network "$network" "$api_image" python -c "$metadata_probe" || metadata_rc=$?', self.script)
        self.assertIn('[ "$metadata_rc" = 3 ] || {', self.script)
        probe = self._line("metadata_probe=")
        self.assertIn("'except e.HTTPError:' ' pass'", probe)  # an HTTP answer means it was reached
        self.assertIn("'sys.exit(10)'", probe)

    def test_the_deployment_fails_if_the_separation_does_not_hold(self):
        frontend = self._line("docker exec gapzero-grc node -e")
        self.assertIn("169.254.169.254/latest/api/token", frontend)
        self.assertIn("process.exit(10),()=>process.exit(3)", frontend)
        self.assertIn("|| frontend_metadata=$?", frontend)
        # Only "could not connect" passes; a missing container or node failing is not mistaken for isolation.
        self.assertIn('[ "$frontend_metadata" = 3 ] || {', self.script)
        self.assertIn("get_caller_identity", self._line("docker exec gapzero-api python -c"))

    def test_instance_metadata_still_requires_tokens(self):
        options = _template("bootstrap.yml")["Resources"]["WebInstance"]["Properties"]["MetadataOptions"]
        self.assertEqual(options["HttpTokens"], "required")
        self.assertEqual(options["HttpPutResponseHopLimit"], 2)  # the API container is one bridge hop away


if __name__ == "__main__":
    unittest.main()
