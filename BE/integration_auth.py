"""Map verified SAML identities to active DB users and server-owned grants."""
from flask import request, current_app
from psycopg.rows import dict_row
from framework_api import CatalogAccess, CatalogAccessError


def resolve_principal(actor):
    from framework_repository import application_connection
    with application_connection() as db:
        with db.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT id FROM iam.users WHERE lower(email)=lower(%s) AND status='active'", (actor.email,))
            users = cur.fetchall()
            if len(users) != 1:
                raise CatalogAccessError(403)
            user = users[0]["id"]
            cur.execute("""SELECT r.role_key FROM iam.global_role_assignments a
                JOIN iam.roles r ON r.id=a.role_id WHERE a.user_id=%s""", (user,))
            global_roles = [r["role_key"] for r in cur.fetchall()]
            cur.execute("""SELECT a.instance_id,r.role_key FROM iam.instance_role_assignments a
                JOIN iam.roles r ON r.id=a.role_id WHERE a.user_id=%s""", (user,))
            grants = {}
            for row in cur.fetchall():
                grants.setdefault(row["instance_id"], []).append(row["role_key"])
            scopes = list(grants)
            if "tenant_admin" in global_roles:
                cur.execute("SELECT id FROM grc.instances")
                scopes = [r["id"] for r in cur.fetchall()]
            return dict(actor_id=user, roles=global_roles, instance_ids=scopes, instance_roles=grants)


def catalog_access():
    if current_app.config.get("LOCAL_DEMO"):
        with current_app.config["DOMAIN_STORE"].transaction() as s:
            return CatalogAccess("workspace", tuple(r["id"] for r in s.all("SELECT id FROM grc_instances")))
    principal = request.environ.get("gapzero.principal")
    if not principal:
        raise CatalogAccessError(401)
    # This repository's canonical DB is one workspace; it has no tenant column.
    return CatalogAccess("workspace", tuple(principal["instance_ids"]))
