"""The reboot decision for the reboot role.

The role gathers raw facts and passes them to `reboot_refusals`, a pure
function that returns the reasons not to reboot. The unit test in
ansible/test-reboot-parsing.yml covers it with canned input.
"""

from __future__ import annotations

import re


def _quorum_survives_reboot(status: dict, node_votes: int = 1) -> bool:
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


def _running_guest_count(*listings: str) -> int:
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


def reboot_refusals(
    reboot_allow: bool,
    qm_list: str,
    pct_list: str,
    has_cluster: bool,
    cluster: dict | None = None,
) -> list[str]:
    """Return the reasons not to reboot this Node; an empty list means go ahead.

    Args:
        reboot_allow: The operator's opt-in flag.
        qm_list: Output of `qm list`.
        pct_list: Output of `pct list`.
        has_cluster: Whether the Node has a Cluster configuration. Without
            one, quorum does not apply and `cluster` is ignored.
        cluster: Output of the `cluster_state` filter, or None when unavailable.
            With a Cluster, a missing state counts as no quorum.
    """
    reasons = []
    if not reboot_allow:
        reasons.append("reboot_allow is not true")
    running = _running_guest_count(qm_list, pct_list)
    if running > 0:
        reasons.append(f"the Node runs {running} Guest(s); stop them by hand first")
    if has_cluster and not _quorum_survives_reboot(cluster or {}):
        reasons.append("the Cluster would lose quorum while this Node is down")
    return reasons


class FilterModule:
    """Register the filters."""

    def filters(self) -> dict:
        return {"reboot_refusals": reboot_refusals}
