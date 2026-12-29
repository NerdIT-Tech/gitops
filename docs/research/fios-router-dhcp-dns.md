# Research: what the Fios router's DHCP and DNS can do for Enrolment

Research for [#98](https://github.com/NerdIT-Tech/gitops/issues/98) (map [#96](https://github.com/NerdIT-Tech/gitops/issues/96)). Sources were read on 2026-12-29.

## Question

What can the Verizon Fios router's DHCP server and DNS server do for Enrolment? The ticket asks five things:

1. Can it set DHCP reservations, and only by hand in the web UI?
2. Can it send custom DHCP options, such as option 250 for the Proxmox installer's answer URL, or PXE options (next-server, boot file name)?
3. Does it serve local DNS names for its clients, and can it hold custom records such as a TXT record?
4. Can its DHCP server be turned off or narrowed, so that another DHCP server, such as Technitium (LAB-7), can serve the LAN?
5. What is the DHCP pool range, so that a static Node address outside it is safe?

## Short answer

- **Reservations:** Yes, on all three models, but only by hand in the web UI: **Add static connection** with a host name, IP address, and MAC address. Verizon documents no API.
- **Custom DHCP options:** No. The guides document one DHCP option feature, option 60 (vendor class) address pools. They document no custom option table, no next-server, no boot file name, and no option 250 or 251. The router can't deliver the Proxmox answer URL or PXE boot information.
- **Local DNS:** Partly. The router registers each DHCP client's host name in its own DNS server, and you can add host-name-to-IP entries by hand. Verizon documents no other record types. An owner report says that only A and PTR records exist, so a TXT record (the Proxmox installer's DNS fallback) isn't possible.
- **Turning DHCP off or narrowing it:** Yes. IP Address Distribution has two settings, **Disabled** and **DHCP Server**, and the start and end addresses are editable. Owner reports warn that Fios TV set-top boxes and Verizon Wi-Fi extenders depend on the router's DHCP server.
- **Pool range:** The router is `192.168.1.1`, the default start address is `192.168.1.2`, and the highest end address you can enter is `192.168.1.254`. Verizon doesn't state the default end address. Owner reports say that `192.168.1.100` through `192.168.1.150` is held for "Verizon Managed Devices" (set-top boxes).

For Enrolment, the router can hold Node reservations and A records, but it can't serve option 250, a TXT record, or PXE options. Each of those needs another server: Technitium (LAB-7), or a proxy DHCP server for PXE alone.

## Sources and how much to trust them

Primary sources are the three user guides that Verizon links from its [router support page](https://www.verizon.com/routersupport):

| Model | Guide | Edition |
| --- | --- | --- |
| CR1000A ("Verizon Router") | [verizon-router-guide.pdf](https://www.verizon.com/content/dam/verizon/support/consumer/documents/internet/verizon-router-guide.pdf) | ©2025 |
| CR1000B ("Verizon Router") | [verizon-cr1000b-router-guide.pdf](https://www.verizon.com/content/dam/verizon/support/consumer/documents/internet/verizon-cr1000b-router-guide.pdf) | ©2022 |
| G3100 ("Fios Router") | [fios-router-user-guide.pdf](https://www.verizon.com/content/dam/verizon/support/consumer/documents/internet/fios-router-user-guide.pdf) | ©2021 |

Page numbers below are PDF page numbers.

Where Verizon is silent, this note uses owner reports and labels them as such. Verizon has retired its community forums: `community.verizon.com` now redirects to the Verizon support home page, and `forums.verizon.com` no longer resolves. Forum claims marked **(search excerpt only)** were read in search-engine excerpts, not on the page itself, so treat them as unverified.

All three guides use the same text for the DHCP and DNS features, so the answers don't differ by model unless a section says so.

## 1. DHCP reservations

**Answer: yes, by hand in the web UI only.**

All three guides describe the same procedure. Under **Advanced > Network Settings > IPv4 Address Distribution**, open **Connection List**, click **Add static connection**, and then enter the host name, the fixed IP address, and the MAC address of the Node's network interface. (CR1000A pp. 104–105; CR1000B p. 102; G3100 pp. 146–148.)

The guides describe the static lease as a lease that gives "the same IP address each time it connects to the network, even if this IP address is within the range of addresses that the DHCP server may assign to other computer." (CR1000A p. 102.) A reservation inside the pool is therefore allowed.

**No API.** The guides describe only the web UI and **Remote Administration**, which exposes the same web UI over the WAN (CR1000A pp. 160–161). None of the guides mentions an API, TR-069 access for the owner, or configuration import. This matches the map's stated fact that a reservation is a person in a web UI. The guides don't describe a configuration backup or restore that could carry reservations in bulk; this note didn't find one.

**Owner reports:**

- On the G3100, users report that the router refuses static leases in `192.168.1.100`–`192.168.1.150` with "IP Address is reserved for Verizon Managed Device", and that narrowing the pool doesn't free the block. Other users explain that the block is for Fios TV set-top boxes. ([Verizon Community thread, "Verizon managed devices IP address range"](https://forums.verizon.com/t5/Fios-Internet/quot-Verizon-managed-quot-devices-IP-address-range/m-p/912806), **search excerpt only**.) Not confirmed for the CR1000A or CR1000B.
- Users report that a reservation survives a reboot but not a factory reset. ([Verizon Community thread, "setting DHCP reservations"](https://forums.verizon.com/t5/Fios-Internet/setting-DHCP-reservations/td-p/828660), **search excerpt only**.)

## 2. Custom DHCP options, option 250, and PXE

**Answer: no.**

The only DHCP option feature in the guides is "IPv4 address Distribution according to DHCP option 60 (Vendor Class Identifier)": "User can add option 60 configurations such that particular vendor can get lease from a specified pool of address." (CR1000A p. 104; CR1000B p. 101; G3100 p. 145.) This feature matches clients by the option 60 that *they* send; it doesn't send options to them.

The DHCP server fields in all three guides are start IP address, end IP address, WINS server, and lease time in minutes (CR1000A pp. 103–104). No guide has a field for:

- a custom option number and value, such as option 250 (answer URL) or 251 (certificate fingerprint);
- option 66 or 67, or the BOOTP `siaddr` (next-server) and `file` (boot file name) fields;
- the domain name or search domain that clients receive.

**Why it matters.** The Proxmox automated installer, in HTTP fetch mode, takes its answer URL from the ISO, from DHCP option 250, or from a DNS TXT record at `proxmox-auto-installer.{search domain}`. The search domain comes from the DHCP server. The certificate fingerprint comes from option 251 or a TXT record at `proxmox-auto-installer-cert-fingerprint.{search domain}`. The installer also supports PXE boot (`--pxe`, `--pxe-loader ipxe`). ([Proxmox VE wiki: Automated Installation](https://pve.proxmox.com/wiki/Automated_Installation)) The router can serve none of these.

**Owner reports:**

- A G3100 owner "searched through my home router (Verizon G3100) and was unable to find where I would set the 'next server'." FOG maintainers answered that "dnsmasq is the best answer" for a router that can't be configured: a proxy DHCP server that adds PXE information next to the router's DHCP. ([FOG Project forum, "pxe booting using dhcp from home router"](https://forums.fogproject.org/post/155090).)
- A Verizon knowledge-base article about the E3200 extender says that the G3100 and CR1000A/B DHCP servers are dnsmasq. ([Verizon Community KB 1829616](https://community.verizon.com/kb/articles/1829616-arcadyan-e3200-dhcp-from-non-verizon-sources), **search excerpt only**; the page now redirects.) Dnsmasq itself supports custom options, but the web UI doesn't expose them.

**Unconfirmed:** whether a proxy DHCP server can deliver option 250. Proxy DHCP is defined for PXE boot information, and the Proxmox installer reads option 250 from its normal DHCP lease. Treat option 250 as needing the real DHCP server for the LAN (or for a separate Enrolment network), not a proxy.

## 3. Local DNS names and custom records

**Answer: client names yes, manual A entries yes, TXT no.**

What Verizon documents:

- The DHCP server "Provides the DNS server with the host name and IP address of each computer connected to the network." (CR1000A p. 102.) DHCP clients get local names automatically.
- On the CR1000A and CR1000B, **Advanced > Network Settings > DNS Server** has **Add DNS Entry**, which takes a host name and an IP address. You can edit both for a manual entry, but only the host name for an automatic one. The same page has **Enable DNS Rebind Protection** and an exceptions list. (CR1000A pp. 97–98; CR1000B pp. 94–95.)
- On the G3100, the same feature is under **Advanced > DNS Settings** (G3100 pp. 152–156): "You can view and manage the DNS server host name and IP address as well as add a new computer. The DNS server does not require configuration."
- The **Local Domain** field under **System Settings** is described only as "view the local domain of the network" (CR1000A p. 163; G3100 p. 163). Verizon doesn't say whether you can change it.
- **Dynamic DNS** in the same menu updates a public name at an external provider; it isn't local DNS.

The guides mention no record types other than host name to IP address, and no TXT, SRV, or CNAME records.

**Owner reports:**

- "The DNS-server built into the routers allows to create only PTR- and A-records, not SRV." ([Verizon Community thread, "Feature request: add SRV records capability to FiOS provided router"](https://forums.verizon.com/t5/Fios-Internet/Feature-request-add-SRV-records-capability-to-FiOS-provided/m-p/823071), **search excerpt only**; the router model isn't clear.)
- G3100 owners report that the local domain is fixed at `myfiosgateway.com` and can't be changed. ([Verizon Community thread, "G3100 Router Local Domain"](https://forums.verizon.com/t5/Fios-Internet/G3100-Router-Local-Domain/m-p/895242), **search excerpt only**.) Not confirmed for the CR1000A or CR1000B.
- Owners report that resolving a bare host name sometimes fails, and that a fully qualified name works more reliably. ([Verizon Community thread, "Quantum Gateway Router Local DNS not working"](https://forums.verizon.com/t5/Fios-Internet/Quantum-Gateway-Router-Local-DNS-not-working/m-p/776672), **search excerpt only**; this thread is about the older G1100.)

**For Enrolment:** the router can give a Node a stable name, but it can't hold the TXT record for the Proxmox answer URL. Even if it could, the search domain is fixed by Verizon, so the record name `proxmox-auto-installer.{search domain}` would sit in a Verizon-chosen domain.

## 4. Turning DHCP off or narrowing the pool

**Answer: yes, both.**

- **Off:** Under **Network Connections > Network (Home/Office) > Edit**, the IP Address Distribution section has "2 basic options in this section: Disabled and DHCP Server." (CR1000A pp. 121–122; CR1000B p. 125; G3100 p. 108.) The guides label the Network (Home/Office) bridge settings with "Do not change these settings unless specifically instructed to by Verizon", but the IP Address Distribution setting itself carries no warning.
- **Narrow:** The **Start IP Address** and **End IP Address** fields are editable on the same page and on **IPv4 Address Distribution** (CR1000A pp. 102–103).
- **Per device:** The DHCP server "can be configured and enabled or disabled separately for each network device" (CR1000A p. 102). The guides don't explain further.

**Owner reports about side effects:**

- Fios TV: a Firewalla user with a G3100 writes that "if you use FIOS TV, you still need the G3100 to be doling out IPs to the set top boxes, so do NOT turn off DHCP." ([Firewalla community post](https://help.firewalla.com/hc/en-us/community/posts/1500000093061/comments/360013903714), **search excerpt only**.) Other owners run their own DHCP server and give set-top boxes reservations there. This repo's notes don't say whether the household has Fios TV; check before you turn DHCP off.
- Verizon E3200 Wi-Fi extenders: after the G3100's DHCP was turned off in favor of Pi-hole (dnsmasq), the extender kept looping on DHCP until the new server sent Verizon vendor options (`vendor-class` `ARCADYAN` and vendor-identifying options under enterprise number 3561, including the router serial number and `G3100`). ([Pi-hole forum, "Using Pi-hole DHCP with custom domain name with Verizon G3100 router and E3200 Wi-Fi Extender"](https://discourse.pi-hole.net/t/using-pi-hole-dhcp-with-custom-domain-name-with-verizon-g3100-router-and-e3200-wi-fi-extender/34107), June 2020.) Technitium would need the same options if the LAN has Verizon extenders.
- A CR1000A owner describes disabling the CR1000A's DHCP by setting IP Address Distribution to Disabled. ([Verizon Community thread, "How to bridge CR-1000A gateway to work with Eero Pro 6e"](https://community.verizon.com/t5/Fios-Home-Internet-Archive/How-to-bridge-CR-1000A-gateway-to-work-with-Eero-Pro-6e-Mesh-3/m-p/1724562), **search excerpt only**.)

## 5. Pool range and a safe static Node address

**What Verizon documents** (all three models, same text):

- Router address: `192.168.1.1`. The router's web UI is also at `mynetworksettings.com` (CR1000A p. 23).
- Default start address: `192.168.1.2`. The DHCP-server section of every guide misprints this as `192.162.1.2` (CR1000A p. 103; CR1000B p. 100; G3100 p. 144). The Network Connections section gives the correct `192.168.1.2` (CR1000A p. 122; G3100 p. 108).
- Highest end address you can enter: `192.168.1.254`.
- Subnet mask in troubleshooting: `255.255.255.0` (CR1000A p. 171: "Verify the subnet mask address is set to 255.255.255.0").

**Not documented:** the default *end* address. The guides state only the maximum. Read the real value on the router (**IPv4 Address Distribution**) before you pick an address.

**Owner reports:** `192.168.1.100`–`192.168.1.150` is held for Verizon Managed Devices on the G3100 (see section 1).

**What this means for a static Node address:** the default pool may cover the whole subnet from `.2` to `.254`, so no address is safe by default. To make a static address safe, either:

- shrink the pool (for example, end it below a block you keep for Nodes) and keep Nodes out of `.100`–`.150`; or
- give each Node a reservation, which the router honors inside the pool.

Both are manual web-UI steps.

## Differences between models

| Topic | CR1000A | CR1000B | G3100 |
| --- | --- | --- | --- |
| Static lease (reservation) | Yes, pp. 104–105 | Yes, p. 102 | Yes, pp. 146–148 |
| Custom DHCP options | Option 60 pools only | Option 60 pools only | Option 60 pools only |
| Manual DNS entries | **Network Settings > DNS Server**, pp. 97–98 | **Network Settings > DNS Server**, pp. 94–95 | **DNS Settings**, pp. 152–155 |
| DNS rebind protection switch | Yes | Yes | Yes, p. 156 |
| DHCP Disabled setting | Yes, pp. 121–122 | Yes, p. 125 | Yes, p. 108 |
| Default pool start / max end | `.2` / `.254` | `.2` / `.254` | `.2` / `.254` |
| Fixed local domain | Not confirmed | Not confirmed | Owner reports: `myfiosgateway.com` |
| `.100`–`.150` held for set-top boxes | Not confirmed | Not confirmed | Owner reports |

## Open points

- The default end of the pool on this household's router. Read it from the web UI.
- Which model this household has. The model is on the label under the router.
- Whether the household has Fios TV set-top boxes or Verizon extenders. Both change what turning DHCP off breaks.
- Whether the CR1000A or CR1000B also holds `.100`–`.150` and also fixes the local domain.
- Whether a proxy DHCP server can supply option 250 to the Proxmox installer. This note assumes it can't.
