# Research: can hosted Actions jobs reach the Cluster through OpenZiti with GitHub OIDC?

Research for [#34](https://github.com/NerdIT-Tech/gitops/issues/34) (map [#21](https://github.com/NerdIT-Tech/gitops/issues/21)). It feeds the decision "Where do Cluster-touching jobs run?" ([#26](https://github.com/NerdIT-Tech/gitops/issues/26)) and adds OpenZiti to the options in [`cluster-reach.md`](https://github.com/NerdIT-Tech/gitops/blob/research/cluster-reach/docs/research/cluster-reach.md). Sources were read on 2026-12-17. Source code links point at `main` on that date unless a tag is named.

## Question

Can a GitHub-hosted Actions job reach the Cluster's Nodes (`tcp/22`, `tcp/8006`) through OpenZiti, authenticated only by the job's GitHub OIDC token, with no static secret in GitHub?

## Short answer

**Yes, with conditions.** The controller side is fully supported. The client side has no ready-made tunneler or GitHub Action for it: you write a small SDK-based step.

- **Trust:** an external JWT signer can trust `https://token.actions.githubusercontent.com` and match the token's `sub` to an identity's `externalId`. That gives an exact binding to `repo:NerdIT-Tech/gitops:environment:homelab`.
- **Headless login:** the Python SDK (`openziti` 1.8.0) and the Go SDK (`edge-apis.NewJwtCredentials`) log in with a JWT the program already holds, with no browser. The Python SDK names "the OIDC token of a CI job" as the use case. `ziti-edge-tunnel` and `ziti tunnel` have **no** option to submit a JWT; their external login opens a browser. The `ziti` CLI's `edge login --ext-jwt` logs in to the management API only.
- **Hosting:** the controller and at least one edge router must be reachable from GitHub's runners, so in practice they need a public address. They can live on a small VPS outside the Cluster. The Nodes then only make outbound connections.
- **Tailscale coexistence:** the default `--dns-ip-range` is `100.64.0.1/10`, the same `100.64.0.0/10` block that Tailscale uses. On a Node, run the tunneler in `run-host` mode, which creates no TUN device and no DNS, so the clash does not arise.
- **Compared with Tailscale workload identity federation:** OpenZiti gives the same trust boundary but adds a controller and router that you run, patch and keep online. Tailscale needs no new server and has a maintained Action.

## 1. External JWT signer for GitHub's OIDC issuer

**Facts.**

- An external JWT signer validates the token's signature (a JWKS endpoint is "strongly recommended"), its `iss`, its `aud`, and its expiry. "The `iss` field on the JWT must match the `issuer` field" and "the `aud` field on the JWT must match the `audience` field." ([External JWT signers](https://netfoundry.io/docs/openziti/learn/core-concepts/security/authentication/external-jwt-signers))
- Mapping: "The `sub` field or the field defined by `claimsProperty` must match the `id` field on an Identity (or `externalId` if `useExternalId` is true)." `externalId` values "are enforced to be unique and are matched case-sensitively." (Same source.)
- An identity can only log in with the signer if its authentication policy allows it. The SDK example uses `ziti edge create auth-policy NAME --primary-ext-jwt-allowed --primary-ext-jwt-allowed-signers <signer-id>` and `ziti edge create identity ... --external-id <value> -P <auth-policy-id>`. ([sdk-golang `example/jwtchat/README.md`](https://github.com/openziti/sdk-golang/blob/main/example/jwtchat/README.md))
- GitHub's issuer is `https://token.actions.githubusercontent.com`. An environment job's subject is `repo:ORG/REPO:environment:NAME`. A job sets a custom audience through `core.getIDToken(audience)` or `$ACTIONS_ID_TOKEN_REQUEST_URL&audience=...`. ([OpenID Connect reference](https://docs.github.com/en/actions/reference/security/oidc))
- GitHub's immutable subject format embeds owner and repo IDs (`repo:OWNER@OWNER-ID/REPO@REPO-ID:...`). It is the default for repos created after 2026-07-15, and an older repo switches to it on rename or transfer, or when it opts in. (Same source.) The `externalId` must match the exact `sub` that the repo emits today.

**Auto-enrollment.** A signer can also create identities on first use. It needs `claimsProperty` and either `enrollToCertEnabled` ("request a certificate from the controller") or `enrollToTokenEnabled` ("continue to use JWTs for authentication"). Optional selectors fill the new identity's name (default `/sub`) and role attributes from claims. The `claimsProperty` value becomes the `externalId` and "must be unique": a second enrollment with the same value fails until you delete the first identity. ([Enrollment: auto external JWT signer enrollment](https://netfoundry.io/docs/openziti/learn/core-concepts/security/enrollment)) The controller code confirms the duplicate check and the auth policy check. ([`controller/model/enrollment_mod_token.go`](https://github.com/openziti/ziti/blob/main/controller/model/enrollment_mod_token.go))

**Recommendation for this repo.** Do not turn on auto-enrollment for GitHub's issuer. The `aud` value is not a secret, and any workflow on GitHub can mint a token for any audience. With enrollment on, any GitHub job anywhere could create identities in the network. Service policies would still deny them, but they would clutter the network and widen the attack surface. Instead:

1. Create one signer for GitHub's issuer with a unique audience, with `claimsProperty: sub` and `useExternalId: true`, and with both enrollment flags off.
2. Create one auth policy that allows only that signer for primary login.
3. Create one identity, `externalId` equal to the exact environment `sub`, with that policy and a role attribute such as `#ci-homelab`.
4. Grant `#ci-homelab` a Dial policy for two services, the Nodes' `tcp/22` and `tcp/8006`, and nothing else.

Only a token whose `sub` matches byte for byte logs in. With the `homelab` environment locked to `main` and a required reviewer (see `cluster-reach.md`), that is the same gate the Tailscale option uses.

## 2. Headless login with the JWT alone

The tunnelers' external login is a browser flow: the SDK listens on `localhost:20314` for the redirect (`zitilib.py`). A CI job already holds a JWT, so it needs a client that takes the token as it is.

| Client | Takes a JWT it already holds? | Evidence |
| --- | --- | --- |
| Python SDK `openziti` 1.8.0 (2026-12-01) | **Yes.** `ZitiContext.login_with_token(token)`: "e.g. the OIDC token of a CI job: there is no signer to select and no browser to open." `enroll_with_idp(controller, mode, idp=<JWT>)` and `python -m openziti enroll --controller URL --mode none\|cert\|token --idp <JWT>` hand the token to the controller "as it is". Needs controller 2.0 or later. | [`src/openziti/context.py`](https://github.com/openziti/ziti-sdk-py/blob/main/src/openziti/context.py), [`src/openziti/zitilib.py`](https://github.com/openziti/ziti-sdk-py/blob/main/src/openziti/zitilib.py), [release v1.8.0](https://github.com/openziti/ziti-sdk-py/releases/tag/v1.8.0) |
| Go SDK `sdk-golang` (v1.8.5 and `main`) | **Yes.** `edge_apis.NewJwtCredentials(jwt)` as `ziti.Config.Credentials`, then `ctx.Authenticate()` and `ctx.Dial(service)`. The `jwtchat` example does exactly this with a token from a client-credentials grant. | [`example/jwtchat/jwtchat-client/client.go`](https://github.com/openziti/sdk-golang/blob/main/example/jwtchat/jwtchat-client/client.go), [`edge-apis/credentials.go` @ v1.8.5](https://github.com/openziti/sdk-golang/blob/v1.8.5/edge-apis/credentials.go) |
| C SDK `ziti-sdk-c` | **Yes.** `ziti_ext_auth_token(ztx, token)`: "an alternative to `ziti_ext_auth()` that allows application to manage the authentication flow." | [`includes/ziti/ext_auth.h`](https://github.com/openziti/ziti-sdk-c/blob/main/includes/ziti/ext_auth.h) |
| `ziti-edge-tunnel` 1.22.1 | **No.** `add -u URL --enroll-to cert\|token` and `ext-jwt-login` start the browser flow: the code prints "Open the following URL in a browser to authenticate" and calls `xdg-open`. No call to `ziti_ext_auth_token`. It can still *run* a certificate identity that another tool enrolled. | [`programs/ziti-edge-tunnel/ziti-edge-tunnel.c`](https://github.com/openziti/ziti-tunnel-sdk-c/blob/main/programs/ziti-edge-tunnel/ziti-edge-tunnel.c) |
| `ziti tunnel` (Go tunneler in the `ziti` binary) | **No.** It takes `--identity` or `--identity-dir` with an enrolled identity file only. | [`ziti/tunnel/root.go`](https://github.com/openziti/ziti/blob/main/ziti/tunnel/root.go) |
| `ziti edge login --ext-jwt FILE` | Yes, but for the **management API** only. It does not tunnel traffic. | [`ziti/cmd/edge/login.go`](https://github.com/openziti/ziti/blob/main/ziti/cmd/edge/login.go) |
| Raw REST | Yes, for enrollment: `POST /edge/client/v1/enroll/token` with `Authorization: Bearer <JWT>` (plus a CSR for certificate mode). | [Enrollment](https://netfoundry.io/docs/openziti/learn/core-concepts/security/enrollment) |
| GitHub Actions from `openziti` | **None for this.** `ziti-webhook-action` and `ziti-mattermost-action-py` take a static identity JSON from a secret (`zitiId: ${{ secrets.... }}`). | [`ziti-webhook-action/action.yml`](https://github.com/openziti/ziti-webhook-action/blob/main/action.yml), [`ziti-mattermost-action-py`](https://github.com/openziti/ziti-mattermost-action-py) |

**Two workable job designs.**

- **A. Token login plus a local forwarder (preferred).** Get the bootstrap config with `python -m openziti enroll --controller URL --mode none` (no token needed). Load it, call `login_with_token($JWT)`, and run a small forwarder that listens on `127.0.0.1` and dials the Ziti service for each connection. Ansible and OpenTofu then talk to `127.0.0.1:2222` and `127.0.0.1:8006`. Nothing persists after the job, and no identity is created per run. This is about 30 to 50 lines of Python or Go that this repo would own. (Design, not a documented recipe.)
- **B. Per-run certificate enrollment, then a stock tunneler.** Enroll with `--mode cert --idp $JWT` and run `ziti-edge-tunnel run -i id.json` or `ziti tunnel proxy`. This needs `enrollToCertEnabled`, and because `externalId` must be unique, each run either deletes the previous identity or keys enrollment on a per-run claim such as `jti`. That reopens the auto-enrollment risk above and leaves a valid certificate per run. Not recommended.

**Unconfirmed.**

- The lifetime of a GitHub OIDC token is not stated in GitHub's docs. The C SDK header says the context waits for a replacement token when the controller turns one down, so a long Ansible run may need to fetch a fresh token from `$ACTIONS_ID_TOKEN_REQUEST_URL` and call `login_with_token` again. Test with a run longer than the token's `exp`.
- No public example or blog post shows GitHub Actions OIDC against OpenZiti end to end. Searches of the OpenZiti docs, blog and Discourse found none.

## 3. Controller and edge router hosting

**Facts.**

- Clients need to reach the controller and at least one edge router: "every piece of the network will need to be able to communicate to the controller and at least one edge router." ([Run OpenZiti anywhere](https://netfoundry.io/docs/openziti/get-started/network/hosted))
- Linux packages: the controller needs `ZITI_CTRL_ADVERTISED_ADDRESS`, "control plane permanent DNS name (required)", and "listens on a single configurable TCP port: `1280/tcp`". The router "uses a single TCP port (default: `3022`)". ([Controller deployment](https://netfoundry.io/docs/openziti/guides/deployments/linux/controller/deploy), [Router deployment](https://netfoundry.io/docs/openziti/guides/deployments/linux/router/deploy), [`openziti-controller/bootstrap.env`](https://github.com/openziti/ziti/blob/main/dist/dist-packages/linux/openziti-controller/bootstrap.env), [`openziti-router/bootstrap.env`](https://github.com/openziti/ziti/blob/main/dist/dist-packages/linux/openziti-router/bootstrap.env))
- GitHub-hosted runners are on the internet with no fixed source IP, so the controller port and one router's edge port must be publicly reachable. OpenZiti "doesn't do NAT traversal, at least one public router is going to be necessary" (community answer, not official docs). ([Discourse: public router and controller](https://openziti.discourse.group/t/does-openziti-require-a-public-router-and-a-public-controller/3548))
- The Node side needs no inbound port. A `ziti-edge-tunnel run-host` on each Node, or a router in tunneler host mode in a Guest, makes outbound connections to the controller and router and hosts the service.
- Current releases: controller and CLI `ziti` v2.0.9 (2026-11-17), `ziti-edge-tunnel` v1.22.1 (2026-11-13), `ziti-sdk-py` v1.8.0 (2026-12-01). Token login and auto-enrollment need controller 2.0 or later.

**Outside the Cluster.** Yes. Run the controller and one public edge router on one small VPS with a DNS name and ports `1280/tcp` and `3022/tcp` open. CI reach then depends on that VPS and the Nodes, not on any Guest that Provisioning manages. If you host the service with `ziti-edge-tunnel run-host` on the Nodes, it is a Configuration task, and no Guest is in the path.

**Unconfirmed.**

- **Sizing:** the OpenZiti docs give no CPU, memory or disk minimums. A controller plus one router for a handful of identities should fit a 1 vCPU, 1 GB VPS; test before relying on it.
- **NetFoundry hosted:** no permanent free tier is published. The pricing page lists no plans. Third-party listings describe a 30-day trial with up to 10 endpoints and paid pricing on request. ([NetFoundry pricing](https://netfoundry.io/pricing/)) Whether the hosted product allows a GitHub external JWT signer is not documented.
- **Single point of failure:** the controller is the login path. If the VPS is down, no job can authenticate. HA needs a controller cluster, which is out of proportion for this homelab.

## 4. Coexistence with Tailscale on one host

**Facts.**

- `ziti-edge-tunnel` assigns service IPs from `--dns-ip-range`, default `100.64.0.1/10` (`DEFAULT_DNS_CIDR` in the source). The packaged systemd unit sets `ZITI_DNS_IP_RANGE=100.64.0.1/10`. ([`ziti-edge-tunnel.c`](https://github.com/openziti/ziti-tunnel-sdk-c/blob/main/programs/ziti-edge-tunnel/ziti-edge-tunnel.c), [`ziti-edge-tunnel.service.in`](https://github.com/openziti/ziti-tunnel-sdk-c/blob/main/programs/ziti-edge-tunnel/package/systemd/ziti-edge-tunnel.service.in)) The Go tunneler has the same default, `-d 100.64.0.1/10`. ([`ziti/tunnel/root.go`](https://github.com/openziti/ziti/blob/main/ziti/tunnel/root.go))
- Tailscale uses `100.64.0.0/10` and warns that "conflicts might occur when using Tailscale with other VPNs that use the same address space." ([Tailscale IP addresses](https://tailscale.com/kb/1015/100.x-addresses)) Its Linux firewall drops traffic from the CGNAT range forwarded out of `tailscale0`. ([`util/linuxfw/iptables_runner.go`](https://github.com/tailscale/tailscale/blob/main/util/linuxfw/iptables_runner.go))
- DNS: in intercept mode, `ziti-edge-tunnel` sets its TUN link's DNS in systemd-resolved and, if no other link already has one, sets the wildcard routing domain `.` on its link. ([`netif_driver/linux/resolvers.c`](https://github.com/openziti/ziti-tunnel-sdk-c/blob/main/programs/ziti-edge-tunnel/netif_driver/linux/resolvers.c)) Tailscale also configures systemd-resolved, or overwrites `/etc/resolv.conf` if no DNS manager runs; `tailscale set --accept-dns=false` turns that off per device. ([Why is resolv.conf being overwritten?](https://tailscale.com/kb/1235/resolv-conf))
- `run-host` mode hosts services only: `run_tunnel_host_mode` starts the tunneler with no TUN device and no DNS. (`ziti-edge-tunnel.c`.)

**Can they coexist?**

- **On a Node (hosting side): yes, cleanly.** Use `ziti-edge-tunnel run-host`. It claims no address range and touches no resolver.
- **On a host that intercepts (a client) and also runs Tailscale: only with changes.** Set `--dns-ip-range` to a block outside `100.64.0.0/10` that nothing else uses (for example a spare `10.x` /16), and expect the two daemons to compete for the systemd-resolved wildcard domain; whichever sets `.` first wins. Test it before relying on it. (Inference from the code above; not tested.)
- **On the CI runner:** design A in section 2 runs no TUN and no Tailscale, so the question does not arise.

## 5. Comparison

| | OpenZiti + GitHub OIDC | Tailscale workload identity federation | Self-hosted runner on the LAN |
| --- | --- | --- | --- |
| Credential in GitHub | None (OIDC) | None (OIDC) | None, but the homelab holds a runner token or an `admin:org` token for JIT |
| Gate | `sub` equals `externalId`, plus the `homelab` environment rules | Federated identity subject, plus the `homelab` environment rules | Runner-group workflow pin (may need the Team plan), plus the environment |
| Reach once in | Only the services in the Dial policy (`tcp/22`, `tcp/8006`) | Only the grant's ports on tagged Nodes | The whole LAN |
| Where PR code could run | GitHub's VM only | GitHub's VM only | In the homelab, if a workflow names the label |
| Client tooling | Your own SDK step; no maintained Action | `tailscale/github-action` (maintained) | Runner agent |
| New infra you run | Controller and public router on a VPS, kept patched and online; tunneler on Nodes | Tailscale on Nodes or one subnet router | Runner Guest or controller, rebuilt per job |
| Money | VPS cost; software free (Apache 2.0) | Free tier (Personal plan coverage of WIF still to verify) | Your hardware |
| Main failure modes | VPS or controller down blocks all CI logins; certificate and package upkeep; your forwarder code breaks; token expiry mid-run | Tailscale control-plane outage; a too-broad subject | Persistent compromise from untrusted code; runner drift; GitHub warns against it for public repos |

Sources for the Tailscale and runner columns are in [`cluster-reach.md`](https://github.com/NerdIT-Tech/gitops/blob/research/cluster-reach/docs/research/cluster-reach.md), and [Workload identity federation](https://tailscale.com/kb/1581/workload-identity-federation), which lists GitHub Actions and says subjects support `*` wildcards.

**For one maintainer.** OpenZiti matches Tailscale on the trust boundary and on "no secret in GitHub". It costs more to run: a public server you own, an SDK step you write and maintain, and no maintained Action. If the owner already runs an OpenZiti network for other reasons, the marginal cost is the CI step plus one signer, one policy, and one identity. If not, Tailscale WIF is less work for the same boundary.

## Open checks before #26

1. Read the actual `sub` of a `homelab` environment job (legacy or immutable format) before setting `externalId`.
2. Prove design A end to end: Python SDK 1.8.0 `login_with_token` against controller 2.0.9, through a forwarder, with `ssh` and an HTTPS request to `8006`.
3. Measure the GitHub OIDC token lifetime and check what happens to open connections when it expires.
4. Confirm that the controller rejects a GitHub token with the right `aud` but a different `sub` (negative test).
5. Decide where the controller and public router live (VPS provider and DNS name) and who patches them.
6. If NetFoundry hosted is in play, ask NetFoundry whether its plan allows a GitHub external JWT signer and what it costs.
