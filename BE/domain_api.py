"""API validation and authorization. Identity is supplied by trusted WSGI middleware."""
import hashlib
import json
import re
import sqlite3
import psycopg
from uuid import UUID

from flask import current_app, jsonify, request
from domain_service import DomainError, actor, control, execute, stamp

IMPLEMENTED = {"listInstances", "createInstance", "getInstance", "getInstanceControlSummary",
               "listInstanceControlRegister", "getInstanceControl",
               "listInstanceControlVerificationAlerts", "getInstanceControlTimeline",
               "listIssues", "createIssueRecord", "getIssue", "listExceptions", "createExceptionRecord"}


def schema_validate(value, schema, document):
    if "$ref" in schema:
        target = document
        for part in schema["$ref"].split("/")[1:]:
            target = target[part]
        return schema_validate(value, target, document)
    if "oneOf" in schema:
        for variant in schema["oneOf"]:
            try:
                schema_validate(value, variant, document)
                return
            except DomainError:
                pass
        raise DomainError(422, "Value does not match request schema")
    kind = schema.get("type")
    if kind == "null":
        if value is not None:
            raise DomainError(422, "Null required")
        return
    if kind == "object":
        if not isinstance(value, dict):
            raise DomainError(422, "JSON object required")
        if any(key not in value for key in schema.get("required", [])):
            raise DomainError(422, "Required request field missing")
        if schema.get("additionalProperties") is False and set(value) - set(schema["properties"]):
            raise DomainError(422, "Unknown request field")
        for key, item in value.items():
            if key in schema.get("properties", {}):
                schema_validate(item, schema["properties"][key], document)
    if kind == "string":
        if not isinstance(value, str):
            raise DomainError(422, "String required")
        if len(value.strip()) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", 100000):
            raise DomainError(422, "Invalid string length")
        if "pattern" in schema and not re.fullmatch(schema["pattern"], value):
            raise DomainError(422, "Invalid identifier format")
        if schema.get("format") == "date-time":
            stamp(value)
    if "enum" in schema and value not in schema["enum"]:
        raise DomainError(422, "Invalid enum value")


def principal():
    if current_app.config.get("LOCAL_DEMO"):
        return {"actor_id": "100000000001", "roles": ["tenant_admin"], "instance_ids": []}
    value = request.environ.get("gapzero.principal")
    if not isinstance(value, dict) or not value.get("actor_id"):
        raise DomainError(401, "Authenticated principal required")
    return value


def handler(operation, document, definition):
    def respond(**params):
        try:
            p = principal()
            is_write = request.method == "POST"
            data = request.get_json(silent=True) if is_write else None
            if is_write:
                # Creating an Instance is open to every approved member. Being an
                # approved member is already proven twice before this point:
                # principal() rejects an unauthenticated caller, and the principal
                # resolver rejects a SAML identity that is not an active
                # application user. No further role grant is required, so a team
                # member can register the scope they are responsible for without
                # waiting for a global administrator. Every other write still
                # needs a workflow role.
                required = set() if operation == "createInstance" else {"tenant_admin", "control_owner", "reviewer", "tester"}
                if required and not set((p.get("roles", []) + [role for roles in p.get("instance_roles", {}).values() for role in roles])) & required:
                    raise DomainError(403, "Role not permitted")
                schema = document["components"]["requestBodies"][definition["requestBody"]["$ref"].split("/")[-1]]["content"]["application/json"]["schema"]
                schema_validate(data, schema, document)
                try:
                    key = str(UUID(request.headers.get("Idempotency-Key", "")))
                except ValueError:
                    raise DomainError(422, "UUID Idempotency-Key is required")
            for entry in definition.get("parameters", []):
                if "$ref" in entry:
                    entry = document["components"]["parameters"][entry["$ref"].split("/")[-1]]
                if entry.get("in") == "query" and entry["name"] in request.args and entry["name"] not in {"limit", "cursor"}:
                    schema_validate(request.args[entry["name"]], entry.get("schema", {}), document)
            with current_app.config["DOMAIN_STORE"].transaction(write=is_write) as s:
                actor(s, p["actor_id"])
                # Also check scope before replaying a cached response.
                if is_write and operation != "createInstance":
                    target = control(s, data["instance_control_id"], p)
                    if "instance_roles" in p and not set(p.get("roles", [])) & required and not set(p["instance_roles"].get(target["instance_id"], [])) & required:
                        raise DomainError(403, "Write role is not granted for this Instance")
                fingerprint = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest() if is_write else None
                if is_write:
                    saved = s.one("SELECT * FROM grc_idempotency WHERE actor_id=? AND operation=? AND key=?", (p["actor_id"], operation, key))
                    if saved:
                        if saved["fingerprint"] != fingerprint:
                            raise DomainError(409, "Idempotency key reused with another request")
                        result, status = json.loads(saved["response"]), saved["status"]
                    else:
                        result = execute(s, operation, params, data, p, request.args)
                        status = 201
                        s.insert("grc_idempotency", dict(actor_id=p["actor_id"], operation=operation, key=key,
                                 fingerprint=fingerprint, response=json.dumps(result), status=status))
                else:
                    result, status = execute(s, operation, params, data, p, request.args), 200
            response = jsonify(result)
            # The directory is navigation metadata.  It contains no live
            # provider observation or evidence payload and is safe for a very
            # short browser-private reuse.  Every control/test/evidence route
            # remains no-store so verification decisions are always current.
            if operation == "listInstances":
                response.headers["Cache-Control"] = "private, max-age=10, must-revalidate"
                response.headers["Vary"] = "Cookie"
            else:
                response.headers["Cache-Control"] = "private, no-store"
            if is_write:
                resource = {"createInstance": "instances", "createIssueRecord": "issues", "createExceptionRecord": "exceptions"}[operation]
                response.headers["Location"] = "/api/v1/" + resource + "/" + result["id"]
            return response, status
        except (sqlite3.Error, psycopg.Error, RuntimeError) as error:
            current_app.logger.error("Domain storage unavailable: %s", type(error).__name__)
            return jsonify(type="about:blank", title="Storage unavailable", status=503,
                code="storage_unavailable", instance=request.path, detail="The database operation could not be completed."), 503
        except DomainError as error:
            response = jsonify(type="about:blank", title="Request rejected", status=error.status,
                               code="domain_error", instance=request.path, detail=error.detail)
            response.content_type = "application/problem+json"
            return response, error.status
    return respond
