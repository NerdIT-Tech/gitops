# firewall

Writes the Proxmox firewall files. It turns the firewall on only when asked.

## What it does

1. Stops the run if the management network or the Node addresses are empty.
2. On the one host with `firewall_write_cluster_file: true`, replaces
   `/etc/pve/firewall/cluster.fw`. `/etc/pve` is shared by the Cluster, so one
   writer avoids two Nodes fighting over the file.
3. On every Node, replaces its own `<node>.fw`.
4. Runs `pve-firewall compile`, which fails on a rule it cannot parse.

The Proxmox cluster file system refuses the `chmod` and the rename that
`template` and `copy` use, even with `unsafe_writes`. The role renders each
file, compares it with a `copy` task that always runs in check mode, and writes
only a file that differs, in place, with `cat`.

The cluster file sets `policy_in: DROP`, `policy_out: ACCEPT` and
`policy_forward: ACCEPT`, and allows:

- SSH, the web UI (TCP 8006) and ping from the management network.
- Corosync (UDP 5405 to 5412), SSH, the web UI and migration (TCP 60000 to
  60050) between the Nodes.

The QDevice needs no rule on a Node: the Nodes connect out to it on TCP 5403,
and outbound traffic is allowed.

## Guests

The role writes no `<vmid>.fw` file. A Guest with no firewall file of its own,
such as an Unmanaged Guest, keeps its network traffic as it is.

## Enabling

`enable` in `cluster.fw` is `0` unless you pass `-e firewall_enable=true`. The
preflight role then refuses to run when your address is outside the management
network. Follow the first-run checklist in `docs/first-run.md` first.

## Unverified on PVE 9

- That the QDevice port is TCP 5403.
- That `policy_forward` is accepted in `cluster.fw` on your PVE 9 build.

## Check mode

Check mode shows the diff of both files. It cannot show whether Proxmox
accepts them, so `pve-firewall compile` runs only in a real run.
