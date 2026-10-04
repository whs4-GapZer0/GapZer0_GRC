"""Sprint 1 evidence API against the local stack (PostgreSQL + S3Mock).

Runs only when the stack is prepared; otherwise every test is skipped:

    docker compose -f docker-compose.dev.yml up -d
    python BE/dev_setup.py
    GAPZERO_LOCAL_STACK=1 PYTHONPATH=BE python -m unittest discover -s BE/tests
"""

import io
import os
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

LOCAL_STACK = os.environ.get("GAPZERO_LOCAL_STACK") == "1"
USER_ID = "010001000004"  # 재윤 이 (seed)
ORIGIN = "https://gapzero.test"
USER = {"Origin": ORIGIN}  # signed-in browser request from the app's own origin
CONTROL = "090001000001"  # 고객 서비스 A · GOV-C-01 (seed)
PDF = b"%PDF-1.4\n% integration test\n"


def unique_pdf() -> bytes:
    return PDF + f"% {uuid.uuid4()}\n".encode()


def load_local_env() -> None:
    for line in (Path(__file__).resolve().parents[1] / ".env.example").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key, value)


@unittest.skipUnless(LOCAL_STACK, "set GAPZERO_LOCAL_STACK=1 after docker compose up and BE/dev_setup.py")
class EvidenceApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        load_local_env()
        from app import create_app
        from auth import AuthenticatedActor
        from gapzero import db, storage

        cls.db = db
        cls.storage = storage
        cls.app = create_app(config={
            "TESTING": True,
            "PROPAGATE_EXCEPTIONS": False,  # exercise the production 500 problem response
            "SESSION_SECRET": "test-session-secret",
            "AUTH_ALLOWED_EMAIL_DOMAINS": "gapzero.internal",
            "AUTH_EXPECTED_ORIGIN": ORIGIN,
            # Production resolves the SAML e-mail to iam.users; the test pins the seeded user.
            "PRINCIPAL_RESOLVER": lambda actor: {"actor_id": USER_ID, "roles": ["control_owner"], "instance_ids": [], "instance_roles": {}},
        }, authenticator=object())
        cls.actor = AuthenticatedActor("member@gapzero.internal", "member@gapzero.internal", "재윤 이")
        # Writes are allowed only for the control's business assignee, so the signed-in test user owns the seeded controls.
        with db.transaction() as connection:
            connection.execute("UPDATE grc.instance_controls SET owner_id = %s WHERE instance_id = (SELECT instance_id FROM grc.instance_controls WHERE id = %s)", (USER_ID, CONTROL))

    def setUp(self) -> None:
        self.client = self.app.test_client()
        with self.client.session_transaction() as browser_session:
            browser_session["actor"] = self.actor.as_session_value()

    def upload(self, *, data: bytes | None = None, name: str = "evidence.pdf", headers: dict | None = None, **fields):
        data = unique_pdf() if data is None else data
        form = {"file": (io.BytesIO(data), name), "instance_control_id": CONTROL, "classification": "internal", **fields}
        return self.client.post("/api/v1/evidence-upload", headers=headers if headers is not None else USER, data=form, content_type="multipart/form-data")

    def count(self, sql: str, *params) -> int:
        with self.db.transaction() as connection:
            return connection.execute(sql, params).fetchone()["count"]

    # --- GET /evidence, GET /evidence/{id}, GET /instance-controls/{id}/evidence-links ---

    def test_list_separates_latest_and_usable_versions(self) -> None:
        rows = {row["id"]: row for row in self.client.get("/api/v1/evidence?limit=100").get_json()["data"]}
        iam_report = rows["110001000001"]
        self.assertEqual(iam_report["latest_version"]["version_no"], 5)
        self.assertEqual(iam_report["latest_version"]["review_status"], "pending_review")
        self.assertEqual(iam_report["usable_version"]["version_no"], 4)
        self.assertEqual(iam_report["active_usage_count"], 3)
        self.assertEqual(rows["110001000008"]["source_type"], "link")

    def test_list_filters_and_pages_on_the_server(self) -> None:
        pending = self.client.get("/api/v1/evidence?review_status=pending_review&limit=100").get_json()["data"]
        self.assertTrue(pending)
        self.assertTrue(all(row["latest_version"]["review_status"] == "pending_review" for row in pending))
        first = self.client.get("/api/v1/evidence?limit=2").get_json()
        self.assertEqual(len(first["data"]), 2)
        second = self.client.get(f"/api/v1/evidence?limit=2&cursor={first['page']['next_cursor']}").get_json()
        self.assertNotEqual(first["data"][0]["id"], second["data"][0]["id"])
        self.assertEqual(self.client.get("/api/v1/evidence?review_status=bogus").status_code, 400)

    def test_detail_include_adds_history_and_usages_only_when_asked(self) -> None:
        plain = self.client.get("/api/v1/evidence/110001000001").get_json()
        self.assertNotIn("versions", plain)
        detail = self.client.get("/api/v1/evidence/110001000001?include=versions,usages").get_json()
        self.assertEqual([version["version_no"] for version in detail["versions"]], [5, 4, 3])
        self.assertEqual(len(detail["usages"]), 3)
        self.assertEqual(self.client.get("/api/v1/evidence/119999999999").status_code, 404)

    def test_control_links_exclude_unlinked_rows(self) -> None:
        rows = self.client.get("/api/v1/instance-controls/090001000160/evidence-links").get_json()["data"]
        self.assertEqual([row["evidence_asset"]["id"] for row in rows], ["110001000008"])  # 자산 목록 link was unlinked on 9/5
        self.assertEqual(self.client.get("/api/v1/instance-controls/099999999999/evidence-links").status_code, 404)

    # --- POST /evidence-upload ---

    def test_upload_stores_object_and_records_version(self) -> None:
        pdf = unique_pdf()
        response = self.upload(data=pdf, title="업로드 테스트")
        self.assertEqual(response.status_code, 201, response.get_json())
        asset = response.get_json()
        detail = self.client.get(f"/api/v1/evidence/{asset['id']}?include=versions,usages").get_json()
        version = detail["versions"][0]
        self.assertEqual((version["version_no"], version["review_status"], version["storage_state"]), (1, "pending_review", "stored"))
        self.assertEqual(version["size_bytes"], len(pdf))
        self.assertEqual([usage["instance_control_id"] for usage in detail["usages"]], [CONTROL])
        with self.db.transaction() as connection:
            key = connection.execute("SELECT storage_reference FROM evidence.evidence_versions WHERE id = %s", (version["id"],)).fetchone()["storage_reference"]
        self.assertEqual(self.storage._client().get_object(Bucket=self.storage.bucket(), Key=key)["Body"].read(), pdf)

    def test_same_idempotency_key_returns_first_result(self) -> None:
        key, pdf = str(uuid.uuid4()), unique_pdf()
        first = self.upload(data=pdf, headers={**USER, "Idempotency-Key": key})
        second = self.upload(data=pdf, headers={**USER, "Idempotency-Key": key})
        self.assertEqual((first.status_code, second.status_code), (201, 200))
        self.assertEqual(first.get_json()["id"], second.get_json()["id"])

    def test_rejections_use_problem_json(self) -> None:
        cases = [
            (self.upload(data=b"MZ\x90 exe", name="fake.pdf"), 422, "CONTENT_MISMATCH"),
            (self.upload(headers={}), 403, None),  # state change without the app's Origin
            (self.upload(instance_control_id=""), 422, "REVIEWER_REQUIRED"),
            (self.upload(instance_control_id="099999999999"), 404, "INSTANCE_CONTROL_NOT_FOUND"),
            (self.upload(classification="secret"), 422, "INVALID_CLASSIFICATION"),
        ]
        for response, status, code in cases:
            with self.subTest(code=code):
                self.assertEqual(response.status_code, status)
                if code:
                    self.assertEqual(response.mimetype, "application/problem+json")
                    self.assertEqual(response.get_json()["code"], code)

    def test_storage_failure_leaves_no_database_rows(self) -> None:
        before = self.count("SELECT count(*) FROM evidence.evidence_versions")
        with patch.object(self.storage, "put_file", side_effect=RuntimeError("S3 down")):
            response = self.upload()
        self.assertEqual((response.status_code, response.get_json()["code"]), (500, "INTERNAL_ERROR"))
        self.assertNotIn("S3 down", response.get_data(as_text=True))
        self.assertEqual(self.count("SELECT count(*) FROM evidence.evidence_versions"), before)

    def test_database_failure_removes_the_stored_object(self) -> None:
        from gapzero.evidence import service

        stored_keys = []
        real_put = self.storage.put_file

        def remember(key, *args, **kwargs):
            stored_keys.append(key)
            return real_put(key, *args, **kwargs)

        with patch.object(self.storage, "put_file", side_effect=remember), \
             patch.object(service, "record_upload", side_effect=RuntimeError("DB down")):
            response = self.upload()
        self.assertEqual(response.status_code, 500)
        self.assertEqual(len(stored_keys), 1)
        with self.assertRaises(Exception):
            self.storage._client().head_object(Bucket=self.storage.bucket(), Key=stored_keys[0])

    def test_upload_to_request_records_submission_once(self) -> None:
        created = self.client.post("/api/v1/evidence-requests", headers=USER, json={
            "instance_control_id": CONTROL, "title": "업로드 연동 요청", "acceptance_criteria": "서명 포함",
            "requested_from_ids": [USER_ID], "due_at": "2026-12-31T14:59:59Z", "classification": "internal",
        }).get_json()
        self.assertEqual(self.upload(evidence_request_id=created["id"]).status_code, 201)
        self.assertEqual(self.count("SELECT count(*) FROM evidence.evidence_request_submissions WHERE request_id = %s", created["id"]), 1)
        self.assertEqual(self.upload(evidence_request_id=created["id"]).get_json()["code"], "REQUEST_NOT_OPEN")

    # --- one evidence, many controls/tests (no duplicate submission) ---

    def test_upload_links_several_controls_tests_and_reviewer(self) -> None:
        response = self.upload(title="여러 통제 공용 증적", additional_instance_control_ids="090001000091",
                               verification_result_ids="160001000001", reviewer_id="010001000003",
                               coverage_start="2026-07-01T00:00:00+09:00", coverage_end="2026-09-30T23:59:59+09:00")
        self.assertEqual(response.status_code, 201, response.get_json())
        detail = self.client.get(f"/api/v1/evidence/{response.get_json()['id']}?include=versions,usages").get_json()
        self.assertEqual(sorted(usage["instance_control_id"] for usage in detail["usages"]), [CONTROL, "090001000091"])
        version = detail["versions"][0]
        self.assertEqual(version["reviewer"]["id"], "010001000003")
        self.assertIsNotNone(version["coverage"])
        self.assertEqual(self.count("SELECT count(*) FROM testing.test_run_evidence WHERE test_run_id = %s AND evidence_version_id = %s",
                                    "160001000001", version["id"]), 1)

    def test_upload_rejects_bad_links(self) -> None:
        cases = [
            (self.upload(verification_result_ids="169999999999"), 404, "TEST_RUN_NOT_FOUND"),
            (self.upload(verification_result_ids="160001000002"), 422, "TEST_RUN_NOT_IN_LINKED_CONTROLS"),  # test of IAM-C-03, not linked
            (self.upload(additional_instance_control_ids="099999999999"), 404, "INSTANCE_CONTROL_NOT_FOUND"),
        ]
        for response, status, code in cases:
            with self.subTest(code=code):
                self.assertEqual((response.status_code, response.get_json()["code"]), (status, code))

    def test_same_file_is_rejected_with_the_existing_evidence(self) -> None:
        pdf = unique_pdf()
        first = self.upload(data=pdf).get_json()
        before = self.count("SELECT count(*) FROM evidence.evidence_versions")
        second = self.upload(data=pdf, name="renamed-copy.pdf")
        self.assertEqual((second.status_code, second.get_json()["code"]), (409, "DUPLICATE_EVIDENCE_FILE"))
        self.assertEqual(second.get_json()["existing_evidence_id"], first["id"])
        self.assertEqual(self.count("SELECT count(*) FROM evidence.evidence_versions"), before)

    def test_link_existing_evidence_then_unlink(self) -> None:
        asset = self.upload().get_json()["id"]
        other = "090001000066"
        linked = self.client.post(f"/api/v1/instance-controls/{other}/evidence-links", headers=USER, json={"evidence_asset_id": asset})
        self.assertEqual(linked.status_code, 201, linked.get_json())
        link = linked.get_json()
        self.assertEqual((link["status"], link["link_mode"], link["linked_by"]["id"]), ("active", "rolling", USER_ID))
        again = self.client.post(f"/api/v1/instance-controls/{other}/evidence-links", headers=USER, json={"evidence_asset_id": asset})
        self.assertEqual((again.status_code, again.get_json()["code"]), (409, "LINK_ALREADY_ACTIVE"))
        rows = self.client.get(f"/api/v1/instance-controls/{other}/evidence-links?limit=100").get_json()["data"]
        self.assertIn(asset, [row["evidence_asset"]["id"] for row in rows])

        ended = self.client.post(f"/api/v1/evidence-links/{link['id']}/unlink", headers=USER)
        self.assertEqual((ended.status_code, ended.get_json()["status"]), (200, "removed"))
        self.assertEqual(self.client.post(f"/api/v1/evidence-links/{link['id']}/unlink", headers=USER).status_code, 409)
        rows = self.client.get(f"/api/v1/instance-controls/{other}/evidence-links?limit=100").get_json()["data"]
        self.assertNotIn(asset, [row["evidence_asset"]["id"] for row in rows])
        self.assertEqual(self.count("SELECT count(*) FROM evidence.control_evidence_links WHERE id = %s AND unlinked_at IS NOT NULL", link["id"]), 1)
        relinked = self.client.post(f"/api/v1/instance-controls/{other}/evidence-links", headers=USER, json={"evidence_asset_id": asset})
        self.assertEqual(relinked.status_code, 201)

    def test_link_validation(self) -> None:
        asset = self.upload().get_json()["id"]
        url = f"/api/v1/instance-controls/{CONTROL}/evidence-links"
        cases = [
            (self.client.post(url, headers=USER, json={"evidence_asset_id": "119999999999"}), 404),
            (self.client.post("/api/v1/instance-controls/099999999999/evidence-links", headers=USER, json={"evidence_asset_id": asset}), 404),
            (self.client.post(url, headers=USER, json={"evidence_asset_id": asset, "link_mode": "snapshot"}), 422),
            (self.client.post(url, headers=USER, json={"evidence_asset_id": asset}), 409),  # upload already linked it here
        ]
        for response, status in cases:
            self.assertEqual(response.status_code, status, response.get_json())

    # --- POST /evidence-requests ---

    def test_create_request_validates_and_persists(self) -> None:
        response = self.client.post("/api/v1/evidence-requests", headers=USER, json={
            "instance_control_id": CONTROL, "title": "분기 권한 목록", "acceptance_criteria": "시스템별 권한 보유자",
            "requested_from_ids": ["010001000001"], "due_at": "2026-10-15T14:59:59Z", "classification": "internal",
            "target_period_start": "2026-07-01T00:00:00+09:00", "target_period_end": "2026-09-30T23:59:59+09:00",
        })
        self.assertEqual(response.status_code, 201, response.get_json())
        body = response.get_json()
        self.assertEqual((body["status"], body["display_state"], body["assignee"]["display_name"]), ("open", "not_submitted", "김대리"))
        self.assertEqual(self.count("SELECT count(*) FROM evidence.evidence_requests WHERE id = %s AND state = 'open'", body["id"]), 1)

        two_assignees = self.client.post("/api/v1/evidence-requests", headers=USER, json={**{
            "instance_control_id": CONTROL, "title": "t", "acceptance_criteria": "c", "due_at": "2026-10-15T14:59:59Z",
            "classification": "internal"}, "requested_from_ids": ["010001000001", "010001000005"]})
        self.assertEqual(two_assignees.get_json()["code"], "SINGLE_ASSIGNEE_ONLY")

    def test_signed_out_caller_is_rejected(self) -> None:
        self.assertEqual(self.app.test_client().get("/api/v1/evidence").status_code, 401)

    # --- GET /evidence-requests, GET /evidence/summary ---

    def test_request_list_computes_state_from_latest_submission(self) -> None:
        rows = {row["id"]: row for row in self.client.get(f"/api/v1/evidence-requests?instance_control_id={CONTROL}&limit=100").get_json()["data"]}
        self.assertEqual(rows["130001000002"]["display_state"], "submitted")
        self.assertEqual([item["submission_no"] for item in rows["130001000002"]["submissions"]], [1, 2])
        self.assertEqual(rows["130001000003"]["display_state"], "rejected")
        self.assertTrue(rows["130001000003"]["submissions"][-1]["review_comment"])
        self.assertEqual((rows["130001000004"]["display_state"], rows["130001000004"]["status"]), ("completed", "accepted"))
        self.assertTrue(all(row["instance_control_id"] == CONTROL for row in rows.values()))

    def test_overdue_filter_and_summary_agree(self) -> None:
        overdue = self.client.get("/api/v1/evidence-requests?due_state=overdue&limit=100").get_json()["data"]
        self.assertIn("130001000007", [row["id"] for row in overdue])  # due 9/20, never submitted
        self.assertTrue(all(row["display_state"] in ("not_submitted", "rejected") for row in overdue))
        summary = self.client.get("/api/v1/evidence/summary").get_json()
        self.assertEqual(summary["overdue_requests"], len(overdue))
        waiting = [row for row in self.client.get("/api/v1/evidence-requests?limit=100").get_json()["data"]
                   if row["display_state"] in ("not_submitted", "rejected")]
        self.assertEqual(summary["due_requests"] + summary["overdue_requests"], len(waiting))
        usable = [row for row in self.client.get("/api/v1/evidence?limit=100").get_json()["data"] if row["usable_version"]]
        self.assertEqual(summary["approved_evidence"], len(usable))
        pending = self.client.get("/api/v1/evidence?review_status=pending_review&limit=100").get_json()["data"]
        self.assertEqual(summary["pending_review"], len([row for row in pending if row["source_type"] != "connector"]))
        self.assertEqual(self.client.get("/api/v1/evidence-requests?instance_control_id=099999999999").status_code, 404)

    def test_created_request_appears_in_list(self) -> None:
        created = self.client.post("/api/v1/evidence-requests", headers=USER, json={
            "instance_control_id": CONTROL, "title": "목록 반영 확인", "acceptance_criteria": "c",
            "requested_from_ids": ["010001000001"], "due_at": "2026-12-31T14:59:59Z", "classification": "internal",
        }).get_json()
        listed = self.client.get(f"/api/v1/evidence-requests?instance_control_id={CONTROL}&limit=100").get_json()["data"]
        row = next(row for row in listed if row["id"] == created["id"])
        self.assertEqual((row["display_state"], row["assignee"]["id"], row["due_state"]), ("not_submitted", "010001000001", "on_time"))

    def test_download_link_returns_the_stored_bytes_and_is_audited(self) -> None:
        pdf = unique_pdf()
        asset = self.upload(data=pdf, name="정책서 v1.pdf").get_json()
        version = self.client.get(f"/api/v1/evidence/{asset['id']}?include=versions").get_json()["versions"][0]
        before = self.count("SELECT count(*) FROM audit.audit_events WHERE event_type = 'evidence.version.downloaded' AND subject_id = %s", version["id"])
        response = self.client.get(f"/api/v1/evidence-versions/{version['id']}/download")
        self.assertEqual(response.status_code, 200, response.get_json())
        link = response.get_json()
        self.assertEqual(link["file_name"], "정책서 v1.pdf")
        import urllib.request
        with urllib.request.urlopen(link["url"]) as stored:  # the presigned URL needs no session
            self.assertEqual(stored.read(), pdf)
        after = self.count("SELECT count(*) FROM audit.audit_events WHERE event_type = 'evidence.version.downloaded' AND subject_id = %s", version["id"])
        self.assertEqual(after, before + 1)

    def test_download_rejections(self) -> None:
        self.assertEqual(self.client.get("/api/v1/evidence-versions/129999999999/download").status_code, 404)
        asset = self.upload().get_json()
        version_id = self.client.get(f"/api/v1/evidence/{asset['id']}?include=versions").get_json()["versions"][0]["id"]
        with self.db.transaction() as connection:
            connection.execute("UPDATE evidence.evidence_versions SET content_status = 'pending' WHERE id = %s", (version_id,))
        response = self.client.get(f"/api/v1/evidence-versions/{version_id}/download")
        self.assertEqual((response.status_code, response.get_json()["code"]), (409, "CONTENT_NOT_AVAILABLE"))

    def new_version(self, evidence_id: str, data: bytes | None = None, **fields):
        form = {"file": (io.BytesIO(unique_pdf() if data is None else data), "evidence-v2.pdf"), **fields}
        return self.client.post(f"/api/v1/evidence/{evidence_id}/versions", headers=USER, data=form, content_type="multipart/form-data")

    def test_new_version_waits_for_review_and_keeps_the_usable_version(self) -> None:
        asset = self.upload().get_json()
        response = self.new_version(asset["id"], expires_at="2027-03-31T14:59:59Z")
        self.assertEqual(response.status_code, 201, response.get_json())
        created = response.get_json()
        self.assertEqual((created["version_no"], created["review_status"], created["storage_state"]), (2, "pending_review", "stored"))
        detail = self.client.get(f"/api/v1/evidence/{asset['id']}?include=versions").get_json()
        self.assertEqual([version["version_no"] for version in detail["versions"]], [2, 1])
        self.assertEqual(detail["latest_version"]["id"], created["id"])
        self.assertIsNone(detail["usable_version"])  # neither version has been accepted yet

    def test_new_version_rejections(self) -> None:
        pdf = unique_pdf()
        asset = self.upload(data=pdf).get_json()
        self.assertEqual(self.new_version("119999999999").status_code, 404)
        self.assertEqual(self.new_version(asset["id"], data=pdf).get_json()["code"], "DUPLICATE_EVIDENCE_FILE")
        missing = self.client.post(f"/api/v1/evidence/{asset['id']}/versions", headers=USER, data={}, content_type="multipart/form-data")
        self.assertEqual(missing.get_json()["code"], "FILE_REQUIRED")
        with self.db.transaction() as connection:
            connection.execute("UPDATE evidence.evidence_assets SET source_type = 'connector' WHERE id = %s", (asset["id"],))
        self.assertEqual(self.new_version(asset["id"]).get_json()["code"], "AUTOMATIC_EVIDENCE")
        self.assertEqual(self.count("SELECT count(*) FROM evidence.evidence_versions WHERE evidence_asset_id = %s", asset["id"]), 1)

    def submit(self, request_id: str, data: bytes | None = None):
        form = {"file": (io.BytesIO(unique_pdf() if data is None else data), "제출.pdf")}
        return self.client.post(f"/api/v1/evidence-requests/{request_id}/submissions", headers=USER, data=form, content_type="multipart/form-data")

    def test_request_is_resubmitted_as_the_next_version_after_rejection(self) -> None:
        created = self.client.post("/api/v1/evidence-requests", headers=USER, json={
            "instance_control_id": CONTROL, "title": "재제출 흐름", "acceptance_criteria": "서명 포함",
            "requested_from_ids": [USER_ID], "due_at": "2026-12-31T14:59:59Z", "classification": "internal",
        }).get_json()
        first = self.submit(created["id"])
        self.assertEqual(first.status_code, 201, first.get_json())
        self.assertEqual((first.get_json()["display_state"], len(first.get_json()["submissions"])), ("submitted", 1))
        self.assertEqual(self.submit(created["id"]).get_json()["code"], "REQUEST_NOT_OPEN")  # waiting for review

        version_id = first.get_json()["submissions"][0]["evidence_version_id"]
        rejected = self.client.post(f"/api/v1/evidence-versions/{version_id}/reviews", headers={**USER, "Idempotency-Key": str(uuid.uuid4())},
                                    json={"decision": "rejected", "comment": "서명 누락"})
        self.assertEqual(rejected.status_code, 201, rejected.get_json())

        second = self.submit(created["id"])
        self.assertEqual(second.status_code, 201, second.get_json())
        body = second.get_json()
        self.assertEqual(body["display_state"], "submitted")
        self.assertEqual([(row["submission_no"], row["version_no"], row["review_status"]) for row in body["submissions"]],
                         [(1, 1, "rejected"), (2, 2, "pending_review")])
        self.assertEqual(body["submissions"][0]["review_comment"], "서명 누락")
        self.assertEqual(len({row["evidence_asset_id"] for row in body["submissions"]}), 1)  # same evidence, next version

    def test_request_submission_rejections(self) -> None:
        self.assertEqual(self.submit("139999999999").status_code, 404)
        other = self.client.post("/api/v1/evidence-requests", headers=USER, json={
            "instance_control_id": CONTROL, "title": "다른 담당자 요청", "acceptance_criteria": "서명 포함",
            "requested_from_ids": ["010001000001"], "due_at": "2026-12-31T14:59:59Z", "classification": "internal",
        }).get_json()
        self.assertEqual(self.submit(other["id"]).get_json()["code"], "ASSIGNEE_REQUIRED")

    def accepted_asset(self, **fields) -> dict:
        asset = self.upload(**fields).get_json()
        review = self.client.post(f"/api/v1/evidence-versions/{asset['latest_version_id']}/reviews",
                                  headers={**USER, "Idempotency-Key": str(uuid.uuid4())}, json={"decision": "accepted"})
        self.assertEqual(review.status_code, 201, review.get_json())
        return asset

    def test_request_is_answered_with_existing_checked_evidence(self) -> None:
        created = self.client.post("/api/v1/evidence-requests", headers=USER, json={
            "instance_control_id": CONTROL, "title": "기존 증적 제출", "acceptance_criteria": "확인 완료본",
            "requested_from_ids": [USER_ID], "due_at": "2026-12-31T14:59:59Z", "classification": "internal",
        }).get_json()
        path = f"/api/v1/evidence-requests/{created['id']}/submissions"
        unchecked = self.upload().get_json()
        self.assertEqual(self.client.post(path, headers=USER, json={"evidence_asset_id": unchecked["id"]}).get_json()["code"], "NO_USABLE_VERSION")
        self.assertEqual(self.client.post(path, headers=USER, json={}).get_json()["code"], "EVIDENCE_REQUIRED")
        asset = self.accepted_asset()
        versions = self.count("SELECT count(*) FROM evidence.evidence_versions")
        response = self.client.post(path, headers=USER, json={"evidence_asset_id": asset["id"]})
        self.assertEqual(response.status_code, 201, response.get_json())
        body = response.get_json()
        self.assertEqual((body["display_state"], body["submissions"][0]["evidence_asset_id"]), ("completed", asset["id"]))
        self.assertEqual(self.count("SELECT count(*) FROM evidence.evidence_versions"), versions)  # nothing uploaded again
        self.assertEqual(self.client.post(path, headers=USER, json={"evidence_asset_id": asset["id"]}).get_json()["code"], "REQUEST_NOT_OPEN")

    def test_audit_package_fixes_the_selection_and_exports_it(self) -> None:
        import zipfile
        pdf = unique_pdf()
        asset = self.accepted_asset(data=pdf, name="감사 증적.pdf")
        pending = self.upload().get_json()  # not checked yet: must be reported as missing, not included
        with self.db.transaction() as connection:
            instance_id = connection.execute("SELECT instance_id FROM grc.instance_controls WHERE id = %s", (CONTROL,)).fetchone()["instance_id"]
        now = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
        response = self.client.post("/api/v1/audit-packages", headers=USER, json={"instance_id": instance_id, "as_of_at": now})
        self.assertEqual(response.status_code, 201, response.get_json())
        package = response.get_json()
        rows = {row["evidence_asset_id"]: row for row in package["rows"] if row["instance_control_id"] == CONTROL}
        self.assertEqual((rows[asset["id"]]["result"], rows[asset["id"]]["version_no"]), ("included", 1))
        self.assertEqual((rows[pending["id"]]["result"], rows[pending["id"]]["missing_reason"]), ("missing", "no_accepted_version"))
        self.assertEqual(package["rows"][0]["result"], "missing")  # missing rows first
        self.assertEqual(self.client.get(f"/api/v1/audit-packages/{package['id']}").get_json()["rows"], package["rows"])

        stored: dict = {}

        def keep(key, path, sha256_hex, content_type):
            stored[key] = Path(path).read_bytes()

        with patch.object(self.storage, "put_file", side_effect=keep), patch.object(self.storage, "presigned_get", return_value="https://example.test/zip"):
            export = self.client.post(f"/api/v1/audit-packages/{package['id']}/exports", headers=USER)
        self.assertEqual(export.status_code, 202, export.get_json())
        archive = zipfile.ZipFile(io.BytesIO(next(iter(stored.values()))))
        names = archive.namelist()
        self.assertTrue({"manifest.csv", "missing.csv", "tests.csv", "bundle.json"} <= set(names))
        self.assertIn("test_status", package["rows"][0])
        listed = self.client.get(f"/api/v1/audit-packages?instance_id={instance_id}").get_json()["data"]
        self.assertEqual((listed[0]["id"], listed[0]["status"]), (package["id"], "sealed"))
        self.assertIn(pdf, [archive.read(name) for name in names if name.startswith("files/")])
        self.assertEqual(self.client.get(f"/api/v1/audit-packages/{package['id']}").get_json()["status"], "sealed")

        past = self.client.post("/api/v1/audit-packages", headers=USER, json={"instance_id": instance_id, "as_of_at": "2000-01-01T00:00:00Z"})
        self.assertEqual(past.get_json()["code"], "AS_OF_BEFORE_HISTORY")
        self.assertEqual(self.client.get("/api/v1/audit-packages/259999999999").status_code, 404)

    def test_link_only_evidence_keeps_the_url_and_stores_nothing(self) -> None:
        url = f"https://docs.example.test/{uuid.uuid4()}"
        form = {"instance_control_id": CONTROL, "classification": "internal", "title": "외부 문서 링크", "original_url": url}
        response = self.client.post("/api/v1/evidence-upload", headers=USER, data=form, content_type="multipart/form-data")
        self.assertEqual(response.status_code, 201, response.get_json())
        asset = response.get_json()
        self.assertEqual(asset["source_type"], "link")
        version = self.client.get(f"/api/v1/evidence/{asset['id']}?include=versions").get_json()["versions"][0]
        self.assertEqual((version["storage_state"], version["original_url"], version["digest"]), ("not_stored", url, None))
        download = self.client.get(f"/api/v1/evidence-versions/{version['id']}/download")
        self.assertEqual(download.get_json()["code"], "ORIGINAL_NOT_STORED")
        second = self.client.post(f"/api/v1/evidence/{asset['id']}/versions", headers=USER, data={"original_url": url + "/v2"},
                                  content_type="multipart/form-data")
        self.assertEqual((second.status_code, second.get_json()["version_no"]), (201, 2), second.get_json())
        for bad in ("http://docs.example.test/a", "javascript:alert(1)", "https://a b"):
            rejected = self.client.post("/api/v1/evidence-upload", headers=USER, data={**form, "original_url": bad}, content_type="multipart/form-data")
            self.assertEqual(rejected.get_json()["code"], "INVALID_URL", bad)

    def test_evidence_is_registered_without_a_control_when_a_reviewer_is_named(self) -> None:
        with self.db.transaction() as connection:
            instance_id = connection.execute("SELECT instance_id FROM grc.instance_controls WHERE id = %s", (CONTROL,)).fetchone()["instance_id"]
        form = {"file": (io.BytesIO(unique_pdf()), "정책서.pdf"), "classification": "internal", "owner_instance_id": instance_id}
        missing = self.client.post("/api/v1/evidence-upload", headers=USER, data=dict(form), content_type="multipart/form-data")
        self.assertEqual(missing.get_json()["code"], "REVIEWER_REQUIRED")
        form["file"] = (io.BytesIO(unique_pdf()), "정책서.pdf")
        response = self.client.post("/api/v1/evidence-upload", headers=USER, data={**form, "reviewer_id": USER_ID}, content_type="multipart/form-data")
        self.assertEqual(response.status_code, 201, response.get_json())
        asset = response.get_json()
        self.assertEqual((asset["active_usage_count"], asset["latest_version"]["reviewer"]["id"]), (0, USER_ID))

    def test_archive_hides_unused_evidence_and_keeps_its_history(self) -> None:
        asset = self.upload().get_json()
        path = f"/api/v1/evidence/{asset['id']}/archive"
        self.assertEqual(self.client.post(path, headers=USER).get_json()["code"], "EVIDENCE_IN_USE")
        link = self.client.get(f"/api/v1/instance-controls/{CONTROL}/evidence-links?limit=100").get_json()["data"]
        link_id = next(row["evidence_link"]["id"] for row in link if row["evidence_asset"]["id"] == asset["id"])
        self.assertEqual(self.client.post(f"/api/v1/evidence-links/{link_id}/unlink", headers=USER).status_code, 200)
        self.assertEqual(self.client.post(path, headers=USER).get_json(), {"id": asset["id"], "status": "archived"})
        self.assertEqual(self.client.post(path, headers=USER).get_json()["code"], "EVIDENCE_NOT_ACTIVE")
        listed = self.client.get(f"/api/v1/evidence?limit=100&q={asset['asset_key']}").get_json()["data"]
        self.assertNotIn(asset["id"], [row["id"] for row in listed])
        self.assertEqual(self.client.get(f"/api/v1/evidence/{asset['id']}?include=versions").get_json()["status"], "archived")

    def test_request_is_cancelled_only_while_it_waits_for_a_submission(self) -> None:
        def new_request() -> str:
            return self.client.post("/api/v1/evidence-requests", headers=USER, json={
                "instance_control_id": CONTROL, "title": "잘못 만든 요청", "acceptance_criteria": "없음",
                "requested_from_ids": [USER_ID], "due_at": "2026-12-31T14:59:59Z", "classification": "internal"}).get_json()["id"]
        request_id = new_request()
        path = f"/api/v1/evidence-requests/{request_id}/cancel"
        self.assertEqual(self.client.post(path, headers=USER).get_json(), {"id": request_id, "status": "cancelled"})
        self.assertEqual(self.client.post(path, headers=USER).get_json()["code"], "REQUEST_ALREADY_CANCELLED")
        listed = self.client.get(f"/api/v1/evidence-requests?instance_control_id={CONTROL}&limit=100").get_json()["data"]
        self.assertNotIn(request_id, [row["id"] for row in listed])
        waiting = new_request()
        self.assertEqual(self.submit(waiting).status_code, 201)
        self.assertEqual(self.client.post(f"/api/v1/evidence-requests/{waiting}/cancel", headers=USER).get_json()["code"], "REQUEST_NOT_OPEN")

    def test_reviewer_is_changed_until_the_version_is_reviewed(self) -> None:
        asset = self.upload().get_json()
        path = f"/api/v1/evidence-versions/{asset['latest_version_id']}/reviewer"
        self.assertEqual(self.client.post(path, headers=USER, json={"reviewer_id": "019999999999"}).get_json()["code"], "UNKNOWN_REVIEWER")
        changed = self.client.post(path, headers=USER, json={"reviewer_id": "010001000001"})
        self.assertEqual((changed.status_code, changed.get_json()["reviewer"]["id"]), (200, "010001000001"), changed.get_json())
        back = self.client.post(path, headers=USER, json={"reviewer_id": USER_ID})  # the submitter may still reassign
        self.assertEqual(back.status_code, 200, back.get_json())
        self.client.post(f"/api/v1/evidence-versions/{asset['latest_version_id']}/reviews",
                         headers={**USER, "Idempotency-Key": str(uuid.uuid4())}, json={"decision": "accepted"})
        self.assertEqual(self.client.post(path, headers=USER, json={"reviewer_id": "010001000001"}).get_json()["code"], "EVIDENCE_ALREADY_REVIEWED")

    def test_unimplemented_operations_stay_501(self) -> None:
        self.assertEqual(self.client.post("/api/v1/evidence/110001000001/collection-jobs", headers=USER).status_code, 501)


@unittest.skipUnless(LOCAL_STACK, "set GAPZERO_LOCAL_STACK=1 after docker compose up and BE/dev_setup.py")
class LocalDemoIdentityTest(unittest.TestCase):
    """BE/evidence_dev_run.py: the team's loopback-only LOCAL_DEMO skips SAML; the configured seed user acts."""

    def test_local_demo_uses_configured_user_for_writes(self) -> None:
        load_local_env()
        from app import create_app
        from domain_store import Store
        from local_catalog import LocalCatalog

        store = Store(":memory:")
        app = create_app(config={"DOMAIN_STORE": store, "LOCAL_DEMO": True, "FRAMEWORK_READER": LocalCatalog(store),
                                 "LOCAL_EVIDENCE_USER_ID": USER_ID, "TESTING": True})
        client = app.test_client()
        response = client.post("/api/v1/evidence-requests", environ_base={"REMOTE_ADDR": "127.0.0.1"}, json={
            "instance_control_id": CONTROL, "title": "로컬 데모", "acceptance_criteria": "c",
            "requested_from_ids": ["010001000001"], "due_at": "2026-12-31T14:59:59Z", "classification": "internal"})
        self.assertEqual(response.status_code, 201, response.get_json())
        remote = client.get("/api/v1/evidence", environ_base={"REMOTE_ADDR": "10.0.0.5"})
        self.assertEqual(remote.status_code, 403)  # LOCAL_DEMO stays loopback-only


if __name__ == "__main__":
    unittest.main()
