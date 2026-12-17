# fail2ban

Bans addresses that fail SSH or Proxmox web UI logins repeatedly.

## What it does

1. Stops the run if `fail2ban_ignore_networks` is empty.
2. Installs `fail2ban` and `python3-systemd`, because Debian 13 logs to the
   journal and has no `auth.log`.
3. Replaces `/etc/fail2ban/filter.d/proxmox.conf` and
   `/etc/fail2ban/jail.d/10-homelab.conf`.
4. Enables the service and restarts it when a file changed.

The `sshd` jail and the `proxmox` jail read the journal. The management network
is in `ignoreip`, so it is never banned.

## Inputs

See `meta/argument_specs.yml`. `fail2ban_ignore_networks` has no default; the
playbook passes `management_network` from `vars/shared.yml`.

## Unverified on PVE 9

The `proxmox` filter matches `pvedaemon` messages in the journal. Confirm it on
a Node after the first real run:

```shell
fail2ban-client status proxmox
fail2ban-regex systemd-journal proxmox
```

## Check mode

Check mode shows the diff of both files. It cannot show whether Fail2ban
accepts them, or whether the filter matches a real failed login.
