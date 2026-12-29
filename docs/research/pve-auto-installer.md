# Research: what the Proxmox VE 9 automated installer can do

Research for [#97](https://github.com/NerdIT-Tech/gitops/issues/97) (map [#96](https://github.com/NerdIT-Tech/gitops/issues/96)). It feeds the Enrolment decisions on how a blank machine gets its answer file and how CI learns that the install finished. Sources were read on 2026-12-29.

## Sources

- [Automated Installation](https://pve.proxmox.com/wiki/Automated_Installation) wiki page, last edited 2026-11-26. This page is the reference for the answer file format and `proxmox-auto-install-assistant`.
- [`proxmox-fetch-answer/src/fetch_plugins/http.rs`](https://git.proxmox.com/?p=pve-installer.git;a=blob;f=proxmox-fetch-answer/src/fetch_plugins/http.rs;hb=HEAD) in the `pve-installer` repo: the code that finds the HTTP answer URL.
- [`debian/changelog`](https://git.proxmox.com/?p=pve-installer.git;a=blob;f=debian/changelog;hb=HEAD) in the `pve-installer` repo: when each feature landed in the installer package.
- [Proxmox VE Roadmap](https://pve.proxmox.com/wiki/Roadmap): release notes for each Proxmox VE release.
- [pve-devel thread on PXE support](https://lore.proxmox.com/pve-devel/20260204121025.630269-1-c.heiss@proxmox.com/T/): the patch review for `--pxe`.

The version labels below, such as "PVE 8.3-1", are ISO releases. The wiki's answer file changelog uses them.

## Short answer

- The installer takes its answer from one of three places, fixed when you build the ISO: the ISO itself, a USB partition labeled `PROXMOX-AIS`, or an HTTP(S) server.
- For HTTP, the installer finds the URL from the ISO, then DHCP option 250, then a DNS TXT record. It POSTs a JSON description of the machine, including DMI serial numbers, UUIDs, and every NIC's MAC address. The server returns a per-machine answer in JSON or TOML.
- Network boot is official since PVE 9.2 (May 2026). `prepare-iso --pxe` splits the ISO into a kernel and initrd, and `--pxe-loader ipxe` writes an iPXE script. Before 9.2, PXE was a community workaround.
- A first-boot hook (PVE 8.3-1 and later) runs one script or binary once on the installed system. It comes from the ISO or from a URL that the installer downloads during the install. It can run before the network, after the network, or when the system is fully up.
- The answer file covers a plain or hashed root password (hashed since 8.3-1), `root-ssh-keys`, the FQDN (fixed, or from DHCP since 8.4-1), DHCP or static networking, and disk selection by list or by udev property filter.
- Disk filters match udev properties such as serial, WWN, and model. They can't match size, and the wiki doesn't document a `/dev/disk/by-id` path filter.
- A post-installation webhook (PVE 8.3-1 and later) POSTs a JSON report on success, including SSH host keys and the machine ID. The wiki documents no failure callback.

## How the installer gets its answer file

You pick exactly one source with `proxmox-auto-install-assistant prepare-iso --fetch-from <iso|partition|http>`. The prepared ISO shows a boot entry named "Automated Installation" that starts after a 10-second timeout. No kernel parameter is needed. ([Automated Installation](https://pve.proxmox.com/wiki/Automated_Installation))

| Source | How it works | Since |
| --- | --- | --- |
| `iso` | `--answer-file <file>` embeds the answer in the ISO. | PVE 8.2-1 |
| `partition` | The installer reads `answer.toml` from a partition labeled `proxmox-ais` or `PROXMOX-AIS`. `--partition-label` sets another label. | PVE 8.2-1. `--partition-label` since 8.3-1. |
| `http` | The installer POSTs machine data and receives the answer. | PVE 8.2-1 |

### HTTP: how the installer finds the URL

The source code tries these in order ([`http.rs`](https://git.proxmox.com/?p=pve-installer.git;a=blob;f=proxmox-fetch-answer/src/fetch_plugins/http.rs;hb=HEAD)):

1. A URL baked into the ISO with `prepare-iso --url`. If set, the installer skips discovery.
1. DHCP option 250 (`proxmox-auto-installer-manifest-url`). The installer reads it from `/var/lib/dhcp/dhclient.leases`.
1. A DNS TXT record at `proxmox-auto-installer.<search domain>`. The search domain comes from the `search` line in `/etc/resolv.conf`, which DHCP fills in. If this lookup fails, the install fails.

The wiki lists the three methods but not their order; the order comes from the source.

TLS certificate pinning uses a SHA-256 fingerprint from `--cert-fingerprint`, DHCP option 251, or a TXT record at `proxmox-auto-installer-cert-fingerprint.<search domain>`. The installer uses a DHCP or DNS fingerprint only if the same method gave the URL. Without a fingerprint, the system's root certificates must trust the server. ([Automated Installation](https://pve.proxmox.com/wiki/Automated_Installation))

Since PVE 9.2, `--answer-auth-token "<name>:<secret>"` adds an `Authorization: Bearer` header to the request. The token is stored in plain text in the ISO. ([Automated Installation](https://pve.proxmox.com/wiki/Automated_Installation), [Roadmap 9.2](https://pve.proxmox.com/wiki/Roadmap))

Other behavior to know:

- The installer sends `Accept: application/json, application/toml;q=0.5`. It prefers JSON since PVE 9.2. ([`http.rs`](https://git.proxmox.com/?p=pve-installer.git;a=blob;f=proxmox-fetch-answer/src/fetch_plugins/http.rs;hb=HEAD), [Roadmap 9.2](https://pve.proxmox.com/wiki/Roadmap))
- The installer doesn't follow redirects. The URL must point to the final endpoint. ([changelog 9.2.9](https://git.proxmox.com/?p=pve-installer.git;a=blob;f=debian/changelog;hb=HEAD))
- On a Fios router, you can't set DHCP option 250. A DNS TXT record or a URL baked into the ISO is the realistic choice until the Technitium cutover. This is an inference from the map's facts, not from Proxmox sources.

### HTTP: what the installer sends about the machine

The POST body is the same data that `proxmox-auto-install-assistant system-info` prints. ([Automated Installation](https://pve.proxmox.com/wiki/Automated_Installation))

- `$schema.version`: the format version. Version 1.1 or later means the installer understands the bond and VLAN options.
- `product`: `fullname`, `product` (`pve`), and `enable_btrfs`.
- `iso`: `release` and `isorelease`.
- `dmi`: `system`, `baseboard`, and `chassis`, each with fields such as serial number, UUID, SKU, name, and asset tag. Values depend on the vendor's firmware.
- `network_interfaces`: each NIC's `link` and `mac`.

The wiki includes a Python example server that picks an answer file by MAC address, with a default fallback. The POST carries no hostname, so the server must map MAC or serial number to the Node's identity.

## Network boot (PXE and iPXE)

Network boot is an official feature since PVE 9.2 (2026-05-21). The release notes say: "Add support for preparing PXE- and iPXE-compatible auto installation ISOs." ([Roadmap 9.2](https://pve.proxmox.com/wiki/Roadmap)) It landed in `pve-installer` 9.1.7 on 2026-03-31. ([changelog](https://git.proxmox.com/?p=pve-installer.git;a=blob;f=debian/changelog;hb=HEAD))

- `prepare-iso --pxe` writes `vmlinuz`, `initrd.img`, and an ISO without `/boot` into the `--output` directory.
- `--pxe-loader ipxe` also writes a `boot.ipxe` script and implies `--pxe`. iPXE is the only supported loader.
- The iPXE script loads the ISO as a second initrd (`initrd <iso> proxmox.iso`), and the installer mounts it. The automated entry passes `proxmox-start-auto-installer` on the kernel command line. ([pve-devel thread](https://lore.proxmox.com/pve-devel/20260204121025.630269-1-c.heiss@proxmox.com/T/))
- The machine needs at least 6 GiB of RAM, because the whole ISO sits in memory. ([Roadmap 9.2](https://pve.proxmox.com/wiki/Roadmap))
- The answer still comes from the `--fetch-from` source. The wiki calls HTTP "the natural fit" for network provisioning.
- Since PVE 9.3, `proxmox-vlan=<id>` on the kernel command line, or `--vlan-id` in the ISO, sets a VLAN tag for the installer's own network.

Before 9.2, users extracted the kernel and initrd by hand and added `proxmox-start-auto-installer`. Forum reports show mixed results, including kernel panics. ([forum thread](https://forum.proxmox.com/threads/automated-installation-pxe-boot.169009/))

Not confirmed: the release notes don't say whether `--pxe` works on ISOs older than 9.2 when you use a newer assistant. Build from a 9.2 or later ISO. The pve-devel reviewers suggested a signed iPXE for Secure Boot. The docs don't cover Secure Boot with PXE.

The current Roadmap page still lists "PXE/iPXE integration" under planned work. The 9.2 release notes show the base feature shipped, so this entry likely means further integration. I couldn't confirm what it covers.

## The first-boot hook

The `[first-boot]` section arrived in PVE 8.3-1 (`pve-installer` 8.3.0). ([Automated Installation](https://pve.proxmox.com/wiki/Automated_Installation), [changelog](https://git.proxmox.com/?p=pve-installer.git;a=blob;f=debian/changelog;hb=HEAD))

- **Where it comes from:**
  - `source = "from-iso"`: you embed the file with `prepare-iso --on-first-boot <file>`.
  - `source = "from-url"`: the installer downloads the file from `url` during the install. An optional `cert-fingerprint` pins TLS.
- **When it runs**, set by `ordering`:
  - `before-network`: before network devices are configured.
  - `network-online`: once the network is up.
  - `fully-up` (default): when the system is fully booted. On Proxmox VE, `qm`, `pct`, and `pvesh` work at this point.
- **What it can do:** run any shell script (with a shebang, using an interpreter on the installed system) or an x86_64 Linux binary, at most 1 MiB, as root. It can install an SSH key, call home, or start Configuration.
- The installer adds the `proxmox-first-boot` package, which you can remove after the first boot.

Not confirmed: the wiki doesn't say where the hook's output is logged or say explicitly that it runs only once. It describes the hook as "running at first boot."

## What the answer file covers

| Setting | Option | Since |
| --- | --- | --- |
| Root password, plain | `[global] root-password` | PVE 8.2-1 |
| Root password, hashed | `[global] root-password-hashed`. Written verbatim to `/etc/shadow`. Generate it with `mkpasswd`. You must set exactly one of the two password options. | PVE 8.3-1 |
| Check of the hashed password | An assistant option that verifies the hash | PVE 9.1 |
| Root SSH keys | `[global] root-ssh-keys`, a list added to root's `authorized_keys` | PVE 8.2-1 |
| FQDN, fixed | `[global] fqdn = "pve03.example.lan"` | PVE 8.2-1 |
| FQDN from DHCP | `fqdn.source = "from-dhcp"` uses DHCP options 12 and 15, with `fqdn.domain` as a fallback. The install fails without a DHCP hostname. | PVE 8.4-1 |
| Network from DHCP | `[network] source = "from-dhcp"`. Also handles SLAAC and DHCPv6. | PVE 8.2-1 |
| Static network | `source = "from-answer"` with `cidr`, `gateway`, `dns`, and a NIC `filter`. Only the first matching NIC is used. | PVE 8.2-1 |
| Interface name pinning | `[network.interface-name-pinning]` maps MAC addresses to names | PVE 9.1-1 |
| Management bond and VLAN | `[network.bond]` and `[network.vlan]`. VLAN only with `from-answer`. | PVE 9.3-1 |
| Disks | `[disk-setup]` with `filesystem` (`ext4`, `xfs`, `zfs`, `btrfs`), then `disk-list` or `filter` | PVE 8.2-1 |
| Reboot or power off | `reboot-mode`, and `reboot-on-error` | `reboot-mode` since 8.4-1 |
| Subscription key | `subscription-key`, activated on first boot | PVE 9.2 |

Sources: [Automated Installation](https://pve.proxmox.com/wiki/Automated_Installation), [Roadmap](https://pve.proxmox.com/wiki/Roadmap). Since PVE 8.4-1, option names use kebab-case. PVE 9.0-1 deprecates snake_case names, which will become errors.

Because the HTTP server builds the answer per machine, it can return a fixed FQDN and a static address for each Node. The FQDN doesn't need to come from DHCP.

### Disk selection

- `disk-list` takes kernel names such as `["sda", "sdb"]`. Kernel names can change between boots, so this is fragile for Enrolment.
- `filter` matches udev properties with glob patterns (`*`, `?`, `[0-9]`, `[!a]`). Useful disk properties: `DEVNAME`, `ID_SERIAL_SHORT`, `ID_WWN`, `ID_MODEL`, and `ID_SERIAL`. `filter-match` is `any` (default) or `all`.
- Since PVE 9.3, `filter-match = "all"` no longer matches a device that lacks one of the filtered properties.
- You can't filter by size. Size only appears in the webhook report. The wiki doesn't document a `/dev/disk/by-id` path filter, but `ID_SERIAL` and `ID_WWN` hold the same identity that `/dev/disk/by-id` links use.
- `proxmox-auto-install-assistant device-info -t disk` lists the properties, and `device-match disk <filter>` tests a filter. Both run on a live system, so you need to boot the target once to find its values, or read the serial numbers off the disks.

ZFS options under `[disk-setup]` include `zfs.raid`, `zfs.ashift`, `zfs.compress`, and `zfs.hdsize`. ([Automated Installation](https://pve.proxmox.com/wiki/Automated_Installation))

## How the installer reports success or failure

`[post-installation-webhook]` arrived in PVE 8.3-1. ([Automated Installation](https://pve.proxmox.com/wiki/Automated_Installation))

- `url`: the installer POSTs JSON here after a successful install. It doesn't follow redirects. Since 9.2.9, any 2xx status counts as success.
- `cert-fingerprint`: optional TLS pinning.
- `auth-token` (PVE 9.2): sent as a top-level `token` field in the body.
- The payload includes `fqdn`, `machine-id`, `dmi`, `boot-info` (UEFI or BIOS, Secure Boot), `cpu-info`, `disks` (with size and udev properties), `network-interfaces` (with MAC, address, and management flag), `ssh-public-host-keys`, `product`, `iso`, `kernel-version`, `debian-version`, `filesystem`, and `reboot-mode`.
- Schema versions: 1.0 (8.3-1), 1.1 adds `reboot-mode` (8.4-1), 1.2 adds pinning fields (9.1-1), 1.3 adds bond fields (9.3-1).
- If the webhook fails, the install still reboots after 30 seconds. ([changelog 8.3.2](https://git.proxmox.com/?p=pve-installer.git;a=blob;f=debian/changelog;hb=HEAD))

The SSH host keys in the payload let a receiver record the Node's host key before the first SSH connection.

Failure: the wiki documents no failure webhook. With `reboot-on-error = false` (default), the installer stops at a shell. Logs are in `/tmp/fetch_answer.log` and `/tmp/auto_installer.log` in the installer environment, which only a person at the console can read. A missing webhook within a timeout is the only remote failure signal. This is an inference.

## Version summary

| Feature | Needs |
| --- | --- |
| Automated install, `iso`, `partition`, `http` sources, DHCP and DNS URL discovery | PVE 8.2-1 |
| First-boot hook, post-installation webhook, `root-password-hashed`, `--partition-label` | PVE 8.3-1 |
| FQDN from DHCP, `reboot-mode`, kebab-case keys | PVE 8.4-1 |
| snake_case keys deprecated | PVE 9.0-1 |
| Interface name pinning, hashed password check | PVE 9.1-1 |
| PXE and iPXE, `--answer-auth-token`, webhook `auth-token`, `subscription-key`, `inspect-iso`, JSON answers preferred | PVE 9.2-1 |
| Management bond and VLAN, `--vlan-id` and `proxmox-vlan=` | PVE 9.3-1 |

## What `proxmox-auto-install-assistant` does

The subcommands below come from the [Automated Installation](https://pve.proxmox.com/wiki/Automated_Installation) page.

- `prepare-iso`: builds the automated ISO, or the PXE files. Needs `xorriso`. Options include `--fetch-from`, `--answer-file`, `--partition-label`, `--url`, `--cert-fingerprint`, `--answer-auth-token`, `--on-first-boot`, `--pxe`, `--pxe-loader`, `--vlan-id`, and `--output`.
- `validate-answer`: checks an answer file. This fits a CI lint step.
- `system-info`: prints the JSON that the installer POSTs. Run it as root on the target.
- `device-info` and `device-match`: list udev properties and test filters.
- `inspect-iso` (PVE 9.2): shows how a prepared ISO fetches its answer. It hides secrets unless you pass `--show-sensitive`.

## Not confirmed

- Whether `--pxe` works with ISOs older than 9.2.
- Where first-boot hook output is logged, and an explicit statement that it runs once.
- Any failure callback or webhook.
- The supported hash algorithms for `root-password-hashed`. The wiki example uses yescrypt (`$y$`) but doesn't name an algorithm.
- What the Roadmap's planned "PXE/iPXE integration" adds beyond the 9.2 feature.
