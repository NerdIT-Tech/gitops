# Reach the Cluster from CI through a self-hosted Runner

CI jobs that touch the Cluster run on the Runner: one VM Guest on `pve02` that registers with GitHub as a self-hosted runner. GitHub-hosted runners can't reach the Cluster, and the secret-free PR gate stays on them.

GitHub says that self-hosted runners should almost never serve a public repository, because any branch in the repository can send a job to one. These controls make the Runner safe enough for this repository:

- **Routing:** the Runner registers in an org runner group that allows only `gitops`, and only reusable workflows pinned to `@refs/heads/main` that declare the `homelab-plan` or `homelab-apply` environment. Both environments need a human approval.
- **One job per registration:** a GitHub App with the "Self-hosted runners: read and write" org permission mints a just-in-time runner configuration for each job. The runner process takes one job and exits, and its work directory is wiped.
- **Network:** Proxmox firewall rules on the Runner deny all LAN traffic except TCP 22 and 8006 on the Nodes. Outbound internet stays open for GitHub, AWS, and package mirrors.
- **No secrets at rest except one:** jobs get their secrets from the GitHub environments, as [ADR 0005](0005-give-ci-its-secrets-through-github-environments.md) describes. The Runner stores only the GitHub App private key, in a root-only file. A hand-run play copies the key from the Vault. The key never reaches OpenTofu state or cloud-init.

The Runner never changes itself through CI:

- OpenTofu manages the Runner in the shared root with `prevent_destroy = true`. The owner applies it by hand the first time. After that, the CI apply job refuses any saved plan that changes a Runner resource, so the owner applies those changes from the devcontainer. An in-place change, such as more memory, reboots the VM and kills the apply job that runs on it, which leaves the state lock held.
- Ansible configures the Runner only through a hand-run play for the `runner` inventory group. CI configure jobs target only the Nodes.

The `actions/runner` version is pinned in Ansible variables and bumped by hand, from the weekly `mise run outdated` issue. GitHub stops sending jobs to a runner about 30 days after a newer release, so a missed bump shows up as queued jobs.

**Alternatives considered:**

- GitHub-hosted runners that join a Tailscale tailnet through OIDC. This option keeps job code out of the homelab and keeps no long-lived secret on a Guest. The [research on reaching the Cluster](https://github.com/NerdIT-Tech/gitops/issues/22) ranked it first.
- GitHub-hosted runners that reach the Cluster through OpenZiti with GitHub OIDC. This option works but needs a public VPS for the controller and router. The owner shelved it before the end-to-end proof.
- A Cloudflare Tunnel with a service token. This option puts a static bearer token and the Proxmox UI at a public edge.

The owner chose the Runner to keep the path to the Cluster inside the homelab, with no third-party control plane and no public endpoint.

**Consequences:**

- One Runner is a single point of failure. While `pve02` is down, Cluster jobs queue and fail after 24 hours. A second Runner is planned. Until it exists, the guards in this ADR stay.
- A PR's code runs in the homelab after the owner approves its `homelab-plan` run. The approval is the control, so read the diff before you approve.
- The CI SSH key has no `from=` restriction, because the Runner uses DHCP. The `homelab-apply` environment and yearly rotation are its only protections.
- Runner changes always need the devcontainer, so the devcontainer keeps `apply` and `configure`.
