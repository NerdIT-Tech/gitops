# cluster

Creates the Cluster on the seed Node and joins every other Node to it.
[ADR 0003](../../../docs/adr/0003-let-ansible-create-and-join-the-cluster.md)
allows these changes to the Cluster and sets their limits.

## What it does

A Node is in a Cluster when `/etc/pve/corosync.conf` exists.

- All Nodes: fails when the Node already belongs to a Cluster with another
  name. Does nothing when the Node already belongs to `cluster_name`.
- Seed Node (the one host in `cluster_seed_group`), not in a Cluster: fails when
  a QDevice database exists, then runs
  `pvecm create <cluster_name> --link0 <ansible_host>`.
- Any other Node, not in a Cluster: fails when the Node has Guests
  (`*.conf` in `/etc/pve/qemu-server` or `/etc/pve/lxc`) or when the seed Node
  reports a registered QDevice, then joins with
  `pvecm add <seed address> --use_ssh --link0 <ansible_host>`.

The Join play is `serial: 1` and lists the seed Node first in the inventory, so
the Cluster exists before another Node joins. A joining Node fails, with a clear
message, when the seed Node has no Cluster.

## How the join authenticates

By default `pvecm add` prompts for the root@pam password of the existing Node.
This repo stores no root password, so the role uses `--use_ssh`, the legacy join
that needs root SSH login "with password or key" on the existing Node. The role
sets that up for one join and removes it afterwards:

1. It creates `/root/.ssh/id_ed25519` on the joining Node when none exists.
2. It records the seed Node's SSH host key in the joining Node's `known_hosts`,
   read over the Ansible connection, so the join does not trust a key on first use.
3. It adds the joining Node's public key, with the comment
   `cluster_join_key_comment`, to root's `authorized_keys` on the seed Node.
4. It runs `pvecm add`.
5. It removes that line from the seed Node, even when the join failed.

The seed Node must allow root login with a key. The `ssh` role sets
`PermitRootLogin prohibit-password`, which is enough. You provide nothing at
run time. The role does not use `--fingerprint`, which belongs to the API join.

## Inputs

See `meta/argument_specs.yml`. `cluster_name` has no default; `site.yml` takes it
from `vars/shared.yml`, the one place the name is set. `preflight` reads the same
value.

## Check mode

Every probe is read-only and runs for real. `pvecm create`, `pvecm add` and the
temporary key steps are skipped. When the seed Node has no Cluster yet, a check
of a non-seed Node prints a note instead of failing, because the real run
creates the Cluster first.

## Not covered

- The role does not remove a Node or delete a Cluster.
- Renaming a Node or changing its address after it joins is not possible
  ([Cluster Manager](https://pve.proxmox.com/wiki/Cluster_Manager)); the
  `hostname` role must have run first.
- The QDevice check on the seed Node, before creation, looks for
  `/etc/corosync/qdevice/net/nssdb`. That is a leftover-state guard, not a
  Cluster status read.

## Sources

- [pvecm(1)](https://pve.proxmox.com/pve-docs/pvecm.1.html): `pvecm create`
  takes `<clustername>` and `--link[n]`; `pvecm add` takes `<hostname>`,
  `--use_ssh` ("Always use SSH to join, even if peer may do it over API") and
  `--link[n]`.
- [Cluster Manager](https://pve.proxmox.com/wiki/Cluster_Manager): the default
  join authenticates against the API with the root@pam password; `--use_ssh`
  needs root SSH login with password or key on the existing Node; a joining Node
  cannot hold Guests; the Cluster name cannot be changed.

## Verification status

Written without a live Node. Lint and syntax check pass. The flags come from the
pages above; the SSH join, the `known_hosts` handling and the `authorized_keys`
cleanup have not run against a real PVE 9 Node.
