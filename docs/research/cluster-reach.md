# Research: how Actions jobs reach the Cluster from a public repo

Research for [#22](https://github.com/NerdIT-Tech/gitops/issues/22) (map [#21](https://github.com/NerdIT-Tech/gitops/issues/21)). It feeds the decision "Where do Cluster-touching jobs run?" ([#26](https://github.com/NerdIT-Tech/gitops/issues/26)). Sources were read on 2026-12-17.

## Question

How can a GitHub Actions job reach the Proxmox API (`tcp/8006`) and Node SSH (`tcp/22`) while untrusted PR code never gets that reach?

Constraints from the map:

- The repo is public and stays public.
- Every PR is untrusted: fork PRs and same-repo branches that agents push.
- Nothing touches the Cluster before a merge to `main` or an approved `homelab` environment.

## Short answer

Use **GitHub-hosted runners that join the tailnet with Tailscale workload identity federation (OIDC)**. Bind the federated identity to the subject `repo:NerdIT-Tech/gitops:environment:homelab`. Lock the `homelab` environment to `main` with a required reviewer. Give the CI tag a grant to `tcp:22` and `tcp:8006` on the Nodes only.

This option stores no long-lived secret in GitHub, and nothing in the homelab runs PR code. The trust boundary is a check that GitHub and Tailscale enforce: the OIDC `sub` claim plus the environment's protection rules.

A self-hosted runner is the option that GitHub itself warns against for public repos. A Cloudflare Tunnel works, but it needs a long-lived service token in GitHub and a domain on Cloudflare.

## The control that all three options share: the `homelab` environment

Every option below is only as safe as the gate in front of the job. GitHub gives these facts:

- Fork `pull_request` runs get no secrets, except a read-only `GITHUB_TOKEN`. ([Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows))
- Fork PR approval ("Require approval for all external contributors") applies to PRs from forks only. It excludes org members, and it does not cover same-repo branches. ([Disabling or limiting GitHub Actions for your organization](https://docs.github.com/en/organizations/managing-organization-settings/disabling-or-limiting-github-actions-for-your-organization)) So fork approval cannot protect against agent branches.
- A same-repo branch can change any workflow file and run it on `push` or `pull_request` with repo secrets. Only environment secrets and environment-gated identities are out of its reach.
- "A job cannot access environment secrets until one of the required reviewers approves it." A deployment branch policy can limit the environment to selected branches such as `main`. Self-review prevention exists, but it needs a second person. ([Deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments))
- On GitHub Free, environment secrets and protection rules work in public repos. (Same source.)
- When a job references an environment, its OIDC subject is `repo:ORG/REPO:environment:NAME`, and the ref is not in it. A job without an environment on a PR gets `repo:ORG/REPO:pull_request`. ([OpenID Connect reference](https://docs.github.com/en/actions/reference/security/oidc))
- Avoid `pull_request_target` and `workflow_run` with untrusted code: they "may have repository write access and access to referenced secrets." ([Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use))

State today (read with `gh api` on 2026-12-17): `NerdIT-Tech` is an org on the **Free** plan, the repo is public, and the `homelab` environment exists with **no protection rules and no deployment branch policy**. The environment gate is therefore not yet in place.

## Option A: ephemeral or JIT self-hosted runner in the homelab

**How it works.** A runner in a Guest makes outbound HTTPS (port 443) connections to GitHub and needs no inbound port. ([Self-hosted runners reference](https://docs.github.com/en/actions/reference/runners/self-hosted-runners)) An `--ephemeral` runner is de-registered after one job. A JIT runner is created through `POST /orgs/{org}/actions/runners/generate-jitconfig` or the repo variant, and "perform[s] at most one job before being automatically removed". ([REST: self-hosted runners](https://docs.github.com/en/rest/actions/self-hosted-runners), [Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use))

**Trust boundary.** The runner sits on the LAN next to the Nodes. The boundary is GitHub's job-to-runner routing: which workflows may put a job on this runner's labels. `runs-on` is written in the workflow file, so any branch that can edit workflows can ask for the runner.

**Which triggers can reach it.**

- Repo-level runners: any workflow in the repo, from any branch, on any trigger that is allowed to run.
- Org runner groups can be limited to **selected workflows** pinned to a branch (for example `.../deploy.yml@refs/heads/main`) through `restricted_to_workflows` and `selected_workflows`. They can also be opened to public repos through `allows_public_repositories`, which defaults to `false`. ([REST: self-hosted runner groups](https://docs.github.com/en/rest/actions/self-hosted-runner-groups), [Managing access using groups](https://docs.github.com/actions/hosting-your-own-runners/managing-self-hosted-runners/managing-access-to-self-hosted-runners-using-groups))
- Plan caveat: "All organizations have a single default runner group", and only "the GitHub Team plan" can create more groups (same source). The docs do not say whether a Free org can set workflow restrictions on the default group. **Unverified:** a check needs `admin:org` scope, which this session does not have.
- A job that waits for environment approval is not sent to any runner until it is approved, so the environment gate still applies to environment jobs. It does not stop a non-environment job on another branch that names the same label.

**GitHub's guidance.** "Self-hosted runners should almost never be used for public repositories" because "any user can open pull requests against the repository and compromise the environment." Self-hosted runners "can be persistently compromised by untrusted code", and auto-destroying them is not a full fix. Ask whether "the machine ha[s] network access to sensitive services". For JIT: "Re-using hardware to host JIT runners can risk exposing information from the environment." The group docs say: "We recommend that you only use self-hosted runners with private repositories." ([Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use))

**Setup and running cost for one maintainer.** The runner is free to use in GitHub Actions, but you maintain the machine. ([About self-hosted runners](https://docs.github.com/en/actions/concepts/runners/self-hosted-runners)) A truly clean JIT runner needs a controller in the homelab. The controller must hold an org-admin token (`admin:org` scope) to call `generate-jitconfig`, watch for queued jobs, and build a fresh Guest or container per job. Actions Runner Controller does this, but it needs Kubernetes, which this homelab does not have. If you turn off auto-update, you must update within 63 days, or the runner stops getting jobs. ([Self-hosted runners reference](https://docs.github.com/en/actions/reference/runners/self-hosted-runners))

**Failure modes.**

- A workflow on a same-repo branch names the runner's label, runs before review, and gets LAN reach to the Nodes. Only a workflow-pinned runner group stops this, and that may not be available on Free.
- Reused hardware or a weak teardown leaks state between jobs.
- The controller's org-admin token is a high-value secret that lives in the homelab.
- Homelab outage or a stopped runner: jobs queue and then time out.
- Runner version drift.

## Option B: GitHub-hosted runner joins the tailnet (Tailscale; WireGuard)

**How it works.** The `tailscale/github-action` action (latest release `v4.4.0`, 2026-10-29) brings up an ephemeral, tagged node on the hosted runner. It accepts an OIDC federated identity (`oauth-client-id` + `audience`), an OAuth client (`oauth-client-id` + `oauth-secret`), or an `authkey`. Tailscale says: "We recommend that you use workload identity federation." Federated identities need a tag, and the tag must already exist in the tailnet. The workflow needs `id-token: write`. "The GitHub Action logs out the ephemeral node immediately after the CI workflow completes." ([Tailscale GitHub Action](https://tailscale.com/kb/1276/tailscale-github-action), [`action.yml`](https://github.com/tailscale/github-action/blob/main/action.yml))

With workload identity federation, the job trades its GitHub OIDC token for a short-lived Tailscale API token. The configured subject (wildcards allowed) "determines the attributes of the workload that must match". ([Workload identity federation](https://tailscale.com/kb/1581/workload-identity-federation))

**Trust boundary.** The boundary is the Tailscale control plane and the tailnet policy. The runner is a throwaway Azure VM that GitHub owns, so PR code never runs inside the homelab. Reach is default-deny: "Tailscale access rules deny access by default." A grant from `tag:ci` to the Nodes on `tcp:22` and `tcp:8006` limits a joined runner to exactly those ports. ([Policy syntax](https://tailscale.com/kb/1337/policy-syntax)) The Nodes join the tailnet in one of two ways:

- Tailscale runs on each Node, which is a Configuration task with tag `tag:pve`.
- A subnet router Guest advertises the LAN, and the grant names the Node IPs. ([Subnet routers](https://tailscale.com/kb/1019/subnets))

**Which triggers can reach it.** Only jobs whose OIDC `sub` matches the federated identity. Bound to `repo:NerdIT-Tech/gitops:environment:homelab`, that means only jobs that pass the `homelab` environment's branch policy (`main`) and its reviewer. PR jobs get `...:pull_request`, so they fail the exchange. Fork PRs cannot get an ID token with `id-token: write`, because fork tokens are read-only. Use the immutable subject format, with owner and repo IDs, to protect against a repo rename. ([OpenID Connect reference](https://docs.github.com/en/actions/reference/security/oidc))

If you use an OAuth secret or an auth key instead, store it only as a `homelab` environment secret, never as a repo secret: a same-repo branch can read repo secrets.

**Setup and running cost.** Setup is a tailnet policy (tags, `tagOwners`, one grant), one federated identity, and Tailscale on the Nodes or one subnet router. The Personal plan is free for up to 6 users and includes 50 tagged resources, then $1 per month each. ([Pricing](https://tailscale.com/pricing)) Ephemeral nodes count against a per-plan monthly minutes allowance. Offline ephemeral nodes are removed "30 to 60 minutes after the last activity", or right away on `tailscale logout`. ([Ephemeral nodes](https://tailscale.com/kb/1111/ephemeral-nodes)) The pricing page does not say whether the Personal plan includes workload identity federation. **Verify before #26.** Running cost is near zero: no runner to patch, and hosted minutes are free for public repos.

**Failure modes.**

- A Tailscale control-plane outage, or a slow join: new devices take a moment to appear on the tailnet. Use the action's `timeout`, `retry`, and `ping` inputs.
- A subject that is too broad, such as `repo:...:*`, would let PR jobs in. This is the one setting to review.
- If you use a subnet router, it is one more single point of failure, and the LAN route must not be wider than the Node IPs.
- The OIDC trust has nothing to steal. An OAuth secret, if used instead, is long-lived and needs rotation.

**Plain WireGuard** would need an inbound UDP port on the homelab edge, and a static peer key in GitHub. GitHub-hosted runners have no stable source IP. The key would be a long-lived secret with LAN-wide reach, and no per-job identity check. It is strictly weaker than the Tailscale option and gains nothing for one maintainer.

## Option C: Cloudflare Tunnel with Access service tokens

**How it works.** `cloudflared` in the homelab makes outbound-only connections, so "you can block all inbound traffic". ([Connect networks](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/)) Public hostnames, for example `pve.example.com` and `ssh-pve01.example.com`, sit behind an Access application with a **Service Auth** policy. The runner presents `CF-Access-Client-Id` and `CF-Access-Client-Secret`. ([Service tokens](https://developers.cloudflare.com/cloudflare-one/identity/service-tokens/)) For SSH, `cloudflared access ssh` (an alias of `access tcp`) takes `--service-token-id` and `--service-token-secret`, or the `TUNNEL_SERVICE_TOKEN_ID` and `TUNNEL_SERVICE_TOKEN_SECRET` environment variables. This runs as a `ProxyCommand` without a browser. ([`cloudflared` source, `cmd/cloudflared/access/cmd.go` @ `73fc76d`](https://github.com/cloudflare/cloudflared/blob/73fc76dfd2d2af8e9714d0b31fbb81b95e4f40df/cmd/cloudflared/access/cmd.go)) The Cloudflare TCP doc only shows the interactive browser flow. ([Arbitrary TCP](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/non-http/cloudflared-authentication/arbitrary-tcp/))

**Trust boundary.** Cloudflare's edge checks a static bearer token. The token is the only identity: it does not know about the repo, the ref, or the environment.

**Which triggers can reach it.** Any job that holds the token. Store it as a `homelab` environment secret, so only approved `main` jobs get it. The real gate is again GitHub's environment, not Cloudflare. The Proxmox API and SSH hostnames are on the public internet behind Access.

**Setup and running cost.** The Zero Trust Free plan covers 50 users and includes service tokens. ([Zero Trust plans](https://www.cloudflare.com/plans/zero-trust-services/)) You need a domain on Cloudflare DNS, a `cloudflared` Guest, and one Access application and hostname per Node service. Tokens expire per their `--duration`, or never with `forever`. Refreshing a token resets its expiry. ([Service tokens](https://developers.cloudflare.com/cloudflare-one/identity/service-tokens/))

**Failure modes.**

- The token leaks from logs or a compromised action and gives reach until you revoke it.
- Expired tokens fail jobs without warning.
- An Access policy mistake exposes the Proxmox UI to the internet.
- A Cloudflare outage, or the `cloudflared` Guest going down.
- A browser-based fallback is possible: "Access for Infrastructure" gives short-lived SSH certificates, but it is aimed at users, not CI. ([SSH use cases](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/use-cases/ssh/))

## Comparison

| | A: self-hosted or JIT runner | B: hosted runner + Tailscale WIF | C: Cloudflare Tunnel + service token |
| --- | --- | --- | --- |
| Where PR code could run | In the homelab, if a workflow names the label | GitHub's VM only | GitHub's VM only |
| Credential in GitHub | None, but a controller holds an `admin:org` token in the homelab | None (OIDC) | Long-lived service token (environment secret) |
| Gate | Runner-group workflow pin (may need the Team plan) + environment | OIDC `sub` = `environment:homelab` + environment rules + tailnet grant | Environment secret only |
| Reach once in | Whole LAN | Only `tcp:22` and `tcp:8006` on tagged Nodes (default deny) | Only the published hostnames |
| Inbound ports | None | None | None |
| Extra infra | Runner or controller Guest, clean rebuild per job | Tailscale on Nodes or one subnet router | Domain on Cloudflare, `cloudflared` Guest, Access apps |
| Money | Free (your hardware) | Free tier (check WIF availability) | Free tier |
| GitHub's stance | "Almost never" for public repos | n/a | n/a |

## Facts that #26 needs

1. Same-repo branches are not covered by fork approval. Only **environment-scoped** credentials or identities are safe from them. This rules out repo secrets and unpinned self-hosted runners for Cluster reach.
2. The `homelab` environment exists, but today it has **no reviewer and no branch policy**. Adding both (reviewer `michaeldcanady`, deployment branches `main` only) is required for any option. It is a governance change for infra-terraform.
3. With one maintainer, "prevent self-review" cannot be on, because the approver is the person who merged. The approval is a deliberate click, not a second pair of eyes.
4. Tailscale WIF can bind reach to `repo:NerdIT-Tech/gitops:environment:homelab` (better, the immutable ID form) with no stored secret. This is the tightest fit to the map's rule "nothing touches the Cluster before a merge to `main` or an approved `homelab` environment".
5. Open checks before deciding:
   - Does the Tailscale Personal plan include workload identity federation?
   - Do Nodes run Tailscale themselves (a Configuration role), or does a subnet router Guest carry the traffic (a Provisioning object)?
   - If option A stays in play: can a Free org restrict the default runner group to selected workflows? This needs `admin:org` to check.
