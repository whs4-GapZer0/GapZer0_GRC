"""Threads, runs and their visible steps (migration 0045)."""
from __future__ import annotations

import json
import secrets
from typing import Any, Callable

from psycopg.rows import dict_row

from ..connection import connect

STALE_RUN = "interval '3 minutes'"


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(10)}"


class RunStore:
    def __init__(self, connection_factory: Callable | None = None):
        self.connection_factory = connection_factory or connect

    def _do(self, sql: str, params: Any = (), *, one: bool = False, many: bool = False):
        with self.connection_factory() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(sql, params)
                if one:
                    return cursor.fetchone()
                if many:
                    return cursor.fetchall()
                return None

    # -- threads ---------------------------------------------------------------------------
    def thread_for(self, actor_id: str, thread_id: str | None) -> str:
        if thread_id:
            row = self._do("SELECT id FROM buddy.agent_threads WHERE id = %s AND actor_id = %s", (thread_id, actor_id), one=True)
            if row:
                return row["id"]
        row = self._do("SELECT id FROM buddy.agent_threads WHERE actor_id = %s ORDER BY created_at DESC LIMIT 1", (actor_id,), one=True)
        return row["id"] if row and not thread_id else self.new_thread(actor_id)

    def new_thread(self, actor_id: str) -> str:
        thread_id = new_id("thr")
        self._do("INSERT INTO buddy.agent_threads (id, actor_id) VALUES (%s, %s)", (thread_id, actor_id))
        return thread_id

    def history(self, thread_id: str, limit: int = 12) -> list[dict[str, Any]]:
        rows = self._do("""SELECT role, content, run_id, created_at FROM buddy.agent_messages WHERE thread_id = %s
                           ORDER BY id DESC LIMIT %s""", (thread_id, limit), many=True)
        return list(reversed([dict(row) for row in rows]))

    def add_message(self, thread_id: str, role: str, content: str, run_id: str | None = None) -> None:
        self._do("INSERT INTO buddy.agent_messages (thread_id, run_id, role, content) VALUES (%s, %s, %s, %s)",
                 (thread_id, run_id, role, content[:4000]))

    def focus(self, thread_id: str) -> list[str]:
        rows = self._do("""SELECT answer FROM buddy.agent_runs WHERE thread_id = %s AND status = 'done'
                           ORDER BY created_at DESC LIMIT 3""", (thread_id,), many=True)
        keys: list[str] = []
        for row in rows:
            for key in ((row["answer"] or {}).get("focus") or []):
                if key not in keys:
                    keys.append(key)
        return keys[:6]

    # -- runs ------------------------------------------------------------------------------
    def running(self, actor_id: str) -> str | None:
        row = self._do(f"""SELECT id FROM buddy.agent_runs WHERE actor_id = %s AND status = 'running'
                            AND created_at > now() - {STALE_RUN} LIMIT 1""", (actor_id,), one=True)
        return row["id"] if row else None

    def create_run(self, run_id: str, thread_id: str, actor_id: str, question: str, context: dict[str, Any], mode: str) -> None:
        self._do("""INSERT INTO buddy.agent_runs (id, thread_id, actor_id, question, page_context, mode, status)
                    VALUES (%s, %s, %s, %s, %s::jsonb, %s, 'running')""",
                 (run_id, thread_id, actor_id, question, json.dumps(context, ensure_ascii=False), mode))

    def add_step(self, run_id: str, ordinal: int, kind: str, label: str, tool: str | None = None, detail: Any = None) -> None:
        self._do("""INSERT INTO buddy.agent_steps (run_id, ordinal, kind, label, tool, detail) VALUES (%s, %s, %s, %s, %s, %s::jsonb)""",
                 (run_id, ordinal, kind, label[:300], tool, json.dumps(detail or {}, ensure_ascii=False, default=str)))

    def finish(self, run_id: str, status: str, answer: dict[str, Any], mode: str | None = None) -> None:
        self._do("""UPDATE buddy.agent_runs SET status = %s, answer = %s::jsonb, finished_at = now(), mode = COALESCE(%s, mode)
                    WHERE id = %s""", (status, json.dumps(answer, ensure_ascii=False, default=str), mode, run_id))

    def get(self, actor_id: str, run_id: str) -> dict[str, Any] | None:
        run = self._do("""SELECT id, thread_id, question, page_context, mode, status, answer, created_at, finished_at
                          FROM buddy.agent_runs WHERE id = %s AND actor_id = %s""", (run_id, actor_id), one=True)
        if not run:
            return None
        steps = self._do("""SELECT ordinal, kind, label, tool, detail, created_at FROM buddy.agent_steps WHERE run_id = %s
                            ORDER BY ordinal""", (run_id,), many=True)
        return {**dict(run), "steps": [dict(step) for step in steps]}

    def latest_runs(self, thread_id: str, limit: int = 8) -> list[dict[str, Any]]:
        rows = self._do("""SELECT id FROM buddy.agent_runs WHERE thread_id = %s ORDER BY created_at DESC LIMIT %s""",
                        (thread_id, limit), many=True)
        return [row["id"] for row in reversed(rows)]
