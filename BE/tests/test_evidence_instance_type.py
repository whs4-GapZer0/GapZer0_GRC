"""Evidence responses for an Instance stored with instance_type='legal_entity'.

New Instances are stored with the API value 'legal_entity', but the evidence
service only knew the legacy name 'organization', so any evidence owned by or
linked to such an Instance raised KeyError and the API answered 500.  Only the
database rows are faked; the service and Flask handler code run unchanged.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from app import create_app
from auth import AuthenticatedActor
from gapzero.evidence import service


NOW = datetime(2026, 10, 1, tzinfo=timezone.utc)
INSTANCE_ID = "030000000099"
EVIDENCE_ID = "110000000099"


class _Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None


class _Connection:
    """Returns one evidence asset owned by, and linked to, an Instance of the given stored type."""

    def __init__(self, instance_type: str):
        self.instance_type = instance_type

    def execute(self, sql, params=()):
        if "FROM evidence.evidence_assets AS asset" in sql:
            return _Result([{
                "id": EVIDENCE_ID, "created_at": NOW, "updated_at": NOW, "owner_id": "010001000001",
                "asset_key": "LEGAL-ENTITY-FIXTURE", "title": "법인 증적", "media_type": "application/pdf",
                "source_type": "manual_upload", "owner_instance_id": INSTANCE_ID,
                "instance_name": "법인 인스턴스", "instance_type": self.instance_type,
                "classification": "internal", "retention_policy_key": None, "status": "active",
            }])
        if "FROM evidence.control_evidence_links AS link" in sql and "linker" in sql:
            return _Result([_link_row(self.instance_type)])
        return _Result([])


def _link_row(instance_type: str) -> dict:
    return {
        "id": "140000000099", "instance_control_id": "090000000099", "instance_id": INSTANCE_ID,
        "instance_name": "법인 인스턴스", "instance_type": instance_type, "common_control_id": "080000000001",
        "control_key": "GOV-C-01", "control_title": "fixture", "domain": "Governance",
        "link_mode": "rolling", "linked_at": NOW,
    }


class EvidenceInstanceTypeTest(unittest.TestCase):
    def test_load_assets_maps_a_legal_entity_owner(self):
        items = service._load_assets(_Connection("legal_entity"))

        self.assertEqual(items[0]["owner_instance"], {"id": INSTANCE_ID, "name": "법인 인스턴스", "type": "legal_entity"})

    def test_usage_maps_a_legal_entity_instance(self):
        usage = service._usage(_link_row("legal_entity"))

        self.assertEqual(usage["instance"]["type"], "legal_entity")

    def test_legacy_organization_rows_still_map_to_legal_entity(self):
        self.assertEqual(service._load_assets(_Connection("organization"))[0]["owner_instance"]["type"], "legal_entity")
        self.assertEqual(service._usage(_link_row("organization"))["instance"]["type"], "legal_entity")

    def test_evidence_api_returns_200_for_a_legal_entity_instance(self):
        app = create_app(config={
            "TESTING": True,
            "PROPAGATE_EXCEPTIONS": False,  # a KeyError must surface as the production 500 response
            "SESSION_SECRET": "test-only",
            "AUTH_ALLOWED_EMAIL_DOMAINS": "example.test",
            "AUTH_EXPECTED_ORIGIN": "https://gapzero.test",
            "PRINCIPAL_RESOLVER": lambda actor: {"actor_id": "010001000001", "roles": ["tenant_admin"], "instance_ids": [], "instance_roles": {}},
        }, authenticator=object())
        client = app.test_client()
        with client.session_transaction() as browser_session:
            browser_session["actor"] = AuthenticatedActor("admin@example.test", "admin@example.test", "Admin").as_session_value()

        @contextmanager
        def transaction():
            yield _Connection("legal_entity")

        with patch("gapzero.evidence.handlers.db.transaction", transaction):
            listed = client.get(f"/api/v1/evidence?instance_id={INSTANCE_ID}")
            detail = client.get(f"/api/v1/evidence/{EVIDENCE_ID}?include=usages")

        self.assertEqual(listed.status_code, 200, listed.get_json())
        self.assertEqual(listed.get_json()["data"][0]["owner_instance"]["type"], "legal_entity")
        self.assertEqual(detail.status_code, 200, detail.get_json())
        self.assertEqual(detail.get_json()["usages"][0]["instance"]["type"], "legal_entity")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
