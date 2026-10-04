"""Read evidence workbooks that a source system exported to the evidence bucket.

Chibbo's daily TVM exporter writes ``chibbo-tvm-<UTC>.xlsx`` under
``exports/tvm/chibbo/`` with its own GitHub OIDC role; GRC only lists and reads
that prefix.  A ``files`` target with ``s3_prefix`` resolves to the newest
fresh workbook there.  Everything after the read is the configured-document
path the Drive files already use: ``sheet_documents`` copies the bytes into an
Evidence Version and the TVM judgment reads that pinned copy, so the bucket's
one-day expiry of ``exports/`` never removes a judgment's basis.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from gapzero.verification.connectors import google_sheets as sheets

DEFAULT_MAX_AGE = timedelta(hours=48)
MAX_LIST_PAGES = 5
MAX_OBJECTS = 1_000
AWS_CONFIG = Config(
    retries={"total_max_attempts": 2, "mode": "standard"},
    connect_timeout=5,
    read_timeout=15,
    user_agent_appid="gapzero-grc-connectors",
)


def _max_age(settings: Mapping[str, str]) -> timedelta:
    value = (settings.get("S3_EXPORT_MAX_AGE_HOURS", "") or "").strip()
    if not value:
        return DEFAULT_MAX_AGE
    try:
        hours = int(value)
    except ValueError as error:
        raise sheets.SheetsError("S3_EXPORT_MAX_AGE_HOURS는 1~168 범위의 정수여야 합니다.") from error
    if not 1 <= hours <= 168:
        raise sheets.SheetsError("S3_EXPORT_MAX_AGE_HOURS는 1~168 범위의 정수여야 합니다.")
    return timedelta(hours=hours)


class S3ExportSource(sheets.Source):
    """The newest fresh export directly under a target's ``s3_prefix``."""

    def __init__(self, targets: sheets.Targets, settings: Mapping[str, str], *,
                 client: Any | None = None, now: datetime | None = None):
        self.targets, self.settings = targets, settings
        self._client, self._now = client, now

    def _bucket(self) -> str:
        bucket = (self.settings.get("EVIDENCE_BUCKET", "") or "").strip()
        if not bucket:
            raise sheets.SheetsError("S3 내보내기 버킷 설정(EVIDENCE_BUCKET)이 없습니다.")
        return bucket

    def _s3(self) -> Any:
        if self._client is None:
            self._client = boto3.client(
                "s3",
                region_name=self.settings.get("AWS_REGION") or None,
                endpoint_url=self.settings.get("S3_ENDPOINT_URL") or None,
                config=AWS_CONFIG,
            )
        return self._client

    def _target(self, file: str) -> sheets.FileTarget:
        target = self.targets.file(file)
        if not target.s3_prefix:
            raise sheets.SheetsError(f"'{target.key}'은(는) S3 내보내기 파일로 설정되지 않았습니다.")
        return target

    def _latest(self, target: sheets.FileTarget) -> Mapping[str, Any]:
        bucket, prefix = self._bucket(), target.s3_prefix
        extension = "." + target.local_file.rsplit(".", 1)[-1].lower() if "." in target.local_file else ""

        def load() -> Mapping[str, Any]:
            client, continuation = self._s3(), None
            candidates: list[Mapping[str, Any]] = []
            try:
                for _page in range(MAX_LIST_PAGES):
                    request: dict[str, Any] = {"Bucket": bucket, "Prefix": prefix, "MaxKeys": MAX_OBJECTS}
                    if continuation:
                        request["ContinuationToken"] = continuation
                    response = client.list_objects_v2(**request)
                    contents = response.get("Contents", [])
                    if not isinstance(contents, list):
                        raise sheets.SheetsError("S3 내보내기 목록 응답 형식이 올바르지 않습니다.")
                    for item in contents:
                        key = item.get("Key") if isinstance(item, dict) else None
                        modified = item.get("LastModified") if isinstance(item, dict) else None
                        # Only files directly under the prefix: a nested
                        # folder is another exporter's namespace.
                        if (isinstance(key, str) and key.startswith(prefix) and "/" not in key[len(prefix):]
                                and extension and key.lower().endswith(extension)
                                and isinstance(modified, datetime) and modified.tzinfo is not None):
                            candidates.append(item)
                            if len(candidates) > MAX_OBJECTS:
                                raise sheets.SheetsError("S3 내보내기 목록이 허용 한도를 초과했습니다.")
                    if not response.get("IsTruncated"):
                        break
                    continuation = response.get("NextContinuationToken")
                    if not isinstance(continuation, str) or not continuation:
                        raise sheets.SheetsError("S3 내보내기 목록 continuation token이 올바르지 않습니다.")
                else:
                    raise sheets.SheetsError("S3 내보내기 목록 페이지 제한을 초과했습니다.")
            except sheets.SheetsError:
                raise
            except (BotoCoreError, ClientError, OSError) as error:
                raise sheets.SheetsError("S3 내보내기 목록을 읽지 못했습니다.") from error
            if not candidates:
                raise sheets.DocumentMissingError(f"증적 버킷 '{prefix}'에 '{target.local_file}' 내보내기가 아직 없습니다.")
            newest = max(item["LastModified"] for item in candidates)
            matches = [item for item in candidates if item["LastModified"] == newest]
            if len(matches) != 1:
                raise sheets.SheetsError(f"'{prefix}'에 최신 수정 시간이 같은 내보내기가 여러 개여서 선택할 수 없습니다.")
            now = (self._now or datetime.now(UTC)).astimezone(UTC)
            if now - newest.astimezone(UTC) > _max_age(self.settings):
                raise sheets.SheetsError(f"'{prefix}'의 최신 내보내기가 최신성 기준을 초과했습니다.")
            return matches[0]

        return sheets._cached(("s3-export-latest", bucket, prefix, extension), load)

    def _read(self, target: sheets.FileTarget) -> tuple[bytes, str, str]:
        item, bucket = self._latest(target), self._bucket()
        key = item["Key"]

        def load() -> tuple[bytes, str]:
            try:
                response = self._s3().get_object(Bucket=bucket, Key=key)
                body = response.get("Body")
                if body is None or not callable(getattr(body, "read", None)):
                    raise sheets.SheetsError("S3 내보내기 응답 형식이 올바르지 않습니다.")
                try:
                    data = body.read(sheets.MAX_BYTES + 1)
                finally:
                    close = getattr(body, "close", None)
                    if callable(close):
                        close()
            except sheets.SheetsError:
                raise
            except (BotoCoreError, ClientError, OSError) as error:
                raise sheets.SheetsError("S3 내보내기를 읽지 못했습니다.") from error
            if not isinstance(data, bytes) or len(data) > sheets.MAX_BYTES:
                raise sheets.SheetsError("S3 내보내기 크기가 허용 한도를 초과했습니다.")
            link = f"s3://{bucket}/{key}"
            version = response.get("VersionId")
            if isinstance(version, str) and version and version != "null":
                link += f"?versionId={version}"
            return data, link

        data, link = sheets._cached(("s3-export-object", bucket, key, item["LastModified"].isoformat()), load)
        return data, link, key.rsplit("/", 1)[-1]

    def table(self, file: str, tab: str) -> sheets.Table:
        target = self._target(file)
        media_type = target.local_media_type
        if media_type == sheets.PDF_MIME:
            raise sheets.pdf_table_error(target.key)
        data, link, _name = self._read(target)
        if media_type == sheets.XLSX_MIME:
            return sheets.document_table(data, media_type, target.key, tab,
                                         lambda row: f"{link} · {tab}" + ("" if row is None else f"!A{row}"))
        return sheets.document_table(data, media_type, target.key, tab, lambda row: link)

    def document(self, file: str) -> sheets.DocumentRef:
        target = self._target(file)
        data, link, name = self._read(target)
        return sheets.DocumentRef(target.key, name, target.local_media_type,
                                  hashlib.sha256(data).hexdigest(), link, lambda: data)

    def presence(self, file: str) -> sheets.FilePresence:
        target = self._target(file)
        item = self._latest(target)
        return sheets.FilePresence(target.key, item["Key"].rsplit("/", 1)[-1], target.local_media_type,
                                   f"s3://{self._bucket()}/{item['Key']}")


class RoutedSource(sheets.Source):
    """Send S3-export targets to S3 and every other configured file to Drive."""

    def __init__(self, drive: sheets.Source, exports: sheets.Source, targets: sheets.Targets):
        self.drive, self.exports, self.targets = drive, exports, targets

    def _source(self, file: str) -> sheets.Source:
        return self.exports if self.targets.file(file).s3_prefix else self.drive

    def table(self, file: str, tab: str) -> sheets.Table:
        return self._source(file).table(file, tab)

    def document(self, file: str) -> sheets.DocumentRef:
        return self._source(file).document(file)

    def presence(self, file: str) -> sheets.FilePresence:
        return self._source(file).presence(file)
