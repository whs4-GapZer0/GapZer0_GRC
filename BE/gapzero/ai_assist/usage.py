"""Atomic PostgreSQL spending reservations across API workers."""
from datetime import datetime, timedelta, timezone
from decimal import ROUND_CEILING

from gapzero.errors import ApiProblem

KST = timezone(timedelta(hours=9))


def day_bounds(now):
    start = now.astimezone(KST).replace(hour=0, minute=0, second=0, microsecond=0)
    return start.astimezone(timezone.utc), (start + timedelta(days=1)).astimezone(timezone.utc)


def reservation(settings):
    # UTF-8 bytes conservatively bound input tokens; include instructions/schema.
    tokens = settings.input_bytes + settings.output_tokens
    cost = int((settings.input_bytes * max(settings.input_rate, settings.cache_write_rate)
                + settings.output_tokens * settings.output_rate)
               .to_integral_value(rounding=ROUND_CEILING))
    return tokens, cost  # USD/million tokens == micro-USD/token


class PostgresUsageStore:
    def __init__(self, connection_factory):
        self.connection_factory = connection_factory

    def reserve(self, actor_id, key, operation, target_id, settings):
        tokens, cost = reservation(settings)
        try:
            with self.connection_factory() as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SET LOCAL statement_timeout = '3s'")
                    cursor.execute("SELECT pg_advisory_xact_lock(730034)")
                    # A waiter can cross KST midnight while acquiring the lock.
                    now = datetime.now(timezone.utc)
                    start, end = day_bounds(now)
                    cursor.execute("SELECT 1 FROM ai_assist.requests WHERE actor_id=%s AND request_key=%s", (actor_id, key))
                    if cursor.fetchone():
                        raise ApiProblem(409, "AI_DUPLICATE_REQUEST", "이미 처리된 요청입니다. 새 요청은 생성 버튼으로 시작하세요.")
                    cursor.execute("""SELECT 1 FROM ai_assist.requests WHERE state='running' AND lease_until>%s
                        AND (actor_id=%s OR (operation=%s AND target_id=%s)) LIMIT 1""", (now, actor_id, operation, target_id))
                    if cursor.fetchone():
                        raise ApiProblem(429, "AI_BUSY", "사용자 또는 대상의 AI 생성이 진행 중입니다.")
                    cursor.execute("""SELECT count(*), count(*) FILTER (WHERE actor_id=%s),
                        COALESCE(sum(reserved_tokens),0), COALESCE(sum(reserved_micro_usd),0)
                        FROM ai_assist.requests WHERE started_at>=%s AND started_at<%s""", (actor_id, start, end))
                    total, user, used_tokens, used_cost = cursor.fetchone()
                    if (total >= settings.global_daily or user >= settings.user_daily
                            or used_tokens + tokens > settings.daily_tokens or used_cost + cost > settings.daily_micro_usd):
                        raise ApiProblem(429, "AI_DAILY_LIMIT", "서울 날짜 기준 AI 일일 호출 또는 예산 한도에 도달했습니다.")
                    cursor.execute("""INSERT INTO ai_assist.requests
                        (actor_id,request_key,operation,target_id,started_at,lease_until,state,reserved_tokens,reserved_micro_usd)
                        VALUES (%s,%s,%s,%s,%s,%s,'running',%s,%s)""",
                        (actor_id, key, operation, target_id, now, now + timedelta(seconds=settings.timeout + 30), tokens, cost))
        except ApiProblem:
            raise
        except Exception:
            raise ApiProblem(503, "AI_USAGE_UNAVAILABLE", "AI 사용량 저장소를 확인할 수 없어 생성을 중단했습니다.") from None

    def settle(self, actor_id, key, tokens, micro_usd):
        """Lower a reservation to what the provider reported for every call it made. It never raises one.

        Used by multi-call runs (the 비서냥 agent) that reserve for their worst case up front; without it a
        few runs would use up the daily limits that most of them never spend.
        """
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL statement_timeout = '3s'")
                cursor.execute("""UPDATE ai_assist.requests SET reserved_tokens = LEAST(reserved_tokens, %s),
                    reserved_micro_usd = LEAST(reserved_micro_usd, %s) WHERE actor_id=%s AND request_key=%s""",
                               (max(1, int(tokens)), max(1, int(micro_usd)), actor_id, key))

    def finish(self, actor_id, key, state):
        # Failed/uncertain calls still consume their entire reservation. Never
        # refund a timeout which might have been charged by the provider.
        with self.connection_factory() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL statement_timeout = '3s'")
                cursor.execute("UPDATE ai_assist.requests SET state=%s WHERE actor_id=%s AND request_key=%s",
                               (state, actor_id, key))
