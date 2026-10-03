"""Google Drive authentication through the fixed AWS WIF configuration.

The external-account configuration is not a secret, but it controls where the
authentication library sends signed AWS identity material.  The collector only
accepts the reviewed, root-owned file path and the exact Google/AWS endpoints
created for the GapZer0 workload identity provider.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from google.auth import aws
from google.auth.transport.requests import Request


GOOGLE_APPLICATION_CREDENTIALS = "GOOGLE_APPLICATION_CREDENTIALS"
WIF_CREDENTIALS_PATH = Path("/etc/gapzero/google-wif-credentials.json")
MAX_CONFIGURATION_BYTES = 64 * 1024
PROJECT_NUMBER = "314667826377"
POOL_ID = "gapzero-aws-prod"
# Keep this ID aligned with the active provider in gapzer0.  The project uses
# a numeric zero in ``gapzer0``; using the visually similar letter ``o`` here
# makes STS reject the audience before Drive is contacted.
PROVIDER_ID = "gapzer0-aws-ec2"
SERVICE_ACCOUNT_EMAIL = "gapzero-drive-collector@gapzer0.iam.gserviceaccount.com"
AUDIENCE = f"//iam.googleapis.com/projects/{PROJECT_NUMBER}/locations/global/workloadIdentityPools/{POOL_ID}/providers/{PROVIDER_ID}"
TOKEN_URL = "https://sts.googleapis.com/v1/token"
IMPERSONATION_URL = f"https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/{SERVICE_ACCOUNT_EMAIL}:generateAccessToken"
AWS_CREDENTIAL_SOURCE = {
    "environment_id": "aws1",
    "region_url": "http://169.254.169.254/latest/meta-data/placement/availability-zone",
    "url": "http://169.254.169.254/latest/meta-data/iam/security-credentials",
    "regional_cred_verification_url": "https://sts.{region}.amazonaws.com?Action=GetCallerIdentity&Version=2011-06-15",
    "imdsv2_session_token_url": "http://169.254.169.254/latest/api/token",
}
EXPECTED_CONFIGURATION = {
    "type": "external_account",
    "audience": AUDIENCE,
    "subject_token_type": "urn:ietf:params:aws:token-type:aws4_request",
    "token_url": TOKEN_URL,
    "service_account_impersonation_url": IMPERSONATION_URL,
    "credential_source": AWS_CREDENTIAL_SOURCE,
}


class GoogleIdentityError(Exception):
    """A display-safe WIF configuration, authentication, or transport failure."""


def _credential_path(environment: Mapping[str, str] | None = None) -> Path:
    configured = (environment if environment is not None else os.environ).get(GOOGLE_APPLICATION_CREDENTIALS, "").strip()
    if configured != str(WIF_CREDENTIALS_PATH):
        raise GoogleIdentityError("Google WIF 자격증명 구성이 없습니다.")
    return WIF_CREDENTIALS_PATH


def _configuration(path: Path) -> dict[str, Any]:
    try:
        payload = path.read_bytes()
    except OSError:
        raise GoogleIdentityError("Google WIF 자격증명 구성을 읽지 못했습니다.") from None
    if not payload or len(payload) > MAX_CONFIGURATION_BYTES:
        raise GoogleIdentityError("Google WIF 자격증명 구성 크기가 올바르지 않습니다.")
    try:
        config = json.loads(payload)
    except (TypeError, ValueError):
        raise GoogleIdentityError("Google WIF 자격증명 구성 형식이 올바르지 않습니다.") from None
    if not isinstance(config, dict) or config != EXPECTED_CONFIGURATION:
        raise GoogleIdentityError("Google WIF 자격증명 구성이 승인된 provider와 일치하지 않습니다.")
    return config


def access_token(scopes: Sequence[str], *, environment: Mapping[str, str] | None = None, now: float | None = None) -> tuple[str, float]:
    """Exchange ambient AWS credentials for a short-lived Google access token."""

    config = _configuration(_credential_path(environment))
    try:
        credentials = aws.Credentials.from_info(config, scopes=list(scopes))
        credentials.refresh(Request())
        token = credentials.token
        expiry = credentials.expiry
    except Exception:  # third-party auth/transport errors must never leak provider details
        raise GoogleIdentityError("Google WIF 인증에 실패했습니다.") from None
    if not isinstance(token, str) or not token.strip():
        raise GoogleIdentityError("Google WIF 인증 토큰을 받지 못했습니다.")
    if not isinstance(expiry, datetime):
        raise GoogleIdentityError("Google WIF 인증 토큰 만료 시간이 올바르지 않습니다.")
    expires_at = expiry.replace(tzinfo=timezone.utc) if expiry.tzinfo is None else expiry.astimezone(timezone.utc)
    timestamp = expires_at.timestamp()
    if timestamp <= (time.time() if now is None else now):
        raise GoogleIdentityError("Google WIF 인증 토큰 만료 시간이 올바르지 않습니다.")
    return token, timestamp
