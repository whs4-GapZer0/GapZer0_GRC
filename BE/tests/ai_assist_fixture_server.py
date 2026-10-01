"""Browser QA only: disposable loopback DB, fake provider, no paid API calls."""
import atexit
import json
from pathlib import Path

import test_framework_repository as pg
from test_ai_assist import CONFIG, FakeProvider
from gapzero.ai_assist.repository import PostgresAIReader
from gapzero.ai_assist.usage import PostgresUsageStore


if __name__ == "__main__":
    fixture = pg.PostgresCatalogTest()
    fixture.setUp()
    atexit.register(fixture.doCleanups)
    first = fixture.instance()
    control, _ = fixture.failure(first)
    second = fixture.instance()
    fixture.app.config.update(**CONFIG, LOCAL_POSTGRES_DEMO=True,
                               LOCAL_POSTGRES_DEMO_EMAIL="admin@example.test", LOCAL_POSTGRES_DEMO_NAME="AI test member",
                               AI_PROVIDER_ADAPTER=FakeProvider(), AI_READER=PostgresAIReader(fixture.factory),
                               AI_USAGE_STORE=PostgresUsageStore(fixture.factory))
    import os
    manifest = os.environ.get("AI_TEST_MANIFEST")
    if manifest:
        Path(manifest).write_text(json.dumps({"instance_id": first["id"], "second_instance_id": second["id"], "control_id": control, "database": fixture.name}), encoding="utf-8")
    fixture.app.run(host="127.0.0.1", port=5081, use_reloader=False)
