"""Contract-driven routes, framework HTTP handlers, and Swagger UI.

Framework handlers require a configured DB reader and verified access context.
Other business operations still return 501 until implemented.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml
from flask import Flask, jsonify, send_file
from flask_swagger_ui import get_swaggerui_blueprint
from framework_api import HANDLERS
from framework_repository import PostgresFrameworkReader

API_PREFIX = "/api/v1"
OPENAPI_ROUTE = "/api/openapi.yaml"
SWAGGER_ROUTE = "/api/docs"
HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}
PATH_PARAMETER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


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
                view_func=HANDLERS.get(operation_id, not_implemented(operation_id)),
                methods=[method.upper()],
            )


def create_app(spec_path: Path | None = None, *, config: dict[str, Any] | None = None) -> Flask:
    """Create the API service and mount Swagger UI plus contract-driven routes."""

    resolved_spec_path = (spec_path or default_spec_path()).resolve()
    document = load_openapi(resolved_spec_path)

    app = Flask(__name__)
    app.config["OPENAPI_SPEC_PATH"] = resolved_spec_path
    app.config["OPENAPI_VERSION"] = document["openapi"]
    app.config["FRAMEWORK_READER"] = PostgresFrameworkReader()
    if config:
        app.config.update(config)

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
