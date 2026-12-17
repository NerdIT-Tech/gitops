# First run

Follow this list for the first real rollout of Configuration to vanilla Nodes.
An agent runs only `mise run lint` and `mise run check`. You run `mise run configure`.

## Protect the Unmanaged Guest first

VM 102 runs on pve01 and is an Unmanaged Guest. Before the first real run:

1. In the Proxmox web UI, open VM 102, then **Options**, and set **Protection** to **Yes**. Proxmox then refuses to remove the VM or its disks.
2. Confirm that nothing in `tofu/` mentions VM 102. OpenTofu never imports it.
3. Confirm that `qm list` on pve01 shows it, and leave it running.

The `cluster` role refuses to join a Node that has Guests, and the `reboot` role refuses while any Guest runs. Neither stops or moves VM 102.

## Order

1. Unlock the Secrets file with `mise run unlock`.
2. Run `mise run lint`, then `mise run check`. Read the diff. The ZFS play fails until LAB-88 sets the disks, and the QDevice play is skipped until `qdevice_host_address` is real.
3. Configure pve02 first, with the firewall off:

   ```shell
   mise run configure -- --limit pve02 --tags preflight,hostname,ssh,fail2ban,repos,chrony
   ```

4. Check pve02 by hand with the checks below.
5. Configure everything else, then run `mise run cluster-check`.
6. Turn the firewall on last, after the QDevice has joined:

   ```shell
   mise run check -- --tags firewall -e firewall_enable_switch=true
   mise run configure -- --tags firewall -e firewall_enable_switch=true
   ```

   Keep a second SSH session open until `ssh root@pve01` works from a new terminal.
7. Reboot only now, one Node at a time, with `-e reboot_allow=true` on a Node with no running Guest.

## Checks that check mode cannot prove

| Assumption | What to run | A pass looks like |
|---|---|---|
| The Fail2ban filter matches web UI failures | `fail2ban-client status proxmox` after one wrong login | `Total failed` rises by one |
| The SSH jail reads the journal | `fail2ban-client status sshd` | The jail is listed and running |
| The reboot marker exists after a kernel upgrade | `ls /var/run/reboot-required` | The file exists, or the kernels differ |
| `unsafe_writes` is safe on the Proxmox file system | `pve-firewall compile` and `ls -l /etc/pve/firewall` | The compile prints rules and the files are readable |
| The QDevice port is TCP 5403 | `ss -tlnp` on the QDevice host | `corosync-qnetd` listens on 5403 |
