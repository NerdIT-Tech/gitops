"""Decisions for the reboot role.

Each filter is a pure function, so the role asserts on values and the unit test
in ansible/test-reboot-parsing.yml covers them with canned input.
"""

from __future__ import annotations

import re


def quorum_survives_reboot(status: dict, node_votes: int = 1) -> bool:
    """Return whether the Cluster keeps quorum while one Node is down.

    Takes the output of the `cluster_state` filter. The Cluster must be quorate
    now, and the online votes left after this Node goes away must still reach
    the quorum value. Two Nodes without a registered QDevice fail this check.
    """
    online = status.get("online_votes")
    quorum = status.get("quorum")
    if online is None or quorum is None or not status.get("quorate"):
        return False
    return online - int(node_votes) >= quorum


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
