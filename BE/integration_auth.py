"""Map verified SAML identities to active DB users and server-owned grants."""
import secrets
from flask import request, current_app
from psycopg.rows import dict_row
from framework_api import CatalogAccess, CatalogAccessError


class ApplicationAccountError(CatalogAccessError):
    def __init__(self, detail):
        super().__init__(403)
        self.detail = detail


def resolve_principal(actor):
    """Called only after the signed SAML session and application allowlist pass.

    Approved members may read every Instance. Product write roles are never
    inferred from SAML membership, email domain, or first-login registration.
    """
    from framework_repository import application_connection
    email = actor.email.strip().lower()
    if not email or "@" not in email:
        raise ApplicationAccountError("A valid application email is required.")
    with application_connection() as db:
        with db.cursor(row_factory=dict_row) as cur:
            # Serialize first-access registration across all API worker processes.
            # The transaction releases this lock on commit or rollback.
            cur.execute("SELECT pg_advisory_xact_lock(730032)")
            cur.execute("SELECT id, status FROM iam.users WHERE lower(btrim(email))=lower(%s)", (email,))
            users = cur.fetchall()
            if len(users) > 1:
                raise ApplicationAccountError("Multiple application accounts match this email. Contact the administrator.")
            if users:
                if users[0]["status"] != "active":
                    raise ApplicationAccountError("This application account is inactive. Contact the administrator.")
                user = users[0]["id"]
            else:
                user = "01" + f"{secrets.randbelow(10 ** 10):010d}"
                cur.execute("""INSERT INTO iam.users(id,email,display_name,status)
                    VALUES (%s,%s,%s,'active')""", (user, email, actor.display_name.strip() or email))
            cur.execute("""SELECT r.role_key FROM iam.global_role_assignments a
                JOIN iam.roles r ON r.id=a.role_id WHERE a.user_id=%s""", (user,))
            global_roles = [r["role_key"] for r in cur.fetchall()]
            cur.execute("""SELECT a.instance_id,r.role_key FROM iam.instance_role_assignments a
                JOIN iam.roles r ON r.id=a.role_id WHERE a.user_id=%s""", (user,))
            grants = {}
            for row in cur.fetchall():
                grants.setdefault(row["instance_id"], []).append(row["role_key"])
            # Team policy: all approved active members can read all instances.
            # instance_roles remains the actual DB grant map for write checks.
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
