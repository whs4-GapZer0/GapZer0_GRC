"""Checks an uploaded evidence file before it is stored.

The upload is streamed to a temporary file (never held in memory) while its size and
SHA-256 are computed. The content must match its extension (magic bytes), and
ZIP-based files are bounded so a small archive cannot expand without limit.
Virus scanning is deliberately not performed (team decision; see the API spec).
"""

from __future__ import annotations

import hashlib
import os
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from gapzero.errors import ApiProblem

CHUNK_BYTES = 1024 * 1024
ZIP_MAX_ENTRIES = 2_000
ZIP_MAX_UNCOMPRESSED_BYTES = 500 * 1024 * 1024
ZIP_MAX_RATIO = 100

OLE2 = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
ZIP = b"PK\x03\x04"

# extension -> (media type, magic prefixes or None for UTF-8 text)
ALLOWED: dict[str, tuple[str, tuple[bytes, ...] | None]] = {
    "pdf": ("application/pdf", (b"%PDF-",)),
    "png": ("image/png", (b"\x89PNG\r\n\x1a\n",)),
    "jpg": ("image/jpeg", (b"\xff\xd8\xff",)),
    "jpeg": ("image/jpeg", (b"\xff\xd8\xff",)),
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", (ZIP,)),
    "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", (ZIP,)),
    "pptx": ("application/vnd.openxmlformats-officedocument.presentationml.presentation", (ZIP,)),
    "zip": ("application/zip", (ZIP,)),
    "xls": ("application/vnd.ms-excel", (OLE2,)),
    "doc": ("application/msword", (OLE2,)),
    "csv": ("text/csv", None),
    "txt": ("text/plain", None),
    "json": ("application/json", None),
}


def max_upload_bytes() -> int:
    return int(os.environ.get("MAX_UPLOAD_MB", "50")) * 1024 * 1024


@dataclass
class CheckedFile:
    path: Path
    original_filename: str
    extension: str
    media_type: str
    size_bytes: int
    sha256_hex: str

    @property
    def digest(self) -> str:
        return f"sha256:{self.sha256_hex}"

    def discard(self) -> None:
        self.path.unlink(missing_ok=True)


def receive(stream: BinaryIO, original_filename: str) -> CheckedFile:
    """Stream to a temp file, then validate. The caller must call `discard()` when done."""

    name = Path(original_filename or "").name
    extension = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if extension not in ALLOWED:
        raise ApiProblem(422, "UNSUPPORTED_FILE_TYPE", f"허용하지 않는 파일 형식입니다 (.{extension or '없음'}). 허용: {', '.join(sorted(ALLOWED))}")

    limit = max_upload_bytes()
    digest = hashlib.sha256()
    size = 0
    handle = tempfile.NamedTemporaryFile(prefix="evidence-", suffix=f".{extension}", delete=False)
    path = Path(handle.name)
    try:
        with handle:
            while chunk := stream.read(CHUNK_BYTES):
                size += len(chunk)
                if size > limit:
                    raise ApiProblem(413, "FILE_TOO_LARGE", f"파일은 {limit // (1024 * 1024)}MB 이하만 업로드할 수 있습니다.")
                digest.update(chunk)
                handle.write(chunk)
        if size == 0:
            raise ApiProblem(422, "EMPTY_FILE", "빈 파일은 업로드할 수 없습니다.")

        media_type, magic = ALLOWED[extension]
        _check_content(path, extension, magic)
        return CheckedFile(path, name, extension, media_type, size, digest.hexdigest())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def _check_content(path: Path, extension: str, magic: tuple[bytes, ...] | None) -> None:
    with path.open("rb") as file:
        head = file.read(8192)

    if magic is None:
        if b"\x00" in head:
            raise ApiProblem(422, "CONTENT_MISMATCH", f".{extension} 파일인데 텍스트가 아닌 내용이 들어 있습니다.")
        try:
            head.decode("utf-8")
        except UnicodeDecodeError as error:
            # A multibyte character may be cut at the 8 KiB boundary; only fail on real errors.
            if error.start < len(head) - 4:
                raise ApiProblem(422, "CONTENT_MISMATCH", f".{extension} 파일은 UTF-8 텍스트여야 합니다.") from error
        return

    if not any(head.startswith(prefix) for prefix in magic):
        raise ApiProblem(422, "CONTENT_MISMATCH", f"파일 내용이 .{extension} 형식이 아닙니다 (확장자 위장 의심).")
    if magic == (ZIP,):
        _check_zip(path)


def _check_zip(path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
    except zipfile.BadZipFile as error:
        raise ApiProblem(422, "CONTENT_MISMATCH", "손상되었거나 올바르지 않은 압축 형식입니다.") from error

    compressed = max(sum(entry.compress_size for entry in entries), 1)
    uncompressed = sum(entry.file_size for entry in entries)
    if len(entries) > ZIP_MAX_ENTRIES or uncompressed > ZIP_MAX_UNCOMPRESSED_BYTES or uncompressed / compressed > ZIP_MAX_RATIO:
        raise ApiProblem(422, "ARCHIVE_TOO_LARGE", "압축을 풀면 너무 커지거나 항목이 너무 많은 파일입니다.")
    if any(entry.filename.startswith("/") or ".." in Path(entry.filename).parts for entry in entries):
        raise ApiProblem(422, "UNSAFE_ARCHIVE", "압축 파일에 허용되지 않는 경로가 있습니다.")
