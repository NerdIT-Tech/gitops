# hostname

Makes the Node's name match the inventory: the host name, `/etc/hostname` and
the `/etc/hosts` line. The name is the Proxmox Node name, so every later role
needs it to be final.

This role replaces the `/etc/hostname` file, and it edits only these lines of
`/etc/hosts`: it removes any `127.0.1.1` line, and it sets one line,
`<address> <name>.<domain> <name>` (or `<address> <name>` without a domain), in
place of the last non-loopback line that names the host. Other lines stay.

## What it does

1. Stops the run unless `hostname_name` is a lowercase host name label.
2. Compares the running name and `/etc/hostname` with `hostname_name`.
3. If they differ, fails when the Node is in a Cluster (`/etc/pve/corosync.conf`
   exists), and fails unless `hostname_rename` is `true`.
4. Writes `/etc/hostname` and the `/etc/hosts` line.
5. When renaming, moves the Guest configurations
   (`/etc/pve/nodes/<old>/{qemu-server,lxc}/*.conf`) to `/etc/pve/nodes/<new>/`.
6. Warns that a reboot is needed. It never reboots.

If the name already matches, the role changes nothing beyond the `/etc/hosts`
line, so a second run reports no change.

## Inputs

See `meta/argument_specs.yml`. The play passes `hostname_name` as
`inventory_hostname_short | lower` and `hostname_address` as `ansible_host`.
`hostname_domain` is empty by default; set it in
`inventory/group_vars/nodes/hostname.yml`. Pass `-e hostname_rename=true` only
when you mean to rename a standalone Node.

## Rename procedure

The role follows the Proxmox wiki page
[Renaming a PVE node](https://pve.proxmox.com/wiki/Renaming_a_PVE_node):
edit `/etc/hosts` and `/etc/hostname`, reboot, then move the Guest
configuration, because pmxcfs cannot rename a non-empty folder. The role
moves the files before the reboot; the new Node folder is created if it is
missing, and Proxmox keeps it on boot. It does not move the certificates
(the Node generates its own) or the `rrdcached` statistics (history only).
The wiki marks a rename of a Cluster member as not recommended, so the role
refuses it.

After the reboot, run the play again. Because the old and new names then match,
nothing is left to change.

## Check mode

Every probe is read-only and runs in check mode, so check mode reports the
files it would change (with `--diff`) and the warning. It does not rename or
move anything. A Node whose name differs fails in check mode too, unless you
pass `-e hostname_rename=true`.

## Preflight

The Preflight play runs first and requires the Node to be in the Cluster, so
it fails on a vanilla standalone Node before this role runs. The cluster role
ticket must relax that assertion.
