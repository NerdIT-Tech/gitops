# chrony

Syncs a host's clock from the local Chrony server.

## What it does

1. Stops the run if `chrony_server` is empty.
2. Installs the `chrony` package.
3. Replaces `/etc/chrony/chrony.conf` so the server is the only time source.
4. Enables and starts the service, and restarts it when the file changed.

## Inputs

See `meta/argument_specs.yml`. `chrony_server` has no default; the playbook
passes it from `time_server` in `vars/shared.yml`. That value is a
placeholder until the router serves time.

## Scope

Works on Nodes and on the QDevice host (any Debian or Ubuntu machine).

## Check mode

Check mode shows the diff of the configuration file. It cannot show whether
the server answers. Run `chronyc tracking` on the host to confirm.
