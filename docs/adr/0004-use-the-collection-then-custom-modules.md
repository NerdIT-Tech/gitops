# Use the collection first, then custom modules with proxmoxer

Ansible changes and reads Proxmox objects with the `community.proxmox` modules. When no module covers a task and the Proxmox API does, a custom module in `ansible/library` does it with `proxmoxer`, signing in the way the collection's modules do (the `PROXMOX_*` variables). A bare `command` task is the last resort and needs a named exception.

**Why:** the modules report `changed` correctly, support check mode, and keep the Proxmox object model out of shell output. Parsing the text of `pvecm` and `pvesm` had already given five different answers to what "quorate" means.

**Custom modules**

- `pve_zfs_pool`: creates a ZFS pool through `POST /nodes/<node>/disks/zfs`, refuses to change an existing pool, and refuses a disk that is in use, has a partition table or has partitions. It never wipes a disk.
- `pve_node_storage_info`: reads whether a storage is active on one Node. `proxmox_storage_info` lists only the configuration.

**Exceptions** (no API endpoint, or not a Proxmox object)

- `pve_qdevice` wraps `pvecm qdevice setup`. The API can only read the QDevice, not register one. This is a custom module without the SDK.
- The `hostname` role moves Guest configuration files under `/etc/pve/nodes`, because the API cannot rename a Node.
- The `firewall` role writes `/etc/pve/firewall/*.fw` and runs `pve-firewall compile`. It should move to the firewall modules in its own change, because the move touches the lockout protection.
- Operating-system work (host name, kernel, chrony, apt, ssh, fail2ban) is not a Proxmox object.

**What the API does not report:** votes, the quorum value and whether a QDevice is connected. The Cluster status module derives the votes (one per Node, plus one for a registered QDevice) and detects a registered QDevice from its NSS database.

**Consequence:** the Ansible API token needs more than read access. From the API documentation: `Sys.Audit` (Cluster status, disk list), `Sys.Modify` on `/` (create a ZFS pool), `Datastore.Allocate` on `/storage` (define the storage) and `VM.Audit` (list Guests). The runbook for creating the token lists them. The controller needs `proxmoxer`, which `pyproject.toml` pins.
