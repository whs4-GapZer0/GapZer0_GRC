#!/usr/bin/env bash
# Export exactly one completed Greenbone GMP XML report to GapZer0 evidence.
#
# GREENBONE_TASK_ID (preferred) selects the approved task; every run exports
# that task's most recent *completed* report, so a re-scan is picked up
# without editing the secret.  GREENBONE_REPORT_ID pins one report instead and
# is used only when no task is configured.
#
# This is run on the private Greenbone EC2 instance, next to the Docker Compose
# stack.  It deliberately never opens a GMP listener or starts a scan.  The
# only remote write is the immutable report object and, after that succeeds,
# the small latest.json pointer in the private evidence bucket.
set -euo pipefail

readonly EXPORTER_NAME='gapzero-greenbone-exporter'
readonly XML_REPORT_FORMAT_ID='a994b278-1f62-11e1-96ac-406186ea4fc5'

readonly AWS_REGION="${AWS_REGION:?AWS_REGION is required}"
readonly EVIDENCE_BUCKET="${EVIDENCE_BUCKET:?EVIDENCE_BUCKET is required}"
readonly CONNECTOR_SECRET_ID="${CONNECTOR_SECRET_ID:-gapzero/security-connectors}"
readonly GREENBONE_COMPOSE_FILE="${GREENBONE_COMPOSE_FILE:-/opt/greenbone/compose.yaml}"
readonly STATE_DIRECTORY="${STATE_DIRECTORY:-/var/lib/greenbone-export}"
readonly REPUBLISH_AFTER_MINUTES="${REPUBLISH_AFTER_MINUTES:-360}"

fail() {
  printf '%s: %s\n' "$EXPORTER_NAME" "$*" >&2
  exit 1
}

command -v aws >/dev/null || fail 'aws CLI is not installed'
command -v docker >/dev/null || fail 'docker is not installed'
command -v python3 >/dev/null || fail 'python3 is not installed'
test -r "$GREENBONE_COMPOSE_FILE" || fail "compose file is not readable: $GREENBONE_COMPOSE_FILE"

install -d -m 700 "$STATE_DIRECTORY"
work_directory="$(mktemp -d "$STATE_DIRECTORY/export.XXXXXXXX")"
trap 'rm -rf "$work_directory"' EXIT

config_file="$work_directory/gvm-tools.conf"
selector_file="$work_directory/selector"
task_response_file="$work_directory/greenbone-task-response.xml"
report_response_file="$work_directory/greenbone-report-response.xml"
manifest_file="$work_directory/latest.json"

# Keep GMP credentials out of process arguments, systemd environment, and
# shell tracing.  The temporary config is in a root-only directory; the file
# itself is readable by the short-lived gvm-tools container only via its bind
# mount.  It is removed by the trap above.
aws secretsmanager get-secret-value \
  --region "$AWS_REGION" \
  --secret-id "$CONNECTOR_SECRET_ID" \
  --query SecretString \
  --output text \
  | python3 -c '
import json
import re
import sys
from pathlib import Path

config_path = Path(sys.argv[1])
selector_path = Path(sys.argv[2])
try:
    secret = json.load(sys.stdin)
except json.JSONDecodeError as error:
    raise SystemExit(f"connector secret is not valid JSON: {error}")
if not isinstance(secret, dict):
    raise SystemExit("connector secret must be a JSON object")

uuid = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}")
values = {}
for key in ("GREENBONE_GMP_USERNAME", "GREENBONE_GMP_PASSWORD"):
    value = secret.get(key)
    if not isinstance(value, str) or not value.strip():
        raise SystemExit(f"connector secret is missing {key}")
    values[key] = value.strip()

selector = None
for key, kind in (("GREENBONE_TASK_ID", "task"), ("GREENBONE_REPORT_ID", "report")):
    value = secret.get(key)
    if isinstance(value, str) and value.strip():
        if not uuid.fullmatch(value.strip()):
            raise SystemExit(f"{key} must be a UUID")
        selector = f"{kind} {value.strip()}"
        break
if selector is None:
    raise SystemExit("connector secret is missing GREENBONE_TASK_ID (or GREENBONE_REPORT_ID)")

# ConfigParser accepts an INI file.  Values must not contain newlines because
# gvm-tools has no separate secret-file option for GMP passwords.
for key, value in values.items():
    if "\n" in value or "\r" in value:
        raise SystemExit(f"{key} must not contain a newline")

# Plain variables: this program is inside a single-quoted shell string, and a
# backslash-escaped quote is not valid inside an f-string expression.
username = values["GREENBONE_GMP_USERNAME"]
password = values["GREENBONE_GMP_PASSWORD"]
config_path.write_text(
    "[gmp]\n"
    f"username={username}\n"
    f"password={password}\n\n"
    "[unixsocket]\n"
    "socketpath=/run/gvmd/gvmd.sock\n",
    encoding="utf-8",
)
# The containing directory is mode 0700.  The gvm-tools image can be a
# non-root user, so it needs read permission on the individually bind-mounted
# file; no host user can traverse the containing directory.
config_path.chmod(0o644)
selector_path.write_text(selector + "\n", encoding="ascii")
selector_path.chmod(0o600)
' "$config_file" "$selector_file"

gmp() {
  docker compose -f "$GREENBONE_COMPOSE_FILE" run --rm -T --no-deps \
    --volume "$config_file:/run/secrets/gvm-tools.conf:ro" \
    gvm-tools \
    gvm-cli -c /run/secrets/gvm-tools.conf socket --pretty --xml "$1"
}

read -r selector_kind selector_id <"$selector_file"
task_id=''
if [[ "$selector_kind" == task ]]; then
  task_id="$selector_id"
  # last_report is the task's newest report that reached Done; a scan that is
  # still running is reported separately as current_report and is ignored.
  gmp "<get_tasks task_id=\"$task_id\" details=\"0\"/>" >"$task_response_file"
  report_id="$(python3 -c '
import sys
import xml.etree.ElementTree as ET

try:
    root = ET.parse(sys.argv[1]).getroot()
except (ET.ParseError, OSError) as error:
    raise SystemExit(f"GMP did not return parseable task XML: {error}")
if root.tag != "get_tasks_response" or root.get("status") != "200":
    detail = root.get("status_text") or root.get("status")
    raise SystemExit(f"GMP get_tasks was not successful: {detail}")
task = root.find("task")
if task is None or task.get("id") != sys.argv[2]:
    raise SystemExit("GMP response does not contain the requested task")
report = task.find("last_report/report")
if report is None or not report.get("id"):
    raise SystemExit("Greenbone task has no completed report yet")
print(report.get("id"))
' "$task_response_file" "$task_id")"
else
  report_id="$selector_id"
fi

# gvm-tools is supplied by the official Greenbone Docker Compose stack.  GMP
# returns XML; the canonical built-in XML report format avoids lossy PDF/CSV
# conversion and is the format consumed by the evidence collector.
#
# Without details="1" GMP returns only the report summary (no <result>
# elements), and without ignore_pagination="1" it applies the default
# rows=10 page.  The explicit filter pins Greenbone's default reporting
# threshold (QoD >= 70, no overrides) so the evidence does not change when a
# user edits their GSA default filter.
readonly REPORT_FILTER='apply_overrides=0 min_qod=70 sort-reverse=severity'
report_request="<get_reports report_id=\"$report_id\" format_id=\"$XML_REPORT_FORMAT_ID\" details=\"1\" ignore_pagination=\"1\" filter=\"$REPORT_FILTER\"/>"
gmp "$report_request" >"$report_response_file"

report_sha256="$(sha256sum "$report_response_file" | awk '{print $1}')"
# The evidence bucket expires every exports/ object after one day.  Skip
# identical uploads, but re-publish an unchanged report periodically so the
# latest.json pointer and its report never age out of the bucket.
last_export_file="$STATE_DIRECTORY/last-exported-sha256"
if [[ -r "$last_export_file" && "$(<"$last_export_file")" == "$report_id:$report_sha256" ]] \
  && [[ -n "$(find "$last_export_file" -mmin "-$REPUBLISH_AFTER_MINUTES" -print -quit)" ]]; then
  printf '%s: report %s unchanged and recently published; nothing to do\n' "$EXPORTER_NAME" "$report_id"
  exit 0
fi
report_bytes="$(wc -c < "$report_response_file" | tr -d '[:space:]')"
exported_at="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
object_timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
object_key="exports/greenbone/reports/$report_id/$object_timestamp-$report_sha256.xml"

# A report without scan_end is still running/incomplete.  Validate GMP's
# success response and completion evidence before writing either S3 object.
python3 -c '
import json
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

response_path = Path(sys.argv[1])
manifest_path = Path(sys.argv[2])
report_id = sys.argv[3]
object_key = sys.argv[4]
sha256 = sys.argv[5]
size = int(sys.argv[6])
exported_at = sys.argv[7]
format_id = sys.argv[8]
task_id = sys.argv[9]

try:
    root = ET.parse(response_path).getroot()
except (ET.ParseError, OSError) as error:
    raise SystemExit(f"GMP did not return parseable XML: {error}")
if root.tag != "get_reports_response" or root.get("status") != "200":
    raise SystemExit("GMP get_reports was not successful")
report = root.find("report")
if report is None or report.get("id") != report_id:
    raise SystemExit("GMP response does not contain the requested report")
# GMP nests the report body: <get_reports_response><report id><report id>.
details = report.find("report")
if details is None:
    raise SystemExit("GMP response has no report body")
if (details.findtext("scan_run_status") or "").strip() != "Done":
    raise SystemExit("Greenbone report scan_run_status is not Done; it is not completed")
completed_at = (details.findtext("scan_end") or "").strip()
if not completed_at:
    raise SystemExit("Greenbone report has no scan_end; it is not completed")
if details.find("results") is None:
    raise SystemExit("GMP response has no result details; request details=1")

manifest = {
    "schema_version": 1,
    "source": "greenbone-gmp",
    "report_id": report_id,
    "report_format_id": format_id,
    "gmp_response_status": root.get("status"),
    "completed_at": completed_at,
    "exported_at": exported_at,
    "object_key": object_key,
    "content_type": "application/xml",
    "bytes": size,
    "sha256": sha256,
}
if task_id:
    manifest["task_id"] = task_id
manifest_path.write_text(json.dumps(manifest, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
' "$report_response_file" "$manifest_file" "$report_id" "$object_key" "$report_sha256" "$report_bytes" "$exported_at" "$XML_REPORT_FORMAT_ID" "$task_id"

# Publish the immutable report first.  latest.json is the commit point: the
# backend never sees a pointer to an object whose upload did not complete.
aws s3 cp "$report_response_file" "s3://$EVIDENCE_BUCKET/$object_key" \
  --region "$AWS_REGION" \
  --only-show-errors \
  --content-type application/xml \
  --metadata "source=greenbone-gmp,report-id=$report_id,sha256=$report_sha256"
aws s3 cp "$manifest_file" "s3://$EVIDENCE_BUCKET/exports/greenbone/latest.json" \
  --region "$AWS_REGION" \
  --only-show-errors \
  --content-type application/json \
  --cache-control no-store

printf '%s:%s\n' "$report_id" "$report_sha256" > "$last_export_file"
printf '%s: exported completed report %s to s3://%s/%s\n' \
  "$EXPORTER_NAME" "$report_id" "$EVIDENCE_BUCKET" "$object_key"
