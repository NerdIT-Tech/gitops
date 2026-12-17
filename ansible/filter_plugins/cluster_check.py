"""Parsers for the command output that cluster-check.yml asserts on.

Each filter takes the stdout of one command and returns plain data, so the
playbook asserts on values and never on raw text.
"""

from __future__ import annotations

import re

_QDEVICE_FLAGS = re.compile(r"^N?A,N?V,N?MW$")


def _field(text: str, label: str) -> str | None:
    match = re.search(r"^" + re.escape(label) + r":\s*(.*?)\s*$", text, re.MULTILINE)
    return match.group(1) if match else None


def _int(value: str | None) -> int | None:
    return int(value) if value is not None and value.isdigit() else None


def cluster_check_pvecm(text: str) -> dict:
    """Parse `pvecm status`."""
    flags = (_field(text, "Flags") or "").split()
    members = []
    qdevice_present = False
    for line in text.splitlines():
        tokens = line.split()
        if len(tokens) < 3 or not re.fullmatch(r"0x[0-9a-fA-F]+", tokens[0]):
            continue
        if tokens[-1] == "Qdevice":
            qdevice_present = True
            continue
        rest = tokens[2:]
        qdevice_flags = rest.pop(0) if _QDEVICE_FLAGS.match(rest[0]) else None
        if not rest:
            continue
        members.append(
            {
                "nodeid": tokens[0],
                "votes": int(tokens[1]),
                "name": rest[0],
                "local": "(local)" in rest[1:],
                "qdevice_flags": qdevice_flags,
                "qdevice_ok": qdevice_flags is not None
                and qdevice_flags.startswith("A,V"),
            }
        )
    return {
        "name": _field(text, "Name"),
        "expected_votes": _int(_field(text, "Expected votes")),
        "total_votes": _int(_field(text, "Total votes")),
        "quorate": "Quorate" in flags or _field(text, "Quorate") == "Yes",
        "flags": flags,
        "qdevice_present": qdevice_present,
        "members": members,
    }


def cluster_check_pvesm(text: str) -> dict:
    """Parse `pvesm status` into a mapping of storage name to type and status."""
    storages = {}
    for line in text.splitlines()[1:]:
        tokens = line.split()
        if len(tokens) >= 3:
            storages[tokens[0]] = {"type": tokens[1], "status": tokens[2]}
    return storages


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
            "cluster_check_pvecm": cluster_check_pvecm,
            "cluster_check_pvesm": cluster_check_pvesm,
            "cluster_check_chrony": cluster_check_chrony,
            "cluster_check_address": cluster_check_address,
            "cluster_check_missing_members": cluster_check_missing_members,
        }
