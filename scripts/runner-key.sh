#!/usr/bin/env bash
# Fetch the Runner's GitHub App private key from the Vault (Bitwarden) into
# tmpfs, for the hand-run runner play. The key never touches disk or the repo.
set -euo pipefail

ITEM="${RUNNER_KEY_ITEM:-homelab-iac runner app key}"   # name of the Bitwarden secure note
DEST="${RUNNER_KEY_FILE:-/run/age/runner-app.pem}"

if ! bw login --check >/dev/null 2>&1; then
  bw login --apikey >/dev/null 2>&1 || bw login
fi
session="$(bw unlock --raw)"
umask 077
bw get notes "$ITEM" --session "$session" > "$DEST"
bw lock >/dev/null
echo "Runner App key written to $DEST (tmpfs)"
