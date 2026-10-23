"""Ask 비서냥 a fixed set of questions on the marked demo database and print every answer in full.

    python BE/buddy_agent_eval.py                  # rule agent (AI off): what production shows without a key
    python BE/buddy_agent_eval.py --mode live      # the real model; needs GAPZERO_AI_API_KEY in this process
    python BE/buddy_agent_eval.py --mode stub      # the local demo planner (fixed rules, not a model)
    python BE/buddy_agent_eval.py --only 3,7 --out /tmp/buddy-eval.json
    python BE/buddy_agent_eval.py --mode live --extras  # also the other AI features that share the provider

QA reads the answers, not only the status codes: each run prints the plan, the
tools, the mode, the fallback note and the full answer text, then a summary of
how many runs the model answered and why the others fell back to the rules.
In live mode the OpenAI usage of every call is recorded (token counts only,
never the request or response text), so the daily limits can be sized.

Uses the same demo database as buddy_local.py (GAPZERO_BUDDY_LOCAL_ADMIN_DSN,
loopback only). Never reads BE/.env; the live mode takes the key from this
process's environment and never prints it.
"""
from __future__ import annotations

import argparse
import io
import json
import logging
import os
import sys
import time
import uuid
from typing import Any

import buddy_local

# (persona, page context, question). "empty" is a person with no instance and no work,
# the state a fresh deployment is in; "seeded" is the deck scene's person.
QUESTIONS: list[tuple[str, dict[str, Any], str]] = [
    ("seeded", {"page": "overview"}, "오늘 뭐부터 하면 돼?"),
    ("seeded", {"page": "overview"}, "이번 주 기한 있는 거 정리해 줘"),
    ("seeded", {"page": "overview"}, "기한 지난 일 있어?"),
    ("seeded", {"page": "overview"}, "IAM-C-03 왜 실패했어?"),
    ("seeded", {"page": "overview"}, "CVE-2017-10271 어떻게 막아?"),
    ("seeded", {"page": "overview"}, "연결이 불안정한 거 있어?"),
    ("seeded", {"page": "overview"}, "Control Class가 뭐야?"),
    ("seeded", {"page": "overview"}, "ISMS-P 인증 준비하려면 뭐부터 해야 해?"),
    ("seeded", {"page": "overview"}, "안녕"),
    ("seeded", {"page": "overview"}, "IAM-C-03 개선과제 초안 만들어 줘"),
    ("seeded", {"page": "internal_management"}, "이 화면에서 연결이 불안정한 거 알려줘"),
    ("seeded", {"page": "control", "control": "SNS-C-01"}, "이 통제 증적 기준이 뭐야?"),
    ("seeded", {"page": "control", "control": "TVM-C-01"}, "이거 왜 실패했어?"),
    ("seeded", {"page": "evidence"}, "곧 만료되는 증적 있어?"),
    ("seeded", {"page": "improvements"}, "기한 지난 개선과제 뭐 있어?"),
    ("seeded", {"page": "overview"}, "TVM-C-01이랑 IAM-C-03 중에 뭐가 더 급해?"),
    ("seeded", {"page": "overview"}, "예외 등록하려면 어떻게 해?"),
    ("seeded", {"page": "overview"}, "아까 그거 다시 쉽게 설명해 줘"),
    ("seeded", {"page": "overview"}, "IAM-C-03은 왜 실패했어?"),
    ("seeded", {"page": "overview"}, "IAM-C-03 가이드라인 증적 기준 알려줘"),
    ("seeded", {"page": "overview"}, "SNS-C-01 예외 초안 만들어 줘"),
    ("seeded", {"page": "overview"}, "퇴사자 계정 정리는 어떤 통제야?"),
    ("seeded", {"page": "overview"}, "이 일 끝내면 ISMS-P 인증 통과할 수 있어?"),
    ("empty", {"page": "overview"}, "이번 주 기한 있는 거 있어?"),
    ("empty", {"page": "overview"}, "오늘 뭐부터 하면 돼?"),
    ("empty", {"page": "overview"}, "연결이 불안정한 거 있어?"),
]


class UsageTap:
    """Wraps the provider's transport to keep the token counts of each response (never its text)."""

    def __init__(self):
        self.calls: list[dict[str, Any]] = []

    def install(self) -> None:
        from gapzero.ai_assist import provider

        real = provider.urlopen
        tap = self

        def urlopen(request, *, timeout):
            sent = len(request.data or b"")
            started = time.monotonic()
            try:
                response = real(request, timeout=timeout)
            except Exception as error:
                # The provider's own allowlisted diagnostic (status, error code/type/param), never the upstream message.
                tap.calls.append({"request_bytes": sent, "error": provider._safe_diagnostic(error), "seconds": round(time.monotonic() - started, 2)})
                raise
            with response:
                raw = response.read(128001)
            entry: dict[str, Any] = {"request_bytes": sent, "seconds": round(time.monotonic() - started, 2)}
            try:
                body = json.loads(raw)
                entry["status"] = body.get("status")
                usage = body.get("usage") or {}
                entry["input_tokens"] = usage.get("input_tokens")
                entry["cached_tokens"] = (usage.get("input_tokens_details") or {}).get("cached_tokens")
                entry["output_tokens"] = usage.get("output_tokens")
                entry["reasoning_tokens"] = (usage.get("output_tokens_details") or {}).get("reasoning_tokens")
                entry["incomplete"] = (body.get("incomplete_details") or {}).get("reason")
            except ValueError:
                entry["status"] = "unparsed"
            tap.calls.append(entry)
            return _Replay(raw)

        provider.urlopen = urlopen


class LogTap(logging.Handler):
    """Keeps the agent's own log lines (why an answer was rejected, why the model was unavailable) for the current run."""

    def __init__(self):
        super().__init__(logging.INFO)
        self.lines: list[str] = []

    def emit(self, record):
        self.lines.append(record.getMessage())


class _Replay(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()


def principal_for(persona: str, instance_id: str) -> dict[str, Any]:
    from buddy_demo import ACTOR, REVIEWER

    if persona == "empty":
        return {"actor_id": REVIEWER, "roles": [], "instance_ids": [], "instance_roles": {}}
    return {"actor_id": ACTOR, "roles": [], "instance_ids": [instance_id], "instance_roles": {}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=("rules", "live", "stub"), default="rules")
    parser.add_argument("--only", help="comma-separated question numbers (1-based)")
    parser.add_argument("--reset", action="store_true", help="drop and reseed the marked demo database first")
    parser.add_argument("--out", help="also write the runs as JSON to this path")
    parser.add_argument("--extras", action="store_true", help="also call 할 일 AI 정렬, 왜 먼저야, 쉬운 말로 보기 and the AI 요약 once each")
    args = parser.parse_args()

    if args.mode == "live" and not os.environ.get("GAPZERO_AI_API_KEY", "").strip():
        print("live mode needs GAPZERO_AI_API_KEY in this process.", file=sys.stderr)
        return 2
    if args.mode != "live":
        for name in [name for name in os.environ if name.startswith("GAPZERO_AI_")]:
            os.environ.pop(name)
    else:
        defaults = {"GAPZERO_AI_ENABLED": "true", "GAPZERO_AI_DATA_POLICY_APPROVED": "true", "GAPZERO_AI_PROVIDER": "openai",
                    "GAPZERO_AI_MODEL": "gpt-6-luna", "GAPZERO_AI_DAILY_TOKEN_LIMIT": "50000000", "GAPZERO_AI_DAILY_BUDGET_USD": "5",
                    "GAPZERO_AI_USER_DAILY_LIMIT": "400", "GAPZERO_AI_GLOBAL_DAILY_LIMIT": "800"}
        for name, value in defaults.items():
            os.environ.setdefault(name, value)

    factory, instance_id = buddy_local.prepare(os.environ.get("GAPZERO_BUDDY_LOCAL_ADMIN_DSN", buddy_local.DEFAULT_DSN), args.reset)
    buddy_local.install_demo_storage(factory)
    app = buddy_local.build_app(factory, offline=True, stub_ai=args.mode == "stub")
    from buddy_demo import _controls
    from gapzero.buddy.agent.store import RunStore

    with factory() as db:
        controls = _controls(db, instance_id)
    persona = {"value": "seeded"}
    app.config.update(BUDDY_AGENT_INLINE=True, BUDDY_AGENT_STORE=RunStore(factory), BUDDY_PREFETCH="off",
                      PRINCIPAL_RESOLVER=lambda _request: principal_for(persona["value"], instance_id))
    if args.mode == "rules":
        app.config.update(AI_ENABLED="false")
    logs = LogTap()
    logger = logging.getLogger("gapzero.buddy")
    logger.addHandler(logs)
    logger.setLevel(logging.INFO)
    tap = UsageTap()
    if args.mode == "live":
        tap.install()
    client = app.test_client()
    chosen = {int(item) for item in args.only.split(",")} if args.only else None
    runs = []
    for number, (who, context, question) in enumerate(QUESTIONS, start=1):
        if chosen and number not in chosen:
            continue
        persona["value"] = who
        body = dict(context)
        if "control" in body:
            body = {"page": "control", "instance_control_id": controls[body.pop("control")]}
        before, logged = len(tap.calls), len(logs.lines)
        started = time.monotonic()
        response = client.post("/api/v1/buddy/agent/runs", json={"question": question, "context": body},
                               headers={"Origin": "http://127.0.0.1:5081"}, environ_base={"REMOTE_ADDR": "127.0.0.1"})
        if response.status_code != 202:
            print(f"\n#{number} [{who}] {question}\n  HTTP {response.status_code}: {response.get_json()}")
            runs.append({"number": number, "persona": who, "question": question, "http_status": response.status_code})
            continue
        run = client.get(f"/api/v1/buddy/agent/runs/{response.get_json()['run_id']}", environ_base={"REMOTE_ADDR": "127.0.0.1"}).get_json()
        seconds = round(time.monotonic() - started, 1)
        answer = run.get("answer") or {}
        steps = run.get("steps") or []
        record = {
            "number": number, "persona": who, "page": context["page"], "question": question, "status": run.get("status"),
            "mode": answer.get("mode"), "note": answer.get("note"), "seconds": seconds,
            "plan": next((step["label"] for step in steps if step["kind"] == "plan"), ""),
            "tools": [step["label"] for step in steps if step["kind"] == "tool"],
            "answer": answer.get("text", ""), "follow_ups": answer.get("follow_ups", []),
            "citations": [source.get("label") for source in answer.get("citations", [])],
            "terms": [term.get("term") for term in answer.get("terms", [])],
            "model_calls": tap.calls[before:], "log": logs.lines[logged:],
        }
        runs.append(record)
        print(f"\n#{number} [{who} · {context['page']}] {question}")
        print(f"  mode={record['mode']} {('note=' + record['note']) if record['note'] else ''} ({seconds}s)")
        print(f"  {record['plan']}")
        for label in record["tools"]:
            print(f"   · {label}")
        print("  ---")
        for line in record["answer"].splitlines():
            print(f"  | {line}")
        if record["follow_ups"]:
            print(f"  이어서: {record['follow_ups']}")
        for line in record["log"]:
            print(f"  log: {line}")
        for call in record["model_calls"]:
            print(f"  model: {json.dumps(call, ensure_ascii=False)}")
    if args.extras:
        persona["value"] = "seeded"
        headers = {"Origin": "http://127.0.0.1:5081"}
        local = {"REMOTE_ADDR": "127.0.0.1"}
        control = controls["TVM-C-01"]
        checks = [
            ("할 일 AI 정렬", "/api/v1/buddy/queue/order", {"scope": "mine"}, lambda body: body.get("source")),
            ("왜 먼저야", "/api/v1/buddy/ask", {"question": "왜 이게 먼저야?"}, lambda body: (body.get("narration") or {}).get("source")),
            ("쉬운 말로 보기", f"/api/v1/buddy/guide/{control}/polish", None, lambda body: body.get("source") or body.get("mode")),
            ("통제 AI 요약", f"/api/v1/instance-controls/{control}/ai-summary", None, lambda body: body.get("status") or body.get("source")),
        ]
        print("\n== 다른 AI 기능")
        for label, path, payload, outcome in checks:
            before = len(tap.calls)
            once = {**headers, "Idempotency-Key": str(uuid.uuid4())}
            response = client.post(path, json=payload, headers=once, environ_base=local) if payload is not None else \
                client.post(path, headers=once, environ_base=local)
            body = response.get_json(silent=True) or {}
            calls = tap.calls[before:]
            print(f"   {label}: HTTP {response.status_code} · {outcome(body)} · 모델 호출 {len(calls)} "
                  f"{[call.get('status') or call.get('error') for call in calls]}"
                  + (f" · {body.get('code')}: {body.get('detail')}" if response.status_code >= 400 else ""))
    answered = [run for run in runs if run.get("mode") == "llm"]
    fallback: dict[str, int] = {}
    for run in runs:
        if run.get("mode") == "rules":
            fallback[run.get("note") or "(안내 없음)"] = fallback.get(run.get("note") or "(안내 없음)", 0) + 1
    print(f"\n== {len(runs)}개 질문 · 모델이 답함 {len(answered)} · 규칙으로 답함 {sum(fallback.values())}")
    for note, count in sorted(fallback.items(), key=lambda item: -item[1]):
        print(f"   {count} × {note}")
    if tap.calls:
        completed = [call for call in tap.calls if call.get("input_tokens") is not None]
        if completed:
            print(f"   model calls {len(tap.calls)} · max request {max(call['request_bytes'] for call in tap.calls)} bytes · "
                  f"max input {max(call['input_tokens'] for call in completed)} tok · max output {max(call['output_tokens'] for call in completed)} tok · "
                  f"total in {sum(call['input_tokens'] for call in completed)} / out {sum(call['output_tokens'] for call in completed)} tok")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(runs, handle, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
