"""Decisions for the reboot role.

Each filter is a pure function, so the role asserts on values and the unit test
in ansible/test-reboot-parsing.yml covers them with canned input.
"""

from __future__ import annotations

import re


def _field(text: str, label: str) -> str:
    match = re.search(rf"^\s*{re.escape(label)}:\s*(.*?)\s*$", text, re.MULTILINE)
    return match.group(1) if match else ""


def quorum_survives_reboot(pvecm_status: str, node_votes: int = 1) -> bool:
    """Return whether the Cluster keeps quorum while one Node is down.

    Reads `pvecm status`. The Cluster must be quorate now, and the votes left
    after this Node goes away must still reach the quorum value. Two Nodes
    without a registered QDevice fail this check.
    """
    total = _field(pvecm_status, "Total votes")
    quorum = _field(pvecm_status, "Quorum").split()
    flags = _field(pvecm_status, "Flags")
    if not (total.isdigit() and quorum and quorum[0].isdigit()):
        return False
    if "Quorate" not in flags.split():
        return False
    return int(total) - int(node_votes) >= int(quorum[0])


def running_guest_count(*listings: str) -> int:
    """Return how many Guests are running in `qm list` and `pct list` output.

    Both listings have a STATUS column; a line counts when it holds `running`
    as a whole word. The header line never does.
    """
    count = 0
    for listing in listings:
        for line in listing.splitlines():
            if re.search(r"\srunning(\s|$)", line):
                count += 1
    return count


class FilterModule:
    """Register the filters."""

    def filters(self) -> dict:
        return {
            "quorum_survives_reboot": quorum_survives_reboot,
            "running_guest_count": running_guest_count,
        }
