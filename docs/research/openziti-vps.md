# Research: how to set up the public VPS for the OpenZiti controller and router

Research for [Prove OpenZiti CI reach end to end](https://github.com/NerdIT-Tech/gitops/issues/35) (map [#21](https://github.com/NerdIT-Tech/gitops/issues/21)). It builds on [`openziti-ci-reach.md`](https://github.com/NerdIT-Tech/gitops/blob/research/openziti-ci-reach/docs/research/openziti-ci-reach.md) and the test checklist [`docs/tasks/openziti-ci-reach.md`](https://github.com/NerdIT-Tech/gitops/blob/task/openziti-ci-reach/docs/tasks/openziti-ci-reach.md). Sources were read on 2026-12-17.

OpenZiti source links point at the `v2.0.9` tag of [`openziti/ziti`](https://github.com/openziti/ziti) unless noted. Documentation links point at the Markdown source in [`openziti/ziti-doc`](https://github.com/openziti/ziti-doc) on `main`, which the site at `netfoundry.io/docs/openziti` publishes. The published pages render with JavaScript, so the source is the stable thing to cite.

## Question

How should the owner set up the public VPS that hosts the OpenZiti controller and the one public edge router for GitHub Actions CI reach? The VPS starts as a throwaway for the test in #35 and may then become the real network.

## Short answer

- **One small VPS with a public IPv4 address.** GitHub-hosted runners have no IPv6, so an IPv6-only VPS doesn't work. OpenZiti publishes no hardware minimums. A 1 vCPU, 2 GB VPS is a safe pick. A 1 GB VPS is enough for the throwaway test. Cheap options with IPv4 start at about €5.49 (Hetzner), $4.54 (OVHcloud), $5 (Akamai), and $6 (DigitalOcean) a month.
- **Debian 13 (trixie).** The controller and router packages come from one generic Debian suite that needs only `systemd (>= 232)`. Debian 13 matches the Nodes. Ubuntu 24.04 LTS works too.
- **Linux packages, not the quickstart.** Install `openziti`, `openziti-controller`, and `openziti-router`, all pinned to `2.0.9`, and hold them. The quickstart is "suitable for testing and development" and keeps its state in a temporary directory.
- **One DNS name for both.** Point an `A` record such as `ziti.example.net` at the VPS. The controller uses it on `1280/tcp` and the router on `3022/tcp`. The name is baked into the PKI, the network JWT, and every enrollment, so pick a permanent one before the first bootstrap.
- **Open three ports.** Allow inbound `22/tcp`, `1280/tcp`, and `3022/tcp` and drop everything else, both in the provider's firewall and in `nftables` on the host. Make SSH key-only for a non-root user. Leave unattended security upgrades on.
- **No public ACME certificate.** The CI job gets trust from the network JWT, so it needs no publicly trusted certificate. A public certificate needs a second DNS name and only helps browsers and add-by-URL clients.
- **Keep the admin password in the Vault.** Bootstrap prints a generated password once and stores it nowhere. CI never uses it.
- **Back up two things.** Back up a database snapshot and the `/var/lib/ziti-controller/pki` directory (including the root CA key) to somewhere off the VPS. With those, a new VPS with the same DNS name restores the network.
- **Repo management is open.** The VPS is neither a Node nor a Guest. The options run from a manual runbook to Ansible Configuration (like the QDevice) to OpenTofu for the VPS itself. Section 7 lists them; this file doesn't decide.

## 1. Sizing and provider

**Facts.**

- The OpenZiti docs give no CPU, memory, or disk minimums. The cloud deployment guide uses Azure `Standard_B2s` (2 CPU, 4 GB), AWS `t2.medium`, and GCP `e2-medium`, but calls them the size used "for this demo". ([`deployments/40-cloud/10-controller.mdx`](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/deployments/40-cloud/10-controller.mdx))
- Community forum answers, not official docs, from July 2023: 1-2 vCPU and 1 GB RAM for non-production work, and "2 CPU 4GB RAM system for the controller, dedicated, not burst" for about 50-100 users. One poster ran out of an 8 GiB disk with logs. ([Discourse: System requirements for self-hosted](https://openziti.discourse.group/t/system-requirements-for-self-hosted/1420))
- The `openziti` 2.0.9 package (the single `ziti` binary that both services run) has an installed size of about 97 MB. (`Installed-Size: 99335` in the [repo's `Packages` index](https://packages.openziti.org/zitipax-openziti-deb-stable/dists/debian/main/binary-amd64/Packages).)
- The repo publishes `openziti-controller` 2.0.9 for both `amd64` and `arm64`, and `ziti-edge-tunnel` 1.22.1 for both too. (Same index and its `binary-arm64` sibling.)
- GitHub-hosted runners have no IPv6. A GitHub maintainer closed the request in 2020: "Unfortunately we can't support this at this time due to infrastructure constraints." Users still report it in 2026. ([actions/runner-images#668](https://github.com/actions/runner-images/issues/668))
- GitHub doesn't recommend allowlisting runner IP ranges: the `actions` ranges from `GET /meta` include unrelated customers, and some Linux runners run outside Azure. ([GitHub-hosted runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)) So `1280/tcp` and `3022/tcp` must be open to the whole internet.

**Providers with a public IPv4 address.** Prices come from each provider's own page on 2026-12-17, excluding VAT.

| Provider | Smallest fitting plan | Price per month | IPv4 |
| --- | --- | --- | --- |
| Hetzner Cloud | CPX02: 1 vCPU, 1 GB, 20 GB, 20 TB traffic | €5.49 (Helsinki), €6.49 (Falkenstein, Nuremberg). CPX12 (1 vCPU, 2 GB): €9.99 or €11.99 | Included ("Price incl. IPv4"). A server can be created without it; a Primary IPv4 costs €0.50 a month. The plan page showed "currently unavailable" on every plan when read. ([Regular Performance](https://www.hetzner.com/cloud/regular-performance/), [Primary IPs](https://docs.hetzner.com/cloud/servers/primary-ips/overview/)) |
| DigitalOcean | Basic: 1 vCPU, 1 GiB, 25 GiB, 1,000 GiB transfer | $6.00. 2 GiB: $12.00 | "For Bundled Plans, a public IPv4 is included at no extra cost." ([Droplet pricing](https://www.digitalocean.com/pricing/droplets)) |
| Akamai (Linode) | Nanode: 1 vCPU, 1 GB, 25 GB, 1 TB transfer | $5.00. Linode 2 GB: $12.00 | Not stated on the pricing page. ([CPU pricing](https://www.akamai.com/cloud/pricing/cpu)) |
| OVHcloud | VPS-1: 2 vCores, 4 GB, 40 GB NVMe, unlimited traffic | "From $4.54" | Not stated in the page text read; anti-DDoS is included. ([VPS](https://www.ovhcloud.com/en/vps/)) |

Vultr's pricing page refused automated reads (HTTP 403), so it isn't in the table.

**IPv6-only pitfalls.** Some providers sell cheaper servers without IPv4, and Hetzner lets you untick the Primary IPv4 at creation. Don't. A runner can't reach an IPv6-only controller, and the DNS name must have an `A` record. An `AAAA` record as well is harmless.

**Unconfirmed.**

- Real memory use of a controller plus a router with a handful of identities. Nobody publishes a measurement. Measure it on the throwaway (`systemctl status ziti-controller ziti-router` shows memory).
- Whether OVHcloud and Akamai include the IPv4 address in the listed price. Both usually do, but their pages don't say so.

## 2. Operating system and baseline hardening

**Facts.**

- The controller and router packages come from one suite, `debian main`, for every Debian-family release. Each depends only on `openziti` and `systemd (>= 232)`. ([`_linux-package-repo.mdx`](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/_linux-package-repo.mdx), [`nfpm-openziti-controller.yaml`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/nfpm-openziti-controller.yaml), [`build-packages.bash`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/build-packages.bash))
- `ziti-edge-tunnel` uses per-Ubuntu suites. The newest is `jammy`, which the docs map to Debian 12 and 13. The Ubuntu install script falls back to `jammy` for releases it doesn't know, such as `noble`. ([`tunnelers/60-linux/10-debian-package.mdx`](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/tunnelers/60-linux/10-debian-package.mdx), [`install-ubuntu.bash`](https://get.openziti.io/tun/scripts/install-ubuntu.bash)) Only the test needs `ziti-edge-tunnel` on the VPS.
- Debian 13 is the current stable release (13.0 on August 9, 2025; 13.8 on November 21, 2026). Regular support ends August 9, 2028 and LTS ends June 30, 2030. Debian 12 is oldstable under LTS until June 30, 2028. ([Debian releases](https://www.debian.org/releases/))
- Ubuntu 24.04 LTS has standard support until May 2029; 26.04 LTS shipped in April 2026. ([Ubuntu release cycle](https://ubuntu.com/about/release-cycle))
- Ubuntu installs and enables `unattended-upgrades` by default, for security origins only. Automatic reboot is off unless you set `Unattended-Upgrade::Automatic-Reboot "true";`. ([Ubuntu automatic updates](https://ubuntu.com/server/docs/how-to/software/automatic-updates/)) On Debian the package may be missing or disabled; its default configuration installs security updates only, and `dpkg-reconfigure unattended-upgrades` turns it on. ([Debian wiki: UnattendedUpgrades](https://wiki.debian.org/UnattendedUpgrades))
- The OpenZiti repo's `Release` file says `Origin: Artifactory`, which isn't in the default allowed origins, so unattended upgrades never upgrade OpenZiti. That suits pinning, but it means you apply OpenZiti security fixes yourself. ([`Release`](https://packages.openziti.org/zitipax-openziti-deb-stable/dists/debian/Release))
- nftables is Debian's default firewall framework since Debian 10. Rules live in `/etc/nftables.conf`, and `systemctl enable nftables.service` loads them at boot. ([Debian wiki: nftables](https://wiki.debian.org/nftables))
- Hetzner and DigitalOcean cloud firewalls cost nothing. DigitalOcean's are stateful. Hetzner's block inbound and allow outbound by default. ([Hetzner Firewalls](https://docs.hetzner.com/cloud/firewalls/overview/), [DigitalOcean Cloud Firewalls](https://docs.digitalocean.com/products/networking/firewalls/))
- The controller "listens on a single configurable TCP port (default: `1280`)" for both routers and the REST APIs. The router's generated config "uses a single TCP port (default: `3022`)". ([controller deploy](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/deployments/10-linux/10-controller/10-deploy.mdx), [router deploy](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/deployments/10-linux/20-router/10-deploy.mdx))
- The management API and the client API share the `client-management` web listener on `1280` in the generated config. ([`config_templates/controller.yml`](https://github.com/openziti/ziti/blob/v2.0.9/ziti/cmd/create/config_templates/controller.yml)) The admin password is therefore the only thing between the internet and network administration.

**Recommendation.**

- **OS:** Debian 13, the provider's stock image. It matches the Nodes, so the same habits and Ansible roles carry over.
- **SSH:** Install your key at creation. Create a non-root user with `sudo`. In an `sshd_config.d` drop-in, set `PermitRootLogin no`, `PasswordAuthentication no`, and `KbdInteractiveAuthentication no`. Keep the private key in the Vault, as ADR 0002 already does for SSH keys.
- **Updates:** Install `unattended-upgrades` and confirm it's on. Leave automatic reboot off at first, because a reboot interrupts any CI job mid-run.
- **Firewall:** Allow inbound `22/tcp`, `1280/tcp`, and `3022/tcp`, plus ICMP. Drop the rest. Do it in the provider firewall and in `nftables`, so one mistake doesn't expose the console port or anything else that starts listening. If the owner's home address is static, restrict `22/tcp` to it in the provider firewall.
- **Console:** Don't install `openziti-console`, and answer **N** to the console prompt. It adds a web UI on the public port that this use doesn't need.
- **fail2ban:** Optional. With key-only SSH, brute force can't succeed; fail2ban only cuts log noise. It has no filter for the controller's login API. The repo's `fail2ban` role already handles the Debian 13 journal (`python3-systemd`), so reuse it if the VPS joins Ansible.
- **Time:** Keep NTP running (`systemd-timesyncd` or the repo's `chrony` role). JWT expiry checks depend on the clock. (Inference: the GitHub token lives 300 seconds, so a few seconds of drift matter.)

```text
# /etc/nftables.conf (sketch)
flush ruleset
table inet filter {
  chain input {
    type filter hook input priority 0; policy drop;
    ct state established,related accept
    iif "lo" accept
    meta l4proto { icmp, ipv6-icmp } accept
    tcp dport { 22, 1280, 3022 } accept
  }
}
```

## 3. DNS name

**Facts.**

- `ZITI_CTRL_ADVERTISED_ADDRESS` is "the controller's permanent FQDN (required)". ([`openziti-controller/bootstrap.env`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/openziti-controller/bootstrap.env)) `service.env` warns: "changing the controller address will break most things". ([`openziti-controller/service.env`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/openziti-controller/service.env))
- Bootstrap derives two more values from the name. The node name defaults to the first label (`ziti` from `ziti.example.net`) and the trust domain defaults to the rest (`example.net`). The trust domain goes into the root CA as a SPIFFE ID. ([controller deploy](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/deployments/10-linux/10-controller/10-deploy.mdx), [`bootstrap.bash`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/openziti-controller/bootstrap.bash))
- The name is baked into these places:
  - The controller's server certificate SANs (`localhost` plus the address) and the monthly renewal unit, which holds the fully resolved `ziti pki create server --dns ...` command. (`bootstrap.bash`, `issueLeafCerts` and `installCertRenewalTimer`.)
  - The network JWT, whose issuer is `https://<edge.api.address>/`. ([`network-jwt_router.go`](https://github.com/openziti/ziti/blob/v2.0.9/controller/internal/routes/network-jwt_router.go))
  - Every enrollment JWT. Routers learn the controller address from their token. ([router deploy](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/deployments/10-linux/20-router/10-deploy.mdx))
  - The router's own advertised address and certificate, from `ZITI_ROUTER_ADVERTISED_ADDRESS`. ([`openziti-router/bootstrap.env`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/openziti-router/bootstrap.env))
- Since 2.0.9, a changed `advertiseAddress` in the config file updates the cluster and connected routers on restart. Before that, "a single-node cluster had no way out short of re-bootstrapping." ([v2.0.9 release notes](https://github.com/openziti/ziti/releases/tag/v2.0.9))
- The quickstart advertises its controller and its router on one host with separate ports, so sharing a host is a supported layout. ([`ziti/run/quickstart.go`](https://github.com/openziti/ziti/blob/v2.0.9/ziti/run/quickstart.go))

**Recommendation.**

- Use one `A` record, such as `ziti.example.net`, for both the controller and the router. They differ by port. Add an `AAAA` record if the VPS has IPv6.
- Set the node name and trust domain explicitly in the answer file (`ZITI_CLUSTER_NODE_NAME`, `ZITI_CLUSTER_TRUST_DOMAIN`), so they don't depend on how the name happens to split.
- Use a name in a domain the owner controls and expects to keep. The IP address can change freely: update the `A` record.

**Cost of changing the name later.** Treat it as a rebuild. You must reissue the server certificate with the new SAN and fix the renewal unit, republish the network JWT that the CI workflow uses, and re-enroll the router and each Node's `run-host` identity, or trust the 2.0.9 address update and SDK endpoint discovery to carry them over. For a network with one signer, one auth policy, and a few identities, a fresh bootstrap is simpler than an in-place rename.

**Unconfirmed.**

- Whether a single-node 2.0.9 controller and its already-enrolled tunnelers survive a rename without re-enrollment. The release note covers routers and cluster peers, not edge identities.

## 4. Install

**Facts.**

- **Repo setup (Debian family).** Install the key, then add the source:

  ```sh
  curl -sSLf https://get.openziti.io/tun/package-repos.gpg \
    | sudo gpg --dearmor --output /usr/share/keyrings/openziti.gpg
  sudo chmod a+r /usr/share/keyrings/openziti.gpg
  echo 'deb [signed-by=/usr/share/keyrings/openziti.gpg] https://packages.openziti.org/zitipax-openziti-deb-stable debian main' \
    | sudo tee /etc/apt/sources.list.d/openziti-release.list
  sudo apt update
  ```

  ([`_linux-package-repo.mdx`](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/_linux-package-repo.mdx)) The one-liner `install.bash` does the same thing and allows downgrades when a version is pinned with `=`. ([`install.bash`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/install.bash))
- **Versions available.** `openziti`, `openziti-controller`, and `openziti-router` all have 2.0.9, released on 2026-11-17. The repo also keeps the 1.6 line (1.6.23). 2.1.0 is in prerelease. ([releases](https://github.com/openziti/ziti/releases), `Packages` index)
- **Shared binary.** `openziti` installs `/usr/bin/ziti`, which both `ziti-controller.service` and `ziti-router.service` run. ([`nfpm-openziti.yaml`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/nfpm-openziti.yaml), [`ziti-controller.service`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/openziti-controller/ziti-controller.service), [`ziti-router.service`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/openziti-router/ziti-router.service)) The controller and router packages depend on an unversioned `openziti`, so pin all three.
- **Install doesn't bootstrap when non-interactive.** The controller's `postinstall` asks through debconf whether to run bootstrap. Under `DEBIAN_FRONTEND=noninteractive` the answer defaults to `false` and the script prints "Run /opt/openziti/etc/controller/bootstrap.bash when ready." ([`openziti-controller/postinstall.bash`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/openziti-controller/postinstall.bash))
- **Controller bootstrap.** `sudo /opt/openziti/etc/controller/bootstrap.bash [ANSWER_FILE]` creates the PKI, `config.yml`, and the database. "The controller always runs in clustered mode, even for a single-node deployment." On success it enables and starts `ziti-controller.service`, runs `ziti agent cluster init` to create the admin, and prints a `ziti edge login` command. Copy `/opt/openziti/etc/controller/bootstrap.env` as the answer file; "the bootstrap script reads the file but never modifies it". Precedence is environment, then answer file, then `service.env`. ([controller deploy](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/deployments/10-linux/10-controller/10-deploy.mdx))
- **Controller answers.** `ZITI_CTRL_ADVERTISED_ADDRESS` (required), `ZITI_CTRL_ADVERTISED_PORT` (default `1280`), `ZITI_CLUSTER_NODE_NAME`, `ZITI_CLUSTER_TRUST_DOMAIN`, `ZITI_USER` (default `admin`), and `ZITI_PWD`. If `ZITI_PWD` is empty and the run is interactive, the script offers to generate one. If the run is non-interactive, it stops with `ZITI_PWD is required`. (Same page; `bootstrap.bash`, `promptPassword`.) `ZITI_CTRL_ADDITIONAL_SANS` exists on `main` but not in 2.0.9.
- **Router creation and bootstrap.** Create the router on the controller first. The packaged router runs in tunneler `host` mode by default, so it needs `--tunneler-enabled`: "The tunneler flag must be administratively set when the router is created or updated or the router will not start."

  ```sh
  ziti edge create edge-router vps-router --tunneler-enabled --jwt-output-file vps-router.jwt
  ```

  Then run `sudo /opt/openziti/etc/router/bootstrap.bash [ANSWER_FILE]` with `ZITI_ROUTER_ADVERTISED_ADDRESS` (required), `ZITI_ROUTER_PORT` (default `3022`), and `ZITI_ENROLL_TOKEN` (string or file path). It enrolls, enables, and starts `ziti-router.service`. ([router deploy](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/deployments/10-linux/20-router/10-deploy.mdx), [`router/40-cli-mgmt.mdx`](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/deployments/10-linux/20-router/40-cli-mgmt.mdx), [`openziti-router/bootstrap.bash`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/openziti-router/bootstrap.bash))
- **Units and paths.** Both units run as static users (`ziti-controller`, `ziti-router`) with `Restart=always`. State lives in `/var/lib/ziti-controller` and `/var/lib/ziti-router`. Local overrides go in `/etc/systemd/system/<unit>.service.d/override.conf`, which upgrades preserve. Bootstrap also installs `ziti-controller-cert-renewal.timer`, which renews the controller's leaf certificates monthly. (The unit files, `service.env`, and `bootstrap.bash`.)

**Quickstart compared with packages.**

| | `ziti edge quickstart` | Linux packages |
| --- | --- | --- |
| Intended use | "suitable for testing and development" | System services |
| State | A temporary directory unless you pass `--home` | `/var/lib/ziti-*` |
| Admin password | Default `admin` | Generated or supplied |
| Process | One process for controller and router | Two systemd units |
| Pinning | Whatever binary you downloaded | `apt` version pins |

([`ziti/run/quickstart.go`](https://github.com/openziti/ziti/blob/v2.0.9/ziti/run/quickstart.go))

The packages fit: the VPS may become the real network, and the test should prove the real layout.

**Pinning.** Install with explicit versions and hold them:

```sh
sudo DEBIAN_FRONTEND=noninteractive apt-get install --yes \
  openziti=2.0.9 openziti-controller=2.0.9 openziti-router=2.0.9
sudo apt-mark hold openziti openziti-controller openziti-router
```

For the test only, add the `jammy` suite and install `ziti-edge-tunnel=1.22.1` the same way.

## 5. PKI and admin credentials

**Facts.**

- **What bootstrap creates** under `/var/lib/ziti-controller/pki`:
  - A root CA: `root/certs/root.cert` and `root/keys/root.key`, valid 3,650 days.
  - An intermediate CA, which is the edge enrollment signer: `intermediate/...`, valid 3,650 days.
  - One private key, `intermediate/keys/server.key`, shared by the server and client leaf certificates.
  - The leaf certificates `server.chain.pem` and `client.chain.pem`, valid 365 days and renewed monthly by the timer.

  ([`bootstrap.bash`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/openziti-controller/bootstrap.bash), [`pki_create_ca.go`](https://github.com/openziti/ziti/blob/v2.0.9/ziti/cmd/pki/pki_create_ca.go), [`pki_create_intermediate.go`](https://github.com/openziti/ziti/blob/v2.0.9/ziti/cmd/pki/pki_create_intermediate.go), [`pki_create_server.go`](https://github.com/openziti/ziti/blob/v2.0.9/ziti/cmd/pki/pki_create_server.go))
- "The root CA key is kept on disk for edge enrollment signer issuance and renewal. It is not used during daily operations and can be secured offline separately." (`bootstrap.bash`.) The backup guide calls the root CA "irreplaceable" and says you can remove it from the controller host after you secure it elsewhere. ([controller backup](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/deployments/10-linux/10-controller/60-backup.mdx))
- The raft data directory is `/var/lib/ziti-controller/raft` (`cluster.dataDir`). ([`config_templates/controller.yml`](https://github.com/openziti/ziti/blob/v2.0.9/ziti/cmd/create/config_templates/controller.yml))
- Routers "attempt to extend their current client and server certificates one week prior to expiration." ([Certificate management](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/learn/core-concepts/security/authentication/60-certificate-management.md))
- **Admin password.** When generated, bootstrap prints it with "NOTE: this password is not saved anywhere — record it now." The temporary answers file is deleted on success. ([`bootstrap.bash`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/openziti-controller/bootstrap.bash), `promptPassword`)
- **Network JWT.** The controller signs it with its enrollment signer and sets the issuer to `https://<edge.api.address>/`. It sets no expiry claim. Enrollment tokens are signed "with the key of the controller's server certificate that matches the `edge.api.address`". ([`network-jwt_router.go`](https://github.com/openziti/ziti/blob/v2.0.9/controller/internal/routes/network-jwt_router.go), [controller deploy: Troubleshooting](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/deployments/10-linux/10-controller/10-deploy.mdx))
- **Public certificate.** The controller supports `alt_server_certs` and chooses the certificate by SNI. The guide requires **two** names: a public one with only the public certificate, and a private one that the controller advertises. "Don't advertise the public name." It warns never to add a public root to the `ca` bundle, because enrolled clients would then trust any certificate that CA issues for the name. The guide's reason for a public certificate is clients "that start from a URL, such as a browser or a tunneler adding a network by URL". ([Add a public certificate to the controller](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/deployments/public-certificate.md))

**Recommendation.**

- **Admin password:** Generate it at bootstrap and save it in the Vault (Bitwarden) as its own item. ADR 0002 names the Vault as home for the age key and SSH keys; this extends it by one secret. CI never needs it. Don't put it in the Secrets file unless code in this repo later logs in as admin.
- **Root CA:** Copy `/var/lib/ziti-controller/pki` off the VPS, encrypted, as part of the backup (section 6). For the throwaway, leave the root key on disk. For the real network, decide whether to remove it after the copy. The cost is that renewing the intermediate, in 10 years, then needs the key brought back.
- **Public ACME certificate:** Skip it. The CI job passes the network JWT, which carries its own trust anchor. Nodes enroll with JWTs. A public certificate would need a second DNS name, Certbot renewal, and a config edit, and it would help nobody in this design.
- **Network JWT:** Not a secret. Commit it to the repo where the workflow reads it, as the test checklist does.

**Unconfirmed.**

- Whether a network JWT stays valid after the monthly leaf renewal and after controller restarts. The renewal reuses `server.key`, and the code caches one network JWT per process, so it probably does. Test it by running the CI job after a `systemctl restart ziti-controller` and after a forced renewal (`systemctl start ziti-controller-cert-renewal.service`).

## 6. Operations

**Facts.**

- **Backup.** "If you're using the Linux service you may accomplish this by triggering the database snapshot operation and backing up the `/var/lib/ziti-controller` directory." Snapshot with `ziti edge db snapshot`, which writes the snapshot next to the database. "The backed-up active database file may not be internally consistent", so restore from the snapshot, not the live file. ([controller backup](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/deployments/10-linux/10-controller/60-backup.mdx)) `ziti fabric db snapshot [PATH]` takes a path, which the controller process writes. ([`ziti/cmd/fabric/db_snapshot.go`](https://github.com/openziti/ziti/blob/v2.0.9/ziti/cmd/fabric/db_snapshot.go), [HA upgrading](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/reference/ha/upgrading.md))
- **Router backup.** "Routers are replaceable without a backup": re-enroll with `ziti edge re-enroll edge-router NAME --jwt-output-file FILE`, or create a new one with the same role attributes. ([router backup](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/how-to-guides/deployments/10-linux/20-router/60-backup.mdx))
- **Restore.** Start a fresh controller with an empty `cluster.dataDir`. Then either set `db: /path/to/backup.db` in the config before first start, or run `ziti agent cluster restore-from-db /path/to/backup.db`. Either way it "bootstraps a new single-node cluster" from the snapshot. "The recovery point is the moment of the most recent snapshot." ([HA failure scenarios: Total cluster loss](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/reference/ha/failure-scenarios.md), [HA operations: Restoring from backup](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/reference/ha/operations.md))
- **Agent commands under systemd.** The docs say the packaged unit uses `PrivateTmp=true`, so `ziti agent ...` from a normal shell fails with "could not find agent". The workaround is `nsenter` into the unit's mount namespace:

  ```sh
  systemctl show -p MainPID --value ziti-controller.service \
    | xargs -rIPID sudo nsenter --target PID --mount -- ziti agent cluster list
  ```

  ([HA operations](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/reference/ha/operations.md))
- **Upgrade.** "Take a database snapshot before any controller binary upgrade." The schema migration on first start "is one-way". Rollback means installing the previous binary and restoring the pre-upgrade snapshot. ([HA upgrading](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/reference/ha/upgrading.md))
- **Order.** "Routers and SDK clients have no hard version gate with controllers"; you can upgrade either first. Keep the skew "within a release or two". (Same page.) On this VPS the order is moot for the binary: one `openziti` package upgrades both. Only the restart order is a choice.
- **Restart.** The package `postinstall` restarts a service only after a layout migration it performed itself. Otherwise you restart the units. ([`openziti-controller/postinstall.bash`](https://github.com/openziti/ziti/blob/v2.0.9/dist/dist-packages/linux/openziti-controller/postinstall.bash))
- **Downtime behavior.** If the controller is down, existing circuits keep flowing, but routers "can't create new circuits" and no SDK can authenticate. ([HA failure scenarios](https://github.com/openziti/ziti-doc/blob/main/docusaurus/docs/reference/ha/failure-scenarios.md)) For CI, a down VPS means every Cluster-touching job fails at login.
- **Release cadence.** 2.0.7, 2.0.8, and 2.0.9 shipped on September 25, October 8, and November 17, 2026. 2.0.9 fixed two security advisories, one rated High. ([releases](https://github.com/openziti/ziti/releases), [v2.0.9 notes](https://github.com/openziti/ziti/releases/tag/v2.0.9))

**Upgrade procedure for this VPS.** Use these steps:

1. Log in with `ziti edge login` and run `ziti edge db snapshot`.
2. Copy the snapshot and `/var/lib/ziti-controller/pki` off the VPS.
3. Run `sudo apt-mark unhold openziti openziti-controller openziti-router`.
4. Install the new version of all three packages with `=NEW_VERSION`, then hold them again.
5. Run `sudo systemctl restart ziti-controller`, and check `journalctl -u ziti-controller` for a clean start.
6. Run `sudo systemctl restart ziti-router`, and confirm the router shows as online in `ziti edge list edge-routers`.
7. Run the CI reach workflow once.

**Monitoring.** Monitoring is out of scope here. The controller is still a single point of failure for every CI login, and HA needs a multi-node controller cluster. At minimum, notice a failed CI login quickly: the workflow fails at the login step. Provider-side snapshots of the whole VPS are a cheap extra.

**Unconfirmed.**

- The v2.0.9 `ziti-controller.service` file read for this research has no `PrivateTmp` line, but the HA operations page says the packaged unit sets it. Check which applies before scripting `ziti agent` commands.
- The exact file name and directory of `ziti edge db snapshot` output in clustered mode. The upgrade guide describes `ctrl.db-YYYYMMDD-HHMMSS` next to the database for a non-clustered quickstart. Use `ziti fabric db snapshot PATH` to choose the path.
- A full restore has not been tested. Rehearse it once on a second throwaway VPS.

## 7. Management by this repo

The VPS is neither a Node (a Proxmox host in the Cluster) nor a Guest. The nearest existing term is the **QDevice**: "the external host that casts the tie-break vote". It is an external Debian or Ubuntu host, created outside the repo and configured by Ansible through `ansible/inventory/qdevice.yml`. ADR 0001 scopes OpenTofu to "Proxmox objects".

**Options.** None is chosen here.

| Option | What the repo holds | Cost | Fit |
| --- | --- | --- | --- |
| A. Runbook only | A `docs/` page with the steps in section 8 | No code. Drift goes unnoticed, and a rebuild is manual. | Fine for the throwaway |
| B. Ansible Configuration | A new inventory file and group like `qdevice.yml`, with roles for baseline (reuse `fail2ban`, `upgrade`, `chrony`), repo and pinned packages, firewall, and bootstrap. The VPS is created by hand, like the QDevice. | The `ssh` role assumes root key-only login, so a non-root variant is needed. Bootstrap is one-shot, so the role must skip it when `config.yml` exists. | Matches the QDevice precedent |
| C. B plus OpenTofu for the VPS | A provider such as `hetznercloud/hcloud` (latest v1.72.0) or `digitalocean/digitalocean` (latest v2.112.1, both 2026-12-17), pinned, with its own state key | Needs a new ADR or an amendment to ADR 0001, because the VPS isn't a Proxmox object. The provider API token goes in the Secrets file. | Rebuilds in minutes. The most moving parts. |
| D. Network objects as code | Signer, auth policy, identities, and policies, either as `ziti` CLI calls in an Ansible role or with [`netfoundry/terraform-provider-ziti`](https://github.com/netfoundry/terraform-provider-ziti) (v2.2.2, 2026-12-03; has `external_jwt_signer`, `auth_policy`, and `identity` resources) | Needs admin credentials on the machine that runs it. A third kind of object that neither tool owns today. | Independent of A-C |

`CONTEXT.md` would need a term whichever option you choose. Candidates, by analogy with **QDevice**:

- **Ziti host:** names the software.
- **Edge host:** names the role. "Edge" is already OpenZiti's word for its client side.
- **Overlay controller:** names the function, but hides that the router lives there too.

The entry should say that the host is outside the Cluster and runs no Guests. It should also say whether OpenTofu or a person creates it.

## 8. Recommended setup

### Throwaway for #35

These steps produce the VPS that step 1 of the test checklist needs. Replace `ziti.example.net` with your name.

1. **Create the VPS.** Use Debian 13 with 1 or 2 GB of RAM and an IPv4 address (keep IPv6 too). Add your SSH public key at creation. In the provider firewall, allow inbound `22/tcp`, `1280/tcp`, and `3022/tcp` only.
2. **Add DNS.** Create an `A` record for `ziti.example.net` (and an `AAAA` record if you like). If you might keep this VPS, use the permanent name now.
3. **Set the baseline.** Create a `sudo` user, apply the SSH drop-in from section 2, confirm `unattended-upgrades` is on, and load the `nftables` rules from section 2.
4. **Add the OpenZiti repo** with the commands in section 4.
5. **Install the pinned packages** and hold them, as in section 4. Install `ziti-edge-tunnel=1.22.1` from the `jammy` suite for the checklist's `run-host` step.
6. **Bootstrap the controller.** Write an answer file:

   ```sh
   sudo install -m 600 /opt/openziti/etc/controller/bootstrap.env /root/ctrl-answers.env
   ```

   Set these values in it:

   ```sh
   ZITI_CTRL_ADVERTISED_ADDRESS='ziti.example.net'
   ZITI_CTRL_ADVERTISED_PORT='1280'
   ZITI_CLUSTER_NODE_NAME='ziti'
   ZITI_CLUSTER_TRUST_DOMAIN='example.net'
   ```

   Run `sudo /opt/openziti/etc/controller/bootstrap.bash /root/ctrl-answers.env` in a terminal. Accept a generated password and save it in the Vault. Answer **N** to the console prompt and **Y** to the renewal timer.
7. **Log in** with `ziti edge login https://ziti.example.net:1280 -u admin`.
8. **Create and bootstrap the router.** Run `ziti edge create edge-router vps-router --tunneler-enabled --jwt-output-file /root/vps-router.jwt`. Copy `/opt/openziti/etc/router/bootstrap.env` to `/root/router-answers.env` and set these values:

   ```sh
   ZITI_ROUTER_ADVERTISED_ADDRESS='ziti.example.net'
   ZITI_ROUTER_PORT='3022'
   ZITI_ENROLL_TOKEN='/root/vps-router.jwt'
   ```

   Run `sudo /opt/openziti/etc/router/bootstrap.bash /root/router-answers.env`.
9. **Check it.** `sudo ss -tlnp | grep ziti` shows `1280` and `3022`. `ziti edge list edge-routers` shows `vps-router` online. From another machine, `openssl s_client -connect ziti.example.net:1280 -alpn h2,http/1.1` completes a handshake.
10. **Clean up the answers.** Delete `/root/ctrl-answers.env`, `/root/router-answers.env`, and the router JWT.
11. **Continue with the checklist** from step 2 (echo target, network objects, `run-host`, network JWT, environment, run).
12. **Record what you measured.** Note memory use after the `long-run` job.

### Changes to make it the real network

- **Name:** If the throwaway used a temporary name, rebuild with the permanent one. Don't rename in place (section 3).
- **Size:** Move to 2 GB if the measured memory leaves little headroom on 1 GB.
- **Backups:** Add a daily `ziti fabric db snapshot` and an off-host, encrypted copy of `/var/lib/ziti-controller` (snapshots and `pki`). Rehearse one restore.
- **Root CA key:** Decide whether it stays on the VPS (section 5).
- **SSH:** Restrict `22/tcp` to a known address if the owner has one.
- **Test objects:** Remove `ziti-edge-tunnel`, the echo service, and the `ci-ziti-test` identity. Create the `homelab` identity and the Node services instead.
- **Upgrades:** Watch [`openziti/ziti` releases](https://github.com/openziti/ziti/releases) for security advisories. Follow the section 6 procedure.
- **Repo management:** Choose an option from section 7. Add the `CONTEXT.md` term, and an ADR if OpenTofu or network objects as code come in.
- **Availability:** Accept the single point of failure in writing (an ADR or the #26 decision), or plan a fallback path for CI.

## Open checks

1. Measure the memory of the controller and router on the throwaway to settle 1 GB against 2 GB.
2. Confirm that OVHcloud and Akamai include an IPv4 address in the listed price, if either is a candidate.
3. Confirm that the network JWT keeps working after a controller restart and a forced leaf renewal.
4. Confirm whether the packaged controller unit uses `PrivateTmp`, and whether `ziti agent` commands need `nsenter`.
5. Confirm that `ziti-edge-tunnel` 1.22.1 from the `jammy` suite installs on Debian 13.
6. Rehearse a restore from a snapshot on a second throwaway VPS.
7. Choose the management option and the `CONTEXT.md` term (section 7).
8. Pick the provider and the permanent DNS name.
