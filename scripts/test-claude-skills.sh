#!/usr/bin/env bash
# Test the Skills feature with Podman. Build an image with install.sh applied,
# run it with the skills mount the way devcontainer.json declares it, and check
# what the vscode user sees.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
tag="claude-skills-test:$$"
trap 'rm -rf "${tmp}"; podman rmi -f "${tag}" >/dev/null 2>&1 || true' EXIT

mkdir -p "${tmp}/skills/demo"
echo "demo" >"${tmp}/skills/demo/SKILL.md"
cp "${root}/.devcontainer/local-features/claude-skills/install.sh" "${tmp}/install.sh"
cat >"${tmp}/Containerfile" <<'CF'
FROM mcr.microsoft.com/devcontainers/base:debian
COPY install.sh /tmp/install.sh
RUN _REMOTE_USER=vscode _REMOTE_USER_HOME=/home/vscode sh /tmp/install.sh
CF
podman build -q -t "${tag}" "${tmp}" >/dev/null

podman run --rm --userns=keep-id --user vscode \
  --mount "type=bind,source=${tmp}/skills,target=/home/vscode/.claude/skills,readonly,relabel=shared" \
  "${tag}" bash -euc '
    fail() { echo "FAIL: $*" >&2; exit 1; }
    [ "$(stat -c %U /home/vscode/.claude)" = vscode ] || fail ".claude not owned by vscode"
    touch /home/vscode/.claude/state || fail ".claude not writable"
    [ "$(cat /home/vscode/.claude/skills/demo/SKILL.md)" = demo ] || fail "skill not visible"
    if touch /home/vscode/.claude/skills/new 2>/dev/null; then fail "skills mount is writable"; fi
  '
echo PASS
