# preflight

Asserts the platform before any change. It is the one place the platform is
checked.

## What it checks

- The Node runs Debian 13 and PVE 9.
- When the Node is in a Cluster (`/etc/pve/corosync.conf` exists), the Cluster is
  `preflight_cluster_name` and is quorate, and the seed Node `preflight_seed_node`
  is a member. A Node that is not in a Cluster yet passes with a note, because the
  `cluster` role creates or joins the Cluster later in the same run. Use
  `mise run cluster-check` to require membership.
- When `preflight_firewall_enable` is `true`, the address this run connects from
  is inside `preflight_management_network`.

It warns, and does not fail, when no QDevice is registered.

## Inputs

See `meta/argument_specs.yml`. `preflight_cluster_name`, `preflight_seed_node`
and `preflight_management_network` have no default; an unset value stops the run.

## Check mode

Every probe is read-only, so check mode runs them for real and the assertions
are accurate. The role changes nothing, so check mode shows nothing extra.

It cannot show whether the connecting address stays the same on the real run, for
example when you switch from VPN to the LAN in between.
