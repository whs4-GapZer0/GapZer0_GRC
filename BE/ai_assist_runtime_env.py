"""Convert the dedicated Secrets Manager JSON on stdin to a Docker env file.

Used by the fixed deployment document, never by the frontend or worker.
Errors contain no input values; render fully before writing any credentials.
"""
import json
import sys
from decimal import Decimal

from gapzero.ai_assist.config import Settings
from gapzero.errors import ApiProblem

NAMES = (
    "ENABLED", "DATA_POLICY_APPROVED", "PROVIDER", "MODEL", "API_KEY",
    "USER_DAILY_LIMIT", "GLOBAL_DAILY_LIMIT", "DAILY_TOKEN_LIMIT", "DAILY_BUDGET_USD",
    "INPUT_USD_PER_MILLION", "CACHE_WRITE_USD_PER_MILLION", "OUTPUT_USD_PER_MILLION",
    "MAX_INPUT_BYTES", "MAX_OUTPUT_TOKENS", "TIMEOUT_SECONDS",
)
PREFIX = "GAPZERO_AI_"


def render_env(secret):
    if not isinstance(secret, dict) or secret.get("schema_version") != 1:
        raise ValueError("Unsupported configuration")
    if set(secret) - {"schema_version", "bootstrap_nonce", *(PREFIX + name for name in NAMES)}:
        raise ValueError("Unexpected configuration key")
    config = {}
    for name in NAMES:
        if PREFIX + name in secret:
            value = secret[PREFIX + name]
            if isinstance(value, bool):
                value = str(value).lower()
            elif isinstance(value, (str, int, float)):
                value = str(value)
            else:
                raise ValueError("Invalid configuration type")
            if any(ord(char) < 32 or ord(char) == 127 for char in value):
                raise ValueError("Invalid environment value")
            config["AI_" + name] = value
    enabled = config.get("AI_ENABLED", "false").lower()
    if enabled not in {"true", "false"}:
        raise ValueError("Invalid activation switch")
    if enabled == "false":
        # A disabled deployment needs neither a key nor an approved data policy.
        return PREFIX + "ENABLED=false\n" + PREFIX + "DATA_POLICY_APPROVED=false\n"
    settings = Settings.load(config, environ={})
    values = {
        "ENABLED": "true", "DATA_POLICY_APPROVED": "true",
        "PROVIDER": settings.provider, "MODEL": settings.model, "API_KEY": settings.api_key,
        "USER_DAILY_LIMIT": settings.user_daily, "GLOBAL_DAILY_LIMIT": settings.global_daily,
        "DAILY_TOKEN_LIMIT": settings.daily_tokens, "DAILY_BUDGET_USD": Decimal(settings.daily_micro_usd) / 1_000_000,
        "INPUT_USD_PER_MILLION": settings.input_rate, "CACHE_WRITE_USD_PER_MILLION": settings.cache_write_rate,
        "OUTPUT_USD_PER_MILLION": settings.output_rate, "MAX_INPUT_BYTES": settings.input_bytes,
        "MAX_OUTPUT_TOKENS": settings.output_tokens, "TIMEOUT_SECONDS": settings.timeout,
    }
    return "".join(f"{PREFIX}{name}={value}\n" for name, value in values.items())


def main():
    try:
        raw = sys.stdin.read(32769)
        if len(raw) > 32768:
            raise ValueError("Oversized configuration")
        result = render_env(json.loads(raw))
    except (ValueError, TypeError, ApiProblem):
        print("AI configuration is invalid; no environment values were emitted.", file=sys.stderr)
        return 1
    sys.stdout.write(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
