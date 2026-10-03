#!/usr/bin/env bash
set -euo pipefail

: "${IMAGE_REVISION:?IMAGE_REVISION is required}"
: "${DATABASE_ACTION:?DATABASE_ACTION is required}"

jq -cn \
  --arg image_revision "$IMAGE_REVISION" \
  --arg database_action "$DATABASE_ACTION" \
  '{ImageRevision: [$image_revision], DatabaseAction: [$database_action]}'
