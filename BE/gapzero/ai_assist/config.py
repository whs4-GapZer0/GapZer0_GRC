"""Fail closed until an operator selects a provider and explicit spending limits."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import os

from gapzero.errors import ApiProblem


@dataclass(frozen=True)
class Settings:
    provider: str
    model: str
    api_key: str
    user_daily: int
    global_daily: int
    daily_tokens: int
    daily_micro_usd: int
    input_rate: Decimal
    output_rate: Decimal
    input_bytes: int = 24000
    output_tokens: int = 1200
    timeout: int = 20

    @classmethod
    def load(cls, config):
        def value(name, default=None):
            return config.get("AI_" + name, os.environ.get("GAPZERO_AI_" + name, default))
        unavailable = ApiProblem(503, "AI_DISABLED", "AI 기능이 비활성화되어 있거나 운영 설정이 준비되지 않았습니다.")
        if str(value("ENABLED", "false")).lower() != "true":
            raise unavailable
        # This switch acknowledges the provider's actual data processing policy;
        # store=false alone is not a promise of zero retention.
        if str(value("DATA_POLICY_APPROVED", "false")).lower() != "true":
            raise unavailable
        try:
            settings = cls(
                provider=str(value("PROVIDER", "")), model=str(value("MODEL", "")),
                api_key=str(value("API_KEY", "")), user_daily=int(value("USER_DAILY_LIMIT")),
                global_daily=int(value("GLOBAL_DAILY_LIMIT")), daily_tokens=int(value("DAILY_TOKEN_LIMIT")),
                daily_micro_usd=int(Decimal(str(value("DAILY_BUDGET_USD"))) * 1_000_000),
                input_rate=Decimal(str(value("INPUT_USD_PER_MILLION"))),
                output_rate=Decimal(str(value("OUTPUT_USD_PER_MILLION"))),
                input_bytes=int(value("MAX_INPUT_BYTES", 24000)),
                output_tokens=int(value("MAX_OUTPUT_TOKENS", 1200)), timeout=int(value("TIMEOUT_SECONDS", 20)),
            )
            if (not settings.provider or not settings.model or not settings.api_key
                    or min(settings.user_daily, settings.global_daily, settings.daily_tokens, settings.daily_micro_usd) <= 0
                    or not settings.input_rate.is_finite() or not settings.output_rate.is_finite()
                    or min(settings.input_rate, settings.output_rate) <= 0
                    or not 1000 <= settings.input_bytes <= 48000
                    or not 128 <= settings.output_tokens <= 2000
                    or not 1 <= settings.timeout <= 20):
                raise ValueError()
            return settings
        except (ValueError, TypeError, InvalidOperation, OverflowError):
            raise unavailable from None
