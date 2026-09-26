"""SAML authentication for the internal GapZer0 deployment.

AWS IAM Identity Center is the SAML identity provider.  This module only
establishes who signed in; product roles and per-instance grants remain a
server-side authorization concern when the PostgreSQL integration lands.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from saml2 import BINDING_HTTP_POST, BINDING_HTTP_REDIRECT
from saml2.client import Saml2Client
from saml2.config import SPConfig


class AuthenticationConfigurationError(RuntimeError):
    """The deployment lacks the mandatory SAML configuration."""


class AuthenticationError(RuntimeError):
    """A SAML login attempt could not be validated."""


@dataclass(frozen=True)
class AuthenticatedActor:
    """Minimal identity retained in the signed, short-lived application session."""

    subject: str
    email: str
    display_name: str

    def as_session_value(self) -> dict[str, str]:
        return {
            "subject": self.subject,
            "email": self.email,
            "display_name": self.display_name,
        }

    @classmethod
    def from_session_value(cls, value: object) -> "AuthenticatedActor | None":
        if not isinstance(value, dict):
            return None
        subject = value.get("subject")
        email = value.get("email")
        display_name = value.get("display_name")
        if not all(isinstance(item, str) and item for item in (subject, email, display_name)):
            return None
        return cls(subject=subject, email=email, display_name=display_name)


@dataclass(frozen=True)
class SAMLSettings:
    """Configuration supplied at deploy time, never committed with credentials."""

    public_url: str
    entity_id: str
    idp_metadata_path: Path

    @property
    def acs_url(self) -> str:
        return f"{self.public_url}/api/auth/acs"


@dataclass(frozen=True)
class LoginStart:
    request_id: str
    redirect_url: str


class SAMLAuthenticator:
    """Service-provider initiated SAML flow with signed assertion verification."""

    def __init__(self, settings: SAMLSettings):
        self._settings = settings

    def start_login(self, relay_state: str) -> LoginStart:
        request_id, info = self._client().prepare_for_authenticate(
            relay_state=relay_state,
            binding=BINDING_HTTP_REDIRECT,
        )
        headers = dict(info["headers"])
        redirect_url = headers.get("Location")
        if not redirect_url:
            raise AuthenticationError("IAM Identity Center did not provide an SSO redirect URL")
        return LoginStart(request_id=request_id, redirect_url=redirect_url)

    def authenticate_response(self, saml_response: str, request_id: str) -> AuthenticatedActor:
        try:
            response = self._client().parse_authn_request_response(
                saml_response,
                BINDING_HTTP_POST,
                outstanding={request_id: "gapzero-login"},
            )
        except Exception as error:  # PySAML2 exposes several validation exception types.
            raise AuthenticationError("The SAML response could not be verified") from error

        if response is None or response.get_subject() is None:
            raise AuthenticationError("The SAML response did not contain a subject")

        subject = response.get_subject().text
        if not subject:
            raise AuthenticationError("The SAML response did not contain a subject identifier")

        attributes = response.get_identity() or {}
        email = _first_attribute(attributes, "email") or subject
        display_name = (
            _first_attribute(attributes, "display_name")
            or _first_attribute(attributes, "name")
            or email
        )
        return AuthenticatedActor(subject=subject, email=email, display_name=display_name)

    def _client(self) -> Saml2Client:
        settings = self._settings
        if not settings.idp_metadata_path.is_file():
            raise AuthenticationConfigurationError(
                f"IAM Identity Center metadata is not readable: {settings.idp_metadata_path}"
            )

        config = SPConfig()
        config.load(
            {
                "entityid": settings.entity_id,
                "metadata": {"local": [str(settings.idp_metadata_path)]},
                "xmlsec_binary": "/usr/bin/xmlsec1",
                "allow_unknown_attributes": True,
                "service": {
                    "sp": {
                        "allow_unsolicited": False,
                        # IAM Identity Center does not validate signed incoming
                        # AuthnRequests. It does sign the assertion we validate.
                        "authn_requests_signed": False,
                        "want_assertions_signed": True,
                        "want_response_signed": False,
                        "name_id_policy_format": (
                            "urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress"
                        ),
                        "endpoints": {
                            "assertion_consumer_service": [
                                (settings.acs_url, BINDING_HTTP_POST),
                            ],
                        },
                    },
                },
            }
        )
        return Saml2Client(config)


def settings_from_environment(environment: dict[str, str]) -> SAMLSettings:
    """Load mandatory SAML settings and reject an accidentally open deployment."""

    required = {
        "GAPZERO_PUBLIC_URL": environment.get("GAPZERO_PUBLIC_URL", "").rstrip("/"),
        "GAPZERO_SAML_ENTITY_ID": environment.get("GAPZERO_SAML_ENTITY_ID", ""),
        "GAPZERO_SAML_IDP_METADATA_PATH": environment.get(
            "GAPZERO_SAML_IDP_METADATA_PATH", ""
        ),
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise AuthenticationConfigurationError(
            f"Missing SAML configuration: {', '.join(missing)}"
        )
    if not required["GAPZERO_PUBLIC_URL"].startswith("https://"):
        raise AuthenticationConfigurationError("GAPZERO_PUBLIC_URL must use HTTPS")

    return SAMLSettings(
        public_url=required["GAPZERO_PUBLIC_URL"],
        entity_id=required["GAPZERO_SAML_ENTITY_ID"],
        idp_metadata_path=Path(required["GAPZERO_SAML_IDP_METADATA_PATH"]),
    )


def _first_attribute(attributes: dict[str, Any], key: str) -> str | None:
    value = attributes.get(key)
    if isinstance(value, str) and value:
        return value
    if isinstance(value, list):
        for item in value:
            if isinstance(item, str) and item:
                return item
    return None
