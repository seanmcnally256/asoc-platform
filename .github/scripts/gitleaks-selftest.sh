#!/usr/bin/env bash
# Proves the secret scanner works: plants fake credentials in a temp directory
# (never in the repo), expects gitleaks to flag them, and expects a clean file
# to pass. Fakes are generated at runtime so nothing secret-shaped is committed.
#
# Usage: GITLEAKS_IMAGE=<image:tag> .github/scripts/gitleaks-selftest.sh   (needs docker)
# CI sets GITLEAKS_IMAGE from .github/workflows/ci.yml.
set -euo pipefail

image="${GITLEAKS_IMAGE:?set GITLEAKS_IMAGE (see .github/workflows/ci.yml)}"
repo_root="$(git rev-parse --show-toplevel)"
leak_exit=3 # distinct from gitleaks' own error exit code (1)

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# Random AWS-access-key-shaped string: AKIA + 16 base32 characters.
key_suffix="$(head -c 64 /dev/urandom | base32 | tr -dc 'A-Z2-7' | cut -c1-16)"
# Random 12-digit account ID that is not one of the allowlisted examples.
account_id="$(head -c 64 /dev/urandom | od -An -tu1 | tr -dc '0-9' | cut -c1-12)"
account_id="9${account_id:1}"

mkdir -p "$work/key" "$work/arn" "$work/clean"
printf 'aws_access_key_id = AKIA%s\n' "$key_suffix" >"$work/key/creds.ini"
printf 'role_arn = "arn:aws:iam::%s:role/example"\n' "$account_id" >"$work/arn/main.tf"
printf 'role_arn = "arn:aws:iam::123456789012:role/example"\n' >"$work/clean/main.tf"

scan() {
  docker run --rm --user "$(id -u):$(id -g)" \
    -v "$1:/scan:ro" -v "$repo_root/.gitleaks.toml:/config.toml:ro" \
    "$image" dir --config /config.toml --exit-code "$leak_exit" --no-banner --redact /scan
}

expect() {
  local name="$1" dir="$2" want="$3" got=0
  scan "$dir" >/dev/null 2>&1 || got=$?
  if [[ "$got" == "$want" ]]; then
    echo "PASS  $name (exit $got)"
  else
    echo "FAIL  $name (expected exit $want, got $got)"
    scan "$dir" || true
    return 1
  fi
}

rc=0
expect "fake AWS access key is flagged" "$work/key" "$leak_exit" || rc=1
expect "real-looking account ID in an ARN is flagged" "$work/arn" "$leak_exit" || rc=1
expect "allowlisted example account ID passes" "$work/clean" 0 || rc=1
exit "$rc"
