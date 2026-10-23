"""GapZer0 API route and Swagger bootstrap.

The OpenAPI document is the route source of truth. Framework read handlers use
PostgreSQL. Instance/issue/exception handlers use the canonical workflow views;
unassigned business operations remain 501 scaffolds. The SAML session
guard protects both implemented and scaffolded routes.
"""

from __future__ import annotations

import hmac
import os
import re
import secrets
from datetime import timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml
from flask import Flask, g, jsonify, redirect, request, send_file, session
from flask_swagger_ui import get_swaggerui_blueprint
from framework_api import HANDLERS as FRAMEWORK_HANDLERS
from domain_api import IMPLEMENTED, handler as domain_handler
from domain_store import Store
from integration_auth import resolve_principal, catalog_access, ApplicationAccountError
from framework_repository import PostgresFrameworkReader

from auth import (
    AuthenticatedActor,
    AuthenticationConfigurationError,
    AuthenticationError,
    SAMLAuthenticator,
    settings_from_environment,
)
from gapzero.errors import register_error_handlers
from gapzero.evidence.file_check import max_upload_bytes
from gapzero.evidence.handlers import HANDLERS as EVIDENCE_HANDLERS
from gapzero.prowler.handlers import HANDLERS as PROWLER_HANDLERS
from gapzero.retests.handlers import HANDLERS as RETEST_HANDLERS
from gapzero.verification.handlers import HANDLERS as VERIFICATION_HANDLERS
from gapzero.ai_assist.handlers import HANDLERS as AI_HANDLERS
from gapzero.buddy.handlers import HANDLERS as BUDDY_HANDLERS
from gapzero.assignments import HANDLERS as ASSIGNMENT_HANDLERS
from gapzero.notifications import HANDLERS as NOTIFICATION_HANDLERS
from gapzero.business_audit import HANDLERS as BUSINESS_AUDIT_HANDLERS
from gapzero.connections.handlers import HANDLERS as CONNECTION_HANDLERS

# operationId -> view function for PostgreSQL-backed operations. Add each area's
# handlers here; unlisted operations stay 501 (the SAML guard still applies).
HANDLERS = {
    **BUSINESS_AUDIT_HANDLERS,
    **NOTIFICATION_HANDLERS,
    **ASSIGNMENT_HANDLERS,
    **FRAMEWORK_HANDLERS,
    **EVIDENCE_HANDLERS,
    **PROWLER_HANDLERS,
    **RETEST_HANDLERS,
    **VERIFICATION_HANDLERS,
    **AI_HANDLERS,
    **BUDDY_HANDLERS,
    **CONNECTION_HANDLERS,
}

API_PREFIX = "/api/v1"
OPENAPI_ROUTE = "/api/openapi.yaml"
SWAGGER_ROUTE = "/api/docs"
HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}
PATH_PARAMETER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
SAFE_RETURN_PATH = re.compile(r"^/(?!/)")
AUTH_PUBLIC_ENDPOINTS = {
    "health_check",
    "start_login",
    "consume_assertion",
    "check_session",
}
UNSAFE_HTTP_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def default_spec_path() -> Path:
    """Locate the checked-in API contract in both local and container layouts."""

    return Path(__file__).resolve().parents[1] / "docs" / "gapzero-openapi-v1.yaml"


def load_openapi(spec_path: Path) -> dict[str, Any]:
    with spec_path.open(encoding="utf-8") as specification:
        document = yaml.safe_load(specification)

    if not isinstance(document, dict) or not isinstance(document.get("paths"), dict):
        raise ValueError(f"OpenAPI specification has no paths object: {spec_path}")
    return document


def flask_path(openapi_path: str) -> str:
    """Convert `/instances/{instanceId}` to Flask's path syntax."""

    return PATH_PARAMETER.sub(r"<string:\1>", f"{API_PREFIX}{openapi_path}")


def not_implemented(operation_id: str):
    """Return a consistent scaffold response for each documented operation."""

    def handler(**_: str):
        return (
            jsonify(
                {
                    "status": 501,
                    "title": "API route scaffolded",
                    "detail": "The endpoint is registered and documented, but its domain behavior has not been implemented yet.",
                    "operation_id": operation_id,
                }
            ),
            501,
        )

    return handler


def problem(status: int, title: str, detail: str):
    """Return a small RFC 9457-style response without leaking internal state."""

    return jsonify({"status": status, "title": title, "detail": detail}), status


def parse_csv(value: str | None) -> frozenset[str]:
    return frozenset(
        item.strip().casefold() for item in (value or "").split(",") if item.strip()
    )


def setting_value(
    config: dict[str, Any], config_key: str, environment_key: str
) -> str | None:
    """Load a deploy-time setting, allowing a root-owned mounted file.

    Files prevent secret material from being interpolated into the deployment
    command or exposed in a container's environment.  Explicit test config
    remains the highest-precedence source.
    """

    configured = config.get(config_key)
    if configured is not None:
        return str(configured)

    file_path = config.get(f"{config_key}_FILE") or os.environ.get(
        f"{environment_key}_FILE"
    )
    if file_path:
        try:
            return Path(str(file_path)).read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError):
            return None
    return os.environ.get(environment_key)


def expected_origin(app: Flask) -> str | None:
    """Return the only browser origin allowed to perform state changes."""

    configured = app.config.get("AUTH_EXPECTED_ORIGIN") or app.config.get(
        "GAPZERO_PUBLIC_URL"
    )
    public_url = str(configured or os.environ.get("GAPZERO_PUBLIC_URL", "")).rstrip(
        "/"
    )
    parsed = urlsplit(public_url)
    if parsed.scheme != "https" or not parsed.netloc:
        return None
    return f"{parsed.scheme}://{parsed.netloc}"


def is_same_origin_request(app: Flask) -> bool:
    origin = request.headers.get("Origin")
    configured_origin = expected_origin(app)
    return bool(
        origin
        and configured_origin
        and hmac.compare_digest(origin.rstrip("/"), configured_origin)
    )


def actor_is_allowed(app: Flask, actor: AuthenticatedActor) -> bool:
    """Apply the app-side allowlist in addition to IAM Identity Center assignment."""

    subjects = app.config["AUTH_ALLOWED_SUBJECTS"]
    domains = app.config["AUTH_ALLOWED_EMAIL_DOMAINS"]
    subject = actor.subject.casefold()
    email = actor.email.casefold()
    domain = email.rsplit("@", 1)[1] if "@" in email else ""
    return subject in subjects or email in subjects or domain in domains


def get_authenticated_actor(app: Flask) -> AuthenticatedActor | None:
    actor = AuthenticatedActor.from_session_value(session.get("actor"))
    if actor is None or not actor_is_allowed(app, actor):
        return None
    return actor


def safe_return_path(value: str | None) -> str:
    """Only return to an on-site path after SSO; external redirects are rejected."""

    if not value or "\\" in value or not SAFE_RETURN_PATH.match(value):
        return "/"
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or parsed.path.startswith("//"):
        return "/"
    return value


def register_openapi_routes(app: Flask, document: dict[str, Any]) -> None:
    """Register every HTTP operation declared in the OpenAPI contract."""

    for openapi_path, path_item in document["paths"].items():
        if not isinstance(path_item, dict):
            continue

        for method, operation in path_item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue

            operation_id = operation.get("operationId")
            if not isinstance(operation_id, str) or not operation_id:
                raise ValueError(f"Missing operationId for {method.upper()} {openapi_path}")

            app.add_url_rule(
                flask_path(openapi_path),
                endpoint=operation_id,
                view_func=(domain_handler(operation_id, document, operation) if operation_id in IMPLEMENTED and app.config.get("DOMAIN_STORE") else HANDLERS.get(operation_id, not_implemented(operation_id))),
                methods=[method.upper()],
            )


def create_app(
    spec_path: Path | None = None,
    config: dict[str, Any] | None = None,
    authenticator: Any | None = None,
) -> Flask:
    """Create the API service and mount Swagger UI plus contract-driven routes."""

    resolved_spec_path = (spec_path or default_spec_path()).resolve()
    document = load_openapi(resolved_spec_path)

    app = Flask(__name__)
    if config:
        app.config.update(config)

    if app.config.get("LOCAL_DEMO") and not app.config.get("DOMAIN_STORE"):
        raise ValueError("LOCAL_DEMO requires an explicit local store")
    if app.config.get("LOCAL_DEMO") and app.config["DOMAIN_STORE"].connection_factory:
        raise ValueError("LOCAL_DEMO cannot use PostgreSQL")
    if not app.config.get("TESTING") and not app.config.get("LOCAL_DEMO"):
        from framework_repository import application_connection
        app.config.setdefault("DOMAIN_STORE", Store(connection_factory=application_connection))
    app.config.setdefault("PRINCIPAL_RESOLVER", resolve_principal)
    app.config.setdefault("CATALOG_AUTHENTICATE", catalog_access)

    session_secret = setting_value(
        app.config, "SESSION_SECRET", "GAPZERO_SESSION_SECRET"
    )
    missing_session_secret = not bool(session_secret)
    if session_secret:
        app.secret_key = session_secret
    elif not app.config.get("TESTING"):
        # Sessions cannot be forged without a secret, but unavailable SSO must
        # fail closed rather than let a public deployment fall back to Flask's
        # development behavior.
        app.secret_key = secrets.token_urlsafe(48)

    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=not app.config.get("TESTING", False),
        # The SAML response is a cross-site POST from IAM Identity Center.
        SESSION_COOKIE_SAMESITE="None",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=1),
        AUTH_ALLOWED_SUBJECTS=parse_csv(
            setting_value(
                app.config, "AUTH_ALLOWED_SUBJECTS", "GAPZERO_AUTH_ALLOWED_SUBJECTS"
            )
        ),
        AUTH_ALLOWED_EMAIL_DOMAINS=parse_csv(
            setting_value(
                app.config,
                "AUTH_ALLOWED_EMAIL_DOMAINS",
                "GAPZERO_AUTH_ALLOWED_EMAIL_DOMAINS",
            )
        ),
        # 연동 관리자: emails or SAML subjects allowed to change connector settings.
        CONNECTION_ADMINS=parse_csv(
            (setting_value(app.config, "CONNECTION_ADMINS", "GAPZERO_CONNECTION_ADMINS") or "").replace("\n", ",")
        ),
    )

    if authenticator is None:
        if missing_session_secret and not app.config.get("TESTING"):
            app.extensions["gapzero_auth_configuration_error"] = (
                "Missing session-signing secret configuration"
            )
        else:
            try:
                authenticator = SAMLAuthenticator(settings_from_environment(os.environ))
            except AuthenticationConfigurationError as error:
                app.extensions["gapzero_auth_configuration_error"] = str(error)
                authenticator = None
    app.extensions["gapzero_authenticator"] = authenticator
    app.config["OPENAPI_SPEC_PATH"] = resolved_spec_path
    app.config["OPENAPI_VERSION"] = document["openapi"]
    app.config.setdefault("FRAMEWORK_READER", PostgresFrameworkReader())
    # Reject oversized uploads before parsing; the evidence file check enforces the exact limit.
    app.config["MAX_CONTENT_LENGTH"] = max_upload_bytes() + 1024 * 1024
    register_error_handlers(app)

    @app.before_request
    def require_authenticated_session():
        if app.config.get("LOCAL_DEMO"):
            from flask import request as local_request
            if local_request.remote_addr not in {"127.0.0.1", "::1"}:
                return problem(403, "Local only", "Local demo is loopback-only.")
            if request.method in UNSAFE_HTTP_METHODS and request.headers.get("Origin"):
                from urllib.parse import urlsplit as split_origin
                local_origin = split_origin(request.headers["Origin"])
                if local_origin.scheme != "http" or local_origin.hostname not in {"localhost", "127.0.0.1", "::1"}:
                    return problem(403, "Invalid origin", "Use the local development server.")
            g.actor = AuthenticatedActor("local-demo", "local@example.invalid", "로컬 개발자")
            return None
        if app.config.get("LOCAL_POSTGRES_DEMO"):
            # Configured only by workflow_dev_run.py. It keeps the actual
            # PostgreSQL workflow path browser-testable without weakening SAML
            # protection on a deployed application.
            if request.remote_addr not in {"127.0.0.1", "::1"}:
                return problem(403, "Local only", "Local PostgreSQL demo is loopback-only.")
            if request.method in UNSAFE_HTTP_METHODS and request.headers.get("Origin"):
                from urllib.parse import urlsplit as split_origin
                local_origin = split_origin(request.headers["Origin"])
                if local_origin.scheme != "http" or local_origin.hostname not in {"localhost", "127.0.0.1", "::1"}:
                    return problem(403, "Invalid origin", "Use the local development server.")
            actor = AuthenticatedActor(
                "local-postgres-demo",
                str(app.config["LOCAL_POSTGRES_DEMO_EMAIL"]),
                str(app.config["LOCAL_POSTGRES_DEMO_NAME"]),
            )
            g.actor = actor
        else:
            if request.endpoint in AUTH_PUBLIC_ENDPOINTS:
                return None
            actor = get_authenticated_actor(app)
            if actor is None:
                session.clear()
                return problem(401, "Authentication required", "Sign in through IAM Identity Center.")
            # The pending SAML-session cookie must be cross-site for the IdP's
            # POST callback.  Therefore every authenticated state-changing route
            # verifies the browser Origin; the ACS endpoint is exempt because its
            # cryptographically random RelayState is already correlated to the
            # request initiated by this browser.
            if request.method in UNSAFE_HTTP_METHODS and not is_same_origin_request(app):
                return problem(403, "Invalid request origin", "Use the GapZer0 web application.")
            g.actor = actor
        if (request.endpoint in IMPLEMENTED and app.config.get("DOMAIN_STORE")) or request.endpoint in HANDLERS:
            try:
                request.environ["gapzero.principal"] = app.config["PRINCIPAL_RESOLVER"](actor)
            except Exception as error:
                from framework_api import CatalogAccessError
                if isinstance(error, ApplicationAccountError):
                    return problem(error.status, "Access denied", error.detail)
                if isinstance(error, CatalogAccessError):
                    return problem(error.status, "Access denied", "An active application account is required.")
                app.logger.error("Principal lookup failed: %s", type(error).__name__)
                return problem(503, "Authorization unavailable", "Application permissions could not be loaded.")
            # Writes check the persisted target assignee inside their transaction.
            # There is no global product administrator or local role bypass.
        return None

    @app.after_request
    def protect_ai_responses(response):
        if request.endpoint in AI_HANDLERS:
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/healthz")
    def health_check():
        return "", 204

    @app.get("/api/auth/login")
    def start_login():
        active_authenticator = app.extensions["gapzero_authenticator"]
        if active_authenticator is None:
            return problem(
                503,
                "Authentication unavailable",
                "IAM Identity Center has not been configured on this deployment.",
            )
        if not app.config["AUTH_ALLOWED_SUBJECTS"] and not app.config[
            "AUTH_ALLOWED_EMAIL_DOMAINS"
        ]:
            return problem(
                503,
                "Authentication unavailable",
                "No application allowlist has been configured.",
            )

        relay_state = secrets.token_urlsafe(32)
        try:
            login = active_authenticator.start_login(relay_state)
        except (AuthenticationConfigurationError, AuthenticationError):
            return problem(
                503,
                "Authentication unavailable",
                "IAM Identity Center sign-in could not be started.",
            )

        session.clear()
        session["saml_request_id"] = login.request_id
        session["saml_relay_state"] = relay_state
        session["post_login_path"] = safe_return_path(request.args.get("return_to"))
        session.permanent = True
        return redirect(login.redirect_url, code=302)

    @app.post("/api/auth/acs")
    def consume_assertion():
        active_authenticator = app.extensions["gapzero_authenticator"]
        request_id = session.get("saml_request_id")
        expected_relay_state = session.get("saml_relay_state")
        received_relay_state = request.form.get("RelayState")
        saml_response = request.form.get("SAMLResponse")
        if (
            active_authenticator is None
            or not isinstance(request_id, str)
            or not isinstance(expected_relay_state, str)
            or not isinstance(received_relay_state, str)
            or not hmac.compare_digest(expected_relay_state, received_relay_state)
            or not saml_response
        ):
            session.clear()
            return problem(400, "Invalid sign-in response", "The sign-in request is invalid or expired.")

        try:
            actor = active_authenticator.authenticate_response(saml_response, request_id)
        except (AuthenticationConfigurationError, AuthenticationError):
            session.clear()
            return problem(401, "Sign-in rejected", "The IAM Identity Center assertion is invalid.")
        if not actor_is_allowed(app, actor):
            session.clear()
            return problem(403, "Access denied", "This identity is not approved for GapZer0.")

        return_to = safe_return_path(session.get("post_login_path"))
        session.clear()
        session["actor"] = actor.as_session_value()
        session.permanent = True
        return redirect(return_to, code=303)

    @app.get("/api/auth/session")
    def check_session():
        actor = g.actor if (app.config.get("LOCAL_DEMO") or app.config.get("LOCAL_POSTGRES_DEMO")) else get_authenticated_actor(app)
        if actor is None:
            session.clear()
            return problem(401, "Authentication required", "Sign in through IAM Identity Center.")
        return (
            jsonify(
                {
                    "subject": actor.subject,
                    "email": actor.email,
                    "display_name": actor.display_name,
                }
            ),
            200,
        )

    @app.post("/api/auth/logout")
    def sign_out():
        session.clear()
        return "", 204

    @app.get(OPENAPI_ROUTE)
    def openapi_document():
        return send_file(resolved_spec_path, mimetype="application/yaml")

    swagger_blueprint = get_swaggerui_blueprint(
        SWAGGER_ROUTE,
        OPENAPI_ROUTE,
        config={"app_name": "GapZer0 GRC API"},
    )
    app.register_blueprint(swagger_blueprint, url_prefix=SWAGGER_ROUTE)
    register_openapi_routes(app, document)
    return app


app = create_app()
