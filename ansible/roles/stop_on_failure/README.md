# stop_on_failure

Stops a `site.yml` run when an earlier play failed a host.

## Why it exists

`any_errors_fatal: true` ends only the play where a host fails. When the last
batch of a `serial: 1` play fails, Ansible ends that play, and the next play
still runs on the hosts of the earlier batches. For example, if pve02 is
unreachable in Join, the ZFS play would still run on pve01.

## What it does

It fails every host of the play when `ansible_play_hosts` is shorter than
`ansible_play_hosts_all`, which happens only after a host failed or was
unreachable in an earlier play. With `any_errors_fatal: true`, every host then
fails, and the later plays have no hosts left.

`site.yml` lists it first in every play but the first, with `tags: [always]`,
so `--tags` and `--skip-tags` never drop it. It doesn't fire under `--limit`,
because both variables ignore the limit, or in check mode.

## Inputs

None.
