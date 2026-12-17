"""Parsers and decisions for the zfs role.

Each filter takes the stdout of read-only commands and returns plain data, so
the role asserts on values and never on raw text.
"""

from __future__ import annotations

import re

_GROUP = re.compile(r"^(mirror|raidz[123]|draid\d*.*)-\d+$")
_SECTION = re.compile(r"^(spares|logs|cache|special|dedup)$")
_PART_SUFFIX = re.compile(r"-part\d+$")


def zfs_pool_layout(text: str) -> dict:
    """Parse the config section of `zpool status -P <pool>`.

    Returns the layout (`single`, `mirror`, `raidz1`, `raidz2`, `raidz3`, or
    `other` for anything the role does not create) and the sorted whole-disk
    paths, with the `-partN` suffix that ZFS adds removed.
    """
    lines = text.splitlines()
    start = next(
        (i for i, line in enumerate(lines) if re.match(r"\s*NAME\s+STATE\b", line)),
        None,
    )
    if start is None:
        return {"layout": "other", "disks": []}
    entries = []
    for line in lines[start + 1 :]:
        if not line.strip() or line.lstrip().startswith("errors:"):
            break
        indent = len(line) - len(line.lstrip())
        entries.append((indent, line.split()[0]))
    if not entries:
        return {"layout": "other", "disks": []}
    base = entries[0][0]
    groups, disks, extra = [], [], False
    for indent, name in entries[1:]:
        if indent == base + 2:
            if _GROUP.match(name):
                groups.append(name.rsplit("-", 1)[0])
            elif _SECTION.match(name):
                extra = True
            else:
                disks.append(name)
        elif indent > base + 2 and not extra:
            disks.append(name)
    disks = sorted(_PART_SUFFIX.sub("", d) for d in disks)
    if extra or len(groups) > 1 or (groups and any(
        indent == base + 2 and not _GROUP.match(name) for indent, name in entries[1:]
    )):
        layout = "other"
    elif groups:
        layout = groups[0] if groups[0] in ("mirror", "raidz1", "raidz2", "raidz3") else "other"
    elif len(disks) == 1:
        layout = "single"
    else:
        layout = "other"
    return {"layout": layout, "disks": disks}


def zfs_disk_problems(disk: str, wipefs_out: str, lsblk_out: str) -> list:
    """Return the reasons a disk is not empty; an empty list means it is empty.

    `wipefs_out` is the output of `wipefs --noheadings --parsable <disk>`, which
    lists every filesystem, RAID, ZFS and partition-table signature. `lsblk_out`
    is `lsblk --noheadings --list --paths --output NAME <disk>`: the first line
    is the disk, any further line is a partition or other child device.
    """
    problems = []
    signatures = [line for line in wipefs_out.splitlines() if line.strip()]
    if signatures:
        problems.append(f"{disk} has {len(signatures)} signature(s) (wipefs)")
    children = [line for line in lsblk_out.splitlines() if line.strip()][1:]
    if children:
        problems.append(f"{disk} has child devices: {', '.join(c.strip() for c in children)}")
    return problems


def _disk_of(result):
    """Return the disk a registered loop result belongs to.

    A result's `item` is the disk, or the previous loop's result when loops
    chain; follow `item` down to the disk string.
    """
    item = result.get("item") if isinstance(result, dict) else None
    while isinstance(item, dict):
        item = item.get("item")
    return item


def _stdout_by_disk(results) -> dict:
    """Map each disk to the stdout of its result, whatever the list order."""
    return {_disk_of(r): r.get("stdout", "") for r in results or [] if isinstance(r, dict)}


def zfs_refusals(disks: list, resolved: list, signatures: list, children: list) -> list:
    """Return every reason the role must refuse to create the pool.

    `disks` is the inventory disk list. The three result lists are the
    registered `.results` of the per-disk loops (`readlink`, `wipefs`,
    `lsblk`). The filter pairs them by disk, not by position, so their order
    does not matter. A disk with no output in any list is a refusal, because
    an unchecked disk is not known to be empty. An empty list means every
    disk is empty.
    """
    resolved_by = _stdout_by_disk(resolved)
    signatures_by = _stdout_by_disk(signatures)
    children_by = _stdout_by_disk(children)
    problems = []
    for disk in disks:
        if not resolved_by.get(disk, "").strip():
            problems.append(f"{disk} was not resolved to a device")
        if disk not in signatures_by or disk not in children_by:
            problems.append(f"{disk} was not checked for signatures and child devices")
            continue
        problems += zfs_disk_problems(disk, signatures_by[disk], children_by[disk])
    return problems


def zfs_create_argv(disks: list, pool: str, layout: str, ashift: int = 0) -> list:
    """Return the `zpool create` argv for the pool."""
    argv = ["zpool", "create"]
    if int(ashift) > 0:
        argv += ["-o", f"ashift={int(ashift)}"]
    argv.append(pool)
    if layout != "single":
        argv.append(layout)
    return argv + list(disks)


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


def zfs_pool_names(text: str) -> list:
    """Parse `zpool list -H -o name` into a list of pool names."""
    return [line.strip() for line in text.splitlines() if line.strip()]


def zfs_storage_type(text: str, name: str) -> str:
    """Return the type of storage `name` in `pvesm status`, or an empty string."""
    for line in text.splitlines()[1:]:
        tokens = line.split()
        if len(tokens) >= 2 and tokens[0] == name:
            return tokens[1]
    return ""


def zfs_min_disks(layout: str) -> int:
    """Return the fewest disks the layout needs, or 0 for an unknown layout."""
    return {"single": 1, "mirror": 2, "raidz1": 3, "raidz2": 4, "raidz3": 5}.get(layout, 0)


class FilterModule:
    """Register the filters."""

    def filters(self) -> dict:
        return {
            "zfs_pool_layout": zfs_pool_layout,
            "zfs_disk_problems": zfs_disk_problems,
            "zfs_refusals": zfs_refusals,
            "zfs_create_argv": zfs_create_argv,
            "zfs_nodes_without_pool": zfs_nodes_without_pool,
            "zfs_storage_action": zfs_storage_action,
            "zfs_pool_names": zfs_pool_names,
            "zfs_storage_type": zfs_storage_type,
            "zfs_min_disks": zfs_min_disks,
        }
