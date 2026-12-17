# zfs

Creates the ZFS pool on each Node and defines the Cluster-wide Proxmox storage
once. [ADR 0003](../../../docs/adr/0003-let-ansible-create-and-join-the-cluster.md)
covers Cluster changes; this role only adds a storage definition.

## What it does

1. Resolves each disk in `zfs_disks` to the device it points to, then runs the
   `pve_zfs_pool` module, which uses the Proxmox API. If a pool named
   `zfs_pool_name` exists and `zfs_disks` is set, it fails unless the layout and
   disks match the inventory. The role never changes an existing pool.
2. Only when `zfs_create_pool` is `true` and the pool does not exist: the module
   checks the disk list against the layout and fails unless every disk is
   unused, has no partition table and has no partitions. Then it creates the
   pool with `POST /nodes/<node>/disks/zfs`.
3. On the seed Node: if no storage named `zfs_pool_name` exists, defines it with
   `community.proxmox.proxmox_storage` for every Node. It fails if a storage of
   that name has another type, and it fails if a Node lacks the pool and no
   creation was requested.

The pool name is the same on every Node (`zfs_storage_name` in
`vars/shared.yml`), because storage replication needs it.

## Destructive step

Creating a pool is opt-in. Plain `check` and `configure` never create one:

```shell
mise run configure -- -e zfs_create_pool=true --tags zfs
```

Run it only after you read the preview: check mode runs the same disk checks
and says the pool would be created. The module refuses a disk that is in use,
has a partition table or has partitions, and it never wipes a disk. To reuse a
disk, wipe it yourself first.

## Inputs

See `meta/argument_specs.yml`. `zfs_pool_name` has no default; the playbook
passes it from `zfs_storage_name`. Set `zfs_disks` and `zfs_layout` per Node in
`inventory/host_vars/<node>.yml`; see `host_vars/pve01.yml.example`. Use
`/dev/disk/by-id` paths, never `/dev/sdX`. Layouts: `single` (one disk),
`mirror` (2 or more), `raidz1` (3), `raidz2` (4), `raidz3` (5 or more).
Existing pools are recognized only in these shapes, by their by-id paths.

Find the real ids on a Node with `ls -l /dev/disk/by-id/` and
`lsblk -o NAME,MODEL,SERIAL,SIZE`.

## Play placement

The role has its own play, `ZFS`, after Join and before QDevice. The Join play
runs one Node at a time, but the storage step must run after every Node has its
pool, so the ZFS play runs on all Nodes at once; the seed Node runs the storage
step after the pool steps finish on every Node. Run the role with `--limit` and
the storage step cannot see the other Nodes' pools and fails.

## Check mode

Every read runs for real. Pool creation and storage definition are previewed
only. The storage step needs a pool on every Node, so when check mode would
create a pool, it skips the storage definition and cannot show it.

## Not covered

Replication and HA rules (ADR 0001) and the API token (runbook step 8).
Removing or reshaping a pool, and changing a storage that exists.

## Sources

- [Proxmox VE API viewer](https://pve.proxmox.com/pve-docs/api-viewer/): `POST
  /nodes/{node}/disks/zfs` takes `name`, `raidlevel`, `devices`, `ashift`,
  `compression` and `add_storage`, and needs `Sys.Modify` on `/`;
  `GET /nodes/{node}/disks/list` lists disks with `used`, `gpt` and `parent`;
  `GET /nodes/{node}/disks/zfs/{name}` returns the pool configuration.
- [community.proxmox.proxmox_storage](https://docs.ansible.com/projects/ansible/latest/collections/community/proxmox/proxmox_storage_module.html):
  `type: zfspool` with `zfspool_options` (`pool`, `sparse`), `content`, `nodes`.

## Verification status

Written without a live Node. Lint, syntax check and the unit tests for the module
in `ansible/tests` pass; the tests replace the API with a mock. These points
have not run against a real PVE 9 Node, and the first run should check them:

- Whether `POST /nodes/{node}/disks/zfs` accepts the device names the module
  sends, and what it does to a disk that is already empty.
- Whether the pool detail names its disks in the way `pool_layout` expects, so
  that an existing pool compares equal to the inventory.
- Whether `Datastore.Allocate` and `Sys.Modify` are enough for the Ansible token.
