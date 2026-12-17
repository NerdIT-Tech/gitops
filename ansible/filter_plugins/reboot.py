"""The reboot decision for the reboot role.

The role gathers raw facts and passes them to `reboot_refusals`, a pure
function that returns the reasons not to reboot. The unit test in
ansible/test-reboot-parsing.yml covers it with canned input.
"""

from __future__ import annotations

import re


def _field(text: str, label: str) -> str:
    match = re.search(rf"^\s*{re.escape(label)}:\s*(.*?)\s*$", text, re.MULTILINE)
    return match.group(1) if match else ""


def _quorum_survives_reboot(pvecm_status: str, node_votes: int = 1) -> bool:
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
    pvecm_status: str = "",
) -> list[str]:
    """Return the reasons not to reboot this Node; an empty list means go ahead.

    Args:
        reboot_allow: The operator's opt-in flag.
        qm_list: Output of `qm list`.
        pct_list: Output of `pct list`.
        has_cluster: Whether the Node has a Cluster configuration. Without
            one, quorum does not apply and `pvecm_status` is ignored.
        pvecm_status: Output of `pvecm status`, or empty when unavailable.
            With a Cluster, empty text counts as no quorum.
    """
    reasons = []
    if not reboot_allow:
        reasons.append("reboot_allow is not true")
    running = _running_guest_count(qm_list, pct_list)
    if running > 0:
        reasons.append(f"the Node runs {running} Guest(s); stop them by hand first")
    if has_cluster and not _quorum_survives_reboot(pvecm_status):
        reasons.append("the Cluster would lose quorum while this Node is down")
    return reasons


class FilterModule:
    """Register the filters."""

    def filters(self) -> dict:
        return {"reboot_refusals": reboot_refusals}
