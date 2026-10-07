"""WS2: the deployed image's SBOM is uploaded to Dependency-Track by GapZer0.

The fixture SBOM was produced by the Chibbo scanner's pinned Trivy 0.75
(``trivy convert --format cyclonedx``) from ``trivy_image_next_16_0_0.json``.
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from gapzero.verification.connectors import dependency_track_bom, vulnerability_supplier


FIXTURES = Path(__file__).with_name("fixtures")
REPORT = json.loads((FIXTURES / "trivy_image_next_16_0_0.json").read_text(encoding="utf-8"))
SBOM = json.loads((FIXTURES / "trivy_image_next_16_0_0.cdx.json").read_text(encoding="utf-8"))
MODIFIED = datetime(2026, 10, 7, 18, 31, tzinfo=timezone.utc)
SETTINGS = {
    "DEPENDENCY_TRACK_URL": "https://dt.example",
    "DEPENDENCY_TRACK_PROJECT_UUID": "project-uuid",
    "DEPENDENCY_TRACK_API_KEY": "read-key",
}


class _S3:
    def __init__(self, sbom=SBOM, report=REPORT):
        self.objects = {
            dependency_track_bom.DEFAULT_SBOM_KEY: json.dumps(sbom).encode(),
            "exports/trivy/chibbo/latest.json": json.dumps(report).encode(),
        }
        self.reads: list[dict] = []

    def head_object(self, **request):
        return {"LastModified": MODIFIED, "ContentLength": len(self.objects[request["Key"]]), "VersionId": "sbom-v1"}

    def get_object(self, **request):
        self.reads.append(request)
        return {"Body": io.BytesIO(self.objects[request["Key"]]), "VersionId": "v"}


class _Response(io.BytesIO):
    def __init__(self, payload, url):
        super().__init__(json.dumps(payload).encode())
        self.url = url

    def geturl(self):
        return self.url


class _DependencyTrack:
    def __init__(self, *, imported: datetime | None = None, statuses=()):
        self.imported = imported
        self.statuses = list(statuses)
        self.uploads: list[dict] = []
        self.keys: list[str] = []

    def __call__(self, request, timeout=None):
        if request.get_method() == "GET":
            assert "/api/v1/project/project-uuid" in request.full_url, request.full_url
            stamp = int(self.imported.timestamp() * 1000) if self.imported else None
            return _Response({"uuid": "project-uuid", "lastBomImport": stamp}, request.full_url)
        assert request.get_method() == "PUT" and request.full_url == "https://dt.example/api/v1/bom"
        body = json.loads(request.data)
        self.uploads.append({**body, "bom": json.loads(base64.b64decode(body["bom"]))})
        self.keys.append(request.get_header("X-api-key"))
        if self.statuses:
            raise HTTPError(request.full_url, self.statuses.pop(0), "rejected", {}, None)
        return _Response({"token": "upload-token"}, request.full_url)


class DependencyTrackBomSyncTest(unittest.TestCase):
    def sync(self, dt, s3=None, settings=SETTINGS):
        with patch.object(vulnerability_supplier, "_optional_configured", side_effect=lambda name: settings.get(name, "")):
            return dependency_track_bom.sync({"EVIDENCE_BUCKET": "evidence"}, s3_client=s3 or _S3(), transport=dt)

    def test_a_new_sbom_replaces_the_partial_project_inventory(self):
        dt, s3 = _DependencyTrack(imported=datetime(2026, 10, 1, tzinfo=timezone.utc)), _S3()
        result = self.sync(dt, s3)

        self.assertEqual(result["status"], "uploaded", result)
        self.assertEqual(result["components"], len(SBOM["components"]))
        self.assertEqual(result["token"], "upload-token")
        self.assertEqual(result["sbom"], f"s3://evidence/{dependency_track_bom.DEFAULT_SBOM_KEY}?versionId=sbom-v1")
        upload = dt.uploads[0]
        self.assertEqual(upload["project"], "project-uuid")
        self.assertIn("pkg:npm/next@16.0.0", {component.get("purl") for component in upload["bom"]["components"]})
        self.assertIn({"Bucket": "evidence", "Key": dependency_track_bom.DEFAULT_SBOM_KEY, "VersionId": "sbom-v1"}, s3.reads)

    def test_an_already_imported_sbom_is_not_read_or_uploaded_again(self):
        dt, s3 = _DependencyTrack(imported=MODIFIED), _S3()
        result = self.sync(dt, s3)

        self.assertEqual(result["status"], "current")
        self.assertEqual((dt.uploads, s3.reads), ([], []))

    def test_a_project_never_imported_is_uploaded(self):
        self.assertEqual(self.sync(_DependencyTrack(imported=None))["status"], "uploaded")

    def test_an_sbom_of_another_image_is_not_uploaded(self):
        other = {**SBOM, "metadata": {**SBOM["metadata"], "component": {**SBOM["metadata"]["component"], "name": "other@sha256:" + "b" * 64}}}
        dt = _DependencyTrack()
        result = self.sync(dt, _S3(sbom=other))

        self.assertEqual(result["status"], "unavailable")
        self.assertIn("digest", result["error"])
        self.assertEqual(dt.uploads, [])

    def test_a_document_that_is_not_a_cyclonedx_inventory_is_not_uploaded(self):
        for document in ({**SBOM, "bomFormat": "SPDX"}, {**SBOM, "components": []}):
            dt = _DependencyTrack()
            with self.subTest(document=str(document)[:30]):
                self.assertEqual(self.sync(dt, _S3(sbom=document))["status"], "unavailable")
                self.assertEqual(dt.uploads, [])

    def test_a_key_without_bom_upload_permission_is_reported(self):
        result = self.sync(_DependencyTrack(statuses=[403]))
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("BOM_UPLOAD", result["error"])

    def test_the_dedicated_upload_key_is_preferred(self):
        dt = _DependencyTrack()
        self.sync(dt, settings={**SETTINGS, "DEPENDENCY_TRACK_BOM_UPLOAD_API_KEY": "upload-key"})
        self.assertEqual(dt.keys, ["upload-key"])

    def test_a_rejected_newer_spec_is_retried_once_as_1_6(self):
        self.assertEqual(SBOM["specVersion"], "1.7")
        dt = _DependencyTrack(statuses=[400])
        result = self.sync(dt)

        self.assertEqual((result["status"], result["spec_version"]), ("uploaded", "1.6"))
        self.assertEqual([upload["bom"]["specVersion"] for upload in dt.uploads], ["1.7", "1.6"])
        self.assertEqual(dt.uploads[1]["bom"]["$schema"], "http://cyclonedx.org/schema/bom-1.6.schema.json")

        dt = _DependencyTrack(statuses=[400, 400])
        self.assertEqual(self.sync(dt)["status"], "unavailable")
        dt = _DependencyTrack(statuses=[400])
        self.assertEqual(self.sync(dt, _S3(sbom={**SBOM, "specVersion": "1.6"}))["status"], "unavailable")
        self.assertEqual(len(dt.uploads), 1)

    def test_missing_project_settings_are_not_an_error(self):
        for missing in ("DEPENDENCY_TRACK_URL", "DEPENDENCY_TRACK_PROJECT_UUID", "DEPENDENCY_TRACK_API_KEY"):
            with self.subTest(missing=missing):
                settings = {key: value for key, value in SETTINGS.items() if key != missing}
                self.assertEqual(self.sync(_DependencyTrack(), settings=settings)["status"], "not_configured")

    def test_a_missing_sbom_object_is_reported(self):
        class Missing(_S3):
            def head_object(self, **_request):
                from botocore.exceptions import ClientError
                raise ClientError({"Error": {"Code": "404", "Message": "Not Found"}}, "HeadObject")

        result = self.sync(_DependencyTrack(), Missing())
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("SBOM", result["error"])


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
