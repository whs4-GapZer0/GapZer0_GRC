"""Browser QA only: disposable loopback DB, fake provider, no paid API calls."""
import atexit
import json
import os
from pathlib import Path

import test_framework_repository as pg
from test_ai_assist import CONFIG, FakeProvider
from gapzero.ai_assist.repository import PostgresAIReader
from gapzero.ai_assist.usage import PostgresUsageStore


class CardFixtureProvider(FakeProvider):
    def generate(self, settings, sections):
        output = super().generate(settings, sections)
        summaries = {
            "evidence": "연결된 증적과 요청 상태를 확인하세요.",
            "verification": "최신 완료 시험의 결과를 확인하세요.",
            "improvement": "재시험을 기다리는 개선과제를 확인하세요.",
            "history": "저장된 변경과 감사 기록을 확인하세요.",
        }
        for name, section in output.items():
            if section["reference_ids"] and name in summaries:
                section["summary"] = summaries[name]
        return output


if __name__ == "__main__":
    fixture = pg.PostgresCatalogTest()
    fixture.setUp()
    atexit.register(fixture.doCleanups)
    # Verification handlers and AI readers must use the same disposable DB.
    os.environ["DATABASE_URL"] = fixture.dsn
    first = fixture.instance()
    control, alert = fixture.failure(first)
    issue = fixture.post("/issues", {"instance_control_id": control, "alert_id": alert})
    if issue.status_code != 201:
        raise RuntimeError("Could not create the browser's synthetic Issue")
    with fixture.factory() as db:
        db.execute("UPDATE workflow.issues SET status='resolved' WHERE id=%s", (issue.json["id"],))
    second = fixture.instance()
    fixture.app.config.update(**CONFIG, LOCAL_POSTGRES_DEMO=True,
                               LOCAL_POSTGRES_DEMO_EMAIL="admin@example.test", LOCAL_POSTGRES_DEMO_NAME="AI test member",
                               AI_PROVIDER_ADAPTER=CardFixtureProvider(), AI_READER=PostgresAIReader(fixture.factory),
                               AI_USAGE_STORE=PostgresUsageStore(fixture.factory))
    manifest = os.environ.get("AI_TEST_MANIFEST")
    if manifest:
        Path(manifest).write_text(json.dumps({"instance_id": first["id"], "second_instance_id": second["id"], "control_id": control, "database": fixture.name}), encoding="utf-8")
    fixture.app.run(host="127.0.0.1", port=5081, use_reloader=False)
