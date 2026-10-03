"""Server-only connector settings with environment-first secret fallback.

The API container and the scheduled snapshot worker deliberately receive one
Secrets Manager identifier instead of duplicating every connector setting in
Docker, systemd, and GitHub Actions.  Collectors call this module only when
they were not passed an explicit test configuration.
"""

from __future__ import annotations

import json
import os
from typing import Any, Mapping

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError


AWS_CONFIG = Config(
    retries={"total_max_attempts": 2, "mode": "standard"},
    connect_timeout=5,
    read_timeout=15,
    user_agent_appid="gapzero-grc-connectors",
)


class RuntimeSettingsError(Exception):
    """A display-safe configuration lookup failure."""


def _secret_values(secret_id_variable: str = "SECURITY_CONNECTOR_SECRET_ID") -> Mapping[str, str]:
    secret_id = os.environ.get(secret_id_variable, "").strip()
    if not secret_id:
        return {}
    region = os.environ.get("AWS_REGION", "").strip()
    if not region:
        raise RuntimeSettingsError("AWS_REGION이 구성되지 않아 connector 설정을 읽을 수 없습니다.")
    try:
        response = boto3.client("secretsmanager", region_name=region, config=AWS_CONFIG).get_secret_value(SecretId=secret_id)
        payload = json.loads(response.get("SecretString", "{}"))
    except (BotoCoreError, ClientError) as error:
        raise RuntimeSettingsError("AWS에서 connector 설정을 읽지 못했습니다.") from error
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise RuntimeSettingsError("connector 설정 secret의 JSON 형식이 올바르지 않습니다.") from error
    if not isinstance(payload, dict):
        raise RuntimeSettingsError("connector 설정 secret은 JSON 객체여야 합니다.")
    return {name: value.strip() for name, value in payload.items() if isinstance(name, str) and isinstance(value, str)}


def values(config: Mapping[str, str] | None = None) -> Mapping[str, str]:
    """Return explicit test config or environment values over connector secrets.

    Empty environment values do not mask a non-empty secret value.  This keeps
    direct local development overrides possible while letting deployed API and
    worker containers share the existing ``gapzero/security-connectors``
    contract.  Wazuh is kept in its own secret because its private CA and
    indexer credential have a shorter, independent lifecycle.  Only
    ``WAZUH_*`` values may be imported from that additional secret.
    """

    if config is not None:
        return config
    merged = dict(_secret_values())
    wazuh_values = _secret_values("WAZUH_CONNECTOR_SECRET_ID")
    merged.update({name: value for name, value in wazuh_values.items() if name.startswith("WAZUH_")})
    merged.update({name: value.strip() for name, value in os.environ.items() if isinstance(value, str) and value.strip()})
    return merged
