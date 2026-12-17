# zfs

Creates the ZFS pool on each Node and defines the Cluster-wide Proxmox storage
once. [ADR 0003](../../../docs/adr/0003-let-ansible-create-and-join-the-cluster.md)
covers Cluster changes; this role only adds a storage definition.

## What it does

1. Reads the imported pools. If a pool named `zfs_pool_name` exists and
   `zfs_disks` is set, fails unless its layout and disks match the inventory.
   The role never changes an existing pool.
2. Only when `zfs_create_pool` is `true` and the pool does not exist: checks the
   disk list against the layout, resolves each disk, and fails unless every disk
   has no signature (`wipefs`, read-only) and no child device (`lsblk`). Then
   runs `zpool create`.
3. On the seed Node: if no storage named `zfs_pool_name` exists, runs
   `pvesm add zfspool` with `--nodes` set to every Node. It fails if a storage
   of that name has another type, and it fails if a Node lacks the pool and
   no creation was requested.

The pool name is the same on every Node (`zfs_storage_name` in
`vars/shared.yml`), because storage replication needs it.

## Destructive step

Creating a pool is opt-in. Plain `check` and `configure` never create one:

```shell
mise run configure -- -e zfs_create_pool=true --tags zfs
```

Run it only after you read the preview. The role refuses non-empty disks and
never passes `-f`, so `zpool create` also refuses disks it sees as in use. To
reuse a disk, wipe it yourself first.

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

- [pvesm(1)](https://pve.proxmox.com/pve-docs/pvesm.1.html): `pvesm add zfspool`
  options `--pool`, `--content`, `--nodes`, `--sparse`; `pvesm status`.
- [Storage: ZFS](https://pve.proxmox.com/wiki/Storage:_ZFS): the `zfspool`
  storage properties.
- [zpool-create(8)](https://openzfs.github.io/openzfs-docs/man/master/8/zpool-create.8.html):
  `zpool create [-o property=value] pool vdev...`, with `mirror` or `raidz`
  before the member disks.
- [zpoolprops(7)](https://openzfs.github.io/openzfs-docs/man/master/7/zpoolprops.7.html):
  `ashift`; 0 detects, 12 means 4 KiB sectors.
- [zpool-status(8)](https://openzfs.github.io/openzfs-docs/man/master/8/zpool-status.8.html):
  `-P` prints full vdev paths.
- [zpool-list(8)](https://openzfs.github.io/openzfs-docs/man/master/8/zpool-list.8.html):
  `-H`, `-o`.
- [wipefs(8)](https://man7.org/linux/man-pages/man8/wipefs.8.html): without
  `-a` or `-o`, it only lists signatures.
- [lsblk(8)](https://man7.org/linux/man-pages/man8/lsblk.8.html): `--noheadings`,
  `--list`, `--paths`, `--output`.

The docs do not state the exit code of `zpool list <name>` for a missing pool, so
the role lists all pools instead. They also do not say that `lsblk` lists
partitions as children; confirm on a Node.
