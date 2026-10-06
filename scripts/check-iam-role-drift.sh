#!/usr/bin/env bash
# Report IAM role policies that exist in AWS but not in the CloudFormation
# template (2026-10-06 review M-8: temporary policies on the runtime role).
#
# Read-only: it calls only iam:List*/Get* and cloudformation:Describe*.
# Usage: scripts/check-iam-role-drift.sh [role-name ...]
# Default roles: the GapZer0 runtime, deployment and report-publisher roles.
set -euo pipefail

roles=("$@")
if [ "${#roles[@]}" -eq 0 ]; then
  roles=(gapzero-ec2-runtime gapzero-github-deploy gapzero-github-report-publisher)
fi

# Inline and managed policies that infra/aws/bootstrap.yml declares.
declare -A expected_inline=(
  [gapzero-ec2-runtime]="PullGapZer0Image EvidenceObjectsAndApplicationDatabaseSecret ReadLiveTestReviewSecurityState ReadSecurityConnectorSecret"
  [gapzero-github-deploy]="DeployGapZer0Only"
  [gapzero-github-report-publisher]="PublishTrivyReportsOnly"
)
declare -A expected_managed=(
  [gapzero-ec2-runtime]="arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
  [gapzero-github-deploy]=""
  [gapzero-github-report-publisher]=""
)

status=0
for role in "${roles[@]}"; do
  echo "== $role"
  if ! aws iam get-role --role-name "$role" >/dev/null 2>&1; then
    echo "  role not found (not deployed yet?)"
    continue
  fi
  for policy in $(aws iam list-role-policies --role-name "$role" --query 'PolicyNames[]' --output text); do
    if [[ " ${expected_inline[$role]:-} " != *" $policy "* ]]; then
      echo "  UNEXPECTED inline policy: $policy"
      status=1
    fi
  done
  for arn in $(aws iam list-attached-role-policies --role-name "$role" --query 'AttachedPolicies[].PolicyArn' --output text); do
    if [[ " ${expected_managed[$role]:-} " != *" $arn "* ]]; then
      echo "  UNEXPECTED managed policy: $arn"
      status=1
    fi
  done
done

if [ "$status" -ne 0 ]; then
  cat <<'EOF'

Unexpected policies are not in the template. Before removing one, check in
CloudTrail what the role did while it was attached (filter by the role ARN in
userIdentity.sessionContext.sessionIssuer.arn) and rotate any secret it could
read. Then detach or delete it and re-run this script.
EOF
fi
exit "$status"
