"""Synthetic 비서냥 scenario for local testing and integration tests.

The scenes follow the final-round deck: a leaver account past its deadline,
a WebLogic failure carrying an internal IP and host name next to its CVE, an
SSH fix waiting for retest, backup evidence about to expire and so on. All
names, addresses and records are synthetic.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any, Callable

ACTOR = "010001000001"
ACTOR_EMAIL = "eunseo@buddy-demo.test"
ACTOR_NAME = "육은서"
COLLEAGUE = "010001000002"
REVIEWER = "010000000002"
USERS = ((ACTOR, ACTOR_EMAIL, ACTOR_NAME), (COLLEAGUE, "seyoung@buddy-demo.test", "정세영"),
         (REVIEWER, "reviewer@buddy-demo.test", "홍석현"))
INSTANCE_NAME = "치뽀 채용관리 플랫폼(가상)"
WEBLOGIC_FINDING = ("Oracle WebLogic 10.3.6.0.0 결제 서버(10.0.3.15, chibbo-prod-db)가 CVE-2017-10271 패치 없이 "
                    "운영 중이에요. 이 서버는 관제 대상 목록에서도 빠져 있어요.")


def _id(prefix: str, number: int) -> str:
    return f"{prefix}{number:0{12 - len(prefix)}d}"


def ensure_users(connection) -> None:
    for user_id, email, name in USERS:
        connection.execute("""INSERT INTO iam.users (id, email, display_name, status) VALUES (%s, %s, %s, 'active')
            ON CONFLICT (id) DO UPDATE SET email = EXCLUDED.email, display_name = EXCLUDED.display_name, status = 'active'""",
                           (user_id, email, name))


def create_instance(connection_factory: Callable) -> str:
    from domain_service import execute
    from domain_store import Store
    store = Store(connection_factory=connection_factory)
    principal = {"actor_id": ACTOR, "roles": [], "instance_ids": [], "instance_roles": {}, "read_all": True}
    with store.transaction(write=True) as session:
        instance = execute(session, "createInstance", {}, {"name": INSTANCE_NAME, "type": "system", "owner_id": ACTOR}, principal, {})
    return instance["id"]


def _controls(connection, instance_id: str) -> dict[str, str]:
    rows = connection.execute("""SELECT cc.control_key, c.id FROM grc.instance_controls c
        JOIN catalog.common_controls cc ON cc.id = c.common_control_id WHERE c.instance_id = %s""", (instance_id,)).fetchall()
    return {row[0]: row[1] for row in rows}


def _revision(connection, control_id: str) -> int:
    common = connection.execute("SELECT common_control_id FROM grc.instance_controls WHERE id = %s", (control_id,)).fetchone()[0]
    row = connection.execute("""SELECT r.id FROM testing.test_definitions d JOIN testing.test_definition_revisions r ON r.test_definition_id = d.id
        WHERE d.common_control_id = %s AND d.status = 'active' ORDER BY r.revision_no DESC LIMIT 1""", (common,)).fetchone()
    if row:
        return row[0]
    definition = connection.execute("SELECT count(*) FROM testing.test_definitions").fetchone()[0] + 1
    definition_id = _id("1009", definition)
    connection.execute("""INSERT INTO testing.test_definitions (id, common_control_id, title) VALUES (%s, %s, %s)""",
                       (definition_id, common, "비서냥 데모 점검"))
    return connection.execute("""INSERT INTO testing.test_definition_revisions (test_definition_id, revision_no, description, method, pass_criteria)
        VALUES (%s, 1, '가상 데모 점검', 'manual', '기준 충족') RETURNING id""", (definition_id,)).fetchone()[0]


def seed_scenario(connection_factory: Callable, instance_id: str | None = None) -> dict[str, Any]:
    """Create the deck scenes. Returns the instance id and control ids by key."""
    with connection_factory() as connection:
        ensure_users(connection)
    instance_id = instance_id or create_instance(connection_factory)
    with connection_factory() as connection:
        now = connection.execute("SELECT now()").fetchone()[0]
        controls = _controls(connection, instance_id)
        wanted = ["IAM-C-03", "TVM-C-01", "SNS-C-01", "CON-C-07", "CON-C-02", "CON-C-03", "TVM-E-03", "IEM-C-07", "AST-C-07",
                  "AST-C-06", "IEM-C-01"]
        missing = [key for key in wanted if key not in controls]
        if missing:
            raise ValueError("Scenario controls missing from this instance: " + ", ".join(missing))
        connection.execute("UPDATE grc.instances SET owner_id = %s WHERE id = %s", (ACTOR, instance_id))
        connection.execute("UPDATE grc.instance_controls SET owner_id = %s WHERE instance_id = %s", (ACTOR, instance_id))
        connection.execute("UPDATE grc.instance_controls SET owner_id = %s WHERE id = %s", (COLLEAGUE, controls["IEM-C-07"]))
        run_number = [0]

        def run(key: str, status: str, days_ago: float, summary: str | None = None) -> str:
            run_number[0] += 1
            run_id = _id("20" + instance_id[-4:], run_number[0])
            connection.execute("""INSERT INTO testing.test_runs (id, instance_control_id, test_definition_revision_id, executed_by, status,
                finding_summary, started_at, completed_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                               (run_id, controls[key], _revision(connection, controls[key]), ACTOR, status, summary,
                                now - timedelta(days=days_ago, minutes=5), now - timedelta(days=days_ago)))
            return run_id

        def issue(key: str, alert_id: str, number: int, title: str, status: str, due_days: float, severity: str) -> str:
            issue_id = _id("40" + instance_id[-4:], number)
            connection.execute("""INSERT INTO workflow.issues (id, instance_control_id, source_test_run_id, title, description, status, owner_id,
                    opened_at, alert_id, severity, due_at, workstream, created_by, updated_by, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'remediation', %s, %s, %s)""",
                               (issue_id, controls[key], alert_id, title, "가상 데모 개선과제", status, ACTOR, now - timedelta(days=5),
                                alert_id, severity, now + timedelta(days=due_days), ACTOR, ACTOR, now - timedelta(days=1)))
            connection.execute("UPDATE workflow.verification_alerts SET resolution_state = 'resolved', resolution_id = %s WHERE id = %s",
                               (issue_id, alert_id))
            return issue_id

        # 1. Leaver accounts: the remediation deadline passed three days ago.
        leaver = run("IAM-C-03", "failed", 6, "퇴사자 계정 3개가 IAM에 활성 상태로 남아 있어요.")
        issue("IAM-C-03", leaver, 1, "퇴사자 계정 비활성화", "open", -3, "high")
        # 2. WebLogic: failed two days ago, nobody decided what to do yet.
        run("TVM-C-01", "failed", 2, WEBLOGIC_FINDING)
        # 3. SSH exposure: fixed and waiting for its retest, due tomorrow.
        ssh = run("SNS-C-01", "failed", 8, "보안그룹이 SSH(22) 포트를 0.0.0.0/0에 열어 두었어요.")
        ssh_issue = issue("SNS-C-01", ssh, 2, "SSH 포트 외부 개방 차단", "resolved", 10, "high")
        connection.execute("UPDATE workflow.verification_alerts SET retest_due_at = %s WHERE id = %s", (now + timedelta(days=1), ssh))
        # 4. Backup evidence expires in four days.
        asset = _id("1100" + instance_id[-4:], 1)[:12]
        version = _id("1200" + instance_id[-4:], 1)[:12]
        connection.execute("""INSERT INTO evidence.evidence_assets (id, asset_key, owner_instance_id, owner_id, title, source_type, classification)
            VALUES (%s, %s, %s, %s, '월간 백업 복구 테스트 결과', 'manual_upload', 'internal')""", (asset, "BUDDY-DEMO-" + instance_id, instance_id, ACTOR))
        connection.execute("""INSERT INTO evidence.evidence_versions (id, evidence_asset_id, version_no, storage_reference, content_status,
            submitted_by, valid_until) VALUES (%s, %s, 1, 'synthetic/backup-restore.pdf', 'available', %s, (now() AT TIME ZONE 'Asia/Seoul')::date + 4)""",
                           (version, asset, ACTOR))
        connection.execute("""INSERT INTO evidence.evidence_version_reviews (evidence_version_id, reviewer_id, decision) VALUES (%s, %s, 'accepted')""",
                           (version, REVIEWER))
        connection.execute("""INSERT INTO evidence.control_evidence_links (id, instance_control_id, evidence_asset_id, link_mode, purpose, linked_by)
            VALUES (%s, %s, %s, 'rolling', 'supporting', %s)""", (_id("1400" + instance_id[-4:], 1)[:12], controls["CON-C-07"], asset, ACTOR))
        # 5. Evidence request past its deadline.
        connection.execute("""INSERT INTO evidence.evidence_requests (id, instance_control_id, assignee_id, requested_by, title, due_at, state)
            VALUES (%s, %s, %s, %s, '분기 접근권한 검토 결과 제출', %s, 'open')""",
                           (_id("1300" + instance_id[-4:], 1)[:12], controls["CON-C-02"], ACTOR, REVIEWER, now - timedelta(days=2)))
        # 6. Issue in progress (manual retest), due in five days: ready to ask for a retest.
        backup = run("CON-C-03", "failed", 9, "백업 사본이 운영 계정과 같은 리전에만 보관되고 있어요.")
        issue("CON-C-03", backup, 3, "백업 사본 별도 리전 보관", "in_progress", 5, "medium")
        # 7. Judgment pending: the collector could not decide.
        run("TVM-E-03", "inconclusive", 3, "이미지 서명 검증 보고서를 찾지 못했어요.")
        # 8. A colleague's failure (visible in '전체' only).
        run("IEM-C-07", "failed", 1, "로그 보존 기간이 기준보다 짧아요.")
        # 9. Approved exception whose review comes up in six days.
        connection.execute("""INSERT INTO workflow.exceptions (id, instance_control_id, rationale, requested_by, status, expires_at, review_at,
            exception_type, residual_risk, updated_by) VALUES (%s, %s, '레거시 단말 교체 전까지 반납 현황을 수동 점검으로 대체', %s, 'active', %s, %s,
            'compensating_control', 'medium', %s)""",
                           (_id("5000" + instance_id[-4:], 1)[:12], controls["AST-C-07"], ACTOR, now + timedelta(days=60),
                            now + timedelta(days=6), ACTOR))
        # 10. History for the effect metric: failures that closed in three and five days.
        run("IEM-C-01", "failed", 20, "감사 로그 수집 누락")
        run("IEM-C-01", "passed", 17)
        run("AST-C-06", "failed", 40, "지원 종료 소프트웨어 조치 기록 누락")
        run("AST-C-06", "passed", 35)
        # 11. A review request addressed to the actor.
        connection.execute("""INSERT INTO workflow.notifications (recipient_id, kind, event_key, title, instance_name, control_name, href)
            VALUES (%s, 'evidence_review_needed', %s, '증적 검토가 필요해요 · 백업 정책 문서', %s, '백업 정책', %s)
            ON CONFLICT DO NOTHING""", (ACTOR, "buddy-demo-" + instance_id, INSTANCE_NAME, f"/evidence?evidence={asset}"))
    return {"instance_id": instance_id, "controls": {key: controls[key] for key in wanted}, "ssh_issue": ssh_issue}
