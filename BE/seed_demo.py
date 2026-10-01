"""Synthetic local fixtures. Not called by production startup or migrations."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from domain_service import event


def seed_demo(store):
    catalog = json.loads((Path(__file__).parent / "fixtures/local-catalog.json").read_text(encoding="utf-8"))
    at = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="microseconds").replace("+00:00", "Z")
    original = ["GOV-C-" + str(i).zfill(2) for i in range(1, 12)] + ["GOV-E-" + str(i).zfill(2) for i in range(1, 6)]
    extra = [c["control_key"] for c in catalog if c["control_key"] not in original]
    with store.transaction(write=True) as s:
        if s.one("SELECT id FROM grc_instances LIMIT 1"):
            return
        for i, name in enumerate(["로컬 개발자", "김대리", "박과장", "이과장"]):
            s.insert("grc_actors", {"id": str(100000000001 + i), "display_name": name})
        instance_types = json.loads((Path(__file__).parent / "fixtures/local-control-instance-types.json").read_text(encoding="utf-8"))
        for cc in catalog:
            s.insert("grc_common_controls", {**cc, "status": "published"})
            for instance_type in instance_types.get(cc["control_key"], []):
                s.insert("grc_common_control_instance_types", dict(common_control_id=cc["id"], instance_type=instance_type))
        scopes = [("고객 서비스 A", "service"), ("해외 법인 C", "legal_entity"),
                  ("본사 보안 플랫폼", "system"), ("AWS 운영 플랫폼", "system")]
        for index, (name, kind) in enumerate(scopes):
            scope_id = "030001" + str(index + 1).zfill(6)
            s.insert("grc_instances", dict(id=scope_id, name=name, type=kind, parent_id=None,
                     owner_id="100000000001", status="active", provisioned_count=len(catalog), created_at=at, created_by="100000000001"))
            for cc_index, cc in enumerate(catalog):
                code = cc["control_key"]
                sequence = index * len(original) + original.index(code) + 1 if code in original else 4 * len(original) + index * len(extra) + extra.index(code) + 1
                ic_id = "090001" + str(sequence).zfill(6)
                s.insert("grc_instance_controls", dict(id=ic_id, instance_id=scope_id, common_control_id=cc["id"], owner_id="100000000001", created_at=at))
                if cc_index % 7 == 0:
                    continue
                judgment = "failed" if cc_index % 5 == 1 else "passed"
                test_id = str(200000000000 + index * 10000 + cc_index + 1)
                s.insert("grc_test_results", dict(id=test_id, instance_control_id=ic_id, judgment=judgment, tested_at=at, priority=1 + cc_index % 5))
                if judgment == "failed":
                    s.insert("grc_verification_alerts", dict(id=str(300000000000 + index * 10000 + cc_index + 1),
                        instance_control_id=ic_id, source_type="test_run", source_id=test_id,
                        source_reference="DEMO-TEST-" + test_id, title=cc["title"],
                        finding_summary="로컬 검증용 Fail입니다. 실제 운영 시험 결과가 아닙니다.", detected_at=at,
                        reported_by="100000000001", retest_due_at=None, resolution_state="open", resolution_id=None))
                    event(s, ic_id, "test_completed", "test_run", test_id, "로컬 예시 시험 Fail", {"actor_id": "100000000001"})
