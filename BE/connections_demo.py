"""연동 설정 local demo: answers in place of the real systems so the screen can be tried on a laptop.

Used only by ``buddy_local.py``. Nothing here touches the network or AWS. Every answer is
fixed and says so ("데모"):

- ``*.buddy-demo.test`` hosts act as NetBox, Wazuh and Dependency-Track. The demo tokens
  in ``DEMO_SECRETS`` work; anything else gets 401 like the real thing.
- api.github.com, login.microsoftonline.com, graph.microsoft.com and the Drive API answer
  only demo tokens (``ghp_demo…``, ``demo-entra-…``). Other hosts fail as "주소를 찾지 못했어요".
- AWS clients answer from fixed data. Without the one-click role the runtime role cannot
  read CloudTrail or logs (as in the real deployment); with a GapZer0Collector role and an
  External ID everything reads.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import parse_qs, urlsplit

from gapzero.connections.http import HttpRequest, HttpResponse, ProbeError

ACCOUNT = "123456789012"
TENANT = "6f1d2c3b-4a5e-4f60-8a7b-9c0d1e2f3a4b"
DEMO_SECRETS = {
    "netbox": "nbt_demo_0123456789abcdef", "wazuh": "demo-wazuh-password", "dtrack": "odt_demo_0123456789abcdef",
    "github": "ghp_demo", "entra": "demo-entra-", "thingsboard": "tb_demo_0123456789",
}
ENVIRON = {"AWS_REGION": "ap-northeast-2", "EVIDENCE_BUCKET": "gapzero-demo-evidence",
           "GAPZERO_RUNTIME_ROLE_ARN": f"arn:aws:iam::{ACCOUNT}:role/gapzero-ec2-runtime"}
SEED = {
    "security": {
        "GITHUB_TOKEN": "ghp_demo_seeded_token_7f3a", "GITHUB_OWNER": "buddy-demo",
        "GOOGLE_DRIVE_EVIDENCE_FOLDER_ID": "1DemoEvidenceFolder0001",
        "NETBOX_API_URL": "https://netbox.buddy-demo.test",
        "CONTINUITY_RPO_HOURS": "24",
    },
    "wazuh": {
        "WAZUH_API_URL": "https://wazuh.buddy-demo.test:55000", "WAZUH_API_USERNAME": "gapzero-reader",
        "WAZUH_API_PASSWORD": "demo-wazuh-password", "WAZUH_INDEXER_URL": "https://wazuh.buddy-demo.test:9200",
        "WAZUH_INDEXER_USERNAME": "gapzero-reader", "WAZUH_INDEXER_PASSWORD": "demo-wazuh-password",
    },
}


def resolve(host: str) -> list[str]:
    if host.endswith(".buddy-demo.test"):
        return ["10.20.0.10"]
    return {"api.github.com": ["140.82.112.6"], "www.googleapis.com": ["142.250.0.10"], "graph.microsoft.com": ["20.190.0.10"]}.get(host, [])


def _json(status: int, body: Any) -> HttpResponse:
    return HttpResponse(status, json.dumps(body, ensure_ascii=False).encode(), {"Content-Type": "application/json"})


def _auth(request: HttpRequest) -> str:
    return {key.lower(): value for key, value in request.headers.items()}.get("authorization", "")


def transport(request: HttpRequest) -> HttpResponse:  # noqa: C901 - one branch per demo system
    parts = urlsplit(request.url)
    host, path, query = parts.hostname or "", parts.path, parse_qs(parts.query)
    auth = _auth(request)
    if host == "netbox.buddy-demo.test":
        if not auth.endswith(DEMO_SECRETS["netbox"]):
            return _json(403 if auth else 401, {"detail": "Invalid token"})
        if path == "/api/status/":
            return _json(200, {"netbox-version": "4.1 (데모)"})
        contexts = [{"id": 7, "name": "운영망 기준선 2026-10", "is_active": True}, {"id": 8, "name": "개발망 기준선", "is_active": True},
                    {"id": 3, "name": "옛 기준선", "is_active": False}]
        if path == "/api/extras/config-contexts/":
            return _json(200, {"count": 3, "results": contexts})
        if path.startswith("/api/extras/config-contexts/"):
            found = next((item for item in contexts if path.rstrip("/").endswith(f"/{item['id']}")), None)
            return _json(200, found) if found else _json(404, {"detail": "Not found."})
        if path == "/api/tenancy/tenants/":
            return _json(200, {"results": [{"slug": "chibbo", "name": "치뽀 운영"}, {"slug": "lab", "name": "실습실"}]})
        return _json(404, {})
    if host == "wazuh.buddy-demo.test":
        if parts.port == 55000 and path == "/security/user/authenticate":
            import base64

            ok = auth == "Basic " + base64.b64encode(f"gapzero-reader:{DEMO_SECRETS['wazuh']}".encode()).decode()
            return _json(200, {"data": {"token": "demo-wazuh-jwt"}}) if ok else _json(401, {"title": "Unauthorized"})
        if parts.port == 55000 and path == "/agents":
            return _json(200 if auth == "Bearer demo-wazuh-jwt" else 401, {"data": {"affected_items": [{"id": "001"}]}})
        if parts.port == 9200 and path == "/wazuh-alerts-*/_search":
            import base64

            ok = auth == "Basic " + base64.b64encode(f"gapzero-reader:{DEMO_SECRETS['wazuh']}".encode()).decode()
            return _json(200, {"hits": {"total": {"value": 0, "relation": "eq"}, "hits": []}}) if ok else _json(401, {})
        return _json(404, {})
    if host == "dtrack.buddy-demo.test":
        if path == "/api/version":
            return _json(200, {"version": "4.12 (데모)"})
        key = {k.lower(): v for k, v in request.headers.items()}.get("x-api-key", "")
        if key != DEMO_SECRETS["dtrack"]:
            return _json(401, {})
        projects = [{"uuid": "3b1f2c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d", "name": "chibbo-web", "version": "2026.10"},
                    {"uuid": "9a8b7c6d-5e4f-4a3b-8c2d-1e0f9a8b7c6d", "name": "chibbo-api", "version": "2026.10"}]
        if path == "/api/v1/project":
            return _json(200, projects)
        if path.startswith("/api/v1/project/"):
            found = next((item for item in projects if path.endswith(item["uuid"])), None)
            return _json(200, found) if found else _json(404, {})
        return _json(404, {})
    if host == "api.github.com":
        if not auth.startswith("Bearer " + DEMO_SECRETS["github"]):
            return _json(401, {"message": "Bad credentials"})
        if path == "/user":
            return _json(200, {"login": "eunseo-demo"})
        if path == "/user/orgs":
            return _json(200, [{"login": "buddy-demo"}])
        if path == "/user/repos":
            return _json(200, [{"name": "chibbo-web", "full_name": "buddy-demo/chibbo-web", "private": False, "owner": {"login": "buddy-demo"}},
                               {"name": "chibbo-infra", "full_name": "buddy-demo/chibbo-infra", "private": True, "owner": {"login": "buddy-demo"}},
                               {"name": "notes", "full_name": "eunseo-demo/notes", "private": False, "owner": {"login": "eunseo-demo"}}])
        if path == "/repos/buddy-demo/chibbo-infra/branches/main/protection":
            return _json(403, {"message": "Upgrade to GitHub Pro or make this repository public to enable this feature."})
        if path.startswith("/repos/buddy-demo/chibbo-") and path.endswith("/protection"):
            return _json(403, {"message": "Resource not accessible by personal access token"})
        if path.startswith("/repos/buddy-demo/chibbo-"):
            return _json(200, {"full_name": path[len("/repos/"):], "default_branch": "main"})
        if path == "/orgs/buddy-demo/members":
            return _json(200, [{"login": "eunseo-demo"}])
        return _json(404, {"message": "Not Found"})
    if host == "login.microsoftonline.com":
        if path.endswith("/v2.0/.well-known/openid-configuration"):
            domain = path.split("/")[1]
            if domain == "buddy-demo.test":
                return _json(200, {"issuer": f"https://login.microsoftonline.com/{TENANT}/v2.0"})
            return _json(400, {"error": "invalid_tenant"})
        if path.endswith("/oauth2/v2.0/token"):
            form = parse_qs((request.body or b"").decode())
            if path.split("/")[1] != TENANT:
                return _json(400, {"error": "invalid_request", "error_codes": [90002]})
            if not (form.get("client_secret") or [""])[0].startswith(DEMO_SECRETS["entra"]):
                return _json(401, {"error": "invalid_client", "error_codes": [7000215]})
            return _json(200, {"access_token": "demo-graph-token", "expires_in": 3600})
    if host == "graph.microsoft.com":
        if auth != "Bearer demo-graph-token":
            return _json(401, {})
        if path.startswith("/v1.0/reports/authenticationMethods"):
            return _json(403, {"error": {"code": "Authorization_RequestDenied"}})
        return _json(200, {"value": []})
    if host == "management.azure.com":
        if auth != "Bearer demo-graph-token":
            return _json(401, {})
        if path == "/subscriptions":
            return _json(200, {"value": [{"subscriptionId": "11111111-2222-4333-8444-555555555555", "displayName": "치뽀 구독(데모)"}]})
        if path.endswith("/providers/Microsoft.RecoveryServices/vaults"):
            return _json(200, {"value": [{"id": "/subscriptions/11111111-2222-4333-8444-555555555555/resourceGroups/rg-backup/providers/"
                                                "Microsoft.RecoveryServices/vaults/chibbo-vault", "name": "chibbo-vault"}]})
        return _json(200, {"name": "chibbo-vault"})
    if host == "www.googleapis.com" and path == "/drive/v3/files":
        if auth != "Bearer demo-google-token":
            return _json(401, {})
        q = (query.get("q") or [""])[0]
        if "1DemoEvidenceFolder0001" in q:
            return _json(200, {"files": [{"id": "f1", "name": "정보보호 이벤트 기록 2026-10.xlsx", "mimeType": "application/vnd.ms-excel"}]})
        from gapzero.connections.probes import expected_ledgers

        files = [{"id": f"l{index}", "name": local, "mimeType": "application/vnd.ms-excel"}
                 for index, (_, local, _) in enumerate(expected_ledgers()) if index % 6]  # some ledgers are missing on purpose
        return _json(200, {"files": files})
    if host == "api.securityscorecards.dev":
        return _json(200, {"score": 6.4}) if "chibbo-web" in path else _json(404, {})
    if host == "api.opensourcemalware.com":
        return _json(200, {"malicious": False}) if auth.startswith("Bearer osm_demo") else _json(401, {})
    if host == "things.buddy-demo.test":
        ok = {k.lower(): v for k, v in request.headers.items()}.get("x-authorization", "") == f"ApiKey {DEMO_SECRETS['thingsboard']}"
        if path.startswith("/api/plugins/telemetry/DEVICE/"):
            if not ok:
                return _json(401, {})
            return _json(200, {"doorState": [{"ts": 1, "value": "locked"}]}) if "/tb-door-1/" in path else _json(404, {})
        return _json(200 if ok else 401, {"email": "reader@buddy-demo.test"})
    raise ProbeError("dns", "주소의 이름을 찾지 못했어요.")


def google_token() -> str:
    return "demo-google-token"


class DemoClientError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.response = {"Error": {"Code": code}}


class _Client:
    def __init__(self, service: str, assumed: bool):
        self.service, self.assumed = service, assumed

    def _deny(self) -> None:
        raise DemoClientError("AccessDenied")

    def __getattr__(self, name: str) -> Any:
        now = datetime.now(timezone.utc)
        answers: dict[tuple[str, str], Any] = {
            ("sts", "get_caller_identity"): {"Account": ACCOUNT, "Arn": f"arn:aws:sts::{ACCOUNT}:assumed-role/gapzero-ec2-runtime/i-demo"},
            ("ec2", "describe_security_groups"): {"SecurityGroups": []},
            ("ec2", "describe_regions"): {"Regions": [{"RegionName": name} for name in ("ap-northeast-2", "ap-northeast-1", "us-east-1", "us-west-2")]},
            ("s3", "list_buckets"): {"Buckets": []},
            ("s3", "list_objects_v2"): {"Contents": [{"Key": "exports/prowler/chibbo/latest.ocsf.json", "LastModified": now - timedelta(hours=5)}]},
            ("s3", "head_object"): {"LastModified": now - timedelta(hours=30)},
            ("iam", "get_account_summary"): {"SummaryMap": {}},
            ("cloudtrail", "describe_trails"): {"trailList": []},
            ("logs", "describe_log_groups"): {"logGroups": [{"logGroupName": "/aws/vpc/flow-logs/chibbo"}, {"logGroupName": "/aws/lambda/report"}]},
            ("backup", "list_protected_resources"): {"Results": [
                {"ResourceArn": f"arn:aws:rds:ap-northeast-2:{ACCOUNT}:db:chibbo-db", "ResourceType": "RDS"},
                {"ResourceArn": f"arn:aws:ec2:ap-northeast-2:{ACCOUNT}:volume/vol-0demo", "ResourceType": "EBS"}]},
            ("backup", "list_backup_jobs"): {"BackupJobs": []},
        }

        def call(**kwargs: Any) -> Any:
            if self.service == "sts" and name == "assume_role":
                if not kwargs.get("RoleArn", "").endswith(":role/GapZer0Collector") or not str(kwargs.get("ExternalId", "")).startswith("gz-"):
                    self._deny()
                return {"Credentials": {"AccessKeyId": "ASIADEMO", "SecretAccessKey": "demo", "SessionToken": "demo"}}
            if not self.assumed and (self.service, name) in {("cloudtrail", "describe_trails"), ("logs", "describe_log_groups"),
                                                              ("ec2", "describe_regions")}:
                self._deny()
            if (self.service, name) not in answers:
                self._deny()
            return answers[(self.service, name)]

        return call


def aws_factory(service: str, region: str, **credentials: str) -> Any:
    return _Client(service, assumed=bool(credentials))
