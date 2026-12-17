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
            "zfs_pool_names": zfs_pool_names,
            "zfs_storage_type": zfs_storage_type,
            "zfs_min_disks": zfs_min_disks,
        }
