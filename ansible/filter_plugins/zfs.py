"""Decisions for the zfs role.

The pool itself is handled by the pve_zfs_pool module (ansible/library). These
filters decide what to do about the Cluster-wide storage, and they are pure
functions that ansible/test-zfs-parsing.yml covers.
"""

from __future__ import annotations


def zfs_nodes_without_pool(nodes: list, hostvars) -> list:
    """Return the Nodes whose `zfs_pool_present` fact is false or not set yet."""
    missing = []
    for node in nodes:
        try:
            present = hostvars[node].get("zfs_pool_present")
        except (KeyError, TypeError, AttributeError):
            present = None
        if present is not True:
            missing.append(node)
    return missing


def zfs_storage_action(storage_type: str, nodes_without_pool: list, create_pool: bool) -> dict:
    """Decide what to do about the Cluster-wide storage.

    Returns `action` and `reason`. `keep`: a zfspool storage exists, change
    nothing. `refuse`: a storage of another type has the name, or a Node lacks
    the pool and the role is not creating it. `wait`: a Node lacks the pool but
    the role is creating it, so define the storage on a later run. `define`:
    no storage exists and every Node has the pool.
    """
    if storage_type == "zfspool":
        return {"action": "keep", "reason": ""}
    if storage_type:
        return {"action": "refuse", "reason": f"a storage of that name has type {storage_type}"}
    if nodes_without_pool and not create_pool:
        return {
            "action": "refuse",
            "reason": f"the pool is missing on {', '.join(nodes_without_pool)}; "
            "create it there first (zfs_create_pool=true)",
        }
    if nodes_without_pool:
        return {"action": "wait", "reason": ""}
    return {"action": "define", "reason": ""}


class FilterModule:
    """Register the filters."""

    def filters(self) -> dict:
        return {
            "zfs_nodes_without_pool": zfs_nodes_without_pool,
            "zfs_storage_action": zfs_storage_action,
        }
