"""Selected Responses defaults; activation requires a key and data approval."""
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
import os

from gapzero.errors import ApiProblem


# Standard synchronous Responses pricing, verified 2026-10-05. Reservations
# cover the highest input rate (including cache writes), not discounted reads.
OPENAI_PRICES = {"gpt-6-luna": (Decimal("0.10"), Decimal("0.125"), Decimal("0.50"))}


@dataclass(frozen=True)
class Settings:
    provider: str
    model: str
    api_key: str = field(repr=False)
    user_daily: int
    global_daily: int
    daily_tokens: int
    daily_micro_usd: int
    input_rate: Decimal
    output_rate: Decimal
    cache_write_rate: Decimal
    input_bytes: int = 24000
    output_tokens: int = 1200
    timeout: int = 20

    @classmethod
    def load(cls, config, *, environ=None):
        environment = os.environ if environ is None else environ
        def value(name, default=None):
            return config.get("AI_" + name, environment.get("GAPZERO_AI_" + name, default))
        if str(value("ENABLED", "false")).lower() != "true":
            raise ApiProblem(503, "AI_DISABLED", "AI 기능이 아직 활성화되지 않았습니다.")
        # This switch acknowledges the provider's actual data processing policy;
        # store=false alone is not a promise of zero retention.
        if str(value("DATA_POLICY_APPROVED", "false")).lower() != "true":
            raise ApiProblem(503, "AI_DATA_POLICY_NOT_APPROVED", "운영 메타데이터 전송 승인이 필요합니다.")
        try:
            model = str(value("MODEL", "gpt-6-luna")).strip()
            rates = OPENAI_PRICES.get(model, (None, None, None))
            budget = Decimal(str(value("DAILY_BUDGET_USD", "5")))
            if not budget.is_finite() or budget <= 0:
                raise ValueError()
            settings = cls(
                provider=str(value("PROVIDER", "openai")), model=model,
                api_key=str(value("API_KEY", "")).strip(), user_daily=int(value("USER_DAILY_LIMIT", 10)),
                global_daily=int(value("GLOBAL_DAILY_LIMIT", 50)), daily_tokens=int(value("DAILY_TOKEN_LIMIT", 1260000)),
                daily_micro_usd=int(budget * 1_000_000),
                input_rate=Decimal(str(value("INPUT_USD_PER_MILLION", rates[0]))),
                cache_write_rate=Decimal(str(value("CACHE_WRITE_USD_PER_MILLION", rates[1]))),
                output_rate=Decimal(str(value("OUTPUT_USD_PER_MILLION", rates[2]))),
                input_bytes=int(value("MAX_INPUT_BYTES", 24000)),
                output_tokens=int(value("MAX_OUTPUT_TOKENS", 1200)), timeout=int(value("TIMEOUT_SECONDS", 20)),
            )
            if (settings.provider != "openai" or not settings.model or len(settings.model) > 120
                    or not settings.api_key or "\n" in settings.api_key or "\r" in settings.api_key
                    or min(settings.user_daily, settings.global_daily, settings.daily_tokens, settings.daily_micro_usd) <= 0
                    or any(not rate.is_finite() or rate <= 0 for rate in
                           (settings.input_rate, settings.cache_write_rate, settings.output_rate))
                    or rates[0] is not None and (settings.input_rate < rates[0]
                        or settings.cache_write_rate < rates[1] or settings.output_rate < rates[2])
                    or not 1000 <= settings.input_bytes <= 48000
                    or not 128 <= settings.output_tokens <= 2000
                    or not 1 <= settings.timeout <= 20):
                raise ValueError()
            return settings
        except (ValueError, TypeError, InvalidOperation, OverflowError):
            raise ApiProblem(503, "AI_NOT_CONFIGURED", "AI 모델·키·예산 설정을 담당자에게 확인해 주세요.") from None
