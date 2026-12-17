#!/usr/bin/python
"""Register the QDevice with the Cluster, once."""

from __future__ import annotations

DOCUMENTATION = r"""
module: pve_qdevice
short_description: Register an external QDevice with a Proxmox VE Cluster
description:
  - Runs C(pvecm qdevice setup) on the Node, unless a QDevice is already registered.
  - The Proxmox VE API has no endpoint that registers a QDevice, so this module wraps the CLI.
    It adds what a bare C(command) task lacks, namely a check on the address, a registration test that
    does not depend on the output text, and check mode.
  - Run it on the Seed only, as root. The setup connects to the QDevice host over SSH.
options:
  address:
    description: Address of the QDevice host, as the Nodes reach it.
    type: str
    required: true
  registered_path:
    description: File that exists once a QDevice is registered on the Node.
    type: path
    default: /etc/corosync/qdevice/net/nssdb
attributes:
  check_mode:
    support: full
author:
  - homelab-iac
"""

EXAMPLES = r"""
- name: Register the QDevice from the Seed
  pve_qdevice:
    address: 192.168.1.20
"""

RETURN = r"""
registered:
  description: Whether a QDevice was registered before the run.
  returned: always
  type: bool
"""

import ipaddress  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402

from ansible.module_utils.basic import AnsibleModule  # noqa: E402

_HOSTNAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$")


def valid_address(value: str) -> bool:
    """Return whether `value` is an IP address or a host name.

    The check keeps a value that starts with `-` out of the command line.
    """
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return bool(_HOSTNAME.match(value)) and len(value) <= 253


def setup_command(address: str) -> list:
    """Return the argv that registers the QDevice."""
    return ["pvecm", "qdevice", "setup", address]


def main() -> None:
    module = AnsibleModule(
        argument_spec=dict(
            address=dict(type="str", required=True),
            registered_path=dict(type="path", default="/etc/corosync/qdevice/net/nssdb"),
        ),
        supports_check_mode=True,
    )
    address = module.params["address"]
    if not valid_address(address):
        module.fail_json(msg=f"address must be an IP address or a host name, not {address!r}.")
    if os.path.exists(module.params["registered_path"]):
        module.exit_json(changed=False, registered=True, msg="A QDevice is already registered.")
    if module.check_mode:
        module.exit_json(changed=True, registered=False, msg="The QDevice would be registered.")
    rc, out, err = module.run_command(setup_command(address))
    if rc != 0:
        module.fail_json(msg="pvecm qdevice setup failed.", rc=rc, stdout=out, stderr=err)
    module.exit_json(changed=True, registered=False, msg="The QDevice is registered.", stdout=out)


if __name__ == "__main__":
    main()
