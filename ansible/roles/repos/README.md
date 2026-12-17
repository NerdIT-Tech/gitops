# repos

Points a Node at the Proxmox no-subscription package repository.

## What it does

1. Stops the run if the Proxmox archive keyring is missing, which means the
   host is not a Proxmox VE 9 Node.
2. Writes `pve-no-subscription.sources` in deb822 format for Debian `trixie`.
3. Rewrites `pve-enterprise.sources` and `ceph.sources` with `Enabled: false`,
   so `apt update` stops failing with HTTP 401.
4. Refreshes the package index when a file changed.

## Inputs

See `meta/argument_specs.yml`. All inputs have defaults.

## Scope

The role is for Nodes. The QDevice host is not a Proxmox host and has no
Proxmox keyring, so the role stops there by design. Do not add it to that host.

## Check mode

Check mode shows the diff of the three files. It cannot show whether
`apt update` succeeds against the new repository.
