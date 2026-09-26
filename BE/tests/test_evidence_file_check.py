import io
import os
import unittest
import zipfile
from unittest.mock import patch

from gapzero.errors import ApiProblem
from gapzero.evidence import file_check


def receive(data: bytes, name: str) -> file_check.CheckedFile:
    return file_check.receive(io.BytesIO(data), name)


class FileCheckTest(unittest.TestCase):
    def test_valid_pdf_is_hashed_and_kept_on_disk_until_discarded(self) -> None:
        checked = receive(b"%PDF-1.7\nhello", "report.pdf")
        try:
            self.assertEqual(checked.media_type, "application/pdf")
            self.assertEqual(checked.size_bytes, 14)
            self.assertTrue(checked.digest.startswith("sha256:"))
            self.assertTrue(checked.path.exists())
        finally:
            checked.discard()
        self.assertFalse(checked.path.exists())

    def test_disguised_executable_is_rejected(self) -> None:
        with self.assertRaises(ApiProblem) as raised:
            receive(b"MZ\x90\x00 not a pdf", "invoice.pdf")
        self.assertEqual((raised.exception.status, raised.exception.code), (422, "CONTENT_MISMATCH"))

    def test_unknown_extension_is_rejected(self) -> None:
        with self.assertRaises(ApiProblem) as raised:
            receive(b"echo hi", "run.sh")
        self.assertEqual(raised.exception.code, "UNSUPPORTED_FILE_TYPE")

    def test_empty_file_is_rejected(self) -> None:
        with self.assertRaises(ApiProblem) as raised:
            receive(b"", "empty.csv")
        self.assertEqual(raised.exception.code, "EMPTY_FILE")

    def test_oversized_file_is_rejected_while_streaming(self) -> None:
        with patch.dict(os.environ, {"MAX_UPLOAD_MB": "1"}):
            with self.assertRaises(ApiProblem) as raised:
                receive(b"%PDF-" + b"0" * (1024 * 1024), "big.pdf")
        self.assertEqual((raised.exception.status, raised.exception.code), (413, "FILE_TOO_LARGE"))

    def test_binary_content_in_text_format_is_rejected(self) -> None:
        with self.assertRaises(ApiProblem) as raised:
            receive(b"name,value\n\x00\x01", "list.csv")
        self.assertEqual(raised.exception.code, "CONTENT_MISMATCH")

    def test_zip_bomb_ratio_is_rejected(self) -> None:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("zeros.bin", b"\0" * (5 * 1024 * 1024))
        with self.assertRaises(ApiProblem) as raised:
            receive(buffer.getvalue(), "evidence.zip")
        self.assertEqual(raised.exception.code, "ARCHIVE_TOO_LARGE")

    def test_xlsx_with_valid_archive_is_accepted(self) -> None:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr("xl/workbook.xml", "<workbook/>")
        receive(buffer.getvalue(), "assets.xlsx").discard()


if __name__ == "__main__":
    unittest.main()
