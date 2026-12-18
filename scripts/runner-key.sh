#!/usr/bin/env bash
# Fetch the Runner's GitHub App private key from the Vault (Bitwarden) into
# tmpfs, for the hand-run runner play. The key is a file attachment on a Vault
# item, because the CLI can't read it from a note. It never touches disk or
# the repo.
set -euo pipefail

ITEM="${RUNNER_KEY_ITEM:-homelab-iac runner app key}"   # name of the Bitwarden item
FILE="${RUNNER_KEY_ATTACHMENT:-runner-app.pem}"          # name of its attachment
DEST="${RUNNER_KEY_FILE:-/run/age/runner-app.pem}"

if ! bw login --check >/dev/null 2>&1; then
  bw login --apikey >/dev/null 2>&1 || bw login
fi
session="$(bw unlock --raw)"
item_id="$(bw get item "$ITEM" --session "$session" | jq -er .id)"
umask 077
bw get attachment "$FILE" --itemid "$item_id" --session "$session" --output "$DEST" >/dev/null
chmod 600 "$DEST"
bw lock >/dev/null
echo "Runner App key written to $DEST (tmpfs)"
