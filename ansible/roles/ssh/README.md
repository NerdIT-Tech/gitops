# ssh

Makes root SSH login key-only.

## What it does

1. Stops the run if `/etc/ssh/sshd_config` has no `Include` line for the
   drop-in directory.
2. Confirms every key in `ssh_authorized_keys` is installed for root. If one
   is missing, the run stops before it writes anything, so root's password
   login stays on.
3. Writes `10-root-key-only.conf`: root may log in only with a key.
4. Writes `20-no-password-login.conf`: password login off.

Each file is checked with `sshd -t` before it is written, and the daemon is
reloaded only after that.

Install the key first, with the Bootstrap command in `docs/bootstrap.md`.

## Inputs

See `meta/argument_specs.yml`. `ssh_authorized_keys` has no default.

## Check mode

Check mode shows the diff of both drop-in files, but it cannot show:

- Whether the daemon accepts the new files. `sshd -t` runs on a temporary copy
  during a real run only.
- Whether the reload works, or whether you can still log in afterwards.
- Whether the drop-in survives a package upgrade.

On Proxmox, root's `authorized_keys` is shared across the Cluster, so a key
installed on one Node appears on all.
