"""WS2: the deployed image's SBOM is uploaded to Dependency-Track by GapZer0.

The fixture SBOM was produced by the Chibbo scanner's pinned Trivy 0.75
(``trivy convert --format cyclonedx``) from ``trivy_image_next_16_0_0.json``.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.parser import BytesParser
from email.policy import HTTP
import io
import json
from pathlib import Path
import unittest
from urllib.error import HTTPError

from botocore.exceptions import ClientError

from gapzero.verification.connectors import dependency_track_bom, vulnerability_supplier


FIXTURES = Path(__file__).with_name("fixtures")
REPORT = json.loads((FIXTURES / "trivy_image_next_16_0_0.json").read_text(encoding="utf-8"))
SBOM_BYTES = (FIXTURES / "trivy_image_next_16_0_0.cdx.json").read_bytes()
SBOM = json.loads(SBOM_BYTES)
MODIFIED = datetime(2026, 10, 7, 18, 31, tzinfo=timezone.utc)
NOW = MODIFIED + timedelta(minutes=10)
SETTINGS = {
    "EVIDENCE_BUCKET": "evidence",
    "DEPENDENCY_TRACK_URL": "https://dt.example",
    "DEPENDENCY_TRACK_PROJECT_UUID": "project-uuid",
    "DEPENDENCY_TRACK_API_KEY": "read-key",
}


class _S3:
    def __init__(self, sbom: bytes = SBOM_BYTES, report=REPORT, state=None):
        self.objects = {
            dependency_track_bom.DEFAULT_SBOM_KEY: sbom,
            "exports/trivy/chibbo/latest.json": json.dumps(report).encode(),
        }
        if state is not None:
            self.objects[dependency_track_bom.STATE_KEY] = json.dumps(state).encode()
        self.reads: list[dict] = []
        self.writes: list[dict] = []

    def head_object(self, **request):
        if request["Key"] not in self.objects:
            raise ClientError({"Error": {"Code": "404", "Message": "Not Found"}}, "HeadObject")
        return {"LastModified": MODIFIED, "ContentLength": len(self.objects[request["Key"]]), "VersionId": "sbom-v1"}

    def get_object(self, **request):
        if request["Key"] not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey", "Message": "missing"}}, "GetObject")
        self.reads.append(request)
        return {"Body": io.BytesIO(self.objects[request["Key"]]), "VersionId": "v"}

    def put_object(self, **request):
        self.writes.append(request)
        self.objects[request["Key"]] = request["Body"]


class _Response(io.BytesIO):
    def __init__(self, payload, url):
        super().__init__(json.dumps(payload).encode())
        self.url = url

    def geturl(self):
        return self.url


class _DependencyTrack:
    def __init__(self, *, imported: datetime | None = None, upload_status: int | None = None, read_status: int | None = None):
        self.imported = imported
        self.upload_status = upload_status
        self.read_status = read_status
        self.uploads: list[dict] = []
        self.keys: list[tuple[str, str]] = []

    def __call__(self, request, timeout=None):
        self.keys.append((request.get_method(), request.get_header("X-api-key")))
        if request.get_method() == "GET":
            assert request.full_url == "https://dt.example/api/v1/project/project-uuid", request.full_url
            if self.read_status:
                raise HTTPError(request.full_url, self.read_status, "denied", {}, io.BytesIO(b'{"title":"Forbidden"}'))
            stamp = int(self.imported.timestamp() * 1000) if self.imported else None
            return _Response({"uuid": "project-uuid", "lastBomImport": stamp}, request.full_url)
        assert request.get_method() == "POST" and request.full_url == "https://dt.example/api/v1/bom", request.full_url
        message = BytesParser(policy=HTTP).parsebytes(
            b"Content-Type: " + request.get_header("Content-type").encode() + b"\r\n\r\n" + request.data
        )
        fields = {part.get_param("name", header="content-disposition"): part.get_payload(decode=True) for part in message.iter_parts()}
        self.uploads.append(fields)
        if self.upload_status:
            raise HTTPError(request.full_url, self.upload_status, "rejected", {},
                            io.BytesIO(b'{"title":"Bad Request","detail":"The uploaded BOM is invalid"}'))
        return _Response({"token": "upload-token"}, request.full_url)


class DependencyTrackBomSyncTest(unittest.TestCase):
    def sync(self, dt, s3=None, settings=SETTINGS, now=NOW):
        return dependency_track_bom.sync(settings, s3_client=s3 if s3 is not None else _S3(), transport=dt, now=now)

    def test_a_new_sbom_replaces_the_partial_project_inventory(self):
        dt, s3 = _DependencyTrack(imported=datetime(2026, 10, 1, tzinfo=timezone.utc)), _S3()
        result = self.sync(dt, s3)

        self.assertEqual(result["status"], "uploaded", result)
        self.assertEqual(result["components"], len(SBOM["components"]))
        self.assertEqual(result["token"], "upload-token")
        self.assertEqual(result["sbom"], f"s3://evidence/{dependency_track_bom.DEFAULT_SBOM_KEY}?versionId=sbom-v1")
        # Multipart: the project and the SBOM exactly as the scanner stored it.
        self.assertEqual(dt.uploads, [{"project": b"project-uuid", "bom": SBOM_BYTES}])
        self.assertIn({"Bucket": "evidence", "Key": dependency_track_bom.DEFAULT_SBOM_KEY, "VersionId": "sbom-v1"}, s3.reads)
        state = json.loads(s3.writes[0]["Body"])
        self.assertEqual((s3.writes[0]["Key"], state["version_id"], state["token"]), (dependency_track_bom.STATE_KEY, "sbom-v1", "upload-token"))

    def test_the_read_key_reads_and_the_upload_key_uploads(self):
        dt = _DependencyTrack()
        self.sync(dt, settings={**SETTINGS, "DEPENDENCY_TRACK_BOM_UPLOAD_API_KEY": "upload-key"})
        self.assertEqual(dt.keys, [("GET", "read-key"), ("POST", "upload-key")])

        dt = _DependencyTrack()
        self.sync(dt)
        self.assertEqual(dt.keys, [("GET", "read-key"), ("POST", "read-key")])

    def test_an_already_imported_sbom_is_not_read_or_uploaded_again(self):
        dt, s3 = _DependencyTrack(imported=MODIFIED), _S3()
        result = self.sync(dt, s3)

        self.assertEqual(result["status"], "current")
        self.assertEqual((dt.uploads, s3.reads, s3.writes), ([], [], []))

    def test_a_project_never_imported_is_uploaded(self):
        self.assertEqual(self.sync(_DependencyTrack(imported=None))["status"], "uploaded")

    def test_an_upload_dependency_track_did_not_import_is_not_repeated(self):
        dt, s3 = _DependencyTrack(), _S3()
        self.assertEqual(self.sync(dt, s3)["status"], "uploaded")

        # Still within the import grace: waiting, not uploading again.
        self.assertEqual(self.sync(dt, s3, now=NOW + timedelta(minutes=15))["status"], "processing")
        # Past it: reported, still not uploaded again.
        result = self.sync(dt, s3, now=NOW + dependency_track_bom.IMPORT_GRACE + timedelta(minutes=1))
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("가져오지 않았습니다", result["error"])
        self.assertEqual(len(dt.uploads), 1)

        # The next scan's SBOM is a new object version and is uploaded.
        class NextScan(_S3):
            def head_object(self, **request):
                return {**super().head_object(**request), "VersionId": "sbom-v2"}

        next_scan = NextScan(state=json.loads(s3.objects[dependency_track_bom.STATE_KEY]))
        self.assertEqual(self.sync(dt, next_scan, now=NOW + timedelta(days=1))["status"], "uploaded")

    def test_an_sbom_of_another_image_is_not_uploaded(self):
        other = {**SBOM, "metadata": {**SBOM["metadata"], "component": {**SBOM["metadata"]["component"], "name": "other@sha256:" + "b" * 64}}}
        dt = _DependencyTrack()
        result = self.sync(dt, _S3(sbom=json.dumps(other).encode()))

        self.assertEqual(result["status"], "unavailable")
        self.assertIn("digest", result["error"])
        self.assertEqual(dt.uploads, [])

    def test_a_document_that_is_not_a_cyclonedx_inventory_is_not_uploaded(self):
        for document in ({**SBOM, "bomFormat": "SPDX"}, {**SBOM, "components": []}, ["not", "a", "bom"]):
            dt = _DependencyTrack()
            with self.subTest(document=str(document)[:30]):
                self.assertEqual(self.sync(dt, _S3(sbom=json.dumps(document).encode()))["status"], "unavailable")
                self.assertEqual(dt.uploads, [])

    def test_rejections_say_why(self):
        result = self.sync(_DependencyTrack(upload_status=400))
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("HTTP 400", result["error"])
        self.assertIn("The uploaded BOM is invalid", result["error"])

        result = self.sync(_DependencyTrack(upload_status=403))
        self.assertIn("BOM_UPLOAD", result["error"])
        result = self.sync(_DependencyTrack(read_status=403))
        self.assertIn("VIEW_PORTFOLIO", result["error"])

    def test_oversized_sboms_are_not_read(self):
        class Huge(_S3):
            def head_object(self, **request):
                return {**super().head_object(**request), "ContentLength": dependency_track_bom.SBOM_MAX_BYTES + 1}

        s3 = Huge()
        result = self.sync(_DependencyTrack(), s3)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(s3.reads, [])

    def test_missing_project_settings_are_not_an_error(self):
        for missing in ("DEPENDENCY_TRACK_URL", "DEPENDENCY_TRACK_PROJECT_UUID", "DEPENDENCY_TRACK_API_KEY"):
            with self.subTest(missing=missing):
                settings = {key: value for key, value in SETTINGS.items() if key != missing}
                self.assertEqual(self.sync(_DependencyTrack(), settings=settings)["status"], "not_configured")

    def test_a_missing_sbom_object_is_reported(self):
        s3 = _S3()
        del s3.objects[dependency_track_bom.DEFAULT_SBOM_KEY]
        result = self.sync(_DependencyTrack(), s3)
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("SBOM", result["error"])

    def test_an_explicit_sbom_location(self):
        s3 = _S3()
        s3.objects["custom/sbom.cdx.json"] = SBOM_BYTES
        result = self.sync(_DependencyTrack(), s3, settings={**SETTINGS, "DEPENDENCY_TRACK_SBOM_S3_URI": "s3://evidence/custom/sbom.cdx.json"})
        self.assertEqual(result["sbom"], "s3://evidence/custom/sbom.cdx.json?versionId=sbom-v1")
        bad = self.sync(_DependencyTrack(), s3, settings={**SETTINGS, "DEPENDENCY_TRACK_SBOM_S3_URI": "https://evil/x"})
        self.assertEqual(bad["status"], "unavailable")

    def test_unexpected_errors_never_echo_their_message(self):
        class Leaky:
            def __call__(self, request, timeout=None):
                raise ValueError("Invalid header value b'odt_SECRETKEY\\nX'")

        result = self.sync(Leaky())
        self.assertEqual(result["status"], "unavailable")
        self.assertNotIn("SECRET", result["error"])
        self.assertIn("ValueError", result["error"])

    def test_coverage_matches_npm_names_case_insensitively(self):
        # Trivy's SBOM takes an npm name from its lowercase purl.
        deployed = frozenset({("JSONStream", "1.3.5")})
        fresh = int(NOW.timestamp() * 1000)

        def get(url, headers, **_):
            if "/api/v1/component/project/" in url:
                return [{"name": "jsonstream", "version": "1.3.5"}] if "pageNumber=1" in url else []
            return {"lastBomImport": fresh - 1000, "lastVulnerabilityAnalysis": fresh}

        from unittest.mock import patch
        with patch.object(vulnerability_supplier, "_dependency_track_get_json", side_effect=get), \
                patch.object(vulnerability_supplier, "_optional_configured", return_value=""):
            gap, note = vulnerability_supplier._dependency_track_coverage_gap(
                "https://dt.example", "key", "project", transport=None,
                expected_inventory=lambda: (deployed, deployed), now=NOW,
            )
        self.assertIsNone(gap, gap)
        self.assertIn("1개 중 1개", note)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
