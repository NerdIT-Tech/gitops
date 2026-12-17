# Cluster runbook

This runbook takes two fresh Nodes to a Cluster with shared storage, replication, and high availability (HA). It covers the steps that Configuration does not do. Each step names the check that proves it worked.

Read [ADR 0003](adr/0003-let-ansible-create-and-join-the-cluster.md) first. It sets the limits of what Ansible does to the Cluster.

## Before you start

- Finish [One-time bootstrap](bootstrap.md), including the Bootstrap key-install step on both Nodes.
- Fill in [Reservations](reservations.md) and [Hardware](hardware.md). Reserve the Node addresses on the router before you rename anything.
- Make sure both Nodes have the same disk layout for the ZFS pool.
- Make sure neither Node has Guests, except on the Seed after you create the Cluster.

## Order of commands for a vanilla install

Run these from the repository root with the Secrets unlocked (`mise run unlock`). Use `--limit` and `--tags` to keep each run small. Each `check` run is a dry run; run `configure` only after you read its diff.

1. Baseline and rename (section 1). Only the first Node needs a rename, and only when its name is not `pve01`:

   ```shell
   mise run check -- --limit pve01 --tags hostname -e hostname_rename=true
   mise run configure -- --limit pve01 --tags hostname -e hostname_rename=true
   ```

   Reboot pve01 by hand, then run `mise run cluster-check -- --limit pve01` to see that the name took effect.
2. Everything except the destructive switches. This applies the baseline roles (`ssh`, `repos`, `chrony`) and creates the Cluster and joins pve02 (section 2 and 3):

   ```shell
   mise run check
   mise run configure
   mise run cluster-check
   ```

   The `zfs` role runs in this pass but creates nothing: without `zfs_create_pool` it reports the missing pool and defines no storage.
3. ZFS pool and storage (section 5). Fill in the disk lists first, then:

   ```shell
   mise run check -- --tags zfs -e zfs_create_pool=true
   mise run configure -- --tags zfs -e zfs_create_pool=true
   ```

4. QDevice (section 4): `mise run configure -- --tags qdevice`, then `mise run cluster-check`.

Optional: install package updates one Node at a time. Reboot a Node if the role says so, wait for `mise run cluster-check` to pass, then do the next Node:

```shell
mise run check -- --limit pve01 --tags upgrade -e upgrade_run=true
mise run configure -- --limit pve01 --tags upgrade -e upgrade_run=true
```

Reboot only after step 1 or after an upgrade that reports a new kernel. The `reboot` role reboots a Node only with `-e reboot_allow=true`, and refuses while any Guest runs or when the Cluster would lose quorum. Never pass `hostname_rename`, `zfs_create_pool`, `upgrade_run`, `reboot_allow` or `firewall_enable_switch` on a routine run.

## 1. Rename the first Node to pve01

Rename before you create the Cluster. A Node name is hard to change after the Node joins. The `hostname` role in the Baseline play does the rename.

The role sets the host name to the lowercase short inventory name and writes one `/etc/hosts` line that maps the Node address (`ansible_host`, which must be an IPv4 address) to the name, never to `127.0.1.1`. If the Node already has the right name, the role changes nothing. The comparison ignores case and a domain suffix.

A rename is opt-in, because it moves the Guest configurations and needs a reboot:

1. Run the commands in step 1 of the order above. The role fails without `-e hostname_rename=true` when the name differs, and always fails when the Node is already in a Cluster.
2. Reboot the Node by hand. The role only reports that a reboot is needed.
3. Check that `hostname` prints `pve01` and `hostname --ip-address` prints the reserved address.

To rename by hand instead, run `hostnamectl set-hostname pve01`, edit `/etc/hosts` so `pve01` resolves to the reserved address and not to `127.0.1.1`, and move `/etc/pve/nodes/OLD_NAME/qemu-server` and `lxc` contents to the new Node folder. Then reboot and run the checks in step 3. The role then does nothing.

The second Node is already named `pve02`. Keep every host name lowercase.

## 2. Create the Cluster and 3. join pve02 (one Ansible run)

The `cluster` role in the Join play does both steps. pve01 is the Seed. The role creates the Cluster there through the Proxmox API when pve01 is in no Cluster, then joins pve02 the same way. Both calls sign in as root with `PROXMOX_ROOT_PASSWORD` from the Secrets file, which must be the same on both Nodes. pve02 must be empty, because a Node with Guests cannot join.

1. Confirm that pve02 has no Guests. The role also checks this and refuses to join otherwise.
2. Run `mise run check`, then `mise run configure`. Set the Cluster name first as `cluster_name` in `ansible/vars/shared.yml`. You cannot change it later.
3. Run `mise run cluster-check`. Both Nodes must be members.

To do the steps by hand instead, run `pvecm create CLUSTER_NAME` on pve01 and `pvecm add PVE01_ADDRESS` on pve02. The role then does nothing on a Node that is already a member.

Do not run the QDevice play (step 4) before pve02 has joined. A registered QDevice blocks a join (ADR 0003).

## 4. Register the QDevice

Configuration installs the QDevice packages and registers the QDevice from the Seed. The QDevice host is `qdevice01`. Its address comes from [Reservations](reservations.md).

1. Make sure root can reach `qdevice01` over SSH from pve01.
2. Run `mise run configure`.
3. Run `mise run cluster-check`. Expected votes must be 3 and the QDevice must be connected and voting.

A registered QDevice blocks a later join. To add a third Node, remove the QDevice first, join the Node, and register the QDevice again.

## 5. Create the ZFS pool and storage

The `zfs` role creates the pool on each Node and defines the Cluster-wide storage once, from the Seed. The pool has the same name on every Node (`zfs_storage_name` in `ansible/vars/shared.yml`), because shared storage and replication need it.

1. Per Node, copy `ansible/inventory/host_vars/pve01.yml.example` to `ansible/inventory/host_vars/pve01.yml` (and `pve02.yml`). Set `zfs_layout` and `zfs_disks`. Find the real `/dev/disk/by-id/` paths with `ls -l /dev/disk/by-id/ | grep -v -- -part` on each Node. Both Nodes need the same disk layout.
2. Run `mise run check -- --tags zfs -e zfs_create_pool=true`, then the same with `configure`. The `pve_zfs_pool` module refuses to create a pool unless every disk is unused and has no partition table and no partitions. Wipe a disk yourself if you are sure it holds nothing you need. An existing pool of the same name is left alone, and the role fails if its layout differs from the inventory.
3. Run `mise run cluster-check`. It asserts that the storage is active on each Node.

The role defines the storage only when every Node has the pool, and it skips an existing storage. Do not define the storage again on pve02: the Cluster configuration is shared, so a second definition replaces the first.

To do it by hand instead, run these commands. Replace `POOL_NAME` and `DISK` with your values:

1. On each Node, create the pool. Use the stable `/dev/disk/by-id/` path for `DISK`. Add `mirror` and a second disk if the Node has one.

   ```shell
   zpool create -o ashift=12 POOL_NAME DISK
   ```

2. Define the storage once, for the whole Cluster, on pve01:

   ```shell
   pvesm add zfspool POOL_NAME --pool POOL_NAME --content images,rootdir --nodes pve01,pve02
   ```

## 6. Set up replication

Replication copies each Guest disk to the other Node every 15 minutes. After a failover, the Guest restarts from the last copy, so it can lose up to 15 minutes of data.

1. For each Guest, create a job that targets the other Node:

   ```shell
   pvesr create-local-job GUEST_ID-0 TARGET_NODE --schedule '*/15'
   ```

   Replace `GUEST_ID` with the Guest ID and `TARGET_NODE` with the Node that does not run the Guest.
2. Check the job with `pvesr status`. The last sync must be recent and the fail count must be 0.

## 7. Add an HA rule

HA restarts a Guest on the surviving Node. The rule must span both Nodes.

1. In the web interface, open **Datacenter**, then **HA**.
2. Add the Guest as an HA resource.
3. Add a node-affinity rule that lists both pve01 and pve02. Give the Node you prefer a higher priority.
4. Check that the resource state is `started`.

With two Nodes and a QDevice, the Cluster keeps quorum when one Node fails. If the QDevice and a Node fail together, the Cluster loses quorum and HA stops.

## 8. Store the API token without a plaintext copy

The Secrets file holds the Proxmox API tokens. Never write a token to disk in plaintext, and never paste one into a shell command that the shell saves in history.

1. Run `mise run unlock`.
2. Open the Secrets file in the SOPS editor: `sops secrets/secrets.enc.yaml`.
3. On a Node, create the token. The command prints the secret once:

   ```shell
   pveum user token add iac@pve ansible --privsep 1
   ```

4. Copy the secret straight into the editor, under `PROXMOX_TOKEN_SECRET`. Save and close the editor.
5. Clear your terminal and your clipboard.
6. Repeat for the OpenTofu token and `PROXMOX_VE_API_TOKEN`.
7. Run `mise run lock`.

If you lose a secret, delete the token with `pveum user token remove` and create it again. The secret cannot be read back.

## 9. Run the failover drill

The drill proves that the Cluster survives the loss of one Node. Run it when no one needs the Guests.

1. Run `mise run cluster-check`. It must pass on both Nodes.
2. Power off pve02 (or pve01) without a clean shutdown of the Cluster.
3. Wait about two minutes. HA fences the Node and restarts its Guests on the survivor.
4. Run the survivor check: `mise run cluster-check -- --limit pve01 -e cluster_check_survivor=true`. Replace `pve01` with the Node that is still running. The Cluster must be quorate with 2 of 3 votes, and the Guests must run.
5. Power the failed Node back on.
6. Run `mise run cluster-check` again. Both Nodes must be members, and the QDevice must be voting.
7. Check `pvesr status`. Replication resumes in the other direction until you move the Guests back.

## Rollback notes

- **Before step 3.** Delete the Cluster on pve01 with `pvecm delnode` only if no other Node has joined. Otherwise, reinstall pve01. Cluster removal is outside what Ansible does (ADR 0003).
- **After step 3.** Do not remove a Node from a running Cluster by editing files. Power off the Node, then run `pvecm delnode NODE_NAME` from the other Node. Reinstall the removed Node before you use it again, and never power it back on in the same network with its old Cluster state.
- **QDevice.** Run `pvecm qdevice remove` on the Seed. The Cluster then has 2 votes, and the loss of either Node stops quorum.
- **ZFS and replication.** Remove the replication jobs and the HA resource before you destroy the pool. Destroying a pool deletes its Guest disks.
- **Tokens.** Delete the token with `pveum user token remove`, and remove its key from the Secrets file.
