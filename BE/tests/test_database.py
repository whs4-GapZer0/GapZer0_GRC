import hashlib
import os
import unittest
from unittest.mock import patch

from botocore.exceptions import ClientError

from database import (
    MIGRATIONS_DIRECTORY,
    RDS_CA_BUNDLE,
    connect,
    database_settings,
    inspect_database,
    load_secret,
    required_environment,
    role_password_statement,
)


class DatabaseConfigurationTest(unittest.TestCase):
    def test_migrations_are_stored_at_the_repository_root(self) -> None:
        self.assertEqual(MIGRATIONS_DIRECTORY.parts[-2:], ("database", "migrations"))
        self.assertTrue((MIGRATIONS_DIRECTORY / "001_create_gapzero_schema.sql").is_file())

    @patch("database.connect")
    @patch("database.load_secret", return_value={"username": "app", "password": "not-logged"})
    def test_inspect_database_groups_columns_by_table(self, _load_secret, connect_factory) -> None:
        cursor = connect_factory.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
        cursor.fetchall.side_effect = [
            [("gapzero", "schema_migrations")],
            [
                (
                    "gapzero",
                    "schema_migrations",
                    "version",
                    "text",
                    "NO",
                    None,
                )
            ],
        ]

        result = inspect_database(
            {
                "AWS_REGION": "ap-northeast-2",
                "DB_HOST": "db.example.test",
                "DB_NAME": "gapzero",
                "DB_SECRET_ARN": "arn:example",
            }
        )

        self.assertEqual(
            result,
            {
                "database": "gapzero",
                "catalog_counts": {},
                "tables": [
                    {
                        "schema": "gapzero",
                        "name": "schema_migrations",
                        "columns": ["version text (required)"],
                    }
                ],
            },
        )

    @patch("database.connect")
    @patch("database.load_secret", return_value={"username": "app", "password": "not-logged"})
    def test_inspect_database_includes_catalog_counts_when_schema_exists(
        self, _load_secret, connect_factory
    ) -> None:
        cursor = connect_factory.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
        catalog_tables = [
            ("catalog", "frameworks"),
            ("catalog", "framework_releases"),
            ("catalog", "common_controls"),
            ("catalog", "common_control_revisions"),
            ("catalog", "requirements"),
            ("catalog", "control_requirement_mappings"),
        ]
        cursor.fetchall.side_effect = [
            catalog_tables,
            [],
            [
                ("frameworks", 1),
                ("framework_releases", 1),
                ("common_controls", 121),
                ("common_control_revisions", 121),
                ("requirements", 207),
                ("control_requirement_mappings", 379),
            ],
        ]

        result = inspect_database(
            {
                "AWS_REGION": "ap-northeast-2",
                "DB_HOST": "db.example.test",
                "DB_NAME": "gapzero",
                "DB_SECRET_ARN": "arn:example",
            }
        )

        self.assertEqual(
            result["catalog_counts"],
            {
                "frameworks": 1,
                "framework_releases": 1,
                "common_controls": 121,
                "common_control_revisions": 121,
                "requirements": 207,
                "control_requirement_mappings": 379,
            },
        )

    def test_database_settings_requires_every_non_secret_setting(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "AWS_REGION"):
                database_settings()

    def test_database_settings_returns_only_expected_values(self) -> None:
        environment = {
            "AWS_REGION": "ap-northeast-2",
            "DB_HOST": "database.example.internal",
            "DB_NAME": "gapzero",
            "DB_SECRET_ARN": "arn:aws:secretsmanager:region:account:secret:application",
        }

        with patch.dict(os.environ, environment, clear=True):
            self.assertEqual(database_settings(), environment)

    def test_required_environment_does_not_echo_missing_value(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "MISSING_VALUE") as error:
                required_environment("MISSING_VALUE")

        self.assertNotIn("secret-value", str(error.exception))

    @patch("database.boto3.client")
    def test_load_secret_reads_username_and_password(self, client_factory) -> None:
        client_factory.return_value.get_secret_value.return_value = {
            "SecretString": '{"username":"gapzero_app","password":"not-logged"}'
        }

        credentials = load_secret("application-secret", "ap-northeast-2")

        self.assertEqual(credentials, {"username": "gapzero_app", "password": "not-logged"})
        client_factory.assert_called_once_with("secretsmanager", region_name="ap-northeast-2")

    @patch("database.boto3.client")
    def test_load_secret_hides_aws_error_details(self, client_factory) -> None:
        client_factory.return_value.get_secret_value.side_effect = ClientError(
            {"Error": {"Code": "AccessDeniedException", "Message": "sensitive detail"}},
            "GetSecretValue",
        )

        with self.assertRaisesRegex(RuntimeError, "Unable to retrieve") as error:
            load_secret("application-secret", "ap-northeast-2")

        self.assertNotIn("sensitive detail", str(error.exception))

    @patch("database.psycopg.connect")
    def test_connect_verifies_the_rds_certificate_and_host(self, connection_factory) -> None:
        settings = {
            "AWS_REGION": "ap-northeast-2",
            "DB_HOST": "database.example.internal",
            "DB_NAME": "gapzero",
            "DB_SECRET_ARN": "application-secret",
        }

        with patch.dict(os.environ, {}, clear=True):
            connect(settings, {"username": "gapzero_app", "password": "not-logged"}, "gapzero")

        connection_factory.assert_called_once_with(
            host="database.example.internal",
            dbname="gapzero",
            user="gapzero_app",
            password="not-logged",
            connect_timeout=10,
            sslmode="verify-full",
            sslrootcert=str(RDS_CA_BUNDLE),
        )

    def test_bundled_rds_ca_holds_the_ap_northeast_2_roots(self) -> None:
        bundle = RDS_CA_BUNDLE.read_text(encoding="ascii")
        self.assertEqual(bundle.count("-----BEGIN CERTIFICATE-----"), 3)
        self.assertEqual(hashlib.sha256(RDS_CA_BUNDLE.read_bytes()).hexdigest(), "913fb5b814f17af79d4c1622584a8d0ceddf5b0d76fe353d0c7d1186cdd6b229")

    def test_role_password_statement_escapes_password_as_a_literal(self) -> None:
        statement = role_password_statement("CREATE", "gapzero_app", "pass'word")

        self.assertEqual(
            statement.as_string(None),
            "CREATE ROLE \"gapzero_app\" WITH LOGIN PASSWORD 'pass''word'",
        )

    def test_role_password_statement_rejects_unknown_operation(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unsupported role operation"):
            role_password_statement("DROP", "gapzero_app", "not-logged")


if __name__ == "__main__":
    unittest.main()
