"""Loopback-only fixture server for manually reviewing Test & Review UI tests.

This is test code, not a product connector or demo-data seed.  It serves a
stable verification response without reaching AWS, Microsoft Graph, GitHub, or
Wazuh.  Run it only with the matching test frontend origin.
"""

from __future__ import annotations

from flask import Flask, jsonify


INSTANCE_CONTROL_ID = "090001000901"
INSTANCE_ID = "030001000901"


def observation(source: str, target: str, reference: str, judgment: str, summary: str) -> dict[str, str]:
    return {
        "source": source,
        "target": target,
        "reference": reference,
        "observed_at": "2026-09-30T04:30:00Z",
        "judgment": judgment,
        "summary": summary,
    }


IDENTITY = {
    "id": INSTANCE_CONTROL_ID,
    "instance_id": INSTANCE_ID,
    "common_control_id": "080001000901",
    "owner_id": "010001000001",
    "instance": {"id": INSTANCE_ID, "name": "Test & Review fixture scope", "type": "system"},
    "common_control": {
        "id": "080001000901",
        "control_key": "SCF-C-01",
        "title": "Secure configuration: AWS S3",
        "domain": "Secure configuration",
    },
}


VERIFICATION = {
    "instance_control_id": INSTANCE_CONTROL_ID,
    "definition": {
        "description": "테스트 전용 실제 연동 화면 fixture입니다.",
        "method": "자동 API 조회",
        "sample": "연결된 대상 전체",
        "pass_criteria": "통제 기준을 충족해야 합니다.",
    },
    "cycle": {
        "evidence_total": 1,
        "passed_count": 1,
        "failed_count": 0,
        "inconclusive_count": 0,
        "status": "operating",
        "latest_tested_at": "2026-09-29T00:00:00Z",
        "next_test_at": "2026-10-29T00:00:00Z",
    },
    "evidence_results": [
        {
            "evidence_version_id": "160001000901",
            "evidence_reference": "fixture-evidence-v1.json",
            "evidence_title": "Fixture saved test result",
            "submitted_by": {"id": "010001000001", "display_name": "Test fixture"},
            "tested_at": "2026-09-29T00:00:00Z",
            "judgment": "passed",
            "finding_summary": "테스트 전용 저장된 시험 결과입니다.",
            "retest_due_at": None,
        }
    ],
    "live_observations": [
        observation("AWS S3 API", "fixture-secure-bucket", "s3://fixture-secure-bucket", "passed", "공개 접근 차단과 기본 암호화가 적용되었습니다."),
        observation("AWS EC2 Security Groups", "fixture-web-sg", "ec2:security-group/sg-fixture", "failed", "인터넷 전체에 관리 포트가 열려 있습니다."),
        observation("AWS IAM Credential Report", "fixture-admin", "iam:GetCredentialReport", "passed", "MFA가 활성화되었습니다."),
        observation("Microsoft Graph", "fixture-admin@example.test", "/applications/fixture-app", "inconclusive", "읽기 권한 또는 토큰이 유효하지 않습니다."),
        observation("GitHub REST API", "fixture-owner/fixture-repository:main", "https://api.github.com/repos/fixture-owner/fixture-repository/branches/main/protection", "passed", "기본 브랜치 보호가 적용되어 있습니다."),
        observation("GitHub Actions", "fixture release workflow", "https://github.com/fixture-owner/fixture-repository/actions/runs/42", "failed", "최근 워크플로가 실패했습니다."),
        observation("Wazuh API", "fixture-wazuh-agent", "wazuh:agent/901", "inconclusive", "Wazuh API 연결을 완료하지 못했습니다."),
    ],
}


# The local UI build uses live API mode.  This test-only record mirrors the
# artifact written by the snapshot worker, so /evidence can be visually checked
# without adding demo rows to the product database.
EVIDENCE_ASSET_ID = "110001000901"
EVIDENCE_VERSION_ID = "120001000901"
SNAPSHOT_AT = "2026-09-29T00:00:00Z"
SNAPSHOT_VERSION = {
    "id": EVIDENCE_VERSION_ID,
    "version_no": 1,
    "review_status": "pending_review",
    "validity_status": "no_expiry",
    "expires_at": None,
    "submitted_at": SNAPSHOT_AT,
    "submitted_by": {"id": "010000000000", "display_name": "GapZer0 scheduled worker"},
}
EVIDENCE_ITEM = {
    "id": EVIDENCE_ASSET_ID,
    "created_at": SNAPSHOT_AT,
    "created_by": "010000000000",
    "updated_at": SNAPSHOT_AT,
    "updated_by": "010000000000",
    "record_version": 1,
    "asset_key": "LIVE-VERIFICATION-090001000901",
    "title": "SCF-C-01 자동 Test & Review 스냅샷",
    "media_type": "application/json",
    "source_type": "connector",
    "connector": None,
    "owner_id": "010000000000",
    "owner_instance": {"id": INSTANCE_ID, "name": "Test & Review fixture scope", "type": "system"},
    "classification": "internal",
    "retention_policy_id": None,
    "status": "active",
    "latest_version_id": EVIDENCE_VERSION_ID,
    "usable_version_id": None,
    "active_usage_count": 1,
    "latest_version": SNAPSHOT_VERSION,
    "usable_version": None,
}
EVIDENCE_DETAIL = {
    **EVIDENCE_ITEM,
    "versions": [{
        **SNAPSHOT_VERSION,
        "evidence_asset_id": EVIDENCE_ASSET_ID,
        "source_type": "connector",
        "connector": None,
        "file_name": "live-verification-SCF-C-01-20260929T000000Z.json",
        "size_bytes": 1842,
        "digest": "sha256:" + "9" * 64,
        "content_status": "available",
        "storage_state": "stored",
        "original_url": None,
        "source_generated_at": SNAPSHOT_AT,
        "collected_at": SNAPSHOT_AT,
        "coverage": None,
        "reviewer": None,
        "reviewed_by": None,
        "reviewed_at": None,
        "review_comment": None,
    }],
    "usages": [{
        "evidence_link_id": "140001000901",
        "instance_control_id": INSTANCE_CONTROL_ID,
        "instance": {"id": INSTANCE_ID, "name": "Test & Review fixture scope", "type": "system"},
        "common_control": {"id": IDENTITY["common_control_id"], "control_key": "SCF-C-01", "title": "Secure configuration: AWS S3", "domain": "Secure configuration"},
        "link_mode": "rolling",
        "linked_at": SNAPSHOT_AT,
    }],
}


app = Flask(__name__)


@app.get("/api/v1/instance-controls/<instance_control_id>")
def get_instance_control(instance_control_id: str):
    return jsonify(IDENTITY if instance_control_id == INSTANCE_CONTROL_ID else {"detail": "Not found"}), 200 if instance_control_id == INSTANCE_CONTROL_ID else 404


@app.get("/api/v1/instance-controls/<instance_control_id>/verification")
def get_verification(instance_control_id: str):
    return jsonify(VERIFICATION if instance_control_id == INSTANCE_CONTROL_ID else {"detail": "Not found"}), 200 if instance_control_id == INSTANCE_CONTROL_ID else 404


@app.get("/api/v1/evidence")
def list_evidence():
    return jsonify({"data": [EVIDENCE_ITEM], "page": {"next_cursor": None, "limit": 50, "total_estimate": 1}})


@app.get("/api/v1/evidence/summary")
def evidence_summary():
    return jsonify({"as_of": "2026-09-30T00:00:00Z", "pending_review": 1, "expiring_within_7_days": 0, "overdue_requests": 0, "due_requests": 0, "approved_evidence": 0})


@app.get("/api/v1/evidence/<evidence_id>")
def get_evidence(evidence_id: str):
    return jsonify(EVIDENCE_DETAIL if evidence_id == EVIDENCE_ASSET_ID else {"detail": "Not found"}), 200 if evidence_id == EVIDENCE_ASSET_ID else 404


@app.get("/api/v1/evidence-requests")
def list_evidence_requests():
    return jsonify({"data": [], "page": {"next_cursor": None, "limit": 100, "total_estimate": 0}})


@app.get("/api/v1/instances/<instance_id>/instance-controls")
def list_instance_controls(instance_id: str):
    if instance_id != INSTANCE_ID:
        return jsonify({"detail": "Not found"}), 404
    return jsonify({"data": [], "page": {"limit": 100, "next_cursor": None}})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)
