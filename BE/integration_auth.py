"""Link verified SAML members to business identities, without local role grants."""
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

    SAML membership is the access authority. DB users identify business assignees;
    legacy DB role assignments never grant execution rights.
    """
    from framework_repository import application_connection
    email = actor.email.strip().lower()
    if not email or "@" not in email:
        raise ApplicationAccountError("A valid application email is required.")
    name = actor.display_name.strip() or email
    with application_connection() as db:
        with db.cursor(row_factory=dict_row) as cur:
            # Fast path for every request after the first: an active mirror whose name is
            # current needs neither the registration lock nor a write. Polling screens
            # (비서냥 every 30 seconds) would otherwise serialize on the lock.
            cur.execute("SELECT id, status, display_name FROM iam.users WHERE lower(btrim(email))=lower(%s)", (email,))
            current = cur.fetchall()
            if len(current) == 1 and current[0]["status"] == "active" and current[0].get("display_name") == name:
                cur.execute("SELECT id FROM grc.instances")
                return dict(actor_id=current[0]["id"], roles=[], instance_ids=[r["id"] for r in cur.fetchall()],
                            instance_roles={}, authorization_source="saml", read_all=True)
            # Serialize first-access registration across all API worker processes.
            # The transaction releases this lock on commit or rollback.
            cur.execute("SELECT pg_advisory_xact_lock(730032)")
            cur.execute("SELECT id, status FROM iam.users WHERE lower(btrim(email))=lower(%s)", (email,))
            users = cur.fetchall()
            if len(users) > 1:
                raise ApplicationAccountError("Multiple application accounts match this email. Contact the administrator.")
            if users:
                user = users[0]["id"]
                # A verified, allowlisted SAML login refreshes the directory mirror.
                cur.execute("UPDATE iam.users SET status='active', display_name=%s, updated_at=now() WHERE id=%s",
                            (name, user))
            else:
                user = "01" + f"{secrets.randbelow(10 ** 10):010d}"
                cur.execute("""INSERT INTO iam.users(id,email,display_name,status)
                    VALUES (%s,%s,%s,'active')""", (user, email, name))
            cur.execute("SELECT id FROM grc.instances")
            scopes = [r["id"] for r in cur.fetchall()]
            return dict(actor_id=user, roles=[], instance_ids=scopes, instance_roles={},
                        authorization_source="saml", read_all=True)


def catalog_access():
    if current_app.config.get("LOCAL_DEMO"):
        with current_app.config["DOMAIN_STORE"].transaction() as s:
            return CatalogAccess("workspace", tuple(r["id"] for r in s.all("SELECT id FROM grc_instances")))
    principal = request.environ.get("gapzero.principal")
    if not principal:
        raise CatalogAccessError(401)
    # This repository's canonical DB is one workspace; it has no tenant column.
    return CatalogAccess("workspace", tuple(principal["instance_ids"]))
