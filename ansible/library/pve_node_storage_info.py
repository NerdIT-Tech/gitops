#!/usr/bin/python
"""Report the storages of one Proxmox VE Node, with their status on that Node."""

from __future__ import annotations

DOCUMENTATION = r"""
module: pve_node_storage_info
short_description: Read the storages of one Proxmox VE Node and whether each is active
description:
  - Calls C(GET /nodes/<node>/storage) with proxmoxer.
  - C(community.proxmox.proxmox_storage_info) lists the storage configuration of the
    Cluster. It does not say whether a storage is active on one Node, so this module does.
options:
  node:
    description: Name of the Node to ask.
    type: str
    required: true
extends_documentation_fragment:
  - community.proxmox.proxmox.actiongroup_proxmox
  - community.proxmox.proxmox.documentation
  - community.proxmox.attributes
  - community.proxmox.attributes.info_module
author:
  - homelab-iac
"""

EXAMPLES = r"""
- name: Read the storages of pve01
  pve_node_storage_info:
    api_host: 192.168.1.214
    node: pve01
  register: storages
"""

RETURN = r"""
storages:
  description: Mapping of storage name to its type and status on the Node.
  returned: always
  type: dict
  sample: {"tank": {"type": "zfspool", "status": "active"}}
"""

from ansible.module_utils.basic import AnsibleModule  # noqa: E402,F401
from ansible_collections.community.proxmox.plugins.module_utils.proxmox import (  # noqa: E402
    ProxmoxAnsible,
    create_proxmox_module,
)


def storage_status(entries: list) -> dict:
    """Turn the `data` list of `GET /nodes/<node>/storage` into name -> type and status."""
    return {
        e["storage"]: {
            "type": e.get("type"),
            "status": "active" if e.get("active") else "inactive",
        }
        for e in entries or []
        if e.get("storage")
    }


def main() -> None:
    module = create_proxmox_module(dict(node=dict(type="str", required=True)))
    proxmox = ProxmoxAnsible(module)
    try:
        entries = proxmox.proxmox_api.nodes(module.params["node"]).storage.get()
    except Exception as exc:  # proxmoxer raises several error types
        module.fail_json(msg=f"Unable to read the storages of {module.params['node']}: {exc}")
    module.exit_json(changed=False, storages=storage_status(entries))


if __name__ == "__main__":
    main()
