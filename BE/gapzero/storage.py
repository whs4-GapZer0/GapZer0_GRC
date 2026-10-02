"""Private evidence object storage (S3 in AWS, MinIO locally via S3_ENDPOINT_URL).

Only object keys are stored in PostgreSQL; bytes never touch the database and
browsers never receive a permanent object URL.
"""

from __future__ import annotations

import base64
import os
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote

import boto3
from botocore.config import Config

PRESIGNED_URL_SECONDS = 300


@lru_cache(maxsize=1)
def _client() -> Any:
    return boto3.client(
        "s3",
        region_name=os.environ.get("AWS_REGION", "ap-northeast-2"),
        endpoint_url=os.environ.get("S3_ENDPOINT_URL") or None,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"} if os.environ.get("S3_ENDPOINT_URL") else {}),
    )


def bucket() -> str:
    name = os.environ.get("EVIDENCE_BUCKET")
    if not name:
        raise RuntimeError("Missing required environment variable: EVIDENCE_BUCKET")
    return name


def put_file(key: str, path: Path, sha256_hex: str, content_type: str) -> str | None:
    """Upload a checked file with a server-verified SHA-256. Returns the S3 version id, if versioning is on."""

    extra: dict[str, str] = {}
    if not os.environ.get("S3_ENDPOINT_URL"):
        # AWS: request SSE-S3 explicitly (the bucket default also enforces it). MinIO rejects it without KMS.
        extra["ServerSideEncryption"] = "AES256"
    with path.open("rb") as body:
        response = _client().put_object(
            Bucket=bucket(),
            Key=key,
            Body=body,
            ContentType=content_type,
            ChecksumSHA256=base64.b64encode(bytes.fromhex(sha256_hex)).decode(),
            **extra,
        )
    return response.get("VersionId")


def put_bytes(key: str, body: bytes, sha256_hex: str, content_type: str) -> str | None:
    """Store generated evidence without writing its bytes to the database or disk."""

    extra: dict[str, str] = {}
    if not os.environ.get("S3_ENDPOINT_URL"):
        extra["ServerSideEncryption"] = "AES256"
    response = _client().put_object(
        Bucket=bucket(),
        Key=key,
        Body=body,
        ContentType=content_type,
        ChecksumSHA256=base64.b64encode(bytes.fromhex(sha256_hex)).decode(),
        **extra,
    )
    return response.get("VersionId")


def get_bytes(key: str, *, version_id: str | None = None, maximum_bytes: int = 1_000_000) -> bytes:
    """Read one bounded, immutable evidence object for a server-side consumer.

    Browsers still receive only presigned download URLs.  This is deliberately
    for trusted application code that needs to render the latest saved
    verification snapshot without calling an external security provider again.
    """

    if maximum_bytes < 1:
        raise ValueError("maximum_bytes must be positive")
    parameters: dict[str, str] = {"Bucket": bucket(), "Key": key}
    if version_id:
        parameters["VersionId"] = version_id
    response = _client().get_object(**parameters)
    body = response["Body"].read(maximum_bytes + 1)
    if len(body) > maximum_bytes:
        raise ValueError("stored object exceeds the permitted size")
    return body


def delete(key: str) -> None:
    _client().delete_object(Bucket=bucket(), Key=key)


def presigned_get(key: str, file_name: str) -> str:
    return _client().generate_presigned_url(
        "get_object",
        Params={
            "Bucket": bucket(),
            "Key": key,
            "ResponseContentDisposition": f"attachment; filename*=UTF-8''{_quote(file_name)}",
        },
        ExpiresIn=PRESIGNED_URL_SECONDS,
    )


def _quote(value: str) -> str:
    return quote(value, safe="")
