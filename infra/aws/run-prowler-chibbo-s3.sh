#!/usr/bin/env bash
# Run the Chibbo S3 posture checks from the GapZer0 EC2 instance role.
#
# The host receives short-lived credentials through IMDSv2.  Prowler then
# assumes the Chibbo target read role with the externally configured ID.  No
# access key, target credentials, or result payload is written to this host.
set -euo pipefail

: "${AWS_REGION:?AWS_REGION is required}"
: "${EVIDENCE_BUCKET:?EVIDENCE_BUCKET is required}"
: "${SECURITY_CONNECTOR_SECRET_ID:?SECURITY_CONNECTOR_SECRET_ID is required}"
: "${CHIBBO_PROWLER_RESOURCE_ARNS:?CHIBBO_PROWLER_RESOURCE_ARNS is required}"

readonly PROWLER_IMAGE="${PROWLER_IMAGE:-prowlercloud/prowler:5.44.0}"
readonly OUTPUT_ROOT="${PROWLER_OUTPUT_ROOT:-/var/lib/gapzero/prowler}"
readonly RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)"
readonly OUTPUT_NAME="chibbo-s3-inf-c-01-${RUN_ID}"
readonly ARCHIVE_KEY="exports/prowler/chibbo/${OUTPUT_NAME}.ocsf.json"
readonly CONTAINER_NAME="gapzero-prowler-chibbo-s3"

umask 077
install -d -m 700 "$OUTPUT_ROOT"
run_dir="$(mktemp -d "${OUTPUT_ROOT}/.scan.XXXXXX")"
# The upstream Prowler image deliberately runs as an unprivileged user.  The
# host creates the scratch directory as root because this script is started by
# systemd, so grant that container user create/traverse access without making
# the directory listable.  The directory remains private to this one scan and
# is removed by the EXIT trap below.
chmod 0733 "$run_dir"
cleanup() {
  # Prowler creates /output/compliance as well as the report.  Remove only the
  # per-run scratch tree, after the report is safely archived, so a successful
  # scan never leaves unreadable temporary directories on the runtime host.
  find "$run_dir" -mindepth 1 -depth -delete
  rmdir "$run_dir" 2>/dev/null || true
}
trap cleanup EXIT

# The connector secret is the existing source of the target role settings.
# Keep it in process memory only long enough to extract the two required
# fields, then clear the shell variable before starting Prowler.
connector_secret="$(aws secretsmanager get-secret-value \
  --region "$AWS_REGION" \
  --secret-id "$SECURITY_CONNECTOR_SECRET_ID" \
  --query SecretString \
  --output text)"
mapfile -t connector_values < <(
  python3 -c '
import json
import sys

data = json.load(sys.stdin)
for name in ("AWS_TARGET_ROLE_ARN", "AWS_TARGET_ROLE_EXTERNAL_ID"):
    value = data.get(name)
    if not isinstance(value, str) or not value.strip():
        raise SystemExit(f"Missing {name} in connector secret")
    print(value.strip())
' <<<"$connector_secret"
)
unset connector_secret

target_role_arn="${connector_values[0]:-}"
target_external_id="${connector_values[1]:-}"
test -n "$target_role_arn"
test -n "$target_external_id"

read -r -a resource_arns <<<"$CHIBBO_PROWLER_RESOURCE_ARNS"
test "${#resource_arns[@]}" -gt 0

if docker container inspect "$CONTAINER_NAME" >/dev/null 2>&1; then
  docker rm -f "$CONTAINER_NAME" >/dev/null
fi

# IMDSv2 hop limit 2 is explicitly configured on gapzero-web so this isolated
# container can use the host's temporary instance-role credential.  Prowler
# performs the target-role STS assumption itself; it receives no credential
# values through environment variables or files.  Prowler v5 expects every
# selected check after one --check/-c flag; repeating the flag retains only
# the final value and would silently reduce this three-check INF-C-01 scan.
docker run --rm \
  --name "$CONTAINER_NAME" \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount "type=bind,src=${run_dir},dst=/output" \
  "$PROWLER_IMAGE" aws \
    --region "$AWS_REGION" \
    --role "$target_role_arn" \
    --role-session-name "gapzero-prowler-chibbo" \
    --session-duration 3600 \
    --external-id "$target_external_id" \
    --check \
      s3_bucket_level_public_access_block \
      s3_bucket_default_encryption \
      s3_bucket_secure_transport_policy \
    --resource-arn "${resource_arns[@]}" \
    --output-formats json-ocsf \
    --output-filename "$OUTPUT_NAME" \
    --output-directory /output \
    --no-banner \
    --no-color \
    --ignore-exit-code-3

scan_file="$(find "$run_dir" -maxdepth 1 -type f -name '*.ocsf.json' -size +0c -print -quit)"
test -n "$scan_file"
python3 -m json.tool "$scan_file" >/dev/null

# exports/ is private, versioned, and intentionally short-lived.  This is a
# source artifact only: a person must still upload/link and authorize its
# Prowler import before GapZer0 materializes any control test decision.
aws s3api put-object \
  --region "$AWS_REGION" \
  --bucket "$EVIDENCE_BUCKET" \
  --key "$ARCHIVE_KEY" \
  --body "$scan_file" \
  --no-cli-pager >/dev/null

printf 'Prowler source artifact archived: s3://%s/%s\n' "$EVIDENCE_BUCKET" "$ARCHIVE_KEY"
