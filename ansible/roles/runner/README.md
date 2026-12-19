# runner

Turns a Debian 13 Guest into the Runner: a self-hosted GitHub Actions runner
that takes one job per registration ([ADR 0006](../../../docs/adr/0006-reach-the-cluster-from-ci-through-a-self-hosted-runner.md)).

Only the hand-run play `ansible/runner.yml` uses this role. CI never runs it.

## What it does

1. Stops the run if the App client ID or the App private key is missing.
2. Installs the packages that the runner and the jobs need, and turns IPv6
   off, because the Runner's firewall rules cover IPv4 only.
3. Creates the unprivileged `runner` user, with no sudo and no cron.
4. Downloads the pinned `actions/runner` tarball and checks its SHA-256.
5. Writes the GitHub App private key to `/etc/actions-runner/app.pem`
   (root only, mode 0600).
6. Installs the `actions-runner` service. Each run of the service does this:
   1. Kills every process of the `runner` user, empties its home and
      `/dev/shm`, and unpacks a fresh copy of the tarball.
   2. Signs a JWT with the App key, gets an installation token, and asks
      GitHub for a just-in-time runner configuration in the runner group.
   3. Runs one job as `runner`, with a private `/tmp`.
   4. Resets again. systemd starts the next run after 30 seconds.

A job can't read the App key or the installation token. It can't leave
anything behind for the next job either: no process, no file in its home, no
change to the runner binaries.

## Host key

The Runner uses DHCP, so Ansible checks its host key under the name
`runner01`, not under its address. After you create or rebuild the Runner,
read its key through the guest agent, which doesn't trust the network, and
add it under that name:

```sh
ssh root@<node> 'qm guest exec 200 -- cat /etc/ssh/ssh_host_ed25519_key.pub' \
  | jq -r '."out-data"' | awk '{print "runner01", $1, $2}' >> ~/.ssh/known_hosts
```

## Inputs

See `meta/argument_specs.yml`. `runner_org`, `runner_app_client_id`,
`runner_app_private_key`, and `runner_group` have no default.

## Updates

Bump `runner_version` and `runner_sha256` together. A running job is killed
when the play restarts the service, so run the play while no Cluster job runs.

If GitHub makes an outdated runner update itself, the update lands in the
per-job copy, and the next reset puts the pinned version back. Keep the pin
current; ADR 0006 expects queued jobs once it falls about 30 days behind.

## Check mode

Check mode shows each file that would change, but it can't show:

- Whether GitHub accepts the App key, or whether the runner group exists. The
  service log shows both: `journalctl -u actions-runner`.
- Whether the service starts on a new Runner, because the unit doesn't exist
  yet.
