# reboot

Reboots a Node only when it needs one and every guard passes.

## What it does

1. Decides that a reboot is needed when `/var/run/reboot-required` exists or
   the running kernel is not the newest installed one.
2. Refuses, with a printed reason, when any of these holds:
   - `reboot_allow` is not `true`.
   - Any VM or container is running. There is no override: stop the Guest by
     hand, then run again. This protects Unmanaged Guests such as VM 102.
   - The Node is in a Cluster that would lose quorum while it is down. Two
     Nodes need a registered, connected QDevice to pass.
3. Otherwise reboots the Node and waits for it to return.

The play that calls this role runs one Node at a time. The role never stops or
migrates a Guest, and it never reboots in check mode.

## Inputs

See `meta/argument_specs.yml`. Pass `-e reboot_allow=true` for one run only.

## Unverified on PVE 9

Confirm after a kernel upgrade that Proxmox creates the reboot-required marker.
The kernel comparison covers the case where it does not.

## Check mode

Check mode runs the read-only probes and prints the decision. It never reboots.
