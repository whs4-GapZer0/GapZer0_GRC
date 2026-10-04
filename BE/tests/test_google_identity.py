"""Tests for the keyless AWS-to-Google WIF credential boundary."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gapzero.verification.connectors import google_identity


class FakeCredentials:
    def __init__(self, *, token: str = "short-lived-token", expiry: datetime | None = None, failure: Exception | None = None):
        self.token = token
        self.expiry = expiry or datetime.now(timezone.utc) + timedelta(minutes=30)
        self.failure = failure
        self.refresh_requests = []

    def refresh(self, request):
        self.refresh_requests.append(request)
        if self.failure:
            raise self.failure


class GoogleIdentityTest(unittest.TestCase):
    def configured_path(self) -> tuple[TemporaryDirectory, Path, dict[str, str]]:
        directory = TemporaryDirectory()
        path = Path(directory.name, "google-wif-credentials.json")
        path.write_text(json.dumps(google_identity.EXPECTED_CONFIGURATION), encoding="utf-8")
        return directory, path, {google_identity.GOOGLE_APPLICATION_CREDENTIALS: str(path)}

    def test_approved_external_account_configuration_refreshes_short_lived_token(self):
        directory, path, environment = self.configured_path()
        credentials = FakeCredentials()
        try:
            with patch.object(google_identity, "WIF_CREDENTIALS_PATH", path), \
                 patch.object(google_identity.aws.Credentials, "from_info", return_value=credentials) as load:
                token, expires_at = google_identity.access_token(("scope-a", "scope-b"), environment=environment)
        finally:
            directory.cleanup()
        self.assertEqual(token, "short-lived-token")
        self.assertGreater(expires_at, datetime.now(timezone.utc).timestamp())
        self.assertEqual(len(credentials.refresh_requests), 1)
        load.assert_called_once_with(google_identity.EXPECTED_CONFIGURATION, scopes=["scope-a", "scope-b"])

    def test_expected_configuration_is_accepted_by_the_installed_google_auth_library(self):
        credentials = google_identity.aws.Credentials.from_info(
            google_identity.EXPECTED_CONFIGURATION,
            scopes=["scope"],
        )
        self.assertEqual(credentials.service_account_email, google_identity.SERVICE_ACCOUNT_EMAIL)

    def test_bundled_container_configuration_is_exactly_the_reviewed_configuration(self):
        config_path = Path(google_identity.__file__).with_name("google-wif-credentials.json")
        self.assertEqual(json.loads(config_path.read_text(encoding="utf-8")), google_identity.EXPECTED_CONFIGURATION)

    def test_rejects_tampered_configuration_before_loading_google_credentials(self):
        directory, path, environment = self.configured_path()
        config = dict(google_identity.EXPECTED_CONFIGURATION)
        config["token_url"] = "https://untrusted.invalid/token"
        path.write_text(json.dumps(config), encoding="utf-8")
        try:
            with patch.object(google_identity, "WIF_CREDENTIALS_PATH", path), \
                 patch.object(google_identity.aws.Credentials, "from_info") as load:
                with self.assertRaisesRegex(google_identity.GoogleIdentityError, "승인된 provider") as raised:
                    google_identity.access_token(("scope",), environment=environment)
        finally:
            directory.cleanup()
        self.assertNotIn("untrusted.invalid", str(raised.exception))
        load.assert_not_called()

    def test_rejects_a_credential_path_other_than_the_deployed_wif_file(self):
        directory, path, _environment = self.configured_path()
        try:
            with patch.object(google_identity, "WIF_CREDENTIALS_PATH", path):
                with self.assertRaisesRegex(google_identity.GoogleIdentityError, "구성이 없습니다"):
                    google_identity.access_token(("scope",), environment={google_identity.GOOGLE_APPLICATION_CREDENTIALS: "/tmp/other.json"})
        finally:
            directory.cleanup()

    def test_missing_wif_configuration_file_is_a_safe_error(self):
        missing = Path("/missing/google-wif-credentials.json")
        with patch.object(google_identity, "WIF_CREDENTIALS_PATH", missing):
            with self.assertRaisesRegex(google_identity.GoogleIdentityError, "읽지 못했습니다"):
                google_identity.access_token(
                    ("scope",),
                    environment={google_identity.GOOGLE_APPLICATION_CREDENTIALS: str(missing)},  # same rendering on Windows
                )

    def test_refresh_failure_and_expired_token_do_not_leak_underlying_details(self):
        directory, path, environment = self.configured_path()
        try:
            with patch.object(google_identity, "WIF_CREDENTIALS_PATH", path), \
                 patch.object(google_identity.aws.Credentials, "from_info", return_value=FakeCredentials(failure=RuntimeError("sensitive endpoint detail"))):
                with self.assertRaisesRegex(google_identity.GoogleIdentityError, "인증에 실패") as raised:
                    google_identity.access_token(("scope",), environment=environment)
            self.assertNotIn("sensitive endpoint detail", str(raised.exception))
            with patch.object(google_identity, "WIF_CREDENTIALS_PATH", path), \
                 patch.object(google_identity.aws.Credentials, "from_info", return_value=FakeCredentials(expiry=datetime.now(timezone.utc) - timedelta(seconds=1))):
                with self.assertRaisesRegex(google_identity.GoogleIdentityError, "만료 시간"):
                    google_identity.access_token(("scope",), environment=environment)
        finally:
            directory.cleanup()
