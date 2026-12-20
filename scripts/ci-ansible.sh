#!/usr/bin/env bash
# Run site.yml from CI with the fixed scope of ADR 0008.
#
# Usage: scripts/ci-ansible.sh <check|configure> <all|pve01|pve02>
#
# This script is the only place that sets the CI scope. It always limits the
# run to the Nodes and skips the cluster and qdevice tags. It takes no other
# argument, so a caller can't pass extra variables or -v. It never sets
# reboot_allow, upgrade_run, or firewall_enable_switch.
#
# Set CI_ANSIBLE_DRY_RUN=1 to print the command instead of running it.
set -euo pipefail

usage() {
  echo "Usage: $0 <check|configure> <all|pve01|pve02>" >&2
  exit 2
}

[[ $# -eq 2 ]] || usage

case "$1" in
  check) mode=(--check --diff) ;;
  configure) mode=() ;;
  *) echo "::error::Unknown mode '$1'. Use check or configure." >&2; usage ;;
esac

case "$2" in
  all) limit=nodes ;;
  pve01 | pve02) limit=$2 ;;
  *) echo "::error::Unknown limit '$2'. Use all, pve01, or pve02." >&2; usage ;;
esac

cmd=(ansible-playbook ansible/site.yml --limit "$limit" --skip-tags cluster,qdevice "${mode[@]}")

if [[ -n "${CI_ANSIBLE_DRY_RUN:-}" ]]; then
  echo "${cmd[*]}"
else
  exec "${cmd[@]}"
fi
