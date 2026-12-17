#!/usr/bin/env bash
# Fetch the age private key from the Vault (Bitwarden) into tmpfs.
# The key never touches disk or the repo.
set -euo pipefail

ITEM="${AGE_KEY_ITEM:-homelab-iac age key}"   # name of the Bitwarden secure note
DEST="${SOPS_AGE_KEY_FILE:-/run/age/keys.txt}"

if ! bw login --check >/dev/null 2>&1; then
  bw login --apikey >/dev/null 2>&1 || bw login
fi
session="$(bw unlock --raw)"
umask 077
bw get notes "$ITEM" --session "$session" > "$DEST"
bw lock >/dev/null
echo "age key written to $DEST (tmpfs)"
