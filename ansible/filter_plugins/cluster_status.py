"""The Cluster status module: the one place that reads Proxmox API status data.

The roles read the Cluster with the community.proxmox modules
(proxmox_cluster_status_info) and pass the `cluster_status` list to a filter
here. cluster-check.yml also passes the `data` list of
`GET /nodes/<node>/storage`. The filters return plain data, so playbooks and
roles decide on values and never on raw responses. The
tests are in ansible/test-cluster-status-parsing.yml.

What the API does not report, this module derives, and the derivation lives
here and nowhere else:

- quorate: the `quorate` flag of the `cluster` entry. A response with no
  `cluster` entry (a Node that is in no Cluster) is not quorate.
- qdevice_registered: the API has no documented QDevice status, so the caller
  passes it in. The roles check for the QDevice NSS database on the Node.
- expected_votes: one vote per Node, plus one when a QDevice is registered.
- quorum: more than half of the expected votes.
- online_votes: the online Nodes, plus the QDevice vote when one is registered.
  The API cannot show whether the QDevice is connected, so this counts it.
"""

from __future__ import annotations


def cluster_state(entries: list, qdevice_registered: bool = False) -> dict:
    """Read the `data` list of `GET /cluster/status`.

    Returns `name`, `quorate`, `members`, `expected_votes`, `online_votes`,
    `quorum` and `qdevice_registered`. Each member holds `name`, `nodeid`, `ip`,
    `local` and `online`.
    """
    entries = entries or []
    cluster = next((e for e in entries if e.get("type") == "cluster"), {})
    members = [
        {
            "name": e.get("name"),
            "nodeid": e.get("nodeid"),
            "ip": e.get("ip"),
            "local": bool(e.get("local")),
            "online": bool(e.get("online")),
        }
        for e in entries
        if e.get("type") == "node"
    ]
    qdevice = 1 if qdevice_registered else 0
    expected = len(members) + qdevice
    return {
        "name": cluster.get("name"),
        "quorate": bool(cluster.get("quorate")),
        "members": members,
        "qdevice_registered": bool(qdevice_registered),
        "expected_votes": expected,
        "online_votes": sum(1 for m in members if m["online"]) + qdevice,
        "quorum": expected // 2 + 1 if expected else 0,
    }


def storage_state(entries: list) -> dict:
    """Read the `data` list of `GET /nodes/<node>/storage`.

    Returns a mapping of storage name to `type` and `status`, where `status` is
    `active` or `inactive`.
    """
    return {
        e["storage"]: {
            "type": e.get("type"),
            "status": "active" if e.get("active") else "inactive",
        }
        for e in entries or []
        if e.get("storage")
    }


class FilterModule:
    """Register the filters."""

    def filters(self) -> dict:
        return {
            "cluster_state": cluster_state,
            "storage_state": storage_state,
        }
