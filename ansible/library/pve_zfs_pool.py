#!/usr/bin/python
"""Create a ZFS pool on a Proxmox VE Node through the Proxmox API, never changing an existing one."""

from __future__ import annotations

DOCUMENTATION = r"""
module: pve_zfs_pool
short_description: Create a ZFS pool on a Proxmox VE Node and refuse to change an existing one
description:
  - Reads the pools of the Node with C(GET /nodes/<node>/disks/zfs).
  - When the pool exists, checks that it has the requested layout and disks. It fails when it
    differs and never changes it.
  - When the pool does not exist and I(allow_create=true), checks that every disk is empty and
    creates the pool with C(POST /nodes/<node>/disks/zfs). It never wipes a disk.
  - It does not add a storage. Use C(community.proxmox.proxmox_storage) for that.
options:
  node:
    description: Name of the Node that owns the disks.
    type: str
    required: true
  name:
    description: Name of the pool.
    type: str
    required: true
  layout:
    description: Pool layout. C(raidz1) is C(raidz) in the Proxmox API.
    type: str
    required: true
    choices: [single, mirror, raidz1, raidz2, raidz3]
  devices:
    description:
      - Disks to use, as C(/dev/disk/by-id/<id>) paths.
      - An empty list only reports whether the pool exists.
    type: list
    elements: str
    required: true
  resolved:
    description:
      - Mapping of each entry of I(devices) to the device it points to on the Node, for example
        C(/dev/disk/by-id/ata-A) to C(/dev/sda). The module runs on the controller and cannot
        resolve the links itself.
    type: dict
    required: true
  allow_create:
    description: Whether the module may create a pool that is missing.
    type: bool
    default: false
  ashift:
    description: Pool sector size exponent. 0 leaves the choice to Proxmox VE.
    type: int
    default: 0
  compression:
    description: Compression algorithm. Empty leaves the choice to Proxmox VE.
    type: str
    default: ""
  timeout:
    description: Seconds to wait for the creation task.
    type: int
    default: 120
extends_documentation_fragment:
  - community.proxmox.proxmox.actiongroup_proxmox
  - community.proxmox.proxmox.documentation
  - community.proxmox.attributes
attributes:
  check_mode:
    support: full
author:
  - homelab-iac
"""

EXAMPLES = r"""
- name: Create the pool when it is missing
  pve_zfs_pool:
    api_host: 192.168.1.214
    node: pve01
    name: tank
    layout: mirror
    devices: [/dev/disk/by-id/ata-A, /dev/disk/by-id/ata-B]
    resolved: {/dev/disk/by-id/ata-A: /dev/sda, /dev/disk/by-id/ata-B: /dev/sdb}
    allow_create: true
"""

RETURN = r"""
exists:
  description: Whether the pool exists on the Node after the run (in check mode, whether it would).
  returned: always
  type: bool
"""

import re  # noqa: E402

from ansible.module_utils.basic import AnsibleModule  # noqa: E402,F401
from ansible_collections.community.proxmox.plugins.module_utils.proxmox import (  # noqa: E402
    ProxmoxAnsible,
    create_proxmox_module,
)

API_RAIDLEVEL = {
    "single": "single",
    "mirror": "mirror",
    "raidz1": "raidz",
    "raidz2": "raidz2",
    "raidz3": "raidz3",
}
MIN_DISKS = {"single": 1, "mirror": 2, "raidz1": 3, "raidz2": 4, "raidz3": 5}
_BY_ID = re.compile(r"^/dev/disk/by-id/[^/]+$")
_GROUP = re.compile(r"^(mirror|raidz[123])-\d+$")
_PARTITION = re.compile(r"^(nvme\d+n\d+)p\d+$|^([a-z]+)\d+$")


class PoolError(Exception):
    """A refusal the module reports with `fail_json`."""


def request_problems(layout: str, devices: list) -> list:
    """Return why the requested layout and disks do not fit; empty means they fit."""
    problems = []
    if len(devices) < MIN_DISKS[layout]:
        problems.append(f"{layout} needs {MIN_DISKS[layout]} or more disks, not {len(devices)}")
    if layout == "single" and len(devices) != 1:
        problems.append("single needs exactly one disk")
    if len(set(devices)) != len(devices):
        problems.append("the disk list has duplicates")
    bad = [d for d in devices if not _BY_ID.match(d)]
    if bad:
        problems.append(f"each disk must be a /dev/disk/by-id/<id> path, not {bad}")
    return problems


def disk_name(path: str) -> str:
    """Return the whole-disk kernel name of a device or partition path (`/dev/sda1` gives `sda`)."""
    base = path.rsplit("/", 1)[-1]
    match = _PARTITION.match(base)
    return (match.group(1) or match.group(2)) if match else base


def pool_layout(detail: dict) -> dict:
    """Read the `data` of `GET /nodes/<node>/disks/zfs/<name>`.

    Returns `layout` (`single`, `mirror`, `raidz1`, `raidz2`, `raidz3`, or `other` for anything
    the module does not create) and `disks`, the sorted whole-disk kernel names.
    """
    roots = detail.get("children") or []
    pool = roots[0] if roots else {}
    kids = pool.get("children") or []
    groups = [k for k in kids if _GROUP.match(k.get("name", ""))]
    loose = [k for k in kids if not _GROUP.match(k.get("name", ""))]
    if len(groups) > 1 or (groups and loose):
        return {"layout": "other", "disks": []}
    if groups:
        kind = groups[0]["name"].rsplit("-", 1)[0]
        leaves = groups[0].get("children") or []
        layout = kind if kind in ("mirror", "raidz1", "raidz2", "raidz3") else "other"
    else:
        leaves = loose
        layout = "single" if len(loose) == 1 else "other"
    if any(leaf.get("children") for leaf in leaves):
        return {"layout": "other", "disks": []}
    return {"layout": layout, "disks": sorted(disk_name(leaf["name"]) for leaf in leaves)}


def disk_problems(device: str, target: str | None, listing: list) -> list:
    """Return why one disk is not empty; empty means it is.

    `target` is the device the by-id path points to. `listing` is the `data` of
    `GET /nodes/<node>/disks/list?include-partitions=1`.
    """
    if not target:
        return [f"{device} does not resolve to a device on the Node"]
    entries = [e for e in listing if e.get("devpath") == target]
    if not entries:
        return [f"{device} ({target}) is not in the Node's disk list"]
    disk = entries[0]
    problems = []
    if disk.get("used"):
        problems.append(f"{device} is in use ({disk['used']})")
    if disk.get("gpt"):
        problems.append(f"{device} has a partition table")
    if disk.get("mounted"):
        problems.append(f"{device} is mounted")
    children = [e["devpath"] for e in listing if e.get("parent") == target]
    if children:
        problems.append(f"{device} has partitions: {', '.join(sorted(children))}")
    return problems


def ensure_pool(api, params: dict, check_mode: bool, wait=None) -> dict:
    """Do the work of the module against a proxmoxer-style `api`; return the result.

    `wait(node, upid, timeout)` returns `(ok, message)` for the creation task.
    Raises PoolError for every refusal.
    """
    node, name, layout = params["node"], params["name"], params["layout"]
    devices = list(params["devices"])
    if not devices:
        # No disks are decided yet: report whether the pool exists, and create nothing.
        if params.get("allow_create"):
            raise PoolError("allow_create is set but devices is empty; list the disks first.")
        exists = name in [p["name"] for p in api.nodes(node).disks.zfs.get()]
        return {"changed": False, "exists": exists, "msg": f"Pool {name} {'exists' if exists else 'does not exist'} on {node}."}
    problems = request_problems(layout, devices)
    if problems:
        raise PoolError("; ".join(problems))
    targets = {d: (params.get("resolved") or {}).get(d) for d in devices}

    pools = [p["name"] for p in api.nodes(node).disks.zfs.get()]
    if name in pools:
        found = pool_layout(api.nodes(node).disks.zfs(name).get())
        want = sorted(disk_name(t) for t in targets.values() if t)
        if found["layout"] != layout or found["disks"] != want:
            raise PoolError(
                f"Pool {name} exists as {found['layout']} on {found['disks']}, but the inventory "
                f"says {layout} on {want}. The module never changes an existing pool."
            )
        return {"changed": False, "exists": True, "msg": f"Pool {name} exists as requested."}

    if not params.get("allow_create"):
        return {"changed": False, "exists": False, "msg": f"Pool {name} does not exist on {node}."}

    listing = api.nodes(node).disks.list.get(**{"include-partitions": 1})
    found_problems = [p for d in devices for p in disk_problems(d, targets[d], listing)]
    if found_problems:
        raise PoolError(f"Refusing to create {name}: {'; '.join(found_problems)}. Wipe the disk yourself if you are sure.")
    if check_mode:
        return {"changed": True, "exists": True, "msg": f"Pool {name} would be created."}

    payload = {
        "name": name,
        "raidlevel": API_RAIDLEVEL[layout],
        "devices": ",".join(targets[d] for d in devices),
        "add_storage": 0,
    }
    if params.get("ashift"):
        payload["ashift"] = params["ashift"]
    if params.get("compression"):
        payload["compression"] = params["compression"]
    upid = api.nodes(node).disks.zfs.post(**payload)
    ok, message = wait(node, upid, params.get("timeout", 120)) if wait else (True, None)
    if not ok:
        raise PoolError(f"Creating pool {name} failed: {message}")
    return {"changed": True, "exists": True, "msg": f"Pool {name} is created."}


def main() -> None:
    module = create_proxmox_module(
        dict(
            node=dict(type="str", required=True),
            name=dict(type="str", required=True),
            layout=dict(type="str", required=True, choices=list(API_RAIDLEVEL)),
            devices=dict(type="list", elements="str", required=True),
            resolved=dict(type="dict", required=True),
            allow_create=dict(type="bool", default=False),
            ashift=dict(type="int", default=0),
            compression=dict(type="str", default=""),
            timeout=dict(type="int", default=120),
        )
    )
    proxmox = ProxmoxAnsible(module)
    try:
        result = ensure_pool(proxmox.proxmox_api, module.params, module.check_mode, proxmox.api_task_complete)
    except PoolError as exc:
        module.fail_json(msg=str(exc))
    except Exception as exc:  # proxmoxer raises several error types
        module.fail_json(msg=f"Proxmox API call failed: {exc}")
    module.exit_json(**result)


if __name__ == "__main__":
    main()
