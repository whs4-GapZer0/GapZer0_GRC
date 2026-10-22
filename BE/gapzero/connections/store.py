"""Where connector settings live: the two Secrets Manager JSON objects the collectors already read.

`gapzero/security-connectors` holds every key except ``WAZUH_*``, which live in
`gapzero/wazuh-connector` (the Wazuh node also writes that one). Saving merges only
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
from typing import Any, Callable, Mapping, Protocol
from uuid import uuid4

from gapzero.errors import ApiProblem

NAMES = ("security", "wazuh")
SECRET_ID_VARIABLES = {"security": "SECURITY_CONNECTOR_SECRET_ID", "wazuh": "WAZUH_CONNECTOR_SECRET_ID"}


class SecretStore(Protocol):
    label: str

    def available(self, name: str) -> bool: ...

    def read(self, name: str) -> tuple[dict[str, str], str | None]: ...

    def write(self, name: str, values: dict[str, str], expected: str | None = None) -> str | None: ...


def _changed_under_us() -> ApiProblem:
    return ApiProblem(409, "CONNECTION_VERSION_CONFLICT", "그사이 다른 곳에서 커넥터 설정이 바뀌었어요. 새로 불러온 값을 확인한 뒤 다시 저장해 주세요.")


def _clean(payload: Any) -> dict[str, str]:
    if not isinstance(payload, dict):
        raise ApiProblem(503, "CONNECTION_STORE_INVALID", "커넥터 설정 비밀이 JSON 객체가 아니에요. 운영 담당자에게 알려 주세요.")
    return {str(key): value.strip() for key, value in payload.items() if isinstance(key, str) and isinstance(value, str)}


class AwsSecretStore:
    label = "AWS Secrets Manager"

    def __init__(self, environ: Mapping[str, str] | None = None, client_factory: Callable[[str], Any] | None = None):
        self.environ = os.environ if environ is None else environ
        self.client_factory = client_factory

    def _id(self, name: str) -> str:
        return str(self.environ.get(SECRET_ID_VARIABLES[name], "")).strip()

    def _client(self) -> Any:
        if self.client_factory:
            return self.client_factory("secretsmanager")
        import boto3
        from gapzero.verification.connectors.runtime_settings import AWS_CONFIG

        region = str(self.environ.get("AWS_REGION", "")).strip()
        if not region:
            raise ApiProblem(503, "CONNECTION_STORE_UNAVAILABLE", "AWS_REGION이 없어 커넥터 설정 비밀을 열 수 없어요.")
        return boto3.client("secretsmanager", region_name=region, config=AWS_CONFIG)

    def available(self, name: str) -> bool:
        return bool(self._id(name))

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

    def write(self, name: str, values: dict[str, str], expected: str | None = None) -> str | None:
        secret_id = self._id(name)
        if not secret_id:
            raise ApiProblem(503, "CONNECTION_STORE_UNAVAILABLE", f"{SECRET_ID_VARIABLES[name]}가 없어 저장할 곳이 없어요.")
        from botocore.exceptions import BotoCoreError, ClientError

        # Secrets Manager has no conditional put: re-check the current version right before writing.
        if self.read(name)[1] != expected:
            raise _changed_under_us()
        try:
            response = self._client().put_secret_value(
                SecretId=secret_id, SecretString=json.dumps(values, ensure_ascii=False, sort_keys=True), ClientRequestToken=str(uuid4()))
        except (BotoCoreError, ClientError):
            raise ApiProblem(503, "CONNECTION_STORE_UNAVAILABLE", "커넥터 설정 비밀에 쓰지 못했어요. 실행 역할의 쓰기 권한을 확인해 주세요.") from None
        return response.get("VersionId")


class MemorySecretStore:
    label = "메모리(테스트)"

    def __init__(self, values: Mapping[str, Mapping[str, str]] | None = None, missing: tuple[str, ...] = ()):
        self.values = {name: dict((values or {}).get(name, {})) for name in NAMES}
        self.versions = {name: 1 for name in NAMES}
        self.missing = set(missing)
        self.writes: list[tuple[str, dict[str, str]]] = []

    def available(self, name: str) -> bool:
        return name not in self.missing

    def read(self, name: str) -> tuple[dict[str, str], str | None]:
        return dict(self.values[name]), str(self.versions[name])

    def write(self, name: str, values: dict[str, str], expected: str | None = None) -> str | None:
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

    def write(self, name: str, values: dict[str, str], expected: str | None = None) -> str | None:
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
            name text PRIMARY KEY CHECK (name IN ('security', 'wazuh')),
            body jsonb NOT NULL DEFAULT '{{}}'::jsonb CHECK (jsonb_typeof(body) = 'object'),
            version integer NOT NULL DEFAULT 1,
            updated_at timestamptz NOT NULL DEFAULT now())""")
