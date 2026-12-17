# upgrade

Runs an `apt dist-upgrade` on a Node, only when you ask for it.

## What it does

1. Does nothing unless `upgrade_run` is true. A plain `check` or `configure`
   only prints a note that the upgrade was skipped.
2. With `-e upgrade_run=true`, installs all pending updates with
   `apt dist-upgrade`. It keeps existing configuration files
   (`force-confold`), so the upgrade does not overwrite files that Ansible
   manages and never stops to ask a question.
3. Compares the running kernel with the newest installed kernel and reports
   when a reboot is needed. It never reboots the Node.

## Use

```shell
mise run check -- --limit pve01 --tags upgrade -e upgrade_run=true
mise run configure -- --limit pve01 --tags upgrade -e upgrade_run=true
```

The Baseline play runs one Node at a time (`serial: 1`), so the Nodes upgrade
in turn. Upgrade one Node, reboot it if the role says so, check the Cluster
with `mise run cluster-check`, and only then upgrade the next one. With two
Nodes and a QDevice, rebooting both Nodes at the same time loses quorum.

## Inputs

See `meta/argument_specs.yml`. Pass `upgrade_run` with `-e` for one run. Do not
set it in the inventory.

## Order

The role runs after `repos`, so it uses the no-subscription repository, and
before `chrony`.

## Check mode

Check mode simulates the upgrade and shows which packages would change. It
cannot show whether a package's install scripts succeed.

## Not covered

- The role does not reboot the Node or restart Guests. The `reboot` role does that, with guards.
- It does not run `apt autoremove`.
- It has not run on a real Node.
