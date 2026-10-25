"""Where connector settings live: the two Secrets Manager JSON objects the collectors already read.

`gapzero/security-connectors` holds every key except ``WAZUH_*``, which live in
`gapzero/wazuh-connector` (the Wazuh node also writes that one), and the connector lab's
NetBox/Dependency-Track/ThingsBoard keys, which live in `gapzero/connector-lab` (the lab
node writes that one) on deployments that set ``LAB_CONNECTOR_SECRET_ID``. Saving merges only
the keys a person changed into the current JSON, so values written by others stay.
A write names the version it was based on; if the secret changed in between (the Wazuh
node, a manual edit), the write is refused instead of overwriting that change.

The collectors read these secrets on every call, so a saved value is used by the next
collection without any restart. Environment variables still win over the secrets;
the screen shows such keys as "환경변수가 우선".

`LocalSecretStore` keeps the same two objects in the marked local demo database so the
screen can be tried on a laptop. `MemorySecretStore` is for tests.
"""
from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Callable, Mapping, Protocol
from uuid import uuid4

from gapzero.errors import ApiProblem

NAMES = ("security", "wazuh", "lab")
SECRET_ID_VARIABLES = {"security": "SECURITY_CONNECTOR_SECRET_ID", "wazuh": "WAZUH_CONNECTOR_SECRET_ID", "lab": "LAB_CONNECTOR_SECRET_ID"}


class SecretStore(Protocol):
    label: str

    def available(self, name: str) -> bool: ...

    def writable(self) -> bool: ...

    def read(self, name: str) -> tuple[dict[str, str], str | None]: ...

    def write(self, name: str, values: dict[str, str], expected: str | None = None, *, actor: str = "") -> str | None: ...


WRITER_ROLE_VARIABLE = "GAPZERO_CONNECTOR_WRITER_ROLE_ARN"
WRITER_ROLE = re.compile(r"^arn:aws[a-z-]*:iam::\d{12}:role/gapzero-connector-settings-writer$")
SOURCE_IDENTITY = re.compile(r"^[\w+=,.@-]{2,64}$", re.ASCII)  # STS takes ASCII only
WRITER_SECONDS = 900
WRITER_REUSE_SECONDS = 600  # one save (both secrets and any undo) uses one borrowed session


def _changed_under_us() -> ApiProblem:
    return ApiProblem(409, "CONNECTION_VERSION_CONFLICT", "그사이 다른 곳에서 커넥터 설정이 바뀌었어요. 새로 불러온 값을 확인한 뒤 다시 저장해 주세요.")


def _clean(payload: Any) -> dict[str, str]:
    if not isinstance(payload, dict):
        raise ApiProblem(503, "CONNECTION_STORE_INVALID", "커넥터 설정 비밀이 JSON 객체가 아니에요. 운영 담당자에게 알려 주세요.")
    return {str(key): value.strip() for key, value in payload.items() if isinstance(key, str) and isinstance(value, str)}


def source_identity(actor: str) -> str:
    """The admin's email as the STS source identity: CloudTrail then names the person behind every saved version."""

    value = (actor or "").strip().lower()
    if "@" not in value or not SOURCE_IDENTITY.match(value):
        raise ApiProblem(403, "CONNECTION_ACTOR_UNNAMED", "저장한 사람을 남길 수 있게 이메일이 있는 계정으로 로그인해 주세요.")
    return value


class AwsSecretStore:
    """Reads with the instance role; writes only through the separate writer role.

    The instance role can read the two secrets and is denied every secret write (bootstrap.yml),
    and each secret's resource policy also refuses writes from anyone but the writer role and
    operators. A save borrows the writer role for 15 minutes, with the admin's email as the STS
    source identity, and uses those credentials for that one PutSecretValue.
    """

    label = "AWS Secrets Manager"

    def __init__(self, environ: Mapping[str, str] | None = None, client_factory: Callable[..., Any] | None = None):
        self.environ = os.environ if environ is None else environ
        self.client_factory = client_factory
        self._writers: dict[str, tuple[Any, float]] = {}

    def _id(self, name: str) -> str:
        return str(self.environ.get(SECRET_ID_VARIABLES[name], "")).strip()

    def _client(self, service: str = "secretsmanager", **credentials: str) -> Any:
        if self.client_factory:
            return self.client_factory(service, **credentials)
        import boto3
        from gapzero.verification.connectors.runtime_settings import AWS_CONFIG

        region = str(self.environ.get("AWS_REGION", "")).strip()
        if not region:
            raise ApiProblem(503, "CONNECTION_STORE_UNAVAILABLE", "AWS_REGION이 없어 커넥터 설정 비밀을 열 수 없어요.")
        return boto3.client(service, region_name=region, config=AWS_CONFIG, **credentials)

    def _writer_role(self) -> str:
        return str(self.environ.get(WRITER_ROLE_VARIABLE, "") or "").strip()

    def available(self, name: str) -> bool:
        return bool(self._id(name))

    def writable(self) -> bool:
        return bool(WRITER_ROLE.match(self._writer_role()))

    def read(self, name: str) -> tuple[dict[str, str], str | None]:
        secret_id = self._id(name)
        if not secret_id:
            return {}, None
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            response = self._client().get_secret_value(SecretId=secret_id)
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") == "ResourceNotFoundException":
                return {}, None
            raise ApiProblem(503, "CONNECTION_STORE_UNAVAILABLE", "커넥터 설정 비밀을 읽지 못했어요.") from None
        except BotoCoreError:
            raise ApiProblem(503, "CONNECTION_STORE_UNAVAILABLE", "커넥터 설정 비밀을 읽지 못했어요.") from None
        try:
            payload = json.loads(response.get("SecretString") or "{}")
        except ValueError:
            raise ApiProblem(503, "CONNECTION_STORE_INVALID", "커넥터 설정 비밀이 JSON이 아니에요. 운영 담당자에게 알려 주세요.") from None
        return _clean(payload), response.get("VersionId")

    def _writer_client(self, actor: str) -> Any:
        if not self.writable():
            raise ApiProblem(503, "CONNECTION_WRITER_UNAVAILABLE",
                             "이 배포에는 설정 저장용 역할이 없어 저장할 수 없어요. 보기와 연결 테스트는 돼요. 운영 담당자에게 알려 주세요.")
        identity = source_identity(actor)
        cached = self._writers.get(identity)
        if cached and cached[1] > time.monotonic():
            return cached[0]
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            issued = self._client("sts").assume_role(
                RoleArn=self._writer_role(), RoleSessionName=f"gapzero-connection-save-{uuid4().hex[:16]}",
                SourceIdentity=identity, DurationSeconds=WRITER_SECONDS)["Credentials"]
        except (BotoCoreError, ClientError, KeyError):
            raise ApiProblem(503, "CONNECTION_WRITER_UNAVAILABLE", "설정 저장용 역할을 빌리지 못했어요. 운영 담당자에게 알려 주세요.") from None
        writer = self._client("secretsmanager", aws_access_key_id=issued["AccessKeyId"],
                              aws_secret_access_key=issued["SecretAccessKey"], aws_session_token=issued["SessionToken"])
        self._writers[identity] = (writer, time.monotonic() + WRITER_REUSE_SECONDS)
        return writer

    def write(self, name: str, values: dict[str, str], expected: str | None = None, *, actor: str = "") -> str | None:
        secret_id = self._id(name)
        if not secret_id:
            raise ApiProblem(503, "CONNECTION_STORE_UNAVAILABLE", f"{SECRET_ID_VARIABLES[name]}가 없어 저장할 곳이 없어요.")
        writer = self._writer_client(actor)
        from botocore.exceptions import BotoCoreError, ClientError

        # Secrets Manager has no conditional put: re-check the current version right before writing.
        if self.read(name)[1] != expected:
            raise _changed_under_us()
        try:
            response = writer.put_secret_value(
                SecretId=secret_id, SecretString=json.dumps(values, ensure_ascii=False, sort_keys=True), ClientRequestToken=str(uuid4()))
        except (BotoCoreError, ClientError):
            raise ApiProblem(503, "CONNECTION_STORE_UNAVAILABLE", "커넥터 설정 비밀에 쓰지 못했어요. 저장용 역할의 권한을 확인해 주세요.") from None
        return response.get("VersionId")


class MemorySecretStore:
    label = "메모리(테스트)"

    def __init__(self, values: Mapping[str, Mapping[str, str]] | None = None, missing: tuple[str, ...] | None = None):
        self.values = {name: dict((values or {}).get(name, {})) for name in NAMES}
        self.versions = {name: 1 for name in NAMES}
        # Like a deployment without LAB_CONNECTOR_SECRET_ID unless a test gives the lab secret values.
        self.missing = set(missing if missing is not None else (() if "lab" in (values or {}) else ("lab",)))
        self.writes: list[tuple[str, dict[str, str]]] = []
        self.actors: list[str] = []

    def available(self, name: str) -> bool:
        return name not in self.missing

    def read(self, name: str) -> tuple[dict[str, str], str | None]:
        return dict(self.values[name]), str(self.versions[name])

    def writable(self) -> bool:
        return True

    def write(self, name: str, values: dict[str, str], expected: str | None = None, *, actor: str = "") -> str | None:
        self.actors.append(actor)
        if name in self.missing:
            raise ApiProblem(503, "CONNECTION_STORE_UNAVAILABLE", "저장할 곳이 없어요.")
        if expected is not None and expected != str(self.versions[name]):
            raise _changed_under_us()
        self.values[name] = dict(values)
        self.versions[name] += 1
        self.writes.append((name, dict(values)))
        return str(self.versions[name])


class LocalSecretStore:
    """The two objects in a table of the marked local demo database (``buddy_local.py`` creates it).

    Never used in a deployment: the migrations do not create this table.
    """

    label = "로컬 데모 저장소"
    TABLE = "gapzero.buddy_demo_secrets"

    def __init__(self, connection_factory: Callable[[], Any]):
        self.connection_factory = connection_factory

    def available(self, name: str) -> bool:
        return name in NAMES

    def read(self, name: str) -> tuple[dict[str, str], str | None]:
        with self.connection_factory() as db:
            row = db.execute(f"SELECT body, version FROM {self.TABLE} WHERE name = %s", (name,)).fetchone()
        if not row:
            return {}, None
        body, version = (row["body"], row["version"]) if isinstance(row, Mapping) else row
        return _clean(body if isinstance(body, dict) else json.loads(body)), str(version)

    def writable(self) -> bool:
        return True

    def write(self, name: str, values: dict[str, str], expected: str | None = None, *, actor: str = "") -> str | None:
        with self.connection_factory() as db:
            current = db.execute(f"SELECT version FROM {self.TABLE} WHERE name = %s FOR UPDATE", (name,)).fetchone()
            if (str(current["version"] if isinstance(current, Mapping) else current[0]) if current else None) != expected:
                raise _changed_under_us()
            row = db.execute(
                f"""INSERT INTO {self.TABLE} (name, body, version) VALUES (%s, %s::jsonb, 1)
                    ON CONFLICT (name) DO UPDATE SET body = EXCLUDED.body, version = {self.TABLE}.version + 1, updated_at = now()
                    RETURNING version""", (name, json.dumps(values, ensure_ascii=False))).fetchone()
        return str(row["version"] if isinstance(row, Mapping) else row[0])

    @classmethod
    def create_table(cls, db: Any) -> None:
        db.execute(f"""CREATE TABLE IF NOT EXISTS {cls.TABLE} (
            name text PRIMARY KEY CHECK (name IN ('security', 'wazuh', 'lab')),
            body jsonb NOT NULL DEFAULT '{{}}'::jsonb CHECK (jsonb_typeof(body) = 'object'),
            version integer NOT NULL DEFAULT 1,
            updated_at timestamptz NOT NULL DEFAULT now())""")
