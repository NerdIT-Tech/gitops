# cluster

Creates the Cluster on the seed Node and joins every other Node to it.
[ADR 0003](../../../docs/adr/0003-let-ansible-create-and-join-the-cluster.md)
allows these changes to the Cluster and sets their limits.

## What it does

A Node is in a Cluster when `/etc/pve/corosync.conf` exists.

- All Nodes: fails when the Node already belongs to a Cluster with another
  name. Does nothing when the Node already belongs to `cluster_name`.
- Seed Node (the one host in `cluster_seed_group`), not in a Cluster: fails when
  a QDevice database exists, then creates the Cluster with
  `community.proxmox.proxmox_cluster` (`cluster_name`, `link0: <ansible_host>`).
- Any other Node, not in a Cluster: fails when the Node has Guests
  (`community.proxmox.proxmox_vm_info`) or when the seed Node has a registered
  QDevice, then joins with `proxmox_cluster` (`master_ip` is the seed address,
  with the seed's certificate fingerprint).

`proxmox_cluster` returns as soon as the API accepts a create or join, while
the Proxmox task still runs. After each one, the role reads the Cluster status
until the Cluster is quorate and the Node is a member, for up to
`cluster_wait_retries` times `cluster_wait_delay` seconds (5 minutes by
default). A Rehearsal found this race: without the wait, the next Node found the
seed with no Cluster yet.

The Join play is `serial: 1` and lists the seed Node first in the inventory, so
the Cluster exists before another Node joins. A joining Node fails, with a clear
message, when the seed Node has no Cluster.

## How the create and join authenticate

The API endpoints for create and join need the root password, and a Node that
is not in the Cluster yet does not know the API token. The role signs in as
`root@pam` with `cluster_root_password`, which `site.yml` takes from
`PROXMOX_ROOT_PASSWORD` in the Secrets file. The password must be the same on
every Node, and the join sends it as the seed Node's password too. The role
reads the seed Node's certificate (`/etc/pve/local/pve-ssl.pem`) and passes its
SHA-256 fingerprint, so the join does not trust a certificate on first use. The
tasks do not log the password.

## Inputs

See `meta/argument_specs.yml`. `cluster_name` has no default; `site.yml` takes it
from `vars/shared.yml`, the one place the name is set. `preflight` reads the same
value.

## Check mode

The probes are read-only and run for real. `proxmox_cluster` supports check
mode and reports that the Node would join. When the seed Node has no Cluster yet, a check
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

- [community.proxmox.proxmox_cluster](https://docs.ansible.com/projects/ansible/latest/collections/community/proxmox/proxmox_cluster_module.html):
  `cluster_name`, `link0`, `master_ip`, `fingerprint`, `master_api_password`.
- [Cluster Manager](https://pve.proxmox.com/wiki/Cluster_Manager): the default
  join authenticates against the API with the root@pam password; a joining Node
  cannot hold Guests; the Cluster name cannot be changed.

## Verification status

Written without a live Node. Lint and syntax check pass. These points have not
run against a real PVE 9 Node, and the first run should check them:

- That `proxmox_cluster` creates the Cluster and joins from a Node that has no
  API token, signing in as `root@pam`.
- That the SHA-256 fingerprint from `community.crypto.x509_certificate_info` is
  in the form the join endpoint accepts.
- That one root password works on both Nodes.
