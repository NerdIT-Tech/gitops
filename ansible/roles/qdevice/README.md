# qdevice

Installs the QDevice packages and registers the QDevice, so the two Nodes get a
third vote. [ADR 0003](../../../docs/adr/0003-let-ansible-create-and-join-the-cluster.md)
allows this change to the Cluster.

## What it does

- On the QDevice host (group `qdevice_host_group`): installs `corosync-qnetd`.
- On every Node: installs `corosync-qdevice`.
- On the seed Node (group `qdevice_seed_group`): runs
  `pvecm qdevice setup <qdevice_address>`, but only when `pvecm status` shows no
  QDevice. A second run changes nothing.

The QDevice host must accept root SSH from the seed Node, because
`pvecm qdevice setup` copies keys over SSH. Bootstrap the QDevice host like a
Node. The role does not remove or change a registered QDevice.

## Inputs

See `meta/argument_specs.yml`. `qdevice_address` has no default. The inventory
sets it from `qdevice_host_address` in `inventory/group_vars/all.yml`, which is
a placeholder (`192.0.2.10`) until the QDevice host has a reserved IP.

## Check mode

The status read is read-only and runs for real. Package installs are previewed.
The registration is skipped in check mode, so check mode cannot show that step.
