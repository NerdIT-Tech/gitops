"""Parsers for the non-Proxmox command output that cluster-check.yml asserts on.

`pvecm` and `pvesm` output is parsed in cluster_status.py. Each filter takes the stdout of one command and returns plain data, so the
playbook asserts on values and never on raw text.
"""

from __future__ import annotations

import re

def cluster_check_chrony(text: str) -> dict:
    """Parse `chronyc tracking`."""
    leap = re.search(r"^Leap status\s*:\s*(.*?)\s*$", text, re.MULTILINE)
    stratum = re.search(r"^Stratum\s*:\s*(\d+)", text, re.MULTILINE)
    leap_status = leap.group(1) if leap else None
    stratum_value = int(stratum.group(1)) if stratum else None
    return {
        "leap_status": leap_status,
        "stratum": stratum_value,
        "synced": leap_status == "Normal"
        and stratum_value is not None
        and 1 <= stratum_value <= 15,
    }


def cluster_check_address(text: str) -> str:
    """Return the first address in `getent hosts` output, or an empty string."""
    tokens = text.split()
    return tokens[0] if tokens else ""


def cluster_check_missing_members(members: list, identities: list) -> list:
    """Return the Nodes that are not in the member list.

    `identities` holds one list per Node that must be a member. The list names
    every way the Node can appear in the `name` column of `pvecm status`: its
    host name and its IPv4 addresses, because Proxmox VE prints the ring0
    address. A Node is missing when none of its identities matches a member.
    The result lists the first identity (the host name) of each missing Node.
    """
    seen = {member["name"].split(".")[0] for member in members} | {
        member["name"] for member in members
    }
    return [ids[0] for ids in identities if not seen.intersection(ids)]


class FilterModule:
    """Register the filters."""

    def filters(self) -> dict:
        return {
            "cluster_check_chrony": cluster_check_chrony,
            "cluster_check_address": cluster_check_address,
            "cluster_check_missing_members": cluster_check_missing_members,
        }
