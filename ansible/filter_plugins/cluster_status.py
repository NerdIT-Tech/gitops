"""The Cluster status module: the one place that reads Proxmox status text.

Each filter takes the stdout of one read-only Proxmox command and returns plain
data, so playbooks and roles decide on values and never regex raw output. The
text formats of `pvecm status`, `pvecm nodes` and `pvesm status` live here and
nowhere else; the tests are in ansible/test-cluster-status-parsing.yml.

The definitions this module fixes, which the callers used to decide on their own:

- quorate: the `Quorate:` line in "Quorum information" decides when present
  (`Yes` is quorate). Otherwise the `Quorate` token in the `Flags:` line of
  "Votequorum information" decides. Empty or unrecognised text is not quorate.
- qdevice_registered: the `Flags:` line holds the `Qdevice` token, or the
  membership table has a row for the QDevice vote (its last column is
  `Qdevice`). The `Qdevice` column heading alone does not count.
- quorum: the integer that starts the `Quorum:` line. The text after it, such as
  `Activity blocked`, is dropped.
"""

from __future__ import annotations

import re

_QDEVICE_FLAGS = re.compile(r"^N?A,N?V,N?MW$")
_NODE_ID = re.compile(r"0x[0-9a-fA-F]+")


def _field(text: str, label: str) -> str | None:
    match = re.search(
        r"^\s*" + re.escape(label) + r":[ \t]*(.*?)[ \t]*$", text, re.MULTILINE
    )
    return match.group(1) if match else None


def _int(value: str | None) -> int | None:
    token = (value or "").split()
    return int(token[0]) if token and token[0].isdigit() else None


def pvecm_status(text: str) -> dict:
    """Parse `pvecm status`.

    Returns `name`, `expected_votes`, `total_votes`, `quorum` (each an int, or
    None when absent), `quorate`, `flags` (list), `qdevice_registered` and
    `members`. Each member holds `nodeid`, `votes`, `name` (the ring0 address
    on Proxmox VE, not the host name), `local`, `qdevice_flags` (or None) and
    `qdevice_ok` (the QDevice is connected and voting for that Node). The
    QDevice's own vote is not a member.
    """
    flags = (_field(text, "Flags") or "").split()
    members = []
    qdevice_row = False
    for line in text.splitlines():
        tokens = line.split()
        if len(tokens) < 3 or not _NODE_ID.fullmatch(tokens[0]):
            continue
        if tokens[-1] == "Qdevice":
            qdevice_row = True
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
    quorate_line = _field(text, "Quorate")
    quorate = quorate_line == "Yes" if quorate_line is not None else "Quorate" in flags
    return {
        "name": _field(text, "Name"),
        "expected_votes": _int(_field(text, "Expected votes")),
        "total_votes": _int(_field(text, "Total votes")),
        "quorum": _int(_field(text, "Quorum")),
        "quorate": quorate,
        "flags": flags,
        "qdevice_registered": "Qdevice" in flags or qdevice_row,
        "members": members,
    }


def pvecm_nodes(text: str) -> list:
    """Parse `pvecm nodes` into the list of member Node names.

    The names are host names, unlike the addresses in `pvecm status`.
    """
    names = []
    for line in text.splitlines():
        tokens = line.split()
        if len(tokens) >= 3 and tokens[0].isdigit() and tokens[1].isdigit():
            if tokens[2] != "Qdevice":
                names.append(tokens[2])
    return names


def pvesm_status(text: str) -> dict:
    """Parse `pvesm status` into a mapping of storage name to type and status."""
    storages = {}
    for line in text.splitlines()[1:]:
        tokens = line.split()
        if len(tokens) >= 3:
            storages[tokens[0]] = {"type": tokens[1], "status": tokens[2]}
    return storages


class FilterModule:
    """Register the filters."""

    def filters(self) -> dict:
        return {
            "pvecm_status": pvecm_status,
            "pvecm_nodes": pvecm_nodes,
            "pvesm_status": pvesm_status,
        }
