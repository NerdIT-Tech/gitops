# Reservations

This table records the address reservations for each Node and the QDevice. Set the reservations on the router first. The Technitium cutover (LAB-7) uses the same table to create DNS records.

Replace each placeholder with the real value. Write MAC addresses in lowercase with colons. Keep every name lowercase.

| Name | Role | MAC address | Reserved IP address | DNS record |
|---|---|---|---|---|
| `pve01` | Node, Seed | `MAC_PVE01` | `192.168.1.214` | `pve01` |
| `pve02` | Node | `MAC_PVE02` | `192.168.1.154` | `pve02` |
| `qdevice01` | QDevice | `MAC_QDEVICE01` | `IP_QDEVICE01` | `qdevice01` |
| `runner01` | Runner | `bc:24:11:5a:3e:71` | `192.168.1.206` | `runner01` |

Use the `qdevice01` address as the value of the QDevice address variable in the inventory, and the `runner01` address as `runner01_address`. OpenTofu sets the Runner's MAC address (`runner_mac_address` in `tofu/variables.tf`).

## Check a reservation

1. Restart the host, or renew its lease.
2. Confirm that `ip -brief address` shows the reserved address.
3. Confirm that `hostname --ip-address` prints the same address.
