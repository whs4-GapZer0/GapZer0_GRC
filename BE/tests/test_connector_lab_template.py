"""The connector lab host may publish only its own connector values and is reachable only from GapZer0."""

from __future__ import annotations

import unittest

from test_infrastructure_hardening import _actions, _statements, _template


class ConnectorLabTemplateTest(unittest.TestCase):
    def setUp(self):
        self.resources = _template("connector-lab.yml")["Resources"]

    def test_the_lab_writes_only_its_own_secrets(self):
        statements = _statements(self.resources["LabRuntimeRole"])
        writes = [s for s in statements if "secretsmanager:PutSecretValue" in _actions(s)]
        self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0]["Resource"], [{"!Ref": "LabConnectorSecret"}, {"!Ref": "LabAdminSecret"}])
        self.assertNotIn("security-connectors", repr(statements))
        self.assertEqual(self.resources["LabConnectorSecret"]["Properties"]["Name"], "gapzero/connector-lab")

    def test_only_the_lab_the_settings_writer_and_operators_may_change_the_values(self):
        statement = self.resources["LabConnectorSecretWriteLock"]["Properties"]["ResourcePolicy"]["Statement"][0]
        self.assertEqual(statement["Effect"], "Deny")
        allowed = repr(statement["Condition"]["ArnNotLike"]["aws:PrincipalArn"])
        self.assertIn("LabRuntimeRole", allowed)
        self.assertIn("gapzero-connector-settings-writer", allowed)

    def test_listeners_accept_only_the_gapzero_runtime_and_the_host_has_no_public_ip(self):
        group = self.resources["LabSecurityGroup"]["Properties"]
        self.assertEqual({rule["FromPort"] for rule in group["SecurityGroupIngress"]}, {8443, 8444, 8445})
        for rule in group["SecurityGroupIngress"]:
            self.assertEqual(rule["SourceSecurityGroupId"], {"!Ref": "GapZeroRuntimeSecurityGroupId"})
            self.assertNotIn("CidrIp", rule)
        instance = self.resources["LabInstance"]["Properties"]
        self.assertEqual(instance["SecurityGroupIds"], [{"!Ref": "LabSecurityGroup"}])
        self.assertEqual(instance["MetadataOptions"]["HttpTokens"], "required")
        self.assertTrue(instance["BlockDeviceMappings"][0]["Ebs"]["Encrypted"])

    def test_the_bootstrap_destroys_the_ca_key_and_hands_out_read_only_identities(self):
        script = self.resources["LabBootstrapDocument"]["Properties"]["Content"]["mainSteps"][0]["inputs"]["runCommand"][0]
        self.assertIn("shred -u ca.key", script)
        provision = self.resources["LabProvisionDocument"]["Properties"]["Content"]["mainSteps"][0]["inputs"]["runCommand"][0]
        self.assertIn("write_enabled=False", provision)
        self.assertIn('"VIEW_PORTFOLIO", "VIEW_VULNERABILITY"', provision)
        self.assertNotIn("print(connector", provision)


if __name__ == "__main__":
    unittest.main()
