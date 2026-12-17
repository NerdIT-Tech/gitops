#!/bin/sh
# Create ~/.claude owned by the remote user. Without this, the runtime creates
# the parent of the skills mount as root and Claude Code cannot write its state.
set -eu

user="${_REMOTE_USER:-vscode}"
home="${_REMOTE_USER_HOME:-/home/${user}}"

mkdir -p "${home}/.claude"
chown "${user}:" "${home}/.claude"
chmod 700 "${home}/.claude"
