#!/usr/bin/env bash
# Fail when a tracked file contains a live credential pattern.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
cd "${root}"

pattern='AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|sk_live_[0-9a-zA-Z]|rk_live_[0-9a-zA-Z]|rzp_live_[0-9a-zA-Z]'

if git grep -I -n -E "${pattern}" -- . ':!scripts/scan-secrets.sh' >/tmp/pb-secret-scan.txt; then
  echo "Secret scan found credential patterns:" >&2
  cat /tmp/pb-secret-scan.txt >&2
  exit 1
fi

echo "Secret scan found no credential patterns."
